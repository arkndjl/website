# ARKMETRICS audit, NFL (Dec 17 2026): pre-registration

Written and committed before any candidate below was scored. Data: board replays 2016-25, whole season and weeks 1-9
(`scripts/research/metric_audit_nov24/nfl/prep.py`, `sv_prep.py`, `scripts/nfl_xv.py --prep`), special teams plays
2016-25 (`scripts/nfl_st_war.py`). No 2026 file is read. Harness: `scripts/research/metric_audit_nov24/nfl/audit.py`
(describe held out, predict team) and `scripts/nfl_rate_research.py` (next-season rXP/60).

Not retested (settled or registered): the .6 / .4 AV / XV blend and ALPHA_PIN, XV per side, pXR/60, aXP/60, neutral and
fumble-neutral EPA, SV as a pXP/60 prior, pXP/60 with age or a snap-share prior (`pwar_nfl_age_role`), a per-snap rate
from participation data (`xps_nfl`, `xps_pxp_merge`), OVR inputs (`ovr_nfl_ideas`), the half blend and the OL weight,
depth grade / xAAV / 1Y / 3Y on pXP/60 or XV, kickoffs in WAR.

## Family (Holm over the four)

### D1 descriptive rate: XV a 60 snaps over the average regular, against rXP/60
- Context: the descriptive rate on qualified boards. rXP/60 is the rate of WAA, which is .6 AV WAR + .4 XV; XV alone is
  the most descriptive count (.604 held out against .401 for WAR).
- Candidate: xvr = XV - (the sub-position's average value x share), the XV twin of WAA, read per share.
- Target: the audit's held-out describe. Weeks 1-9 value a share x weeks 10+ exposure -> weeks 10+ team points by side,
  netted to margin, slope fit without the season, 2018-25. Primary rows: players qualified through week 9 (40% of the
  side's snaps); all rows reported beside it.
- Pass: paired t <= -2 on squared errors (team seasons) and better in 6 of 8 seasons. Reported, no gate: year-to-year
  r of each rate among players qualified in both seasons.
- If it passes: a column on the WAR board (working label XV/60), the descriptive rate of the page. pXP/60 keeps its
  target until P1 says otherwise.

### P1 pXP/60 by component (stabilization by component)
- rXP/60 is .6 of an AV rate and .4 of an XV rate, and the two carry forward at different speeds. Candidate: the shipped
  form (marcelM: seasons 1 / .7 / .5, K a group, prior = sub-position mean moved by the market) run on the AV part and
  on the XV part separately, each with its own K a group and its own means and market slopes, then .6 x pAV + .4 x pXV.
  Seasons before 2018 have no XV, so there the XV part is the AV part, as on the board.
- Target: pXP/60's own. Next season's rXP/60, 100+ snaps, weighted by next season's snaps, one target season left out
  (K and the slopes picked on the other seasons), 2016-24 -> 2017-25.
- Pass: paired t <= -2 against marcelM over player-seasons and better in 7 of 9 seasons. Guard: predict team (the
  audit's next-season team margin from n rate x n+1 snaps, held-out R2, 2018-24 pairs) not lower by more than .005.

### P2 pXP/60 season weights by group (recency)
- The 1 / .7 / .5 weights were set, never fit. Candidate: per group, the pair for S-1 and S-2 picked with K on the
  training seasons from (.7, .5), (.5, .25), (.9, .8), (.35, .1), (1, 1).
- Target, split and pass rule as P1 (against marcelM, t <= -2, 7 of 9 seasons).

### P3 a predictive rate for kickers and punters
- Kickers and punters have no predictive number: pXP/60 leaves them out and the ST credit is one season shrunk.
  Candidate: points over expected a play over three seasons at 1 / .7 / .5, shrunk to zero by K plays (K picked on the
  training seasons; kick = FG + XP, punt apart).
- Target: next season's points over expected a play, 30+ plays next season, weighted by them, one target season left
  out, 2016-24 -> 2017-25, kickers and punters pooled (each also reported apart; kick and punt returns reported, not
  in the gate).
- Pass: paired t <= -2 against the one-season shrink (the shipped K) and against zero, better than the one-season
  shrink in 6 of 9 seasons.
- If it passes: a column on the kickers and punters views (working label pFG+ / pPunt+ on the tab's own scale).

## Registered, not run here (no time or no data in reach)
- SV shrunk within the season by plays (QB, skill, defenders): SV's held-out describe is .284 / .073 / .045 inside its
  three tabs against XV's .537 / .444 / .267. Needs play counts in the SV replay (`sv_prep.py` keeps sums only).
