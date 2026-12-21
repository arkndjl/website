# CFB FV pedigree cap, held out (Dec 21 2026)

Written before any arm was scored.

## Question

Bryce Underwood (Michigan QB, the No. 1 recruit of 2025) grades FV 25 after a thin, weak college sample. His pedigree
term sits at the cap: `FV_HS = { w: 0.15, cap: 0.3 }` in scripts/fetch_cfb.mjs, so any 247 composite past about 2 SD
above the class mean adds the same .30. Noah asked whether that cap is too tight for a top recruit with little college
evidence behind him.

## Data

`node scripts/cfb_fv_refit.mjs --hsdump=<file> [--hscap=...]` (PFN seasons 2019-22, the board as it stood at the end of
each season, shipped weights, the same rows and outcomes as `--eval`): 5,769 graded rows, 3,211 last seasons and the
earlier seasons of players gone by 2023. 238 rows have a pedigree term at the cap (hsRaw > 2), 72 of them in their
first two years on campus. The harness has no On3 grade, so the live halving of the pedigree term for On3-graded players
does not apply here; the cap is the thing tested.

## Arms (fixed in advance, no fitting)

- base: cap .30 for every row (today)
- A: cap .45 for every row
- B: no cap (the largest hsRaw, 3.2, gives .48)
- C: cap .45 for rows in their first two years on campus (years <= 2), .30 otherwise
- D: no cap for years <= 2, .30 otherwise

## Measures

Primary: by held-out class (last season 2019-23: the earlier-season rows run to 2023), pooled r of avOf(FV) with NFL AV a season plus the mean
within-position r of FV with AV, on all rows (the harness objective). Gain = arm minus base, a class each; t = mean gain /
its standard error over the four classes.

Secondary: the same objective on draft capital; and, on the rows the cap binds, mean AV minus avOf(FV) (are capped top
recruits graded under what they became), base against each arm.

## Gate

An arm ships when its primary t >= 2 after Holm over the four arms, its capital gain is not negative, and its binding
rows' mean residual moves toward zero. Otherwise nothing ships and the cap goes into data/retests.json.
