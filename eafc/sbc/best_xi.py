"""Best full-chemistry XI from Adam's club: max total EasySBC max meta with every starter on 3 chem.

  python best_xi.py <easysbc_club.json> [--force "Name,Name"] [--ban "Name,Name"] [--form "4-3-1-2"] [--out file.json]
      [--evolve "252145=2717;169721=2925,2925,2725"]   score these cards as evolved (EasySBC evo-builder paths);
                                                        a card not in the club is added, as a planned buy or token card

A PuLP/HiGHS port of knowledge-private/eafc/allpos90-2026-11-03/optimize.py (which needs ortools).
Picks formation, players, positions and the manager's nation and league together. Read-only EasySBC lookups.
"""
import collections
import concurrent.futures as cf
import json
import sys
import time

import pulp

import fifa_check as f

LOANS = {183277, 257001, 211110, 50610428, 248717, 277954, 50593786}
LOAN_NAMES = ("hazard", "chloe kelly", "dybala", "yıldız", "yildiz", "jeltsch", "lukeba", "elia")
LEVELS = {"club": [2, 4, 7], "country": [2, 5, 8], "league": [3, 5, 8]}


def arg(flag, default=""):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


EVOLVE = {}


def profile(rid):
    for i in range(4):
        try:
            if rid in EVOLVE:
                p = f.easy(f"players/{rid}?v2&evolution-path={EVOLVE[rid]}&type=evo-builder")
                p.setdefault("resourceId", rid)
                p["name"] = (p.get("name") or "") + " (evo)"
                return p
            return f.easy(f"players/{rid}")
        except Exception:  # noqa: BLE001
            time.sleep(1 + 2 * i)
    return None


