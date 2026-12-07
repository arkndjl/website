# pXPM x age in the CBB FV model (Dec 7 2026, written before any run)

Question (Noah, Dec 7): Kashie Natt (Oklahoma State, 24.7 entering next season, pXPM 10.4) grades FV 25 because the
returner age term flattens every rung. Does the model undergrade old players with big pXPM?

Candidates, each added on its own to the shipped returner drivers (data/cbb_fit.json) through scripts/cbb_fv_drivers.py:
- `pxpm_x_age` = pXPM x (age - 20.5)
- `pxpm_age` = pXPM - 1.5 x (age - 20.5) (the 1.5 a year bpm3_age used on Oct 24)
- `age_old` = max(0, age - 23) (does the age penalty flatten past 23)

Gate, all of:
1. The driver bar: OOS rung deviance gain in both splits (md5, salted), 4/5 folds or better in each, player-clustered t >= 2.
2. Forward on the 2017-20 preseason boards (fit on the training boards), against the shipped fit: RMSE of E[FV] lower,
   realized FV of each board's top 50 no lower, and among returners 23 or older the mean residual (realized - E) no
   further from 0.
Fails any = not shipped; a retest goes in data/retests.json. Cross-sport: the same pXPM x age term on the NBA side (pXPM
aging) where a held-out harness exists.
