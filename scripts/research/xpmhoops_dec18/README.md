# Result (Dec 18 2026)

`python3 scripts/research/xpmhoops_dec18/test.py` -> `data/xpmhoops_research.json`. Their file lists players with 1,000+
possessions, so every player it leaves out takes one value for every metric, and the test only reads how each metric rates
the same players. Nine season pairs, 2014-15 to 2025-26 without the bubble seasons, 2,000 bootstrap draws by pair.

| next season's team rating, R2 | xpmhoops | our XPM | our pXPM | BPM | DPM |
|---|---|---|---|---|---|
| net | .567 | .663 (t -3.95, theirs ahead 2 of 9) | .665 (t -3.81, 0 of 9) | .638 | .626 |

On the same players PER reads .529 and WS/48 .389. The XPM glossary card shows the net row (`glossary_gfx.py`).
| offense | .559 | .650 (t -3.00) | .654 (t -3.80) | | |
| defense | .334 | .429 (t -1.98) | .453 (t -2.50) | | |

Player r with next season's BPM and DPM halves (2,790 player seasons, 250+ minutes): xpmhoops .670, XPM .809, pXPM .832.
Same-season team net R2: xpmhoops .702, ours .994 (ours is team-adjusted). Their file with its own fill for the players it
leaves out reads .476.

Games, 2026-27 (lockbox, read only): 172 games with a forecast time, MAE xpmhoops 10.311, our game model 10.317, the close
10.192 (t -.04); all 201, 10.565 / 10.605 / 10.485. Their forecast is a full game model, as ours is, so this is not a read
on either player metric. Retest `xpmhoops_compare_2027` scores 2026-27 whole.

LEBRON (BBall Index, nbarapm.com's public table in scripts/nba_lebron.json.gz), added Dec 18 on the same players: team net
.629 (offense .611, defense .372); our XPM ahead by .034 (t 2.36, 5 of 9 pairs), pXPM .665. Player r with next season's BPM
and DPM halves .763.

VORA (was VORX) against Basketball-Reference's totals (`vora.py`): next season's team wins from the season-n totals of each
next-season roster, VORA .569, VORP .547 (t 3.14, VORA ahead in 7 of 9 pairs), WS .482 (t 5.30, 9 of 9).

Same-season team net R2 on the same players (`describe`): XPM .994, BPM .980, LEBRON .897, DPM .870, xpmhoops .702, PER .690,
WS/48 .249; XPM before its team adjustment .955, pXPM .937. XPM and BPM are adjusted to the team's rating, so both sit near 1
by construction (scripts/nba_rxpm_research.py).

## Time-decay RAPM (Dec 18, `tdrapm.py`)

nbarapm.com publishes one TD RAPM table (as of 2026-08-21, the end of 2025-26, half life 550 days, no prior) and no season
history, so the nine-pair test cannot be run on it. Two reads, same players, nothing shipped:

- Same season, 2025-26 team net R2: ARKPM .997 and BPM .988 (both adjusted to team ratings), pARKPM .964, TD RAPM .934, DARKO DPM
  .877, LEBRON .876, xpmhoops .685. ARKPM over TD RAPM t 2.79 by team bootstrap. The TD table also carries earlier seasons at a
  decayed weight, so it is a little more than a 2025-26 number.
- 2026-27 so far (the lockbox season, read only; 2025-26 values on 2026-27 minutes against point differential a game, 30 teams,
  about 27 games each): BPM .408, ARKPM .390, pARKPM .389, DARKO DPM .361, TD RAPM .344, LEBRON .304, xpmhoops .221. pARKPM over TD
  RAPM t .63, inside the noise of one partial season. The retest `xpmhoops_compare_2027` takes TD RAPM in when the season is whole,
  from the table kept in `scripts/data/nba_tdrapm_2026.json.gz`.
