"""Live PC prices from fut.gg through Helium, as a second source when FUTBIN rate-limits.

  python futgg_prices.py "Name|rating" ...

fut.gg defaults to Console prices, so every lookup clicks the PC toggle first. Read-only.
"""
import json
import re
import sys
import time
import urllib.parse

import cdp

FIND = r'''JSON.stringify(Array.from(document.links).filter(a=>/\/players\/\d+-/.test(a.href)).map(a=>[a.href,((a.querySelector("img")||{}).alt||"")+" "+a.innerText.replace(/\s+/g," ").slice(0,80)]))'''
PRICE = r'''(()=>{const t=document.body.innerText;const i=t.indexOf("Current price");const m=t.slice(Math.max(0,i-40),i).match(/([\d,]+)\s*$/);return m?m[1]:""})()'''
PC = r'''(()=>{const b=Array.from(document.querySelectorAll("button")).find(b=>b.innerText.trim()==="PC");if(b&&b.getAttribute("aria-pressed")!=="true")b.click();return !!b})()'''


def price(sid, name, rating):
    cdp.call("Page.navigate", {"url": "https://www.fut.gg/players/?" + urllib.parse.urlencode({"name": name})}, sid, timeout=30)
    time.sleep(6)
    links = json.loads(cdp.evaluate(sid, FIND, False) or "[]")
    hit = next((u for u, txt in links if re.search(rf" - {rating} - ", txt)), None)  # alt text: "Chiesa - 80 - Rare"
    if not hit:
        return None, "no card at that rating"
    cdp.call("Page.navigate", {"url": hit}, sid, timeout=30)
    time.sleep(6)
    cdp.evaluate(sid, PC, False)
    time.sleep(3)
    p = cdp.evaluate(sid, PRICE, False)
    return (int(p.replace(",", "")) if p else None), hit


def prices(cards):
    """{(name, rating): price or None} for [(name, rating), ...], in one background tab."""
    tid = cdp.call("Target.createTarget", {"url": "about:blank", "background": True}, timeout=20)["targetId"]
    sid = cdp.attach(tid)
    out = {}
    try:
        for name, rating in cards:
            try:
                out[name, rating] = price(sid, name, int(rating))[0]
            except RuntimeError:
                out[name, rating] = None
    finally:
        try:
            cdp.call("Target.closeTarget", {"targetId": tid})
        except RuntimeError:
            pass
    return out


if __name__ == "__main__":
    for (name, rating), p in prices([a.split("|") for a in sys.argv[1:]]).items():
        print(f"{name} {rating}: {p if p else 'unknown'}", flush=True)
