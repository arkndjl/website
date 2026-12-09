# CBB game model: the weights were fit without ESPN's forecasts and are served with them

Registered Dec 9 2026, before any arm was scored.

## What was found (no 2026-27 outcome read)

The `bpi` input is ESPN's per-game forecast margin when it was written before the tip, and the efficiency margin plus
3 at home where there is none. The Nov 13 fit (forecasts in the cache) weighted eff .79, home 3.73, bpi .21. The
Nov 23 refit (lam 8) ran with no forecast cache: bpi was the stand-in on every row, so `home` came out collinear and
was dropped, and the weights became eff -.54, bpi 1.56, which on the stand-in is eff 1.01 and 4.67 at home. Live,
99% of games carry a real forecast, so since Nov 23 the served margin has been 1.56 x ESPN's forecast minus .54 x our
own efficiency margin, a model nobody fit. The season sims' home edge (`cbb_tourney.home_edge`) reads
coef home, default 3, plus 3 x coef bpi: 7.67 where 4.3 was meant.

## Arms (walk-forward 2016-2026, each season from the seasons before; 2026-27 never read)

Inputs as shipped less inj and pinj (0 on every row here, no Barttorvik game logs), mdis rebuilt from each arm's own
columns.

    fall    bpi is the stand-in on every row, fit and served (the Nov 23 fit as it believed itself; the same span
            as eff + home with no forecast at all)
    skew    weights from `fall`, each scored season served the real forecasts: the live state since Nov 23
    real    eff, elo, home, gc, confh, hatt, bpi with the real forecasts, mdis (the Nov 13 shape)
    real25  `real` with eff, bpi and home free to take their own weights from 2024-25 on, when the forecast's spread
            widened (sd 12.4 and 13.0 against 10.5 to 11.8 before); it can differ from `real` only on 2025-26

## Rule

- `skew` against `fall` is the cost of the live state on past seasons. Reported, nothing chosen on it.
- `real` ships (home back in the inputs, weights refit here with the shipped inj and pinj weights kept) if it beats
  `fall` on 2016-20 at paired t <= -1.5 with 2021-26 and 2021-26 lined no worse. Otherwise `fall` ships: the forecast
  leaves the model, bpi is the stand-in live too, and no weight changes.
- `real25` is scored on 2025-26 alone, so it cannot ship from here: a pass (t <= -2 against the winner, lined no
  worse) is registered as a retest for the season-end scoring of 2026-27, whose forecasts are stored with the time
  they were written.
- Either way `home_edge` reads the home edge the weights imply, and the build gate fails a fit that carries bpi
  without home or that was run with under 90% of its forecast seasons' games covered.

## Added before it was run: the ranking's stand-in, again

The Dec 9 test of ESPN's team ratings in the ARK Ranking (scripts/research/cbb_rank_bpi_dec09) read the shipped
inputs, which had no home column, so its forecast arms carried the home edge through the bpi weight and were
handicapped the same way. `rank.py` reruns it on the `real` inputs: weights walk-forward from the real per-game
forecasts, then each scored season served three ways.

    game   the per-game forecast (the game model)
    fall   the efficiency margin + 3 at home in the forecast's place (the ranking today)
    team   ESPN's team ratings rebuilt from the forecasts written in the 21 days before the game's day

Rule: the ranking reads `team` if it beats `fall` on 2016-20 at paired t <= -1.5 with 2021-26 and 2021-26 lined no
worse. `game` against `fall` is what the ranking gives up by having no forecast for a game, reported.
