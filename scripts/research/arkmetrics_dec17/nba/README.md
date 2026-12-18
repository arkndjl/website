# ARKMETRICS audit, NBA (Dec 17 2026)

`prereg.md` was committed before any candidate was scored (commit 4bdec61). Scripts: `tests.py` (T1 to T4 and the post hoc reads) -> `t1_t4.json`,
`t5_game.py` -> `t5.json`, `pack.py` -> `results.json` and `handoff.json`. No 2026-27 file is read by any of them.

Rerun: `python3 scripts/research/arkmetrics_dec17/nba/tests.py /mnt/project-files [T1 T2 T3 T4 | posthoc]`, `t5_game.py /mnt/project-files`, then `pack.py`.
T2 needs the Basketball-Reference season pages in `scripts/.cache/nba/lg_<S>.html` (`nba_xpm.fetch(S, False, '')`, one request every four seconds).

## Inventory

| metric | glossary term | kind | unit | level | held-out number | source | public metrics on the same test |
|---|---|---|---|---|---|---|---|
| XPM (rXPM) | XPM | descriptive | rate | player | 0.6768 (next-season team net R2, nine pairs (same season is 1 by construction)) | `data/nba_rxpm_research.json:metrics.rXPM (team-adjusted).predict` | BPM 0.6438, DPM 0.623, WS/48 0.5586, PER 0.5379 |
| O-XPM | O-XPM (NBA) | descriptive | rate | player | 0.6451 (next-season team offense R2, nine pairs) | `data/nba_side_research.json:sides.o.metrics.O-XPM.team` | O-BPM 0.6171, O-DPM 0.6432 |
| D-XPM | D-XPM (NBA) | descriptive | rate | player | 0.4471 (next-season team defense R2, nine pairs) | `data/nba_side_research.json:sides.d.metrics.D-XPM.team` | D-BPM 0.3769, D-DPM 0.3959 |
| VORX | VORX | descriptive | count | player | 0.9378 (same-season team win% R2 from summed value) | `data/nba_vorx_research.json:metrics.rXPM.same.r2` | VORX on the box blend 0.9265 |
| pXPM | pXPM (predictive XPM) | predictive | rate | player | 1.2105 (next-season player XPM RMSE, 250+ MP, fifteen pairs (rebuilt Dec 17)) | `scripts/research/arkmetrics_dec17/nba/results.json:harness.pxpm_rebuilt.rmse` | XPM as played 1.4569, BPM 1.9498, DPM 1.3788 |
| pXPM 80% range | pXPM (predictive XPM) | predictive | rate | player | 1.6582 (log loss of next-season XPM against one spread for everyone, leave one pair out) | `data/nba_pxpm_interval.json:test.logloss` | one spread 1.6633 |
| OVR | ARK OVR (overall) | predictive | grade | player | 0.807 (next-season value r, after the Nov 30 refit) | `scripts/research/dxpm_nov30/ovr_refit.json:live.r` | pXPM alone 0.801 |
| team OVR | ARK OVR (overall) | predictive | grade | team | 0.699 (next-season team R2, rates weighted by minutes) | `research/ovr_research.json:team.nba.mins.r2` | none |
| XPM (proj) / Proj | XPM (proj) | predictive | rate | player | 0.806 (cover of the 80% range, veterans) | `data/nba_proj_fit.json:vet.cover80` | none |
| 1Y / 3Y | 1Y / 3Y XPM | predictive | rate | player | 1.1681 (next three seasons RMSE, shipped form against the aged projection) | `data/nba_proj3y_fit.json:rawCheck.rmse.F4` | aged projection 1.1949 |
| aXPM | aXPM (NBA rookies) | predictive | rate | player | 0.3785 (rookies, Spearman with next-three-season VORX) | `data/nba_rookie_measure_research.json:targets.fv.axpm.all.rho` | VORX 0.3978 |
| Surplus (contract value) | Contract value (surplus) | predictive | dollars | player | 0.0827 (team surplus against next-season win share, MAE) | `research/payroll_efficiency.json:nba.surplus.mae` | no surplus term 0.0926 |
| xAAV | xAAV | predictive | dollars | player | 5.035 (held-out miss on signed deals, % of the cap) | `data/xaav_fit.json:nba.forms.base.maeA` | none |
| MD / PAOE | MD / PAOE (matchups) | descriptive | rate | player |  (none on file) | `` | none |
| lineup sNet / on-off | Opponent adjustment (player and lineup rates) | descriptive | rate | unit |  (none of its own on file) | `` | none |
| G League NBA% / xVORX | G League NBA% / 500% / xVORX | predictive | odds | player | 0.883 (NBA next season, held-out AUC) | `data/gleague_callup_fit.json:tests.0.auc` | call-up history alone 0.846 |
| ARK Ranking | ARK Ranking | predictive | rate | team | 10.4304 (margin MAE on lined games from ranks alone, 2015-26) | `data/rank_vs_public_research.json:nba.tables.lined.all.ark.mae` | SRS 10.6739, standings 10.7365, closing line 10.0932 |
| gXPM-b (working label, one game) |  | descriptive | rate | player | 0.9533 (r between the mean single-game value and season XPM, 500+ MP, eight seasons) | `scripts/research/arkmetrics_dec17/nba/results.json:T5.mean_r.gxpmb` | Game Score a 48 0.8533, plus-minus a 48 0.6288 |

