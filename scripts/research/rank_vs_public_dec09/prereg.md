# ARK Rankings against the public ratings and polls: NHL, NBA, NFL, CFB

Dec 9 2026, after the CBB comparison (scripts/research/cbb_vs_public_dec09). Nothing here reads a 2026-27 result:
NFL and CFB end at the 2025 season, NBA and NHL at 2025-26.

## The comparison (core.py, then nhl.py, nba.py, nfl.py, cfb.mjs + cfb.py)

Each system is a list of dated snapshots, one rank a team. A rank becomes the normal quantile of the team's place
among the teams ranked that day (ties share the mean place; a poll's unranked teams share the mean of the places
left), and a game's margin is a x (home - away) + b x home, a and b fit for each system on the other seasons. The NHL
is scored as a win chance through a logistic on the same gap. Ours goes through the same curve from its own ranks.

The ARK Ranking is rebuilt point in time: the team parts of each sport's game model as they stood that morning, at
weights fit on the seasons before (NHL elo, xg, rv; NBA elo, eff, mkt, lin; NFL elo, qb at that week's starter, mkt,
ret; CFB the ranking's own rateAll: elo, net EPA, special teams and the kept extras). The NBA and NFL rankings hold a
market rating, so each is also scored with the market left out and the rest refit. The CFB and NHL rankings hold none.

Scored on games with a closing line (CFB: two FBS teams): MAE, log loss of the win chance, winners, the side of the
close at 2+ points, paired t against ours clustered by day. The close is on every table as the bar nobody clears.

## Public systems, and why the list is this short

A system is in only with a history that was not rewritten after the games.

    NHL   standings, goal differential, SRS (computed); MoneyPuck's pregame chance where its file was last written
          before the puck dropped (a forecast, set beside our game model, never a ranking)
    NBA   standings, point differential, SRS; 538's Elo and CARM-Elo (DataHub's archive, through 2017-18)
    NFL   standings, point differential, SRS; ESPN FPI by week (each run keyed by its own date); nfelo (its repo's
          pregame ratings); 538's Elo (through 2017)
    CFB   Massey's weekly ordinals 2015-21 (SP+ 2017-18, FPI, Sagarin, Massey, FEI, Billingsley, the composite);
          ESPN's FPI runs from 2023; AP, Coaches and CFP by week (ESPN); standings, point differential, SRS

Left out: ESPN's per-game NBA and NFL predictor (rewritten after games; 108 NFL games written before kickoff), ESPN's
CFB FPI archive before 2023 (rewritten), The Prediction Tracker and masseyratings.com (bot check, never read around),
DVOA and the paid NHL and NBA models, 2022 CFB (no clean public file).

## Arms registered before they were scored

    cfb_rank_team_fpi   (registered Dec 9 with the CBB team-BPI failure) ESPN FPI beside the ranking's own rating in
                        the ranking's margin, weights from the seasons before; gate: held MAE of the ranking's
                        margin, t <= -2. Tune 2018-21, held 2023-25.

Result: tune 12.941 to 12.859 (t -1.39), held 12.483 to 12.348 (t -2.30). Passed. The live ranking took FPI the same day (the
audit's PR 1702 ranks on the game model's stacked margin, a x own rating + b x FPI + the market-disagreement term). The
FPI half of that in rating points at the game model's stack weights can only be scored on 2024-25 (the stack needs 2023
to fit): 12.338 to 12.208, t -1.90 (`fpiStack.shipped`). Read as a ranking by ranks on 2023-25 it is 12.396 against FPI
12.420 and the ranking on its own inputs 12.502. Confirm with 2026 (retest `cfb_rank_fpi_confirm`). The ARK row on
every CFB table is the ranking on its own inputs, no FPI and no market.

Run after the CFB result, so post hoc and held to both halves: the same arm on the NFL ranking (`stackArms`, tune
2017-20, held 2021-25). FPI: tune t -.59, held -1.49. nfelo: tune t -1.23, held -2.00. Neither shipped (retest
`nfl_rank_public_stack`).

## After FPI: the market (cfb_market.py, Dec 9, Noah's ask to widen the margin over FPI)

The live ranking is a x own rating + b x FPI + the market gap (MDIS, a running gap of the close over the game model's
margin, k .2). In the ranking's margin at weights from the seasons before, lined games 2024-25: FPI alone 12.265, own +
FPI 12.211, the live form 12.101 (t -3.52 on own + FPI, t -2.97 against FPI), the close 11.925. Arms, each picked on
2018-21 beside the own rating and read on the later seasons: a ridge rating on the season's earlier closes in the
running gap's place (lam .25 to 8; t .77 against it on 2024-25, t -1.20 on top of it) and the running gap at k .1, .3,
.4, .5 (none better; .4 and .5 worse). Nothing shipped; retest `cfb_rank_market_form`.

## Files

    core.py              the curve, the tables, the baselines, the stack arm
    pull_nfl_fpi.py      ESPN NFL FPI by week -> scripts/.cache/vs_public/nfl/
    pull_cfb_polls.py    AP / Coaches / CFP by week -> scripts/.cache/vs_public/cfb/
    gfx.py <outdir> <tag> [sport]   the cards, 4:5 and 16:9, from data/rank_vs_public_research.json

The Massey files (scripts/.cache/cfb/vs_public/massey/cf<year>.csv), nfelo's csv and the 538 archives sit in the
cache and are never committed.
