# CFB FV: standout seasons (Jan 1 2027)

Written before any arm was scored. Noah (Jan 1): the FV should account for standout seasons and players the grade sees
little of. The production term is linear in the blended, shrunk PFN z, so a season two SD above the pool counts exactly twice
one SD above it. Earlier candidate rounds (cfb_fv_refit.mjs CAND_KEYS) tried the best season (`peak`), change on last season
(`slope`), this season over the blend (`recent`), production in years 1-2 (`young1`), production x youth (`zXage`) and seasons
above the mean (`nSeasons`), each as a linear term; none tried the top of the production scale on its own.

## Arms (one family; candidate stage, `node scripts/cfb_fv_refit.mjs --eval --stage=cand --gates`, PFN classes 2019-23)
Each is z'd within its position-season pool and enters the composite at a weight per SD picked on the training classes from the
stage's grid, one class held out at a time, pooled and by position (QB, RB, WR, TE, EDGE, DL, LB).
- **zHi**: max(0, this season's z - 1), the part of a standout season above one SD.
- **bHi**: max(0, the 5/4/3 blend of his seasons' z - 1), the same on the blend.
- **pHi**: max(0, best season z - 1.5), one great season anywhere in the window.
- **yHi**: zHi in years 1-2 on campus only, the standout freshman or sophomore.

## Gate
The ship bar: fold t >= bar.t in data/gate_bar_research.json (2.45 on Dec 26), at least 4 of 5 classes, within-position
Spearman and the top 32 a class (AV and capital) not worse, forward (weight on 2014-18, scored on 2019-23) not worse. A
by-position pass counts as one of 32 tests (4 arms x 8), so it needs the same bar. A pass is then scored through the served
chain (board blend and odds refit) before it ships, the Dec 23 lesson.
