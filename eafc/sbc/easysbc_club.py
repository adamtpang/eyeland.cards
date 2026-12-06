"""Read Adam's EasySBC club (including SBC Storage and active-squad flags) through his signed-in Helium session.

  python easysbc_club.py <out.json>

Runs inside an easysbc.io tab: takes the access token EasySBC keeps in localStorage and calls the same
user-players API the site uses. Read-only. The token never leaves the page; only the player list is returned.
"""
import json
import sys
import time

import cdp

JS = r"""(async () => {
  const raw = Object.keys(localStorage).map(k => localStorage.getItem(k)).find(v => v && v.includes('access_token'));
  let tok = null;
  try { tok = JSON.parse(raw).access_token; } catch (e) {}
  if (!tok) tok = localStorage.getItem('access_token');
  // EasySBC now stores the token JSON-encoded (wrapped in quotes); sending it raw gets a 401.
  try { const t = JSON.parse(tok); if (typeof t === 'string') tok = t; } catch (e) {}
  if (!tok) return JSON.stringify({error: 'not signed in to easysbc.io in this browser'});
  const players = [];
  for (let page = 1; page <= 40; page++) {
    const r = await fetch(`https://api-fc27.easysbc.io/user-players/?sort-rating=desc&page=${page}&limit=50`,
      {headers: {Authorization: 'Bearer ' + tok, Platform: 'PC'}});
    if (!r.ok) return JSON.stringify({error: 'HTTP ' + r.status, players});
    const d = await r.json();
    const rows = d.players || d.items || d;
    if (!rows.length) break;
    players.push(...rows);
    if (rows.length < 50) break;
  }
  return JSON.stringify({players});
})()"""

tid = cdp.call("Target.createTarget", {"url": "about:blank", "background": True}, timeout=20)["targetId"]
sid = cdp.attach(tid)
try:
    cdp.call("Page.navigate", {"url": "https://www.easysbc.io/"}, sid, timeout=30)
    time.sleep(8)
    out = json.loads(cdp.evaluate(sid, JS, True))
finally:
    cdp.call("Target.closeTarget", {"targetId": tid})
if out.get("error"):
    raise SystemExit("EasySBC: " + out["error"])
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
ps = out["players"]
print(f"{len(ps)} items, {sum(1 for p in ps if p.get('sbcStorage'))} in SBC Storage, "
      f"{sum(1 for p in ps if p.get('activeSquad'))} in the active squad")
