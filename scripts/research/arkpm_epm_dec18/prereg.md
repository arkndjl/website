# What EPM's method could add to pARKPM (Dec 18 2026, written before any number was read)

Noah asked for the public accounts of how Dunks & Threes' EPM is built and whether any of it can improve ARKPM. EPM's
values stay unread (paywall and terms, Oct 30 and Nov 17), so this reads the method only: the site's own page
(dunksandthrees.com/about/epm), Taylor Snarr's release threads of February 2020 and October 2024, and the secondary
explainers that repeat them.

The method, as published: (1) Estimated Skills, each box and tracking stat projected by its own model, past games under
an exponential decay picked stat by stat (by days or by possessions), with age, opponent, home court and rest as
adjustments; (2) two statistical plus-minus models fit to multi-season RAPM (box 2003-04 on, tracking defense 2017-18 on)
and applied to the skills; (3) that number as the prior of an exponentially decayed ridge RAPM over every possession
since 2001-02, with home court and the rubber band effect controlled; (4) a season's Actual EPM starting from the
preseason expectation and moving to the season's results with sample, low-possession players pulled to replacement level,
a luck adjustment the page names and does not describe.

What ARKPM already holds or has already tested: the RAPM step and its controls need possession-level lineups the site
does not parse, and every public RAPM blend failed the team gate (LEBRON, RAPTOR, RAPM, HAPM, xRAPM, xpmhoops); tracking
defense failed as hustle and matchup terms on D-ARKPM (Nov 19); the in-season prior passed on players and failed in the
game model (Oct 23); three-point luck passed on players and failed its team guard (Dec 17); the pull to a replacement-level
role mean and the aging curve are in pARKPM. The piece never tried is (1) with (2): pARKPM weights whole seasons of the
finished metric 1 / .35 / .1 with one padding of 200 minutes, so a three-point percentage and a rebound rate are trusted
alike, where EPM lets each stat set its own memory and padding before the plus-minus formula reads it.

Tests, each against live pARKPM (`soxpm`, `sdxpm`), point in time, seasons 2009-10 on (Basketball-Reference per-100 lines):

1. Skills. Thirteen stats a player season: 3PA, 2PA, FTA, ORB, DRB, AST, STL, BLK, TOV and PF per 100 (denominator
   minutes) and 3P%, 2P% and FT% (denominator attempts). Each stat's projection for next season is
   (k x mean + sum_j d^j x D_j x value_j) / (k + sum_j d^j x D_j) over this season and the two before, the mean his position
   group's that season (guard, forward, center), with k and d picked for that stat alone on next season's value
   (weighted by next season's denominator). A statistical plus-minus by side is a minutes-weighted ridge of same-season
   O-ARKPM and D-ARKPM (the board's defensive number) on makes and attempts from the three ranges and the seven other
   rates, players with 500+ minutes. The term is SPM(skills) minus SPM(the same stats projected the way pARKPM projects
   everything: d^j = 1 / .35 / .1, k = 200 minutes), so it holds only what stat-by-stat memory changes. Candidate:
   pARKPM side + lam x term side, lam in .25, .5, .75, 1 by side (16 pairs, and 0 / 0 is live).
2. Skills with age: test 1 with each percentage's projection moved by a quadratic in age fit to its own next-season
   miss (EPM: age matters to the three-point percentage more than to the rates).
3. Straight blend: pARKPM side + w x (SPM(skills) side + pARKPM's aging share - pARKPM side), w in .1, .2, .3, .5 by side.

Every k, d, ridge weight, age curve, lam and w is picked without the held-out season pair (2011-12 to 2025-26 pairs) and
the held-out values are then scored. Pass (the Nov 24 gate): held-out player RMSE against next season's ARKPM below live
pARKPM in a paired per-season t-test, t <= -2, AND next-season team net R2 above live pARKPM on the nine team pairs
(paired resample, P(better) >= .9). Three tests, Holm on the player t. A pass goes to pARKPM and the models that read it
the same day; a failure goes in data/retests.json. The stat models' picks (k and d a stat) are reported either way.

Caveat fixed now: the target is our own ARKPM, half of which is DARKO's DPM, itself built from stat-by-stat projections,
so the season values pARKPM averages already carry some of this; the team test is the one neither side built.
