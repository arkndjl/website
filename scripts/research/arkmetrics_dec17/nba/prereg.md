# ARKMETRICS audit, NBA: pre-registration (Dec 17 2026, written and committed before any candidate was scored)

Data: static/data/nba-xpm/<S>.json for S <= 2026 (2027.json, the lockbox season, is never opened by a research
script), /mnt/project-files/cbb/xpm/players.csv and teams.csv (Basketball-Reference per 100 and advanced lines, team
ratings), Basketball-Reference season pages (opponent totals, pulled once into scripts/.cache/nba/lg_<S>.html at one
request every four seconds), scripts/nba_pbox_hist.json.gz and scripts/nba_games_hist.json.gz (ESPN box lines 2019-26)
for T5. Harness: scripts/nba_pxpm_research.py (R.team_rows, R.pl_rows, R.TEAMPAIRS = nine season pairs, R.PLPAIRS =
fifteen pairs 2011-25 -> 2012-26) and the side targets of scripts/nba_side_research.py. Looked at before writing this,
no candidate scored: the shipped pXPM reads team net R2 .674 and player RMSE 1.211 on this harness, and
data/nba_side_research.json (O-XPM .645, its box blend .658, O-BPM .617, O-DPM .643; D-XPM .447).

Not rerun (registered or failed already): blend weights by side (`xpm_side_weights`), the size of the D role term
(`xpm_role_d`), on-off and box terms by side (`xpm_onoff_side`), pXPM shrink by side and age by position
(`pwar_nba_side_posage`), pXPM k / history weights with no new input, offense on its team-adjusted number in pXPM
(`pxpm_d_board`), VORX by position or season (`nba_vorx_pos`, `nba_vorx_level`), the game model on pXPM, 1Y / 3Y on pXPM
or rXPM, the per-game mean as a season number (port B2), OVR inputs (`ovr_round2_ideas`, `ovr_round3_ideas`).

Every fitted setting is picked leaving one season pair out (on the other pairs), the held-out pair is scored and the
per-pair differences give the paired t. Family for Holm: T1, T2, T3, T4, T5 (five tests, one primary number each).

## T1 pXPM: three-point luck out of the offensive read
Candidate: each season's O-XPM that pXPM reads (this season and the two before) loses lam x L, where
L = 3 x (3PA per 100 possessions) x (3P% - expected 3P%), and expected 3P% = (3PM + k x prior) / (3PA + k) with
prior = a + b x FT% (a, b by least squares on players with 200+ threes attempted, training seasons only; FT% shrunk to
the league by 50 attempts). Grid: lam in {0, .25, .5, .75, 1}, k in {150, 300, 600} attempts. lam 0 is the live pXPM.
Primary: next-season player XPM RMSE (250+ MP next season, weighted by those minutes), fifteen pairs. Pass: t <= -2 on
the per-pair RMSE difference and more than half the pairs better. Guard: next-season team net R2 (nine pairs) not lower
by more than .003.

## T2 pXPM: opponent three-point luck out of the defensive read
Candidate: the D-XPM that pXPM reads (the board's team-adjusted D-XPM of this season and the two before) gains
lam x Lt / 5 for every player by team stint minutes, Lt = 3 x (opponent 3PA per 100 possessions) x (opponent 3P% -
league 3P%), so a team whose opponents shot over the league from three is read as a better defense than its rating
(possessions from the team's pace and games; a traded player takes his stints by minutes). Grid: lam in {0, .25, .5,
.75, 1}. The board's D-XPM itself does not change (a descriptive number keeps the points allowed).
Primary: next-season team defense R2 from pD-XPM, nine pairs. Pass: t >= 2 on the per-pair R2 difference and at least
6 of 9 pairs better. Guards: pXPM team net R2 not lower, player RMSE (fifteen pairs) not higher by more than .003.

## T3 O-XPM: the team adjustment handed out by usage
The even team adjustment costs O-XPM next-season team offense (.658 on the box blend, .645 adjusted). Candidate: the
team's offensive adjustment A is handed out in proportion to (usage / the team's minutes-weighted mean usage)^g, scaled
so the team still sums to its rating (same-season fit stays whole). Grid: g in {0, .5, 1, 1.5}; g 0 is the live O-XPM.
A second arm, reported beside it and not in the family: a share s of the adjustment kept (s in {0, .25, .5, .75, 1}),
which breaks the same-season sum and so could only ship as pXPM's read.
Primary: next-season team offense R2, nine pairs. Pass: t >= 2 on the per-pair R2 difference and at least 6 of 9 pairs.
Guard: next-season player r against next season's O-BPM and O-DPM (mean of the two) not lower by more than .005.

## T4 pXPM interval: a spread by sample in place of one spread for everyone
New submetric (working label `pXPM +/-`): the standard deviation of next season's XPM around pXPM as
sd^2 = s0^2 + s1^2 x K / (K + W), W = this season's minutes + .35 x last season's + .1 x the season before (pXPM's own
weights). s0, s1, K by maximum likelihood on the training pairs (K grid 200, 500, 1000, 2000). Baseline: one sd for
everyone (training pairs' RMS error).
Primary: mean Gaussian log loss of next season's XPM (250+ MP next season, unweighted), fifteen pairs. Pass: t <= -2 on
the per-pair difference, more than half the pairs better, and the held-out 80% interval covers between .75 and .85 of
players in each of three bands of W (under 800, 800 to 2000, over 2000). Reliability reported: the correlation between
the stated sd and the absolute error.

## T5 single-game number (descriptive, one game)
The site has no player number for one game. Candidates, each a rate a 48 for a player-game with 10+ minutes, ESPN box
lines 2019-26: (a) Game Score a 48 (the naive box number), (b) raw plus-minus a 48, (c) `gXPM`: Game Score a 48 centred
on the game and moved by one amount a team so 5 x the minutes-weighted mean is the team's margin a 48 (the port round's
game-anchored value), (d) `gXPM-b`: (c) with the box part refit as a ridge of season rXPM on a-48 box rates from the
seasons before (walk forward) before the same anchor.
Primary: agreement with the season's descriptive pick: by season, the minutes-weighted r between a player's mean
single-game value and his season rXPM (500+ MP), eight seasons. Pass for a candidate: above both (a) and (b) with
t >= 2 over the seasons. Reported beside it: odd / even game reliability at 20 games a half, and how much of the game
margin the five-man sum carries (1 by construction for c and d). A pass makes it the pick for the single-game context
and a lead for a box score column; nothing on the site changes in this pass without a page that shows game lines.

## Context numbers scored without a candidate (not tests)
The season_rate, side, next-season and team contexts are filled from committed research files where they exist
(data/nba_side_research.json, data/nba_pxpm_research.json, data/nba_vorx_research.json, research/ovr_research.json,
data/rank_vs_public_research.json); the live pXPM's two harness numbers above go into results.json as measured.
