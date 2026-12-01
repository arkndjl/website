# RWA and ARK Rating, Nov 30 2026: tests registered before any new held number was read

Noah's three questions: which of the two leads a page, how far each can be improved, and what demo files would add.

Rows: every ESEA league map in research/esea_matches.json.gz (NA, seasons 53-59, league and playoffs, no pugs), with
seasons 46-52 (research/esea_matches_early.json.gz) used only where a test names them. TUNE = seasons 54-57, HELD =
seasons 58-59. Every setting is picked on TUNE alone.

Already seen before this file was written (from data/esea_rwa_fit.json, Nov 3, and the Nov 30 game model work): held
match log loss RWA .6216 against ARK Rating .6683 with one slope fit on TUNE; the teammate prior failed (t 4.61,
data/esea_tprior_research.json); the RWA slope climbs by season because the archive starts at season 53; form with a
60 and a 180 day half-life beside the career number failed; a Bo3 compounded from one map chance is too confident.
Nothing below was run before it was written down.

A pull of the league archive past Oct 26 was started with this file. Season 59 matches after Oct 26 were played after
every earlier fit and are the CONFIRM set: whatever passes on HELD is scored on it once, and a result that is worse
there at t >= 2 does not ship.

## Scoring a rating as a predictor (used by Q1 and Q2)

Ratings are solved each Monday from the maps before it. A match is priced on the expected five (`sharp`, the page's
rule). Chance = logistic on [gap, gap x Bo3], fit walk forward on the two seasons before the season scored (the Nov 30
amendment: a pooled slope is too flat). Paired log loss, t clustered by match day. Main (1NT's division) is reported
beside all divisions.

## Q1. Which leads which page

ARK Rating = the stat line on fitted weights plus the outcome credit, no opponents, the page's stat-by-stat shrink.
RWA = the same line, credited with the opposing five, shrunk toward the division.

- D1 one map (box scores, the daily recap, map MVPs): share of the variance in a team's round share on a held map that
  the sum of its five's map numbers explains, ARK swing against map RWA (swing + the opposing five's mean RWA before
  the map). Reported with and without the outcome credit, which is the result itself.
- D2 one season (season tables and cards): the same on a team's season round share and match win share, the five-man
  sum weighted by rounds, season ARK Rating (as the page computes it) against season RWA; also against the team's
  round share over what its opponents allowed everyone else (schedule adjusted).
- P1 the next match: held log loss of career RWA against career ARK Rating (each at its own tuned shrink), and the
  season-to-date number of each against its career number (which window a season table should rank on when it is read
  as a forecast).
- P2 the next season of the player: seasons 53-57 numbers against his season 58-59 line (200+ rounds on both sides),
  correlation with three targets: his later raw line (ARK swing without credit), his later ARK Rating, his later RWA.
  A metric leads a predictive context only when it wins on the neutral target (the raw line) as well as on its own.

Rule, fixed here: a predictive page (preview, scouting, team RWA, rankings read forward, projections) leads with the
P1 winner when P2 does not contradict it; a one-map page leads with the D1 winner; a season page with the D2 winner.
A tie inside one standard error keeps what the page shows today.

## Q2a. RWA (the predictive number). Base = the shipped settings (ARK values, opp 1, k 15 rounds, g 4, nu -3, no decay)

Each candidate changes one thing, its setting picked on TUNE walk-forward log loss, then one held read.
PASS = held log loss lower, t by match day <= -2, ahead in both held seasons, and not worse in Main at t >= 1.
Holm across the nine is reported beside the raw t.

1. `early` seasons 46-52 added to every player's history (a veteran's rounds before season 53).
2. `stab` stat-by-stat shrink in place of one k: rating = prior + sum over stats of R / (R + s x k_stat) x his mean
   stat value, the outcome credit at R / (R + s x 486), the opponent term at R / (R + k). k_stat = the split-half
   rounds in data/esea_ark_research.json. s from .25, .5, 1, 2.
3. `k` one shrink, larger: k from 30, 60, 120, 240.
4. `decay` half-life 365 or 730 days.
5. `cred` the outcome credit x 0, x .5 or x 2 inside the rating.
6. `opp` opponent weight .8 or 1.2.
7. `hs` headshot kills a round and 8. `awp` sniper kills a round, each as an added stat, its weight the slope of the
   team's round-share residual on the five's sum over TUNE maps.
