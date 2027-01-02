# CS2 sweep, Jan 2 2027: what is tested and what counts as a pass

Written before any held-out number below was read. Rows are Valve-listed series rated point in time by the shipped replay
settings. Nothing after Nov 10 2026 is read (`LOCK` in scripts/cs2_players.py). Tune: Aug 7 2024 to Jun 30 2025. Held: Jul 1 2025
to Nov 10 2026. Log loss a series, paired on the same rows, t by month over the 17 held months, weights fit by tier (two VRS
top-50 teams, and the rest) on tune only. Valve's 2022-23 sample is not on this machine, so players start at the new-player
rating here; the base is compared with the stored .58700 first, and a pass is confirmed on the full replay in the workflow.

Pass: held t <= -2.45 (`bar.t` in data/gate_bar_research.json), tune of the same sign, top-50 log loss no worse than +.0005. A form with a
setting picks it on tune.

## Family A: the series chance (base = the five-term model served today)

- A1 the team map rating follows the five. bo3.gg gives an organisation's new roster, or a roster's new organisation, its own id,
  and the map rating starts again at the tier's default. Form: an id with under 10 maps whose five holds three or more players who
  last played together for another id, inside 120 days, starts from that id's rating and map offsets x c, c in (.5, .75, 1).
- A2 player map offsets. The team map rating knows the team's record on a map, and a five that has just changed brings
  other records with it. Form: the five's mean player-by-map ARKRWA offset (rounds on the map shrunk by K, K in 300 / 1000
  rounds, as of the 1st of the month) pushed through the same veto as a difference, one column.
- A3 how old Valve's points are. Column: the VRS gap x the days since the snapshot it was read from / 30.
- A4 the last few days. Column: the two teams' difference in mean (result - base chance) over their series in the 4 / 7 / 14 days before the
  day, shrunk by two series. The same family failed in four other sports (`form_short_window`); it has not been run on CS2.

## Blends fitted on older models (a refit, not a new term)

- B1 the bookmaker rating term (`H2` in data/cs2_market_research.json) was fit on the four-term model and B2 the Polymarket blend
  (data/cs2_poly.json) on the three-term one. Both are refit on the five-term chance with rows to Nov 10 2026, B1 leave one day out on
  the same Oct 1 to Nov 10 rows, B2 on the first half of its joined series and scored on the second. Each stays only if it still
  beats the recalibrated chance alone at t <= -2.45 by day. Also reported: the blend with its stored weights on today's chance, which
  is what the games tab has been showing.

## What was changed after the first numbers

- B2: Polymarket retired the hourly price history this was written for. The price is the last one known an hour before the start
  from the new address (`asOf`), on a 3-hour grid for older matches, so it can be up to some hours older than registered.
- A1's first run read the rating's sides wrongly when it rebuilt the base column (gap 2.01). It was stopped before a result and rerun
  with the base column reproduced exactly (gap 0).
- `scripts/cs2_poly.py --fit`, now on the served chance, gives the same losses and weights as `poly.py`; its t takes the day sums less their
  mean and so reads a little further out (-3.23 and -5.50 against -3.11 and -5.05).
