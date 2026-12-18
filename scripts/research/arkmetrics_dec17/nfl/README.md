# ARKMETRICS audit, NFL (Dec 17 2026)

Seasons 2016-25 only (no 2026 file read). Pre-registration: `prereg.md` (committed before scoring). Run:
`python3 scripts/nfl_xv.py --prep`, `scripts/research/metric_audit_nov24/nfl/prep.py`, `sv_prep.py` (caches), then
`test_rate.py` (D1, P1, P2), `test_p1_guard.py`, `test_st.py` (P3), `python3 scripts/nfl_rate_research.py --prep` and
`python3 scripts/nfl_rate_research.py` (the fit, with the by-component step), `pack.py` -> `results.json`.

## Inventory

| metric | glossary term | kind | unit | level | written by | held-out number |
|---|---|---|---|---|---|---|
| XV | XV | descriptive | count (wins) | player | scripts/nfl_xv.py, nfl_war.py | describe held out .604 (metric_audit_nov24/nfl/results.json metrics.xv.describe.heldR2) |
| XV/17 | XV | descriptive | pace | player | nflwar.html (from XV) | XV's |
| XV/60 (new) | rXP/60 / pXP/60 (NFL) | descriptive | rate | player | scripts/nfl_rate.py `xv60` | .508 qualified, .581 all rows (results.json tests.D1) |
| NFL WAR (.6 AV WAR + .4 XV + ST), WAA, WAR/17 | NFL WAR, WAA | descriptive | count | player, team (team WAR) | scripts/nfl_war.py | .401 (metrics.board.describe.heldR2) |
| AV | NFL WAR | descriptive | count | player | scripts/nfl_war.py | .268; predict team .317 |
| rXP/60 | rXP/60 / pXP/60 (NFL) | descriptive | rate | player | scripts/nfl_rate.py | .379 qualified (tests.D1.before); pXP/60's target |
| pXP/60, Pct | rXP/60 / pXP/60 (NFL) | predictive | rate | player | scripts/nfl_rate.py, fit nfl_rate_research.py | next-season MSE .2149 against .2791 position mean (data/nfl_rate_fit.json forms) |
| 1Y / 3Y | NFL WAR | predictive | count | player | scripts/nfl_war_proj.py | data/nfl_war_proj_fit.json |
| P20 / P50 / P80 | P20 / P50 / P80 projections | predictive | count | player | scripts/player_pctl.py | data/pctl_fit_nfl.json report |
| OVR | ARK OVR (overall) | predictive | grade | player | scripts/ovr.py | value r .387 half blend, .395 one scale (research/nfl_poscredit.json blend.r) |
| team OVR | ARK OVR (overall) | predictive | grade | team | scripts/ovr.py | none for the NFL (gap) |
| SV, SVAR (QB) | SV (NFL QBs) | descriptive | rate a game, count | player | scripts/nfl_qb.py | inside the QB tab .284 against XV .537 (byGroup.QB) |
| SV, SVAR, SV/100 (skill, defenders) | SV (NFL skill players, defenders) | descriptive | rate, count | player | scripts/nfl_season_value.py | .073 skill, .045 defense against XV .444, .267 |
| ANY/A+ / TAY/P+ / AY+ | ANY/A+ / TAY/P+ / AY+ | descriptive | plus | player | scripts/alltime.py | era gate only |
| FG+ / KO+, Adj (K, P) | FG+ / KO+ (kickers and punters) | descriptive | points, shrunk | player | scripts/st_kickers.py | year-to-year r (data/nfl_st_war.json); results.json tests.P3 |
| Yds+ / YOE, Adj (KR, PR) | Yds+ / YOE (returners) | descriptive | yards, shrunk | player | scripts/st_returners.py | data/nfl_st_war.json kinds.kr / pr |
| ST (in WAR) | NFL WAR | descriptive, shrunk to what carries | count | player | scripts/nfl_st_war.py | forward slope 1.0, team t 3.67 |
| xGap | Backup watch / xGap | predictive | rate gap | player | scripts/backup_age.py | data/backup_age.json sports.nfl |
| xAAV | xAAV | predictive (market) | dollars | player | scripts/xaav.py | data/xaav_fit.json nfl |
| Surplus / Eff+ | Surplus / Eff+ | predictive | dollars | team | scripts/payrolls.py | failed for the NFL (research/payroll_efficiency.json nfl) |
| ARK Ranking, season odds | ARK Ranking, NFL rating, Season odds | predictive | points, odds | team | scripts/nfl_games.py | lined MAE 10.073, nfelo 10.076 (data/rank_vs_public_research.json nfl) |
| Off EPA / Def EPA, units | Rtg+ / Off+ / Def+ | descriptive | rate | unit | scripts/team_units.py | none |

