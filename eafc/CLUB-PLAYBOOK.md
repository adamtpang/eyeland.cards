# Ultimate Team club playbook

Written 2026-10-02. The repeatable way to run the club with limited time: measure, then act on
the one thing that pays most. Club data stays in gitignored files, never in this public repo.

## The weekly loop (about 15 minutes of my time, then you play)

1. **Import the club on FUTBIN** (My Club, Import my club; allowed once an hour).
2. **Club report:** `python eafc/sbc/club_report.py` reads it through Helium and writes the
   gitignored `eafc/sbc/club-report.md`: best XI changes, depth per position, weakest starters.
3. **SBC triage:** list the live SBCs, keep only the limited-time ones, score each by ROI.
4. **Solve the keepers** from FUTBIN's PC-cheapest community squads (see the fast path below).
5. **Objectives:** the ones that pay coins, packs or a card you would start, in order of reward
   per minute.
6. **Play:** Squad Battles and anything else you enjoy.

## How decisions are made

**Current acquisition preference (2026-10-05, superseding the earlier hard cutoff):** Adam
prefers S tier and 90+ meta, but cheaper lower-score players are eligible when their useful
improvement justifies the opportunity cost. Preserve full chemistry and compare the same
position, role, chemistry and explicit style assumptions. Market buys stay on Basic under the
current style policy; best-style potential must be labeled separately with consumable cost.
**Adam's primary Moneyball metric:** cost per usable meta point, lower is better. Market
cards use quoted purchase coins plus required supporting purchases; SBCs use coin inputs plus
the opportunity cost of consumed fodder; objective players use estimated remaining minutes
per usable meta point, including queues, retries and squad changes. Keep coins/meta and
minutes/meta as separate rankings rather than inventing a coins-to-time conversion. Compare
the same role, chemistry and style basis; report best-role alternatives explicitly.
Use actual squad improvement and chemistry as eligibility checks: a cheap card that duplicates
a better owned option may score well on cost/meta without earning a starting-XI purchase.
Meta gain over owned alternatives is a secondary usefulness check, not a replacement for
Adam's requested cost/meta index. Meta scores are not predicted win rates.
Untradeable fodder has alternative uses; Item Score is not coins. A tradeable purchase retains
resale value subject to tax and price movement; an SBC permanently consumes its inputs.
Do not invent pack EV or an arbitrary fixed coin value for a reward player to declare profit.
This supersedes conflicting fixed ROI multipliers and thresholds in the historical notes below.

**Objective time ROI:** check reset/deadline feasibility first, then compare only remaining
rewards with remaining minutes, including queues, retries and squad changes. Treat past work as
sunk. Value partial milestones separately when the final reward is unreachable. Keep guaranteed
coins, uncertain packs, useful squad improvement and SP that unlocks pass milestones distinct;
do not invent expected pack value. Stack objectives only when their mode requirements match.
Stop at the best nearby milestone when the next one loses to another enjoyable use of time.
Account imports may include SBC completion state; objective counters require the EA account
view. Record capture time and distinguish observed progress from public requirements.

**ROI = value out / value in.**

- In: coins for bought cards, plus each club card at its FUTBIN item score (an untradeable spare
  is still worth what it could do in another SBC).
- Out: tradeable packs at expected coin value; untradeable fodder at item score; a card you will
  start at 0.7 x the price of a similar tradeable card.
- **1.0 or more:** do. **0.7 to 1.0:** only for a card you want or a completion. **Under 0.7:**
  skip. Community vote (EasySBC, FUTBIN likes) is the tiebreaker.
- Only limited-time SBCs. Never-expiring upgrades and re-rolls are lotteries; skip them.
- A wanted card (Olise POTM) is judged as a want, not an investment: compare it with its
  tradeable version, whose real cost is only the resale loss (5% tax plus price drop).

**The three-test SBC scorecard (2026-10-03).** Every SBC gets numbers, not a gut call:

1. **Market ROI** = value out / value in. In: coins plus your cards at item score (an 84 is about
   830, roughly its coin price). Out: packs at expected value; a player at 0.7 x the price of a
   tradeable card with similar EasySBC meta (untradeable discount). No chemistry deduction: a good
   card has hybrid value later.
