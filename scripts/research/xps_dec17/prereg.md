# XPS: points a player adds per 60 snaps over an average player at his position (NFL; CFB port)

Written Dec 17 2026, before any held-out season was read. Noah's ask: a rate metric for football like XPM, per snap
instead of per minute, that measures how well a player plays on the snaps he gets, shrunk, relative to his position,
a true-talent read built from advanced numbers and not season value, with each position weighted on its own metrics.

## Data

nflverse play-by-play and participation (every player on the field on every play, 2016-2025), PFR advanced stats
(2018 on), rosters, snap counts. Regular season, scrimmage plays (pass, run, sacks, scrambles), no kneels or spikes, no
two-point tries, win chance between 2% and 98% at the snap. CFB has no participation data (nobody publishes who is on
the field), so the college port is limited to what a play names: passer, rusher and target.

## The metric

1. On-field read (PM): every season a ridge regression of each play's EPA on the 22 players on the field, offense and
   defense effects apart (RAPM), so a player is credited for what happens while he is out there, net of the other 21.
   The ridge weight is picked by fivefold cross-validation on play EPA inside the tune seasons.
2. Box parts, per snap or per opportunity, oriented so up is good, by position group (QB, RB, WR, TE, OL, EDGE, IDL,
   LB, CB, S): EPA a dropback, CPOE, sack and interception rates, scramble value (QB); EPA a carry, success, yards after
   contact and broken tackles a touch, receiving EPA, targets and yards a pass snap on the field (RB); receiving EPA,
   yards, targets and first downs a pass snap on the field, catch rate and YAC over expected, drops (WR, TE); penalties
   a snap and the pressure and sack rate on dropbacks with him on the field (OL); pressures, sacks, QB hits a pass snap,
   tackles for loss and stops a run snap, missed tackles, penalties (EDGE, IDL, LB); targets, yards, touchdowns and
   EPA allowed in coverage a pass snap, passes defensed and interceptions, stops, missed tackles (LB, CB, S).
3. Each part is z-scored inside the position group and season, then shrunk by its own sample, z x n / (n + K), K from
   odd/even game split-half reliability, and pooled over seasons S, S-1, S-2 at weights fit on the tune seasons.
4. Weights a position: next season's PM (the held-out season's own ridge fit, in EPA a play) on the shrunk parts and
   the shrunk PM, ridge, each part kept only with the sign football says. XPS = 60 x the fitted value, in points a 60
   snaps, 0 = an average player at his position that season.

## Split

