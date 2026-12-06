"""Is an evolution worth doing, and what does its currency cost you elsewhere?

  python evo_value.py                 every case in evos.json
  python evo_value.py richards        only cases whose key contains "richards"
  python evo_value.py --no-market     skip the live market-twin lookup (fast, offline-ish)
  python evo_value.py --rid 252145 --path 2717 --pos LB                 a card you own
  python evo_value.py --rid 258168 --path 2913,2725,2900 --pos CB --buy  a card you'd buy first
      (--rid mode reads the exact meta, costs, matches and deadlines from EasySBC itself;
       add --tokens gallery=1000 when the evo is bought as a store item, like the HOF evos)

THE ALGORITHM (Adam, Dec 5): find candidates with evo_best.py, then judge each one here.
  1 meta bar      exact EasySBC builder number, 3 chem, at the position he'd play: 93+
  2 market twin   card + evo coins must beat the cheapest market card with the same or better meta
  3 squad lift    must beat the First-team starter he'd replace (or lift his own slot)
  4 sure win      the worst case (one repeat fails) must still clear the bar or the starter
  5 matches       how many games, and what they ride along with
  6 payment       coins, never FC Points when a coin route exists
  7 deadline      every evo in the path unlocked and applied before its unlockBy; under 48h goes to the top of the questbook
  Tokens: an evo never jumps the top 90+ player in that store's meta queue (players first).

Read the evolved card's 3-chem max meta off the EasySBC evo builder and put it in evos.json with the costs.
For each case this prints the six checks (Dec 5 rules) and, per currency spent, its opportunity cost:
  coins   -> the cheapest tradeable card with the same or better meta at that position (live fut.gg PC price)
  tokens  -> the next card in that store's meta-first queue the same tokens would have bought
  points  -> the coin price of the same item, since FC Points only go on sure wins coins can't buy
Read-only. Never buys or clicks anything in EA.
"""
import json
import os
import sys

import market_signals as ms

HERE = os.path.dirname(os.path.abspath(__file__))
BAR = 93.0          # same bar as market buys (Adam, Dec 3)
TINY = 15_000       # coin-equivalent cost so small that a partial result is still fine

# Weakest First-team starter at each position (EasySBC 3-chem). Update after a re-solve.
STARTERS = {"CB": ("Pacho", 89.2), "RB": ("Szoboszlai", 89.32), "LB": ("Mendes", 94.27), "GK": ("Donnarumma", 89.01),
            "CM": ("Kerimoğlu", 92.55), "CDM": ("Gravenberch", 91.7), "RW": ("Okocha", 87.68), "LW": ("Jota", 87.26),
            "ST": ("Doumbia", 90.33)}

# Token stores in meta-first order (what Adam buys next). bought=True drops an item from the queue.
STORES = {
    "barclaysmen": [("Cole", 750, 92.81, "LB"), ("Lampard", 750, 91.55, "CM"), ("Carvalho", 750, 91.35, "CB"),
                    ("JA Riise", 1000, 91.25, "LB"), ("Čech", 750, 90.71, "GK"), ("Baines", 750, 90.69, "LB"),
                    ("Okocha 89", 1000, 90.34, "RW"), ("Ljungberg", 750, 90.10, "LW")],
    "gallery": [("Valencia", 500, 89.53, "RB")],
}
TOKEN_BALANCE = {"barclaysmen": 200, "gallery": 615}   # Dec 6: Richards bought (FUTBIN); 115 left once the HOF Shield is bought
TOKEN_IDS = {1: "gallery", 2: "champions", 4: "thunderstruck", 5: "barclaysmen"}   # EasySBC eventTokenId
COINS_PER_POINT = {"roles++": 50}   # Roles++: 150 points or 7,500 coins


def queue_cost(currency, amount, evo_meta):
    """What the same tokens buy in meta-first order, and whether the evo outranks it."""
    q = [i for i in STORES.get(currency, []) if i[2] >= 90]   # sub-90 store cards are not on Adam's list
    if not q:
        return f"{amount} {currency} tokens: nothing else in that store you'd buy"
    head, left, gives = q[0], amount, []
    for name, cost, meta, pos in q:          # what the same tokens buy, walking the queue in meta order
        if cost <= left:
            gives.append(f"{name} {meta} {pos}")
            left -= cost
    instead = " + ".join(gives) if gives else f"{round(100 * amount / head[1])}% of {head[0]} {head[2]} {head[3]} ({head[1]})"
    # Adam (Dec 5): tokens go to players first; an evo never jumps the top store player, then slots in by meta.
    rank = f"players first: buy {head[0]} before this evo"
    have = TOKEN_BALANCE.get(currency)
    bal = f" · you hold {have}" if have is not None else ""
    return f"{amount} {currency} tokens instead buy: {instead}{bal} · {rank}"


