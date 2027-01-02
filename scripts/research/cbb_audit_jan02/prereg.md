# CBB sweep, Jan 2 2027: tests registered before scoring

Bar: held |t| >= bar.t of data/gate_bar_research.json (2.45 on the day). Nothing reads 2026-27 outcomes.

## A. The minutes Transfer%, xNIL and the team builder read (min_now.py)

The market models were fit on a finished season's Min%. The live board serves them the Nov 5 projection all season. Arm: the
season's Min% read from the projection and the minutes to date, (K x projection + g x to date) / (K + g), g = team games played,
to date = his minutes / (40 x team games).

- Target: his full-season Min% (ESPN box scores, hoopR files), players with 10+ minutes in the season, read on Jan 2.
- Projection stand-in: last season's Min% for a D-I returner, regressed on last season's rows of the tune span; the mean newcomer otherwise.
- Tune K on 2018-19 to 2021-22, held 2022-23 to 2025-26. Score: squared error, t clustered by team-season. Passes: t <= -bar.
- The rest of the season is scored alone too (Min% after Jan 2), since the first half is inside the target.
- The live fitted Transfer% is not refit: its inputs are full-season values, and this moves the served value toward them.

## B. Age in the conviction mock

The fit reads age on June 25 of the draft year; the live mock added .7 to an age that is already today's. This is a serving error, so
it is fixed without a gate (rule of Dec 9: fit and serve on the same footing). No held-out number.
