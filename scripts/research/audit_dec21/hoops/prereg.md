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

# Second round (Dec 21): where the gap to the close is, and three filters

Written before any score of a held season below was looked at. Everything named here was chosen on the tune seasons
(NBA 2014-15 to 2020-21, CBB 2015-16 to 2019-20). The held seasons are the ones every earlier test used, so they are
not fresh; 2026-27 is not read.

## Decomposition on the tune seasons (`decomp.py nba tune`, `decomp.py cbb tune`)

- NBA, 8,874 lined games: 9.896 against 9.743, .153 behind. Games where a side has played 60 or more hold 56% of it
  (.301 a game, t 5.5) and the first two weeks 10% (.187). Games with little report news hold 84%. When model and close
  differ, the result sits 85% of the way to the close, so what the close knows is nearly all real.
- CBB, 22,477 lined games, without the availability terms (no Barttorvik logs here): 8.740 against 8.640, .100 behind. Conference
  games hold 85%, the first 30 days none, and games 3 or more points apart from the close hold two thirds. A few hundred
  closes, most of them neutral-site games of 2017-18 and 2018-19, are stored with the sides swapped: the moneyline or
  the result says so.

## Defect: last season's players stay on NBA rosters in the history

`Model.new_season` never emptied the rosters, so the history opens every season with everyone who ever left a team
still on it, his missed streak reset: 55 players a team on opening night 2025-26 against 13 on its opening roster. The
live build replaces the rosters with ESPN's. So the lineup input of the first weeks, the play-chance table (no report,
one game missed: .51 with them, .64 without) and the play-chance fit (`nba_play.py`) were measured on players who were
gone, and are served on players who are there. The rollover now starts a team on its opening roster (`OPEN_MIN`).
Looked at on tune: MAE 9.8972 to 9.8952 (t -.78), teams' first three games 9.979 to 9.907 (t -1.50).
This is a bug fix and needs no gate. It is taken back if held margin MAE is worse at t >= 1. The play-chance fit is
refit on the clean rows (each season on the seasons before) and scored on them against the old one.

## The three tests (Holm over the three)

N1. `mv`, NBA margin: a state-space filter over teams and players (`scripts/nba_mktval.py`). A close is a low-noise
reading of two teams with a known set of players expected, a result a noisy one of the players who played. The shipped
market rating keeps one number a team, so it cannot tell a team that got worse from a team missing a man, and a
traded player leaves his value behind. The team-only Kalman ratings of Oct 21 failed; the player states are the new part.
Settings (`MARGIN`) from about 25 forms on tune, all between -.012 and -.021. Tune: 9.8944 to 9.874, t -3.17.

N2. `mvt`, NBA total: the same filter with sums (`TOTAL`), about 25 forms on tune, most of them passing. Tune about -.05, t -2.7.

N3. `mdis`, CBB margin: the market gap from a filter (`MarketGap`) in place of steps of .2. It gives each team's gap
its uncertainty, reads the result beside the close, and bounds what one close can do. About 30 forms on tune.
Tune: all D-I games -.0272 (t -6.59), lined 8.8518 to 8.8361 (t -4.12). The same form on CBB totals was flat on tune
(t .49, best -.86) and is not tested.

- Each arm is one input of the walk-forward stack (each season on every earlier one). N1 and N2 are added to the fixed
  rosters' model, N3 replaces the present `mdis`.
- Held: NBA 2021-22 to 2025-26, CBB 2020-21 to 2025-26. Metric: MAE paired by game, t clustered by game day. NBA on all
  games, CBB on lined games between two D-I teams.
- Gate: t <= -2 and past Holm over the three. Guards: squared error no worse, win log loss at the fit's sd no worse
  (margins), CBB on every D-I game no worse, and 2024-25 and 2025-26 together no worse (the closes changed source).
- A pass ships into the fit, the daily build, the rankings and the season sims the same day.
- CBB runs without availability in both arms. A pass is refit like the Dec 9 refit: every weight but `inj` and `pinj`.

## Results (Dec 22, held seasons scored once, `filters.json`, `play_score.json`, `decomp.json`)

- Rosters: held margin MAE 10.7065 to 10.7023 (t -1.30), log loss t -1.46, first three games 10.418 to 10.364 (t -0.83),
  totals 14.4579 to 14.4534 (t -1.83). The fix stays.
- Play chances refit on the clean rows, 189,376 held player games each priced by the seasons before: log loss .17632 to
  .16977 (t -18.58), better in all five seasons. Doubtful and Out read slightly worse (t 2.18, 15.15, on chances under .04).
- N1 `mv` passed: 10.7023 to 10.6757 (t -2.54, Holm p .03), squared error t -2.80, win log loss .60300 to .60183 (t
  -1.82), every held season better, 2024-25 and 2025-26 together -.010 (t -0.61). Shipped as registered, beside `lin`. The
  fit's forward selection would drop `lin` next to it. That form was not registered, so it waits on `nba_market_filter_confirm`.
- N2 `mvt` failed: 14.4534 to 14.4498 (t -0.16). Retest `nba_total_market_filter`.
- N3 `mdis` failed on lined games: 9.0263 to 9.0237 (t -0.87). On every D-I game it read 9.5590 to 9.5350 (t -6.77),
  nearly all from games with no line, which the gate did not name. Retest `cbb_market_gap_filter`.
- Held decomposition, description only. NBA trailed the close by .137 before `mv` and .111 with it, and 46% of what is
  left still sits in games where both sides have played 60. CBB trailed by .040 (.090 on tune, 68% of it the one season
  2017-18 with its swapped closes), with 77% in conference games. So the CBB gap of .40 this season is ten times what the
  backtest shows and does not come from the model's structure. The NBA gap of .32 is over twice its backtest's.
