"""Best starting XI from the club for each formation, scored by FUTBIN rating with chemistry.

  python xi_planner.py [--chem-weight 1.5] [--use-loans]

Chemistry follows solve.py (verified 2026-09-27) plus one unverified rule: an in-position Hero
has 3 chem and counts twice for its league. Positions are the main position plus alternatives.
"""
import json
import os
import sys
from collections import Counter

from solve import CLUB, LEAGUE, NATION, steps

HERE = os.path.dirname(os.path.abspath(__file__))
FORMATIONS = {
    "4-2-3-1": "GK RB CB CB LB CDM CDM CAM CAM CAM ST",
    "4-3-3": "GK RB CB CB LB CM CM CM RW LW ST",
    "4-4-2": "GK RB CB CB LB RM CM CM LM ST ST",
    "4-1-2-1-2": "GK RB CB CB LB CDM CM CM CAM ST ST",
    "4-2-2-2": "GK RB CB CB LB CDM CDM CAM CAM ST ST",
    "3-5-2": "GK CB CB CB CDM CDM RM LM CAM ST ST",
}


def fits(p, slot):
    return slot == p["pos"] or slot in p["alts"]


def is_hero(p):
    return p["club"] == "HERO"


def chem(squad, slots):
    on = [p for p, s in zip(squad, slots) if fits(p, s)]
    icons = sum(p["league"] == "Icons" for p in on)
    heroes = Counter(p["league"] for p in on if is_hero(p))
    cl, na, le = (Counter(p[k] for p in on) for k in ("club", "nation", "league"))
    out = []
    for p, s in zip(squad, slots):
        if not fits(p, s):
            out.append(0)
        elif p["league"] == "Icons" or is_hero(p):
            out.append(3)
        else:
            out.append(min(3, steps(cl[p["club"]], CLUB) + steps(na[p["nation"]], NATION)
                           + steps(le[p["league"]] + icons + heroes[p["league"]], LEAGUE)))
    return out


def value(p):
    return p["futbin"] if p["futbin"] else p["rating"]  # keepers have no FUTBIN rating


def score(squad, slots, w):
    c = chem(squad, slots)
    return sum(value(p) if fits(p, s) else 0 for p, s in zip(squad, slots)) + w * sum(c)


def best_xi(players, slots, w, start=None):
    squad, used = list(start or []), {p["name"] for p in start or []}
    if not squad:
        for s in slots:  # greedy start: best available rating for each slot
            pick = max((p for p in players if fits(p, s) and p["name"] not in used), key=value, default=None)
            if pick is None:
                return None
            squad.append(pick)
            used.add(pick["name"])
    best = score(squad, slots, w)
    improved = True
    while improved:
        improved = False
        for i in range(len(slots)):
            for p in players:  # bring in a bench player
                if p["name"] in used or not fits(p, slots[i]):
                    continue
                trial = squad[:i] + [p] + squad[i + 1:]
                v = score(trial, slots, w)
                if v > best + 1e-9:
                    used.discard(squad[i]["name"])
                    used.add(p["name"])
                    squad, best, improved = trial, v, True
            for j in range(i + 1, len(slots)):  # swap two starters
                trial = squad[:]
                trial[i], trial[j] = trial[j], trial[i]
                v = score(trial, slots, w)
                if v > best + 1e-9:
                    squad, best, improved = trial, v, True
    return squad


def load(use_loans=False):
    data = json.load(open(os.path.join(HERE, "club_futbin.json"), encoding="utf-8"))
    notes_path = os.path.join(HERE, "club_notes.json")
    loans = json.load(open(notes_path, encoding="utf-8")).get("loans", []) if os.path.exists(notes_path) else []
    return [p for p in data["players"] if use_loans or not any(n.lower() in p["name"].lower() for n in loans)]


def show(name, slots, squad):
    c = chem(squad, slots)
    print(f"\n{name}: chemistry {sum(c)}/33, average FUTBIN rating {sum(value(p) for p in squad) / 11:.1f}")
    for s, p, k in zip(slots, squad, c):
        print(f"  {s:4} {p['name'][:26]:26} {value(p):5.1f}  chem {k}  ({p['nation']}, {p['league']}, {p['club']})")


def main():
    w = float(sys.argv[sys.argv.index("--chem-weight") + 1]) if "--chem-weight" in sys.argv else 1.5
    players = load("--use-loans" in sys.argv)
    for name, f in FORMATIONS.items():
        squad = best_xi(players, f.split(), w)
        if squad:
            show(name, f.split(), squad)


if __name__ == "__main__":
    main()
