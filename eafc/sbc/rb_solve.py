"""Cheapest squad for a club/nation SBC (Red Bull style, bronzes allowed). Forked from flash_solve.py.

Original: cheapest squad for a nation-block flash SBC: owned spare plain golds first, then live fut.gg-priced market fillers.

  python flash_solve.py <easysbc_club.json> --form 3-5-2 --nation 4 --leaguemax 5 --leagues 2 --gold 7 --chem 24
Read-only. Owned cost = 0.9 x Item Score. Never uses protected, 84+, special or TOTW owned cards.
"""
import collections, concurrent.futures as cf, json, sys, time
import pulp
import fifa_check as f, futgg_bulk

PROTECT = ("carreras", "hutton", "adams", "mamardashvili", "luany", "noelia")
IS = {75: 90, 76: 100, 77: 120, 78: 140, 79: 160, 80: 180, 81: 280, 82: 340, 83: 410}
def arg(k, d): return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d

def get(path):
    for i in range(4):
        try: return f.easy(path)
        except Exception: time.sleep(1 + i)
    return None

base = get("base-data")
form = next(x for x in base["formations"] if x["label"] == arg("--form", "3-5-2"))["positions"][:11]
price, _ = futgg_bulk.prices()
club = json.load(open(sys.argv[1], encoding="utf8"))
rids = [c["resourceId"] for c in club if not c.get("sbcStorage")]
owned = []
for p in cf.ThreadPoolExecutor(8).map(lambda r: get(f"players/{r}"), rids):
    if p and p["versionId"] == 0 and p["rating"] <= 83 and not any(x in (p.get("name") or "").lower() for x in PROTECT):
        owned.append({**p, "cost": 0.9 * IS.get(p["rating"], 50), "own": True})
seen = {p["resourceId"] for p in owned}
def pages(pos):
    first = get(f"players?position={pos}&page=1")
    rest = cf.ThreadPoolExecutor(6).map(lambda n: get(f"players?position={pos}&page={n}"), range(2, first["totalPages"] + 1))
    return [p for pg in [first, *rest] if pg for p in pg["players"]]
market = {}
for pos in set(form):
    for p in pages(pos):
        c = price.get(p["resourceId"], 0)
        if p["versionId"] in (0, 1) and int(arg("--minrating", 45)) <= p["rating"] <= 83 and c > 0 and p["resourceId"] not in seen and not p.get("isSbcPlayer"):
            market[p["resourceId"]] = {**p, "cost": c, "own": False}
NEED = {int(c) for c in arg("--needclub", "").split(",") if c}
# keep the cheapest few per (nation, league, position) so the model stays small
best = collections.defaultdict(list)
for p in market.values():
    for pos in set(p["possiblePositions"]) & set(form):
        best[p["clubId"], pos].append(p)
keep = {p["resourceId"]: p for v in best.values() for p in sorted(v, key=lambda q: q["cost"])[:2]}
ps = owned + list(keep.values())
print(len(owned), "owned spare,", len(ps) - len(owned), "market candidates", file=sys.stderr)

M = pulp.LpProblem("flash", pulp.LpMinimize)
slots = list(range(11))
x = {(i, s): pulp.LpVariable(f"x{i}_{s}", cat="Binary") for i, p in enumerate(ps) for s in slots if form[s] in p["possiblePositions"]}
y = {i: pulp.lpSum(v for (j, _), v in x.items() if j == i) for i in range(len(ps))}
for s in slots: M += pulp.lpSum(v for (_, t), v in x.items() if t == s) == 1
for i in y: M += y[i] <= 1
for a in {p["assetId"] for p in ps}: M += pulp.lpSum(y[i] for i, p in enumerate(ps) if p["assetId"] == a) <= 1
M += pulp.lpSum(y[i] for i, p in enumerate(ps) if p["rating"] >= 75) >= int(arg("--gold", 0))
need = {int(c) for c in arg("--needclub", "").split(",") if c}
if need: M += pulp.lpSum(y[i] for i, p in enumerate(ps) if p["clubId"] in need) >= 1
cl = {c: pulp.lpSum(y[i] for i, p in enumerate(ps) if p["clubId"] == c) for c in {p["clubId"] for p in ps}}
pc = {c: pulp.LpVariable(f"pc{c}", cat="Binary") for c in cl}
M += pulp.lpSum(pc.values()) >= 1
for c in cl: M += cl[c] >= int(arg("--clubmin", 0)) * pc[c]
lg = {l: pulp.lpSum(y[i] for i, p in enumerate(ps) if p["leagueId"] == l) for l in {p["leagueId"] for p in ps}}
used = {l: pulp.LpVariable(f"u{l}", cat="Binary") for l in lg}
for l in lg:
    M += lg[l] <= int(arg("--leaguemax", 5))
    M += used[l] <= lg[l]
