# Result (Dec 21 2026)

`python3 scripts/research/arkpm_openrapm_dec21/test.py` -> `data/arkpm_openrapm_research.json` (the stint cache first,
`python3 scripts/nba_lineups.py --pull 2013 2026`, about fifteen minutes). Every arm failed and nothing ships.

OpenRAPM's own ratings are not read anywhere here, since their terms bar collecting them by script, and its code needs
stats.nba.com, which this environment cannot reach, so what was tested is the one part of its method no earlier ARKPM test
had tried: the shrink that splits a rating into the box prior's part and the lineups' part, splits each of those again into
the team's minutes-weighted mean and the player's deviation from it, and gives each of the four pieces a side its own
multiplier, fitted on seasons the rating never saw.

| arm | player RMSE | t | team net R2 | P(better) |
|---|---|---|---|---|
| live pARKPM | 1.1943 | | .6765 | |
| A, fit on players (180 days / 15,000) | 1.1876 | -2.35 | .6709 | .00 |
| A at 50,000 | 1.1872 | -2.56 | .6702 | .00 |
| B, fit on teams (180 / 15,000) | 1.4238 | 10.72 | .6710 | .31 |
| B at 50,000 | 1.4140 | 10.21 | .6689 | .22 |
| C, pARKPM's own two pieces only | 1.1867 | -3.07 | .6755 | .10 |

Fit on next season's ARKPM, the multipliers on the lineups' part come out near zero on offense (.04 on the team mean, .12
within the team) and small and of opposite signs on defense (.27, -.11), while pARKPM's own pieces take about .9, so the
player gain is pARKPM shrunk a tenth and the control without any lineup data gets more of it. Fit on teams, the lineups'
within-team part is pushed to twice its size on both sides, the same direction as OpenRAPM's own within-team multipliers
above one, and it still reads no better on held-out team pairs, while the player test falls apart. Splitting the lineups'
signal into team and within-team pieces finds nothing the box projection lacks for next season, which is what the Dec 18
ridge found with one multiplier. Retest `arkpm_openrapm_layers`.
