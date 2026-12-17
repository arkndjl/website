# Soccer and soccer prospects: metric audit, Dec 17 2026

`prereg.md` was committed before anything was scored (e3eb298; amendment 1 in 14ca269, before P1 and P2 ran).
Research data: the Understat match cache, 2014-15 to 2025-26 (`scripts/.cache/soccer`, untracked, unpacked from the
shared folder's `soccer/understat_cache.tgz`). Nothing from 2026-27 was read for a fit choice or a test.
Understat still served nothing on Dec 17.

## Inventory

Held-out numbers are R2 on big five club goal difference unless a row says otherwise. "Describe" is the same season,
"predict" is next season's club goal difference from this season's rate on next season's minutes, and "r next SV" is the
player's own next-season SV a 90 (900+ minutes in both). All from `results.json` `map` (the public harness of
`scripts/soccer_public_research.py` on the refilled season files), pairs 2014-15 to 2025-26.

| Metric | Kind | Level | Describe | Predict | r next SV | Source of the number |
|---|---|---|---|---|---|---|
| SV / SVAR | descriptive | player, rate / count | .873 | .618 | .691 | `results.json:map.metrics.SV`; the fit's own sum reads .902 (`data/soccer_sv_fit.json:r2Gd`) |
| GAR, GAR/90 | three-season value | player | .844 | .629 | .680 | `data/soccer_public_research.json:metrics.GAR/90` |
| p/90 | predictive | player, rate | .840 | .627 | .733 | `results.json:map.metrics.p/90`; weighted error .003438 against .003555 (`research/pwar_round2.json:soccer.final`) |
| aGAR/90 (rookies) | descriptive, age adjusted | player | .839 | .629 | .688 | `scripts/research/port_nov23/soccer/agar.json` (t -2.66, 7 of 8) |
| 1Y / 3Y, P20 / P80 | predictive | player, count | | RMSE 1.306 / 3.492 | | `data/soccer_proj_fit.json:1y.grid.3.rmse`, `3y.grid.3.rmse` |
| OVR | predictive | player, grade | | value r .729 against .720 | | `research/ovr_research.json:soccer.combo` |
| xMV | market | player, dollars | .842 | .618 | .528 | `data/soccer_mv_fit.json:models.10-24.heldR2` (.733 on market value) |
| GAR / SVAR on FotMob | stand-in | player | | | | `data/soccer_fm_gar_fit.json:test.r` (gar .928, sv .95) |
| tGAR (prospects) | descriptive team share | player | | | | no held-out number of its own |
| Prospect FV | predictive | player, grade | | MSE 53.85 | | `data/soccer_prospects_fit.json:mse` (not changed) |
| ARK Ranking, clubs | predictive | team | | log loss .9709, close .9663 | | `data/soccer_games_fit.json:vsClose.hold` |
| ARK Ranking, national teams | predictive | team | | log loss .8595, Elo .8750 | | `data/soccer_intl_fit.json:report.held` |
| market value (public) | | | .752 | .608 | .541 | `results.json:map.metrics.market value` |
| on-pitch xGD (public) | | | .831 | .605 | .526 | same |
| G+A a 90 (public) | | | .797 | .513 | .533 | same |
| npxG+xA a 90 (public) | | | .733 | .493 | .549 | same |

On next season's club goal difference GAR a 90 (.629) and p/90 (.627) are level. p/90 leads player by player (.733
against .691 for SV and .680 for GAR a 90). Keepers alone: p/90 .413, SV .419, GAR a 90 .378 (861 pairs).

## Tests

Holm at .05 over D1, D2, P1 and P2.

| Key | What | Target, split | Before | After | t | Seasons | Result |
|---|---|---|---|---|---|---|---|
| D1 | SV split into attack and defence against GAR's Off and Def | club goals for and against, same season, slope left one season out | attack .836, defence .806 | attack .903, defence .736 | -10.79 and +19.05 | 12/12 and 0/12 | fail (both sides had to pass) |
| D2 | Keepers' saves on shots on target only | odd against even matches of a keeper season, variance of the other half explained | r .064, .0022 | r .102, .0106 | 3.33 (p .0033) | 10/12 | pass, shipped |
| P1 | Keeper p/90 with a memory of saves on target | next-season SV a 90, walk forward 10 seasons | .002866 | .002841 | -1.30, split -0.04 | 6/10 | fail |
| P2 | p/90 with seasons at another club discounted | next-season SV a 90, walk forward | .003438 | .003441 | +5.0, split +2.3 | 2/10 | fail |
| T1 | ARK Ranking against a public club rating | match log loss | | | | | blocked: the 538 archive is gone and ClubElo answered 503 |

Read after D2 and outside the registration (`D1_after_D2`): the defence part reads .798 against GAR Def's .806
(t 3.0, 3 of 12), so it is still behind and the board keeps GAR's Off and Def.

D2 in the metric: SVAR's club goal difference R2 went from .890 to .902 over 1,170 club seasons. No outfield row moved.
Keepers moved by .43 goals of SVAR on average (largest 3.04). In 2025-26 no keeper is in the SVAR top 30 and three are
in the top 100.

`soccer_gar_role` was checked: its trigger (Understat back, the Transfermarkt dump on hand) has not come.

## Scripts

- `common.py`: results writer, paired t.
- `d1_sides.py [key]`: D1 (and `D1_after_D2`).
- `d2_keepers.py`: D2; writes the `gkt` block of `research/soccer_sv_shrink.json` on a pass.
- `p_tests.py`: P1 and P2 on the p/90 harness (`scripts/research/pwar_nov28/`).
- `rescore.py`: the inventory numbers above.

All of them need the match cache: `mkdir -p scripts/.cache/soccer && tar -xzf /mnt/project-files/soccer/understat_cache.tgz -C scripts/.cache/soccer`.

## What changed in the generators

- `scripts/soccer_players.py`: `sot_curve()`, `sot_p()`, and `gkt` on keeper rows in `parse_match`.
- `scripts/soccer_sv.py`: keeper saves read `gkt` at `kGkT` when the fit has the curve and every keeper of the
  league-season has the input, else the old measure at `kGk`. `--gkt` fits the curve on finished seasons and refills them.
  Frozen keeper rows read `scripts/data/soccer_gkt.json`.
- Refit on the new SV the same day: `data/soccer_pg90_cal.json` (`scripts/research/pwar_nov28/soccer.py`),
  `data/soccer_proj_fit.json` (`scripts/soccer_proj_research.py`), `data/soccer_public_research.json`.
- Boards: `layouts/shortcodes/soccerplayers.html` (SV ahead of GAR, card columns), `layouts/shortcodes/ovr.html`
  (soccer hovers), `scripts/charts_build.py` (soccer order and defaults).
- Glossary: `research/library_adds/arkm_soccer.json`, `scripts/gfx_terms/arkm_soccer.py`.
