# Football audit, December 21 2026: registered tests

Written before any held-out number below was scored. The last season any loader may read as an outcome is 2025 (the bowls
of the 2025 season, the NFL's 2025 season). The 2026 games are a lockbox and appear only as a check on breakage.
Family: the two tests here (A and B). Holm at .05 over the two primary p values, on top of the gate t <= -2.

## A. CFB bowls: the portal status known before the bowl

The bowl term (`scripts/cfb_optout.py`) multiplies each offensive regular's share of his team's yards by the excess of his
chance to sit over the baseline. The fit reads a transfer as a player who records a stat for another school the next season,
which is hindsight and is a 0 or a 1. The live board multiplies the same rate by his Transfer% (LSU's quarterback, in the
portal with 39% of the yards, was read at Transfer% .084), so the live term is on another footing from the one its weight
was fit on. The bowl games are being played now.

- Rows: every bowl outside the playoff with a closing line, a walk-forward margin and both head coaches known, seasons 2017
  to 2025. The portal's dates start in August 2020 (`scripts/data/cfb_portal_hist.json.gz`, `data/cfb_portal.json` for the
  2026 class), so in 2017 to 2019 nobody is a known entrant.
- A known entrant: his name and old school are in CFBD's portal list with a date before the day of the bowl.
- Forms, each with its rates from the three bowl seasons before and its two weights (opt-outs, coaching change) fit on
  every bowl before the season scored:
  - B0, the live arithmetic up to today, no news read: every regular carries the average transfer share of the seasons
    before as his Transfer%, prospects their tier.
  - S, the footing fix: rates and weight as shipped (hindsight transfers in the fit), served with known entrants as
    transfers and nobody else.
  - N, dated: the rates and the weight are fit on known entrants (own cell), prospects by tier, everyone else the rest.
- Held out: bowls of 2021 to 2025. Tune: 2019 and 2020 (sign only, they hold few entrants).
- Primary: paired difference in absolute error of the margin against the result, N against B0, t over games.
- Gate: t <= -2, N no worse than S in mean, log loss of the same sign, distance to the closing line no worse. If N fails, S
  stays as the repair of the serving footing when it is no worse than B0, and the test is recorded as failed.

## B. NFL last week: a playoff club whose seed is fixed, and a club that is out

The game model has no input for a club with nothing left to play for. Clubs whose seed cannot move rest starters in the last
week of the regular season, and the model prices them at full strength until the injury report says otherwise.

- Rows: the last week of each regular season 2015 to 2025, the model's walk-forward margins (`scripts/data/games_wf/nfl.json.gz`,
  which already carry the quarterback who started, so the test measures what is left past the quarterback).
- Flags, from the results before that week and the tiebreakers in `League`: `lock` = the club has the same playoff seed in every
  one of 400 random finishes of the week, `out` = it is in the field in none of them. Terms are away minus home.
- Weights: least squares on the model's miss against the closing line in the seasons before, shrunk with a ridge worth 4 games.
- Held out: 2021 to 2025, walk forward. Tune: 2017 to 2020.
- Primary: paired difference in the distance of the margin to the closing line on the last week's games, lock and out together
  against the model as it is, t over games. The closing line is the target because one week a season leaves about 80
  held-out results, too few to read a term of this size against a 13 point game.
- Gate: t <= -2 held, the same sign on tune, and the absolute error against the result no worse held out.
- Recorded beside it, no gate: how often a locked club's usual quarterback starts that week.

## C. NFL last week: the usual quarterback of a club whose seed is fixed (added after B was read, before C was scored)

B's side count says the usual starter began 23% of a locked club's last games, and the live board gives him 100% until a
report or a headline says otherwise (`resolve_qbs`, `pNow`).

- Rows: last week's games 2017 to 2025 with a locked club whose usual quarterback (most starts before the week) is not
  listed out or doubtful on that week's report. Family of one, reported apart from A and B.
- Forms: the usual starter at 1, against the usual starter at the share of locked clubs' usual starters who began the last
  week in the seasons before (two pseudo starts at one half) with the next man for the rest. The next man is the one who
  started when the usual starter sat, else the club's quarterback with the next most plays.
- Primary: distance of the margin to the closing line, every season from 2017 walked forward (the club count is too small to
  split), t over games. Gate: t <= -2, a majority of seasons better, and the error against the result no worse.

## D. NFL playoffs: a locked club's last week kept out of its ratings (added after B was read, before D was scored)

A club that rests starters in the last week moves its Elo, its efficiency and its market rating on a game its regulars did
not play, and the playoffs are priced off those ratings.

- Rows: playoff games 2015 to 2025 with a club that was locked in the last week (at the weights of the live fit, the same
  for both forms).
- Forms: the walk as it is, against a walk in which a locked club's last week leaves that club's own ratings unmoved (the
  opponent's move as before).
- Primary: distance of the margin to the closing line, t over games. Gate: t <= -2, the error against the result no worse.
C and D are the last week family's side tests: Holm over the two.
