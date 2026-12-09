# CBB preseason prior: the roster FV input (fvtop) drifted from the values it was fit on

Registered Dec 9 2026, before any arm was scored.

## What was found (no outcomes read)

The prior's `fvtop` term (mean E[FV] of a roster's top five, minus 20) calls `cbb_games.player_fv`, which read the
board's FV models from `data/cbb_fit.json` at run time. The history values in `scripts/data/cbb_team_prior.json`, on
which the prior weights are fit, were built with the board's models as they stood through Oct 30 2026 (recomputing
2026 with that file gives the stored values exactly). The board's returner model was refit on Nov 3 (porpag, ht_g and
splus kept) and on Nov 26 (pxpm kept, bpm, ast and guard dropped). The prior code feeds the model none of ht_g, splus
or pxpm, so those drivers sit at their means and every returner's E[FV] falls toward the average.

    fvtop, D-I teams          mean   sd     p90
    stored history 2026       2.16   3.30   7.20
    live 2026-27 as served     .87   1.41   1.77
    live 2026-27, Oct 30 model 2.49  3.66

At the fitted weight (.30) the served prior sits up to 4.0 points per 100 below the trained one for the rosters with
the most FV (Connecticut 3.5, Florida 3.2, Miami 2.9, Gonzaga 2.7 against the average team).

## Arms (walk-forward on 2014-2026, 2026-27 never read)

    pin    the stored values (the Oct 30 models): what the weights were fit on
    skew   weights fit on the stored values, each scored season served the current models with the drivers the prior
           code feeds them (what live has served since Nov 26). The cost of the drift, measured on past seasons
    full   the current models fed every driver they keep (ht_g, splus from the research line, pxpm point in time from
           scripts/data/cbb_xpm_hist.json.gz `px`), fit and served the same way
    drop   no fvtop

Shipped settings and inputs (data/cbb_games_fit.json), the game weights refit walk-forward in every arm. This
container has no Barttorvik game logs, so inj, pinj and the shooting-luck strips are 0 in every arm.

## Rule

- The fix is `pin`: a frozen copy of the Oct 30 models for the prior alone, so the live value is the one the weights
  were fit on and a later board refit cannot move it. No weight changes.
- `full` replaces it only if it beats `pin` on 2016-20 at paired t <= -1.5 with 2021-26 and 2021-26 lined games no
  worse; it then waits on a refit with the complete Barttorvik data (retest), since weights cannot be refit here.
- `skew` and `drop` are reported, nothing is chosen on them.
- The build gate gets a check that every prior input's live distribution sits inside the history's.
