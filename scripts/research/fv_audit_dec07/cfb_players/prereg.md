# CFB player board FV audit, Dec 7 2026: preregistration

Written before either test was run. The diagnostics that led here (calib.py, odds.py, picks.py) are tables only and
fit nothing. Rows for both tests: scripts/data/cfb_alltime_rows.json.gz (every FBS season 2014-25 at QB, RB, WR, TE,
EDGE, DL, LB under the shipped weights, no consensus, no combine), outcome = NFL AV a season on the common horizon
(data/cfb_horizon.json) read back onto the FV scale (AV_BY_FV), drafts 2015-23 only (draft, or last season + 1, <= 2023).
The 2026-27 season is not read. Class = the draft that followed his last season.

## T1. Past-season grades: the `early` spread term from what is known, not from years on campus

Hypothesis. pastAtMean (scripts/fv_dist.mjs) sets `early` with the live rule (years >= 4 reads as his last season). For
a past season of a player who was on a roster the next season, that season is known not to be his last, so `early`
should be 1 whatever his years. The mean headline of those rows is closer to the outcome with early = 1.

Rows. PFN-era rows (season 2019 on) that were not the player's last season. No fit, so no split is needed: both
versions come from the shipped data/fv_dist.json.
A = mean with the live rule (as cfb-past.json and the all-time rows are written today). B = mean with early = 1.
Metric. Squared error of the mean against the outcome, paired by row, t clustered by class.
Gate. B better with clustered t >= 2; rows graded 40+ not worse; the rows the rule changes (years >= 4) better; the
box-era rows (2014-18, not last seasons), scored the same way as a second sample, agree in sign.
Ships if it passes. `--past` in scripts/cfb_fv_refit.mjs passes early = 1 for every past season of a player on this
season's board (ship.patch); static/data/cfb-past.json is rewritten at the next `--past` run (it needs the PFN cache).

## T2. Position terms in the grade to outcome map

Hypothesis. The scarcity ladder is counted on games and starter seasons by position (data/cfb_calibration.json tiers)
and carries hand multipliers by position (FV_QB_MID 1.6, FV_POS_VALUE, FV_TIER_FLOOR), while the outcome the headline
claims to be the mean of is NFL AV a season. One location for every position then leaves position gaps: quarterbacks
graded 30-50 and interior linemen, linebackers and tight ends graded 40+ become less than the grade says, running backs
and receivers more.

Rows. Every all-time row with a mature outcome (13,731), x = the season grade at its mean (fvx).
Base B0. outcome - 20 on (x - 20, max(0, x - 40)), one line for each of four cells (box era or PFN era, last season or
earlier season): 8 coefficients, least squares. This is the all-time list's box-era fit with a PFN-era line beside it.
Candidate B1. B0 plus, for each of QB, RB, TE, EDGE, DL, LB (WR is the reference), the two terms (x - 20) and
max(0, x - 40), shared by the four cells: 12 more coefficients.
Split. One draft class held out at a time (2015-23, nine classes). Predictions clipped to 20-80.
Metric. Squared error, paired by row, t clustered by class.
Gate. B1 better with clustered t >= 2; rows with x >= 50 not worse; a forward split (fit on classes through 2019,
scored on 2020-23) agrees in sign; the PFN-era rows alone, inside the class-out run, agree in sign.
Reported beside it, not gates: the held-out gap (became minus predicted) by position and band under B0.
Ships if it passes. Nothing on the live board directly: the live location lives in data/fv_dist.json, fit on rows that
are not in the repo (scripts/.cache/fvdist/cfb_rows.json, about 40 minutes with the PFN and DraftTek pulls). A pass
goes to retests_add.json as a hand test with the same terms in the location of scripts/fv_dist_fit.py, gate: held-out
RPS better in most classes, each class's top 64 no lower, mean given against became by position inside 2 FV at 40+.

## Not run, and why
- The 40+ / 50+ odds fix. The scorecard rows (consensus-blended, class held out) are not in the repo, and the all-time
  rows have no consensus: their last seasons graded 25-40 run cold only because the boards never lifted them, so a
  recalibration fit there would pass on an artifact. Earlier seasons alone have three classes. Written up as a retest.
- The grade to outcome recency map (near miss Nov 7). Its trigger (the 2024 and 2025 drafts with three NFL seasons) has
  not happened. Not rerun.
