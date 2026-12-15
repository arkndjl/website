# FotMob xG in the big five while Understat is down: pre-registration (Dec 15 2026, written before any result was read)

Question: Understat has served nothing since Nov 1 2026, so the game model's big-five xG side ratings ('x') have
taken no update for six weeks. FotMob's public match pages carry team xG for every big-five match from 2020-21. Does
FotMob xG in the 'x' slot, from the day Understat stops, predict results better than leaving the slot frozen, and
how much worse than Understat itself is it?

Data: the frozen history (scripts/soccer_games_hist.json.gz) with the fit's inputs (market, squad value, injuries),
FotMob team xG joined on day and score (soccer_games.join_side) for big-five league matches 2020-21 to 2025-26.
2026-27 is never read.

Overlap (descriptive): team-match xG, FotMob against Understat on every match both have: correlation, means, sd,
the slope of FotMob on Understat, by league; the same for team-season xG for and against a match.

Arms, each held-out season S = 2022-23 .. 2025-26 (the fit's held-out seasons, holdFrom 2023), switch day = Nov 1 of
the season's first year (the day Understat stopped this season). Rows before the switch keep Understat in every arm.
From the switch on, big-five league rows of season S carry:
- U  Understat xG (what the model would have had with Understat up).
- N  no xG (the 'x' ratings frozen at the switch: the state served since Nov 1).
- F  FotMob xG, the shipped parameters (fit on Understat).
- Fs FotMob xG scaled to Understat's mean by league (ratio of means on 2020-21 and 2021-22, the tune seasons both
     sources cover).
- Fr FotMob xG in the slot from 2020-21 on, kx and wx retuned on 2020-21 and 2021-22 with the fit's tune() step
     (the fit-and-serve form: weights fit on the input that is served).
Score: 1X2 log loss on big-five league matches from the switch day to the season's end that finished in 90 minutes
(soccer_games.evaluate's measure), pooled over the four seasons; paired difference by match, t clustered by match day
(soccer_games.cl_t), seasons better.

Gate (the model's house gate): an arm ships over N if pooled held-out log loss is lower with t <= -2 and 3 of 4
seasons better. Among arms that pass, F (no new parameters) is served unless Fs or Fr beats F at t <= -2.
Noah's call (Dec 15) ships FotMob regardless; a failed gate goes into data/retests.json.
Also reported: each arm against U (what the switch costs).

One pass. No arm or setting changes after the results are read.
