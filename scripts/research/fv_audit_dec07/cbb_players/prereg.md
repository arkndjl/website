# FV audit, Dec 7 2026, CBB players: registered tests (written before any of them ran)

Rows for every test: the careers kit (`scripts/cbb_careers_kit.py`), preseason board rows as `cbb_fit.main` builds them
(`rows.py`). No game logs are cached in this container and Barttorvik bars agents, so nothing here uses in-season rows.
Outcomes: `y` the whole-career realized FV (`cbb_fit.xpm_fv`), `yh` the six-season outcome (`cbb_fit.horizon_fv`).
Clustered t = mean of the per-season (or per-class-fold) paired differences over its standard error. 2026-27 is not read.
One family for T1 to T3: Holm over the five candidate arms (T1 a, T1 b, T2 c, T3 a, T3 b; T2 a and b are reported only).

## T1. Registered retest `cbb_pre_group_drift` (data/retests.json, due Dec 16 2026)

Trigger as registered: refit the newcomer and returner models with the 2016-17 to 2019-20 boards in the training rows on
the six-season outcome, drivers free to change by position.

- Training rows: boards 2009-20, every row whose player has a six-season outcome (`yh` not None, college ended by 2023),
  outcome `yh`. Shipped driver sets and penalties (data/cbb_fit.json `kept`, `lam`).
- Arm a (window): the shipped drivers, refit on those rows.
- Arm b (window + position): the returner model fit apart for each role family of his last season (G / W / B,
  `cbb_fit.ROLES`) with the shipped drivers and penalties; the newcomer model adds `ht` (the only position
  information on file before a newcomer plays).
- Grades for scoring: every candidate grade holds out the player's college class (five class folds, `(last - 2009) % 5`).
  The candidate score E goes to a headline through a PAV map of `yh` on E fit on the other four folds
  (`cbb_draftday.calmap`). The shipped arm is scored twice: its own headline (`emap.model` then `fv_dist.at_mean`), and
  its E through the same cross-fitted PAV map (so a win cannot come from the map alone).
- Gate, as registered: squared error on the top 100 of each 2017-20 board (ranked by the shipped headline, rows with
  `yh`), per-season mean difference against the shipped fit, t <= -2 across the four seasons and better in 3 of 4,
  against BOTH shipped scorings; the 2010-16 boards' top 100 not worse (per-season difference t < 2, outcome `yh`); on
  the 2021-26 boards (top 300 by the shipped headline) that June's first-round AUC and the rank correlation with the
  pick both not worse (per-season difference t > -2). A player on a 2021-26 board who is in the training rows is scored
  by the fold that held out his class; everyone else by the fit on all rows.
- Also reported, not gated: top 30 squared error, the group residuals (returning centers, newcomer guards) after it.
- A pass ships: `TRAIN = range(2009, 2021)` on `yh` in cbb_fit.py (arm b: the family split), then cbb_draftday.py,
  cbb_live_cal.py, cbb_past_end.py by the lead. A fail is recorded in the registry with its numbers.

## T2. The drivers the Nov 26 ledger marks "drop" held out (returner on3, ftr, rim, power; newcomer top5)

The ledger in data/cbb_fit.json (held 2017-19, six-season outcome) has no held-out support for these five, and they
have stayed in on the 2009-16 fold rule. Hypothesis: removing them does not hurt and may help forward.

- Arms: a returner model without the four; b newcomer model without top5; c both. Penalties as shipped.
- Rows: fit on the shipped training rows (2009-16 boards, college ended by 2020, outcome `y`); class-fold out of fold on
  those; forward = 2017-20 board rows with `yh`, players in the training rows left out (as `cbb_fit.ledger`).
- Metric: squared error of E against the outcome on each board's top 300 by the shipped E (both arms on E, no map), and
  the ledger's per-row rung deviance.
- Gate (arm c is the candidate; a and b are read to see where it comes from): forward top-300 squared error t <= -2
  across the four seasons and 3 of 4; 2009-16 out of fold not worse (t < 2); top 25 of each board not worse on both
  (t < 2); row deviance not worse on both (clustered by class, t < 2).
- A pass ships: the five names out of `RET_CANDS` / `NEW_CANDS`, a full cbb_fit.py run by the lead. A fail keeps them
  and leaves them listed as drivers without held-out support.

## T3. Draft-day map by class (freshman exits apart)

Diagnostic that prompted it (cuts.py): one-and-done exits graded 45+ on draft day became 1.8 under their grade with the
class held out (n 47, t -1.9) and 3.0 to 3.9 under forward (n 45). `cbb_draftday.main` fits one map for finals.

- Arm a: the finals map fit apart for freshman exits and for everyone else (`calmap`, same bins).
- Arm b: one map plus a single shrink of freshman exits toward the pooled mean above 45 (slope fit on the training
  folds: headline' = 45 + b (headline - 45) for freshmen above 45).
- Rows: final seasons, exits 2009-16 with the class held out (five folds), forward exits 2017-20 on `yh` with the maps
  fit on all 2009-16 finals.
- Gate: squared error over finals graded 30+ by the shipped map, t <= -2 across the five class folds and 4 of 5; the
  45+ band not worse; forward 2017-20 agrees in sign (per-season mean difference < 0).
- A pass ships: the map split in `cbb_draftday.main` (all-time list and past-end boards), rerun by the lead.

## Not run here, and why

- `cbb_odds_minutes_spread` (due Dec 16): needs the in-season rows of `cbb_fvdist_dec02/build.py`, which reads
  Barttorvik's game logs; none are cached here.
- `live_cal_cross_sport` (due Dec 16): CFB, hockey, soccer and tennis boards, other workers' areas.