M += pulp.lpSum(used.values()) >= int(arg("--leagues", 1))
nat = {n: pulp.lpSum(y[i] for i, p in enumerate(ps) if p["countryId"] == n) for n in {p["countryId"] for p in ps}}
pick = {n: pulp.LpVariable(f"n{n}", cat="Binary") for n in nat}
M += pulp.lpSum(pick.values()) >= 1
for n in nat: M += nat[n] >= int(arg("--nation", 1)) * pick[n]
nu = {n: pulp.LpVariable(f"nu{n}", cat="Binary") for n in nat}
for n in nat: M += nat[n] <= 11 * nu[n]
M += pulp.lpSum(nu.values()) <= int(arg("--maxnations", 99))
nmin = {n: pulp.LpVariable(f"nm{n}", cat="Binary") for n in nat}
for n in nat: M += nmin[n] <= nat[n]
M += pulp.lpSum(nmin.values()) >= int(arg("--minnations", 1))
for c in cl: M += cl[c] <= int(arg("--clubmax", 11))
lmin = {l: pulp.LpVariable(f"lm{l}", cat="Binary") for l in lg}
for l in lg: M += lg[l] >= int(arg("--leaguemin", 0)) * lmin[l]
M += pulp.lpSum(lmin.values()) >= 1
LV = {"clubId": [2, 5, 8], "countryId": [2, 5, 8], "leagueId": [3, 5, 8]}
thr = {}
for key, lv in LV.items():
    for val in {p[key] for p in ps}:
        cnt = pulp.lpSum(y[i] for i, p in enumerate(ps) if p[key] == val)
        zs = []
        for t in lv:
            z = pulp.LpVariable(f"z{key}{val}_{t}", cat="Binary"); M += cnt >= t * z; zs.append(z)
        thr[key, val] = pulp.lpSum(zs)
ch = {}
for i, p in enumerate(ps):
    c = pulp.LpVariable(f"c{i}", 0, 3)
    M += c <= 3 * y[i]
    M += c <= thr["clubId", p["clubId"]] + thr["countryId", p["countryId"]] + thr["leagueId", p["leagueId"]]
    ch[i] = c
M += pulp.lpSum(ch.values()) >= int(arg("--chem", 24))
M += pulp.lpSum(p["cost"] * y[i] for i, p in enumerate(ps))
M.solve(pulp.HiGHS(msg=False, timeLimit=float(arg("--secs", 120))))
print(pulp.LpStatus[M.status])
names = {"c": {r["id"]: r["name"] for r in base["managerData"]["countries"]}, "l": {r["id"]: r["name"] for r in base["managerData"]["leagues"]}}
out, buy = [], 0
for (i, s), v in sorted(x.items(), key=lambda kv: kv[0][1]):
    if (v.value() or 0) > 0.5:
        p = ps[i]; buy += 0 if p["own"] else p["cost"]
        out.append({"pos": form[s], "name": p.get("name"), "rating": p["rating"], "own": p["own"], "price": None if p["own"] else p["cost"],
                    "chem": round(ch[i].value()), "nation": names["c"].get(p["countryId"]), "league": names["l"].get(p["leagueId"]), "rid": p["resourceId"]})
        print(f"  {form[s]:4} {p.get('name'):28} {p['rating']} {'OWNED' if p['own'] else 'BUY ' + str(p['cost']):>10} chem {round(ch[i].value())} | {out[-1]['nation']} | {out[-1]['league']}")
print("chem", sum(o["chem"] for o in out), "| buys", buy, "coins")
json.dump(out, open(arg("--out", "flash.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
