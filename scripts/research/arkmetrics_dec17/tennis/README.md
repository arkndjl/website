# ARKMETRICS audit, tennis, Dec 17 2026

Pre-registered in prereg.md (sha256 e4a01cde..., commit 376e6ed) before any score was read. Lockbox: nothing after
20261110 (the export used, /mnt/project-files/tennis/matches.csv.gz, ends Oct 26 2026). The harness is the Nov 24
audit's: `passes.py full` and `passes.py half` (34 s and 19 s, the live fit walked forward, a Dec 31 snapshot of every
metric into scripts/.cache/tennis/arkm_dec17), then `score.py` -> results.json, research/ovr_tennis_research.json.
The run reproduces the Nov 24 picks to the fourth decimal (results.json `picks`).

## Inventory

| metric | glossary | kind | unit | written by | held-out number |
|---|---|---|---|---|---|
| ARK | Tennis ARK | predictive | win chance | tennis_model.py `ark_board` | next-season R2 .1074 (`picks.ark.predict.r2`); TA / 538 Elo .1066, official rank .083 |
| Elo | Elo / Elo+ (tennis) | predictive | rating | tennis_model.py `elo_update` | .1075, a tie with ARK (t +.2) |
| Elo+ | Elo / Elo+ (tennis) | predictive | plus | tennis_prospects.py | none of its own (gap) |
| Hard / Clay / Grass | Tennis ARK | predictive | win chance | tennis_model.py `ark_board` | own-surface next-season R2 .1118 against ARK .1074 (`X.X1`), new |
| 1Y (24, 36 mo) | Tennis ARK | predictive | win chance | tennis_proj_research.py | RMSE .4152 against .4415 (data/tennis_proj_fit.json) |
| match chance | Tennis ARK | predictive | odds | tennis_model.py `predict` | log loss .5927 held; the close leads it, .5903 against .5977 on 2025-26 |
| OVR | ARK OVR (overall) | predictive | 0-99 | ovr.py `tennis_build` | ATP ARK + rPA + age: `O.atp_sv.combo`, new; WTA ARK alone |
| WAR (52 wk, level weighted) | PA / rPA (tennis) | predictive | count | tennis_model.py `war` | next-season R2 .0852 |
| SPW+ / RPW+ | SPW+ / RPW+ / xHold / xBreak | predictive | rate, a side | tennis_model.py `pside` | next-season serve points, log loss .66287 (`S.S1`), new form |
| xHold / xBreak | same | predictive | rate | tennis_model.py build | none of its own (gap, retest `tennis_xhold_scale`) |
| PA (pPA) | PA / rPA (tennis) | descriptive (multi-season weight) | rate | tennis_model.py `ppa` | held-out half R2 .1414 |
| rPA | PA / rPA (tennis) | descriptive, season only | rate | tennis_model.py `rpa` | .1353 |
| rSPW+ / rRPW+ | SPW+ / RPW+ / xHold / xBreak | descriptive | rate, a side | tennis_model.py `rside` | held-out half serve points, log loss .66293 (`S.S2`), new |
| SV | SV+ (tennis) | descriptive | count | tennis_model.py `sv` | held-out half R2 .0988; split-half r .81 / .82 |
| SV+ | SV+ (tennis) | descriptive | era scale | alltime.py | none (a scale on SV) |
| raw SPW, RPW, Hold, Break, DR, Ace, DF, BP | Tennis abbreviations | descriptive | rate | tennis_model.py `raw52` | DR .042, SPW .039, RPW .002 on the held-out half (Nov 24) |
| FV, T100% / T50% / T12% | Tennis FV model | predictive | grade, odds | tennis_prospects.py | data/tennis_prospects_fit.json (audited Dec 7, not rerun) |
| badges | Badges (players) | predictive | tag | tennis_badges.py | tennis_badge_backtest.py |

Gaps: no single-match number (single_game), no doubles of any kind, no PA by surface (tried, failed), no held-out
number for xHold / xBreak or Elo+, and scripts/awards.py holds no tennis draw. The glossary card for SPW+ still gives the
Kalman formula (scripts/gfx_terms/value_other.py is shared; handoff `rerun`).

## Tests

