# CFB FV: standout seasons, the production shrink and the frame (Jan 1 2027)

Arms in prereg.md, run on the PFN classes 2019-23 with the candidate stage of scripts/cfb_fv_refit.mjs (`--eval --stage=cand
--gates --cand=<keys>`), each term's weight per SD picked on the training classes, one class held out, pooled and at each of
the seven graded positions; numbers in results.json. 56 tests, none near the ship bar (2.45): the best was frameC|DL at t 1.31.

## Standout seasons (round 1, 32 tests)
The top of the production scale on its own, past the linear term the grade already has: this season above one SD (`zHi`), the
blend above one SD (`bHi`), the best season above 1.5 SD (`pHi`) and `zHi` in years 1-2 (`yHi`). Pooled, all four read t -1.0
to -1.5 and won no class; the best by position was yHi|RB at t .95 (3 of 5). A great season already counts in full through the
production term, and the part above one SD says nothing more about the NFL. The earlier linear versions (`peak`, `recent`,
`young1`, `zXage`) had failed the same way.

## Production shrink (round 2)
`kLo`, the blend shrunk at a third of FV_K less the blend at FV_K, so a weight on it is a lighter shrink. The training classes
picked a heavier shrink for QBs in four of five folds (weight -.2), and held out it lost everywhere (QB t -1.51, DL -2.90, RB
-2.37, WR -2.25). A half season of dropbacks does not settle faster than FV_K assumes.

## Frame (round 2, Noah's question on a 6-1, 208 QB)
`frameC`, the frame term's own FV points added again, where a negative weight would say the frame costs too much: pooled t .25,
QB -.92 with the training folds picking more frame, not less, in four of five. `light`, a listing under 212 lb, at QB t -1.38.
The frame is where the held-out read puts it. The Oct 14 QB check (data/cfb_frame_backtest.json) is the size of it: of 114 QBs
listed under 212 lb with the same production, 8.8% were drafted against 25% of the rest, and 0.13 AV a season against 0.97.
