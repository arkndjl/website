# Hockey prospect FV audit, Dec 7 2026: preregistration

Written after the three diagnostics (diag_draft.py, diag_stage.py, diag_outcome.py) and before any test below was run.
Every hypothesis here was read off those residual tables, which are class-out but were looked at first, so the class-out
t alone is partly post hoc. The forward split (fit 2008-15, grade 2016-19) is the guard and is required in every gate.
Rows: scripts/data/hockey_rows.json.gz, classes 2008-19 (2,541 picks), outcome FV as the live fit builds it (raw pWAR,
`pw0`). No 2026-27 outcome is read: every 2008-19 pick's seven-season window ended by 2025-26.
Gates are fixed here and are not changed after the run.

Shared gate G (the one hockey_fv_drivers.py and hockey_fv_sweep2.py used): on top of the live kept columns,
class-out per-class MSE gain t >= 2 with 8 of 12 classes better; first-64-picks class-out MSE not worse and Spearman
not worse; forward MSE not worse and forward first-64 MSE not worse.

## T1 birth month (relative age), draft model and stage 1
Hypothesis: picks born early in the calendar year are graded too high for their slot and line, later months too low.
Not the tested "late" (born July on and under 18.5) or linear age: Sep 16 to Dec 31 births are the oldest in a class
and the youngest in their birth year. Column `bm` = (birth month - 6.5) / 5.5, 0 with no birth date.
Run: draft model live kept + bm; stage 1 live kept + bm (the stage reads the draft grade with bm left out, so the
stage test asks if it adds after a season). Gate G each. Ships: `bm` in CANDS (draft) and SNEW[1] where it passes;
`--fit --frozen` regenerates.

## T2 where he plays in stage seasons 2 to 4
Hypothesis: a pick whose main line that season is in a European pro league (`eur`) or in junior outside the CHL
(`ojr`: junior A, USHL, European junior) is graded too high at stages 2 to 4 (the model's `pro` flag pools Europe with
the AHL and NHL). Columns offered one at a time on top of each stage's live kept set (comp rebuilt as the fit does).
Gate G per stage and column. Ships: the column in SNEW at the stages where it passes.

## T3 top of the scale
Hypothesis: grades of 55+ run above what those picks became (draft band 60: -4.4, stages 1 to 3 top band -3.9 to
-4.6) because the outcome is capped at 80 and the fit is a line. Change: g' = g + c x max(0, g - 55), c fit inside each
fold on the training classes' fitted grades (one number; the knot 55 is fixed here). Draft, k1, k2, k3 separately.
Gate: among rows whose class-out grade is 55+, squared error falls with clustered t >= 2 across classes that have such
rows, and falls in two thirds of them; all-row MSE not worse; forward (c from 2008-15, graded on 2016-19) error on the
55+ rows falls. Ships: a `top` entry [knot, c] in the fit applied in grade() and sgrade().

## T4 goalie odds
Hypothesis: the outcome odds (one logistic on the grade for everyone) are wrong for goalies because a goalie's outcome
has no 32 to 44 rung (the 50-game gate): P(40+) too high, P(50+) too low. Change: goalie intercept and goalie x grade
slope in the p30, p40 and p50 logistics (p60 with a goalie term failed Nov 28 and is only reported).
Gate: class-out log loss over all picks, per-class difference t >= 2 and 8 of 12 classes, for each rung; forward log
loss better on 2016-19. A rung ships alone if it passes.

## T5 league offsets, draft model
Hypothesis: QMJHL and WHL picks come in under their grade, NCAA, USHL / NTDP and European pro picks over. The single
dummies (chl, ncaa, epro, usjr) and league NHLe slopes failed one at a time. New form: one shrunk offset a league
group (the eleven groups of diag_draft.py), mean training residual x n / (n + 50), fit inside each fold on the
training classes' fitted residuals, added to the held class. K = 50 fixed here.
Gate G (the offsets as one step). Ships: an `lgoff` table in the fit, read in feats().

## Not tests (no gate; reported for Noah's call)
- The outcome ladder on the pWAR now shown (calibrated) against the raw pWAR it is cut on: a change of target, so no
  held-out comparison can decide it. A refit on the shown column is written to this folder only.
- Class drift, provisional path, live board path: diagnostics.

## T6 skaters with no draft-year line (added after T1 to T5 ran, before this test ran)
Seen in diag_draft.py and diag_cs.py: a skater with no draft-year line of 5+ games enters the draft model with NHLe 0
(the `nhle_na` flag is not kept), 44 rows in 2008-19 (reached 2.4 above given, t 1.63), 31 in the 2021 class and 11 in
2026. Change: such a skater takes the NHLe typical of his slot (the `nhleSlot` line, ln slot to NHLe, fit inside each
fold on the training classes' skaters with a line) in place of 0.
Gate: squared error on the no-line skater rows falls, clustered t >= 2 across the classes that have them and two
thirds of those classes better; all-row class-out MSE not worse; forward (fit 2008-15, grade 2016-19) no-line rows
better. Ships: feats() reads the fit's nhleSlot line for a skater with no line.
