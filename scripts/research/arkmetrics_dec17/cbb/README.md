# ARKMETRICS audit, college basketball (Dec 17 2026)

`prereg.md` (committed before scoring), `run.py` -> `results.json`, `handoff.json` (context map, boards, cards, retests,
text for the shared files). No 2026-27 outcome is read. Data: Barttorvik game logs and team results 2017-2026 (static
files, scripts/.cache, not committed) and the committed history (scripts/data/cbb_xpm_hist.json.gz, alltime_src.json.gz).
Barttorvik's season csv answered with a human check from this machine and was not read around.

## Inventory

| metric | glossary term | kind | unit | level | writer | held-out number on file |
|---|---|---|---|---|---|---|
| XPM (rXPM) | rXPM (CBB) | D | rate | player | scripts/cbb_xpm.py rxpm_lines / rxpm_stab | results.json who_sat_out.net; data/cbb_xpm_research.json rxpm3; data/cbb_side_research.json ship.net |
| O-XPM, D-XPM | O-XPM (CBB), D-XPM (CBB) | D | rate | player | same | results.json who_sat_out (offense, defense, even_games_odd_ratings); data/cbb_side_research.json ship.o / ship.d |
| VORX, WAA | CBB VORX / WAA | D | count | player | scripts/cbb_tabs.py war() | scripts/research/metric_audit_nov24/cbb/war_check.json |
| Stat+ | Stat+ (CBB) | D | grade | player | scripts/cbb_tabs.py splus | none of its own (a rescale of XPM by position) |
| Game Score | Game Score | D | count | one game | scripts/cbb_tabs.py game_score | results.json S1 (new today) |
| Standouts (XPM over x) | Standouts (CBB) | D | rate | player | scripts/cbb_tabs.py breakouts | none of its own |
| pXPM (board form), O / D | pXPM (CBB) | P | rate | player | scripts/cbb_xpm.py values2 / frozen | data/cbb_xpm_research.json pxpm2; data/cbb_pside_research.json |
| pXPM (box form) | pXPM (CBB) | P | rate | model input | scripts/cbb_xpm.py values | data/cbb_xpm_research.json pxpm, roster, game, fv |
| xXPM | xXPM | P | rate | player | scripts/cbb_fit.py xbpm_fit, cbb_live.py | data/cbb_xpm_research.json xbpm; xpm_swap_nov26 README |
| Next | (pXPM tab column) | P | count | player | scripts/cbb_next_research.py, cbb_next.py | data/cbb_next_fit.json summary |
| FV, NBA%, Peak XPM | CBB FV model, Peak XPM (CBB scale) | P | grade | player | scripts/cbb_fit.py, cbb_live.py | data/cbb_fit.json, data/cbb.json backtest (not touched) |
| Returning / talent | Returning / talent (CBB) | P (talent), D (returning shares) | rate | team | scripts/cbb_tabs.py teams() | none of its own |
| roster prior | CBB rating | P | rate | team | scripts/cbb_roster.py | data/cbb_xpm_research.json roster |
| ARK Ranking | ARK Ranking, CBB rating | P | rate | team | scripts/cbb_games_live.py | data/cbb_vs_public_research.json |
| WAB, Q1 wins | NCAA tournament odds | D | count | team | scripts/cbb_tourney.py Season.resume | data/cbb_tourney_fit.json selection.tests |

Gaps found: no descriptive team number sat beside the ARK rating (WAB was computed for the committee model and never
shown: fixed); Game Score had no held-out number (S1); O-XPM and D-XPM had no descriptive number by side (who sat out by
side, below); Stat+, Standouts and Returning carry no test of their own (each is a rescale or a difference of tested
numbers); no public player metric beyond Barttorvik's is free to read (EvanMiya and KenPom are never read). The Nov 24
open item (Next on the old BPM scale) was closed on Nov 26: data/cbb_next_fit.json's target is VORX on XPM; the position
lines wait on retest `cbb_next_pos`. Glossary numbers are placeholders read from the fit files, so none disagreed.

## Tests (Holm over S1, S2, S3, P1)

| test | target | before -> after | t | seasons better | p (Holm) | result |
|---|---|---|---|---|---|---|
| S1 a game-BPM count (gVORX) for Game Score | team margin in the game from the sum of its players, R2, leave one season out 2017-26 (108,739 team-games) | .5817 -> .5802; win log loss .4467 -> .4627 | .17 (win 4.33, worse) | 5/10 (win 1/10) | 1.0 | fail |
| S2 offensive team shift by usage | who sat out, offense, R2 | .0399 -> .0401; guard next-season offense R2 .5008 -> .5020 | -4.89 | 10/10 | .0013 | pass, not shipped |
| S3 team shift by minutes a game, both sides | who sat out, net, R2 | .0734 -> .0737 (offense .0399 -> .0403, defense .0301 -> .0301); guard next-season net R2 .6147 -> .6165 | -5.97 | 10/10 | .0004 | pass, not shipped |
| P1 top-end term on pXPM (P x \|P\|) | next-season rXPM, 200+ minute returners, RMSE, walk-forward origins 2012-25 (25,769 pairs) | 2.2143 -> 2.2144, b .0007 | .92 | 8/14 | 1.0 | tie |