def twin(pos, meta):
    import fifa_check as f
    import sbc_value as sv
    roles = {r["id"]: (r["name"], r.get("position")) for r in f.easy("base-data")["playerRoles"]}
    return sv.cheapest_match(pos, meta, roles, {})


def judge(key, c, market=True):
    pos, meta, worst = c["pos"], c["meta"], c.get("worst", c["meta"])
    coins = c.get("base_coins", 0) + c.get("coins", 0)
    points = c.get("points", 0)
    tokens = c.get("tokens", {})
    alt_coins = c.get("points_coin_alt")              # coins that would buy the same item instead of points
    starter = STARTERS.get(pos)
    cap = ms.card_cap()

    t = twin(pos, meta) if market else None
    out = [f"\n== {c['name']}  ({pos} {meta}, worst case {worst}, {c.get('matches', 0)} matches)"]
    if c.get("note"):
        out.append(f"   note: {c['note']}")

    checks = []
    checks.append(("1 meta bar", meta >= BAR, f"{meta} vs {BAR}"))
    if t:
        tw = f"cheapest market twin {t[0]} {t[1]} ({t[2]}) at {t[3]:,} coins"
        checks.append(("2 market twin", coins + (alt_coins or 0) < t[3], f"{coins + (alt_coins or 0):,} coins + tokens vs {tw}"))
    else:
        checks.append(("2 market twin", None, "no twin found or --no-market"))
    if starter:
        gain = round(meta - starter[1], 2)
        checks.append(("3 squad lift", gain > 0, f"{'+' if gain > 0 else ''}{gain} over {starter[0]} {starter[1]}"))
    else:
        checks.append(("3 squad lift", None, f"no starter listed for {pos}"))
    worst_ok = worst >= BAR or (starter and worst > starter[1]) or coins + (alt_coins or 0) <= TINY
    checks.append(("4 sure win", bool(worst_ok), f"worst {worst}" + (f" still beats {starter[0]}" if starter and worst > starter[1] else "")))
    if c.get("deadline"):
        left, what = c["deadline"]
        checks.append(("7 deadline", left > 0, f"{what}" + ("  ⚠️ URGENT, under 48h" if 0 < left < 48 else "")))
    checks.append(("5 matches", True, f"{c.get('matches', 0)} matches" + (f", ride along: {c['rides']}" if c.get("rides") else "")))
    pay_ok = not points or bool(alt_coins)   # a coin route exists, so we pay coins
    checks.append(("6 payment", pay_ok, "coins only" if not points else
                   (f"pay {alt_coins:,} coins, not {points} points" if alt_coins else f"{points} points, no coin route: sure-win only")))

    for name, ok, why in checks:
        mark = "✅" if ok else ("❌" if ok is False else "➖")
        out.append(f"   {mark} {name}: {why}")

    out.append("   💸 opportunity cost")
    if coins or alt_coins:
        total = coins + (alt_coins or 0)
        line = f"      coins {total:,} = {round(100 * total / cap) if cap else '?'}% of your {cap:,} per-card cap"
        if t:
            line += f"; the market route to {meta}+ costs {t[3]:,}, so the evo saves {t[3] - total:,}"
        out.append(line)
    for cur, amt in tokens.items():
        out.append("      " + queue_cost(cur, amt, meta))
    if points and not alt_coins:
        out.append(f"      {points} FC Points (real money, no coin route): only because every check passed")

    hard = [ok for name, ok, _ in checks if name[0] in "12467" and ok is not None]
    verdict = "DO IT" if all(hard) else "SKIP"
    short = [tc for tc in tokens if TOKEN_BALANCE.get(tc, 1e9) < tokens[tc]]
    if verdict == "DO IT" and short:
        verdict = f"DO IT once you have {', '.join(f'{tokens[x]} {x}' for x in short)}"
    first = [q[0][0] for cur in tokens for q in [[i for i in STORES.get(cur, []) if i[2] >= 90]] if q]
    if verdict.startswith("DO IT") and first:
        verdict += f", after {', '.join(first)}"
    out.append(f"   ➡️  {verdict}")
    return "\n".join(out)


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def live_case(rid, path, pos, buy):
    """Build a case straight from EasySBC: exact meta, worst case, costs, matches and deadlines."""
    import time
    from datetime import datetime, timedelta, timezone
    import fifa_check as f
    roles = {r["id"]: r.get("position") for r in f.easy("base-data")["playerRoles"]}
    evos = f.easy("evolutions")
    evos = {e["id"]: e for e in (evos if isinstance(evos, list) else evos.get("evolutions", []))}
    ids = [int(x) for x in path.split(",")]

    def meta(p):
        q = f.easy(f"players/{rid}?v2&evolution-path={','.join(map(str, p))}&type=evo-builder") if p else f.easy(f"players/{rid}?v2")
        return round(max(m["metaRating"] for m in q["metaRatings"] if m["chemistry"] == 3 and roles.get(m["playerRoleId"]) == pos), 2), q

    top, card = meta(ids)
    base, _ = meta([])
    reps = [i for i in set(ids) if ids.count(i) > 1]
    worst = top
    if reps:   # worst case: the last run of a repeatable evo doesn't happen
        j = len(ids) - 1 - ids[::-1].index(reps[0])
        worst = meta(ids[:j] + ids[j + 1:])[0]

    coins = points = alt = matches = 0
    tokens, notes, soonest, seen = {}, [], None, set()
    for i in ids:
        e = evos.get(i)
        if not e:
            notes.append(f"evo {i} not live")
            continue
        cost = e.get("cost") or {}
        coins_i, points_i = cost.get("coins", 0), cost.get("points", 0)
        if i not in seen:   # a repeat costs once (one store item), but every run plays its matches
            seen.add(i)
            if coins_i and points_i:
                alt += coins_i; points += points_i
            else:
                coins += coins_i; points += points_i
            for t, amt in (cost.get("tokens") or {}).items():
                k = TOKEN_IDS.get(int(t), f"token{t}")
                tokens[k] = tokens.get(k, 0) + amt
            src = e.get("source") or {}
            if src.get("type") == "objective":
                notes.append(f"{e['name']} needs the '{src['name']}' objective done")
        matches += e.get("matches", 0)
        ub = e.get("unlockBy") or e.get("endTime")
        if ub and (soonest is None or ub < soonest[0]):
            soonest = (ub, e["name"])
    for kv in (arg("--tokens") or "").split(","):
        if "=" in kv:
            k, v = kv.split("=")
            tokens[k] = tokens.get(k, 0) + int(v)
    base_coins = 0
    if buy:
        import futgg_bulk
        fg = futgg_bulk.prices()[0]
        base_coins = fg.get(rid) or fg.get(str(rid)) or 0
    deadline = None
    if soonest:
        hrs = (soonest[0] - time.time()) / 3600
        when = (datetime.fromtimestamp(soonest[0], timezone.utc) - timedelta(hours=6)).strftime("%a %b %d %I:%M %p Austin")
        deadline = (hrs, f"{soonest[1]} must be applied by {when} ({hrs:.0f}h left)")
    name = f"{card.get('cardName') or card.get('name') or rid} {card.get('rating', '')} + path {path}"
    return {"name": name, "pos": pos, "meta": top, "worst": worst, "base_coins": base_coins,
            "coins": coins, "points": points, "points_coin_alt": alt or None, "tokens": tokens, "matches": matches,
            "deadline": deadline,
            "note": f"EasySBC exact, base {base} -> {top} (+{round(top - base, 2)}), {'buy at ' + format(base_coins, ',') + ' (fut.gg)' if buy else 'already owned, or paid with the tokens listed'}"
                    + ("; " + "; ".join(notes) if notes else "")}


def main():
    market = "--no-market" not in sys.argv
    if "--rid" in sys.argv:
        c = live_case(int(arg("--rid")), arg("--path"), arg("--pos"), "--buy" in sys.argv)
        print(f"Coins {ms.COINS:,} · per-card cap {ms.card_cap():,} · bar {BAR}")
        print(judge("live", c, market))
        return
    want = [a.lower() for a in sys.argv[1:] if not a.startswith("--")]
    cases = json.load(open(os.path.join(HERE, "evos.json"), encoding="utf8"))
    print(f"Coins {ms.COINS:,} · per-card cap {ms.card_cap():,} · bar {BAR}")
    for key, c in cases.items():
        if not want or any(w in key for w in want):
            print(judge(key, c, market))


if __name__ == "__main__":
    main()
