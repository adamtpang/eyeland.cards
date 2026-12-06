"""Bang for buck of every live player SBC, for Adam's squad.

  python sbc_value.py

For each player SBC: the slot in the current XI where the card gains most, meta gained per 100k coins, and the
cheapest tradeable market card that matches its max meta in that slot. Read-only EasySBC lookups; prices are
EasySBC PC estimates, not live listings.
"""
import concurrent.futures as cf
import json
import time

import fifa_check as f
import market_alt as ma

# Weakest current starter per slot type in the 3-4-2-1 Best XI (EasySBC 3-chem max meta, Nov 11 solve).
# Weakest current starter per slot in the 5-2-3 Best XI (89.76, Nov 19 night solve on the FUTBIN-rebuilt club).
SLOTS = {"GK": ("Oblak", 92.78), "RB": ("Llorente", 89.82), "LB": ("Calafiori", 90.30), "CB": ("Carreras", 90.05),
         "CM": ("Riise", 88.52), "RW": ("Diomande", 88.94), "LW": ("Barcola", 85.19), "ST": ("Adeyemi", 88.45)}
import futgg_bulk
FG = futgg_bulk.prices()[0]


def by_pos(p, roles):
    best = {}
    for m in p.get("metaRatings", []):
        if m["chemistry"] == 3:
            pos = roles.get(m["playerRoleId"], ("", ""))[1]
            best[pos] = max(best.get(pos, 0), round(m["metaRating"], 2))
    return best


def cheapest_match(pos, target, roles, pools):
    """Cheapest priced market card whose 3-chem meta at pos is at least target."""
    if pos not in pools:
        pools[pos] = ma.pool(pos)
    cand = sorted((p for p in pools[pos] if FG.get(p["resourceId"], 0) > 0 and not p.get("isSbcPlayer") and not p.get("isObjectivePlayer")
                   and p["metaRatingZeroChem"] >= target - 7), key=lambda p: FG[p["resourceId"]])
    for i in range(0, min(len(cand), 120), 30):
        batch = cand[i:i + 30]
        got = list(cf.ThreadPoolExecutor(6).map(lambda p: ma.at_pos(p["resourceId"], pos, roles), batch))
        for p, r in zip(batch, got):
            if r and r[0] >= target:
                return p["name"], p["rating"], r[0], FG[p["resourceId"]]
    return None


def main():
    roles = {r["id"]: (r["name"], r.get("position")) for r in f.easy("base-data")["playerRoles"]}
    pools, rows = {}, []
    for s in f.easy("sbc-sets?page=1&limit=100"):
        rw = (s.get("rewards") or [{}])[0]
        if rw.get("type") != "player" or not rw.get("resourceId") or s.get("categoryName") != "Players" or not s.get("pcPrice"):
            continue
        p, top = f.max_meta(rw["resourceId"])
        if not p:
            continue
        metas = by_pos(p, roles)
        gains = {pos: round(m - SLOTS[pos][1], 2) for pos, m in metas.items() if pos in SLOTS}
        slot = max(gains, key=gains.get) if gains else None
        gain = gains.get(slot, 0) if slot else 0
        row = {"name": p.get("name"), "rating": p.get("rating"), "price": s["pcPrice"], "top": top, "slot": slot,
               "slot_meta": metas.get(slot), "replaces": SLOTS[slot][0] if slot else None, "gain": gain,
               "per100k": round(gain / s["pcPrice"] * 100000, 2) if gain > 0 else 0,
               "days": round((s["endTime"] - time.time()) / 86400, 1) if s.get("endTime") else None}
        if slot and gain > 0:
            row["market"] = cheapest_match(slot, metas[slot], roles, pools)
        rows.append(row)
    rows.sort(key=lambda r: -r["per100k"])
    print(json.dumps(rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
