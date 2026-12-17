# ARKMETRICS audit, CFB: pre-registration (Dec 17 2026, written and committed before any candidate was scored)

Lockbox: no 2026 row, game, score or release is read by any test below (2026 from week 11 on is the lockbox; the
research files stop at 2025). Holm over the six tests of this file (A1, A2, A3, B1, C1a, C1b), one-sided, alpha .05.
Not retested (don't-redo lists and data/retests.json): Marcel on cWAR, experience delta, position weights refit, XV as
a predictor, XV by side, a G5 discount, neutral-EPA inputs, schedule in WAR, team-adjusted WAR (`cfb_team_adj_war`),
XPS (`xps_cfb`), the QB top-end FV stretch, special teams in the game model, returning QB quality in the roster prior.

## A. Predictive player value (the returning-production pick: cWAR, held-out next-season team R2 .256)
Harness: scripts/research/metric_audit_nov24/cfb/harness.py as it stands (rows from its export.mjs: PFN impact rows
2019-25, ESPN results, no CFBD), seven positions graded every season, six season pairs. Target = next season's team SRS
from season n value x season n+1 exposure, slope fit on the other pairs (teamOOS). Statistic = paired squared error a
team-season against cWAR, t over team-seasons, pairs better of 6. Guard: player r within position must not drop by
more than .01. Pass = Holm and 5 of 6 pairs. Ship = the predictive value the returning and builder contexts read
(a board field beside WAR), nothing on a tie.
- A1 reliability weights by position: value = CWAR_V + SAV_W x rho_g x z, rho_g = the slope of next season's z on
  this season's z for the position (exposure .4+ next season), measured on the other pairs. A position whose grade
  repeats less is pulled harder toward its mean. (P4 on Nov 24 refit free position weights on team results and lost;
  this takes the weight from the player repeat alone.)
- A2 recruiting pedigree in the returning player's value: z' = z + b x s, s = his HS ARK stars (scripts/data/
  arkstars_hist_cfb.json.gz, the pack as built; joined by the shared name key and school, else the name alone when one
  recruit of the last six classes carries it; no match = 1 star, the site's rule) centred on the position's graded
  players, b = the coefficient of s in next z on (z, s), all positions pooled, on the other pairs.
- A3 recruiting pedigree for players with no graded season n (true newcomers and backups, today the low-exposure group
  mean): fill = group mean + c x s x SAV_W, c = slope of a first graded season's z on s, on the other pairs.

## B. A predictive rate for running backs (pSV/60 is QB only)
- B1 rushing pSV: scripts/data/sv_hist.json.gz RB rows (runs only through 2024; the 2025 row counts targets too, so
  2025 as a target season is rebuilt on runs alone from the cfbfastR release when it can be pulled, else left out and
  said so). Form = the shipped QB form: points over replacement a carry over seasons S, S-1, S-2 at carry weights
  1 / .7 / .5, shrunk to the RB mean with K carries, K from (50 ... 3600) on the training seasons. Target = next
  season's rate, 100+ carries next season, weight = next carries, leave one target season out. Pass = against the raw
  season rate paired t <= -2 (Holm), 7 of the target seasons better (of 9 or 10), calibration slope .8 to 1.2. The Nov 23
  test (port_nov23 C1) pooled QBs and RBs; this is the RB rows alone. Ship = a pSV/60 column on the skill players tab
  for RBs (fit and served on runs alone), display only. WR and TE wait on target ids (retest `xps_cfb` names the date).

## C. The descriptive team number (the ARK Ranking is predictive; no résumé number is shown)
The committee model (scripts/cfb_cfp.py) already computes wins above a bubble team (WAB) as an input and the sim
draws it; no page shows it. Test with that script's own rows (CFP releases 2017-25, fit 2017-21, held 2022-25): a
Plackett-Luce model on ONE input, scored by the held-out log likelihood of the committee's final release.
- C1a WAB on the game model's walk-forward rating (the committee model's own input).
- C1b WAB on a season-only rating (ridge SRS of that season's results before the release, no prior): the form a
  descriptive number has to take.
Baselines: losses, wins and losses (two inputs), win %, the rating alone, the season-only SRS alone. Pass = better
held-out final-release log likelihood than every one-input baseline and than wins and losses, in 3 of 4 held seasons
against each, and paired t <= -2 over the 24 held releases against the best baseline (Holm). Reliability reported:
odd / even game split. Ship (display, no model change): a WAB column on the ARK Ranking table beside the record, in
the season-only form if C1b passes (the committee model keeps its own input untouched).

## Not a test
Context map, board and card check, and the true freshmen lead (FV or the season stat) reported as an open call.
