# ARKMETRICS audit, CFB (Dec 17 2026)

Pre-registered in `prereg.md` (committed before any scoring, 0ab4431). Lockbox: nothing from 2026 is read by a test.
Rerun: `node scripts/research/metric_audit_nov24/cfb/export.mjs` (PFN pages and ESPN results, no CFBD), then
`python3 pred_value.py` (A1), `python3 rb_psv.py` (B1, repo files), `python3 resume.py` (C1, repo files, about 6
minutes on a busy machine). Numbers for the page and the handoff are in `results.json`.

## Inventory

| metric | glossary term | kind | unit | level | writer | held-out number on file |
|---|---|---|---|---|---|---|
| XV | XV | D | count | player | scripts/cfb_av.mjs | describe .689 (metric_audit_nov24/cfb/player.json D3_xv) |
| College WAR | College WAR | P (tie XV) | count | player | scripts/cfb_av.mjs | predict .2552 (results.json carried.predict), describe .639 |
| WAA | WAA | D | count | player | scripts/cfb_av.mjs | none of its own |
| Stat+ | Stat+ | P | rate | player | scripts/fetch_cfb.mjs (PFN) | within-position repeat .511 (Nov 24 README) |
| Season AV | Season AV (college) | P, model internal | count | player | scripts/cfb_av.mjs | describe .656, predict .245 (Nov 24 README) |
| SV, SVAR | SV (CFB QBs, skill players), SVAR | D | rate, count | player | scripts/cfb_season_value.py | QB SV on team offense .452 (qb_team.json); trails Stat+ QB z .649 and passer efficiency .560 |
| pSV/60 QB | SV (CFB QBs, skill players) | P | rate | player | scripts/cfb_season_value.py add_psv | next-season MSE .0258 to .0159 (port_nov23 res_cfb_psv.json) |
| pSV/60 RB (new) | SV (CFB QBs, skill players) | P | rate | player | scripts/cfb_season_value.py add_psv_rb | next-season MSE .0241 to .0134 (res_rb_psv.json) |
| FG+ / KO+, Yds+ / YOE | their entries | D | count | player | scripts/st_kickers.py, st_value | Nov 2 research, not rescored |
| FV, recruit FV, Y1 FV, ARK stars | CFB FV model, Recruit FV / xFV, ARK stars | P | grade | player | scripts/fetch_cfb.mjs, cfb_recruit.mjs | audited Dec 7 and Dec 8, mapped only |
| xNIL / yNIL / zNIL | xNIL / yNIL / zNIL | P | dollars | player | scripts/fetch_cfb.mjs | none held out (retest nil_reported_deals) |
| ARK Ranking | ARK Ranking | P | rate | team | scripts/cfb_rank.mjs | lined games by rank 2017-21: 12.902, FPI 12.844 (data/rank_vs_public_research.json) |
| WAB (new) | WAB (CFB) | D | count | team | scripts/cfb_wab.py | held final CFP release -55.2 (res_resume.json) |

Gaps found: no descriptive team number (filled: WAB); no predictive rate for any non-QB (filled for RBs; receivers,
linemen and defenders stay empty: target ids from 2025 only, and no public play names a lineman or a tackler); WAA and
SVAR have no held-out number of their own; SV trails public passer efficiency on team offense; xNIL has no held-out
test; the predictive player pick (.2552) is the weakest of any sport and was not improved.

## Tests (Holm over the six registered)

| id | what | target | before -> after | t | k/n | result |
|---|---|---|---|---|---|---|
| A1 | position weights from each position's repeat (rho .44 to .80) | next-season team SRS R2, held out | .2552 -> .2391 | +2.07 | 2/6 | fail (player r within position .461 -> .439) |
| A2 | HS ARK stars prior for returning players | same | not run | | | registered, not run |
| A3 | HS ARK stars for players with no graded season | same | not run | | | registered, not run |
| B1 | rushing pSV/60 for RBs, K 300 | next season's rushing rate, weighted MSE, 849 pairs | .02414 -> .01343 | -9.73 | 10/10 | pass, shipped (slope .885) |
| C1a | WAB on the game model rating | final CFP release log likelihood, held 2022-25 | SRS -70.9 -> -60.5 | -3.63 | 3/4 | pass, not the form shipped |
| C1b | WAB on the season-only SRS | same | SRS -70.9 -> -55.2 | -9.31 | 4/4 | pass, shipped (display) |

A2 and A3 were not run: the pack (`scripts/data/arkstars_hist_cfb.json.gz`) holds each recruit's index, the stars are
cut at run time inside `arkstars_hist.py score()`, and the join of 16,556 PFN rows to past classes was not built in the
session. They are a lead, registered as retest `cfb_pred_pedigree`, not a failure.

B1 notes. Three seasons beat one season shrunk the same way (.01381 -> .01343, t -2.90, 8 of 10). The year-to-year r of
the raw rushing rate is .268 and of pSV .296. The 2025 RB rows of the SV history count targets, so they now carry
run-only fields (`rt`, `rp`; `python3 scripts/sv_history.py cfbruns`), and the column is fit and served on runs alone.

C1 notes. One-input models, held final-release log likelihood: losses -76.0, wins and losses -76.3, win % -77.0, the
game model's rating -80.0, the season's SRS -70.9, WAB on the model rating -60.5, WAB on the season-only SRS -55.2.
Share of the committee's top 25 in the metric's own top 25: WAB .89, SRS .81, losses .80, rating .70. Split-half r
(odd against even games, final releases 2017-25) .60. The t values run over 24 held releases, six a season, which are
not independent; 4 of 4 final releases is the cleaner read. The committee model itself is untouched.

## Shipped
- `scripts/cfb_season_value.py`: `add_psv_rb`, `rtot` on RB rows; `scripts/sv_history.py`: `rt` / `rp` and the
  `cfbruns` mode; `layouts/shortcodes/cfbseason.html`: pSV/60 column on the skill players tab.
- `scripts/cfb_wab.py` -> `data/cfb_wab.json`, WAB column on the ARK Ranking table, a step in cfb-board.yml.
- `layouts/shortcodes/streturners.html`: the CFB returners card takes FV where it asked for OVR.
- `research/library_adds/arkm_cfb.json`: the `WAB (CFB)` entry and a paragraph on the RB pSV/60.

## Not redone
Everything on the Nov 24 and Nov 27 lists and in data/retests.json (see prereg.md). XPS was not touched.
