# Hockey pass, Jan 2 2027: what is tested, written before any held-out score was read

Three tests. 2026-27 is a lockbox and no loader below reads it as an outcome (`LAST = 2026`). The ship bar is the held
read at |t| >= `bar.t` in data/gate_bar_research.json (2.45), the same sign on the tune seasons, and no guard worse.

## S1. The lineup a season sim runs on
`simulate()` rates each team for every game left on the lineup it dressed last (`Model.lineup`, weight .377), so a star who
sat out last night is out until April. scripts/nhl_sim_backtest.py, which set the sims' shrink and spread, leaves that term
out altogether, so the sims are not run on the inputs they were tuned on.
Arms: `last` (live), `none` (the term at 0), `m10` (mean value of the last ten lineups), `season` (mean of every lineup this season).
Rows: each regular-season game, rated on the team parts as they stood 14, 30 and 60 days before it (same season), one loss a
game = the mean log loss over the horizons it has. Weights walk forward (seasons before). Tune 2014-2020, held 2021-2026,
t clustered by season and month. The arm is picked on tune, then held is read for that arm against `last`.
Guard: the Brier sum of playoffs, division and Cup in the sims (checkpoints after 10, 20, 41, 61 games, each arm on its
own walk-forward shrink and spread) not worse at t > 1. If it ships, the sims' shrink and spread are refit with the term in.
The next-game ranking and the games on the board keep the last lineup.

## S2. The stay chance (3Y and IN 3Y) for a player who missed time
The hurdle (data/nhl_exit_fit.json) reads this season's pace, age, minutes pace and games share. It was fit with a
full-season games share at every point of the season, and is served on the share so far.
Rows: skaters 2012-2023 at a quarter, half and three quarters of the season, with the games each had really dressed for by
then (scripts/data/nhl_lineups.json.gz) and his season rates; outcome in the NHL in any of the next three seasons (stay) and
in season three (il). Arms: `live` (the shipped coefficients), `refit` (same inputs, fit on the real partial shares), `hist`
(refit plus his minutes a season over the two seasons before, and a flag for none). Each season held out in turn; tune
seasons 2012-2017, held 2018-2023, log loss, t clustered by player. Guard: squared error of 3Y WAR (stay x the shipped conditional line) not worse at t > 1.
The simplest arm that clears the bar against `live` ships; `hist` over `refit` only if it also clears the bar against `refit`.

## S3. Newcomers in the game model's lineup value
A skater with no season before this one is priced at replacement all year, however long he has held his place.
Arm: one more input, `nw` = home less away sum over dressed newcomers of n / (n + 20), n = the games he had dressed for
this season before the last lineup. Walk-forward log loss on lined games (`nhl_games.evidence`), tune 2021-23, held 2024-26,
t clustered by day.

## S2b. Added after S2 was read, before S2b was scored
S2's rows carry the season's full rates, while the shipped coefficients were fit on rates with a partial season's noise, so
part of the refit's gain over `live` there is a footing of my own making and S2 ships nothing. S2b repeats it with the
shipped fit's own noise (`nhl_proj_research.noise`, MoneyPuck components), each player's noise and minutes set by the games he
had really played by that point, skaters from the lineups file and goalies from the game logs, at the live grid's shares
(.1 .2 .35 .5 .75, and 1 for `hist`). Arms for the stay chances as in S2. Arms for 3Y: `live` (shipped stay x shipped line),
`refit` (both refit on the real footing), `hist` (both with the two history inputs). Rows 2012-2023, each season held out,
tune 2012-2017, held 2018-2023, t clustered by player. Gate: held t <= -2.45 on the in-league log loss and on the 3Y squared
error, same sign on tune, for the arm against `live`; `hist` over `refit` by the same rule against `refit` on either of the two
with the other not worse at t > 1. Skaters and goalies decide apart. Guard: calibration of the in-league chance, worst tenth no wider than now.

## S2c. Added after S2b was read, before S2c was scored
S2b: for skaters `refit` passed on both measures, `hist` did not clear the bar against it; goalies read under the bar and keep
what is live. The group the question started from, regulars hurt early this season, still came out low on 3Y under every arm
(given .86 to 1.22, became 1.61), because history entered as minutes alone and a star's minutes are worth more than a plug's.
One more arm, `rate`: the stay chances as `hist`, and in the 3Y line one column more, his Marcel WAR a minute x his minutes a season
over the two seasons before. Same rows, seasons, gate and clusters, scored against `refit` (skaters) and `live` (goalies), for each
group held t <= -2.45 on the 3Y squared error with the in-league log loss not worse at t > 1, same sign on tune.