2. **Meta gain per 10K** = (new card's meta minus the starter it would replace) / (cost / 10,000).
   This is the test that matters under the rule of not buying tradeable players.
3. **Free alternative soon?** If the Season Pass, an objective or the Gallery gives a similar card
   within about two weeks, wait.

**No-brainer:** market ROI 1.0 or more. **Do:** gain per 10K of 3 or more with no free alternative
coming. **Otherwise skip,** unless it is a lottery done purely with junk you would never use.

Use one meta scale only: EasySBC's standard meta at the card's best role. Tiers are relative to
each role (Valencia: wingback 90.1 S, fullback 89.7 A), so decide on the number, not the tier.
Player SBCs rarely pass test 1, because tradeable cards with the same meta are cheap (Groß scored
about 0.3).

**Which player to buy:** whichever replaces the starter with the lowest FUTBIN rating in the
thinnest position, at the best FUTBIN rating per coin. Real output (goals, assists) beats rating
when they disagree.

**When to buy and sell:** prices fall when a promo drops (Friday 6pm UK, 1am Saturday in
Singapore) and fodder rises before big SBCs. Buy into crashes, sell tradeables into spikes.

**Fodder or coins? (rule set 2026-10-29).** Solve every SBC by minimising coins spent plus 95% of
the market value of each owned card used. An owned card goes in only when it is cheaper than buying
a replacement, so good golds are not burned to save a few hundred coins. Always protect specials,
loans, objective cards, both saved squads, golds with 85+ max meta, and club 84+ cards.

## Fast path for SBCs on PC

- FUTBIN is set to PC prices in Helium. Console and PC are separate markets.
- `futbin.com/27/squad-building-challenges/Challenges/<id>/<slug>`: requirements, formation and
  every community squad with its console and PC price. Sort by the PC price.
- `python eafc/sbc/read_squad.py <squad url>`: the squad's players, nations, leagues, clubs and
  prices. The squad page shows each requirement as have/need.
- Check the live price as you buy: golds move hourly.

## Limits

- Imported EasySBC SBC completion indicators can provide context; verify the account for current
  progress and submission status. Public catalogs do not establish personal objective counters.
- FUTBIN rating is for a player's best role; using it for another slot is an approximation.
- Everything here reads pages only. Nothing buys, lists, moves or submits.

## Lessons from FIFA 21 to FC 26 (researched 2026-10-02)

From community guides found by web search (results read, not full articles), so treat values as
approximate and dates as the usual pattern, not confirmed for FC 27.

**Biggest squad gain per coin or hour:**
1. Repeatable 84+ x10 (and 83+ x10) upgrades: about 16.5k on PC for about 41k average contents
   in FC 26. Most common around TOTY and TOTS. Always check this year's price before doing them.
2. Cheap 84+ player picks (1 of 3, 1 of 5) at about 2,000 to 2,300: weekly, do every one.
3. Free Evolutions: the best free route to meta cards. Prefer evos that add PlayStyles+, pace or
   a big rating jump, on bases you already own.
4. Season Pass free track: finish every season.
5. Squad Battles weekly rank on the hardest difficulty you can win.
6. Sell spare fodder 1 to 3 days before a crash and buy it back after: Black Friday, TOTY, TOTS.
7. Icon swaps (Nov to Dec) and late-year Icon and Hero picks (Futties), when fodder is cheap.
8. Keep untradeable 84 to 86s: in FC 27, 84s are the cheapest item score per coin.

**Avoid:** expensive marquee player SBCs, promo cards in week one, paid evos on weak bases,
quick-selling untradeable 84+, buying fodder just before a crash, submitting SBCs without
checking the squad (an FC 27 sort bug submitted the wrong player).

**Usual calendar:** Oct season 1 and day-one evos; Nov promos and Black Friday crash (buy fodder
after it); Dec icon swaps; Jan TOTY, the biggest crash and the best repeatable upgrades; Feb Future
Stars; Mar FUT Birthday; Apr to Jun TOTS (sell fodder before, bank after); Jun to Aug Futties,
cheap endgame Icon and Hero picks.
