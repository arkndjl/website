# Football, round 2: structure of the CFB and NFL game models (Dec 21 2026)

Written before any candidate was scored on a held season. The decomposition below was read on every season through 2025,
as the task asked, and the pockets were picked from it. Forms and constants were then picked on the tune seasons alone.
The 2026 season is the lockbox. It is printed in the decomposition as a diagnostic and nothing here is fit, picked or
judged on it.

## What the gap looks like

CFB (`decomp_cfb.py` on `dump.mjs`, lined games 2017-2025, the served margin against the close, 7,513 games): the model
trails by .375 points of absolute error a game (t 6.55), 2,814 points in all.

- FBS against FCS: 897 games, +1.10 a game, 990 points, 35% of the whole gap from 12% of the games.
- Week 1: 714 games, +.80. Games before either side has a lined game this season (market gap input 0): 725 games, +.84.
- Close of 28.5 or more: 872 games, +1.00. Close of 21.5 to 28: 707 games, +.67. The model sits 1.2 to 1.9 points short
  of the favourite there and results do not side against the close.
- Weeks 15 and later: 451 games, +.62 (this dump leaves out the bowl opt-out term, which the other football branch holds).
- With FPI in the margin (FBS games of 2024-25): +.15. Without it: +.34.
- No gradient by returning offense, returning quarterback production or incoming transfers in weeks 1-4 (+.19 to +.28 in
  every band), so a prior weight that varies by team has no pocket to work on. Neutral sites +.49.
- 2023-2025 alone: +.23 overall, week 1 +.81, FBS against FCS +.74, Power 4 against Group of 5 +.65, weeks 2-14 near +.1.

The gap is mostly spread, not lean: a constant lean of 2 points on games with an error sd near 16 costs about .1 of
absolute error, and the pockets above cost .7 to 1.1. The model's margin differs from the close by 4.7 to 5 points a game
in those pockets, against 2.4 to 2.8 elsewhere.

NFL (`decomp_nfl.py`, `decomp_nfl_qb.py`, 3,028 lined games 2015-2025): +.162 (t 2.92), flat by week (-.09 to +.25),
by size of the close, by a change of starting quarterback (+.15 with none, +.23 with one) and by a new head coach. 57% of
the gap sits in the 677 games where model and close differ by 3.5 or more (+.41).

## Rows, seasons, metric

- CFB: `dump.mjs` writes every walk-forward game of the live history model (inputs, own margin, FPI gap, market gap,
  served margin). `core.py` rebuilds the served margin from those inputs to within 2e-6 of the model's own.
  Tune 2018-2021, held 2022-2025. The 2017 season only trains.
- NFL: `nfl_dump.py` writes the design of `scripts/games_wf/nfl_wf.py`. Tune 2015-2020, held 2021-2025.
- Metric: paired absolute error of the home margin on lined games, candidate minus shipped. t is clustered by game day in
  CFB and by season-week in the NFL.
