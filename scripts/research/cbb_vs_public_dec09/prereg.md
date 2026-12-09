# CBB ARK Ranking against the public ratings, and three inputs that have not been tried

Registered Dec 9 2026, before any arm was scored. Nothing here reads a 2026-27 result.

## The comparison (compare.py)

Every D-I game 2015-16 to 2025-26, each system's margin for the game as it stood before the tip:

    model    the game model, walk-forward (each season from the seasons before)
    rank     the ARK Ranking's own margin: the model's weights with the efficiency margin + 3 at home standing in
             for ESPN's per-game forecast, as the ranking is built (no game-day input a rating cannot carry)
    espn     ESPN's per-game forecast margin (BPI), when it was written before the tip
    close    the closing spread
    kenpom   KenPom's archived FanMatch margin, else its dated ratings (AdjEM gap x expected possessions / 100 + its
             home edge), from the official API once a key is on file; without one, its daily rank from the Massey
             ordinals file through one rank-to-rating curve shared by every system read that way
    miya     EvanMiya, by whichever of the same two routes its data allows

Scored on the games every system in the comparison has a number for, and again on lined games: MAE, paired t against
`rank` and `model` clustered by day, log loss of the win chance (each system's margin through one normal, sd fit on
the seasons before), and the share of games each system has on the right side of the close when it sits 2+ points
off it. A system read from ranks is only ever set beside `rank` read from its own ranks the same way.

## Inputs (test.py; walk-forward 2016-2026, tune 2016-20, held 2021-26)

Base: the shipped inputs less inj and pinj (0 on every row here, no Barttorvik game logs), mdis rebuilt from each
arm's own columns: eff, elo, home, gc, confh, hatt, bpi, mdis.

A team's poll share is 13 x its AP points / every point in that poll (points a ballot over 25; 1 for a unanimous
No. 1, 0 unranked, teams receiving votes counted). A poll counts for games on the days after its date.

    appre    prior term: the preseason AP share, in the walk-forward prior regression beside the roster terms
    appre_s  the same on the square root of the share (the form is picked on 2016-20 alone, then one of the two is
             the arm)
    ap0      game column: preseason share, home minus away, the whole season
    apw      game column: the latest weekly poll's share, home minus away
    efflt    game column: the efficiency margin from a second walk with the prior worth 2 games (lam 2) beside the
             shipped one worth 8, so the fit can lean on results sooner than the shipped rating does
    efflt_g  efflt x min(games played by the two teams, 15) / 15 as a second column with it, so the lean can change
             through the season (scored only if efflt passes tune)

Rule, each arm against base: ships if 2016-20 paired t <= -1.5 on absolute error over D-I games, 2021-26 and 2021-26
lined no worse, and its 2021-26 t passes Holm at .05 one-sided over the five arms (appre and appre_s count as one).
Arms that pass are then scored together, each kept only if dropping it from the joint model costs at t >= 1.5 on
2016-20. Reported for each arm and not used to choose: lined MAE against the close by season, log loss, and the
ranking's own margin (`rank` above) with and without it.

