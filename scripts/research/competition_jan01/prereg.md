# Competition in CFB OVR and FV: pre-registration (Jan 1 2027, committed before any arm is scored)

Noah, Jan 1 2027: adjust OVR and FV more by competition (conference, opponent strength behind the game stats), CFB first.

What exists. PFN's impact scores, the production under College WAR, college OVR and the FV production driver, are z'd on
one FBS curve with no level term. FV tried PFN's own strength of schedule and team Elo on NFL outcomes on Oct 14 2026
(`cfb_fv_refit.mjs --context`, data/cfb_context_backtest.json): nothing gained pooled, 1 of 28 position tests passed.
College OVR (scripts/research/college_ovr_jan01/, shipped today) has no competition term at all.

Rows: the college OVR rows (`metric_audit_nov24/cfb/export.mjs`, PFN 2019-25, ESPN FBS results, SRS from the same
ridge), six pairs n -> n+1 with n = 2019 ... 2024. 2026 is a lockbox.

## Competition measures, read point in time
- S (schedule): the mean season-n SRS of a team's FBS opponents in season n (FCS games left out).
- S' (next schedule): the mean season-n SRS of the FBS opponents on his season n+1 team's schedule. Schedules are set
  before a season, so this is known when the grade is served; the ratings are last season's.
- C (conference): the mean season-n SRS of his conference (independents: their own schedule S), and C' the same for his
  season n+1 team's conference label.

## Model
Each arm is the served college OVR form (A3: seasons, years, HS index, by position group) with two terms added in the
same weighted least squares: b x (X_n - mean) + b' x (X_{n+1} - mean), X = S (arm S) or C (arm C). The published OVR
is the level-neutral rate: the same prediction with the n+1 term at the mean, so two players with the same grade are
worth the same on an FBS-average schedule. Players with no graded season keep the A4 fill.

## Tests (held out by pair, fit on the other five; ship bar |t| >= 2.45, data/gate_bar_research.json)
1. Team (primary, the only target already adjusted for opponents): next season's SRS on the summed level-neutral rates
   x next-season exposure, with the team's season-n SRS beside it in both the base and the arm (so a term that only
   carries last season's team strength gains nothing). Squared error by team, t over teams, 4 of 6 pairs better.
2. Player (guard): next season's raw rate at his n+1 school, predicted with the n+1 term at its real value, may not be
   worse than A3 at t >= 1. Movers (a different FBS team in n+1) are reported apart.
An arm ships when 1 passes and 2 holds. If both arms pass, the one with the lower team error ships.

## FV
If an arm ships, its level-neutral seasons are offered to FV through the whole chain (model grade, board blend, odds,
class held out) as a new `--context` candidate, scored on NFL AV and draft capital like the Oct 14 four. FV does not
take a competition term that OVR's own test did not pass.

## Round 2: opponent strength game by game (Jan 1 2027, Noah: "Try that"; written before any round 2 arm is scored)

Round 1 read schedule strength off team SRS, which a team's own players help make. Round 2 reads, for each game a player
has a line in ESPN's box score, how much the opponent gave up in the stat his position lives on, over the opponent's
other games that season (FBS teams, this game left out), z'd across FBS teams, and averages it over his games weighted
by his own volume that game. Stats: QB and WR / TE pass yards per attempt allowed (weights attempts, catches); RB rush
yards per carry allowed (carries); EDGE and DL sacks per pass attempt allowed by the offense they faced (tackles + 1);
LB, CB and S yards per play gained by the offense they faced (tackles + 1). A soft opponent for an offensive player is
one that gave up more; for a defender, one that gained less. The result, `opp`, is z'd within position and season;
players with no box line keep 0. Boxes: scripts/.cache/cfb/boxall (boxes.mjs, 2017-25), measure: difficulty.py.
- FV: a fifth candidate in `cfb_fv_refit.mjs --context`, z + v x opp on each season before the blend, v picked on
  three final-season classes and scored on the fourth, pooled and by position, gains in out-of-sample r with NFL AV and
  draft capital over v = 0, the same screen as the Oct 14 four. Passes when the pooled gain is positive on both
  outcomes in the fold read and the position results are not one in many; a pass then goes through the registered FV
  ship path (class held out, whole chain) before anything is served.
- OVR: arm O = the served form + b x opp_n + b' x opp'_{n+1} where opp' is next season's schedule read the same way on
  last season's allowances (known before the season); the same team test and player guard as round 1.
