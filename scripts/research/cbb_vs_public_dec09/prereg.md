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
