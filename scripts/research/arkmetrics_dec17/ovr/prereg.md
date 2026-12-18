# OVR refit after the Dec 17 metric changes (registered before any comparison was scored)

Why: OVR reads each sport's predictive rate, and three of them moved on Dec 17 2026 (NHL pWAR: forwards read on-ice shot
attempts and defencemen game score; soccer p/90: recalibrated after keepers' saves moved to shots on target). The audit
also found that `rows()` in scripts/research/ovr_nov28/nba.py and nhl.py took the 2026-27 season file as the outcome of the
2025-26 rows, so the Nov 28 and Nov 30 OVR tests for the NBA and the NHL read part of the lockbox season. Both now stop at
2025-26 outcomes (`last=2025`).

Seen before this was written: which inputs the rounds pick when they are rerun from nothing on today's files (they differ
from the shipped lists in every group). Not seen: any score of the shipped form against that pick, or of the shipped inputs
one at a time.

Rule (the Nov 30 rule of scripts/research/dxpm_nov30/ovr_refit.py, for every group: nba, nhlF, nhlD, nhlG, soccer), on
the engine and gate of scripts/research/ovr_nov28 (leave one season out; next-season rate error, next-season value r,
team R2; pass = |t| >= 2 on one and no loss past t = 1 on the others):

1. kept: the inputs OVR serves today, refit on today's rows.
2. chain: the inputs run.py, round2.py, round3.py and round4.py pick when rerun in order on today's rows.
3. The kept inputs stay, with their weights refit, unless the chain's form passes the gate against the kept form. If it
   passes, the chain's form ships in that group.
4. Reported, not decided on: each kept input left out of the kept form (does it still pass against the form without it).
   An input that no longer passes goes to data/retests.json; it is not dropped today.

No 2026-27 outcome is read. Holm over the five group decisions.
