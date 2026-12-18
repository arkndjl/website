# Result (Dec 18 2026)

`python3 scripts/research/arkpm_rapm_dec18/test.py` -> `data/arkpm_rapm_research.json` (the stint cache first:
`python3 scripts/nba_lineups.py --pull 2013 2026`, about fifteen minutes). Fourteen seasons of ESPN stints, 16,879 of
16,901 regular-season games read, about 110,000 possessions a side a season with garbage time out. Live pARKPM on these
pairs: held-out player RMSE 1.1943 (twelve pairs), next-season team net R2 .6765 (nine pairs). Both arms failed and
nothing ships.

| half-life (days) / penalty | player RMSE | team net R2 | P(better) |
|---|---|---|---|
| live pARKPM | 1.1943 | .6765 | |
| 180 / 50,000 | 1.2068 | .6764 | .44 |
| 180 / 15,000 | 1.2630 | .6746 | .36 |
| 180 / 5,000 | 1.4752 | .6725 | .35 |
| 180 / 2,000 | 1.9123 | .6661 | .27 |
| 365 / 50,000 | 1.2155 | .6747 | .26 |
| 365 / 15,000 | 1.3003 | .6728 | .26 |
| 730 / 50,000 | 1.2261 | .6720 | .13 |
| 730 / 2,000 | 2.1665 | .6562 | .04 |

Arm A (picked on players) took live pARKPM in every fold, so it changed nothing. Arm B (picked on teams) took live in nine
folds of twelve and the lightest touch of the lineups in the rest: held-out team net R2 .6765 to .6711 (P(better) .18, no
pair of nine better), offense .652 to .648, defense .469 to .441, player RMSE 1.1943 to 1.2205 (t 1.04).

The more the lineups are let to move a player off pARKPM the worse both tests read, and the longer their memory the worse
again, so the grid's best point is its edge nearest to no RAPM at all. Three seasons of who was on the floor, with home
court (2 to 3 points per 100 to the home offense) and the score margin (2 to 3 points per 100 lost for every ten points
of lead) taken out, hold nothing about next season's teams that the box projection lacks. It is what the first own RAPM
found on Nov 5 with a one-season fit and the season's box line as its prior, and what every public RAPM blend has found.

Caveats, as registered: possessions are estimated inside a stint, and about three in ten of the players in a three-season
window have no pARKPM to join (low-minute players, who keep the role mean as their prior and are not scored).
Retest `arkpm_rapm_prior`.
