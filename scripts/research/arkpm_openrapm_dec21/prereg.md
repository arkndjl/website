# OpenRAPM's layered shrink on pARKPM (Dec 21 2026, written before any number was read)

Noah asked whether OpenRAPM (Nathan Walker, github.com/bbstats/openrapm, openrapm.com) can improve ARKPM. Its published
ratings are not read: their terms (LICENSE-RATINGS.md in that repository) bar collecting the files by script and any use
for AI, and nothing here reads them. Its code is MIT, but a build needs stats.nba.com play-by-play and dashboards, which
this environment cannot reach, and days of pulls. So the test ports the one part of its method that no earlier ARKPM test
has tried.

Already tried and failed on pARKPM, not redone: a prior-informed ridge RAPM on ESPN stints shrunk to pARKPM
(`arkpm_rapm_dec18/`), box stats projected and mapped to RAPM (`arkpm_epm_dec18/`), blends of public RAPM-family tables
(`arkpm_ideas_dec18/`). Every one helped the player test or tied it and lost next-season team net R2.

What is new is OpenRAPM's shrink (`prior_shrink.py`, its experiments 65 and 106): every rating is split into the prior's
part and the games' part, each of those into his team's possession-weighted mean and his deviation from it, and each of
the four pieces a side gets its own multiplier fitted on games the rating never saw. One multiplier on the whole RAPM
deviation, which is what the Dec 18 penalty grid amounts to, cannot let the lineups move credit inside a team while
holding the team's level at the box line.

Build, as of the end of season n (nothing later is read; 2026-27 is never read):

- Prior part: pARKPM's offensive and defensive sides for season n (`soxpm`, `sdxpm`).
- Games' part: the Dec 18 ridge's deviation from that prior (three seasons of ESPN stints, home and lead controlled),
  fixed now at half-life 180 days and penalty 15,000 possessions, the grid point nearest a one-season fit at OpenRAPM's
  penalty (13,037); 50,000 is reported beside it. A player with no deviation has a games' part of 0.
- Team split: his team is his main team in season n (the ARKPM file's `tm`), the weight his minutes; each part is split
  into the team's minutes-weighted mean over its players with a pARKPM and his deviation from it.
- Candidate side = sum over the four pieces of multiplier x piece. Live pARKPM = every multiplier 1, games' part 0.

Arm A (house gate): the eight multipliers (four a side) are one least-squares fit on the other player pairs, target next
season's ARKPM, weighted by next-season minutes (the player test's own weights), no intercept. Pass = held-out player RMSE
below live (paired per-season t <= -2) AND next-season team net R2 above live on the nine team pairs (paired resample,
P(better) >= .9). A pass ships.

Arm B (team fit): the eight multipliers are one least-squares fit, with an intercept, of next-season team net rating on
the eight minutes-weighted team sums of the pieces over next season's roster, on the other team pairs (the team test's own
form, `team_rows`). Pass = held-out team R2 above live, P(better) >= .9, and player RMSE no worse (t < 2). Arm B departs
from the house gate, so a pass goes to Noah as his call.

Arm C (control): Arm A with the games' part left out (four multipliers on pARKPM's own team and within pieces), so a
gain can be told apart from a rescaling of the box line.

Holm over the three arms. Reported either way: each arm's multipliers by fold, pooled and by side.
