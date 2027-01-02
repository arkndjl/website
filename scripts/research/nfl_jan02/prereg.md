# NFL sweep, Jan 2 2027: registered before any held season was read

Data: the game model's own walk (scripts/nfl_games.py), seasons 2012 on for the weights, each season from 2015 predicted on the
seasons before it. Tune 2015-20, held 2021-25. 2026 is the lockbox and is not loaded. Bar: held MAE of the margin, t over season-weeks
at or under -2.45 (data/gate_bar_research.json), tune the same sign, squared error no worse. Two tests, no others.

## Q1. `mq`, a market rating that knows who the quarterback was
The shipped market rating moves each club by .2 of what its closing line missed by, and a line set with the backup in moves the club
the same as one set with the starter. Candidate: one filter over 32 club states and a state for every starting quarterback, each
close read as (club + quarterback) against (club + quarterback) plus home field, full covariance, the quarterback's state kept when
he changes clubs and between seasons. Base for a quarterback: `share` of the game model's own EPA quarterback term. The states are read
before the game's own line goes in. What the NBA's `mv` does with players (shipped Dec 22). Results-only state space ratings failed for
the NFL on Oct 21 and are not repeated; the closes as the reading and the quarterback states are the new part.

Grid on tune only: share 0 / .4, quarterback prior sd 2 / 3.5, club step 0 / .1 / .3 (variance a game), club prior sd 2 / 3, club carry .5 / .7,
beside `mkt` or in its place. The one form with the lowest tune MAE is read once on 2021-25.

## Q2. Playoff margins
The season sim has one club far past its title price (Buffalo .32 against .18 on Jan 2). Candidate: the margin of a playoff game times c,
c fit on 2015-20 playoff games by least squares on the result, read on 2021-25 playoff games by log loss at the model's sd. About 65 held
games, so a miss says little; the slope against the close is reported beside it and is not a gate.

## Results (Jan 2 2027, held read once; `results.json`)
- Q1 passed. Form: share .4, quarterback sd 2, club step .1, club sd 2, carry .7, beside `mkt`. Tune 9.9508 to 9.9494 (t -0.14, flat), held
  9.9877 to 9.8883 (t -4.84), squared error t -4.52, rmse to the close 2.735 to 2.542. Shipped as `mv` (scripts/nfl_mktval.py).
- Read after the gate, because the held gain is larger than the step toward the close explains: no later line reaches an earlier price (every
  line past a game scrambled, the prices before it unchanged); by season -.035, -.020, -.081, -.158, -.203 (2021 to 2025); games with a
  quarterback who is not the club's usual one -.140, the others -.067; five nearby forms held -.084 to -.102, the filter with no
  quarterback states -.021 (t -1.54). The filter is nearer the close than `mkt` in every season since 2015. Some of the held gain is
  likely chance: retest `nfl_market_qb_confirm` reads 2026 alone.
- Season odds from week 1 to week 17 with and without it (playoffs, division, wins, log loss a club): 2021-25 t -1.07, 2015-20 t -1.76, no part
  worse at t 1, so the ranking and the season sims read it too.
- Q2 failed: c .834, log loss .5750 to .5843 on 65 games (t 1.35). Retest `nfl_playoff_margin_shrink`.
