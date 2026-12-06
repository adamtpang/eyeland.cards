"""Every PC price at once from fut.gg's public data files (the same files fut.gg's own pages load).

  python futgg_bulk.py <resourceId> ...       print price and age for each card

Keys are EA resourceIds, the same ids EasySBC uses. fut.gg republishes the PC file every few minutes;
`prices()` returns ({resourceId: price}, published_unix_time). A price of 0 means fut.gg has no listing.
Read-only: plain HTTP GETs to r2.fut.gg, no browser needed.
"""
import itertools
import json
import sys
import time
import urllib.request

BASE = "https://r2.fut.gg/27/"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=90))


def prices(platform="pc"):
    manifest = _get(BASE + "manifest.json")
    key = f"player-prices-{platform}-dyn"
    index = _get(BASE + f"player-prices-index.v1.{manifest['player-prices-index']}.json")
    dyn = _get(BASE + f"{key}.v1.{manifest[key]}.json")
    ids = list(itertools.accumulate(index["d"], initial=index["id0"]))
    return dict(zip(ids, dyn["p"])), manifest["_published_at"][key]


if __name__ == "__main__":
    table, stamp = prices()
    print(f"fut.gg PC prices published {time.strftime('%Y-%m-%d %H:%M', time.localtime(stamp))} ({(time.time() - stamp) / 60:.0f} min ago), {len(table)} cards")
    for rid in sys.argv[1:]:
        print(rid, table.get(int(rid), "not in file"))
