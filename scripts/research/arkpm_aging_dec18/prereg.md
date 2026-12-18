# pARKPM's aging curve (Dec 18 2026)

Written after the first read, so this is an honest account rather than a clean preregistration. The Dec 18 study of
xpmhoops and LEBRON (scripts/research/arkpm_ideas_dec18/) found live pARKPM missing players 31 to 33 by -.15 a season and
34 and over by -.32. Noah asked to correct it and rework the curve as far as it would go.

The old curve is the delta method on ARKPM (nba_games.aging_curve): the change from one season to the next among players
with minutes in both, weighted by the harmonic mean of the two minutes, quadratic in age, clipped 20-36. A player who
falls out of the league never enters it, and the curve is added to a shrunk projection it was never fit against.

Gate, the Nov 24 pARKPM gate: held-out player RMSE against next season's ARKPM (players with 250+ minutes, weighted by
them) below the old curve in a paired per-season t-test, t <= -2, AND next-season team net R2 above it on the nine team
pairs (paired resample, P(better) >= .9). Every curve is fit only on seasons that ended by the season it projects from
(walk forward, stricter than leaving one season out). The baseline is the old curve rebuilt the same way, so file
rounding does not count for or against either.

Forms tried, eleven in all, two rounds (test.py, FORMS): the delta method clipped at 40, weighted by first-season minutes
(less survivor weighting); the miss of pARKPM before aging fit directly (res) as a quadratic clipped 20-36 or 19-40,
hinges at 24 / 27 / 30 / 33, a cubic, by side, on top of the old curve, and one slope past 30. With eleven tries a
Holm bar would sit near t -3; the shipped form clears -3.06 on players and P .93 on teams, and its neighbours (res:quad,
top:quad) land within .0001 of it, so the gain does not hang on the pick.
