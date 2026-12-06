"""Which evo chains make the highest max-meta cards in the game right now? Exact EasySBC numbers, no estimates.

  python evo_chains.py [--layer 30] [--stage2 200]

1. Every live evo that changes stats (not Visual, not Intro, not the Star Performer PlayStyle+ shop, not Roles++).
2. Top layer per evo: the --layer best eligible cards by current meta plus the --layer best by face stats.
3. Stage 1: card + evo. Stage 2: + any second evo the EVOLVED card still qualifies for. Stage 3: + Roles++ at its best position.
Every chain is scored by players/<id>?evolution-path=... (the EasySBC evo builder's own call), 3 chem, best role.
Writes evo_chains.json next to EVO_OUT (default cwd) and prints the top 30 unique cards. Read-only.
"""
import concurrent.futures as cf
import json
import os
import sys
import time

import fifa_check as f
import futgg_bulk
import market_alt as ma
from evo_scan import ATTR, ROLESPP, arg

REPEAT = {2925: 2, 2926: 2, 2927: 2}          # Gallery HOF evos are Repeatable 2 (FUTBIN), one store purchase
VERSION = {"Base Hall of FUT": 9}
OUT = os.environ.get("EVO_OUT", ".")
CACHE = {}


def ok(card, reqs, version):
    for r in reqs:
        k, v, op = r["key"], r.get("amount"), r.get("operator")
        key = "dribbling" if k == "dribblingTitle" else k
        if k == "overall" and ((op == "max" and card["rating"] > v) or (op == "min" and card["rating"] < v)): return False
        if key in ATTR:
            a = card["attributes"][ATTR[key]]
            if (op == "max" and a > v) or (op == "min" and a < v): return False
        if k == "playStyles" and len(card.get("playStyles") or []) > v: return False
        if k == "playStylesPlus" and len(card.get("playStylesPlus") or []) > v: return False
        if k == "positionCount" and len(card.get("possiblePositions") or []) > v: return False
        if k == "positions" and not set(r["values"]) & set(card.get("possiblePositions") or []): return False
        if k == "notPositions" and card.get("preferredPosition") in r["values"]: return False
        if k == "rarity" and not any(VERSION.get(x) == version for x in r["values"]): return False
    return True


def evolved(rid, path, roles):
    key = (rid, path)
    if key in CACHE:
        return CACHE[key]
    res = None
    for i in range(4):
        try:
            q = f.easy(f"players/{rid}?v2&evolution-path={path}&type=evo-builder")
            best = {}
            for m in q.get("metaRatings", []):
                if m["chemistry"] == 3:
                    pos = roles.get(m["playerRoleId"], ("", ""))[1]
                    if not best.get(pos) or m["metaRating"] > best[pos][0]:
                        best[pos] = (round(m["metaRating"], 2), roles[m["playerRoleId"]][0])
            q["best"] = best
            res = q
            break
        except Exception as e:  # noqa: BLE001
            if "400" in str(e):
                break
            time.sleep(1 + 2 * i)
    CACHE[key] = res
    return res


def top(q):
    return max(q["best"].items(), key=lambda kv: kv[1][0]) if q and q.get("best") else None


def run(jobs, label):
    out, t0 = [], time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        for i, r in enumerate(ex.map(lambda j: (j, evolved(j[0], j[1], ROLES)), jobs), 1):
            out.append(r)
            if i % 200 == 0 or i == len(jobs):
                eta = (time.time() - t0) / i * (len(jobs) - i)
                print(f"{label} [{'#' * (20 * i // max(len(jobs), 1)):<20}] {i}/{len(jobs)} ETA {eta:.0f}s", flush=True)
    return out


