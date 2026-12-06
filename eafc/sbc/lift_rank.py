"""Rank evolved cards by how much the evos lift them (evolved meta - base meta), then trim each chain to the fewest evos.

  python lift_rank.py <evo_best.json> [--min-lift 8] [--top 40]

Input rows come from evo_best.py. Only cards with a live fut.gg PC price are kept (buyable). For each, the base card's
3-chem meta at that position is read from EasySBC, and evos are dropped one at a time while the result stays within
0.25 of the full chain (the 'clinical minimum'). Every number is an EasySBC evo-builder call. Read-only.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import fifa_check as f
from evo_scan import arg

ROLES = {r["id"]: r.get("position") for r in f.easy("base-data")["playerRoles"]}


def meta(rid, path, pos):
    url = f"players/{rid}?v2" + (f"&evolution-path={','.join(map(str, path))}&type=evo-builder" if path else "")
    q = f.easy(url)
    return round(max((m["metaRating"] for m in q["metaRatings"] if m["chemistry"] == 3 and ROLES.get(m["playerRoleId"]) == pos), default=0), 2)


def trim(r):
    try:
        base = meta(r["rid"], [], r["pos"])
        path, full = list(r["path"]), r["meta"]
        changed = True
        while changed and len(path) > 1:
            changed = False
            for i in range(len(path)):
                cand = path[:i] + path[i + 1:]
                try:
                    v = meta(r["rid"], cand, r["pos"])
                except Exception:
                    continue
                if v >= full - 0.25:
                    path, changed = cand, True
                    break
        return {**r, "base": base, "lift": round(full - base, 2), "min_path": path, "min_meta": meta(r["rid"], path, r["pos"])}
    except Exception as e:
        return None


def main():
    rows = json.load(open(sys.argv[1], encoding="utf8"))
    rows = [r for r in rows if r.get("price") and r["path"]]
    best = {}
    for r in rows:                       # one row per card+position, the highest
        k = (r["rid"], r["pos"])
        if k not in best or r["meta"] > best[k]["meta"]:
            best[k] = r
    with ThreadPoolExecutor(20) as ex:
        out = [x for x in ex.map(trim, best.values()) if x]
    json.dump(out, open(arg("--out", "lift_rank.json"), "w", encoding="utf8"), ensure_ascii=False)
    ml = float(arg("--min-lift", 8))
    for x in sorted([x for x in out if x["lift"] >= ml], key=lambda x: -x["meta"])[:int(arg("--top", 40))]:
        print(f'{x["pos"]:3} {x["meta"]:6.2f} (base {x["base"]:5.2f}, +{x["lift"]:5.2f}) {x["name"]:<22} {x["price"]:>7,} | min {x["min_meta"]} {x["min_path"]}', flush=True)


if __name__ == "__main__":
    main()
