# A within-team test for ARKPM, and OpenRAPM's Box Adj and RAPM-fit box prior through it (Dec 21 2026, written before any number was read)

Noah's yes (Dec 21) to the question after `arkpm_openrapm_dec21/`: every RAPM idea tried on pARKPM has helped the player test
and lost next-season team net R2, and OpenRAPM's deciding test scores something neither of ours can see, how a rating splits
credit among teammates. This builds that test for ARKPM and puts OpenRAPM's two untested pieces through it, ported to the data
the site has (ESPN stints, the ARKPM files). OpenRAPM's published ratings are not read.

## The within-team test (WT)

Values made at the end of season n (pARKPM's two sides or a candidate) score every regular-season stint of season n + 1 with
both fives complete and garbage time out, one row a side (each offense). Prediction = the offense five's offensive values
summed less the defense five's defensive values summed (defense positive good); a player with no value takes the role mean at
no minutes (-1.5 / -.5). Each team-game side (one game, one offense) has its own level: actual points per 100 and the
prediction are both demeaned inside it, weighted by possessions, so a team's strength and its opponent's that night drop out
and only how its lineups differed inside the game is scored. Score = possession-weighted mean squared miss of the demeaned
points per 100, a season at a time; a candidate against live pARKPM is the paired t over the twelve seasons (n = 2013-14 to
2024-25 predicting 2014-15 to 2025-26). 2026-27 is not read.

## Candidates

1. Live pARKPM.
2. RAPM: pARKPM plus the Dec 18 ridge's deviation (180 days / 15,000 and 180 / 50,000), as built in `arkpm_rapm_dec18/`.
3. RAPM within: pARKPM plus g x (that deviation less his team's minutes-weighted mean deviation), OpenRAPM's within layer;
   g picked from .5, 1, 1.5, 2, 3 on the other seasons' WT.
4. Box Adj: for each player and side, five season-n features from season n's stints and the ARKPM file: his own pARKPM side,
   his on-court teammates' mean pARKPM (possession-weighted) less his team's minutes-weighted mean, his on-court opponents' mean
   pARKPM, his share of his team's possessions, and his raw on-off net per 100. The adjustment is a line on them, centred inside
   each team by minutes, so it only moves credit between teammates. Its ten coefficients are one least-squares fit on the other
   seasons' WT rows (the demeaned miss of live on the demeaned stint sums of each feature), leave one season out.
5. RAPM-fit box prior: label = a plain ridge RAPM over the three seasons ending s (no prior beyond the role mean, penalty 40,000,
   OpenRAPM's label penalty, home and lead controlled), for every s through n; features = the player's season-s ARKPM-file box
   line (O/D-ARKPM, O/D-BPM, O/D-DPM, minutes, games, age, position) and the same for s - 1; LightGBM a side, weighted by the
   label's possessions, trained on windows ending at or before n, five folds by player so no player is answered by a model that
   saw his label. Candidate = pARKPM + w x (prior - pARKPM) a side, w one least-squares fit on the other seasons' WT rows.

## Gates

- WT pass: WT error below live, paired t <= -2 over the twelve seasons, Holm over the candidates.
- The house gates are read beside it on the same values: next-season player RMSE (t) and next-season team net R2 (paired
  resample of the nine team pairs, P(better)).
- A candidate that passes WT, is not worse on players (t < 2) and not clearly worse on teams (P(better) >= .1) goes to Noah as
  his call: shipping on WT changes the house gate, which is his. Under the house gate alone nothing here ships unless it also
  passes that (player t <= -2 and team P >= .9).
- Reported either way: every candidate on all three tests, WT by season, Box Adj's coefficients, the box prior's label fit.
