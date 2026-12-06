"""One complete pass: every live stat-changing evo x every qualifying card in the game, exact EasySBC 3-chem numbers.

  EVO_OUT=<dir> python evo_full.py [--bar 93]

Safe pruning: per evo, a 40-card sample measures the largest 3-chem gain it gives (bound = max gain x 1.5 + 0.5).
A card is skipped only if its 0-chem max meta + 5 (chem ceiling) + bound + 2.2 (Roles++) is below --bar, so no card that
could reach the bar is skipped. Capped "+N up to 87" evos get huge bounds, so every qualifying card is scored.
Then: + Roles++ at the best position for every result within 2.2 of the bar, and a second evo on results within 6.
Progress is appended to evo_full.jsonl (resumable). Results: evo_full_results.json. Read-only.
"""
import concurrent.futures as cf
import json
import os
import random
import sys
import threading
import time

import fifa_check as f
import futgg_bulk
from evo_chains import ok, REPEAT
from evo_scan import ROLESPP, arg

OUT = os.environ.get("EVO_OUT", ".")
LOG = os.path.join(OUT, "evo_full.jsonl")
LOCK = threading.Lock()
DONE = {}


def load():
    if os.path.exists(LOG):
        for line in open(LOG, encoding="utf8"):
            try:
                r = json.loads(line)
                DONE[(r["rid"], r["path"])] = r
            except Exception:  # noqa: BLE001
                pass


