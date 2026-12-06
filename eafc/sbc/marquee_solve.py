"""Cheapest legal squads for the Nov 19 Marquee Matchups set (4 challenges), solved jointly.

  python marquee_solve.py <easysbc_club.json> <futbin_club.json> [--secs 300] [--out file.json]

Owned pool: plain (versionId 0/1), rated 83 or lower, max meta under 90, not in Adam's protect list.
Cost of an owned untradeable card = 0.9 x Item Score; a buy costs its price (EasySBC estimate, re-check on FUTBIN).
Buys come only from the clubs the challenges name, plus cheap plain cards from the leagues that link them.
PuLP + HiGHS. Read-only: never submits anything.
"""
import collections
import concurrent.futures as cf
import json
import sys
import time

import pulp

import fifa_check as f

SCORE = {75: 100, 76: 100, 77: 120, 78: 140, 79: 160, 80: 180, 81: 280, 82: 340, 83: 410}
PROTECT = {"carreras", "hutton", "adams", "mamardashvili"}  # 90+ CB; Goldfish US pair; Liverpool Gallery card
TH = {"countryId": (2, 5, 8), "leagueId": (3, 5, 8), "clubId": (2, 5, 8)}
LEGS = {
    169: dict(form="f433", clubs={65, 66}, need=1, chem=14),
    170: dict(form="f352", clubs={131681, 111657}, need=1, chem=18),
    171: dict(form="f4141", clubs={481, 449}, need=2, chem=22, tr=75),
    172: dict(form="f442", clubs={9, 11}, need=2, chem=26, tr=76),
}


def arg(flag, default=""):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def get(path):
    for i in range(4):
        try:
            return f.easy(path)
        except Exception:  # noqa: BLE001
            time.sleep(1 + 2 * i)
    return None


