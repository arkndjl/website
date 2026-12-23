# CFB and CBB ARK Rankings: the ranking's own weights, and a market gap a conference shares (Dec 23 2026)

Written after the tune seasons were read and before any arm below was scored on a held season. 2026-27 is the lockbox:
no result of it is read here. Two tests, Holm at .05 one-sided over the two.

## What was found

- CBB. The game model's weights are fit with ESPN's per-game forecast as one of the inputs. A ranking has no opponent,
  so it has no forecast, and `cbb_tourney.team_rating` puts the efficiency margin in the forecast's place at the
  forecast's weight. Its market gap is also read against the game model's margin, forecast included, and not against
  the ranking's own. So the ranking runs on weights fit for a different set of inputs.
- CFB. The ranking adds a coordinator term (up to 5.2 points a team on Dec 23) that the game model does not price. It
  is a regression of this season's results on coach scores that already hold this season's results, switched on at t 2
  in the same games, and never scored on games it had not seen. The history has no dated coach scores, so it cannot be.

## Tests

- T1, CBB (`cbb.py`): the ranking's own weights, fit on eff, elo, home, gc, confh and hatt (no forecast column), with the
  market gap built on that margin at the shipped step of .2 and its weight fit beside them. Against the ranking's margin
  as it is served. Tune 2016-20, 20,683 lined games between two D-I teams: 8.8727 to 8.8527 (t -3.73).
  Held 2021-26. Gate: lined games between two D-I teams t <= -2 (clustered by day), squared error, win log loss and
  every D-I game no worse (t < 1).
- T2, CFB (`cfb_confgap.py`): the market gap with a part a conference holds in common. After a lined game each side
  moves .2 of the surprise as now, and in a game across conferences each side's conference moves .04 of it. A team's gap
  is its own plus its conference's, and the FCS is one group. Weight fit on the seasons before, as now. Tune 2018-21:
  FBS games -.024 (t -2.26), all lined games -.024 (t -1.85); steps of .01 to .06 all read the same sign.
  Held 2022-25. Gate: lined FBS games t <= -2 (clustered by day), every lined game and win log loss no worse (t < 1).
- The coordinator term is not a test of the gate. A term with no held-out test does not belong in the ranking under the
  site's own rule. Read beside it, closes only: over 459 FBS games after a published ranking this season, the
  ranking's gap sat 2.93 points from the close with the term and 2.72 without it (t 2.14), slope .11 where a sound
  term reads 1 (`cfb_staff.py`). It comes out.

## Screened on tune and dropped, never scored held

- CBB: ESPN's earlier forecasts as a second running gap beside the market's (steps .05 to .3), all worse than T1 alone.
  The conference share of the market gap, .005 to .04, t -.91 to 1.92 on the ranking and -.13 to 1.92 on the game model.
  Efficiency, Elo and game control weights that move over the season (t .07 to 2.13), a curve or a cap on the efficiency
  gap (t 3.47, 3.38), a market gap weight that moves with games played (t -.21, -.59).
- CFB: the same shared gap by tier (Power 4, the rest, the FCS), t -.28 to -.49.

A pass ships into the live build the same day, read by the season sims and the tournament odds where they read the
rating. A fail goes to data/retests.json. T2 passing is run on every game model that carries a market gap a team.

## Results (held seasons read once, Dec 23 2026)

- T1 failed its gate. Lined games 9.0349 to 9.0309, t -1.13 where -2 was asked. Beside it: squared error t -2.74, win log
  loss .5223 to .5212 (t -5.05), .054 points nearer the close (t -12.73), every D-I game t -.35, the last two seasons
  9.0454 to 9.0467 (t .28) with log loss t -3.24. Shipped the same day on Noah's
  call, with the miss on record; retest `cbb_rank_own_weights`.
- T2 failed its gate. Lined FBS games 12.2153 to 12.2010, t -1.93 where -2 was asked. Every lined game 12.3128 to
  12.2873 (t -2.29), win log loss t -1.62. Not shipped; retest `cfb_market_gap_conf`.
- The coordinator term is out of the ranking (`cfb_rank_staff_term`).

## Second round: the CBB market gap read by who played (`pgap.py`, 2016-20 only)

The NBA filter over teams and players carried across in its plainest form, on ESPN box scores: a close with a starter out
is corrected for him before the team's running gap takes it. The corrected gap read 8.8383 against 8.8384 at its best
(t -.05) and worse at every larger size (t .29 to 3.83), so no held season was scored. The players missing from a team's last
game do help beside the shipped gap (8.8479 to 8.8384, t -3.02), which is the injury term the model already carries.
Retest `cbb_market_gap_players`.
