# NHL and hockey prospects, ARKMETRICS audit: pre-registration (Dec 17 2026, written before any scoring)

Data: static/data/nhl-war/2009..2026.json (the season files as committed; 2027.json is the 2026-27 lockbox and is never
opened), MoneyPuck season summaries 2007-08 to 2025-26 (scripts/.cache/nhl/mp, pulled by warm.py), the schedule's games,
and each mover's ice time by team from api-web's club-stats (warm.py; the stats API's game logs answer 400 to the old
query form today, so the research harness reads the club-stats split, games x ice time a game, in their place).

## R. Rescore (no gate, reported as it comes out)
The Nov 24 audit scored the raw HPM (nested weights) as pWAR. The board's pWAR has since been put on next season's WAR
a 60 (Nov 28, twice). R scores the board's pWAR with coefficients fit leaving the scored season out:
- R1 player level: season n rate against season n+1 WAR a 60 (100+ minutes both seasons, n+1 minutes weighted), r and
  weighted MSE, by F / D / G and all skaters, for the board's pWAR a 60 (LOSO coefficients), raw pWAR (pw0), Marcel WAR
  (1 / .7 / .5, 1,600 minutes), WAR a 60 itself, MoneyPuck game score a 60 (public), points a 60.
- R2 team level: the Nov 24 harness (scripts/research/metric_audit_nov24/nhl/audit.py: season n rate x season n+1 ice
  time against season n+1 goal differential a game), same list, the board's pWAR on LOSO coefficients.
- R3 sides: the descriptive WAR's offense and defense parts (go, gd; goalies in gd) against each team's goals for and
  against a game, same season, slope held out by season.
The question R answers: whether one player number now leads at both levels, or whether the predictive pick stays split
(pWAR for teams, Marcel WAR for a player).

## Candidates (one Holm family of 7, alpha .05, one sided)
Harness: scripts/research/pwar_nov28/nhl.py as it stands (rows = every player-season S 2010-25 with 100+ minutes in S and
S+1; target WAR a 60 in S+1 weighted by S+1 minutes; leave one season out; time split fit 2010-16, test 2017-25).
Base = the shipped form of each group in data/nhl_pwar_cal.json (F: HPM components + shrink share + Marcel WAR + age,
age^2; D: raw pWAR + Marcel WAR at 3,200 minutes + age, age^2; G: raw pWAR). Each candidate adds its terms to the base.
Pass (the harness gate, unchanged): paired t <= -2 on squared error x minutes, time split t <= -2, most seasons won,
calibration slope .8 to 1.2, and Holm p < .05 on the LOSO t across the seven. Skater guard: the next-season team R2
of R2 with the candidate's rate must not fall by more than .005 against the board's pWAR.

Skaters (each run on F and on D; a group ships alone if it alone passes, the family counts the candidate once at its
weaker group's p when both are claimed):
- S1 game score. Marcel of MoneyPuck's game score a 60 (S, S-1, S-2 at the HPM's weights and shrink), centred on the
  group. The public number led the raw pWAR on the Nov 24 player test (.423 against .347); this asks whether it carries
  anything the components, Marcel WAR and age do not.
- S2 shot share. Marcel of the 5-on-5 on-ice shot attempt rates for and against relative to his team with him off the
  ice (the evf / eva construction on shot attempts in place of xG), two terms. Shot attempts stabilize faster than xG.
- S3 own credit and team share. The Marcel WAR split in two: the part credited to him (on-ice relative xG, special
  teams, finishing, penalties) and the even share of his team's leftover xG, each a Marcel rate with its own
  coefficient, in place of the one Marcel WAR term. The leftover share is his team's quality, which a move does not carry.

Goalies (target = next season's WAR a 60, which is GSAx a 60 over replacement):
- G1 long window. GSAx a 60 over every earlier season on file at weights .75^j, 8,000 minutes of shrink to the group
  mean, beside the raw pWAR. (The three-season Marcel at 4,000 to 16,000 minutes is retest pwar_nhl_goalie; the long
  window is the new part.)
- G2 danger. Marcel (1 / .7 / .5, 4,000 minutes) GSAx a 60 on low, medium and high danger shots, three terms.
- G3 team in net. The GSAx a 60 of the other goalies on his team that season (ice time weighted, 1,500 minutes of
  shrink to the league), one term: what the shot model misses about the team in front of him.
- G4 strength state. Marcel (1 / .7 / .5, 4,000 minutes) GSAx a 60 at 5-on-5 and on the penalty kill, two terms.

## Not tested (settled or registered; data/retests.json)
Role / ice time a game (nhl_war_role, pwar_nhl_round2_fail), centre aging, age x rate, Marcel weights, EV / ST split,
offense / defense WAR terms (pwar_nhl_round2_fail), defencemen's components (pwar_nhl_d_comps), goalie Marcel WAR, age
and workload (pwar_nhl_goalie, nhl_pwar_goalie_form), PP xG at .2, score and venue adjusted 5-on-5 xG alone, the
penalties term (invariant), PP / PK share and zone starts in OVR (ovr_round4_ideas), the career term inside pWAR
(ovr_nhl_shrink_pwar), OVR or pWAR in the game model's lineup value (ovr_game_rv_nhl), backup grade on Marcel, the
rookie newcomer mean, replacement by trailing seasons, and the hockey FV model (audited Dec 7 and Dec 8, not touched).

## Shipping
A passing skater or goalie form goes into data/nhl_pwar_cal.json through a ship step in the research script and
calibrate() in scripts/nhl_players.py, the season files are recalibrated from pw0, and OVR is refit on it the same day
(or the command is listed for the lead). Failures and near misses go to the handoff as data/retests.json entries.
