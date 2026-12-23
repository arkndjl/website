# The lineup layer on ARKPM, and everything that reads it (Dec 23 2026)

Noah's call, Dec 23: W1 goes on the board (penalty 5,000, half the deviation) though it missed Holm over the seven tests. This page
was written before any reader was scored on the layered number. No test reads a 2026-27 file.

The layer: `scripts/nba_credit.py`, a ridge on the season's own lineup stints shrunk toward ARKPM's sides, his team's minutes-weighted
mean taken out, half of what is left added to O-ARKPM and D-ARKPM. ARKPM is their sum and VORA is computed on it. Seasons 2013-14 on;
earlier ones have no stints and keep the number without it. A row keeps ARKPM before the layer (`t0`).

A reader fit on or fed by ARKPM or VORA takes the layered number only if it passes its own gate, else it keeps `t0`:

| reader | gate, layered against unlayered |
|---|---|
| pARKPM's defensive side (this season and the two before) | player t <= -2 and P(team R2 better) >= .9 (the house gate) |
| MVP and DPOY voter models | held-out log P(winner), a season left out, paired t >= 2 to change; ties keep the unlayered fit |
| OVR (reads pARKPM before its own layer) | reads no layered number; only its target would move, so the weights stay |
| VORA against wins, and replacement level | team sums are the same by construction, so the line K .030 stays; replacement -1.4 stays while the last three seasons' level is within .3 |
| payroll surplus (VORA against pay) | the shipped test rerun on the layered VORA: the layered number stays if Surplus still passes |

Display-only readers (boards, cards, charts, all-time lists, rookies, transactions, search) show the layered number.