Gaps found: no descriptive per-snap rate from XV (filled, XV/60); kickers and punters have no predictive rate and no OVR
(P3 failed, stays open); team OVR has no NFL held-out number; SV trails XV inside its own three tabs (registered below);
the team-level predictive pick AV (.317) is matched by a constant times returning snaps (.318, port round), so no player
metric is shown to beat continuity for next season's team; the pXP/60 hover carried typed K and test numbers that no
longer matched the fit file (fixed, read from the file).

## Tests (Holm over the four)

| test | target | before -> after | t | seasons | p Holm | result |
|---|---|---|---|---|---|---|
| D1 XV/60 against rXP/60, qualified players | weeks 1-9 rate x weeks 10+ snaps -> weeks 10+ margin, held-out R2 | .379 -> .508 | -5.39 | 8/8 | .000 | PASS, shipped (a column) |
| D1 all rows | same | .376 -> .581 | -6.71 | 8/8 | | |
| P1 pXP/60 by component | next-season rXP/60, weighted MSE, XV on weights without the season | .2451 -> .2438 | -3.35 | 9/9 | .001 | PASS as registered, not shipped (below) |
| P1 guard | predict team, held-out R2 | .2436 -> .2446 | -0.30 | 3/7 | | holds |
| P1 on the board's own rows | the fit script's step, XV on the shipped weights | .2149 -> .2143 | -1.92 | 8/9 | | short of the bar |
| P2 season weights by group | next-season rXP/60 | .2451 -> .2455 | +0.83 | 3/9 | .80 | FAIL |
| P3 kickers and punters, three seasons | next-season points over expected a play | .00896 -> .00886 | -1.04 | 6/9 | .30 | FAIL |

D1, reported with no gate: year-to-year r among players qualified in both seasons, rXP/60 .425, XV/60 .349, the AV rate
.487 (n 3,556). The AV rate describes the weeks left worst (.252) and repeats best, which is the team's scoring carried
in AV's split. XV/60 is the descriptive rate; rXP/60 stays as pXP/60's target and input.

P1: passed its registered gate and its guard. The live form is fit and served on the board's own rows (XV on the
shipped weights), and there the step is t -1.92, 8 of 9, short of the chain's bar (t <= -2, 7 of 9), so
`nfl_rate_research.py` kept marcelM. The code path (`marcelC` in nfl_rate.py and nfl_rate_research.py) is in place and
the fit script adopts it by itself when the step clears the bar. By group on the registered rows: RB t -3.36, TE -3.46,
DB -2.53, WR -1.62; QB, OL, DL and LB flat.

P3: for punters the one-season shrink beats calling every punter average (t -3.63, 8/9) and three seasons do not beat
one (t -1.62). For kickers nothing beats average (one-season shrink t -1.15; year-to-year r .113). No predictive
specialist rate ships.

The refit also refreshed data/nfl_rate_fit.json on today's board replays (the Nov 24 2020 position patch was never
rerun into it): same form, K QB 900 to 650 and LB 1300 to 1800, next-season MSE .2149.

## Boards and cards
See `handoff.json` (`boards`, `gfx`). Fixed: WAR leaders (XV/60 column, pXP/60 hover from the fit file), rookies (XV/60
column), charts (XV/60 metric, rate labels said "over replacement"). Everything else was already on its context's pick.

## Don't redo
Season weights by group for pXP/60 (P2); a three-season rate for kickers and punters before 2026 is in (P3); pXP/60 by
component before the 2026 season is in (`pxp_by_component`).
