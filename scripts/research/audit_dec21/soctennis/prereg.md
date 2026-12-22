# Soccer and tennis, audit of Dec 21 2026: registered tests

Written before any held-out score was read. Baselines reproduced first on the tuning seasons only (soccer game model
tune 2013-22 log loss .96605, the fit's own number).

## S1. Soccer game model: the result as an innovation on the market ratings

Why the shipped form should leave something behind. Where a club has a market rating (every big-five club) the goals
rating carries no weight in the match chances (`wm` 1.0, `eff()`), and the xG rating carries about a tenth. The market
rating moves only when a new closing price arrives, so on the day of a match the model holds each club where the market
had it before its last match. That last match has been played since, and the next close will have read it. The model
has not.

Form. After a league match with a closing price, each club's market ratings (`m`, and `n` in its own league) move by the
surprise against that close, on the gap between the sides only, so that totals are untouched:

    s  = (goals home - goals away) - (close-implied goals home - away)        goals capped at 6, 90-minute results
    sx = (xG home - xG away) - (close-implied goals home - away)              where the row carries xG
    attack and defence of the home club + (kr s + kq sx) / 2, of the away club the same amount down

The next close still pulls the rating to the market at `km`, so the step is a bridge between two closes and not a
second rating.

- Rows: the frozen history (`scripts/soccer_games_hist.json.gz`), scored as `evaluate()` scores them: big five and the
  three UEFA cups, 90-minute results. Last scored season 2025-26. 2026-27 is not read.
- Tune: 2013-22, grid kr in {0, .01, .02, .03, .045}, kq in {0, .01, .02, .04, .06}, every other setting at the fit's
  value. The pair with the lowest tuning log loss is the candidate. If the best pair is (0, 0) the test has failed.
- Held: 2023-26, one pass with the candidate.
- Metric: log loss of the 1X2 chances a match, candidate minus shipped, paired, t clustered by match day.
- Gate: held t <= -2, the same sign on tune, and no guard worse: big five held, UEFA held (neither above 0 at t >= 1),
  and the gap to the close on big-five league matches no wider.
- If it passes: `kr` / `kq` go into `P0` and the fit file, the fit's tune list, `soccer_games.py --fit` is rerun (walk
  file, totals, season sd, ratings history), then the season sim backtest.

## T1. Tennis match model: the context terms in a best-of-five match

Why. A best-of-five match stretches any edge between two players. The blend already stretches the three rating terms
(the Elo chance and the points chance go through the best-of-five chain, the games term is multiplied by 1.25), but the
context terms (rest, age, head to head, matches in 30 days, market memory, points added) enter a men's Slam match at the
weight of a best-of-three match.

Form. In a best-of-five match every context term is multiplied by 1.25, the games term's own factor. No setting is
tuned.

- Rows: tour-level main draws as `scored()` keeps them, the history built on Dec 21 2026, cut at 2026-11-30 (the 2026
  season). Blend weights walk forward as `wf_probs` fits them (the three seasons before each season).
- Tune 2012-22, held 2023-26. Metric: log loss a match, paired, t clustered by tournament.
- Gate: held t <= -2, same sign on tune, and the men's Slam matches alone not worse on held.

## Family and Holm

Two new tests (S1, T1), Holm over the two. The due retests below run on the gates they were registered with and are not
part of this family.

## Due retests (their own gates, in data/retests.json)

`soccer_gar_role`, `payroll_surplus_mls`, `soccer_props_novig`, the soccer and tennis parts of `live_cal_cross_sport`,
and `soccer_big5_fotmob_xg` (due Dec 23, already scored on Dec 15 in scripts/research/soccer_fmb5_dec15). Each is run if
its trigger holds and its data is on the machine, and gets its `result` either way.

## Addendum A1 (registered Dec 21, before any scoring): WTA prospect headline map

Why: the tennis part of retest `live_cal_cross_sport`. The fit file's own band tables (each birth year graded by a
fit without it) show the WTA headline above the outcome in the 45 to 64 bands at all four snapshots (October: 52.0
given and 47.2 became in the 50 band, n 127; 57.1 and 54.3 in the 55 band; 62.3 and 59.0 in the 60 band). Those
tables were read before this addendum, so they are the reason for the test and not its evidence. ATP's bands have no
one direction (45 band low, 55 band high) and ATP is not tested here.

Test: an increasing map of the WTA headline onto the outcome (isotonic regression, pooled adjacent violators, read
by linear interpolation between block means), fit for each snapshot on the other birth years. Nested: for a held
birth year b the hurdle is refit leaving each other birth year out in turn with b never in the fit, the map is fit
on those headlines, and it is applied to b's headline from the fit without b. Rows: `tennis_prospects.snap_rows`
on the archive rows (birth years 1979 to 1997, seasons through 2019 by construction, nothing from 2026-27).

Measure (the retest's own): squared error of the headline against the outcome on the top 300 by the unmapped
headline in each season and snapshot, mapped minus unmapped, t clustered by birth year. Tune birth years 1979 to
1988, held 1989 to 1997. Gate: held t <= -2, the same sign on tune, and the squared error over all rows no worse
(guard). One test, so no Holm step beyond the family above. Also reported: given against became in the top 10, 25
and 100 a season before and after.

Ship on a pass: the map by snapshot in data/tennis_prospects_fit.json (`recal`), applied in `grade()` after the
mixture mean, with a `--test` case; the board rerun after the merge.
