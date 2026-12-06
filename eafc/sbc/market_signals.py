"""Buy and sell signals for Adam's club, from the rules in knowledge-private/eafc/MARKET-RULES.md (v1).

  python market_signals.py            snapshot fut.gg PC prices, then print BUY / WAIT / SELL / HOLD per watched card
  python market_signals.py --no-save  same, without saving a snapshot

Every run saves the full fut.gg PC price table (gzip) to knowledge-private/eafc/prices/, which is our price
history: fut.gg's own history API is behind Cloudflare. Medians need 7 days of snapshots; until then the
price test falls back to the buy window. Squad gains come from best_xi.py runs and are stored in WATCH
(re-measure them after club changes). Read-only: never buys or sells.
"""
import datetime as dt
import glob
import gzip
import json
import os
import statistics
import sys
import time

import futgg_bulk

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(HERE, "..", "..", "knowledge-private", "eafc", "prices")

RULES = {
    "min_meta": 93.0,          # v2 (Adam, Dec 3): 93+ max meta at 3 chem
    "cap_per_million": 100_000,  # v2.2 (Adam, Dec 4): 100k per full 1M coins (1M+ = 100k, 2M+ = 200k, ...)
    "spike": 1.10,             # v2: skip if price is 10%+ above its 7-day median (once history exists)
    "history_days": 7,
}
COINS = 1_485_000            # update when Adam reports a new balance
SPENT_THIS_SEASON = 84_250        # coins spent on squad buys since Season 3 began (Dec 3)

# resourceId: (name, position, meta at 3 chem, solo squad gain, note). Gains measured Dec 3 vs a 90.74 baseline.
WATCH_BUY = {
    # empty: no 93+ card under ~10% of coins that Adam lacks (Dec 3). Add new ones as they appear.
}
# Tradeable cards Adam owns: (name, position, meta, starter?)
WATCH_SELL = {
    252145: ("Nuno Mendes", "LB", 94.27, True),       # KEEP (Adam, Dec 3): collector, not selling
    192119: ("Thibaut Courtois", "GK", 94.29, True),   # KEEP (Adam, Dec 3)
    50579480: ("Thierry Correia", "RB", 93.74, True),  # bought Dec 3, ~24k
    50577478: ("Yui Hasegawa", "CDM", 94.45, True),    # bought Dec 3, ~60k
}


def card_cap():
    return (COINS // 1_000_000) * RULES["cap_per_million"]


def history(rid, days):
    cutoff = time.time() - days * 86400
    out = []
    for fn in sorted(glob.glob(os.path.join(PRICES, "*.json.gz"))):
        with gzip.open(fn, "rt", encoding="utf-8") as fh:
            snap = json.load(fh)
        if snap["published"] >= cutoff and snap["prices"].get(str(rid)):
            out.append(snap["prices"][str(rid)])
    return out


def in_window(kind, now_uk):
    wd, h = now_uk.weekday(), now_uk.hour  # Mon=0
    if kind == "buy":
        return (wd == 4 and h >= 18) or wd in (5, 6)
    return wd in (2, 3) or (wd == 4 and h < 18)


def main():
    table, stamp = futgg_bulk.prices()
    if "--no-save" not in sys.argv:
        os.makedirs(PRICES, exist_ok=True)
        name = time.strftime("%Y-%m-%d-%H%M", time.localtime(stamp)) + ".json.gz"
        with gzip.open(os.path.join(PRICES, name), "wt", encoding="utf-8") as fh:
            json.dump({"published": stamp, "prices": {str(k): v for k, v in table.items() if v}}, fh)
    now_uk = dt.datetime.now(dt.timezone.utc)  # UK is UTC in winter
    snaps = len(glob.glob(os.path.join(PRICES, "*.json.gz")))
    print(f"fut.gg PC prices {time.strftime('%a %d %b %H:%M', time.localtime(stamp))} | {snaps} snapshots | "
          f"card cap {card_cap():,.0f} | "
          f"sell window {'OPEN' if in_window('sell', now_uk) else 'closed'}")
    for rid, (name, pos, meta, gain, note) in WATCH_BUY.items():
        price = table.get(rid) or 0
        hist = history(rid, RULES["history_days"])
        enough = len({round(h) for h in hist}) >= 2 and snaps >= RULES["history_days"]
        why = []
        if meta < RULES["min_meta"]:
            why.append(f"meta under {RULES['min_meta']}")
        if price > card_cap():
            why.append(f"price over the {card_cap():,} per-card cap")
        if gain <= 0 and "fits" not in note:
            why.append("does not fit the full-chem max-meta XI yet")
        if enough and price > statistics.median(hist) * RULES["spike"]:
            why.append(f"price spiking above {RULES['spike']} x 7-day median")
        verdict = "BUY " if not why else "WAIT"
        print(f"  {verdict} {name:24} {pos:3} {meta:6} {price:>8,}  gain {gain:+.2f}  {'; '.join(why) or 'passes'}"
              + (f"  ({note})" if note else ""))
    for rid, (name, pos, meta, starter) in WATCH_SELL.items():
        price = table.get(rid) or 0
        verdict = "HOLD" if starter or meta >= 94 else ("SELL" if in_window("sell", now_uk) else "HOLD")
        print(f"  {verdict} {name:24} {pos:3} {meta:6} {price:>8,}  "
              + ("94+ starter: sell only via a cheaper equal-meta swap (S2)" if verdict == "HOLD" else "surplus, sell window open"))


if __name__ == "__main__":
    main()