Gaps found:
- XPM (rXPM): scripts/nba_xpm.py build() / team_adj(); half of it is DPM, which databallr builds with a prior, so XPM is not strictly season-only (for_noah)
- VORX: no public wins-over-replacement number (VORP, win shares) on the same test: a gap
- pXPM: on team sums pXPM (.6745) is level with XPM (.6768); data/nba_pxpm_research.json is the Nov 24 run and predates the D-XPM and no-DPM changes
- MD / PAOE: gap: no held-out or year-to-year number on file; the source has one season a year
- lineup sNet / on-off: gap: sNet has no glossary term of its own (hover SNET points at an abbreviation group); lineup terms failed as game inputs (data/nba_lineups_research.json)
- No descriptive team composite on the NBA page beyond the record, net rating and the adjusted unit ratings. None was built: summed VORX already reproduces win% at R2 .938, so a new team number would repeat it.
- `data/nba_pxpm_research.json` still holds the Nov 24 run (pXPM .654 / 1.187, rXPM .640). On today's files the harness reads pXPM .6745 / 1.2105 and XPM .6768 / 1.4569 (`results.json` harness). The pXPM glossary entry reads the old file.

## Tests (Holm over the five)

| test | candidate | target | before | after | t | pairs | result |
|---|---|---|---|---|---|---|---|
| pxpm_3p_luck | pXPM with three-point luck out of the offensive read | next-season player XPM RMSE (guard: team net R2) | 1.2105 | 1.2031 | -4.03 | 14/15 | fail. primary passes, team guard fails (0.6745 to 0.6712, limit .003) |
| pxpm_opp3_luck | pXPM's defensive read with the opponents' three-point luck out of the team anchor | next-season team defense R2 | 0.4683 | 0.4687 | 0.07 | 5/9 | fail. post hoc the player RMSE moved 1.2105 to 1.2045 (t -2.90, 13/15), team net level |
| oxpm_usage_adj | O-XPM's team adjustment handed out by usage | next-season team offense R2 | 0.6454 | 0.6447 | -1.23 | 4/9 | fail. the unadjusted blend reads .658 (t 1.14 against the live number, 4/9) |
| pxpm_interval | pXPM spread by sample against one spread | Gaussian log loss of next-season XPM, 80% cover by band | 1.6633 | 1.6582 | -3.84 | 14/15 | pass, shipped. cover .80 / .80 / .82 by band; one spread .73 / .80 / .84 |
| nba_single_game | a single-game number: ridge box value anchored to the game margin | r between mean game value and season XPM, against Game Score and plus-minus | 0.8533 | 0.9533 | 28.69 | 8/8 | pass. no page shows game lines; a lead for a box score column |

T4 (t -3.84) and T5 (t 28.69 against Game Score) clear Holm over five; T1 clears on its primary (t -4.03) and fails its team guard; T2 and T3 fail their primaries.

Notes on the runs:
- T1 was first scored with the luck term divided by 100 by mistake. The registered grid was rerun after the fix and only that run is reported. The pick sits inside the grid (lam .5, k 150).
- T1 improves the player error and lowers the team number, the same split the Nov 24 team adjustment inside pXPM showed in the other direction. At lam .25 the player error is 1.2037 to 1.2045 and the team number .673 (inside the guard), read after the fact.
- T2: the opponents' three-point luck does not move next season's team defense (.4683 to .4687) but lowers the player error (post hoc 1.2105 to 1.2045, t -2.90, 13 of 15). Not shipped: the registered primary failed.
- T3: by usage every g is worse than the even adjustment. Keeping none of the adjustment reads .658, t 1.14 against the live number, so the team adjustment stays (it is what makes the same season add up).
- T4 shipped: `scripts/nba_pxpm_interval.py --fit` -> `data/nba_pxpm_interval.json`, `pxpm_sd()` and `sxsd` in `scripts/nba_xpm.py`, the range under pXPM in `layouts/shortcodes/nbaxpm.html`. r between the stated sd and the absolute error is .10.
- T5 passed and changes nothing on the site: no NBA page shows game lines. The box file named in the prereg carries no plus-minus, so the full ESPN lines in the project files were used (noted before scoring).

