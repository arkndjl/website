# Flagship metrics, Dec 23 2026: two ideas through every sport that has the data

Written before anything below was scored. No 2026-27 file is read by any test. The metrics: ARKPM / pARKPM / VORA (NBA), pWAR (NHL),
p/90 (soccer). NFL pXP/60 already carries the market prior (Nov 13) and its on-field form failed (retest `xps_nfl`); college, tennis and
CS2 have no pay or value history of their own to read, and their lineup forms were tried (CBB Nov 3, CS2 `RoundShare` Dec 21).

## M. What the market pays him, as a term on next season's rate

The NFL's market prior passed on Nov 13 and was never tried elsewhere. Every value read is known before the season it predicts.

- M1 soccer p/90: ln of Transfermarkt's value on Jul 1 after season S (`mv` on the season files) less the season's mean, added to the shipped
  columns of data/soccer_pg90_cal.json, alone and with value x (age - 26). A player with no value takes the mean. Rows, target (ARKSV a 90
  in S + 1) and gate are scripts/research/pwar_nov28/soccer.py's: paired t <= -2 leaving a season out, time split t <= -2, most seasons won,
  slope .8 to 1.2. Guard: next season's club goal difference R2 (scripts/soccer_public_research.py's harness) no more than .003 lower.
- M2 NHL pWAR, F / D / G apart: ln of the cap share of the deal in force in season S (CapWages signings, latest one that covers S), and a flag
  for a player with none on file (entry-level deals and deals before 2009), on top of the shipped columns. Gate: the NHL one
  (scripts/research/pwar_nov28/nhl.py). Guard: next season's team R2 no more than .005 lower.
- M3 NBA pARKPM: ln of his season-S salary over the cap, less the season's mean, split into players in seasons 1 to 4 and later ones; the
  slopes fit on the other pairs' misses of pARKPM. House gate: player RMSE t <= -2 and next-season team net R2 with P(better) >= .9.
- M4 NBA pARKPM: the closing lines' own read of each player (scripts/nba_mktval.py, the player states at the end of season S's regular
  season), one coefficient from .25 to 2 picked on the other pairs. Because the player target is a box metric (see Dec 21), the test is
  the team one: P(better) >= .9 and most pairs won; player RMSE is reported.

## W. Credit inside a team

pARKPM's lineup layer (Dec 21) raised next season's team R2 by moving credit between teammates only.

- W1 NBA ARKPM and VORA, the descriptive numbers: the layer fit on season S's odd games alone, scored on the within-team part of its even
  games (stints, each team-game's level out), against ARKPM as shown, which has seen the even games. The prior is ARKPM of the season, the
  penalty (5,000 / 15,000 / 50,000) and the size (.5 / 1 / 2) picked on the other seasons. Pass: t <= -2 over seasons and next season's team net
  R2 of the resulting season number with P(better) >= .9. Team sums are unchanged by construction.
- W2 NHL pWAR, skaters: 5-on-5 on-ice xG share less his team's share with him off the ice, taken as a deviation from his team's
  minutes-weighted mean, one coefficient a group picked on the other pairs. Pass: next-season team R2, t >= 2 over pairs and most won, and
  the player gate's error no worse at t 2.
- W3 soccer p/90: on-pitch xGD a 90 less the club's minutes-weighted mean, shrunk by 900 minutes, one coefficient picked on the other
  pairs. Pass: next season's club goal difference R2 with P(better) >= .9 and most pairs won, player error no worse at t 2.

Holm over the seven (M2 enters at its best group). A pass goes to every model that reads the metric the same day, each through its own gate.
