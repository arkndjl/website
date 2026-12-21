# Hoops audit, Dec 21 2026: registered tests

Written before any held-out number below was looked at. The tune seasons were looked at while the form was chosen, and
that is said where it happened.

## Test 1. NBA season sims: games past the slate priced with each player's chance to be playing by then

The season sims (`season_views` in scripts/nba_games_build.py) price today's and tomorrow's games with the full
projection and every later game at the no-report lineup, where each rostered player counts at the chance that he plays
the team's next game given the games he has missed in a row. That chance is the right number for the next game and the
wrong one for a game in six weeks. A starter five games into an absence sits at 6% for every game left in the season,
and a healthy starter sits at 92.5% in April. The shipped form should leave error on the table for every team with a
rotation player out, and it should overstate how settled a healthy roster is far ahead.

- Rows: every regular-season game of 2014-15 to 2025-26 (`LAST = 2026`; 2026-27 is never loaded), scored from weekly
  snapshots of the walk (the end of every seventh game day), each game three or more days past the snapshot. A game's
  loss is its mean over the snapshots that price it.
- Base: the sims' own margin, the difference of the two teams' full-strength ratings at the snapshot (shipped weights
  on Elo, efficiency, market and lineup against baseline) plus home court.
- Candidate: the same margin plus the lineup weight times each team's change in lineup value when every rostered
  player counts at the share of players like him who played their team's game j games ahead. The share is a table by
  missed-games bucket (0, 1, 2-4, 5-14, 15 or more), role minutes a game (under 8, 8-20, 20-28, 28 and over) and games
  ahead (1-2, 3-5, 6-10, 11-20, 21-40, 41 or more), counted on the seasons before the scored one only. Nothing is
  tuned: the lineup weight is the shipped one and the table is a count.
- Looked at on tune (2014-15 to 2020-21) before this was written: a table by bucket and games ahead alone read margin
  MAE 10.1787 to 10.1655 (t -2.27), and the split by role minutes read 10.1787 to 10.1463 (t -5.51, win log loss
  t -4.00). The role split is the registered form.
- Held: 2021-22 to 2025-26. Metric: margin MAE, paired by game, t over game days.
- Gate: held t <= -2 with the tune sign, win log loss (normal, the fit's sd) not worse on held, and no games-ahead bin
  worse at t >= 2 on held. One test, so no Holm step.
- A pass ships the table (`data/nba_return_fit.json`, every season through 2025-26) into the sims' margins for games
  past the slate and into the playoff rounds at the last bin. The ARK Ranking (the next game's number), the Full and
  Inj columns and the slate's own projections do not change.
- The shipped weights and the play chance table were fit on every season, the held ones included. Both arms read the
  same ones, so the comparison is fair, but neither MAE is a clean out-of-sample level.

## Due retests

- `cbb_live_k_after_refit` and `cbb_odds_minutes_spread` both rebuild in-season boards from Barttorvik's game-by-game
  player lines (`scripts/.cache/cbb/games/`). The cache is not in this container and Barttorvik is not pulled around
  its bot check, so neither is run here. They stay due and wait on the game logs.

## Descriptive checks (no gate)

- Live margin error against the close by month for both game models, each live input beside its history, and the sums
  the sims must hold (16 playoff teams, one champion, a 76-team field).

## Test 2. NBA game model: weights fit without the games that have no box score behind their lineups

Added Dec 21 after test 1 was scored, and written before any score of this test was looked at. Found while checking
test 1's counts: in `scripts/nba_games_hist.json.gz` every Bulls and Pelicans game from 2012-13 to 2017-18 has no
player lines (ESPN lost them; its summary lists every player with no minutes). That is 82 games a team a season, 13% of
those six seasons, and 679 of the 15,479 rows the margin weights are fit on. In those rows one side's lineup is its
opening roster all season, with no absences, trades or minutes behind it. Looked at before this was written, with no
score read: the lineup input's sd is 5.97 on those rows against 2.13 on the other rows of the same seasons, and
leaving them out of one pooled least-squares fit moves the lineup weight from .76 to .85, efficiency from .39 to .48
and the market rating from .72 to .62. The live lineup input is built from full box scores, so the shipped weights were
fit partly on an input the live model never sees.

- Rows: the fit's own design (`nba_games_fit.design`, shipped params, play chances as of each game day), seasons
  2013-14 to 2025-26 (the last season is named; 2026-27 is not loaded).
- No-box rows: games of a team-season with player lines in under half of its regular-season games.
- Base: the fit's walk forward (`wf`: each season on every earlier row). Candidate: the same with the no-box rows left
  out of the training rows. Both arms price every row with the same inputs.
- Scored on rows that are not no-box rows. Tune 2014-15 to 2020-21, held 2021-22 to 2025-26.
- Two tests: (a) margin MAE, (b) total MAE with the totals weights masked the same way. Paired by game, t over game
  days.
- Gate: held t <= -2 with the tune sign, Holm over the two (the better one needs t <= -2.24). Margin guard: win log
  loss at the fit's sd not worse on held.
- A pass ships the mask in `nba_games_fit.py` (the walk forward, the input selection and the final weights), a refit
  with `--keep-params`, and the walk-forward file the picks read.
- Whatever the result, the fit gets a check that names any team-season with no box scores.
