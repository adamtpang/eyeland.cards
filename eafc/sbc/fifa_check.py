"""Daily FC 27 Ultimate Team check: what is new, what expires soon, which new players clear the 90 bar.

  python fifa_check.py            EasySBC SBC sets + fut.gg objectives: campaigns, seasonal, live events (needs the Helium CDP bridge)
  python fifa_check.py --no-browser   EasySBC only

Saves dated snapshots to knowledge-private/eafc/daily-check/ and diffs against the newest earlier snapshot.
Read-only: it never touches EA, the web app or the market.
"""
import datetime
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "knowledge-private", "eafc", "daily-check")
API = "https://api-fc27.easysbc.io/"
ROTATING = re.compile(r"weekly|daily")  # objective groups whose tasks change under the same fut.gg slug
BAR = 90.0  # Adam's rule: only 90+ max meta (3 chem, best role and style) players are worth chasing


def easy(path):
    req = urllib.request.Request(API + path, headers={"Platform": "PC", "User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def max_meta(rid):
    try:
        p = easy(f"players/{rid}")
    except Exception:  # noqa: BLE001
        return None, None
    global _ROLES
    if "_ROLES" not in globals():
        _ROLES = {r["id"]: r for r in easy("base-data")["playerRoles"]}
    # only roles at positions the card can actually play (Dec 4: unfiltered max overstated Cherki 88.3 as 92.48)
    ok = lambda m: m["playerRoleId"] in _ROLES and set(_ROLES[m["playerRoleId"]].get("eligiblePositions", [_ROLES[m["playerRoleId"]]["position"]])) & set(p.get("possiblePositions", []))
    best = max((m for m in p.get("metaRatings", []) if m["chemistry"] == 3 and ok(m)), key=lambda m: m["metaRating"], default=None)
    return p, best and round(best["metaRating"], 2)


def futgg_campaigns(tries=2):
    """Objective campaigns with their reward lines, read from fut.gg in a background Helium tab."""
    import cdp
    for attempt in range(tries):  # Helium sometimes discards a background tab: retry once in a fresh one
        try:
            return _futgg_campaigns(cdp)
        except RuntimeError:
            if attempt == tries - 1:
                raise


def _futgg_campaigns(cdp):
    tid = cdp.call("Target.createTarget", {"url": "about:blank", "background": True}, timeout=20)["targetId"]
    sid = cdp.attach(tid)
    try:
        cdp.call("Page.navigate", {"url": "https://www.fut.gg/objectives/"}, sid, timeout=30)
        time.sleep(8)
        # Campaigns plus the Seasonal and Live Events tabs (kit chains, weekly and seasonal SP tracks live there).
        links = cdp.evaluate(sid, r'Array.from(document.links).map(a=>a.href).filter(h=>/\/objectives\/(campaigns|seasonal|live-events)\//.test(h)).join(" ")', False) or ""
        out = {}
        for url in dict.fromkeys(links.split()):
            slug = url.rstrip("/").split("/")[-1]
            if slug[:1].isdigit():  # skip the campaigns index link
                out[slug] = {"url": url}
        return out, (lambda u: _campaign(cdp, sid, u)), tid
    except Exception:
        try:
            cdp.call("Target.closeTarget", {"targetId": tid})
        except RuntimeError:
            pass
        raise


def _campaign(cdp, sid, url):
    cdp.call("Page.navigate", {"url": url}, sid, timeout=30)
    time.sleep(6)
    t = cdp.evaluate(sid, "document.body.innerText", False) or ""
    t = t[t.find("Rewards"):t.find("©")] if "Rewards" in t else t[:3000]
    return [l.strip() for l in t.split("\n") if l.strip()][:60]


def main():
    os.makedirs(OUT, exist_ok=True)
    now = datetime.datetime.now()
    stamp = now.strftime("%Y-%m-%d")
    prev = sorted(f for f in os.listdir(OUT) if f.endswith(".json") and f[:10] < stamp)
    old = json.load(open(os.path.join(OUT, prev[-1]), encoding="utf8")) if prev else {"sets": {}, "campaigns": {}}

    sets = {str(s["id"]): s for s in easy("sbc-sets?page=1&limit=100")}
    snap = {"taken": now.isoformat(timespec="minutes"), "sets": {}, "campaigns": {}}
    lines = [f"# FC check {stamp}", f"Compared with {prev[-1][:10] if prev else 'nothing (first run)'}.", ""]

    new, soon = [], []
    for sid, s in sets.items():
        reward = (s.get("rewards") or [{}])[0]
        snap["sets"][sid] = {"name": s["name"], "category": s.get("categoryName"), "pc": s.get("pcPrice"),
                             "end": s.get("endTime"), "reward": reward.get("type")}
        left = (s["endTime"] - time.time()) / 3600 if s.get("endTime") else None
        if sid not in old["sets"]:
            row = f"- **{s['name']}** ({s.get('categoryName')}), about {format(s['pcPrice'], ',') if s.get('pcPrice') else '?'} PC"
            if reward.get("type") == "player" and reward.get("resourceId"):
                p, meta = max_meta(reward["resourceId"])
                if p:
                    verdict = "clears 90" if meta and meta >= BAR else "under 90, skip unless a token/objective need"
                    row += f": {p.get('name')} {p.get('rating')} {'/'.join(p.get('possiblePositions', []))}, max meta {meta} ({verdict})"
            else:
                row += f": reward {reward.get('type')} {reward.get('packName') or reward.get('name') or ''}".rstrip()
            new.append(row)
        elif left is not None and 0 < left < 48:
            soon.append(f"- {s['name']}: ends in about {left:.0f}h")
    gone = [f"- {v['name']}" for k, v in old["sets"].items() if k not in sets]

    lines += ["## New SBCs"] + (new or ["- none"]) + ["", "## Ending within 48 hours"] + (soon or ["- none"])
    if gone:
        lines += ["", "## Gone since last check"] + gone

    if "--no-browser" not in sys.argv:
        try:
            camps, read, tid = futgg_campaigns()
            import cdp
            try:
                seen = old.get("campaigns", {})
                # Weekly and daily groups keep one slug while their tasks rotate, so re-read those every run.
                fresh = [k for k in camps if k not in seen or ROTATING.search(k)]
                for k in camps:
                    snap["campaigns"][k] = seen.get(k, camps[k])
                rows = []
                for k in fresh:
                    detail = read(camps[k]["url"])
                    snap["campaigns"][k] = {"url": camps[k]["url"], "detail": detail}
                    if k in seen and [l for l in detail if len(l) > 40] == [l for l in seen[k].get("detail", []) if len(l) > 40]:
                        continue  # same tasks as last check
                    rewards = [l for l in detail if re.search(r"Tokens|SP$|Pack|Badge", l)]
                    tasks = [l for l in detail if len(l) > 40][:6]
                    rows.append(f"- **{k.split('-', 1)[-1].replace('-', ' ').title()}**: " + ", ".join(dict.fromkeys(rewards[:6])))
                    rows += [f"  - {t}" for t in tasks]
                lines += ["", "## New or changed objectives (fut.gg campaigns, seasonal, live events)"] + (rows or ["- none"])
            finally:
                cdp.call("Target.closeTarget", {"targetId": tid})
        except Exception as e:  # noqa: BLE001
            snap["campaigns"] = old.get("campaigns", {})  # keep the last good read so the next diff is not all "new"
            lines += ["", f"## Objectives\n- not checked: {e.__class__.__name__}. Start the CDP bridge or read fut.gg/objectives by hand."]

    json.dump(snap, open(os.path.join(OUT, f"{stamp}.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    report = "\n".join(lines) + "\n"
    open(os.path.join(OUT, f"{stamp}.md"), "w", encoding="utf8").write(report)
    print(report)


if __name__ == "__main__":
    main()
