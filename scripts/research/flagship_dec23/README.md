# Flagship metrics, Dec 23 2026

`prereg.md` was committed before anything was scored. No test reads a 2026-27 file.

| test | result | on the site |
|---|---|---|
| M1 soccer p/90 + ln market value | t -11.23, split -9.64, 9 of 9 seasons, club R2 .6325 to .6598 | shipped |
| M2 NHL pWAR + cap share of his deal | F t -.41, D -.29, G .03 | no |
| M3 NBA pARKPM + salary | player t -2.50, team R2 .6928 to .6915 (P .30) | no |
| M4 NBA pARKPM + closing-line player states | team R2 .6928 to .6912, player t 8.04 | no |
| W1 NBA ARKPM, the season's own lineups inside the team | within t -2.60 (8 of 13), team R2 .6765 to .6881 (9 of 9) | its own gate yes, Holm no; on the board on Noah's call the same day |
| W2 NHL pWAR, on / off xG share inside the team | size 0 in every fold | no |
| W3 soccer p/90, on-pitch xGD inside the club | club R2 .6325 to .6423, player t 28.0 | no |

Holm over seven: M1 alone. W1's two-sided p is .023 on 13 seasons against .0083 for the second place.

After the registered read, W1 was also run the other way round (fit on even games, scored on odd): t -2.54, and -2.60 on the two
halves averaged. That is a second look at the same seasons and carries no gate.

What reads p/90, each through its own gate:

- 1Y / 3Y GAR take the value too (`scripts/soccer_proj_research.py`, form `agepossvmv`, the value as of the snapshot's day): 1Y t -9.45
  to -10.59 and 3Y -8.53 to -9.32 against the form without it, better in every season at a quarter, a half, three quarters and the
  end. P20 / P80 refit, every coverage gate held (`port_nov23/soccer/pctl.py`).
- OVR (`soccer_readers.py`): next-season value r .730 to .742, club R2 .815 to .817, weights refit.
- Backup watch: fit on `pg90`, the number the live rows carry (it had been fit on `pg0`), t -2.28 against the old fit on 5,193 pairs.

What reads ARKPM and VORA, each on the number with the lineup layer against the one before it (`arkpm_layer_prereg.md`, `arkpm_layer.py`):

- pARKPM's defensive side: player RMSE 1.349 to 1.438 (t 19.2), team R2 .6928 to .6942 (P .68). It stays on the number before the layer.
- MVP and DPOY voter models: held-out log P(winner) t .19 and .68 over 17 seasons, ties, so both keep their weights and their inputs.
- Payroll surplus: held-out win% error .0826 to .0813 against .0926 with no surplus (t -3.26 to -3.59). It reads the layered VORA.
- Team wins from summed VORA (`scripts/nba_vorx_research.py`): same season R2 .940, next season .706, against .927 and .697 on the box blend.
- Replacement: freely available players over the last three seasons read -1.87 before the layer and -1.80 with it. The registered band of
  .3 around -1.4 was already missed before the layer, so it decided nothing, and the line stays where the weekly refit has it.
- The cost: ARKPM's correlation with the box blend a season later fell .824 to .815.

Not run: NFL (its market prior is in since Nov 13), CBB, CFB, tennis and CS2 (no pay or value history on file; their lineup forms
were tried before).

Files: `soccer.py` (`--ship`), `soccer_readers.py` (`--ship`), `nhl.py`, `nba_market.py`, `nba_close.py`, `nba_credit.py` (needs
`python3 scripts/nba_lineups.py --pull 2013 2026`), one `.json` each.