## Boards and cards

| tab | context | sorted by on load | lead | verdict | note |
|---|---|---|---|---|---|
| VORX/XPM leaders | D | XPM on the qualified default, VORX under 1,000 MP | the ranked number (VORX or XPM), then XPM, O-XPM, D-XPM, pXPM, Proj, 3Y, OVR | fixed | sort and lead were right; pXPM now carries its 80% range under it |
| matchups | D | MD | MD, Allowed, PAOE, OVR | open | ranked by assignment difficulty by design; PAOE (the performance number) has no reliability on file, so no case to lead with it |
| overall | P | OVR | OVR, then pXPM and the OVR inputs | ok |  |
| projections | P | P50 VORX | percentile projections | ok |  |
| rookies | D | VORX (XPM on the qualified view) | VORX, XPM, then pXPM, 3Y, aXPM, Proj | ok | key vorx, qkey xpm (scripts/rookies.py) |
| next up | P | EDGE | EDGE, BO%, signals, usage, MPG, XPM, pXPM, CEIL | ok |  |
| G League | P | the view (NBA%) | NBA%, REG%, xVORX, xXPM, OVR after the box line | ok |  |
| predictive awards | P | P(win) | P(win), Mkt, OVR | ok |  |
| conviction awards | D | the award score on this season | score, no OVR | ok |  |
| charts | D | career XPM with pXPM dashed; scatter age x XPM | XPM | fixed | the XPM line read "expected plus-minus"; it is Cross Plus-Minus (file refreshes on the next charts run) |
| ARKLIST | D | XPM as played | XPM | ok |  |
| depth chart | P | depth order | pXPM grade | ok | grade = pXPM since Nov 27 |
| backup watch | P | xGap | xGap, pXPM grades, OVR, St OVR | ok |  |
| lineups | D | minutes | MIN, then sNet (the key column) | ok | a team view by minutes; the ranked view is lineup leaders |
| on/off | D | shrunk on-off | sOn-Off | ok |  |
| lineup leaders | D | sNet | sNet | ok |  |
| transactions | D | date | date | ok |  |
| games / game table | P | tip time | model line and win chance | ok |  |
| ARK Ranking | P | Rating | Rating, Inj, Full, then Rec, Off, Def | ok |  |
| team OVR | P | OVR | OVR | ok |  |
| season odds / bracket | P | title odds | xW, playoff, title | ok |  |
| units (offense, defense) | D | Adj rating | G, Adj, Rtg | ok |  |
| team builder | P | verdict order | verdict, vs Repl, xAAV, OVR | ok |  |
| payrolls / cap space / contracts / free agents | P | Eff+ (teams), the deal (contracts) | Eff+, Surplus | ok |  |
| contract value | P | Contract (surplus over the deal) | Contract, Surplus, xAAV, Proj, VORX, OVR | ok |  |
| all-time players (peak seasons, careers) | D | era-adjusted season value | SV / SVAR, then the unadjusted number | ok |  |
| all-time (teams, offenses, defenses, coaches) | D | Rtg+ | Rtg+, Off+, Def+ | ok |  |

| card | lead | verdict | note |
|---|---|---|---|
| build (table GFX) | the view key after the player (gfxCols set in nbaxpm.html, ovr.html, rookies.html) | ok | the new range under pXPM is dropped from the table card with the other sub-lines (.nbaxpm__od) |
| player card (pcTiles block, gfx.js about line 2054) | VORX first on a descriptive card; after the lead tiles on a predictive one | fixed | VORX was put first on every NBA card, ahead of BO%, NBA% or the pXPM grade on next up, G League, depth and projections |
| pcOvr / teamOvr | OVR tile only in a predictive context | ok |  |
| buildChart | XPM, pXPM dashed | ok | label fixed in charts_build.py |
| buildProBuilder / buildProWindow / buildProDepth | verdict, OVR | ok |  |
| buildPayroll | payroll, Eff+ and Surplus | ok |  |
| buildExplain / buildWide (glossary cards) |  | open | the pXPM card needs glossary_gfx.py rerun to pick up the new lines; no new card module added |

## Don't redo

- O-XPM team adjustment by usage (g .5 to 1.5): worse at every g.
- pXPM three-point luck at lam >= .5: the team number falls past the guard.
- Opponent three-point luck judged on next-season team defense: flat.
- A single spread for pXPM: under-covers low-minute players (.73 at 80%).
