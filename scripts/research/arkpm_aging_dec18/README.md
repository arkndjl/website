# Result (Dec 18 2026): shipped

`python3 scripts/research/arkpm_aging_dec18/test.py` -> `data/arkpm_aging_research.json`; the live fit is
`python3 scripts/nba_pxpm_aging.py` -> `data/nba_pxpm_aging.json`, then `python3 scripts/nba_xpm.py --shrink`.

| form | player RMSE | t | seasons better | team net R2 | P(better) | miss 31-33 | miss 34+ |
|---|---|---|---|---|---|---|---|
| old delta curve | 1.2060 | | | .6746 | | -.14 | -.30 |
| own miss, quadratic 20-36 (shipped) | 1.2033 | -3.06 | 12 of 15 | .6767 | .93 (8 of 9) | -.03 | -.12 |

The rest are in the json. The new curve, fit through 2025-26: +.75 at 21, +.36 at 24, 0 at 27, -.34 at 30, -.65 at
33, -.93 at 36 (the old one was about -.46 at 32 and -.62 at 35).

Downstream the same day: OVR's six NBA inputs refit on the new pARKPM (ovr_refit.py here, the Nov 30 refit run again:
rate MSE t -1.28, value r t .9, team t 1.78, worse on none; research/ovr_research.json, then `ovr.py --fit`); the minutes
a game input (`role`) no longer clears its own check on the new pARKPM (retest `ovr_nba_role_after_aging`); the backup
watch age term refit (data/backup_age.json, NBA age term still 0).

Cross-sport: NHL pARKHPM with a curve fit on its own miss (`RES=1 python3 scripts/nhl_pwar_aging_research.py` ->
data/nhl_pwar_aging_res_research.json) cut the player error at every fold (t -10.1, 15 of 15) and lowered next-season team
R2 at every weight (.428 with none, .412 at .25), the same as the delta-method port on Nov 24; nothing ships (retest
`nhl_pwar_aging_res`). Soccer p/90 and the CS2 projection already fit age on their own next season, and NHL forwards'
pWAR shows the same lean against older players.