Pairs (season S feeds a prediction of S+1). Tune: S+1 in 2017-2021. Held out: S+1 in 2022-2025, walk forward (a
held-out season's weights, K and pooling weights are fit only on pairs whose S+1 came before it). 2026-27 is the
lockbox and is not read.

## Gates (held-out pairs only)

- G1, team (primary): each team's next-season EPA a play margin (offense EPA a play less defense EPA a play allowed)
  from the players' season-S metric times their next-season share of the side's snaps, summed over both sides,
  linearly calibrated on earlier seasons. XPS against pXP/60 (the board's predictive rate). Paired t on team-season
  squared error.
- G2, player: next-season PM a snap (independent plays, a ridge fit on that season alone), weighted by next-season
  snaps, each metric linearly calibrated inside the position on earlier pairs. XPS against pXP/60, paired t on
  player-pair squared error, pooled and by position.
- Ship: XPS goes on the NFL boards if it beats pXP/60 on G1 or G2 at t <= -2 and loses on neither past t +1. A
  position where XPS loses G2 at t >= 2 is named in the result.
- Reported, deciding nothing: year-to-year r by position, the public reads on G2 by position (EPA a dropback and the
  EPA + CPOE composite for QBs, EPA a carry for RBs, yards a pass snap on the field for WR and TE, pressure rate for
  EDGE and IDL, passer rating allowed for CB and S), rXP/60 beside pXP/60.
- T3, model to model (cross-model rule): if XPS ships, NFL OVR read from XPS in place of pXP/60 goes through the OVR
  gate (scripts/research/ovr_nov28/); a fail goes in data/retests.json.

## CFB

The same parts a play names (QB, RB, WR, TE), per dropback, carry and target, z inside position and season, shrunk the
same way. No PM (no participation), so the weights a position are fit on next-season team offensive EPA a play from
the returning players' parts times their next-season share of the side's touches. Gate: beats pSV/60 for QBs and the
raw EPA a play for the rest on next-season player EPA a play, held out 2022-2025, t <= -2. Defenders and linemen get
no college XPS: no public source says who was on the field.

## Amendments (Dec 17, after round 1's held-out read; each round was picked on the tune seasons only)

- Round 2 (`fit2.py`): the weights a position fit on next season's plays, each play's EPA on the season-before parts
  of the 22 players on the field (offense +, defense -), a count of players with no read a group, an intercept.
- Round 3 (`fit3.py`): round 1 with the market's read (draft slot on a rookie deal, cap share after it, the signal
  pXP/60's prior reads) as one more part, and XPS beside pXP/60 in one calibration.
- Three looks at the same held-out seasons: any later pass would need a season none of them saw.

## Result (Dec 17)

Held out 2022-25, walk forward, 4,289 player pairs and 128 team-seasons. Lower is better on both gates.

- Round 1 (`results_r1.json`): G2 player, next-season PM a snap x 10^4, XPS .253 against pXP/60 .255 (t -0.85), rXP/60
  .257, the position mean .268. G1 team, next-season EPA margin, R2 XPS .172 against pXP/60 .218 (t +1.16). Fails.
  By position (G2), XPS against pXP/60: WR .283 to .304 (t -2.12), QB .274 to .254 (t +1.73), every other position
  inside a t of 1. XPS does not beat the position mean at RB, TE, IDL, LB, CB or S.
- Round 2 (`results_r2.json`): G2 .263 against .255 (t +4.68, OL t +6.02), G1 R2 .175 (t +1.12). Fails.
- Round 3 (`results_r3.json`): XPS with the market part G2 .255 (t +0.18; worse than plain XPS, t +2.21), G1 R2 .184
  (t +1.44). XPS added to pXP/60: G2 .252 against .255 (t -1.92; WR t -2.33, OL t -2.31), G1 R2 .237 against .239
  (t +0.11). Fails.
- Public reads on G2 (round 1, XPS against each): QB EPA a dropback .274 to .284 (t -0.79), EPA + CPOE .289 (t -1.03),
  RB EPA a carry .247 (t -0.57), WR yards a pass snap .304 (t -2.21), TE .278 (t -1.14), EDGE pressure rate .211
  (t -2.06), IDL .189 (t +0.98), CB passer rating allowed .209 (t -0.01), S .201 (t +0.78).
- Year to year r of the on-field read (300+ snaps both seasons): QB .36, OL .31, WR .29, RB .24, S .21, TE .19, LB .19,
  EDGE .18, IDL .12, CB .09.
- CFB (`results_cfb.json`, QB and RB): QB XPS ties pSV/60 on next-season EPA a play (18.73 against 18.74 x 10^3,
  t -0.02, 603 pairs). RB XPS beats the registered rival, raw EPA a carry (16.33 against 17.30, t -2.67, 731 pairs),
  and ties the same Marcel shrink on EPA a carry (16.47, t -0.69), so the gain is the shrink, not the parts. WR and TE
  were not run: target ids are on every college pass only from 2025.

Nothing ships on the gate. Retests `xps_nfl` and `xps_cfb` in data/retests.json.

## The merge into pXP/60 (Dec 17, after the result)

Noah asked for XPS to go into pXP/60 for WRs and OL, the two positions where it helped beside pXP/60 in round 3.
Before anything went live, `merge.py` scored pXP/60 + c x XPS (c fit on earlier pairs, no intercept) on pXP/60's own
target, next-season rXP/60 with 100+ snaps, and `merge_g2.py` on this study's target, with XPS from the same season
(lag 0) and from the season before (lag 1, the only form a board has during a season, since nflverse posts the
participation file after it).

- rXP/60 (`merge.json`): WR .3414 to .3432 at lag 0 (t +0.62) and .3430 at lag 1 (t +1.06), OL .0258 flat at both
  (t -0.19, -0.31). The fitted c at lag 1 is about zero for WRs (-.016) and negative for OL (-.081).
- On-field read (`merge_g2.json`, x 10^4): WR .304 to .287 at lag 0 (t -2.33) and .303 at lag 1 (t -0.43), OL .336 to
  .330 at lag 0 (t -2.31) and .337 at lag 1 (t +1.83).

Noah kept pXP/60 as it is. Retest `xps_pxp_merge` reads both targets again once the 2026 participation file posts.