S1: odd / even game reliability Game Score .869, gVORX .746, game BPM .683. Game Score stays the single-game number.

S2 / S3 passed the registered gate and are not live. The gain is three ten-thousandths of R2, the change rewrites the
published XPM formula, and the point-in-time history (scripts/cbb_xpm_hist.py) and the fits that train on it (xXPM, Next,
next up, Transfer%, landing) could not be rebuilt on the same form here, so shipping would have served a form nothing was
fit on. Registered as retests `cbb_xpm_shift_minutes` and `cbb_xpm_shift_usage` with the confirm on the 19-season designs.
The two are rivals on offense (minutes .0403, usage .0401); one of them ships at most.

### Amendment 1 (registered after the first four were scored, before these two were run; Holm over all six in results.json `holm6`)

| test | target | result | t | seasons better | p (Holm) | verdict |
|---|---|---|---|---|---|---|
| R1 the returning tab's lead column | next season's Barttorvik adjusted net rating from one column, leave one season out, 2008-09 to 2025-26 (6,217 team-seasons) | R2: Ret Min% 0.027, Ret VORX 0.647, Ret + In VORX 0.706, Net 0.276 | -33.13 | 18/18 | 0.0 | pass, shipped |
| P2 availability on pXPM (share of his team's games missed) | next-season rXPM, 200+ minute returners, RMSE, walk-forward origins 2019-25 (13,395 pairs) | 2.2441 -> 2.2446, b 0.3087 | 1.56 | 1/7 | 1.0 | fail |

R1 on the change in rating (secondary, reported): Ret Min% 0.064, Ret VORX 0.005, Ret + In VORX
0.000, Net 0.217 (t -5.3, 18/18). Ret + In VORX is a level (how
much production is on the roster), Net is a change (production gained or lost), and Ret Min% reads neither well. The
test's VORX is the flat-line form on the committed history; the live tab's is by position.

## Who sat out by side (inventory, no gate)

| side | XPM's split (BPM's) | game-BPM half | t | seasons |
|---|---|---|---|---|
| offense, full season ratings | .0399 | .0353 | -12.98 | 10/10 |
| defense, full season ratings | .0301 | .0379 | 17.19 | 0/10 |
| net, full season ratings | .0734 | .0717 | -7.29 | 10/10 |
| offense, odd games rated, even games scored | .0367 | .0288 | -9.72 | 10/10 |
| defense, odd games rated, even games scored | .0303 | .0287 | -6.19 | 10/10 |

A season game BPM holds the team's result in the games a player was in, so on the full season it has seen the game it is
scored on. The defensive half looked ahead of D-XPM until it was rated on the odd games and scored on the even ones (this
check was added after the first run and is not pre-registered). XPM's split leads on both sides there.

Where ours trails: O-XPM against O-BPM given the same shrink on next season's team offense (.547 against .565,
data/cbb_side_research.json ship.o; retest `cbb_xpm_side_lead` runs after 2026-27). That is a predictive test, and the
predictive pick on offense is pXPM's offensive side (.636, data/cbb_pside_research.json). The ARK Ranking trails the close
(9.009 against 8.824 on the same lined games, data/cbb_vs_public_research.json ranks.from2016.all).

## Shipped

- `scripts/cbb_tourney.py` live(): each team's `nc` carries `wab` and `q1` (the resume to date from finished games).
  `layouts/shortcodes/cbbpower.html`: WAB after Rec. `layouts/shortcodes/cbbtourney.html`: WAB and Q1 after Champ. Both
  draw only when the rows carry the field (after the next `cbb_games_live.py` run). A display change on a number whose
  held-out test is already on file (at-large log loss .056 on WAB alone against .104 on the rating alone, t -11.88, 11 of
  11 seasons), so no new gate.
- `scripts/cbb_tabs.py` teams(): the returning tab leads with and ranks by a new sum column, Ret+In VORX (`rin`, Ret VORX +
  In VORX), with Ret Min% second (R1). `data/cbb_teamtabs.json` takes the column at the next `cbb_tabs.py` run (cbb-board.yml);
  the generator could not be run here (Barttorvik's season csv answered with a human check), so the file is unchanged.

## Don't redo

- A game-BPM count for Game Score (S1); a top-end term on pXPM (P1); reading a game-BPM split on who sat out with
  full-season ratings (it has seen the game).
- Availability (games missed) on pXPM (P2: 1 of 7 origins better, the fitted sign positive); Ret Min% as the lead of the
  returning tab (R1).
