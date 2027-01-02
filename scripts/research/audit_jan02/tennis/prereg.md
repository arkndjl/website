# Tennis sweep, Jan 2 2027: registered before any score was read

Data: results through Nov 10 2026 (later ones are the lockbox). Ship bar |t| >= 2.45 (`bar.t` in data/gate_bar_research.json).

## M: match model (log loss, tour-level main draws, walk-forward, weights from the three seasons before)

Base = the live blend on the history with one id a player (scripts/tennis_ids.py). Tune 2012-22, held 2023 to Nov 10 2026,
t clustered by tournament. An arm ships when the held gain passes the bar, the tune gain has the same sign, and three of the
four held seasons are better.

- M1 ace rate, both tours (also read by tour): each player's ace rate over the last 52 weeks before the match, shrunk toward
  his tour's mean by 800 service points, A minus B, one more input in the blend.
- M2 points rating by certainty: the points (Kalman) gap multiplied by 1 - var / prior var, var the mean of the two players'.
  It takes the place of nothing: one more input.
- M3 home country: 1 when A plays in his own country and B does not, -1 the other way, 0 otherwise. Countries from a map
  of tour-level event names, unmapped events 0.

## P: prospect grades in January

The January model grades every player a season older overnight while his ranking and his results have not moved: 31 grades
fell on Jan 1 2027. The outcome (the peak at 22 to 28) is the same for a player's October row and his January row, so both are reads
of one number.

- P1: the January grade as the plain mean of the January model on the new season and the October model on the season before
  (players with both rows, else the January grade alone). Births 1979-97, each birth year graded by a fit without it, squared error
  against the outcome, t clustered by player. Ships at the bar when births 1994-97 graded by a fit on 1979-93 agree in sign, for
  each tour alone. Also read, and not a gate: the mean move from October to January by grade band, against what the players became.

## X: xHold and xBreak on the forecast scale (retest `tennis_xhold_scale`, pulled forward; registered Jan 2 before scoring)

- X1: on Dec 31 of 2011 to 2025 the serve and return sides behind xHold / xBreak (pside less the top 100's mean) go through the
  game chain as shown and with each side times a slope, the slope fit on the seasons before (all players, by tour and side, least
  squares of next season's hold or break rate on the shown column less its mean). Outcome: next season's tour-level hold and break rate, players with 500+ service games, cut to 150+ when a season
  has under 20 such players. Each form keeps an intercept fit on the seasons before, so only the spread is tested. Scored 2015 to 2026 (through Nov 10),
  squared error by season. Ships at t <= -2.45 over seasons on hold and break together, better in 9 of 12.