| test | target | before -> after | t (by tournament) | seasons | Holm p | result |
|---|---|---|---|---|---|---|
| S1 SPW+ / RPW+ on the sides of pPA against the Kalman ratings | next season's serve points, log loss a point (8.41 M points) | .663362 -> .662873 (match r .383 -> .428) | -20.24 (ATP -15.8, WTA -12.9) | 15/15 | < .001 | pass, shipped |
| S2 the season sides of rPA against raw SPW / RPW | serve points on the held-out half (4.26 M points) | .663913 -> .662926 (match r .366 -> .454) | -20.63 (ATP -15.8, WTA -13.8) | 15/15 | < .001 | pass, shipped |
| X1 the surface ARK column against ARK over the mix | next season's matches on that surface, R2 (54,400) | .1074 -> .1118 | -12.30 (hard -5.8, clay -9.6, grass -5.9) | 15/15 | < .001 | pass, nothing to change |
| X2 rPA by surface (shrunk to his own rate by 300 points) against rPA | held-out half on that surface, R2 (27,805) | .1353 -> .1224 | +7.66 | 1/15 | 1 | fail |

Read beside S1 / S2 with no ship rule: the season sides also beat the Kalman ratings next season (t -18.0); the decayed
sides describe the held-out half better than the season sides (t -12.4), the same pattern as PA against rPA; next-season r
by side: Kalman .76 / .70, pPA sides .91 / .88, season sides .82 / .76, raw .60 / .41.

OVR suite (scripts/research/ovr_nov28/suite.py; Y = next season's SV a match, 10+ matches, leave one season out;
t over seasons, Holm over the eight):

| tour (rows) | variant | squared error base -> variant | t | seasons | value r t | Holm p | gate |
|---|---|---|---|---|---|---|---|
| ATP (11,707) | rPA (holistic) | .014794 -> .014279 | -1.96 | 10/15 | 4.32 | .001 | pass |
| ATP | rPA by matches (holisticN) | -> .014378 | -1.88 | 10/15 | 5.12 | .001 | pass |
| ATP | career shrink | -> .014375 | -2.50 | 11/15 | 23.69 | < .001 | pass |
| ATP | age | -> .014051 | -3.54 | 11/15 | 3.07 | .005 | pass |
| ATP | rPA + age (the suite's kept combination) | -> .013456 | -4.95 | 14/15 | 4.78 (r .747 -> .758) | | shipped |
| WTA (5,027) | rPA | .017981 -> .019755 | +.51 | 8/12 | -1.38 | .69 | fail |
| WTA | rPA by matches | -> .019210 | +.45 | 8/12 | .53 | .61 | fail |
| WTA | career shrink | -> .017830 | -1.33 | 8/12 | 5.08 | .001 | pass, held |
| WTA | age | -> .017884 | -.62 | 9/12 | 5.10 | .001 | pass, held |

Read after the gate, not registered (`O_guard_top200`): the same suite on the 200 best by ARK a tour-season. ATP kept the
same two inputs (rPA t -3.18, age t -4.26). WTA kept age where the full pool kept the shrink, so nothing ships for WTA
(retest `ovr_wta_inputs`). 80% band coverage .802 / .803. The second reading with Y = next season's rPA is in results.json
(`O.atp_rpa`, `O.wta_rpa`) and decides nothing.

## Shipped

- scripts/tennis_model.py: `Model.pside` / `Model.rside`, the sides stored with every match in `value_update`; build
  writes `spwp` / `rpwp` / `xhold` / `xbrk` from the pPA sides and the new `rspw` / `rrpw`. Checked against the research
  pass (largest difference .0014). data/tennis.json takes them at the next tennis.yml run.
- layouts/shortcodes/tennisstats.html, tennisrank.html: columns, hovers, card columns, the OVR hover.
- scripts/ovr.py: `tennis_par`, `tennis_build(par)`, `--fit-tennis`; data/ovr_fit.json (`par.atp`, ATP anchors), data/ovr/atp.json,
  static/data/ovr/atp.json, data/ovr.json rebuilt. research/ovr_tennis_research.json is written by score.py.
- scripts/charts_build.py: PA and rPA in the tennis metric list; static/data/charts/tennis.json rebuilt.
- research/library_adds/arkm_tennis.json: the SPW+ entry's new body, lines for PA / rPA, Tennis ARK, and OVR.

## Cross-sport analogues

See handoff.json `analogues`: side splits of an opponent-adjusted count (CS2 / ESEA T and CT side, NHL and soccer
offence and defence parts), a split column scored on its own slice (CS2 maps), the OVR suite on rating snapshots (CS2).
