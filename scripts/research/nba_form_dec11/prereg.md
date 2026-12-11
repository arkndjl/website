# NBA short-window form term (Dec 11 2026)

Written before any run. Noah asked, after the Knicks went 1-5 and stayed 5th on the ARK Ranking, whether a team's
recent form should count beside the long ratings. The half-life grid already tried 12 games against 30 for the
whole efficiency rating (30 won); this is a separate short-window term next to the shipped ratings.

## Inputs (all point in time, built in the walk before each game, reset to zero at each new season)

- `f5`: a second opponent-adjusted net efficiency rating on a 5-game half-life, minus the shipped 30-game one,
  home minus away, times the matchup's pace / 100 (the same footing as `eff`).
- `f10`: the same on a 10-game half-life.
- `c5`: cover form, each team's decayed mean of its margin minus its closing spread (5-game half-life), home minus away.

## Test

The model's own walk-forward rule (scripts/nba_games_fit.py): each season scored by weights fit on the seasons
before it, shipped params and shipped inputs (elo, eff, mkt, home, lin, eloPo, rest) as the base, play chances as of
each game day. The variant with the best paired t on 2015-21 absolute margin error is picked on 2015-21 alone.

Gate for the pick: 2015-21 paired t <= -1.5 and 2022-26 (held out) MAE falls with paired t <= -1.5. The other two
variants are reported but cannot ship. 2026-27 is the lockbox and is not scored.

Noah asked (Dec 11) for the same test in the NHL, CBB and NFL game models whatever the NBA result: each sport's
analogue of `f5`, `f10` and `c5` on its own walk-forward and its own split, same gate, pick on the tuning seasons.
CFB follows under the cross-sport rule if any sport passes. If it
fails, it goes in data/retests.json for a look after 2026-27.

## Healthy or injured ranking (added Dec 11, before any run)

Noah also asked whether the ARK Ranking should rank on the healthy rating (now) or the rating with injuries in. A
ranking is read for days after it is posted, so the question is whether the injury news known at the ranking's date
still predicts games after it. Within the same walk: each team's status part of the lineup term (tonight's report
against the same roster with no report) is kept from its game k games back (k = 1, 2, 3, 5, 10). Base: the shipped
inputs with tonight's report taken out of `lin`. Add the stale status term `s<k>` with its own weight. If `s1` passes
(2015-21 t <= -1.5 and 2022-26 falls with t <= -1.5) injuries known at the ranking's date predict the next games and
the ranking ranks with injuries in, over the horizon where the s<k> still passes; if not, it stays healthy.
