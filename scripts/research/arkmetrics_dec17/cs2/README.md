# ARKMETRICS audit, CS2 (Dec 17 2026)

Prereg: `prereg.md` (committed before any score). Scripts: `describe.py` (family D, about 10 minutes, month loop cached
in scripts/.cache/arkm_cs2_describe.pkl) -> `describe.json`; `results.py` -> `results.json` (today's tests and every
carried number with its source file). Handoff: `handoff.json`. Lockbox: maps before 2026-11-11 only.
Tune months Jul 2024 - Jun 2025, held months Jul 2025 - Oct 2026 (31,169 held maps of 51,356).

## Inventory

| metric | glossary term | kind | unit | level | written by | held-out number on file |
|---|---|---|---|---|---|---|
| RWA (rating) | RWA (CS2) | predictive | rate | player | cs2_players.py `ratings()` | next month team R2 .124, player r .820 (metric_audit_nov24/cs2/harness.json); live fit R2 .162 (data/cs2_players_fit.json score) |
| season RWA (sRWA) | RWA (CS2) | descriptive | rate | player | cs2_players.py `window_stats()` | held-out half .113, in sample .317 (results.json describe) |
| RAR | RAA / RAR (CS2) | descriptive | count | player | cs2_players.py `build()` | none of its own (rate x rounds) |
| map offsets | RWA (CS2) | predictive | rate | player x map | cs2_players.py `map_offsets()` | next month map MSE .027816 to .027691, t -7.02 (metric_audit_nov24/cs2/results.json) |
| CS2 prospect FV, 1Y, T1% | CS2 prospect FV | predictive | grade, odds | player | cs2_players.py `prospect_fit()` | MSE .839 to .756, t -6.51; T1% log loss .155 against .215 (data/cs2_players_fit.json prospects) |
| OVR, team OVR | ARK OVR (overall) | predictive | grade | player, team | ovr.py `cs2_build()` | none of its own (a map of the rating; retest ovr_tennis_cs2_ideas) |
| xMV / xTV / team value | xMV / xTV / team value (CS2) | predictive | dollars | player, team | cs2_value.py | prize D2 .79 against VRS .755; fees x1.6 on four (data/cs2_value.json fit) |
| ARK Ranking, team RWA | CS2 ARK | predictive | rate | team | cs2_model.py, cs2_ark_loop | series log loss .606 against VRS .666 (data/cs2_fit.json score) |
| World rank | World rank | predictive | rate | team | esea_world.py, esea_rate.py | held log loss .687 to .652 (data/esea_rate_fit.json) |
| rounds, economy | (abbreviations) | descriptive | rate | team unit | cs2_rounds.py | counts |
| ARK Rating (ESEA) | ARK Rating (ESEA) | descriptive | rate | player | fetch_esea.mjs | one map R2 .91, season r .959 (data/rwa_ark_research.json q1) |
| RWA (ESEA), team RWA | RWA (ESEA) | predictive | rate | player, team | esea_rwa.py | next match log loss .6021 against .6564 (same file) |
| RAA (1NT) | RAA / RAR (CS2) | descriptive | count | player | esea_rwa.py | none of its own |
| plus stats, Role+ | Plus stats (CS2) | descriptive | rate | player | fetch_esea.mjs `plus()` | research/plus_nov30.json |
| map MVP, series MVP | Map MVP / series MVP (1NT) | descriptive | count | player | series_mvp.mjs | an award on ARK Rating |
| 1NT game model | Game projection | predictive | odds | team | fetch_esea.mjs | data/esea_game_research.json |

Gaps found: the pro board's descriptive count (RAR) had no rate beside it (fixed, sRWA); pro CS2 has no board that
opens on the season number; no pro single-map surface, so no pro number for one; no T / CT split for players (the box
lines are whole-map); pro CS2 has no plus stats; season RWA reads its opponents through a multi-season rating; OVR for
CS2 has no test of its own; the 1NT all-time table leads with Rating 1.0; RAA on 1NT is a count on RWA beside an ARK
Rating headline; the CS2 fit files' held windows run past the Nov 11 lockbox (retest cs2_lockbox_cutoffs, already filed).

## Tests (family D, Holm over five, t by month on held months)

Values a player-map, in round win % added a round: `stats` = the stat line; `ark` = stat line + half the team's round
share over .500 split over the five (the ESEA ARK Rating's form); `srwa` = shipped season RWA; `srwa_in` = opponents
solved inside the window; `srwa_in0` = the same with no tier lift.

| test | target | before -> after | t | months better | result |
|---|---|---|---|---|---|
| 1 `stats` against map RWA | one map, R2 from the two fives | .9281 -> .9247 | -1.79 | 5/16 | fail (tie) |
| 2 `ark` against `srwa` | held-out half of a month's maps, R2 | .1125 -> .0441 | -12.91 | 0/16 | fail |
| 3 `stats` against `srwa` | same | .1125 -> .0441 | -13.21 | 0/16 | fail |
| 4 `srwa_in` against `srwa` | same | .1125 -> .0997 | -3.85 | 2/16 | fail |
| 5 `srwa_in0` against `srwa` | same | .1125 -> .0828 | -7.54 | 1/16 | fail |

Every t is on the wrong side, so every Holm p is 1. Reported beside them, as registered:

| | in sample (month) | team-year raw r | team-year schedule adjusted r | next month R2 |
|---|---|---|---|---|
| `srwa` | .3228 | .565 | .688 | .075 |
| `ark` | .2624 (t -23.9) | .936 (t 18.0) | .939 (t 15.0) | .032 |
| `stats` | .2502 (t -27.9) | .915 | .921 | .032 |
| `srwa_in` | .3278 (t 2.98) | .592 (t 5.9) | .716 (t 6.9) | .064 |
| `srwa_in0` | .3292 (t 4.07) | .691 (t 13.7) | .801 (t 13.3) | .052 |
| RWA rating | .2417 | .569 | .691 | .154 (held-out half .181) |

Reading: the ARK form reproduces a team's own year (it nearly adds up to it) and fails wherever two fives of different
tiers are set against each other, which is what a board of every tier does. Season RWA stays the pro descriptive rate.
The ARK form on one map with its credit reads .967, which is the result itself and was not judged. Solving opponents
inside the window is better in sample and on team-years and worse on the held-out half, so it failed its rule
(1,098 player-years of 2025 with 1,000 rounds: r .995 with the shipped number, mean move .22).

Family P (the CS2 half of retest `ovr_tennis_cs2_ideas`) is registered in prereg.md and was not run for time.

## Shipped (rule fixes, no claimed gain)

- `scripts/cs2_players.py`: board rows carry `srwa` (season RWA on the board's zero and scale) and `rd` (rounds).
  `layouts/shortcodes/cs2players.html`, `layouts/partials/cs2prow.html`: sRWA as a sortable column before RAR, drawn
  only when the rows carry it. Top five on a local run: ZywOo 3.59, donk 3.22, m0NESY 2.78, molodoy 2.04, sh1ro 1.93
  (r .987 with the rating over the 400 rows). The data file was not committed; cs2.yml writes it.
- `layouts/shortcodes/esea.html` preview: the opponent roster shows career RWA right after the ARK Rating.
- `research/library_adds/arkm_cs2.json`: four lines appended to RWA (CS2), numbers read from results.json.

## Don't redo

The ARK form or the bare stat line as the pro board's season rate; season RWA with in-window opponents (with or
without the tier lift) before another year of maps. Earlier lists still stand (metric_audit_nov24/cs2/README.md,
rwa_ark_nov30/prereg.md, data/retests.json).