A pass ships with every weight but inj and pinj refit here, as on Dec 9, and the same input served live from the
same source (ESPN's rankings API, polls dated before the game day). Fails go to data/retests.json. Under the
cross-sport rule a poll input that passes is run for CFB (AP and CFP rankings; the CFP ranking as a rating input
already failed Nov 25) and the lighter-prior column for every game model with a prior weight.

## Amendment 1 (Dec 9, after the five arms above were scored, before this one was)

All five failed: the poll arms on tune (t -.98 to -.15, the weights came out negative and near nothing), efflt on lined
games (2021-26 lined 9.026 to 9.045, t 4.88). Splitting efflt's gain showed where it came from: the "D-I games" every
fit and every test of this model has been scored on include games against non-D-I schools (Bethesda, Carver College,
Champion Christian: any game Barttorvik lists), 2,918 of 32,673 on 2021-26, all unlined, with a mean model margin of
34 points and an error of 15 against 9 on the rest. They are also in every training set the weights are fit on.

    d1fit   the same inputs, the weights (and the walk-forward margin under mdis) fit only on games between two D-I
            teams (both in that season's D-I set)

Scored on games between two D-I teams only: ships if 2016-20 paired t <= -1.5 (clustered by day), 2021-26 and 2021-26
lined no worse. Reported: the same on every game the old mask held, and each weight before and after.

Result of amendment 1: d1fit failed (2016-20 lined 8.848 to 8.857, t 5.86; 2021-26 lined 9.017 to 9.030, t 4.74,
worse in all six held seasons). The weights stay fit on every listed game.

## Amendment 2 (Dec 9, before it was scored): the season's spread against the market's

No result was read for this. Setting each season's efficiency margin (plus the home edge) beside the closing lines of
its lined D-I games, by how many games the two teams had played: the slope of the close on our margin in a team's
first two games was .86 to 1.06 in 2015-16 to 2024-25, 1.11 in 2025-26 and 1.15 this season (1.09 at games 3-5), and
the mean gap to the close in those games went from 2.6-3.3 points to 3.6 and 3.9. The preseason prior has been too
narrow for the last two seasons (the market has the good teams better and the bad teams worse than we do), and it
was too wide in 2015-18. The weights are pooled over every season, so they sit at the average slope, and mdis only
learns a team at a time, a fifth of the gap a game.

    mstr    the strength part of the base margin, q (the inputs' walk-forward weights on eff, elo, gc and the
            forecast less its home 3), times b - 1, where b is the slope of this season's EARLIER closes (less the
            home, conference-home and crowd parts) on q: b = (sum w q L + k v) / (sum w q^2 + k v), games on earlier
            days only, w = .5^(days ago / hl), v = the mean q^2 of the training seasons' lined games, so b starts at
            1 and k is the number of games it takes to move half way. A column before mdis, its weight fit like
            the rest; mdis is then built on the margin with it in.

Grid, picked on 2016-20 lined MAE alone: k in 100, 300, 1000; hl in none, 30, 14 days.
Rule: the picked setting ships if 2016-20 paired t <= -1.5 (clustered by day, games between two D-I teams), 2021-26 and
2021-26 lined no worse. Reported: by season against the close, log loss, the first ten games of a team's season
alone, the ranking's margin. Under the cross-sport rule a pass is run on every game model that carries a
market-disagreement or market-rating input (NBA, NFL, CFB, NHL).

Result of amendment 2: picked k 1000, no decay. 2016-20 t -3.03; 2021-26 lined 9.017 to 9.027 (t 2.73), five of six held
seasons worse. Failed. With ESPN's forecast inside the strength part the running slope sits at .89 to .99 every season,
so the column mostly learns that the model is wider than the close, and the results side with the model.

## Amendment 3 (Dec 9, before any of it was scored): eight more, the market gap first

Base as above. Each arm against base on games between two D-I teams: ships if 2016-20 paired t <= -1.5 (clustered by
day), 2021-26 and 2021-26 lined no worse, and its 2021-26 t passes Holm at .05 one-sided over the eight. A setting in
braces is picked on 2016-20 lined MAE alone. Passing arms are then scored together and each kept only if dropping it
costs at t >= 1.5 on 2016-20.

    mfast    a second market gap beside mdis with a faster step {.4, .6} a game (mdis moves .2)
    mcarry   mdis starting each season at {.25, .5} of the team's final gap the season before, in place of 0
    lmv      line-move memory: each team's running gap between the close and the open of its EARLIER games (step
             {.1, .2, .3} a game; opens from the walk-forward file, 2015-16 to 2020-21 and 2023-24 on, 0 where none),
             home minus away
    cov      cover memory: each team's running result against the close of its earlier games (step {.05, .1, .2})
    otreg    an overtime game enters the efficiency solve as a regulation tie (both sides at half the points, points
             and possessions scaled by 40 / (40 + 5 x overtimes)); a second walk
    hbreak   home x 1 for games from Dec 16 to Jan 5
    spots    two columns, home minus away: letdown (the team's last game, within 7 days, was a win as an underdog of
             5+ by the close) and lookahead (its next game, within 5 days, is against a team with an AP share of .1 or
             more and this opponent has none)
    sdpace   win chance only: the sd times (expected total / the training seasons' mean)^{.5, 1}; judged on log loss
             (tune t <= -1.5, held no worse), margin untouched

## Amendment 4 (Dec 9, after the eight were scored): the lookahead column read the future

`spots` passed as registered (tune t -2.25, held -2.78, held lined -2.71), but its lookahead column counted a team's
next game whatever it was, and inside a bracket (a November event, a conference tournament, March) a team only has a
next game against a ranked opponent when it wins this one, so the column held part of the result. Corrected before
anything ships: `spots2` counts a next game only when it is a campus game with no event tag (on the schedule before
this one tipped). Same gate, and the Holm count stays eight (spots2 takes the place of spots). `letdown` and
`lookahead2` alone are printed beside it as a reading only.

## Amendment 5 (Dec 9, before it was scored): KenPom, Barttorvik and EvanMiya by rank

The Massey ordinals file (Kaggle) has each system's rank of every team about 19 days a season: POM and TRK for every
season here, EMK from 2020-21 (five days that season, so it is scored from 2021-22). Descriptive, no gate. Every system
is read from its ranks alone the same way (`massey.py`): rank to the normal quantile of its place among the teams
ranked that day, margin = a x (home - away) + b x home court, a and b fit on every season but the one scored, the
latest ranking day on or before the game. Ours: the published rating's parts (efficiency at the eff + forecast weight,
Elo, game control, market gap, at the weights the seasons before gave) the morning of the first game day on or after
each of KenPom's ranking days, ranked, then the same curve. Games: lined, both teams D-I, every system present.

## Results, round 2 and the ranks (Dec 9)

Round 2 (`round2` in the research file), tune t / held t / held lined t: mfast 1.06 / 1.17 / .90; mcarry -1.14 / -.83 /
-1.05; lmv -.92 / 2.38 / 1.76; cov -.74 / -.47 / .24; hbreak -.23 / 2.26 / 2.32; otreg -.17 / -2.06 / -1.66; spots as
written -2.25 / -2.78 / -2.71 and with the leak out (spots2) .30 / 1.15 / 1.14; sdpace log loss tune t -.49. Nothing
ships.

Ranks (`ranks`; ESPN BPI's rank, EBP in the file, added the same day, so the games are the ones it has too): 43,209
games 2015-16 to 2025-26: ARK 9.009, KenPom 9.074 (t 6.60 against ARK), Barttorvik 9.118 (8.69), ESPN BPI 9.140
(10.83), Massey 9.249; ARK's efficiency part alone 9.066. 22,752 games from 2021-22: ARK 9.069, EvanMiya 9.111 (2.93;
log loss t 1.49), KenPom 9.115 (3.47), Barttorvik 9.158, ESPN BPI 9.201, Haslametrics 9.246, Massey 9.280. ARK ahead
of KenPom in 11 of 11 seasons and of EvanMiya in 5 of 5. Side of the close at 2+ points: ARK 51.8%, KenPom 49.2%,
Barttorvik 49.9%, ESPN BPI 50.9%. On the same games the ranking's full margin misses by 8.915, the game model 8.903, the close 8.824.
The public systems hold no market input, ours does (the market gap).
