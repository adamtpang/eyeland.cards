"""Independent check of a marquee_solve.py solution: chemistry per player and every requirement, per challenge."""
import collections
import json
import sys
import urllib.parse

import fifa_check as f

sol = json.load(open(sys.argv[1], encoding="utf8"))
names = {c["id"]: c["name"] for c in f.easy("base-data")["managerData"]["clubs"]}
TH = {"countryId": (2, 5, 8), "leagueId": (3, 5, 8), "clubId": (2, 5, 8)}
cache = {}


def card(name, rating, club_id):
    key = (name, rating, club_id)
    if key not in cache:
        hits = [p for p in f.easy("players?search=" + urllib.parse.quote(name) + "&page=1")["players"]
                if p["rating"] == rating and p["clubId"] == club_id and p["versionId"] in (0, 1)]
        cache[key] = hits[0]
    return cache[key]


ok = True
for leg, rows in sol.items():
    ps = [card(r["name"], r["rating"], r["clubId"]) for r in rows]
    cnt = {k: collections.Counter(p[k] for p in ps) for k in TH}
    chem = []
    for r, p in zip(rows, ps):
        on = r["pos"] in p["possiblePositions"]
        c = min(3, sum(cnt[k][p[k]] >= t for k in TH for t in TH[k])) if on else 0
        chem.append(c)
    tr = sum(p["rating"] for p in ps) / 11
    print(f"== {leg}: chem {sum(chem)}, average rating {tr:.2f}, clubs {len(cnt['clubId'])}, leagues {len(cnt['leagueId'])}, nations {len(cnt['countryId'])}")
    print("   max per club", max(cnt["clubId"].values()), "| max per league", max(cnt["leagueId"].values()), "| max per nation", max(cnt["countryId"].values()))
    print("   named clubs:", [(r["name"], names.get(p["clubId"])) for r, p in zip(rows, ps) if p["clubId"] in (65, 66, 131681, 111657, 481, 449, 9, 11)])
    print("   chem by player:", [(r["name"].split()[-1], c) for r, c in zip(rows, chem)])
    print("   min rating", min(p["rating"] for p in ps), "| golds", sum(p["rating"] >= 75 for p in ps))