def main():
    base = f.easy("base-data")
    roles = {r["id"]: r for r in base["playerRoles"]}
    styles = base["labels"]["chemstyles"]
    countries = {r["id"]: r["name"] for r in base["managerData"]["countries"]}
    leagues = {r["id"]: r["name"] for r in base["managerData"]["leagues"]}
    parent = {r["id"]: r["id"] for r in base["managerData"]["clubs"]}

    def root(i):
        parent.setdefault(i, i)
        if parent[i] != i:
            parent[i] = root(parent[i])
        return parent[i]

    for c in base["managerData"]["clubs"]:
        for linked in c.get("linkedClubIds", []):
            parent[root(linked)] = root(c["id"])

    def vname(p):
        return base["versionAssets"][str(p["versionId"])]["name"].lower() if str(p["versionId"]) in base["versionAssets"] else "special"

    pe = [x.strip().lower() for x in arg("--pe").split(",") if x.strip()]  # --pe "Hasegawa": Positional Excellence, 3 chem in position, gives no links

    def is_pe(p):
        return any(x in (p.get("name") or "").lower() for x in pe)

    def auto(p):
        v = vname(p)
        return is_pe(p) or "icon" in v or "hero" in v or "hall of fut" in v or p["versionId"] in base["chemistryProfiles"]["playerFullChem"]

    def icon(p):
        return "icon" in vname(p)

    def bonus(p, cat):
        return 0 if is_pe(p) else 1 if auto(p) else base["chemistryProfiles"][cat + "Bonuses"].get(str(p["versionId"]), 1)

    club = json.load(open(sys.argv[1], encoding="utf8"))
    club = club if isinstance(club, list) else club.get("players") or club.get("items")
    ban = [x.strip().lower() for x in arg("--ban").split(",") if x.strip()]
    force = [x.strip().lower() for x in arg("--force").split(",") if x.strip()]
    flagged = any("loan" in c for c in club)  # EasySBC exports flag loans; trust that over name guesses
    rids = [c["resourceId"] for c in club if not c.get("sbcStorage") and not c.get("loan")
            and (flagged or c["resourceId"] not in LOANS)]
    # --buys pool.json: candidate cards to buy, [{resourceId, price, source, display}]; --budget coins; --tokens Barclaysmen tokens
    owned = set(rids)
    buys = {b["resourceId"]: b for b in (json.load(open(arg("--buys"), encoding="utf8")) if arg("--buys") else []) if b["resourceId"] not in owned}
    rids += list(buys)
    for item in arg("--evolve").split(";"):
        if "=" in item:
            r, path = item.split("=")
            EVOLVE[int(r)] = path.strip()
            if int(r) not in rids:
                rids.append(int(r))
    ps = []
    for raw in cf.ThreadPoolExecutor(8).map(profile, dict.fromkeys(rids)):
        if not raw:
            continue
        nm = (raw.get("name") or "").lower()
        if not flagged and any(x in nm for x in LOAN_NAMES) and raw["versionId"] != 0 or any(b in nm for b in ban):
            continue
        p = dict(raw)
        p["linkClub"] = root(p["clubId"])
        p["scores"] = {}
        for m in p["metaRatings"]:
            if m["chemistry"] != 3:
                continue
            rr = roles[m["playerRoleId"]]
            for pos in rr.get("eligiblePositions", [rr["position"]]):
                if pos in p["possiblePositions"] and (pos not in p["scores"] or m["metaRating"] > p["scores"][pos]["metaRating"]):
                    p["scores"][pos] = {**m, "role": rr["name"], "style": styles[str(m["chemstyleId"])]["name"]}
        for pin in arg("--pin").split(","):  # --pin "Luany=ST": that card may only play that position
            if "=" in pin and pin.split("=")[0].strip().lower() in nm:
                p["scores"] = {k: v for k, v in p["scores"].items() if k == pin.split("=")[1].strip().upper()}
        if p["scores"]:
            ps.append(p)
    print(len(ps), "cards loaded", file=sys.stderr)

    want = arg("--form")
    forms = {x["label"]: x["positions"][:11] for x in base["formations"] if not want or x["label"] in want.split("|")}
    if "--allow5" not in sys.argv:  # Adam plays 3 or 4 at the back, never 5 (default since Dec 4)
        forms = {k: v for k, v in forms.items() if sum(q in ("CB", "LB", "RB", "LWB", "RWB") for q in v) < 5}
    positions = {q for ff in forms.values() for q in ff}
    M = pulp.LpProblem("xi", pulp.LpMaximize)
    fs = {k: pulp.LpVariable(f"f{n}", cat="Binary") for n, k in enumerate(forms)}
    M += pulp.lpSum(fs.values()) == 1
    x = {(i, pos): pulp.LpVariable(f"x{i}_{pos}", cat="Binary") for i, p in enumerate(ps) for pos in p["scores"] if pos in positions}
    y = {i: pulp.lpSum(v for (j, _), v in x.items() if j == i) for i in range(len(ps))}
    for i in y:
        M += y[i] <= 1
    for pos in positions:
        M += pulp.lpSum(v for (_, s), v in x.items() if s == pos) == pulp.lpSum(collections.Counter(forms[k])[pos] * v for k, v in fs.items())
    for a in {p["assetId"] for p in ps}:
        M += pulp.lpSum(y[i] for i, p in enumerate(ps) if p["assetId"] == a) <= 1
    for name in force:
        M += pulp.lpSum(y[i] for i, p in enumerate(ps) if name in (p.get("name") or "").lower()) == 1
    mn = {n: pulp.LpVariable(f"mn{n}", cat="Binary") for n in {p["countryId"] for p in ps}}
    ml = {l: pulp.LpVariable(f"ml{l}", cat="Binary") for l in {p["leagueId"] for p in ps} if l != 2118}
    M += pulp.lpSum(mn.values()) == 1
    if arg("--mgr-nation"):  # --mgr-nation France: only a manager nationality that surely exists in the manager's league
        M += pulp.lpSum(v for k, v in mn.items() if countries.get(k) == arg("--mgr-nation")) == 1
    M += pulp.lpSum(ml.values()) == 1
    if arg("--mgr-league"):  # --mgr-league "Ligue 1": only a manager league Adam owns
        M += pulp.lpSum(v for k, v in ml.items() if arg("--mgr-league").lower() in leagues.get(k, "").lower()) == 1
    icons = pulp.lpSum(y[i] for i, p in enumerate(ps) if icon(p))
    thr = {}
    for cat, key in (("club", "linkClub"), ("country", "countryId"), ("league", "leagueId")):
        for value in {p[key] for p in ps}:
            count = pulp.lpSum(bonus(p, cat) * y[i] for i, p in enumerate(ps)
                               if p[key] == value and not (cat == "club" and auto(p)) and not (cat == "league" and icon(p)))
            if cat == "country":
                count += mn.get(value, 0)
            if cat == "league":
                count += icons + ml.get(value, 0)
            zs = []
            for t in LEVELS[cat]:
                z = pulp.LpVariable(f"z_{cat}_{value}_{t}", cat="Binary")
                M += count >= t * z  # a threshold can only be claimed when the count reaches it
                zs.append(z)
            thr[cat, value] = pulp.lpSum(zs)
    for i, p in enumerate(ps):
        if not auto(p):  # every starter must reach 3 chemistry
            M += thr["club", p["linkClub"]] + thr["country", p["countryId"]] + thr["league", p["leagueId"]] >= 3 * y[i]
    # --bonus90 N: add N points for every starter at 90+ max meta in his slot (N=100 maximizes the count of 90+ starters first)
    b90 = float(arg("--bonus90", "0"))
    M += pulp.lpSum((p["scores"][pos]["metaRating"] + (b90 if p["scores"][pos]["metaRating"] >= 90 else 0)) * v for (i, pos), v in x.items() for p in [ps[i]])
    for spec in [x for x in arg("--min-league").split(",") if ":" in x]:  # --min-league "13:7": at least 7 starters from league 13
        lg, k = (int(v) for v in spec.split(":"))
        M += pulp.lpSum(y[i] for i, p in enumerate(ps) if p["leagueId"] == lg) >= k
    if buys:
        coin = lambda p: buys[p["resourceId"]]["price"] if p["resourceId"] in buys and buys[p["resourceId"]]["source"] == "market" else 0
        tok = lambda p: (buys[p["resourceId"]].get("display") or 0) if p["resourceId"] in buys and buys[p["resourceId"]]["source"] == "tokens" else 0
        M += pulp.lpSum(coin(p) * y[i] for i, p in enumerate(ps)) <= float(arg("--budget", "0"))
        M += pulp.lpSum(tok(p) * y[i] for i, p in enumerate(ps)) <= float(arg("--tokens", "0"))
        M += pulp.lpSum(y[i] for i, p in enumerate(ps) if p["resourceId"] in buys and buys[p["resourceId"]]["source"] not in ("market", "tokens")) == 0
    M.solve(pulp.HiGHS(msg=False, timeLimit=float(arg("--secs", "600"))))
    status = pulp.LpStatus[M.status]
    sel = [(i, pos) for (i, pos), v in x.items() if (v.value() or 0) > 0.5]
    form = next(k for k, v in fs.items() if (v.value() or 0) > 0.5)
    n = next(k for k, v in mn.items() if (v.value() or 0) > 0.5)
    l = next(k for k, v in ml.items() if (v.value() or 0) > 0.5)
    chosen = [ps[i] for i, _ in sel]
    squad = []
    for i, pos in sel:
        p = ps[i]
        counts = {
            "club": sum(bonus(q, "club") for q in chosen if q["linkClub"] == p["linkClub"] and not auto(q)),
            "country": sum(bonus(q, "country") for q in chosen if q["countryId"] == p["countryId"]) + int(n == p["countryId"]),
            "league": sum(bonus(q, "league") for q in chosen if q["leagueId"] == p["leagueId"] and not icon(q)) + sum(icon(q) for q in chosen) + int(l == p["leagueId"]),
        }
        chem = 3 if auto(p) else min(3, sum(counts[k] >= t for k in LEVELS for t in LEVELS[k]))
        m = p["scores"][pos]
        squad.append({"pos": pos, "name": p["name"], "rating": p["rating"], "meta": round(m["metaRating"], 2), "role": m["role"], "style": m["style"],
                      "chem": chem, "version": vname(p), "buy": (lambda b: b and (f"{b['price']:,} coins" if b["source"] == "market" else f"{b.get('display')} tokens"))(buys.get(p["resourceId"])), "nation": countries.get(p["countryId"]), "league": leagues.get(p["leagueId"]), "links": counts})
    order = forms[form]
    squad.sort(key=lambda s: order.index(s["pos"]))
    out = {"status": status, "formation": form, "managerNation": countries[n], "managerLeague": leagues[l], "chem": sum(s["chem"] for s in squad),
           "mean": round(sum(s["meta"] for s in squad) / 11, 3), "squad": squad}
    if arg("--out"):
        json.dump(out, open(arg("--out"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(status, form, "| manager", out["managerNation"], "/", out["managerLeague"], "| chem", out["chem"], "| mean", out["mean"])
    for s in squad:
        print(f"  {s['pos']:4} {s['name']:28} {s['rating']} {s['meta']:6} {s['role']:22} {s['style']:10} chem {s['chem']} | {s['nation']} | {s['league']} | {s['version']}" + (f"  << BUY {s['buy']}" if s.get("buy") else ""))


if __name__ == "__main__":
    main()
