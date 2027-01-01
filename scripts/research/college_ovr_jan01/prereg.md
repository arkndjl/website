# College OVR, CFB: pre-registration (Jan 1 2027, written and committed before any arm is scored)

Noah, Jan 1 2027: an OVR for college players that works apart from FV. FV stays the 20-80 grade of NFL value; OVR is
the college counterpart of the pro OVR, a 0-99 grade of the college production we expect from him next season.

Lockbox: no 2026 row is read by a test (rows from `metric_audit_nov24/cfb/export.mjs`, PFN impact rows 2019-25, ESPN
FBS results). Pairs: season n predicting n+1, n = 2019 ... 2024 (six pairs). OL, CB and S have PFN lines from 2024
only, so they enter one pair (2024 -> 2025) and take the coefficients fit on the other seven positions.

## Target and statistic
Target = next season's college WAR rate at a full share, v = CWAR_V[pos] + SAV_W[pos] x z (points a game over a
replacement starter, the rate behind College WAR, the CFB next-season pick on Applying ARKMETRICS), for players with a
next-season share of .4 or more, weighted by that share. Statistic = weighted squared error a player against the
base, t over players, and pairs better of six. Ship bar |t| >= 2.45 (data/gate_bar_research.json, Dec 26) and 4 of
6 pairs better. Guard: next season's team SRS from the predicted rates x next-season exposure (the harness's
`pred_rows` form), held out by pair, may not be worse at t >= 1.

## Base
B0: this season's rate as College WAR serves it (v on his season-n z). Players with no graded season n take the
position mean of the low-exposure graded players (the harness fill).

## Arms (each on the one before it; an arm that fails is dropped and the next is read on the last one that passed)
- A1 seasons: z* = (sum_k w_k e_k z_k) / (sum_k w_k e_k + K) over seasons n, n-1, n-2, w = 1 / .7 / .5, e = games
  share, K from {.25, .5, 1, 1.5, 2, 3} on the training pairs, then the slope of next z on z* fit on the training
  pairs by position group (QB, skill, front, back).
- A2 development: + b x (years in college at n), from his HS class in the ARK stars pack (joined by the shared name key
  and school, else a unique name in the last six classes), b fit on the training pairs; missing = the position mean.
- A3 pedigree: + c x his HS index (the pack's `ind`, centred within position), c fit on the training pairs, shrunk
  with z* (c x K / (sum w e + K)), so pedigree weighs most where he has played least.
- A4 low-visibility players (no graded season n, graded at .4+ in n+1: backups, redshirts, newcomers): fill = the
  position's mean first-season z + d x ind + f x years, fit on the training pairs; scored on those players alone
  against the B0 fill.

## Scale (not a test)
OVR reads the predicted full-share rate on the pro OVR's shared scale (scripts/ovr.py): 80 at rank 4 x FBS teams, 86
at rank .8 x teams, soft cap above 90, floor 20, with the NFL OVR's half blend of the pooled rate and the rate within
his position (OL .7 within). FV is never an input: the two are meant to disagree where NFL value and college
production part.