def main():
    base = f.easy("base-data")
    forms = {x["id"]: x["positions"][:11] for x in base["formations"]}
    club = json.load(open(sys.argv[1], encoding="utf8"))
    club = club if isinstance(club, list) else club.get("players")
    fut = {(p["name"], p["rating"]) for p in json.load(open(sys.argv[2], encoding="utf8"))["players"]}
    full = {c["resourceId"]: c for c in club if "rating" in c}
    missing = [c["resourceId"] for c in club if "rating" not in c]
    for rid, prof in zip(missing, cf.ThreadPoolExecutor(6).map(lambda r: get(f"players/{r}"), missing)):
        if prof:
            full[rid] = {**prof, "untradeable": True, "sbcStorage": False}
    owned = []
    for rid, p in full.items():
        name = (p.get("displayName") or p.get("name") or "").lower()
        if p.get("versionId") not in (0, 1) or p["rating"] > 83 or p.get("sbcStorage") or not p.get("untradeable", True):
            continue
        if any(k in name for k in PROTECT):
            continue
        meta = max((m["metaRating"] for m in (get(f"players/{rid}") or {}).get("metaRatings", []) if m["chemistry"] == 3), default=0) if p["rating"] >= 80 else 0
        if meta >= 90:
            continue
        owned.append(dict(id=f"own{rid}", rid=rid, name=p.get("displayName") or p.get("name"), rating=p["rating"],
                          pos=p["possiblePositions"], countryId=p["countryId"], leagueId=p["leagueId"], clubId=p["clubId"],
                          asset=p["assetId"], cost=0.9 * SCORE.get(p["rating"], 20 if p["rating"] < 75 else 100), src="CLUB"))
    print(len(owned), "owned cards eligible", file=sys.stderr)
    want_clubs = set().union(*(L["clubs"] for L in LEGS.values()))
    buys, seen = [], set()
    for cid in sorted(want_clubs):
        for page in (1, 2, 3):
            r = get(f"players?club={cid}&page={page}")
            for p in (r or {}).get("players", []):
                price = (p.get("priceInfo") or {}).get("displayPrice") or p.get("price") or 0
                if p["versionId"] not in (0, 1) or not price or p["resourceId"] in seen:
                    continue
                seen.add(p["resourceId"])
                buys.append(dict(id=f"buy{p['resourceId']}", rid=p["resourceId"], name=p["name"], rating=p["rating"], pos=p["possiblePositions"],
                                 countryId=p["countryId"], leagueId=p["leagueId"], clubId=p["clubId"], asset=p["assetId"],
                                 cost=max(price, int(arg("--silver", "700")) if p["rating"] < 75 else int(arg("--gold", "650"))), price=price, src="BUY"))
    if "--futgg" in sys.argv:  # fut.gg's bulk PC price file: matched what Adam saw in game on Nov 19, unlike EasySBC
        import futgg_bulk
        table, stamp = futgg_bulk.prices()
        print(f"fut.gg PC prices, published {(time.time() - stamp) / 60:.0f} min ago", file=sys.stderr)
        for b in buys:
            b["price"] = b["cost"] = table.get(b["rid"]) or 0
        buys = [b for b in buys if b["price"]]
    if "--live" in sys.argv:  # replace EasySBC estimates with live FUTBIN PC prices; drop cards FUTBIN does not list
        import unicodedata

        import futbin

        def norm(t):
            return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()

        live = []
        for cid in sorted(want_clubs):
            rows = futbin.players(club=cid, rating=(60, 84))
            for b in [b for b in buys if b["clubId"] == cid]:
                last = norm(b["name"]).split()[-1]
                hit = [r for r in rows if r["rating"] == b["rating"] and last in norm(r["name"]) and r["price"]]
                if hit:
                    b["price"] = b["cost"] = hit[0]["price"]
                    live.append(b)
        buys = live
    print(len(buys), "buy candidates from the named clubs", file=sys.stderr)
    # --legs 169 --keep sol.json: re-solve some challenges, leaving cards placed in the other challenges of sol.json alone
    # --ban "gill,name": never use these cards
    ban = [b.strip().lower() for b in arg("--ban").split(",") if b.strip()]
    only = {int(v) for v in arg("--legs").split(",") if v.strip()}
    if only:
        for L in [L for L in LEGS if L not in only]:
            del LEGS[L]
    if arg("--keep"):
        kept = {(r["name"], r["rating"]) for L, rows in json.load(open(arg("--keep"), encoding="utf8")).items() if int(L) not in only for r in rows}
        owned = [p for p in owned if (p["name"], p["rating"]) not in kept]
        buys = [p for p in buys if (p["name"], p["rating"]) not in kept]
    # --price "hernández=1100,name=price": prices Adam saw in game override every other source
    for pair in [x for x in arg("--price").split(",") if "=" in x]:
        key, val = pair.split("=")
        for b in buys:
            if key.strip().lower() in b["name"].lower():
                b["price"] = b["cost"] = int(val)
    owned = [p for p in owned if not any(b in p["name"].lower() for b in ban)]
    buys = [p for p in buys if not any(b in p["name"].lower() for b in ban)]
    ps = owned + buys
    M = pulp.LpProblem("marquee", pulp.LpMinimize)
    x, use_any = {}, collections.defaultdict(list)
    for L, spec in LEGS.items():
        slots = forms[spec["form"]]
        used = collections.defaultdict(list)
        for i, p in enumerate(ps):
            for j, s in enumerate(slots):
                if s in p["pos"]:
                    v = pulp.LpVariable(f"x{L}_{i}_{j}", cat="Binary")
                    x[L, i, j] = v
                    used[i].append(v)
        for j in range(11):
            M += pulp.lpSum(v for (LL, i, jj), v in x.items() if LL == L and jj == j) == 1
        u = {i: pulp.lpSum(v) for i, v in used.items()}
        for i in u:
            use_any[i].append(u[i])
        for a in {ps[i]["asset"] for i in u}:
            M += pulp.lpSum(u[i] for i in u if ps[i]["asset"] == a) <= 1
        cnt = {k: collections.defaultdict(list) for k in TH}
        for i in u:
            for k in TH:
                cnt[k][ps[i][k]].append(u[i])
        y = {}
        for k in TH:
            for val, us in cnt[k].items():
                for t, th in enumerate(TH[k]):
                    z = pulp.LpVariable(f"y{L}_{k}_{val}_{t}", cat="Binary")
                    M += th * z <= pulp.lpSum(us)
                    y[k, val, t] = z
        chem = []
        for i in u:
            c = pulp.LpVariable(f"c{L}_{i}", 0, 3, cat="Integer")
            M += c <= 3 * u[i]
            M += c <= pulp.lpSum(y[k, ps[i][k], t] for k in TH for t in range(3))
            chem.append(c)
        M += pulp.lpSum(chem) >= spec["chem"]
        M += pulp.lpSum(u[i] for i in u if ps[i]["clubId"] in spec["clubs"]) >= spec["need"]
        if arg("--maxbuys"):
            M += pulp.lpSum(u[i] for i in u if ps[i]["src"] == "BUY") <= int(arg("--maxbuys"))
        if "tr" in spec:
            M += pulp.lpSum(ps[i]["rating"] * u[i] for i in u) >= 11 * spec["tr"]
        M += pulp.lpSum(u[i] for i in u if ps[i]["rating"] < 65) == 0  # min silver everywhere
        if L in (169, 170):
            M += pulp.lpSum(u[i] for i in u if ps[i]["rating"] >= 75) >= 1

        def distinct(key, tag):
            zs = []
            for val, us in cnt[key].items():
                z = pulp.LpVariable(f"d{tag}{L}_{val}", cat="Binary")
                M.addConstraint(z <= pulp.lpSum(us))
                zs.append(z)
            return pulp.lpSum(zs)

        def present(key, tag):
            zs = []
            for val, us in cnt[key].items():
                z = pulp.LpVariable(f"p{tag}{L}_{val}", cat="Binary")
                for uu in us:
                    M.addConstraint(uu <= z)
                zs.append(z)
            return pulp.lpSum(zs)

        if L == 169:
            M += present("clubId", "c") <= 5
        if L == 170:
            for us in cnt["clubId"].values():
                M += pulp.lpSum(us) <= 3
            M += distinct("leagueId", "l") >= 3
        if L == 171:
            zs = []
            for val, us in cnt["clubId"].items():
                z = pulp.LpVariable(f"sc{L}_{val}", cat="Binary")
                M += 2 * z <= pulp.lpSum(us)
                zs.append(z)
            M += pulp.lpSum(zs) >= 1
            for us in cnt["leagueId"].values():
                M += pulp.lpSum(us) <= 4
            M += present("countryId", "n") <= 5
        if L == 172:
            for us in cnt["countryId"].values():
                M += pulp.lpSum(us) <= 4
            M += distinct("clubId", "c") >= 3
            M += present("leagueId", "l") <= 6
    for i, us in use_any.items():
        M += pulp.lpSum(us) <= 1
    M += pulp.lpSum(ps[i]["cost"] * v for (L, i, j), v in x.items())
    M.solve(pulp.HiGHS(msg=False, timeLimit=float(arg("--secs", "300"))))
    print(pulp.LpStatus[M.status], "cost", round(pulp.value(M.objective) or 0))
    out = {}
    for L, spec in LEGS.items():
        slots = forms[spec["form"]]
        rows = sorted(((j, ps[i]) for (LL, i, j), v in x.items() if LL == L and (v.value() or 0) > 0.5), key=lambda t: t[0])
        out[L] = [dict(pos=slots[j], name=p["name"], rating=p["rating"], src=p["src"], price=p.get("price"), clubId=p["clubId"]) for j, p in rows]
        print(f"== {L} {spec['form']}  buys {sum(r['src'] == 'BUY' for r in out[L])}")
        for r in out[L]:
            print(f"   {r['pos']:4} {r['name']:30} {r['rating']}  {r['src']}{'  ' + str(r['price']) if r['src'] == 'BUY' else ''}")
    if arg("--out"):
        json.dump(out, open(arg("--out"), "w", encoding="utf8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
