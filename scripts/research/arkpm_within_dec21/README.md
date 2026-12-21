# Result (Dec 21 2026)

`python3 scripts/research/arkpm_within_dec21/test.py` -> `data/arkpm_within_research.json` (stint cache and `pip install lightgbm`
first). Twelve seasons scored, 2014-15 to 2025-26, against live pARKPM: within-team miss 3695.07 (points per 100 squared, a
possession), player RMSE 1.1943, team net R2 .6765. No candidate passed every registered gate and nothing ships, but one of them
moved next-season team net R2 further than anything tried on pARKPM before, and that one is Noah's call.

| candidate | WT gain | t | player RMSE | t | team net R2 | P(better) |
|---|---|---|---|---|---|---|
| RAPM 180 / 15,000 | -.64 | -7.42 | 1.2630 | 9.54 | .6746 | .36 |
| RAPM 180 / 50,000 | -.28 | -8.95 | 1.2068 | 4.68 | .6764 | .44 |
| RAPM within, g picked on WT (2 in ten folds of twelve) | -.67 | -5.08 | 1.3390 | 9.90 | .6932 | 1.00 |
| Box Adj | -1.30 | -5.13 | 1.6300 | 21.97 | .6589 | .06 |
| box prior fit to RAPM, blended | -.87 | -4.64 | 1.7543 | 25.83 | .6766 | .50 |
| box prior fit to RAPM, alone | +6.99 | 11.14 | 2.9194 | 98.35 | .5129 | .00 |

Every candidate carrying the lineups passes the within-team test, which is the least surprising part of it, since a ridge fit on
stints is bound to read stints better than a box line does; the test is a filter for how credit moves among teammates and not a
gate on its own. Read beside the team test it splits the field. The whole RAPM deviation moves team levels and loses them. Box Adj,
ten coefficients fit straight on the within-team rows, buys the largest within-team gain and the worst team number, and the box
prior fit to a plain three-season RAPM label (LightGBM a side, five player folds) carries too little of ARKPM's spread to stand
alone and adds nothing blended.

The within layer is the exception. Taking the Dec 18 ridge's deviation, removing each team's minutes-weighted mean so that only the
split inside a team moves, and doubling it, lifts next-season team net R2 from .6765 to .6932 with every resample better, and the
team gain does not depend on the size chosen (post hoc, g against team R2 with pairs better of nine and player RMSE):

| g | team net R2 | pairs better | offense R2 | defense R2 | player RMSE |
|---|---|---|---|---|---|
| 0 (live) | .6765 | | .6520 | .4688 | 1.1943 |
| .5 | .6833 | 8 | .6548 | .4773 | 1.2062 |
| 1 | .6883 | 8 | .6559 | .4821 | 1.2371 |
| 1.5 | .6916 | 8 | .6553 | .4834 | 1.2856 |
| 2 | .6934 | 8 | .6532 | .4820 | 1.3500 |
| 3 | .6930 | 8 | .6446 | .4730 | 1.5176 |

It loses the player test at every size, and that test's target is next season's ARKPM, a box metric, so a rating that moves
credit between teammates by who was on the floor is scored against the box split it departs from. Since the team level never
moves, the team gain comes only from players who changed teams or roles carrying a better split of their old team's credit
into the new one. It is OpenRAPM's within-team multiplier above one found again on our data, the same direction as its own
(1.32 offense, 2.06 defense before its factors). Shipping it means letting the team test overrule the player test for a
change that keeps team levels fixed, which is a change to the house gate. Retests `arkpm_within_box_adj`,
`arkpm_within_box_prior`; the within layer waits on Noah's call (`arkpm_within_layer`).

## Shipped on Noah's call (Dec 21 2026, x2)

Noah chose to ship the layer at the tested size. `scripts/nba_within.py` fits the ridge for every season from 2013-14 on
(180-day half-life, penalty 15,000, the prior being pARKPM before the layer and before aging), takes out the season team's
minutes-weighted mean and doubles it into `data/nba_within.json`; `within()` in nba_xpm.py adds it to the sides (`sw` on a
row, `sxn` includes it). nba-xpm.yml refits the season in progress each run after the lineups step. On the live files after
`nba_pxpm_aging.py` and `nba_xpm.py --shrink`: next-season team net R2 .6755 to .6928, player RMSE 1.1945 to 1.3488.

Downstream the same day. The aging curve was refit on the layered `sxn`. The backup watch's NBA grade line refit
(data/backup_age.json: slope .739 to .620, the age term still 0, its held-out t 2.43 to 1.37). OVR on the layered pARKPM
lost its own gate (`ovr_refit.py` here against pxpm_before.json.gz: next-season value r .811 to .791, t -6.96; team R2 .614 to
.592, t -2.38; rate error t 6.15), since its target is next season's team-adjusted box ARKPM, so OVR reads pARKPM before the
layer (`nba_nolayer()` in ovr.py, and the OVR research rows the same); its weights were not refit (the pre-layer rerun,
ovr_refit.json, sits level with the weights in use). The research priors in arkpm_rapm_dec18 read the sides less `sw`, so
the tests here replay as they ran. Retests `arkpm_within_layer_confirm`, `ovr_nba_within_layer`.
