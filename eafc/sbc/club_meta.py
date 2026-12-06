"""EasySBC meta for every card in the FUTBIN club import (read-only, through the Helium bridge).

  python club_meta.py      reads club_futbin.json, writes club_meta.json and club-meta.md (both gitignored)

Run club_report.py first so club_futbin.json is fresh. Each card is searched on easysbc.io/players
and matched to the FUTBIN card by rating and face stats, so different versions are not mixed up.
"""
import json
import os
import re
import time

import cdp

HERE = os.path.dirname(os.path.abspath(__file__))
CARD = re.compile(r"(?:([\d,]+|-) )?(\d{2}) (GK|CB|LB|RB|CDM|CM|CAM|RM|LM|RW|LW|ST) (?:\S+ )?\d \d (.+?) "
                  r"(?:PAC|DIV) (\d+) (?:SHO|HAN) (\d+) (?:PAS|KIC) (\d+) (?:DRI|REF) (\d+) (?:DEF|SPD) (\d+) "
                  r"(?:PHY|POS) (\d+) (?:(?:(?!PAC|DIV).)*? WF \d (?:(?!PAC|DIV).)*?)?(\d{2}\.\d)(?: +(S|A\+|A|B\+|B|C\+|C|D))?")
FACE = {"pac": "div", "sho": "han", "pas": "kic", "dri": "ref", "def": "spd", "phy": "pos"}


def results(sid):
    t = cdp.evaluate(sid, "document.body.innerText") or ""
    i = t.find("Meta Rating", t.find("Filters"))
    j = t.find("SBC solutions, Meta", i)
    return CARD.findall(re.sub(r"\s+", " ", t[i:j]))


def search(sid, text):
    before = results(sid)
    cdp.evaluate(sid, "(()=>{const i=document.querySelector('input[type=search]');i.focus();i.select();})()")
    for kind in ("keyDown", "keyUp"):
        cdp.call("Input.dispatchKeyEvent", {"type": kind, "key": "Backspace", "code": "Backspace",
                                            "windowsVirtualKeyCode": 8}, sid)
    cdp.call("Input.insertText", {"text": text}, sid)
    for _ in range(12):  # wait until the list actually changes
        time.sleep(1)
        now = results(sid)
        if now and now != before:
            return now
    return []


def face(p):
    s = p.get("stats", {})
    keys = ["pac", "sho", "pas", "dri", "def", "phy"]
    return tuple(s.get(k, s.get(FACE[k])) for k in keys)


def lookup(sid, p):
    tokens = sorted(set(p["name"].split()), key=len, reverse=True)
    for tok in tokens:
        if len(tok) < 3:
            continue
        hits = [h for h in search(sid, tok) if int(h[1]) == p["rating"]]
        exact = [h for h in hits if tuple(int(x) for x in h[4:10]) == face(p)]
        pick = exact or hits
        if pick:
            h = max(pick, key=lambda h: float(h[10]))
            return {"meta": float(h[10]), "tier": h[11] or "-", "role": h[2], "easysbc_name": h[3],
                    "matched": "stats" if exact else "rating"}
    return None


def main():
    club = json.load(open(os.path.join(HERE, "club_futbin.json"), encoding="utf-8"))
    # Opening the tab straight on EasySBC can hang createTarget, so open blank and navigate.
    tid = cdp.call("Target.createTarget", {"url": "about:blank", "background": True}, timeout=20)["targetId"]
    sid = cdp.attach(tid)
    cdp.call("Page.navigate", {"url": "https://www.easysbc.io/players?sort=meta-rating"}, sid, timeout=30)
    time.sleep(12)
    out = []
    try:
        for p in club["players"]:
            m = lookup(sid, p) or {}
            out.append({"name": p["name"], "rating": p["rating"], "version": p["version"], "league": p["league"],
                        "tradeable": p["tradeable"], **m})
            print(p["name"], m.get("meta"), m.get("tier"), m.get("matched"), flush=True)
    finally:
        cdp.call("Target.closeTarget", {"targetId": tid})
    json.dump({"imported": club["imported"], "read": time.strftime("%Y-%m-%d %H:%M"), "players": out},
              open(os.path.join(HERE, "club_meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rows = sorted(out, key=lambda r: -(r.get("meta") or 0))
    md = [f"# Club meta (EasySBC, best role)\n\nFUTBIN import {club['imported']}, read {time.strftime('%Y-%m-%d %H:%M')}.\n",
          "| Meta | Tier | Role | Player | Rating | Version | League |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r.get('meta', '?')} | {r.get('tier', '?')} | {r.get('role', '?')} | {r['name']} | {r['rating']} | "
           f"{r['version'] or 'Normal'} | {r['league']} |" for r in rows]
    open(os.path.join(HERE, "club-meta.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
