"""Best cards for an evolution, by EasySBC's exact evolved 3-chem max meta (no estimates).

  python evo_scan.py 2901 --top 600          Grafter: score the 600 strongest eligible cards
  python evo_scan.py 2900 --pos CB           Cold Tuesday Night, CB-capable cards only
  python evo_scan.py 2925 --rarity 9 --repeat 2   HOF Shield run twice on base Hall of FUT cards

Eligibility comes from the evo's requirements in EasySBC's `evolutions` feed. Each eligible card is scored twice through
players/<id>?evolution-path=<evo>[,<Roles++>] (the same call the EasySBC evo builder makes): the evo alone, and the evo
plus the Roles++ evo for the card's best position. Prices are fut.gg PC. Read-only.
"""
import concurrent.futures as cf
import json
import os
import sys
import time

import fifa_check as f
import futgg_bulk
import market_alt as ma

ROLESPP = {"ST": 2720, "CM": 2726, "CAM": 2724, "CB": 2725, "RB": 2723, "GK": 2727, "LM": 2719, "LB": 2717,
           "LW": 2716, "CDM": 2718, "RM": 2722, "RW": 2721}
ATTR = {"pace": 0, "shooting": 1, "passing": 2, "dribbling": 3, "defending": 4, "physicality": 5}
OUTFIELD = ["RB", "LB", "CB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "ST"]


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def eligible(p, reqs):
    for r in reqs:
        k, v = r["key"], r.get("amount")
        if k == "overall" and r["operator"] == "max" and p["rating"] > v: return False
        if k in ATTR:
            a = p["attributes"][ATTR[k]]
            if (r["operator"] == "max" and a > v) or (r["operator"] == "min" and a < v): return False
        if k == "playStyles" and len(p.get("playStyles") or []) > v: return False
        if k == "playStylesPlus" and len(p.get("playStylesPlus") or []) > v: return False
        if k == "notPositions" and p.get("preferredPosition") in r["values"]: return False
        if k == "positions" and not set(r["values"]) & set(p.get("possiblePositions") or []): return False
    return True


def evolved(rid, path, roles):
    for i in range(4):
        try:
            q = f.easy(f"players/{rid}?v2&evolution-path={path}&type=evo-builder")
            best = {}
            for m in q.get("metaRatings", []):
                if m["chemistry"] == 3:
                    pos = roles.get(m["playerRoleId"], ("", ""))[1]
                    if not best.get(pos) or m["metaRating"] > best[pos][0]:
                        best[pos] = (round(m["metaRating"], 2), roles[m["playerRoleId"]][0])
            return best
        except Exception:  # noqa: BLE001
            time.sleep(1 + 2 * i)
    return {}


def main():
    evo = int(sys.argv[1])
    top, repeat = int(arg("--top", 600)), int(arg("--repeat", 1))
    d = f.easy("evolutions")
    e = next(x for x in d["evolutions"] + d["activeEvolutions"] if x["id"] == evo)
    roles = {r["id"]: (r["name"], r.get("position")) for r in f.easy("base-data")["playerRoles"]}
    if arg("--rarity"):
        first = f.easy(f"players?rarity={arg('--rarity')}&page=1")
        pages = [first] + [f.easy(f"players?rarity={arg('--rarity')}&page={n}") for n in range(2, first["totalPages"] + 1)]
        cards = list({p["resourceId"]: p for pg in pages for p in pg["players"]}.values())
    else:
        cards = {}
        for pos in ([arg("--pos")] if arg("--pos") else OUTFIELD):
            cards.update({p["resourceId"]: p for p in ma.pool(pos)})
        cards = list(cards.values())
    el = [p for p in cards if eligible(p, e["requirements"])]
    el.sort(key=lambda p: -sum(p["attributes"]))
    el = el[:top]
    path = ",".join([str(evo)] * repeat)
    print(f"{e['name']}: {len(cards)} cards read, {len(el)} eligible scored, path {path}", flush=True)
    FG = futgg_bulk.prices()[0]

    def score(p):
        alone = evolved(p["resourceId"], path, roles)
        if not alone:
            return None
        pos = max(alone, key=lambda k: alone[k][0])
        plus = evolved(p["resourceId"], f"{path},{ROLESPP[pos]}", roles).get(pos) if pos in ROLESPP else None
        return {"rid": p["resourceId"], "name": p["name"], "rating": p["rating"], "version": p["versionId"],
                "pos": pos, "evo": alone[pos], "evo_rolespp": plus, "price": FG.get(p["resourceId"])}

    out, t0 = [], time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        for i, r in enumerate(ex.map(score, el), 1):
            if r: out.append(r)
            if i % 50 == 0 or i == len(el):
                eta = (time.time() - t0) / i * (len(el) - i)
                print(f"[{'#' * (20 * i // max(len(el), 1)):<20}] {i}/{len(el)} ETA {eta:.0f}s", flush=True)
    out.sort(key=lambda r: -max(r["evo"][0], (r["evo_rolespp"] or (0,))[0]))
    fn = os.path.join(os.environ.get("EVO_OUT", "."), f"evo_scan_{evo}.json")
    json.dump(out, open(fn, "w", encoding="utf8"), ensure_ascii=False, indent=0)
    seen = set()
    for r in out:
        k = (r["name"], r["rating"])
        if k in seen: continue
        seen.add(k)
        pp = f" | +Roles++ {r['evo_rolespp'][0]} {r['evo_rolespp'][1]}" if r["evo_rolespp"] else ""
        print(f"{r['evo'][0]:>6} {r['pos']:<3} {r['evo'][1]:<22}{pp} | {r['name']} {r['rating']} v{r['version']} | {r['price']} | {r['rid']}")
        if len(seen) >= 15: break


if __name__ == "__main__":
    main()