- Gate: held t <= -2, the tune difference below 0, no guard worse at t > 1, and Holm at .05 over the tests registered for
  the sport. Guards: held win log loss (normal, sd 15 CFB, the fit's sd NFL), and held absolute error on the games the
  candidate does not target (FBS against FBS for C2).
- Each candidate is judged against the shipped chain alone. Nothing is re-cut after the held read.

## CFB tests (three, Holm over three)

- C1, carry of the market gap. The market gap input starts every team at 0 each season, so the first lined game of a
  season is priced with none of what the market said about the team last year. Candidate: a team starts on .3 of its
  final gap of the season before (`mdis(keep=.3)`). Tune sheet: keep .15 / .3 / .45 / .6 read -.004 / -.008 / -.011 /
  -.012 (t -1.09 / -1.09 / -.96 / -.83). Picked .3, the largest with tune t under -1.
- C2, a second stage for FBS against FCS games. FBS games get a second stage (the FPI stack, with a home term). FCS
  games are served on the first-stage margin alone. Candidate: result on [own margin, FBS side] over the FBS against FCS
  games of the seasons before (150 or more), applied to FCS games. No constant to tune. Tune: -.002 (t -.12), FCS games
  -.051 (t -.40).
- C3, the market gap as a filter. The shipped update moves each side a fixed .2 of the surprise. Candidate: a scalar
  filter a team with variance v, gain v / (v home + v away + 1), v starting at 1.5 each season and growing .1 a game
  (`mdis(kal=(1.5, .1))`). Tune grid v0 .33 to 2.5 by q 0 to .1: best -.0026 (t -.22) at (1.5, .1).

Screened on the tune seasons and not scored on held ones, since a candidate with the wrong sign on tune cannot pass:

- Huber loss in the margin weights (d 6 to 28): +.001 to +.008 (t +.3 to +1.0); FBS against FCS games +.03 to +.12
  (t +2.8 to +3.7). The blowouts it weighs down are the games the FCS inputs are fit on.
- A boosted residual on the linear chain (depth 2, shrink .05, 25 to 200 rounds): +.019 to +.119 (t +1.5 to +3.2).
- Margin weights weighted toward recent seasons (half-life 2, 4, 8): +.000 to +.002.
- The conference-tier weight following the last 1, 2 or 3 seasons: -.002 to +.001 overall, Power 4 against Group of 5
  games +.003 to +.018.

Weighed and not run:

- Prior weight by team from returning production and staff change: no gradient in the decomposition, and the CBB form
  failed (rating-uncertainty note, Oct 21).
- Stack weights that vary over the season: the stack exists from 2023, so only 2024 and 2025 can be scored and there is
  no tune season. A retest row is added for the end of 2026.
- A second, differently built model to average with: the FPI stack is that. A ridge rating on earlier closes failed
  against the market gap (`cfb_rank_market_form`), and Massey, Sagarin and SP+ have no clean archive here.

## NFL tests (two, Holm over two)

- N1, key-number win chance: P(home win) from the normal's mass at each whole margin times how much more often that
  margin comes up (multipliers from the seasons before). By symmetry it should move the win chance very little. Tune:
  win log loss .61486 to .61490 (t +.29). Wrong sign on tune, so it is not scored on held seasons. Cover chances
  already read `scripts/cover.py`, which is empirical.
- N2, Huber loss in the margin weights, d 14. NFL weights are plain least squares on a design with a quarterback term
  and two injury terms, and a few blowouts can pull those. Tune: d 7 / 10 / 14 / 20 read -.023 / -.021 / -.017 / -.006
  (t -1.86 / -1.97 / -2.22 / -1.27). Picked 14, the lowest tune t. Guards: held win log loss, held playoff games.

Weighed and not run in the NFL: a state-space rating (failed stacked, t -.7, Oct 21), a boosted residual (held t -.75,
Oct 23), FPI and nfelo beside the model (`nfl_fpi_stack`, `nfl_rank_public_stack`), recency-weighted training and a
week-1 flag (Oct 15). The decomposition shows no pocket for a week, size or quarterback-change form.

## If a test passes

It goes into the live path in full (model code, fit file, `--test`), with the research margin and the live margin shown
equal on live rows, and the walk-forward file's builder named for a rerun after the merge.

## Results (Dec 21, read once)

CFB, held 2022-2025 (3,437 lined games, shipped 12.313), `cfb_results.json`:

- C1 carry .3: 12.300, -.012 (t -1.51, p .066). FBS against FCS games -.067 (t -2.21), week 1 -.087 (t -1.50), win log
  loss level. Short of the gate.
- C2 FBS against FCS second stage: 12.358, +.045 (t 2.12). Win log loss worse (t 2.90). Failed.
- C3 filter: 12.300, -.013 (t -1.94, p .026 against Holm's .017). All four seasons the right sign, win log loss t -1.76.
  Short of the gate.

NFL, held 2021-2025 (1,424 lined games, shipped 9.988), `nfl_results.json`:

- N2 Huber 14: 9.990, +.003 (t .34). Failed. The tune gain did not repeat.
- N1 key-number win chance: `nfl_core.py held` prints it beside N2, so it was read: .62441 to .62449 (t .31). Failed.

Nothing ships. Retest rows: `cfb_market_gap_memory`, `cfb_stack_by_week`, `cfb_game_structure_dec21`,
`nfl_game_loss_keynum`.