def score(rid, path):
    key = (rid, path)
    if key in DONE:
        return DONE[key]
    rec = {"rid": rid, "path": path, "best": None}
    for i in range(5):
        try:
            q = f.easy(f"players/{rid}?v2&evolution-path={path}&type=evo-builder")
            best = {}
            for m in q.get("metaRatings", []):
                if m["chemistry"] == 3:
                    pos = ROLES.get(m["playerRoleId"], ("", ""))[1]
                    if not best.get(pos) or m["metaRating"] > best[pos][0]:
                        best[pos] = [round(m["metaRating"], 2), ROLES[m["playerRoleId"]][0]]
            rec.update(best=best, card={k: q.get(k) for k in ("rating", "attributes", "playStyles", "playStylesPlus", "possiblePositions", "preferredPosition")})
            break
        except Exception as e:  # noqa: BLE001
            if "400" in str(e):
                rec["error"] = "400"
                break
            time.sleep(2 + 3 * i)
    with LOCK:
        DONE[key] = rec
        with open(LOG, "a", encoding="utf8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def top(rec):
    b = rec and rec.get("best")
    return max(((p, v) for p, v in b.items()), key=lambda kv: kv[1][0]) if b else None


def run(jobs, label):
    jobs = [j for j in jobs]
    t0, n, out = time.time(), len(jobs), []
    todo = sum(1 for j in jobs if j not in DONE)
    print(f"{label}: {n} jobs, {todo} new", flush=True)
    with cf.ThreadPoolExecutor(int(os.environ.get('EVO_THREADS', 8))) as ex:
        for i, r in enumerate(ex.map(lambda j: score(*j), jobs), 1):
            out.append(r)
            if i % 500 == 0 or i == n:
                el = time.time() - t0
                print(f"{label} [{'#' * (20 * i // max(n, 1)):<20}] {i}/{n} ETA {el / i * (n - i) / 60:.0f} min", flush=True)
    return out


def main():
    global ROLES
    bar = float(arg("--bar", 93))
    ROLES = {r["id"]: (r["name"], r.get("position")) for r in f.easy("base-data")["playerRoles"]}
    load()
    d = f.easy("evolutions")
    evos = {e["id"]: e for e in d["evolutions"] + d["activeEvolutions"]
            if not e.get("expired") and e.get("endTime", 0) > time.time() and e.get("rewardCategories") != "Visual Upgrades"
            and e["id"] not in ROLESPP.values()}
    sp = set()
    for e in evos.values():
        if any(r["key"] == "rarity" and "Star Performer" in r["values"] for r in e["requirements"]):
            sp |= {tp["basePlayer"]["versionId"] for tp in e.get("topPlayers") or []}
    vmap = {"Base Hall of FUT": {9}, "Star Performer": sp}
    cards = list(json.load(open(os.path.join(OUT, "catalog_all.json"), encoding="utf8")).values())
    byrid = {p["resourceId"]: p for p in cards}

    def eligible(p, e):
        reqs = [r for r in e["requirements"] if r["key"] != "rarity"]
        rar = [r for r in e["requirements"] if r["key"] == "rarity"]
        return ok(p, reqs, p.get("versionId")) and all(p.get("versionId") in set().union(*[vmap.get(x, set()) for x in r["values"]]) for r in rar)

    elig = {eid: [p for p in cards if eligible(p, e)] for eid, e in evos.items()}
    path_of = {eid: ",".join([str(eid)] * REPEAT.get(eid, 1)) for eid in evos}
    print(f"{len(evos)} evos, {len(cards)} cards, {sum(map(len, elig.values()))} eligible pairs", flush=True)

    # 1. per-evo gain bound from a sample (base card 3-chem best vs evolved)
    random.seed(7)
    samp = {eid: (sorted(el, key=lambda p: -p["metaRating"])[:15] + sorted(el, key=lambda p: p["rating"])[:10] + random.sample(el, min(15, len(el))))
            for eid, el in elig.items() if el}
    base_jobs = sorted({(p["resourceId"], "") for s in samp.values() for p in s})
    for rid, _ in base_jobs:   # base = no evo; "" path gives 400, so use players/<rid>
        pass
    def base_meta(rid):
        k = (rid, "base")
        if k in DONE: return DONE[k]
        for i in range(5):
            try:
                q = f.easy(f"players/{rid}")
                v = max((m["metaRating"] for m in q.get("metaRatings", []) if m["chemistry"] == 3), default=0)
                rec = {"rid": rid, "path": "base", "best": {"*": [round(v, 2), ""]}}
                break
            except Exception:  # noqa: BLE001
                time.sleep(2 + 3 * i); rec = {"rid": rid, "path": "base", "best": None}
        with LOCK:
            DONE[k] = rec
            with open(LOG, "a", encoding="utf8") as fh: fh.write(json.dumps(rec) + "\n")
        return rec
    with cf.ThreadPoolExecutor(int(os.environ.get('EVO_THREADS', 8))) as ex:
        list(ex.map(base_meta, [r for r, _ in base_jobs]))
    run([(p["resourceId"], path_of[eid]) for eid, s in samp.items() for p in s], "sample")
    bound = {}
    for eid, s in samp.items():
        gains = []
        for p in s:
            b, e = DONE.get((p["resourceId"], "base")), DONE.get((p["resourceId"], path_of[eid]))
            if b and b.get("best") and top(e):
                gains.append(top(e)[1][0] - b["best"]["*"][0])
        bound[eid] = max(gains, default=30) * 1.5 + 0.5
    json.dump({str(k): round(v, 2) for k, v in bound.items()}, open(os.path.join(OUT, "evo_full_bounds.json"), "w"))

    # 2. full stage 1 with safe pruning
    jobs = sorted({(p["resourceId"], path_of[eid]) for eid, el in elig.items() for p in el
                   if p["metaRating"] + 5 + bound.get(eid, 30) + 2.2 >= bar})
    s1 = run(jobs, "stage1")

    # 3. Roles++ on results within 2.2 of the bar; second evo on results within 6
    res = [r for r in s1 if top(r)]
    j3 = sorted({(r["rid"], f"{r['path']},{ROLESPP[top(r)[0]]}") for r in res if top(r)[1][0] >= bar - 2.2 and top(r)[0] in ROLESPP})
    j2 = set()
    for r in res:
        if top(r)[1][0] < bar - 6 or not r.get("card"): continue
        card = dict(r["card"]); used = set(map(int, r["path"].split(",")))
        for eid, e in evos.items():
            if eid not in used and eligible({**byrid[r["rid"]], **{k: v for k, v in card.items() if v is not None}}, e):
                j2.add((r["rid"], f"{r['path']},{path_of[eid]}"))
    s2 = run(sorted(j2), "stage2")
    j3 |= {(r["rid"], f"{r['path']},{ROLESPP[top(r)[0]]}") for r in s2 if top(r) and top(r)[1][0] >= bar - 2.2 and top(r)[0] in ROLESPP}
    s3 = run(sorted(j3), "stage3")

    FG = futgg_bulk.prices()[0]
    rows = []
    for r in s1 + s2 + s3:
        t = top(r)
        if not t or t[1][0] < bar: continue
        ids = [int(x) for x in r["path"].split(",")]
        names = [evos[i]["name"] if i in evos else next(k + " Roles++" for k, v in ROLESPP.items() if v == i) for i in ids]
        srcs = sorted({((evos[i].get("source") or {}).get("name") or ("coins/points" if evos[i].get("cost") else "free/other")) for i in ids if i in evos})
        p = byrid[r["rid"]]
        rows.append({"meta": t[1][0], "pos": t[0], "role": t[1][1], "name": p["name"], "rating": p["rating"], "version": p.get("versionId"),
                     "rid": r["rid"], "path": r["path"], "chain": " + ".join(names), "sources": srcs, "price": FG.get(r["rid"]),
                     "matches": sum(evos[i].get("matches") or 0 for i in ids if i in evos)})
    rows.sort(key=lambda r: -r["meta"])
    json.dump(rows, open(os.path.join(OUT, "evo_full_results.json"), "w", encoding="utf8"), ensure_ascii=False, indent=0)
    print(f"DONE: {len(rows)} chains at {bar}+", flush=True)
    seen = set()
    for r in rows:
        k = (r["name"], r["rating"], r["version"])
        if k in seen: continue
        seen.add(k)
        print(f"{r['meta']:>6} {r['pos']:<3} {r['role']:<18} | {r['name']} {r['rating']} v{r['version']} | {r['price']} | {r['chain']} | {r['sources']}")
        if len(seen) >= 40: break


if __name__ == "__main__":
    main()
