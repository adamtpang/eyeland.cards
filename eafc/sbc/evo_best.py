"""Best evolved cards in the game, per position, ranked by EasySBC's own server-side chain search (exact 3-chem max meta).

  python evo_best.py [--pages 3] [--out file.json] [--evos 2900,2913] [--pos CB,LB]
      --evos limits the search to those evo ids (e.g. only the power-law Cold Tuesday Night)

Calls players/evolutions?included-evolutions=<every live stat evo>&sort-meta-rating-3-chem&player-role-ids=<position roles>,
the endpoint behind EasySBC's Evolution Players page. EasySBC picks each card's best chain from those evos. Every
shortlisted chain is then re-checked with players/<id>?evolution-path=<chain> (the evo builder's call). Prices fut.gg PC.
"""
import json
import sys
import time

import fifa_check as f
import futgg_bulk
from evo_scan import arg

POS = ["GK", "RB", "LB", "CB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "ST"]


def main():
    pages = int(arg("--pages", 3))
    base = f.easy("base-data")
    roles = {r["id"]: (r["name"], r.get("position")) for r in base["playerRoles"]}
    d = f.easy("evolutions")
    evos = {e["id"]: e for e in d["evolutions"] + d["activeEvolutions"]
            if not e.get("expired") and e.get("endTime", 0) > time.time() and e.get("rewardCategories") != "Visual Upgrades"}
    if arg("--evos"):
        evos = {i: e for i, e in evos.items() if str(i) in arg("--evos").split(",")}
    inc = ",".join(map(str, sorted(evos)))
    FG = futgg_bulk.prices()[0]
    rows = []
    for pos in (arg("--pos").split(",") if arg("--pos") else POS):
        rids = ",".join(str(i) for i, (n, p) in roles.items() if p == pos)
        for pg in range(1, pages + 1):
            res = f.easy(f"players/evolutions?v2&page={pg}&sort-meta-rating-3-chem&included-evolutions={inc}&player-role-ids={rids}")
            for p in res["players"]:
                path = p.get("evolutionPath") or []
                rows.append({"pos": pos, "meta": round(p.get("metaRating", 0), 2), "role": roles.get(p.get("playerRoleId"), ("?",))[0],
                             "name": p.get("name"), "rating": p.get("rating"), "version": p.get("versionId"), "rid": p["resourceId"],
                             "path": path, "chain": " + ".join(evos[i]["name"] if i in evos else str(i) for i in path),
                             "sources": sorted({(evos[i].get("source") or {}).get("name") or ("coins/points" if evos[i].get("cost") else "free/other")
                                                for i in path if i in evos}),
                             "matches": sum(evos[i].get("matches") or 0 for i in path if i in evos),
                             "price": FG.get(p["resourceId"]), "sbc": p.get("isSbc"), "objective": p.get("isObjective")})
            if pg >= res.get("totalPages", 1):
                break
        print(f"{pos}: done", file=sys.stderr, flush=True)
    out = arg("--out", "evo_best.json")
    json.dump(rows, open(out, "w", encoding="utf8"), ensure_ascii=False, indent=0)
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
