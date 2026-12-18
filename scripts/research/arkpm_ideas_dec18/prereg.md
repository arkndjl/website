# What xpmhoops XPM and LEBRON could add to pARKPM (Dec 18 2026, written before any number was read)

Noah asked whether anything in xpmhoops.com's XPM or BBall Index's LEBRON can improve ARKPM and VORA. Their blends into
XPM, the team model and the game model already failed (LEBRON, RAPTOR, RAPM Oct 29; HAPM and xRAPM Nov 5 to 24), so this
reads only what is new: xpmhoops' published values on the pARKPM built Nov 24 and refit Nov 30, and the pieces of their
methods that pARKPM does not have.

From xpmhoops' method page: lineup ridge on play-by-play with free throws and threes (a quarter of twos) replaced by the
shooter's expected make, a prior from twenty box rates plus age, height, draft slot and experience, an aging path that is
harder past 34, weights fit on next season's games. From LEBRON: a box prior whose inputs are padded by offensive role.

Tests, each against live pARKPM (`sxpm` in static/data/nba-xpm/<season>.json), point in time:

1. xpmhoops blend: pARKPM side + w x (their side - pARKPM side) for the players their file lists, w in 0, .1, .2, .3, .5
   by side (25 pairs).
2. LEBRON blend into pARKPM, the same grid (the old LEBRON tests read XPM, not this pARKPM).
3. Draft prior: -ln pick (undrafted 61) and ln(1 + seasons since the draft), each times K / (K + weighted minutes behind
   pARKPM), K 200, the same weights 1 / .35 / .1 as pARKPM.
4. Aging past 34: max(0, age - 33).
5. Role mean by position: guard, forward, center dummies (centre forward = mean of the two), times the same K factor.

Terms 3 to 5 are linear coefficients on the miss (next season's ARKPM minus pARKPM), split .75 / .25 between the sides
like the role mean. Every weight and coefficient is picked leaving one season out (2011-12 to 2025-26 pairs) on player
RMSE against next season's ARKPM, minutes weighted, players with 250+ next season; the held-out values are then scored.

Pass (the Nov 24 gate): held-out player RMSE below live pARKPM in a paired per-season t-test, t <= -2, AND next-season team
net R2 above live pARKPM on the nine team pairs (paired resample, P(better) >= .9). Five tests, so Holm on the player t:
the best one needs p < .01 (t about -2.98 at 14 df). Anything that passes goes to pARKPM and so to OVR, VORA and the
models that read pARKPM the same day; anything that fails goes in data/retests.json.

Caveats fixed now: xpmhoops' past seasons come from their current model, with settings chosen on seasons through 2025-26,
and LEBRON's history is the current version; both carry some look-ahead, which favors them. The target is our own ARKPM,
which favors terms that move pARKPM toward it; the team test is the one neither side built.