def main():
    global ROLES
    layer, n2 = int(arg("--layer", 30)), int(arg("--stage2", 200))
    ROLES = {r["id"]: (r["name"], r.get("position")) for r in f.easy("base-data")["playerRoles"]}
    d = f.easy("evolutions")
    evos = {e["id"]: e for e in d["evolutions"] + d["activeEvolutions"]
            if not e.get("expired") and e.get("endTime", 0) > time.time() and e.get("rewardCategories") != "Visual Upgrades"
            and not e["name"].startswith("Intro") and e["id"] not in ROLESPP.values()
            and not any(r["key"] == "rarity" and "Star Performer" in r["values"] for r in e["requirements"])}
    print(f"{len(evos)} stat evos", flush=True)
    cat_fn = os.path.join(OUT, "catalog_all.json")
    if os.path.exists(cat_fn):
        cards = json.load(open(cat_fn, encoding="utf8"))
    else:
        cards = {}
        for pos in ["GK", "RB", "LB", "CB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "ST"]:
            cards.update({str(p["resourceId"]): p for p in ma.pool(pos)})
        json.dump(cards, open(cat_fn, "w", encoding="utf8"))
    cards = list(cards.values())
    print(f"{len(cards)} cards in catalog", flush=True)

    jobs = set()
    for eid, e in evos.items():
        el = [p for p in cards if ok(p, e["requirements"], p.get("versionId"))]
        pick = sorted(el, key=lambda p: -p["metaRating"])[:layer] + sorted(el, key=lambda p: -sum(p["attributes"]))[:layer]
        path = ",".join([str(eid)] * REPEAT.get(eid, 1))
        jobs |= {(p["resourceId"], path) for p in pick}
    s1 = [(j, q) for j, q in run(sorted(jobs), "stage1") if q]
    s1.sort(key=lambda r: -top(r[1])[1][0])

    byrid = {p["resourceId"]: p for p in cards}
    jobs2 = set()
    for (rid, path), q in s1[:n2]:
        used = set(map(int, path.split(",")))
        for eid, e in evos.items():
            if eid in used: continue
            if ok(q, e["requirements"], byrid[rid].get("versionId")):
                jobs2.add((rid, path + "," + ",".join([str(eid)] * REPEAT.get(eid, 1))))
    s2 = [(j, q) for j, q in run(sorted(jobs2), "stage2") if q]

    allc = sorted(s1 + s2, key=lambda r: -top(r[1])[1][0])
    jobs3 = set()
    for (rid, path), q in allc[:600]:
        pos = top(q)[0]
        if pos in ROLESPP:
            jobs3.add((rid, f"{path},{ROLESPP[pos]}"))
    s3 = [(j, q) for j, q in run(sorted(jobs3), "stage3") if q]

    FG = futgg_bulk.prices()[0]
    rows = []
    for (rid, path), q in s1 + s2 + s3:
        pos, (meta, role) = top(q)
        names = [evos[int(x)]["name"] if int(x) in evos else ("Roles++" if int(x) in ROLESPP.values() else x) for x in path.split(",")]
        srcs = sorted({(evos[int(x)].get("source") or {}).get("type") or ("coins" if evos[int(x)].get("cost") else "free/other")
                       for x in path.split(",") if int(x) in evos})
        p = byrid[rid]
        rows.append({"meta": meta, "pos": pos, "role": role, "name": p["name"], "rating": p["rating"], "version": p.get("versionId"),
                     "rid": rid, "path": path, "chain": " + ".join(names), "sources": srcs, "price": FG.get(rid),
                     "untradeable": p.get("untradeable")})
    rows.sort(key=lambda r: -r["meta"])
    json.dump(rows, open(os.path.join(OUT, "evo_chains.json"), "w", encoding="utf8"), ensure_ascii=False)
    seen = set()
    for r in rows:
        k = (r["name"], r["rating"], r["version"])
        if k in seen: continue
        seen.add(k)
        print(f"{r['meta']:>6} {r['pos']:<3} {r['role']:<18} | {r['name']} {r['rating']} v{r['version']} | {r['price']} | {r['chain']} | {r['sources']}")
        if len(seen) >= 30: break


if __name__ == "__main__":
    main()