9. `unc` at the match: the gap x n / (n + kappa), n = the lower of the two fives' mean rated rounds, kappa from 100,
   300, 1000 (the coordinator's low-sample shrink; `unc` is a game model change, the rating itself does not move).

Then: the passing candidates are stacked in the order of their TUNE gain; each addition must pass the same gate
against the stack before it.

## Q2b. ARK Rating (the descriptive number). Base = the shipped weights (data/esea_ark_research.json beta_live)

Target: a team's round share on a held map from the sum of its five's stat values (no outcome credit: that part is
the result). Weights fit on seasons 53-57 maps. Paired squared error by team-map, t clustered by match day.
PASS = held squared error lower, t <= -2, both held seasons.

1. `ols` least squares on the same eleven stats.
2. `sign` the same with each stat held to its expected sign (the page shows the parts, so a kill may not count against).
3. `plus` the eleven and headshots, sniper kills, clutch kills, flashes thrown and utility thrown a round (sign held
   only on the original eleven).
The simplest passing form ships: `sign` over `ols` unless `ols` beats it at t <= -2; `plus` only when it beats the
shipped pick at t <= -2.

A new ARK weight set is also run as RWA's row value through the Q2a gate. RWA keeps its present weights unless that
passes (the Nov 3 result: the best descriptive weights predicted worse, since clutches describe a map and do not repeat).

## Cross-sport and the other models

- 1NT preview: the page's map chance reads the RWA gap, so a passing RWA is scored as the preview's input on the
  forward log (scripts/data/esea_league_log.jsonl, the page's own lines) and must not be worse at t >= 2. The series
  shrink c is refit on the new gaps; it stays Noah's call.
- World rank: the regions file has no box lines, so RWA exists for North America only. Test: the passing RWA gap
  beside the world rating's chance on NA held matches (logit, walk forward). Reported; a pass cannot ship until the
  other regions' box lines are pulled (retest).
- Pro CS2 RWA (scripts/cs2_players.py): each passing ESEA idea with an analogue is run through that file's own held
  test (later maps' round share, Jul 2025 on, and the series model's top-50 check).

## Q3. Demo files

No test: no demo is on file. Written up from what the box lines cannot say, with the pro rating as the yardstick: the
pro box (bo3.gg) carries KAST, trade kills and traded deaths, which the FACEIT box does not, so the held gain of those
three in the pro rating is the measured part of what a demo parse would add. The rest (round state, economy, sides,
positions, utility by round) is stated as untested.

## Amendment after Q2a round 1 (written before any further held number was read)

Round 1 as registered: `stab` passed (s .25, the low edge of its grid; held .6021 to .5964, t -3.14, Main -3.37) and
`unc` passed (kappa 100, also the low edge; .5919, t -3.57). `k`, `decay`, `cred`, `hs`, `awp` failed; `opp` failed
badly (.6453) and so did `early` (.6647, and .0393 worse on TUNE).

Read on TUNE only, to find why more history hurt: a player's division level enters the rating only through the prior,
at k = 15 rounds, so it fades as his rounds grow, and what is left of it rides on the opponent loop stopping after
eight passes. A veteran with 1,000 to 3,000 rounds before season 53 fell from -3.2 to -6.5 when those rounds were
added, and the spread of all ratings narrowed from 3.9 to 2.5. The eight passes and the single k are settings nobody
tuned. Round 2 tunes them, starting from `stab` at s .25:

- `iters` opponent passes: 2, 4, 16, 32.
- `anchor` the opponent term's own shrink toward the division prior (k_o, in place of 15): 50, 150, 500, 2000.
- `s` .1 and 0 (no shrink on the stats).
- `g` division step 3, 5, 6.
- `early` seasons 46-52 added, with half-life none, 730 or 365 days.
- `unc` kappa 25, 50, 100, 300 at the match.

Greedy on TUNE: from `stab`, take the one change with the largest TUNE gain while that gain is at least .0005, then
again from the new stack, until nothing gains. Then ONE held read of the final stack against the shipped RWA and
against `stab` alone. It ships as a whole when it passes the Q2a gate against `stab` alone; otherwise `stab` alone
(with `unc` when `unc` passes on top of it) ships.

## Amendment after Q2b (written before `ridge` was run)

Q2b as registered: every form passed against the shipped weights (held R2 of the five's sum on the map's round share:
shipped .910, `sign` .922, `ols` .923, `plus` .930; `ols` over `sign` t -3.78, `plus` over `ols` t -5.19), so by the
letter `plus` ships. It does not, and the reason is stated here before anything else is run: a fit on team sums
cannot split credit inside a five. A team's damage is its kills x 100 plus the chip left on survivors, so least
squares puts damage, opening duels and flashes at zero and gives the kill all of it; `plus` goes further and counts a
clutch kill against the player (-.143), because clutches are mostly lost. Those weights describe the team's map and
misdescribe the player, and the page shows each stat's part. The registered `sign` rule covered only the eleven.

One more form, the page's own: `ridge`, the fit as scripts/fetch_esea.mjs runs it (ridge toward the prior weights,
which carry the kill / damage / opening duel split, wrong-signed weights pinned to 0), on league maps of seasons 53-57
in place of the 90-day cache (which holds pugs). Ridge strength from .15, .05, .015, .005 x n and the clutch cap (.20
or none), picked by fitting seasons 53-55 and scoring 56-57. ONE held read against the shipped weights.
PASS = held squared error lower, t <= -2 by match day, both seasons. `ridge` ships when it passes; `ols` and `plus`
are logged as passed and not shipped (retest: a credit split inside the five needs round-level data, see Q3).

## Amendment after `ridge` (written before its weights were run through the RWA gate)

`ridge` passed (held R2 .910 to .917, t -6.25, both seasons), at a ridge strength (.015 x n) weak enough that it too
puts damage at zero (.0005) and opening duels near it (.003). The team fit keeps moving credit from damage to the
kill whatever the prior. Whether that loses something real about the player is a question the next match can answer
and the same map cannot: the `ridge` weights are run as RWA's row values in the final Q2a stack.
- Not worse than the shipped weights there (held t < 2): damage carries nothing beyond the kill for the player either,
  and `ridge` ships as ARK Rating's weights.
- Worse at t >= 2: the team fit strips signal that belongs to the player. ARK Rating keeps its weights (the split by
  prior), `ridge` is logged as passed on the map and not shipped, and the split inside a five waits for round-level
  data (retest, Q3).

## Amendment after round 2 (written before the read it names)

Greedy took `unc` (kappa 100) and then `iters` 32 and stopped. The stack passed against the shipped RWA (held .6021
to .5886, t -3.76, Main -3.10) and against `stab` alone (t -2.82). The split the script printed beside it: the rating
with 32 passes and no match shrink is worse than `stab` (t 2.32), so the gain is `unc` and the 32 passes may cost.
One more held read, declared: `stab` + `unc` at eight passes against the stack. The stack ships unless eight passes
is better at t <= -2; then `stab` + `unc` ships and `iters` is logged as failed.

## Cross test on the pro rating, registered before it was run (scripts/research/rwa_ark_nov30/cross_cs2.py)

The three ESEA changes that shipped, each on scripts/cs2_players.py's own test (walk-forward round share of later
maps, settings picked on Jul 2024 - Jun 2025, one held read on Jul 2025 on, paired squared error by map, t clustered
by month). Base = the saved settings (h 180, k 25, six opponent passes, plus-minus .5, tier lift, teammate prior).
1. `iters` opponent passes 12 or 32.
2. `stab` stat-by-stat shrink: each stat's part and the plus-minus part shrunk at s x its own split-half rounds (odd
   and even maps on the tune window), toward the prior the rating uses now; the opponent term keeps k. s from .25,
   .5, 1, 2.
3. `unc` the predicted gap x n / (n + kappa), n = the lower five's mean decayed rounds, kappa 100, 300, 1000.
PASS = held squared error lower at t <= -2. A pass is then run through the series model's check (game_test: all
series and the top 50, neither worse at t >= 2) before it ships.

## Q3, the measured part (registered before it was run; demo_proxy.py)

The pro rating refit without KAST, trade kills and traded deaths (the three a FACEIT box does not carry), every other
setting as saved, weights on the tune window, one held read (Jul 2025 on) against the full rating: paired squared
error by map, t by month. Its size is the measured gain a demo parse would bring to RWA from those three; nothing
else about demos is tested.
