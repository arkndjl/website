# Our own decayed RAPM with pARKPM as its prior (Dec 18 2026, written before any number was read)

The half of EPM's method that `scripts/research/arkpm_epm_dec18/` left alone: an exponentially decayed ridge RAPM over
possessions, shrunk toward a forward-looking prior, with home court and the rubber band effect controlled. The site does
parse lineups (ESPN play-by-play, `scripts/nba_lineups.py`: ten players, seconds, points and estimated possessions a
stint), and a first own RAPM was built on them on Nov 5 (one season at a time, shrunk to that season's box ARKPM): it
failed the team test and the game model. This build differs in the three things EPM's page names: the prior is pARKPM
(three seasons, padded, the projection and not the season's box line), the possessions run across seasons under a decay
by days, and the score margin enters as a control.

Build, as of the end of season n (nothing later is read; the 2026-27 season is never read):

- Rows: regular-season stints of seasons n, n-1 and n-2, garbage time out, both fives complete, two rows a stint (each
  side's offense). y = 100 x points / possessions minus that season's league mean; weight = possessions x
  .5^(days before the last game of season n / H).
- Columns: an offensive and a defensive coefficient a player (ESPN id, joined to the ARKPM files by name within the
  season), home offense, and the offense's lead when the stint began (clipped at 25, in tens of points; the rubber
  band). The two controls are not penalised.
- Prior: each player's coefficients shrink toward pARKPM's two sides for season n with its aging share taken back out
  (`soxpm` - .75 x (`sxpm` - `sxn`), `sdxpm` - .25 x the same); a player with no pARKPM takes its role mean at no minutes
  (-1.5 / -.5). Ridge penalty lam on the deviation from the prior, in possessions.
- Candidate: pARKPM side + the fitted deviation for that side, so lam to infinity is live pARKPM.
- Grid: H in 180, 365, 730 days; lam in 2,000, 5,000, 15,000, 50,000.

Pairs: player pairs 2013-14 to 2024-25 (season n to n + 1; ESPN play-by-play is pulled from 2012-13), the nine team
pairs of `scripts/nba_pxpm_research.py`. Baseline: live pARKPM on the same pairs.

Arm A, the house gate (Nov 24): each fold picks the grid point with the lowest player RMSE against next season's ARKPM on
the other pairs; pass = held-out player RMSE below live in a paired per-season t-test, t <= -2, AND next-season team net
R2 above live on the nine pairs (paired resample, P(better) >= .9). A pass ships to pARKPM and the models that read it.

Arm B, picked on teams: lineup results are by construction what the box line does not hold, and the player target is a
box metric, so arm A may pick the largest penalty whatever the lineups know. Arm B picks the grid point (or live) with
the highest pooled team net R2 on the other team pairs and scores the held-out pair. Pass = held-out team R2 above live
with P(better) >= .9 and the player RMSE no worse than live (paired t < 2). Arm B departs from the house gate, so a pass
is put to Noah as his call and is not shipped by itself.

Two arms, Holm over the two. Reported either way: each grid point's pooled numbers, the picks, the fitted home court and
rubber band coefficients, and the same test by side (team offense and defense R2). A failure goes in data/retests.json.

Caveats fixed now: possessions are estimated from the box events inside a stint, not counted; ESPN's play-by-play loses
some games and some fives each season (reported); the join by name can miss a player, who then keeps live pARKPM.
