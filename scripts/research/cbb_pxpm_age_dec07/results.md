# Results (Dec 7 2026)

Driver bar (scripts/cbb_fv_drivers.py returner --cands=pxpm_x_age,pxpm_age,age_old), 23,106 returner rows:
- pxpm_age: md5 +.833 5/5 t 3.33, salt +.969 5/5 t 3.50, most of it on the star rung. Pass.
- pxpm_x_age: +.143 4/5 t .46, +.106 3/5 t .32. Fail.
- age_old: -.003 1/5 t -1.46. Fail (the age penalty does not flatten past 23).

cbb_fit.py selection with pxpm_age a candidate kept it and porpag and bpm with it: returner OOS pseudo-R2 .1764 to .1831.

Forward, fit on the 2009-16 boards, graded on the 2017-20 boards (11,434 returner rows, forward.py):

| | base | with pxpm_age |
|---|---|---|
| rung deviance | .8863 | .8779 |
| RMSE of E[FV] | 3.6815 | 3.6692 (player-clustered t -.95) |
| corr | .5771 | .5776 |
| top 50 a board realized | 34.80 | 34.73 |
| top 150 a board realized | 30.42 | 30.21 |
| returners 23+ residual (n 1,159) | +.145 | +.147 |
| 23+ with pXPM 6+ residual | +.769 | +.710 |

Fails the gate on the top 50 and the 23+ residual. The term sharpens P(NBA) and lowers the top, as bpm3_age did on Oct 24.
Older returners with a big pXPM realize about .8 FV over their grade, well under a grade step.
Only 311 of 23,106 training rows are 24 or older. Retest `cbb_pxpm_age`.

## Cross-sport (Dec 7)

- CFB (scripts/cfb_fv_refit.mjs --wide --stage=cand --gates, 10 classes 2014-23, age = 17.9 + years on campus): production z x
  years under 21 (`zXage`) t .15, 2/10 classes; production z x years past the third (`zOld`) t -.28, 2/10. Both fail.
  young1 reruns at t 1.92 (6/10), as on Oct 24, so the rebuilt harness matches. Retest `cfb_prod_age`.
- Hockey prospects: NHLe x age (`nhleAge`, data/hockey_fv_drivers.json) failed Oct 24, t -.01. Not rerun.
- Soccer prospects: minutes share x years under 21 (`young_share`, data/soccer_fv_drivers.json) passed CV Oct 24 (t 3.44,
  7/8) and failed on the top 50 and forward, the same way pxpm_age failed here. Not rerun.
- NBA: OVR already carries age x rate (`ageP`, shipped Nov 28).
