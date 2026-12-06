"""Market alternatives to a player SBC: tradeable cards at a position, ranked by 3-chem max meta, with EasySBC PC price.

  python market_alt.py RB:60 CM:50     position:how many top cards (by 0-chem meta) to score at 3 chem

Read-only EasySBC lookups. Prices are EasySBC estimates, not live listings: confirm on FUTBIN before a buy.
"""
import concurrent.futures as cf
import sys

import fifa_check as f

STYLES = {250: "Basic", 251: "Sniper", 252: "Finisher", 253: "Deadeye", 254: "Marksman", 255: "Hawk", 256: "Artist", 257: "Architect",
          258: "Powerhouse", 259: "Maestro", 260: "Engine", 261: "Sentinel", 262: "Guardian", 263: "Gladiator", 264: "Backbone",
          265: "Anchor", 266: "Hunter", 267: "Catalyst", 268: "Shadow"}


def pool(pos):
    first = f.easy(f"players?position={pos}&page=1")
    pages = [first] + list(cf.ThreadPoolExecutor(6).map(lambda n: f.easy(f"players?position={pos}&page={n}"), range(2, first["totalPages"] + 1)))
    return list({p["resourceId"]: p for pg in pages for p in pg["players"]}.values())


def at_pos(rid, pos, roles):
    try:
        p = f.easy(f"players/{rid}")
    except Exception:  # noqa: BLE001
        return None
    best = max((m for m in p.get("metaRatings", []) if m["chemistry"] == 3 and roles.get(m["playerRoleId"], ("", ""))[1] == pos),
               key=lambda m: m["metaRating"], default=None)
    return best and (round(best["metaRating"], 2), roles[best["playerRoleId"]][0], STYLES.get(best.get("chemstyleId"), best.get("chemstyleId")))


def main():
    roles = {r["id"]: (r["name"], r.get("position")) for r in f.easy("base-data")["playerRoles"]}
    for pos, top in [a.split(":") for a in sys.argv[1:]]:
        cards = pool(pos)
        cand = sorted((p for p in cards if (p.get("price") or 0) > 0 and not p.get("isSbcPlayer") and not p.get("isObjectivePlayer")),
                      key=lambda p: -p["metaRatingZeroChem"])[: int(top)]
        scored = list(cf.ThreadPoolExecutor(6).map(lambda p: at_pos(p["resourceId"], pos, roles), cand))
        rows = sorted(((r[0], p["name"], p["rating"], p["price"], r[1], r[2]) for p, r in zip(cand, scored) if r), reverse=True)
        print(f"== {pos}: {len(cards)} cards, {len(rows)} priced cards scored (meta, name, rating, PC price, role, style)")
        for r in rows:
            print("  ", r)


if __name__ == "__main__":
    main()
