#!/usr/bin/env node
// Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
// Build the College Football ARKBOARD (data/cfb.json) from public sources.
//
//     node scripts/fetch_cfb.mjs            # fetch everything, rebuild data/cfb.json
//     node scripts/fetch_cfb.mjs --offline  # rebuild from the cached pulls (re-tune the model)
//     node scripts/fetch_cfb.mjs --skip-on3 # refetch PFN + ESPN, reuse cached ON3
//     add --no-dob to skip the date-of-birth lookups
//
// Sources
//   PFN  impact rankings (QB+, RB+, WR+, TE+, OLi, EDGE+, DT+, LB+, CB+, SAF+), every FBS/FCS
//        player and every season since 2019, embedded as packed JSON in each page.
//   ON3  college roster rankings (the On3 college grade), every position, every page. ON3 sits
//        behind Cloudflare, so it is read through headless Chromium (Playwright).
//   ESPN team list (logos, colors) and every FBS roster (class year, height, weight, headshot).
//   Dates of birth (for decimal age) for everyone on the board: Wikidata (P569), then the Wikipedia
//        infobox (Wikidata wins when they disagree).
//        Found dates are kept in data/cfb_dob.json (committed, so each player is looked up once);
//        misses are retried after a week.
//   data/cfb_manual.json  hand-kept dates of birth and player notes (see the file). Grades are the model's only.
//
// Board rules (any one puts a player on the board):
//   PFN score >= 89.5 · ON3 grade >= 95 · (PFN + ON3) / 2 >= 88
//   freshman with an ON3 grade · freshman with PFN >= 80
//
// The FV model (20-80, see FV_* below and the ARKBOARD page) grades every FBS player, not just the
// board, so a grade is a rank against the whole population. Raw pulls are cached in
// scripts/.cache/cfb/ (gitignored). Needs Node 18+ and, for ON3, the playwright package
// (`npm i -D playwright`, or a global install).
import { sameName, variant } from './cfb_names.mjs';
import { compact, posFits, Matcher } from './names.mjs';
import { pbpKey, pbpPlayers, pbpByGame, splitHalf, pbpTeamDowns, rbRoles, RB_ROLE_NAME } from './cfb_pbp.mjs';
import { parsePlays, overExpected, oeContext } from './cfb_oe.mjs';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { runModel, slimDrives, sitByGame, fitBeta, HIST_FIT } from './cfb_model.mjs';
import { liveInput, espnPlays, espnQbPpa } from './cfb_espn_md.mjs';
import { backtestRows, keyTable, updateLog, upsetBacktest, liveUpsets, favBacktest, favCuts, liveFavs } from './cfb_picks.mjs';
import { writeComps } from './cfb_comps.mjs';
import { assignBadges, archetypeOf, regressedZ, badgeSnaps, TIERS as BADGE_TIERS } from './cfb_badges.mjs';
import { teamRankings, readPolls, corePoll } from './cfb_rank.mjs';
import { loadGeo, pfnIndex, knownOdds, transferOdds, teamBuilder, transferWatch } from './cfb_transfer.mjs';
import { writeRecruits } from './cfb_recruit.mjs';
import { coachMarket } from './cfb_coach.mjs';
import { fetchRotoballer, fetchNewsHeadlines, headlineStatus, statusOf, headlineClauses, seasonOut, fetchQbr, topPerformers, TOP_GROUPS } from './cfb_teams.mjs';
import { fetchBoxes, fetchFullBoxes } from './cfb_box.mjs';
import { timelines } from './cfb_avail.mjs';
import { calendar, nyDate, postWd, lastPost, value as seasonValue } from './season.mjs';
import { weekStatuses, loadReports } from './cfb_avail_reports.mjs';
import { avOf, nameKey } from './cfb_teams.mjs';
import { seasonAv, SAV_W, SAV_REPL, cwar, nwar, CWAR_PER_AV, specialistWar } from './cfb_av.mjs';
import { returning, draftsBy } from './cfb_ret_war.mjs';
import { yardShares, playerRates, fetchGames, fetchInjuries, cfbd, teamModels, gamesModel, staffModels, mockDrafts, mockSims, draftOdds, schoolPayK, RET_FROM, PORTAL_LOCK, fetchCombine, olSpot, fetchNflOrder, fetchNflNeeds, fetchNflTrades, addCompPicks, applyNflTrades, fetchNflRecentR1, ledgerNflTrades } from './cfb_teams.mjs';
import { boxNames, ledger } from './cfb_bowl_out.mjs';
import { espnBackups, refreshLines } from './cfb_espn_backups.mjs';
import { readCfbAll, writeCfbAll } from './cfb_all.mjs';
import { fvDist, cfbZ, fvdOf, atMean } from './fv_dist.mjs';
// the headline's stretched top (Oct 31 2026): fv in memory stays the mean (the builder, mocks, portal and team talent
// read it); the files carry it on the stretched scale, via FVR (and val() for cfb-all)
import { fvOf, fvReplacer } from './fv_scale.mjs';
const FVR = fvReplacer('cfb');
import { frameFV as frameFVOf, heightFV, bmiOf, inchesOf } from './cfb_frame.mjs';
import { measureOf, measureWeights } from './cfb_measure.mjs';

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const CACHE = path.join(ROOT, 'scripts', '.cache', 'cfb');
const OUT = path.join(ROOT, 'data', 'cfb.json');
const MANUAL = path.join(ROOT, 'data', 'cfb_manual.json');
const LOGOS = path.join(ROOT, 'static', 'img', 'cfb', 'logos');
const DOBS = path.join(ROOT, 'data', 'cfb_dob.json');
const CAL = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_calibration.json'), 'utf8'));
// position-change odds and spot norms (scripts/cfb_move_combine_fit.py, data/cfb_move_combine_fit.json)
const MOVE_FIT = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_move_combine_fit.json'), 'utf8'));
const HISTORY = path.join(ROOT, 'data', 'cfb_history.json');
const ALL_OUT = path.join(ROOT, 'static', 'data', 'cfb-all.json');
const COMPS_OUT = path.join(ROOT, 'static', 'data', 'cfb-comps.json');   // historical comps (scripts/cfb_comps.mjs)
const TEAMS_OUT = path.join(ROOT, 'data', 'cfb_teams.json');
const MOCK_OUT = path.join(ROOT, 'data', 'cfb_mock.json'), MOCK_CONV_OUT = path.join(ROOT, 'data', 'cfb_mock_conv.json'), MOCK_PRED_OUT = path.join(ROOT, 'data', 'cfb_mock_pred.json');
const NFL_LOGOS = path.join(ROOT, 'static', 'img', 'nfl');
const STAFF_IN = path.join(ROOT, 'data', 'cfb_staff.json');
const PROJ_OUT = path.join(ROOT, 'data', 'cfb_proj.json');
const GAMES_OUT = path.join(ROOT, 'data', 'cfb_games.json');
const SEASON = 2026;
const ARGS = new Set(process.argv.slice(2));
const OFFLINE = ARGS.has('--offline');
// --offline --news: the daily availability refresh. Everything comes from the cache except ESPN's schedule and
// injuries and Rotoballer's news, which are free; no PFN, On3 or CFBD pull (the CFBD quota is for the weekly runs).
const NEWS = OFFLINE && ARGS.has('--news') ? new Set(['games.json', 'injuries.json', 'rotoballer.json', 'headlines.json']) : new Set();
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36';

// ---- board rules ---------------------------------------------------------------------------
const RULES = { pfn: 89.5, on3: 95, avg: 88, frPfn: 80 };
// PFN grades FBS and FCS on separate curves (rankSeason restarts), so a 95 at Colgate is not a 95 at
// Georgia: FCS players are graded in a second pass (see FCS_* below) and translated onto the FBS scale.

// PFN board slug -> our position group, PFN's score label, matching ON3 position(s)
const POS = [
  { pfn: 'quarterback',      g: 'QB',   label: 'QB+',   on3: ['QB'] },
  { pfn: 'running-back',     g: 'RB',   label: 'RB+',   on3: ['RB'] },
  { pfn: 'wide-receiver',    g: 'WR',   label: 'WR+',   on3: ['WR'] },
  { pfn: 'tight-end',        g: 'TE',   label: 'TE+',   on3: ['TE'] },
  { pfn: 'offensive-line',   g: 'OL',   label: 'OLi',   on3: ['OT', 'IOL'] },
  { pfn: 'edge',             g: 'EDGE', label: 'EDGE+', on3: ['EDGE'] },
  { pfn: 'defensive-tackle', g: 'DL',   label: 'DT+',   on3: ['DL'] },
  { pfn: 'linebacker',       g: 'LB',   label: 'LB+',   on3: ['LB'] },
  { pfn: 'cornerback',       g: 'CB',   label: 'CB+',   on3: ['CB'] },
  { pfn: 'safety',           g: 'S',    label: 'SAF+',  on3: ['S'] },
];
const ON3_POS = ['QB', 'RB', 'WR', 'TE', 'OT', 'IOL', 'EDGE', 'DL', 'LB', 'CB', 'S', 'ATH'];
const ON3_TO_G = Object.fromEntries(POS.flatMap(p => p.on3.map(o => [o, p.g])));
ON3_TO_G.ATH = 'ATH';

// ---- FV model --------------------------------------------------------------------------------
// 1. Production: each season's PFN score as a z-score on that season's FBS curve, blended
//    Marcel-style over three seasons (5/4/3, by snaps) and regressed toward average with FV_K
//    weighted snaps, so five games in October can't outvote two full seasons.
// 2. Talent: the ON3 college grade, as a percentile of the FBS population at the position
//    (unranked players share the percentile band below the last ranked player).
// 3. Both turn into z-scores (inverse normal of the percentile); the composite is their
//    weighted mean plus an age term (younger at the same level = more projection), a frame term
//    (height/weight for the position) and a strength-of-schedule term.
// 4. FV is scarcity: within each position, the k-th best composite is compared to how many
//    players per NFL draft class reach each outcome tier, scaled by that position's share of
//    the 22 NFL starting spots. "+" marks talent well ahead of production in a young player.
const FV_WEIGHTS = { [SEASON]: 5, [SEASON - 1]: 4, [SEASON - 2]: 3 };   // this season and the two before
// regression, in weighted snaps (~600 current-season snaps). Stat+ backtest (scripts/cfb_statplus_backtest.mjs,
// data/cfb_statplus_backtest.json: PFN 2019-22 final seasons against NFL AV): more regression predicts better at
// every tested position, r .488 -> .497 (offense) and .386 -> .389 (defense) going from 1500 to 3000, and up to
// .51 / .40 by 12000; 3000 takes most of it without burying a breakout in his first half-season. The 5/4/3
// season weights are within .01 of the best blend on either side of the ball
const FV_K = 3000;
// talent vs production: two-predictor regression weights, b1 = (r1 - r12 r2) / (1 - r12^2), with
// scouting-grade validity ~.70 (draft slot tracks NFL careers better than production does),
// production validity ~.62 (backtest, selection-corrected) and ~.5 between them -> .52 / .36,
// normalized to .6 / .4. The other feeders are smaller, capped adjustments on top.
// Weights measured against NFL outcomes (backtest, out of sample): production carries about twice the
// signal of recruiting pedigree (R .54 vs .33 alone); team strength adds ~.12, age ~.10. On3's college
// grade has no history to test, but it is a current scouting read (the closest thing to an NFL board),
// so it shares the load with production: talent .40, production .40, pedigree (247 composite, FV_HS)
// .15 (half when On3 grades the player, since its grade already folds pedigree in), team strength .05.
const FV_W = { on3: 0.40, pfn: 0.40 };
// production weight by position: how well Stat+ (the PFN score behind production) predicts NFL AV at each position
// (same backtest, 5/4/3 blend at FV_K: TE .52, WR .50, QB .48, RB .48, EDGE .40, LB .40, DT .37; mean .45), as
// 1 + (r / mean - 1) / 2, halfway to equal. OL, CB and S have PFN lines only from 2024, so they stay at 1
const FV_PROD_POS = { QB: 1.03, RB: 1.03, WR: 1.06, TE: 1.08, EDGE: 0.94, DL: 0.92, LB: 0.94 };
const FV_TEAM = 0.05;           // per SD of last season's SP+ for the player's team
// age on a curve: z = perYear x d + curve x d|d| for d years younger than the pivot, so the outliers move
// most (a producing 18-year-old gains ~.8, a 24-year-old loses ~.9); the young side is capped at capYoung,
// the old at capOld (each x the position's draft-age effect below)
// Backtest (nflverse drafts 2005-18, career AV against the pick's expectation, by draft age): the effect is
// linear on the young side (20: +4.6 AV, 21: +2.5, 22: +1.6) and steeper on the old (23: -1.6, 24: -2.9,
// 25: -6.8); a symmetric curve didn't beat linear in cross-validation. So the curve applies to the old tail
// only, and youth stays linear up to its cap (plus the class and first-year terms below).
// oldScale: the old side at half strength. Joint refit of every FV driver (scripts/cfb_fv_refit.mjs,
// data/cfb_fv_refit.json: the board rebuilt for 2019-22, every class graded, one draft class held out at a time):
// the old-age debit was double-counting time in college with the years-past-three FV debit below, and .5 won in all
// five held-out classes (r with NFL AV within the position +.011, draft slot +.016); the young side stays as it is
const FV_AGE = { pivot: 21.0, perYear: 0.25, curve: 0.06, curveYoung: 0, capYoung: 1.1, capOld: 0.9, oldScale: 0.5 };
// class: development runway (years left before the draft, 5 minus years on campus, centred at 2.5) and a
// first-year bonus for freshmen already playing (150+ snaps or above-average production), scaled by how
// rare young contributors are at the position (below). Young for the class by birthdate (up to a year either way) was a
// double count of the age driver at .1; it read worse held out (age - estimate past the grade t -1.56, 0 of 4 classes;
// retest `cfb_young_for_class`), so it is 0 (Dec 31 2026)
const FV_CLASS = { perYear: 0.06, fr: 0.12, youngForClass: 0 };
// youth rarity: how uncommon first-year contributors are at the position (share of 150+ snap players
// in their first year, against all positions), as sqrt(pooled / position), clamped to [.75, 1.4]. Measured and
// written to data/cfb.json, no longer a multiplier on the young-age and first-year terms: scored on the 2019-22
// harness (cfb_fv_refit.mjs --quick --ship=...,rare=1) it lowered NFL AV r in every universe (all rows .569 -> .567,
// RB .650 -> .646; FV audit, Oct 26 2026)
const FV_RARE = { snaps: 150, lo: 0.75, hi: 1.4 };
// frame by age: weight is projected to 22 along the position's age-weight slope (measured across FBS
// players with birthdates, clamped to 0-8 lb a year), and frame counts more for younger players (x up to
// 1.6, +.2 a year under 21) since a young frame is more of a projection than a finished body
const FV_FRAME_AGE = { to: 22, perYear: 0.2, max: 1.6, slopeMax: 8 };
// health: a season-ending injury costs FV (lost development year, re-injury risk): -1, -2 for an ACL,
// Achilles or other major reconstruction
const FV_HEALTH = { season: -1, major: -2 };
// snap share: this season's snaps over the team's plays on that side of the ball (CFBD, garbage time out,
// so shares run a little high; capped at 1), PFN's own share for backs. Playing time is the coaches' read,
// worth a little on top of production: FV_SNAP.w per SD within the position (60+ snaps), capped. The joint refit
// (scripts/cfb_fv_refit.mjs) cut it to .4 of the old .08 / .12: once production (already volume-weighted) is in,
// playing time adds little (r with NFL AV +.003, draft slot +.004 at .4), and alone it fit best at 0
const FV_SNAP = { w: 0.032, cap: 0.048 };
const FV_QBR = 0.12;
// supporting cast: production partly reflects the talent around a player (Julian Sayin throwing to Jeremiah
// Smith). Cast = talent (On3 grade z; ungraded -1) of the players he works with, by snaps:
//   QB  .7 x his best target (top 3 WRs + top TE) + .3 x his line (top 5 OL)
//   WR/TE  .7 x his QB + .3 x the line;  RB  .7 x the line + .3 x the QB
// z'd within the position, then each run fits production (PFN z) = a + b1 x own talent + b x cast over the
// position's graded 150+ snap players. Talent, not production, measures the cast so a QB's numbers can't
// inflate his receivers' cast score and back. The fitted b is shrunk toward a prior (prior .15 SD of
// production per SD of cast, sd .10) by its standard error, and b x cast comes off his production term
// (FV_W.pfn) so the grade credits what he did beyond his context. October 2026 fit (QBs, n 73): own talent
// 1.02, cast -0.03 (se .10) on the talent measure: once a QB's own grade is known, his cast adds ~nothing,
// so the posterior is small (~.06). Measured by the best target's FV instead (partly circular: the QB's
// production is in it) the cast effect is .20; the prior sits between the two
const FV_CAST = { prior: 0.15, priorSd: 0.10, snaps: 150, min: 25, cap: 0.4,
  spec: { QB: [[['WR', 3, 'max'], ['TE', 1, 'max']], 0.7, [['OL', 5, 'mean']], 0.3], WR: [[['QB', 1, 'max']], 0.7, [['OL', 5, 'mean']], 0.3],
          TE: [[['QB', 1, 'max']], 0.7, [['OL', 5, 'mean']], 0.3], RB: [[['OL', 5, 'mean']], 0.7, [['QB', 1, 'max']], 0.3] } };
let castFit = {};
// actual vs expected (scripts/cfb_oe.mjs): each play's gain against what down, distance, field position, the
// defense and, on throws, the other half of the pass predict, as ridge effects (rushing yards over expected, ANY/A
// a dropback over expected crediting passer and target separately, completion % over expected). The FV term is the
// context correction: (over expected - his raw numbers, both shrunk the same) / SD of over expected at the
// position, so a QB whose targets carried his numbers (Julian Sayin and Jeremiah Smith) gives some back and one
// whose targets let him down gains. Seasons blend 5/4 by plays, like production.
// Weights: FV_W.pfn x the share of the production signal the over-expected version carries x 1/2. Share from the
// backtest (scripts/cfb_oe_backtest.mjs, data/cfb_oe_backtest.json; ESPN play-by-play 2017-26, nflverse drafts
// 2018-23): regress the outcome on raw and over expected together, share = b_oe / (b_raw + b_oe) clamped to 0-1,
// over next season's raw rate, the same for transfers, and NFL weighted AV a season (counted twice):
//   rushing   share .97 (partial r of RYOE beyond raw: NFL +.29, next season +.08, transfers +.02); halved again
//             because PFN's grades already adjust backs for opponents, which is most of a back's context
//   CPOE      share 1 (NFL +.22, next season +.16, transfers +.16)
//   dropback  share .5 (next season +.14, transfers +.22, NFL -.06: drafts still follow raw production)
//   targets   share .38 (transfers +.09, next season +.03, NFL -.13); catch rate over expected never beat raw: none
// The half is credibility: the history has raw box-score production where the board has PFN grades.
const FV_OE = { k: { QB: { drop: 0.1, cmp: 0.2 }, RB: { rush: 0.1 }, WR: { tgt: 0.08 }, TE: { tgt: 0.08 } },
  min: { rush: 30, drop: 60, cmp: 50, tgt: 15 }, cap: 0.2 };
// inverse of a 3x3 matrix (null when singular)
function inv3(m) {
  const [[a, b, c], [d, e, f], [g, h, i]] = m, A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g, det = a * A + b * B + c * C;
  if (Math.abs(det) < 1e-9) return null;
  return [[A, -(b * i - c * h), b * f - c * e], [B, a * i - c * g, -(a * f - c * d)], [C, -(a * h - b * g), a * e - b * d]].map(r => r.map(v => v / det));
}
const ESPN_GROUP = p => ({ DE: 'EDGE', DT: 'DL', NT: 'DL', DL: 'DL', OLB: 'LB', ILB: 'LB', MLB: 'LB', LB: 'LB', CB: 'CB', DB: 'CB', S: 'S', FS: 'S', SS: 'S', QB: 'QB', RB: 'RB', FB: 'RB', WR: 'WR', TE: 'TE', PK: 'K', K: 'K', P: 'P' })[p] || null;
const OFF_G = new Set(['QB', 'RB', 'WR', 'TE', 'OL']);
// draft-age effect by position (nflverse 2010-19, outcome-z per year younger at the same pick:
// WR .21, EDGE .18, OL .14, RB .13, pooled .11, QB .07, CB .02), shrunk halfway to the pooled effect
const FV_AGE_POS = { WR: 1.45, EDGE: 1.3, OL: 1.15, RB: 1.1, QB: 0.8, CB: 0.6 };
// frame: z of height and weight against FBS players at the position, weighted by how much the
// NFL pays for each at that spot (CB/QB height, OL/EDGE/DL mass, RB weight). Capped at ±FV_SIZE_CAP.
// [height, weight, BMI] per SD, for the position. Calibration found no size effect once draft slot is
// held constant, but FV predicts careers before the draft: size moves outcomes largely through draft
// capital and opportunity (small QBs go later and start less), so the unconditional effect is the
// right one. Mass helps backs and linemen, leanness receivers and corners; QBs need height and frame.
const FV_SIZE = { QB: [0.15, 0.1, 0.05], RB: [0, 0.05, 0.1], WR: [0.1, 0.05, -0.05], TE: [0.1, 0.05, 0], OL: [0.1, 0.05, 0.05],
                  EDGE: [0.1, 0.1, 0], DL: [0.05, 0.05, 0.1], LB: [0.05, 0.05, 0], CB: [0.15, 0, -0.05], S: [0.05, 0.05, 0] };
const FV_SIZE_CAP = 0.3;
const FV_SOS = { perSd: 0.1, cap: 0.2 };   // PFN strength of schedule, z within the position
// position-specific efficiency stats from PFN's line, beyond its composite score: [name, weight
// (sign = direction), optional getter for a derived rate]. z within the position (FBS, 60+ snaps),
// regressed by snaps (n / (n + 150)). At QB, RB, WR, TE, EDGE, DT and LB the NFL-outcome fit has replaced them
// (FV_BADGE below): none of the old stats added to production there out of sample, so those lists are empty.
// OL, CB and S had provisional weights (pressure rate and sacks allowed; forced incompletions, catch rate and
// rating allowed; tackle rate) until PFN had two seasons there: against the 2025 and 2026 drafts (draft capital as
// the AV a season each slot returned, holding production fixed) none adds anything, alone or as the composite
// (t -1.3 OL, +0.8 CB, -0.8 S; no out-of-sample gain; scripts/cfb_olsdb_backtest.mjs), so they are empty too
const r1 = x => Math.round(x * 10) / 10;
const nz = v => (typeof v === 'number' && isFinite(v) ? v : null);
const FV_STATS = {
  QB: [], RB: [], WR: [], TE: [], EDGE: [], DL: [], LB: [],
  OL: [], CB: [], S: [],
};
const FV_STAT = { w: 0.15, cap: 0.3 };
// badges that predict NFL careers beyond production (scripts/cfb_badge_backtest.mjs, data/cfb_badge_backtest.json:
// PFN final seasons 2019-22 against NFL AV, each badge's stat as the board measures it, regressed by its own k).
// A badge counts only if its partial r holding production fixed is positive with t >= 2 AND it improves the
// out-of-sample fit (leave one season out). Weight = FV_W.pfn x b_badge / b_prod (standardized, fitted jointly) x 1/2,
// on the badge stat's z at the position. Passed: QB Deep Ball (partial .17, t 2.7) and Accurate (.15, t 2.4), RB
// Pass Catcher (.25, t 4.6, +4.1 pts of out-of-sample R^2), TE Pass Catcher (.17, t 3.1), DT Run Stopper (.11,
// t 2.3), LB Tackler (missed-tackle rate, .19, t 4.6). Nothing at WR or EDGE adds to production, and neither do RB
// rushing efficiency or TE blocking. Negative drivers face the same test: QB Scrambler (partial -.12) misses at
// t -1.95, and with Deep Ball and Accurate in the model its beta halves to -.06, so it gets no weight
// athletic testing: the draft year's NFL combine (nflverse; speed score, vertical, broad, 3-cone, shuttle, each a z against
// invitees at the position group since 2010, then their mean, cfb_teams.mjs fetchCombine), so it switches on in late
// February for the prospects who tested. Backtest (scripts/cfb_source_backtest.mjs, data/cfb_source_backtest.json; PFN
// final seasons 2019-22 against NFL AV a season, holding production and DraftTek's final big board fixed): t 2.74 and
// +0.75 pts of out-of-sample R^2 (548 invitees), and every 2020-23 invitee at all ten groups holding the board fixed:
// t 3.49, +0.43. The boards already see the combine, yet underprice it. Per-group fits are too small to split (DT
// passes alone, TE's is slightly negative), so one pooled weight: FV_W.pfn x (b_ath / b_prod per SD, .255 / .599) x 1/2
// = .085 composite per SD of ath (SD .80), capped. Tested and not added (nothing beyond production and the board):
// All-America selectors, Senior Bowl roster, combine invite itself, the program's recent NFL picks
// Raised 1.6x by the joint refit (scripts/cfb_fv_refit.mjs), which grades last seasons end to end on the scarcity scale:
// .17 per SD, +.004 r with NFL AV and +.004 with draft slot on last seasons (only they have a combine)
// pos: LB x1.5 from the position-by-position refit (FV_HS above)
// Raised again by the wide refit (scripts/cfb_fv_refit.mjs --wide: the 2014-22 classes, 1,038 drafted, one class held
// out at a time): slope and cap both x2.1 (.36 per SD, cap .42; every held-out class picked 2.0-2.2). r with NFL AV
// +.008 and draft slot +.008 on all rows, +.017 on last seasons, 8 of 10 classes; the PFN seasons alone +.007 / +.008
// Cap x1.5 (.42 -> .63) by the Oct 26 2026 driver re-weight (scripts/cfb_fv_refit.mjs --wide --stage=rw, one driver at a
// time, data/cfb_fv_reweight.json): 8 of 10 held-out classes picked 1.5 (2 picked 2); within-position r with NFL AV
// +.002 (t 3.7, 10/10 classes), with draft slot +.002 (t 3.5, 9/10), PFN seasons +.001 / +.002, top 32 a class and the
// 2014-18 -> 2019-23 forward test no worse. The slope stays .36: a top tester's composite keeps rising past the old cap
const FV_ATH = { w: 0.36, cap: 0.63, pos: { LB: 1.5 } };
// the non-blue-chip production discount (.25) by position: LB at .4 of it (position-by-position refit, FV_HS above)
const FV_NONBLUE_POS = { LB: 0.4 };
// QB deep ball at .15 of its old .2: the wide refit (2014-22 classes) gains +.002 r on every universe without it
const FV_BADGE = { w: { QB: { accurate: 0.13, deep: 0.03 }, RB: { catcher: 0.13 }, TE: { catcher: 0.24 }, DL: { runstop: 0.07 }, LB: { tackler: 0.1 } }, cap: 0.3 };
// ARKV parts that predict NFL careers beyond production and the badges (2026-10-16; ARKV's stat parts, scripts/cfb_av.mjs
// xvParts, run through the badge test on PFN final seasons 2019-22 against NFL AV a season, holding production and
// FV_BADGE fixed): LB passer rating allowed (partial .14, t 3.2, +.9 pts of out-of-sample R^2, holding Tackler fixed)
// and EDGE sacks a snap (.11, t 2.5, +.7). Each stat is regressed by its volume (targets, snaps) like a badge, at a
// heavy k: the fit kept rising with k (LB k 50 t 2.9 to k 800 t 3.3; EDGE k 300 t 2.3 to k 4000 t 2.6), so volume at
// a good rate counts. Weight as FV_BADGE: FV_W.pfn x b / b_prod x 1/2 (LB .128 / .322, EDGE .116 / .339). LB rating
// barely repeats year to year (r .03, no badge), yet it tracks NFL careers. Failed: QB completion % beyond Accurate
// (t -1.2), RB yards a carry and elusiveness, WR catch rate, yards a route and EPA a target, TE catch rate, EPA and
// blocking (all |t| < 2, most negative), DT splash rate and sacks (no out-of-sample gain), EDGE pressure rate,
// LB pressures and TFL
const FV_XV = { LB: { cov: [0.08, r => (nz(r.tgt) && nz(r.rtg) != null ? -nz(r.rtg) : null), r => r.tgt, 400, 'coverage (rating allowed)'] },
  EDGE: { sk: [0.07, r => (nz(r.sk) != null && badgeSnaps(r) ? nz(r.sk) / badgeSnaps(r) : null), badgeSnaps, 2000, 'sack rate'] }, cap: 0.2 };
// stat weights scale with how well each stat repeats: its season-to-season correlation for the same player
// (PFN lines 2019 on, both seasons at 150+ snaps' worth of volume), as r / FV_REL.pivot, clamped. Pressure
// rate repeats (r ~.5), sack conversion doesn't (~0), so pressure carries the pass rush. Measured each run.
const FV_REL = { pivot: 0.35, lo: 0.1, hi: 1.5, minVol: 150, minPairs: 40 };
let statRel = {};
function statReliability(pfnAll) {
  const out = {};
  for (const [g, list] of Object.entries(FV_STATS)) {
    const rows = (pfnAll[g] || []).filter(r => volume(r, false, g) >= FV_REL.minVol), by = {};
    for (const r of rows) (by[r.id] ||= {})[r.season] = r;
    out[g] = {};
    for (const [f, , get] of list) {
      const val = r => { const v = get ? get(r) : r[f]; return typeof v === 'number' && isFinite(v) ? v : null; };
      const xs = [], ys = [];
      for (const v of Object.values(by)) for (const sn of Object.keys(v).map(Number)) if (v[sn + 1]) { const a = val(v[sn]), b = val(v[sn + 1]); if (a != null && b != null) { xs.push(a); ys.push(b); } }
      if (xs.length < FV_REL.minPairs) { out[g][f] = null; continue; }
      const n = xs.length, mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
      let sxy = 0, sxx = 0, syy = 0; xs.forEach((x, i) => { sxy += (x - mx) * (ys[i] - my); sxx += (x - mx) ** 2; syy += (ys[i] - my) ** 2; });
      out[g][f] = sxx && syy ? Math.round(sxy / Math.sqrt(sxx * syy) * 100) / 100 : null;
    }
  }
  return out;
}
// play-by-play rates (scripts/cfb_pbp.mjs) that hold up in a split-half test this season (odd vs even games,
// reliability >= FV_PBP.minRel): rushing EPA per carry for backs, explosive catches per target for receivers
// and tight ends. Each: z within the position, regressed by volume, x its reliability.
// Red zone stays out (shown in the report only). Backtest (cfbfastR 2014-20 college play-by-play against
// nflverse 2015-21 drafts, AV per season, controls log pick + production + EPA): red-zone TD rate barely
// repeats (year to year r .08 RB, .11 WR/TE; NFL RBs .10) and adds nothing past slot and production
// (partial r .06 RB n=137, .00 WR/TE n=276); red-zone share repeats (.29-.35) but is a stand-in for workload
// (partial r .00-.02 once production is in). RB role by down: no signal past slot and production either.
const FV_PBP = { w: 0.1, cap: 0.15, minRel: 0.25,
  stats: { RB: [['rEpaCar', a => a.car >= 20 ? a.rEpa / a.car : null, a => a.car / (a.car + 40)]],
    WR: [['xRecTgt', a => a.tgt >= 12 ? a.cExp / a.tgt : null, a => a.tgt / (a.tgt + 24)]],
    TE: [['xRecTgt', a => a.tgt >= 10 ? a.cExp / a.tgt : null, a => a.tgt / (a.tgt + 24)]] } };
// pos: per-position multipliers from the position-by-position refit (scripts/cfb_fv_refit.mjs --pos, data/cfb_fv_refit_pos.json):
// each group's drivers refit within the position, one draft class held out, shrunk toward the pooled weights. Only LB and TE
// beat the pooled weights out of sample: LB r with NFL AV .423 -> .471 (pedigree adds nothing past production there),
// TE .578 -> .587 (pedigree at half). QB, RB, WR, EDGE and DT refits lost to the pooled weights, so they stay pooled
const FV_HS = { w: 0.15, cap: 0.3, pos: { LB: 0, TE: 0.5 } };
// breakout timing: bonus by the college season of the first top-15% year (1st, 2nd, 3rd, 4th+),
// a small debit for a 4th-year+ player with a track record who never got there; bigger for skill spots
// FV_BREAK_W: the wide refit (scripts/cfb_fv_refit.mjs --wide, the 2014-22 classes) took timing out: every held-out
// class picked 0 alone, and off it gains on every universe (r with NFL AV +.005, draft slot +.006, underclassmen
// +.005 / +.006, the PFN seasons alone +.004 / +.005). Production already carries the breakout; breakYear still shows
const FV_BREAKOUT = [0.15, 0.1, 0.03, 0], FV_BREAK_W = 0;
const FV_BREAK_POS = { WR: 1.3, TE: 1.3, RB: 1.3, QB: 0.8, OL: 0.7, CB: 1, S: 1, EDGE: 1, DL: 1, LB: 1 };        // On3 high school grade: recruiting pedigree, z over graded players
const FV_COHORTS = 4;         // classes in the playing population
const FV_POS_STRENGTH = 0.5;  // how much of a position's talent gap vs other positions carries into FV
let posStrength = {}, youthRarity = {};
// The grade's reference population, frozen (FV grades absolute talent, so it can't move with who else
// is on this season's board or how many players the rosters list). The composite was standardized on the live board
// (mean, SD and pool size per position, and the position-strength shift), so a deeper scrape, a strong cohort or a
// thin one moved every grade. data/cfb_norm.json holds those numbers from the first board after the change (the
// 2026-27 board, so today's grades stand); every later board grades on them: one composite, one FV. Delete the file
// after a refit that rescales the composite (new driver weights), and the next run re-freezes on its board.
const NORM_FILE = path.join(ROOT, 'data', 'cfb_norm.json');
const NORM = fs.existsSync(NORM_FILE) ? JSON.parse(fs.readFileSync(NORM_FILE, 'utf8')) : null;
const NORM_LIVE = { FBS: {}, FCS: {} };
// prospect risk: the composite is a noisy read of NFL talent, so grade the expected talent, not the
// observed rank. With a standardized composite c, expected talent is r * c (normal prior and noise),
// and its percentile sets an expected rank: N * (1 - Phi(r * c)). r = 1 would trust the board
// completely; lower r pulls everyone toward the middle of the scale.
// reliability: the out-of-sample correlation of the pre-draft composite with NFL career tier (backtest,
// all FBS, each class predicted from the others), +.05 for On3 and PFN, which it didn't have; OL's .32
// reflects that box scores have no OL production, so OL uses .6 (PFN and On3 grade blocking)
const FV_RELIABILITY = Object.fromEntries(Object.entries(CAL.reliability).map(([g, r]) => [g, g === 'OL' ? 0.6 : Math.round((r + 0.05) * 100) / 100]));
// cumulative players per draft class at or above each grade, all positions, measured on the 2010-19
// drafts (nflverse): 80 = 5+ All-Pro (0.8 a class: Donald, Zack Martin, Wagner, Kuechly, Garrett, Tyreek Hill),
// 75 = 3+, 70 = 2, 65 = All-Pro or 3+ Pro Bowls, 60 = Pro Bowl, 55/50/45 = 6/4/2 seasons as a starter,
// 40 = 48+ games, 35 = 16+, 30 = drafted. Undrafted players aren't in the data, so the 30-55 counts carry an
// allowance for undrafted starters (~10-25%). The top was re-anchored to rarity on 2026-10-16: 80 had been 3+
// All-Pro, ~4 a class, so a four-class board carried two or three 80s; 80 is now generational, as in basketball.
const FV_TIERS = [[80, 1], [75, 4], [70, 6], [65, 19], [60, 34], [55, 55], [50, 80],
                  [45, 115], [40, 160], [35, 230], [30, 320]];
// ---- FCS ---------------------------------------------------------------------------------------
// FCS players are graded in their own world first (every input measured against FCS players at the
// position, PFN's FCS curve for production), then the composite is translated onto the FBS scale and
// graded against the same NFL scarcity tiers. Measured on CFBD box scores 2022-26 (the seasons with every
// FCS game; earlier years only carry FCS games against FBS teams) and nflverse drafts 2015-25:
//   - FCS supplies 4.8% of draft picks, 4.3% of 2+ year starters and 4.2% of Pro Bowlers per class, and
//     its picks match FBS picks at the same slot (career AV +0.4, p .84): the NFL prices them fairly.
//   - the average FCS team is ~9 points a game worse than the average FBS team (SRS over FBS+FCS games,
//     -1.1 to -1.2 FBS SDs); movers' next-season production puts the player-level gap at ~1.2-1.4 SDs.
//   - move-up (on an FBS roster the next season): FCS_UP, refit on the NIL-era cycles (below)
// FCS_TR: the FCS composite in FBS units, off + slope x z above the FCS mean (1 below it: the bottom of the FCS
// is as spread out as it looks). slope: how much of an FCS production SD carries to FBS: movers' next-season production (FCS->FBS movers' slope over FBS stayers', n 229) is .28 (90% CI .03-.55),
// shaded up to .5 because production ranks FCS players as well as FBS players for the draft (logit slope 1.14 vs
// 1.03). off is then set (node scripts/fetch_cfb.mjs --offline --calibrate-fcs) so FCS players hold the FCS draft
// share of the board (FV 30+ 4.8%). The compressed slope leaves few FCS players above 45 (FCS's share of 2+ year
// NFL starters is ~4%, but which FCS players get there is far less predictable), and the top thin, as FCS's share
// of early picks is (4.9% of all picks, 2.9% of rounds 1-3, 1.7% of first-rounders, 2015-25)
const FCS_TR = { off: -0.4, slope: 0.5 };
// the FCS composite: the On3 talent slot becomes level of play (team and conference SRS, z within FCS),
// weighted against production as in the move-up fit (production .40 = .73 logit/SD)
const FCS_W = { team: 0.087, conf: 0.149, hs: 0.08 };
// FBS seasons in an FCS player's history count on the FCS curve at z + shift (FBS-to-FCS movers' next
// season, n 51: +0.37; the symmetric division gap: ~+1.2)
const FCS_HIST = { shift: 0.8 };
// move-up odds (FBS%): P(on an FBS roster next season), a logit refit by scripts/cfb_fcs_up_fit.py on the NIL-era
// cycles 2023->24, 2024->25 and 2025->26 (ESPN rosters and season stat lines, 11,889 FCS player-seasons in a
// board-like pool, 1,193 moved up; data/cfb_fcs_up_fit.json). Production .65 per SD (ESPN's stat line as the proxy
// for PFN's score), team strength .19, year in school against a 3rd-year (1st -.25, 2nd +.27, 4th -.07, 5th+ -1.76:
// the old linear youth term had freshmen likeliest, when they move up less than anyone but 5th-years, and 5th-years,
// with the COVID year gone, moved up 2.7% in 2025->26 against 15% for 4th-years, and production lifts them less,
// prod5th), position (tight ends +.46 and defensive backs +.45 against the front seven) and the latest cycle's
// intercept (the rate climbed from 7% to 11.6%).
// Out of time on 2025->26: log loss .325 vs .338 before (base .362), Brier .0957 vs .0980, AUC .731 vs .701.
// ESPN's class stops at Sr, so a 5th-year is told by his first season on a D1 roster (data/cfb_fcs_fifth.json, from the
// fit script); a senior it can't place gets the 4th/5th blend (srPooled). Conference strength and recruiting (from
// the 2022-26 CFBD fit) aren't in the ESPN data: they keep their old weights, centred on the FCS mean so they only
// reorder. OL has no stat line there: pooled slope, no offset. FBS% is capped at 1 - Draft% (writeAll)
let FCS_GAP = 9;     // points a game, set each run from the SRS
const FCS_UP = { c: -2.166, prod: 0.651, prod5th: -0.082, team: 0.19, conf: 0.271, hs: 0.145, flag: 0.35,
  cls: { 1: -0.252, 2: 0.267, 3: 0, 4: -0.074, 5: -1.758, srPooled: -0.665 },
  pos: { QB: 0.213, RB: 0.07, WR: 0.18, TE: 0.457, LB: 0.15, CB: 0.454, S: 0.454 } };
const FCS_FIFTH = (() => { try { const d = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_fcs_fifth.json'), 'utf8')); return d.season === SEASON ? new Set(d.fifth) : null; } catch { return null; } })();
const STARTERS = { QB: 1, RB: 1, WR: 3, TE: 1, OL: 5, EDGE: 2, DL: 2, LB: 2, CB: 3, S: 2 };
const STARTER_TOTAL = Object.values(STARTERS).reduce((a, b) => a + b, 0);

// ---- helpers ---------------------------------------------------------------------------------
const sleep = ms => new Promise(r => setTimeout(r, ms));
const cachePath = name => path.join(CACHE, name);
const readCache = name => JSON.parse(fs.readFileSync(cachePath(name), 'utf8'));
const writeCache = (name, v) => fs.writeFileSync(cachePath(name), JSON.stringify(v));
const hasCache = name => fs.existsSync(cachePath(name));

async function get(url, as = 'text') {
  for (let i = 0; ; i++) {
    try {
      const r = await fetch(url, { headers: { 'user-agent': UA } });
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return as === 'json' ? await r.json() : await r.text();
    } catch (e) {
      if (i >= 3) throw e;
      await sleep(2000 * 2 ** i);
    }
  }
}

// a player's (or school's) name key without spaces, shared by every sport (scripts/names.mjs): accents, case,
// punctuation, suffixes and the aliases in data/name_aliases.json folded
export function norm(s) {
  return compact(s);
}

// scan a JSON value that starts at s[i] and return its end index
function jsonEnd(s, i) {
  let depth = 0, inStr = false;
  for (let j = i; j < s.length; j++) {
    const c = s[j];
    if (inStr) { if (c === '\\') j++; else if (c === '"') inStr = false; continue; }
    if (c === '"') inStr = true;
    else if (c === '{' || c === '[') depth++;
    else if (c === '}' || c === ']') { if (--depth === 0) return j + 1; }
  }
  throw new Error('unterminated JSON');
}

// ---- PFN -------------------------------------------------------------------------------------
async function fetchPfn() {
  const out = {};
  for (const p of POS) {
    const html = await get(`https://www.profootballnetwork.com/cfb-hq/impact-rankings/${p.pfn}`);
    const chunks = [...html.matchAll(/self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)/g)]
      .map(m => JSON.parse(m[1]));
    const s = chunks.find(c => c.includes('"packed":'));
    if (!s) throw new Error(`PFN ${p.pfn}: no packed data (page layout changed?)`);
    const i = s.indexOf('"packed":') + 9;
    const packed = JSON.parse(s.slice(i, jsonEnd(s, i)));
    out[p.g] = packed.rows.map(r => Object.fromEntries(packed.cols.map((c, k) => [c, r[k]])));
    console.log(`PFN ${p.label.padEnd(5)} ${out[p.g].length} player-seasons`);
  }
  return out;
}

// PFN industry consensus big board for the next draft: one record per prospect with the average rank
// and each analyst's rank, in the page's RSC payload
async function fetchConsensus() {
  const html = await get('https://www.profootballnetwork.com/nfl-draft-hq/industry-consensus-big-board');
  const s = [...html.matchAll(/self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)/g)].map(m => JSON.parse(m[1])).join('');
  const out = {};
  for (const m of s.matchAll(/\{"id":"/g)) {
    try { const d = JSON.parse(s.slice(m.index, jsonEnd(s, m.index))); d.avgRank ??= d.avg; d.analystRanks ??= d.ranks; if (d.avgRank != null && d.name) out[d.id] = d; } catch {}   // the page renamed avgRank / analystRanks to avg / ranks (Nov 2026)
  }
  const list = Object.values(out).sort((a, b) => a.rank - b.rank);
  if (list.length < 50) throw new Error(`consensus board: only ${list.length} prospects (page layout changed?)`);
  const rows = list.map(d => ({ rank: d.rank, name: d.name, pos: d.position, school: d.school, avg: d.avgRank, pfnAvg: d.avgRank, ranks: { ...(d.analystRanks || {}) } }));
  // Tankathon's NFL big board (~570 prospects) as an eighth board: folded into each average, and prospects
  // only it ranks join with one board (their consensus weight scales with the boards that rank them)
  // and PFF's big board (top 75, with each player's PFF grade this season, free on the board) as a ninth,
  // and Mel Kiper's ESPN big board (top 25 in season) as a tenth
  for (const [key, fetcher] of [['tankathon', fetchTankathon], ['pff', fetchPffBoard], ['kiper', fetchKiper]]) try {
    const tk = await fetcher(), byName = {};
    for (const r of rows) (byName[norm(r.name)] ||= []).push(r);
    for (const t of tk) {
      const c = byName[norm(t.name)] || [], r = c.length > 1 ? c.find(x => norm(x.school) === norm(t.school)) || c[0] : c[0];
      if (r) { const n = Object.keys(r.ranks).length || 1; r.avg = (r.avg * n + t.rank) / (n + 1); r.ranks[key] = t.rank; if (t.grade != null) r.pffGrade = t.grade; }
      else rows.push({ name: t.name, pos: t.pos, school: t.school, avg: t.rank, ranks: { [key]: t.rank }, ...(t.grade != null ? { pffGrade: t.grade } : {}) });
    }
    console.log(`consensus: + ${tk.length} ${key}`);
  } catch (e) { console.log(`${key}: ${e.message.slice(0, 100)}`); }
  // order by the median board, not the mean: one board that is behind (or never ranked him) can't drag him down.
  // A board that leaves a prospect off counts at its depth + 10, PFN's own convention. Held-out-board test
  // (scripts/cfb_consensus_median.py, data/cfb_consensus_median.json): the median of the other boards predicts each
  // board better than the mean (Spearman .724 vs .707, ahead in 96% of bootstrap draws) and tracks this season's
  // play a little more. The median only reorders PFN's prospects: they keep the mean's values in the new order
  // (quantile-matched), so consFV's rank-to-grade calibration is unchanged
  const keys = [...new Set(rows.flatMap(r => Object.keys(r.ranks)))];
  const depth = Object.fromEntries(keys.map(k => [k, Math.max(...rows.map(r => r.ranks[k] ?? 0))]));
  const med = xs => { const a = [...xs].sort((x, y) => x - y), m = a.length >> 1; return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2; };
  const listed = rows.filter(r => r.pfnAvg != null);
  // Kiper's 25 only says a prospect it leaves off ranks below 25: there he counts at depth + 10 or the median of
  // the other boards, whichever is later, so the cut can push him down, never up (the backtested boards, Yahoo's
  // 31 included, keep PFN's depth + 10)
  const CENSORED = new Set(['kiper']);
  for (const r of listed) {
    const full = keys.filter(k => !CENSORED.has(k) || r.ranks[k] != null).map(k => r.ranks[k] ?? depth[k] + 10), m0 = med(full);
    r.med = med([...full, ...keys.filter(k => CENSORED.has(k) && r.ranks[k] == null).map(k => Math.max(depth[k] + 10, m0))]);
  }
  const vals = listed.map(r => r.avg).sort((a, b) => a - b);
  [...listed].sort((a, b) => a.med - b.med || a.avg - b.avg).forEach((r, i) => { r.meanAvg = Math.round(r.avg * 10) / 10; r.avg = vals[i]; });
  rows.sort((a, b) => a.avg - b.avg).forEach((r, i) => { r.rank = i + 1; r.avg = Math.round(r.avg * 10) / 10; });
  return rows;
}
// PFF keeps each update as a new version of the draft's board (version=1 is the spring board, 75 players; the fall
// updates come as 2, 3, ..., with gaps: the 2023 draft's ran 1, 3, 5-9, 11): read them all and keep the latest dated
async function fetchPffBoard() {
  let d = null;
  for (let v = 1; v <= 16; v++) {
    let x; try { x = JSON.parse(await get(`https://www.pff.com/api/college/big_board?season=${SEASON + 1}&version=${v}`)); } catch { continue; }
    if ((x.players || []).length && x.last_updated_at && !(d && d.last_updated_at > x.last_updated_at)) d = x;
  }
  const out = (d?.players || []).filter(p => p.pff_rank).map(p => ({ rank: p.pff_rank, name: p.name, pos: p.position, school: p.college || p.team?.city,
    grade: p.grade_1?.value || null }));
  if (out.length < 30) throw new Error(`only ${out.length} prospects`);
  return out;
}
// Mel Kiper's ESPN big board: the free story is updated in place through the cycle (top 25 in season, 150 by
// April), so this URL is the next draft's board. Bump the id when ESPN starts a new story for the next class.
// Equal weight with the other boards: ESPN overwrites the story, so his fall boards can't be scored. His
// final 2026 board, the one version still up, tracked the real draft better than DraftTek's (Spearman with
// ln pick .824 vs .796, top 150 + DraftTek's top 150, 88% of bootstraps; one draft, so no extra weight)
const KIPER_URL = 'https://www.espn.com/nfl/draft2027/story/_/id/50182998/2027-nfl-draft-rankings-kiper-big-board-top-prospects';
async function fetchKiper() {
  // ESPN's news API carries the story HTML; GitHub's runners get a page without it (0 prospects on Oct 15)
  const id = KIPER_URL.match(/\/id\/(\d+)/)[1];
  let page = '';
  try { page = (JSON.parse(await get(`https://content.core.api.espn.com/v1/sports/news/${id}`)).headlines || [])[0]?.story || ''; } catch {}
  if (!/<h2[^>]*>\s*1\./.test(page)) page = await get(KIPER_URL);
  const out = [], txt = x => x.replace(/<[^>]+>/g, '').replace(/&#39;|&rsquo;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
  const add = (rank, name, pos, school) => out.some(o => o.rank === rank) || out.push({ rank, name, pos, school });
  for (const m of page.matchAll(/<h2[^>]*>\s*(\d+)\.(.*?)<\/h2>/gs)) { const [n, pos, ...sc] = txt(m[2]).split(','); add(+m[1], n.trim(), pos?.trim(), sc.join(',').trim()); }
  // ranks past 25 (the deeper spring boards) sit in one list under a "Ranking Nos." heading
  const i = page.indexOf('Ranking Nos.');
  if (i >= 0) for (const m of page.slice(i, page.indexOf('<h2', i + 10)).matchAll(/(\d+)\. <a [^>]*>([^<]+)<\/a>,\s*([^,<]+),\s*([^<]+)/g)) add(+m[1], txt(m[2]), m[3].trim(), txt(m[4]));
  out.sort((a, b) => a.rank - b.rank);
  if (out.length < 20) throw new Error(`only ${out.length} prospects`);
  return out;
}
async function fetchTankathon() {
  const page = await get('https://www.tankathon.com/nfl/big_board');
  // the page repeats prospects in its other views (by school, by position): only the big board's own list
  const i = page.indexOf('id="big-board"'), j = page.indexOf('class="mock-rows"', page.indexOf('class="mock-rows"', i) + 20);
  const html = i >= 0 ? page.slice(i, j > i ? j : undefined) : page;
  const out = [], seen = new Set();
  for (const m of html.matchAll(/class="mock-row-name">([^<]+)<\/div><div class="mock-row-school-position">([^|<]+)\|\s*([^<]+?)\s*<\/div>/g))
    if (!seen.has(m[1].trim()) && seen.add(m[1].trim())) out.push({ rank: out.length + 1, name: m[1].trim().replace(/&#39;/g, "'").replace(/&amp;/g, '&'), pos: m[2].trim(), school: m[3].trim().replace(/&amp;/g, '&') });
  if (out.length < 100) throw new Error(`only ${out.length} prospects`);
  return out;
}

// ---- ON3 -------------------------------------------------------------------------------------
async function loadPlaywright() {
  for (const spec of ['playwright', '/opt/node22/lib/node_modules/playwright/index.mjs']) {
    try { return await import(spec); } catch {}
  }
  throw new Error('ON3 needs playwright: npm i -D playwright && npx playwright install chromium');
}

async function fetchOn3() {
  const { chromium } = await loadPlaywright();
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch(proxy ? { proxy: { server: proxy } } : {});
  const ctx = await browser.newContext({ userAgent: UA, ignoreHTTPSErrors: !!proxy });
  const page = await ctx.newPage();
  // skip images, fonts, ads: only the server-rendered __NEXT_DATA__ is needed
  await page.route(/\.(png|jpe?g|svg|gif|webp|woff2?|css)(\?|$)|doubleclick|amazon-adsystem|googletag|ketch|confiant|recurly/,
    r => r.abort());
  const nextData = async url => {
    for (let i = 0; ; i++) {
      try {
        await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 });
        const t = await page.evaluate(() => document.getElementById('__NEXT_DATA__')?.textContent);
        if (!t) throw new Error('no __NEXT_DATA__ (blocked?)');
        return JSON.parse(t).props.pageProps;
      } catch (e) {
        if (i >= 3) throw e;
        console.log(`  retry ${url}: ${e.message.slice(0, 80)}`);
        await sleep(3000 * 2 ** i);
      }
    }
  };
  const rows = [];
  for (const pos of ON3_POS) {
    for (let pg = 1, pages = 1; pg <= pages; pg++) {
      const url = `https://www.on3.com/college/rankings/player/football/${SEASON}/?position=${pos.toLowerCase()}${pg > 1 ? `&page=${pg}` : ''}`;
      const { playerRankings: pr } = await nextData(url);
      pages = pr.pagination.pageCount;
      for (const it of pr.list) {
        const p = it.person;
        rows.push({
          name: p.name, slug: p.slug, pos: it.positionAbbreviation || p.positionAbbreviation,
          grade: p.rating?.rating ?? it.ratings?.find(r => r.type === 'On3')?.rating ?? null,
          posRank: it.positionRank, overallRank: it.overallRank, stars: p.rating?.stars,
          classYear: p.classYear, classRank: p.classRank, ht: p.formattedHeight, wt: p.weight,
          team: it.collegeTeam?.fullName || null, teamSlug: it.collegeTeam?.slug || p.status?.committedOrganizationSlug,
          teamLogo: it.collegeTeam?.assetUrl || null, color: it.collegeTeam?.primaryColor || null,
          hsGrade: it.highSchoolRating?.rating ?? null, hsStars: it.highSchoolRating?.stars ?? null,
          hsRank: it.highSchoolRating?.nationalRank ?? null,
          transfer: !!p.status?.isTransfer, headshot: p.defaultAssetUrl || null, nil: it.nilValue ?? null,
        });
      }
      console.log(`ON3 ${pos.padEnd(4)} page ${pg}/${pages}`);
    }
  }
  await browser.close();
  return rows;
}

// ---- ESPN ------------------------------------------------------------------------------------
const ESPN_EXTRA = ['292'];   // UT Rio Grande Valley
async function fetchEspn(teamNames) {
  const all = (await get('https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams?limit=1000', 'json'))
    .sports[0].leagues[0].teams.map(t => t.team);
  const teams = {};
  for (const t of all) {
    teams[t.id] = { id: t.id, name: t.location, full: t.displayName, abbr: t.abbreviation, color: t.color,
                    logo: t.logos?.[0]?.href || `https://a.espncdn.com/i/teamlogos/ncaa/500/${t.id}.png` };
  }
  // programs ESPN marks inactive drop out of the list above but keep their team page, roster and logo (UTRGV, first season 2025)
  for (const id of ESPN_EXTRA) {
    if (teams[id]) continue;
    try {
      const t = (await get(`https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams/${id}`, 'json')).team;
      teams[id] = { id: t.id, name: t.location, full: t.displayName, abbr: t.abbreviation, color: t.color,
                    logo: t.logos?.[0]?.href || `https://a.espncdn.com/i/teamlogos/ncaa/500/${t.id}.png` };
    } catch (e) { console.log(`ESPN team ${id}: ${e.message}`); }
  }
  const want = new Set(teamNames.map(n => teamIndex(teams).resolve(n)).filter(Boolean));
  const rosters = await fetchRosters(want, teams);
  console.log(`ESPN ${Object.keys(rosters).length} rosters`);
  return { teams, rosters };
}
async function fetchRosters(want, teams) {
  const rosters = {};
  for (const id of want) {
    try {
      const d = await get(`https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams/${id}/roster?limit=200`, 'json');
      const hc = d.coach?.[0];
      if (hc && teams[id]) teams[id].coach = `${hc.firstName} ${hc.lastName}`.trim();
      rosters[id] = d.athletes.flatMap(g => g.items).map(a => ({
        id: a.id, name: a.fullName, pos: a.position?.abbreviation, ht: a.displayHeight, wt: a.weight >= 120 && a.weight <= 450 ? a.weight : null,   // ESPN has listed 5 lb (Mikel Udengwu)
        cls: a.experience?.abbreviation, years: a.experience?.years, dob: a.dateOfBirth || null,
        headshot: a.headshot?.href || null, home: a.birthPlace ? [a.birthPlace.city || null, a.birthPlace.state || null, a.birthPlace.country || null] : null,
      }));
    } catch (e) { console.log(`ESPN roster ${id}: ${e.message}`); }
    await sleep(150);
  }
  return rosters;
}

// school names differ between sources; resolve everything to an ESPN team id
const TEAM_ALIAS = {
  'miami(fl)': 'Miami', mississippi: 'Ole Miss', northcarolinastate: 'NC State', connecticut: 'UConn',
  louisianamonroe: 'UL Monroe', usf: 'South Florida', appalachianstate: 'App State',
  floridainternational: 'Florida International', hawaii: "Hawai'i", sanjosestate: 'San José State',
  fiugoldenpanthers: 'Florida International', connecticuthuskies: 'UConn', usfbulls: 'South Florida',
  appalachianstatemountaineers: 'App State', samhoustonstatebearkats: 'Sam Houston', delawarefightinbluehens: 'Delaware',
  samhoustonstate: 'Sam Houston',   // PFN's name from Nov 18 2026: unresolved, the roster split in two and the team left the team table
  // FCS (PFN's names)
  uni: 'Northern Iowa', stthomasmn: 'St. Thomas', gramblingstate: 'Grambling', southeasternlouisiana: 'SE Louisiana',
  etsu: 'East Tennessee State', sfa: 'Stephen F. Austin', uiw: 'Incarnate Word', liu: 'Long Island University',
  penn: 'Pennsylvania', centralconnecticutstate: 'Central Connecticut',
};
function teamIndex(teams) {
  const byLoc = {}, byFull = {};
  for (const t of Object.values(teams)) {
    (byLoc[norm(t.name)] ||= []).push(t);
    byFull[norm(t.full)] = t;
  }
  return {
    resolve(name) {
      if (!name) return null;
      const n = norm(name), raw = name.toLowerCase().replace(/\s+/g, '');
      const alias = TEAM_ALIAS[raw] || TEAM_ALIAS[n];
      if (alias) return byLoc[norm(alias)]?.[0]?.id ?? null;
      if (byFull[n]) return byFull[n].id;
      // pick the FBS-looking team when a location is shared (lowest id = oldest program entry)
      const hits = byLoc[n];
      return hits?.length ? hits.sort((a, b) => a.id - b.id)[0].id : null;
    },
  };
}

// sample size in snaps. PFN's current season carries snapsQ (or snaps); past seasons only carry
// games for the skill positions and the secondary (see SNAPS_PER_GAME). strict: snaps or nothing.
function volume(r, strict = false, g = null) {
  const n = v => (typeof v === 'number' && isFinite(v) ? v : null);
  // PFN's FCS interior-line board carries the score only: a nominal 150 snaps (regressed about halfway)
  if (r.division === 'FCS' && n(r.snapsQ) == null && n(r.snaps) == null && n(r.gp) == null && n(r.gamesQ) == null) return 150;
  const sn = n(r.snapsQ) ?? n(r.snaps);
  if (strict || sn != null) return sn ?? null;
  return (n(r.gp) ?? n(r.gamesQ) ?? 0) * (SNAPS_PER_GAME[g] ?? 55);
}
// past seasons carry games, not snaps, at the skill spots and in the secondary: a typical starter's
// snaps per game there, so a past season doesn't outweigh this one by the wrong units
const SNAPS_PER_GAME = { QB: 65, RB: 30, WR: 40, TE: 40, CB: 55, S: 55, OL: 65, EDGE: 50, DL: 45, LB: 55 };

// ---- model -----------------------------------------------------------------------------------
// standard normal CDF (Abramowitz-Stegun 7.1.26)
function phi(z) {
  const t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2);
  const e = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z / 2);
  return z >= 0 ? (1 + e) / 2 : (1 - e) / 2;
}

// Acklam's inverse normal CDF
function probit(p) {
  p = Math.min(Math.max(p, 1e-4), 1 - 1e-4);
  const a = [-39.6968302866538, 220.946098424521, -275.928510446969, 138.357751867269, -30.6647980661472, 2.50662827745924];
  const b = [-54.4760987982241, 161.585836858041, -155.698979859887, 66.8013118877197, -13.2806815528857];
  const c = [-0.00778489400243029, -0.322396458041136, -2.40075827716184, -2.54973253934373, 4.37466414146497, 2.93816398269878];
  const d = [0.00778469570904146, 0.32246712907004, 2.445134137143, 3.75440866190742];
  const lo = 0.02425;
  if (p < lo) { const q = Math.sqrt(-2 * Math.log(p)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1); }
  if (p > 1 - lo) { const q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1); }
  const q = p - 0.5, r = q * q;
  return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1);
}

const CLASS_NAMES = ['Fr', 'So', 'Jr', 'Sr', 'Gr'];
// eligibility class for fall SEASON from the high school class year and the redshirt flag
function classFrom(classYear, redshirt) {
  const years = SEASON + 1 - classYear;               // seasons on campus, this one included
  const elig = Math.max(1, years - (redshirt ? 1 : 0));
  return { years, elig, label: (redshirt ? 'RS-' : '') + CLASS_NAMES[Math.min(elig, 5) - 1] };
}

function ageOn(dob, when) {   // decimal age, two places (17.43)
  return Math.round(((when - new Date(dob)) / (365.2425 * 864e5)) * 100) / 100;
}

// FV from an expected rank, per position, against measured outcome counts: CAL.tiers[g] holds the mean
// number of players per draft class at or above each grade at that position (drafts 2012-18: QBs ~2.9
// Pro Bowlers a class, OL ~6.4, TEs ~1.7). A rank between two anchors interpolates on a log scale; the
// bottom anchor (20) is the whole graded pool at the position per class.
// The measured counts are noisy at the top (one Pro Bowl more or less in seven drafts moves a tier), so
// each position's curve is smoothed: log-linear in FV over 30-55, where every position has plenty of
// players; above 55 it falls at the pooled rate of all positions (FV_TOP_SLOPE to 60, FV_PEAK_SLOPE over
// 60-80, both measured on the pooled counts), and then is scaled by positional value: an elite RB or LB is worth less on the
// NFL draft board than an equally rare QB, EDGE or tackle (APY and draft-slot value by position).
const FV_POS_VALUE = { QB: 1, OL: 1, EDGE: 1, WR: 1, CB: 1, DL: 0.7, TE: 0.75, S: 0.75, LB: 0.7, RB: 0.7 };
// the 35-50 tiers are games-played thresholds, which undercount QBs: one plays, so a starter-quality
// backup can sit for years. QB counts there x1.6, easing back to the measured curve by 55.
const FV_QB_MID = 1.6;
// FV points off a year past three in college (see p.yearsFV in build())
const FV_YEARS_W = 0.5;
// scouting consensus: PFN's industry consensus big board (the average of seven analyst boards: PFN,
// CBS, ESPN, James Foster, NBC, The Athletic, Yahoo). In the backtest (2015-19 drafts, players on a
// pre-draft board) consensus rank alone explained 34% of NFL outcome (R .52) against 4% for box-score
// production and recruiting, so it is blended into FV rather than added to the composite: the rank
// maps onto the FV scale by the measured per-class counts (rank 27 -> 60, 126 -> 45: 80 - 8.7 ln(rank / 2.7);
// above 60 the steeper FV_PEAK_SLOPE: rank 10 -> 66, 5 -> 70, 2 -> 75, 1 -> 79), weighted CONS_W at full coverage,
// less when fewer analysts rank him.
// CONS_W from the in-season board backtest (scripts/cfb_consensus_backtest.py, data/cfb_consensus_backtest.json: PFF's
// Nov 2021 and May 2022 boards against NFL AV, the only in-season boards with history): the board takes .50-.64 of
// the best blend against production alone (cross-fit), ~.37-.44 against a model as strong as today's (validity
// .45-.50 among board prospects), i.e. CONS_W ~.46-.54; .35 gave it .27. Boards stay equally weighted: no other
// source has history to score, and PFN's page gives no board dates
// PFN's seven analyst boards + Tankathon's and PFF's big boards; Kiper's top 25 (fetchKiper) is a tenth that
// ranks only the top, so full coverage stays 9 boards and a prospect it leaves off isn't diluted for it
const CONS_W = 0.5, CONS_BOARDS = 9;
const RISER = { gap: 6, unranked: 55 };
// xNIL program budgets (football, per season) and the fitted split (see the xNIL block in build()). A school with a reported
// roster budget (data/nil_budgets.json: The Athletic's estimates for the 68 power-conference programs, the midpoint) pays that;
// the rest pay the level budget tilted by roster talent. k (how steeply pay falls down a roster) was 1.1 on On3's valuations
// alone; 1.375 fits the College Sports Commission's pay percentiles by position and the reported deals better and ranks
// On3's valued players better (r .66 -> .70, log RMSE unchanged), Nov 27 2026
// FCS programs: no revenue sharing at almost every FCS school, so NIL is collective and booster money only,
// ~$0.4M a program (an assumption, scaled like the FBS budgets by level: x e^(.3 z) on the FCS team SRS)
const XNIL = { p4: 20e6, g5: 3e6, fcs: 0.4e6, fcsMove: 0.4, tilt: 0.3, k: 1.25, bench: 0.05,
  spec: 0.2, specFv: 0.1, specBench: 0.01,     // kickers and punters: a graded one is paid spec x e^(specFv (FV - 37)) of the team's median listed player
  deal: 0.5,                                    // weight of a reported deal against the model's number (geometric)
  // position pay against the College Sports Commission's percentiles (log; Noah, Nov 27 2026): On3 prices running backs,
  // receivers, tight ends and the defensive line above what schools report paying. Each is moved to the other positions'
  // level against the report, the defensive line scored with linebackers (schools list edge players as either), team
  // totals held; solved on the power conferences (scripts/research/nil_nov27/pos2.py), refit when the yearly report is out
  pos: { RB: -0.55, WR: -0.26, TE: -0.31, DL: -0.41, EDGE: -0.41 } };
const posPay = g => XNIL.pos[g] ?? 0;
// reported deals (data/nil_deals.json, one row a report): the latest for a player on his team. A deal for this season
// moves his yNIL, one reported in the last year moves his xNIL and the fit's target for him, each XNIL.deal of the way
const NIL_DEALS = (() => { try { const out = new Map();
  for (const d of JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'nil_deals.json'), 'utf8')).deals.slice().sort((a, b) => (a.date < b.date ? -1 : 1)))
    if (d.sport === 'cfb' && d.amount > 0) out.set(`${compact(d.player)}|${d.team}`, d);
  return out; } catch { return new Map(); } })();
const dealOf = p => NIL_DEALS.get(`${compact(p.name)}|${p.team}`) || null;
const dealNow = (p, asof = new Date()) => { const d = dealOf(p); return d && d.season >= SEASON && (new Date(asof) - new Date(d.date)) / 864e5 <= 365 ? d : null; };
// a program's budget pays its whole roster. Players the board no longer lists (carried rows) and ESPN backups get their
// yNIL in writeAll (benchNil); the listed players split what that left on the last written board: 1 - the unlisted
// players' share of the team's yNIL there, by division and team
const NIL_BENCH = (() => {
  const A = readCfbAll(ROOT), tot = {}, bench = {};
  if (!A?.rows || A.asof < `${SEASON}-08-01`) return {};
  const c = Object.fromEntries(A.cols.map((k, i) => [k, i]));
  for (const r of A.rows) { const y = r[c.ynil]; if (!(y > 0)) continue; const k = `${r[c.div]}|${r[c.team]}`;
    tot[k] = (tot[k] || 0) + y; if (r[c.carried] || r[c.src] === 'espn' || r[c.pos] === 'K' || r[c.pos] === 'P') bench[k] = (bench[k] || 0) + y; }
  return Object.fromEntries(Object.keys(bench).map(k => [k, Math.min(0.6, bench[k] / tot[k])]));
})();
// a list from an earlier season is carried forward at the market's yearly growth until the new one is in
const NIL_BUDGET = (() => { try { const d = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'nil_budgets.json'), 'utf8')).cfb, yrs = SEASON - d.season;
  if (yrs < 0 || yrs > 3) return {};
  const f = (d.growth ?? 1) ** yrs; return Object.fromEntries(Object.entries(d.teams).map(([t, [lo, hi]]) => [t, [lo * f, hi * f]])); } catch { return {}; } })();
// FCS NIL discount at equal FV: FCS median xNIL / FBS median xNIL per 5-point FV tier (both with 3+ players),
// overall = geometric mean of the tier ratios weighted by FCS players in the tier
const nilDiscount = (fcs, fbs) => {
  const tiers = {}; let lw = 0, n = 0;
  for (const [t, c] of Object.entries(fcs || {})) {
    const b = fbs?.[t]; if (!b?.p50 || !c.p50) continue;
    const r = c.p50 / b.p50; tiers[t] = Math.round(r * 1000) / 1000; lw += c.n * Math.log(r); n += c.n;
  }
  return { tiers, all: n ? Math.round(Math.exp(lw / n) * 1000) / 1000 : null, n };
};
let nilFit = {}, nilMarket = null;      // nilMarket: the FBS price curves, reused to price FCS players
const FV_TOP_SLOPE = -0.115, FV_PEAK_SLOPE = -0.173;
const consFV = avg => { const r = Math.max(1, avg); return Math.max(30, Math.min(80, r >= 27 ? 80 - 8.7 * Math.log(r / 2.7) : 60 - Math.log(r / 27) / -FV_PEAK_SLOPE)); };
// FV_PEAK_SLOPE: the top of the scale is set by rarity (2026-10-16; 80 = 5+ All-Pro, 75 = 3+, 70 = 2, 65 = All-Pro or
// 3+ Pro Bowls, 60 = Pro Bowl). Pooled counts a class (drafts 2012-18) 34.9, 19.4, 5.7, 3.4, 0.86 at 60, 65, 70, 75, 80
// fall -0.173 log points per FV point (fit through 60; the old ladder, 80 = 3+ All-Pro, fell -0.115, FV_TOP_SLOPE, which
// still runs 55-60). The smoothed scale grades 0.85 a class at 80 (was 2.7), 2.1 at 75+, 4.9 at 70+, 12 at 65+
// QB's top tiers never run below the measured NFL counts (data/cfb_calibration.json tiers, 2012-18 drafts): the smoothed
// curve (log-linear through 30-55, then FV_TOP_SLOPE) put 1.37 QBs a class at 60+ where 2.86 a class made a Pro Bowl,
// and .77 at 65+ against 1.43, so the board held no 60+ QB while boards rank three QBs in the top 32 (a normal class).
// (65 = All-Pro or 3+ Pro Bowls keeps the Pro Bowl route: a QB All-Pro is one a year, so All-Pro alone would starve QBs)
// RB and LB joined Nov 1 2026 (FV reachability audit): their 45-55 tiers are starter-season counts, which short RB/LB
// careers keep low, so the smoothed top ran far under the measured Pro Bowl / All-Pro counts (RB 60+ 1.2 a class vs
// 3.7 measured, 65+ .5 vs 2.0; LB 60+ 2.6 vs 4.1, 75+ .2 vs .7) and RB grades topped out ~66. Scored on the 2020-23
// drafts (the counts come from 2012-18, so out of sample): MSE vs NFL outcome lower in 4/4 classes (t 5.4), top 32 a
// class 223.2 -> 220.1; flooring every position fails (EDGE top 10 over-graded), as do RB/LB location shifts (class-out)
// Other positions' smoothed tops sit within ~30% of their counts, or below them on purpose (FV_POS_VALUE)
const FV_TIER_FLOOR = new Set(['QB', 'RB', 'LB']);
const TIERS = Object.fromEntries(Object.entries(CAL.tiers).map(([g, a]) => {
  const pts = a.filter(([f, n]) => f >= 30 && f <= 55 && n > 0).map(([f, n]) => [f, Math.log(n)]);
  const mx = pts.reduce((s, p) => s + p[0], 0) / pts.length, my = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  const b = pts.reduce((s, p) => s + (p[0] - mx) * (p[1] - my), 0) / pts.reduce((s, p) => s + (p[0] - mx) ** 2, 0);
  const at = f => f <= 55 ? Math.exp(my + b * (f - mx)) : Math.exp(my + b * (55 - mx) + FV_TOP_SLOPE * (Math.min(f, 60) - 55) + FV_PEAK_SLOPE * Math.max(0, f - 60));
  const pv = f => (1 - (1 - (FV_POS_VALUE[g] ?? 1)) * Math.min(1, Math.max(0, (f - 50) / 10)))
    * (g === 'QB' ? 1 + (FV_QB_MID - 1) * Math.min(1, Math.max(0, (55 - f) / 10)) : 1);
  const raw = Object.fromEntries(a), top = f => f > 55 && FV_TIER_FLOOR.has(g) ? Math.max(at(f), raw[f] ?? 0) : at(f);
  const out = [80, 75, 70, 65, 60, 55, 50, 45, 40, 35, 30].map(f => [f, top(f) * pv(f)]);
  // 55 sits geometrically between 50 and the floored 60, so the curve has no cliff where the measured counts plateau
  if (FV_TIER_FLOOR.has(g)) out[5][1] = Math.max(out[5][1], Math.sqrt(out[4][1] * out[6][1]));
  return [g, out.map(([f, n]) => [f, Math.round(n * 1000) / 1000])];
}));
function fvFromRank(rankPerClass, g, poolPerClass) {
  const anchors = [...(TIERS[g] || [])].map(([f, n]) => [f, n]);
  anchors.push([20, Math.max(poolPerClass, (anchors.at(-1)?.[1] ?? 1) * 2)]);
  for (let i = 1; i < anchors.length; i++) anchors[i][1] = Math.max(anchors[i][1], anchors[i - 1][1] * 1.08);   // strictly rising
  const x = Math.log(rankPerClass);
  if (x <= Math.log(anchors[0][1])) return anchors[0][0];
  for (let i = 1; i < anchors.length; i++) {
    const [f0, n0] = anchors[i - 1], [f1, n1] = anchors[i];
    if (x <= Math.log(n1)) return Math.round(f0 + (f1 - f0) * (x - Math.log(n0)) / (Math.log(n1) - Math.log(n0)));
  }
  return 20;
}

// NFL frame: scripts/cfb_frame.mjs (shared with the ESPN backups)
const frameFV = p => frameFVOf(p, CAL.size);

// div: which division's players to grade ('FBS' or 'FCS'). other: the other division's pool ({ n: players per
// position, posShift }) so both grade against one merged NFL scarcity scale. ctx (FCS): team and conference
// strength by ESPN team id. recByName: recruits keyed by name + school (most FCS recruits have no athlete id).
function build({ pfn, on3, espn, manual, dobStore = {}, recruits = {}, recByName = {}, recAll = {}, teamSp = {}, consensus = [], health = {}, teamPlays = {}, qbr = {}, pbp = {}, pbpRel = {}, pbpDowns = {}, oe = {}, combine = null, div = 'FBS', other = null, ctx = {} }) {
  const FCS = div === 'FCS';
  statRel = statReliability(pfn);
  const asof = new Date();
  const idx = teamIndex(espn.teams);
  const rosterByTeam = {};
  for (const [tid, list] of Object.entries(espn.rosters)) {
    rosterByTeam[tid] = {};
    for (const a of list) (rosterByTeam[tid][norm(a.name)] ||= []).push(a);
  }
  const espnFind = (tid, name) => rosterByTeam[tid]?.[norm(name)]?.[0] || variant(espn.rosters[tid], name);

  // ON3 by normalized name, disambiguated by team
  const on3ByName = {}, on3ByTeam = {};
  for (const o of on3) {
    o.tid = idx.resolve(o.team) || idx.resolve((o.teamSlug || '').replace(/-/g, ' '));
    (on3ByName[norm(o.name)] ||= []).push(o);
    if (o.tid) (on3ByTeam[o.tid] ||= []).push(o);
  }
  const on3Find = (name, tid, g) => {
    const hits = on3ByName[norm(name)] || [];
    return hits.find(o => o.tid === tid) || (hits.length === 1 && hits[0].tid == null ? hits[0] : null)
        || hits.find(o => ON3_TO_G[o.pos] === g && hits.length === 1)
        || (tid ? variant((on3ByTeam[tid] || []).filter(o => !ON3_TO_G[o.pos] || posFits(ON3_TO_G[o.pos], g)), name) : null) || null;   // "Sammy" on PFN, "Samuel" on On3
  };

  const players = [];
  const usedOn3 = new Set();
  // every FBS season since 2019, by player name, on its own curve: z within (position, season). PFN
  // changes ids (Jr. suffixes) and positions (S to CB), so careers are keyed by name and checked by school
  const careers = {};
  for (const p of POS) {
    const seasons = pfn[p.g], curve = {};
    for (const r of seasons) if (r.division === 'FBS' || r.division === 'FCS') (curve[r.division + r.season] ||= []).push(r.score);
    for (const k of Object.keys(curve)) {
      const xs = curve[k], m = xs.reduce((a, b) => a + b, 0) / xs.length;
      curve[k] = { m, sd: Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length) || 1 };
    }
    // a season in the other division counts on this division's curve, shifted by FCS_HIST.shift
    for (const r of seasons) if (curve[r.division + r.season]) {
      const c = curve[r.division + r.season], z = (r.score - c.m) / c.sd;
      (careers[norm(r.name)] ||= []).push({ g: p.g, pos: r.pos || null, team: r.team, tid: idx.resolve(r.team), season: r.season, cross: r.division !== div,
        z: r.division === div ? z : z + (FCS ? FCS_HIST.shift : -FCS_HIST.shift), vol: volume(r, false, p.g) });
    }
    for (const r of seasons.filter(x => x.season === SEASON)) {
      if (r.division !== div) continue;
      const tid = idx.resolve(r.team);
      const o = on3Find(r.name, tid, p.g);
      if (o) usedOn3.add(o);
      players.push({ name: r.name, g: p.g, label: p.label, pfnId: r.id, pfnPos: r.pos || null,
        team: r.team, tid, conf: r.conf, div: r.division, pfn: r.score, snaps: volume(r, true), gp: r.gp ?? r.gamesQ ?? null,
        sos: typeof r.sos === 'number' ? r.sos : null, row: r, on3: o,
        // playing time for snap share, season AV/WAR and xNIL: PFN's WR and RB rows carry games, not snaps, so games
        // x SNAPS_PER_GAME there (as returning production does); real snaps wherever PFN has them
        playSnaps: volume(r, true) ?? ((p.g === 'WR' || p.g === 'RB') && (r.gp ?? r.gamesQ) != null ? volume(r, false, p.g) : null) });
    }
  }
  // a player PFN lists at two positions (EDGE and LB, S and CB) is one player: keep the line with
  // more snaps this season, so he isn't double-counted in either pool or drafted twice
  {
    const best = new Map();
    for (const p of players) {
      const k = norm(p.name) + '|' + p.tid, cur = best.get(k);
      if (!cur || (p.snaps ?? 0) > (cur.snaps ?? 0)) best.set(k, p);
    }
    const keep = new Set(best.values());
    for (let i = players.length - 1; i >= 0; i--) if (!keep.has(players[i])) players.splice(i, 1);
  }
  // PFN's FCS boards fold safeties into the corner board: ESPN's roster position splits them back out
  if (FCS) for (const p of players) if (p.g === 'CB' && p.tid) {
    const e = espnFind(p.tid, p.name);
    if (e && ESPN_GROUP(e.pos) === 'S') { p.g = 'S'; p.label = 'SAF+'; }
  }
  // ON3-ranked FBS players with no PFN line this season (injured, not yet playing, ATH)
  for (const o of FCS ? [] : on3) {
    if (usedOn3.has(o) || o.grade == null) continue;
    // already on the board under another spelling ("Samuel" on On3, "Sammy" on PFN): attach, don't add
    // ("Will Holmes" EDGE on On3, "William Holmes" DL on PFN; "Amier Boyd-Matthews" / "Amier Boyd"): names that fit on
    // the same team at a position that fits, when only one such player is there
    const dups = o.tid ? players.filter(q => q.tid === o.tid && !q.on3 && sameName(q.name, o.name) && (!ON3_TO_G[o.pos] || posFits(ON3_TO_G[o.pos], q.g))) : [];
    const dup = dups.length === 1 ? dups[0] : null;
    if (dup) { dup.on3 = o; usedOn3.add(o); continue; }
    const g = ON3_TO_G[o.pos] || 'ATH';
    players.push({ name: o.name, g, label: POS.find(p => p.g === g)?.label || null, team: o.team, tid: o.tid,
      conf: null, div: 'FBS', pfn: null, snaps: null, gp: null, on3: o, noLine: true });
  }
  // their conference is their teammates' (the P4 terms and NIL pools read it; null read as G5)
  if (!FCS) {
    const confOf = {};
    for (const p of players) if (p.tid && p.conf) confOf[p.tid] ??= p.conf;
    for (const p of players) if (p.noLine && !p.conf && p.tid) p.conf = confOf[p.tid] ?? null;
  }

  // production, Marcel-style for everyone: the last three seasons (5/4/3, by snaps), any position,
  // regressed to average (z = 0) with FV_K weighted snaps. A season counts when it was at the player's
  // current school, or when his name is unique in FBS that season (so transfers keep their history
  // and namesakes don't share it). A player with no line at all sits at average production.
  const nameCount = {}, curNames = {};
  for (const list of Object.values(pfn)) for (const r of new Map(list.filter(x => x.season === SEASON).map(x => [norm(x.name) + '|' + x.team, x])).values()) curNames[norm(r.name)] = (curNames[norm(r.name)] || 0) + 1;
  for (const [n, list] of Object.entries(careers)) for (const h of list) {
    const k = n + '|' + h.season; nameCount[k] = (nameCount[k] || new Set()).add(h.tid);
  }
  for (const p of players) {
    const n = norm(p.name), bySeason = {};
    for (const h of careers[n] || []) {
      if (!FV_WEIGHTS[h.season]) continue;
      if (h.tid !== p.tid && nameCount[n + '|' + h.season].size > 1) continue;
      // a season in the other division only counts for a name that's unique on both boards this season
      if (h.cross && h.tid !== p.tid && (curNames[n] || 0) > 1) continue;
      if (!bySeason[h.season] || h.vol > bySeason[h.season].vol) bySeason[h.season] = h;   // one line per season
    }
    let num = 0, w = 0, numPre = 0, wPre = 0;
    for (const h of Object.values(bySeason)) {
      const x = FV_WEIGHTS[h.season] * h.vol; num += x * h.z; w += x;
      if (h.season < SEASON) { numPre += x * h.z; wPre += x; }       // what was known before this season (yNIL)
    }
    p.marcel = num / (w + FV_K); p.marcelW = w; p.seasons = Object.keys(bySeason).length;
    p.tidBy = Object.fromEntries(Object.values(bySeason).map(h => [h.season, h.tid]));
    p.marcelPre = numPre / (wPre + FV_K); p.marcelPreW = wPre;
    p.priorOnly = !!p.noLine && p.seasons > 0;
  }
  // production z: the regressed blend standardized within the position (no rank step, so the
  // regression survives: a small sample stays near the middle)
  for (const g of [...new Set(players.map(p => p.g))]) {
    const grp = players.filter(p => p.g === g), xs = grp.map(p => p.marcel);
    const m = xs.reduce((a, b) => a + b, 0) / xs.length, sd = Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length) || 1;
    for (const p of grp) p.zPfn = (p.marcel - m) / sd;
    const ys = grp.map(p => p.marcelPre), mp = ys.reduce((a, b) => a + b, 0) / ys.length, sp = Math.sqrt(ys.reduce((a, b) => a + (b - mp) ** 2, 0) / ys.length) || 1;
    for (const p of grp) p.zPre = (p.marcelPre - mp) / sp;
  }
  // breakout: the first college season at a top-15% level (z >= 1.04 on that season's curve, real
  // volume) and how early it came, counted from the high school class
  for (const p of players) {
    const first = (careers[norm(p.name)] || []).filter(h => h.z >= 1.04 && h.vol >= 150 && (h.tid === p.tid || nameCount[norm(p.name) + '|' + h.season].size === 1))
      .map(h => h.season).sort()[0];
    p.firstBreak = first ?? null;
  }

  // identity, class, age
  const dobs = manual.dob || {};
  // ESPN match: exact name, else a known variant; then, for the rest, the one unclaimed roster player on
  // his team with his last name at his position group ("TJ Alford" / "Tarvos Alford", "Reginald Vick, Jr." /
  // "RJ Vick"): his size, class and ESPN id (which carries his recruiting record through transfers)
  const espnOf = new Map(players.map(p => [p, p.tid ? espnFind(p.tid, p.name) : null]));
  {
    const claimed = new Set([...espnOf.values()].filter(Boolean).map(a => a.id)), lastOf = n => norm((n || '').replace(/,/g, ' ').replace(/\b(jr|sr|ii|iii|iv|v)\b\.?/gi, ' ').trim().split(/\s+/).pop());
    const grpOf = a => ESPN_GROUP(a.pos) || (/^(OL|OT|G|OG|C|IOL)$/.test(a.pos || '') ? 'OL' : null);
    for (const p of players) if (!espnOf.get(p) && p.tid) {
      const near = g => g === p.g || (p.g === 'EDGE' && (g === 'LB' || g === 'DL')) || (p.g === 'CB' && g === 'S') || (p.g === 'S' && g === 'CB');
      const hits = (espn.rosters[p.tid] || []).filter(a => !claimed.has(a.id) && lastOf(a.name) === lastOf(p.name) && near(grpOf(a)));
      const rivals = players.filter(q => q !== p && q.tid === p.tid && !espnOf.get(q) && lastOf(q.name) === lastOf(p.name));
      if (hits.length === 1 && !rivals.length) { espnOf.set(p, hits[0]); claimed.add(hits[0].id); }
    }
  }
  for (const p of players) {
    const e = espnOf.get(p);
    const t = p.tid ? espn.teams[p.tid] : null;
    const o = p.on3;
    let cls = null;
    if (o?.classYear) cls = classFrom(o.classYear, /redshirt/i.test(o.classRank || ''));
    // ESPN's class is eligibility with no redshirt flag (about half of players are a year further
    // along): half a year added for age, and draft eligibility read off the eligibility class
    else if (e?.years) cls = { years: e.years + 0.5, elig: e.years, label: CLASS_NAMES[Math.min(e.years, 5) - 1] };
    const key = `${p.name}|${t?.name || p.team}`;
    // a store date marked est (month and day from Wikipedia, year from his first college season) sets the estimate only
    // the store may hold him under the name ESPN or On3 print ("A.J. Holmes" for PFN's "Anthony Holmes Jr."): try each
    const keys = [key, ...[e?.name, o?.name].filter(n => n && n !== p.name).map(n => `${n}|${t?.name || p.team}`)];
    const sk = keys.find(k => plausible(dobStore[k]?.dob)) || key;
    const st = plausible(dobStore[sk]?.dob) ? dobStore[sk] : null, guess = !keys.some(k => dobs[k]) && !dobs[p.name] && st?.est ? st.dob : null;
    const dob = keys.map(k => dobs[k]).find(Boolean) || dobs[p.name] || (st && !st.est ? st.dob : null) || (e?.dob && +e.dob.slice(0, 4) >= SEASON - 35 ? e.dob : null);   // ESPN's date unless impossible (it has listed 1979 for a current player; ex-pros in their 30s are real)
    const age = dob ? ageOn(dob, asof) : null;
    const ageEst = age ?? (guess ? ageOn(guess, asof) : cls ? 17.9 + cls.years : null);       // ~18.9 for a first-year in October
    p.rec = (e ? recruits[e.id] : null) || recByName[norm(p.name) + '|' + p.tid] || null;   // CFBD 247 composite, by ESPN athlete id (else name + school)
    // else by name alone in his class (one year either way), any school: transfers and players ESPN can't match.
    // Taken only when one record fits (several namesakes with different ratings: none)
    if (!p.rec) {
      const yrs = e?.years ?? null, cand = (recAll[norm(p.name)] || []).filter(v => yrs == null || Math.abs(v.year - (SEASON + 1 - yrs)) <= 1);
      if (yrs == null ? cand.length === 1 : cand.length && cand.every(v => v.rating === cand[0].rating)) p.rec = cand[0];
    }
    Object.assign(p, { espn: e, team: t?.name || p.team, logo: t?.logo || o?.teamLogo || null,
      color: t?.color ? `#${t.color}` : o?.color || null, cls, dob, age, ageEst });
  }

  // talent: On3's order within the position as a normal score (rank-normal, so every position has the
  // same shape). Grade ties at 99 break by On3's overall rank, then position rank. Unranked players fill
  // the band below (see the unranked note).
  const tieKey = o => o.overallRank ?? 1e4 + (o.posRank ?? 99) * 11;
  // FCS: On3 doesn't grade FCS players; the slot holds level of play instead (team and conference SRS)
  if (FCS) for (const p of players) {
    const c = ctx[p.tid] || {};
    p.lvl = c; p.zOn3 = null;
    p.ctxZ = FCS_W.team * (c.teamZ ?? 0) + FCS_W.conf * (c.confZ ?? 0);
  }
  for (const g of FCS ? [] : [...new Set(players.map(p => p.g))]) {
    const grp = players.filter(p => p.g === g), N = grp.length;
    const ranked = grp.filter(p => p.on3?.grade != null).sort((a, b) => b.on3.grade - a.on3.grade || tieKey(a.on3) - tieKey(b.on3));
    ranked.forEach((p, i) => { p.zOn3 = probit(1 - (i + 0.5) / N); });
    // unranked isn't "bad": On3 grades 75 per position and can miss. Order them by production and
    // recruiting pedigree together and spread them through their band at 0.8 strength, so a productive,
    // well-recruited unranked player sits near the cutoff instead of in a flat block
    const pm = grp.reduce((a, p) => a + p.marcel, 0) / N, psd = Math.sqrt(grp.reduce((a, p) => a + (p.marcel - pm) ** 2, 0) / N) || 1;
    const key = p => 0.6 * (p.marcel - pm) / psd + 0.4 * (p.rec?.rating != null ? (p.rec.rating - 0.85) / 0.04 : -1);
    const rest = grp.filter(p => p.on3?.grade == null).sort((a, b) => key(b) - key(a));
    const zMid = probit((N - ranked.length) / 2 / N);
    rest.forEach((p, j) => { const zr = probit(1 - (ranked.length + j + 0.5) / N); p.zOn3 = zMid + 0.8 * (zr - zMid); });
  }
  // position strength uses the On3 grade itself (one scale across positions): the mean grade->z of
  // each position's top (5 x starting spots) ranked players against the average position
  {
    const pts = players.filter(p => p.on3?.grade != null && p.zOn3 != null);
    const mx = pts.reduce((a, p) => a + p.on3.grade, 0) / pts.length, my = pts.reduce((a, p) => a + p.zOn3, 0) / pts.length;
    const b = pts.reduce((a, p) => a + (p.on3.grade - mx) * (p.zOn3 - my), 0) / pts.reduce((a, p) => a + (p.on3.grade - mx) ** 2, 0);
    for (const p of pts) p.zGrade = my + b * (p.on3.grade - mx);
  }

  for (const p of players) {
    const classYear = p.on3?.classYear ?? (p.cls ? Math.round(SEASON + 1 - p.cls.years) : null);
    p.breakYear = p.firstBreak && classYear ? p.firstBreak - classYear + 1 : null;     // 1 = first season on campus
    const m = FV_BREAK_POS[p.g] ?? 1;
    p.breakZ = FV_BREAK_W * (p.breakYear == null ? (p.cls?.years >= 4 && p.seasons >= 2 ? -0.05 * m : 0)
      : (FV_BREAKOUT[Math.max(1, Math.min(p.breakYear, 4)) - 1] ?? 0) * m);
  }

  // composite and FV
  const inches = h => { const m = /^(\d)\D+(\d+(?:\.\d+)?)/.exec(h || ''); return m ? +m[1] * 12 + +m[2] : null; };
  const zOf = (xs, x) => {
    const v = xs.filter(n => n != null);
    const m = v.reduce((a, b) => a + b, 0) / v.length, sd = Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / v.length) || 1;
    return x == null ? 0 : (x - m) / sd;
  };
  const clamp = (x, c) => Math.max(-c, Math.min(c, x));
  for (const p of players) {
    // the ESPN listing first (Nov 3 2026): it is the listing frameFV, the move model and the FV harness were fit on.
    // On3's, read first until now, is a recruiting-era listing on most of the board's On3 rows (90% differ from ESPN,
    // 15.6 lb lighter on average), and frame on a recruiting listing scores worse held out (scripts/cfb_measure_fv.py
    // hs247: t -3.1, 1 of 10 classes)
    p.htIn = inches(p.espn?.ht) ?? inches(p.on3?.ht) ?? (p.rec?.ht || null);
    p.wtLb = p.espn?.wt || p.on3?.wt || p.rec?.wt || null;
    // measured (combine-equivalent) size from the ESPN and 247 listings (scripts/cfb_measure.mjs)
    p.meas = measureOf({ g: p.g, espnPos: p.espn?.pos, espnHt: inches(p.espn?.ht), espnWt: p.espn?.wt || null, recHt: p.rec?.ht || null,
      recWt: p.rec?.wt || null, recYear: p.rec?.year || null, on3Ht: inches(p.on3?.ht), on3Wt: p.on3?.wt || null }, SEASON);
  }
  for (const p of players) p.bmi = bmiOf(p.htIn, p.wtLb);
  const num = v => (typeof v === 'number' && isFinite(v) ? v : null);
  // recruiting pedigree: the 247 composite rating (CFBD) for nearly every scholarship player, else On3's
  // high school grade rescaled; no record at all (walk-on) sits at the bottom of the recruited range
  const hsAll = players.map(p => p.rec?.rating ?? null).filter(v => v != null);
  const hsMean = hsAll.reduce((a, b) => a + b, 0) / Math.max(1, hsAll.length);
  const hsSd = Math.sqrt(hsAll.reduce((a, b) => a + (b - hsMean) ** 2, 0) / Math.max(1, hsAll.length)) || 1;
  for (const p of players) {
    p.hsRaw = p.rec?.rating != null ? (p.rec.rating - hsMean) / hsSd
      : p.on3?.hsGrade != null ? (p.on3.hsGrade / 100 - hsMean) / hsSd : p.espn ? -1.5 : null;
  }
  console.log(`${div} recruiting: 247 ${players.filter(p => p.rec).length}, On3 only ${players.filter(p => !p.rec && p.on3?.hsGrade != null).length}, walk-on floor ${players.filter(p => p.hsRaw === -1.5).length}, none ${players.filter(p => p.hsRaw == null).length} of ${players.length}; ESPN size ${players.filter(p => p.espn?.ht && p.espn?.wt).length}`);
  const frameSlope = {};
  for (const g of Object.keys(FV_SIZE)) {
    const grp = players.filter(p => p.g === g), [cH, cW, cB] = FV_SIZE[g];
    // frame by age: the age-weight slope at the position, then every weight projected to FV_FRAME_AGE.to
    const aw = grp.filter(p => p.age != null && p.wtLb);
    if (aw.length > 30) {
      const ma = aw.reduce((a, p) => a + p.age, 0) / aw.length, mw = aw.reduce((a, p) => a + p.wtLb, 0) / aw.length;
      const b = aw.reduce((a, p) => a + (p.age - ma) * (p.wtLb - mw), 0) / (aw.reduce((a, p) => a + (p.age - ma) ** 2, 0) || 1);
      frameSlope[g] = Math.max(0, Math.min(FV_FRAME_AGE.slopeMax, b));
    } else frameSlope[g] = 3;
    for (const p of grp) {
      p.wtProj = p.wtLb ? p.wtLb + frameSlope[g] * Math.max(0, FV_FRAME_AGE.to - (p.ageEst ?? FV_FRAME_AGE.to)) : null;
      p.bmiProj = p.wtProj && p.htIn ? 703 * p.wtProj / p.htIn ** 2 : null;
    }
    const hs = grp.map(p => p.htIn), ws = grp.map(p => p.wtProj), bs = grp.map(p => p.bmiProj), ss = grp.map(p => p.sos);
    // efficiency stats: z among FBS players at the position with 60+ snaps this season
    const qual = grp.filter(p => (p.snaps ?? 0) >= 60);
    const cols = (FV_STATS[g] || []).map(([f, w0, get]) => {
      const val = r => (r ? (get ? nz(get(r)) : num(r[f])) : null), rel = statRel[g]?.[f];
      const w = rel == null ? w0 : w0 * Math.max(FV_REL.lo, Math.min(FV_REL.hi, rel / FV_REL.pivot));
      return { w, f, val, xs: qual.map(p => val(p.row)) };
    });
    for (const p of grp) {
      const fm = Math.min(FV_FRAME_AGE.max, 1 + FV_FRAME_AGE.perYear * Math.max(0, 21 - (p.ageEst ?? 21)));
      p.sizeZ = clamp(fm * (cH * zOf(hs, p.htIn) + cW * zOf(ws, p.wtProj) + cB * zOf(bs, p.bmiProj)), FV_SIZE_CAP * fm);
      // PFN's grades already adjust for opponents everywhere but QB (score and SOS correlate +.24 to
      // +.46 at other spots, -.29 at QB), so schedule only counts for quarterbacks
      p.sosZ = g === 'QB' ? clamp(FV_SOS.perSd * zOf(ss, p.sos), FV_SOS.cap) : 0;
      let sz = 0, sw = 0;
      p.statDetail = [];
      if (p.row && (p.snaps ?? 0) >= 60) for (const c of cols) {
        const v = c.val(p.row); if (v == null) continue;
        const z = zOf(c.xs, v);
        sz += c.w * z; sw += Math.abs(c.w);
        p.statDetail.push({ f: c.f, v, z: Math.sign(c.w) * z });   // z signed so + is always good
      }
      const rel = (p.snaps ?? 0) / ((p.snaps ?? 0) + 150);
      p.statZ = sw ? clamp(FV_STAT.w * rel * sz / sw, FV_STAT.cap) : 0;
      p.hsZ = p.hsRaw != null ? clamp((FCS ? FCS_W.hs : FV_HS.w * (FV_HS.pos[g] ?? 1)) * p.hsRaw, FV_HS.cap) * (p.on3?.grade != null ? 0.5 : 1) : 0;
    }
  }
  // snap share, and the snap term in the composite
  for (const p of players) {
    const tp = teamPlays[p.tid], side = OFF_G.has(p.g) ? tp?.off : tp?.def;
    p.snapShare = p.g === 'RB' && p.row?.share != null ? Math.min(1, p.row.share / 100) : side && p.playSnaps ? Math.min(1, p.playSnaps / side) : null;
  }
  for (const g of Object.keys(STARTERS)) {
    const grp = players.filter(p => p.g === g && p.snapShare != null && (p.snaps ?? 0) >= 60), xs = grp.map(p => p.snapShare);
    for (const p of grp) p.snapZ = clamp(FV_SNAP.w * zOf(xs, p.snapShare), FV_SNAP.cap);
  }
  // ESPN's schedule-adjusted QBR, a QB's efficiency against the defenses he faced: z among qualifying QBs,
  // regressed by action plays (n / (n + 150)), FV_QBR per SD into the stats term
  {
    const qs = players.filter(p => p.g === 'QB' && qbr[p.espn?.id]?.qbr != null), xs = qs.map(p => qbr[p.espn.id].qbr);
    for (const p of qs) {
      const q = qbr[p.espn.id], rel = (q.plays || 0) / ((q.plays || 0) + 150);
      p.qbr = Math.round(q.qbr * 10) / 10; p.qbrZ = clamp(FV_QBR * rel * zOf(xs, q.qbr), 0.2); p.statZ = (p.statZ ?? 0) + p.qbrZ;
    }
  }
  // play-by-play rates that pass the split-half test (FV_PBP), plus the line shown in the report
  {
    const byTid = {};
    for (const a of Object.values(pbp)) { const t = idx.resolve(a.team); if (t) byTid[t + '|' + a.key] = a; }
    for (const p of players) { const a = p.tid ? byTid[p.tid + '|' + pbpKey(p.name)] : null; if (a) p.pbp = a; }
    // running back roles (early-down, 3rd-down, every-down) from estimated snaps by down (rbRoles in cfb_pbp.mjs);
    // every back with a play-by-play line counts toward his backfield's totals, 100+ snap backs get a label
    const backs = players.map((p, id) => ({ p, id })).filter(({ p }) => p.g === 'RB' && p.pbp)
      .map(({ p, id }) => ({ id, team: p.pbp.team, snapShare: (p.snaps ?? 0) >= 100 ? p.snapShare : null, sdO: p.pbp.sdO, pdO: p.pbp.pdO, sdT: p.pbp.sdT, pdT: p.pbp.pdT }));
    const roles = rbRoles(backs, pbpDowns);
    for (const b of backs) { const p = players[b.id], x = roles[b.id]; p.rbRole = x?.role ?? null; p.rbSd = x?.sd ?? null; p.rbPd = x?.pd ?? null; }
    for (const [g, list] of Object.entries(FV_PBP.stats)) {
      const grp = players.filter(p => p.g === g && p.pbp);
      for (const [f, val, shrink] of list) {
        const rel = pbpRel[f]; if (rel == null || rel < FV_PBP.minRel) continue;
        const xs = grp.map(p => val(p.pbp));
        for (const p of grp) { const v = val(p.pbp); if (v == null) continue; p.pbpZ = (p.pbpZ ?? 0) + FV_PBP.w * rel * shrink(p.pbp) * zOf(xs, v); }
      }
      for (const p of grp) if (p.pbpZ != null) { p.pbpZ = clamp(p.pbpZ, FV_PBP.cap); p.statZ = (p.statZ ?? 0) + p.pbpZ; }
    }
  }
  // actual vs expected (FV_OE): each season's line by school + name, the context correction z'd by the SD of over
  // expected among the position's qualifiers that season, blended by FV_WEIGHTS x plays
  if (!FCS) {
    const lines = {};
    for (const [sn, O] of Object.entries(oe)) for (const a of Object.values(O)) { const t = idx.resolve(a.team); if (t) (lines[sn] ||= {})[t + '|' + a.key] = a; }
    for (const p of players) {
      if (!FV_OE.k[p.g]) continue;
      p.oe = {};
      for (const sn of Object.keys(lines)) { const t = +sn === SEASON ? p.tid : p.tidBy?.[sn]; const a = t ? lines[sn][t + '|' + pbpKey(p.name)] : null; if (a) p.oe[sn] = a; }
    }
    oeContext(players, FV_OE, FV_WEIGHTS);
  }
  // percentiles at the position from this season's PFN line (100+ snaps, this division), for the position-fit
  // notes below. Archetypes and badges come from cfb_badges.mjs: bronze-to-platinum trait badges cut at
  // percentiles of each stat regressed by volume, and a few general archetypes per position picked from them
  const Q = {};          // Q[g][field](x): x's percentile among the position's 100+ snap players
  const qOf = (g, f, get) => {
    const k = g + '|' + f;
    if (!Q[k]) {
      const xs = players.filter(p => p.g === g && (p.snaps ?? 0) >= 100 && p.row).map(p => get(p)).filter(v => typeof v === 'number' && isFinite(v)).sort((a, b) => a - b);
      Q[k] = x => { if (x == null || !xs.length) return null; let lo = 0, hi = xs.length; while (lo < hi) { const m = (lo + hi) >> 1; if (xs[m] < x) lo = m + 1; else hi = m; } return lo / xs.length; };
    }
    return Q[k];
  };
  const pct = (p, f, get = q => q.row?.[f]) => { const v = get(p); return v == null ? null : qOf(p.g, f, get)(v); };
  const perSnap = f => q => q.row?.[f] != null && q.snaps ? q.row[f] / q.snaps : null;
  const recPg = q => q.row?.recYds != null ? q.row.recYds / Math.max(1, q.row.gp || q.row.gamesQ || 1) : null;
  assignBadges(players);
  // badges that predict NFL careers (FV_BADGE), into the stats term
  for (const p of players) {
    const ws = FV_BADGE.w[p.g]; if (!ws || !p.badgeZ) continue;
    let z = 0; for (const [k, w] of Object.entries(ws)) if (p.badgeZ[k] != null) z += w * p.badgeZ[k];
    if (z) { p.badgeFV = Math.max(-FV_BADGE.cap, Math.min(FV_BADGE.cap, z)); p.statZ = (p.statZ ?? 0) + p.badgeFV; }
  }
  // ARKV parts that predict NFL careers (FV_XV), into the stats term with the badges
  for (const [g, parts] of Object.entries(FV_XV)) {
    if (g === 'cap') continue;
    const pool = players.filter(p => p.g === g && p.row && (p.snaps ?? 0) >= 100);
    for (const [k, [w, val, vol, half]] of Object.entries(parts)) for (const x of regressedZ(pool, val, vol, half) || []) {
      (x.p.xvZ ||= {})[k] = x.z; x.p.xvFV = (x.p.xvFV ?? 0) + w * x.z;
    }
  }
  for (const p of players) if (p.xvFV) { p.xvFV = Math.max(-FV_XV.cap, Math.min(FV_XV.cap, p.xvFV)); p.statZ = (p.statZ ?? 0) + p.xvFV; }
  // athletic testing at the combine (FV_ATH), into the stats term with the badges
  const FRONT = new Set(['EDGE', 'DL', 'LB']);
  for (const p of players) {
    const c = combine?.players?.[nameKey(p.name)];
    if (c?.ath == null || !(c.g === p.g || (FRONT.has(c.g) && FRONT.has(p.g)) || (c.g === 'CB' && p.g === 'S'))) continue;
    p.athZ = c.ath; p.athFV = Math.max(-FV_ATH.cap, Math.min(FV_ATH.cap, FV_ATH.w * (FV_ATH.pos[p.g] ?? 1) * c.ath)); p.statZ = (p.statZ ?? 0) + p.athFV;
  }
  for (const p of players) p.arch = archetypeOf(p);
  // position fit: a player whose frame and production profile fit another NFL position better (size against
  // drafted NFL players at both spots, CAL.size; production as percentiles at his position). Every rule reads
  // weight at 22 (wp: listed weight plus the position's frame slope to age 22, never below today's), since the
  // NFL drafts the body a player grows into. Each move has several paths, loose like the edge-to-DT rule: a
  // frame that clearly fits the new spot with a game that leans there, or an extreme frame with a neutral game.
  // Every path is backtested against where the NFL used each player (scripts/cfb_move_backtest.mjs,
  // data/cfb_move_backtest.json; 2020-26 combines, OL and the secondary 2025-26 only): 23 of 35 flags right and
  // 23 of 57 moves found, against 13 of 53 and 13 for the paths before (LB to EDGE can't be scored: a 3-4 outside
  // backer is listed as a linebacker).
  // The rules are one input now: the flag is the odds the NFL uses him at the new spot (logistic, scripts/
  // cfb_move_combine_fit.py), from the rule, how much closer his frame sits to the new spot's NFL players than to his
  // own spot's (size fit: |z at his spot| - |z at the new spot|, height and weight against 2010-25 combine invitees) and
  // college history there (PFN graded him there, 100+ snaps in a season, or he was recruited there). Left out a year
  // at a time over the 2020-26 combines: log loss .170 to .140, AUC .79 to .90, and 13 of 19 flags right against 17 of
  // 37 for the rules alone. Once the draft year's combine posts (late February), measured height and weight replace
  // the listing and the measured fit takes over (log loss .130, AUC .93). Combine testing (40, jumps, agility) adds
  // nothing once size is in (t 1.6, out-of-sample worse), so it isn't used; arm length isn't in public combine data.
  // A move at even odds or better is the flag; a spot he has played, or fits at 25%+, is on his multi-position list.
  // The flag, not the grade: FV stays at the listed position (versatility doesn't predict NFL careers beyond FV:
  // scripts/cfb_versatility_backtest.py, data/cfb_versatility_backtest.json)
  const SZ = CAL.size, ftIn = n => `${Math.floor(n / 12)}-${n % 12}`;
  const fits = (k, ht, wt, slack = 0) => { const n = SZ[k]; return !!n && ht >= n.ht.p10 - 1 - slack && ht <= n.ht.p90 + 1 + slack && wt >= n.wt.p10 - 8 - 4 * slack && wt <= n.wt.p90 + 8 + 4 * slack; };
  const th = x => { const n = Math.round(100 * x), t = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'; return `${n}${t} pct`; };
  const ge = (x, v) => x != null && x >= v, le = (x, v) => x != null && x <= v;
  const MF = MOVE_FIT.live, NORM = MOVE_FIT.norms, MV_NAME = { EDGE: 'edge', DL: 'DT', LB: 'linebacker', S: 'safety', CB: 'corner', TE: 'tight end', WR: 'receiver', IOL: 'guard', OT: 'tackle', QB: 'quarterback' };
  const rd2 = x => Math.round(x * 100) / 100;
  // the spots next door to each (OL spots as OT): where a player can have lined up in college
  const MULTI_NEAR = { QB: ['WR', 'RB', 'TE'], RB: ['WR', 'QB', 'TE', 'LB', 'S'], WR: ['RB', 'TE', 'QB', 'CB', 'S'], TE: ['WR', 'OT', 'EDGE', 'DL', 'LB', 'RB'],
    OT: ['OT', 'DL', 'TE', 'EDGE'], EDGE: ['DL', 'LB', 'TE', 'OT'], DL: ['EDGE', 'LB', 'OT', 'TE'], LB: ['EDGE', 'DL', 'S', 'CB', 'RB', 'TE'], CB: ['S', 'WR', 'LB'], S: ['CB', 'LB', 'WR', 'RB'] };
  const sizeFit = (ht, wt, a, b) => { if (!NORM[a]?.ht || !NORM[b]?.ht) return 0;
    const z = (v, n) => Math.abs((v - n[0]) / n[1]); return ((z(ht, NORM[a].ht) - z(ht, NORM[b].ht)) + (z(wt, NORM[a].wt) - z(wt, NORM[b].wt))) / 2; };
  for (const p of players) {
    p.move = null; p.multi = null;
    const r = p.row;
    // college history: every position group (and OL spot) PFN graded him at with 100+ snaps at this school. Careers are
    // keyed by name, so another spot counts only at his school and only next door to his own (a namesake at the same
    // school three positions away is someone else)
    const n = norm(p.name), played = {};
    const spotOf = (g, pos) => g === 'OL' ? (/T$/.test(pos || '') ? 'OT' : /^(LG|RG|G)$/.test(pos || '') ? 'G' : pos === 'C' ? 'C' : null) : g;
    const from = spotOf(p.g, p.pfnPos), near = MULTI_NEAR[from === 'G' || from === 'C' ? 'OT' : from] || [];
    for (const h of careers[n] || []) {
      const k = spotOf(h.g, h.pos);
      if (h.vol < 100 || h.tid !== p.tid || !k || k === from || !near.includes(k === 'G' || k === 'C' ? 'OT' : k)) continue;
      ((played[k] ||= { seasons: [], snaps: 0 }).seasons.push(h.season), played[k].snaps += Math.round(h.vol));
    }
    const multi = [];
    for (const [k, v] of Object.entries(played)) multi.push({ pos: k, how: 'played', seasons: [...new Set(v.seasons)].sort(), snaps: v.snaps });
    p.multi = multi;
    if (!r || (p.snaps ?? 0) < 100 || !p.htIn || !p.wtLb) { if (!multi.length) p.multi = null; continue; }
    // the draft year's combine, once it posts: measured height and weight are the body the NFL drafts
    const cm = combine?.players?.[nameKey(p.name)];
    const measured = !!(cm?.ht && cm?.wt && (!cm.school || idx.resolve(cm.school) === p.tid || cm.g === p.g || (FRONT.has(cm.g) && FRONT.has(p.g))));
    const ht = measured ? cm.ht : p.htIn, wt = measured ? cm.wt : p.wtLb;
    const wp = measured ? wt : Math.round(Math.max(wt, p.wtProj || 0)), grow = wp - wt >= 3 ? ` (~${wp} lb by 22)` : '';
    const sz = measured ? `${ftIn(ht)}, ${wt} lb at the combine` : `${ftIn(ht)}, ${wt} lb${grow}`, P = (f, get) => pct(p, f, get);
    let rule = null;
    const mv = (to, why) => { rule = { to, why }; };
    if (p.g === 'DL') {
      const pr = P('prsRate');
      // the line is the lightest NFL DTs' weight (10th pct) at 22: 11 of the 15 college DTs under it at the 2020-26
      // combines were used on the edge in the NFL, and the flag finds 11 of the 24 moves; the old pressure-rate paths
      // flagged 14 at 8 right and found 8 (scripts/cfb_move_backtest.mjs). Any real rush (20th pct+) is enough
      if (wp < SZ.DL.wt.p10 && ge(pr, 0.2) && ht >= SZ.EDGE.ht.p10 - 2)
        mv('EDGE', `edge weight at 22 (${sz}; NFL DTs: 10th pct ${Math.round(SZ.DL.wt.p10)} lb)${ge(pr, 0.6) ? `; ${r.prsRate}% pressure rate (${th(pr)} of DTs)` : ''}`);
    } else if (p.g === 'EDGE') {
      const pr = P('prsRate'), tk = P('tklSnap', perSnap('tkl'));
      // inside fit: DT weight by 22 (the lightest NFL DTs, 10th pct) without a top-15% rush: 4 of 4 such ends at the
      // 2020-26 combines were used inside, 4 of the 5 moves; the old paths found 1 (scripts/cfb_move_backtest.mjs)
      if (wp >= SZ.DL.wt.p10 && le(pr, 0.85) && fits('DL', ht, wp)) mv('DL', `DT weight by 22 (${sz}; NFL DTs: 10th pct ${Math.round(SZ.DL.wt.p10)} lb); ${r.prsRate}% pressure (${th(pr)}, <= 85th): 3-tech / 5-tech fit`);
      // off-ball fit: light for an edge even at 22
      else if (wp < SZ.EDGE.wt.p10 && le(pr, 0.35) && ge(tk, 0.55) && fits('LB', ht, wp)) mv('LB', `under NFL edge weight (${sz}); ${r.prsRate}% pressure (${th(pr)}): off-ball LB frame`);
      else if (wp < SZ.EDGE.wt.p10 - 8 && le(pr, 0.5) && fits('LB', ht, wp)) mv('LB', `LB weight at 22 (${sz}; NFL edges: 10th pct ${Math.round(SZ.EDGE.wt.p10)} lb); rush ${th(pr)}: off-ball / SAM fit`);
    } else if (p.g === 'LB') {
      const ps = P('prsSnap', perSnap('prs'));
      if (ge(ps, 0.8) && (r.prs || 0) >= 5 && ht >= SZ.EDGE.ht.p10 - 1 && wp >= SZ.EDGE.wt.p10 - 5) mv('EDGE', `edge frame (${sz}); ${r.prs} pressures (${th(ps)} of LBs per snap)`);
      else if (wp >= SZ.EDGE.wt.p25 && ht >= SZ.EDGE.ht.p25 && ge(ps, 0.65) && (r.prs || 0) >= 4) mv('EDGE', `edge size by 22 (${sz}); pressures per snap ${th(ps)} of LBs: SAM / stand-up edge fit`);
      // no LB-to-S paths: none of 133 linebackers at the 2020-26 combines was used at safety, and the flags missed 2 of 2
    } else if (p.g === 'S') {
      const cov = (r.tar ?? 0) >= 7 ? P('rtg') : null, mt = r.mt != null ? P('mt') : null, fi = P('fi'), tk = P('tklSnap', perSnap('tkl'));
      if (wp >= SZ.S.wt.p90 && ge(cov, 0.6) && le(mt, 0.5) && fits('LB', ht, wp)) mv('LB', `LB frame (${sz}); ${r.mt}% missed tackles; ${r.rtg} rating allowed: box / WILL fit`);
      else if (wp >= SZ.LB.wt.p10 - 3 && ge(tk, 0.7) && fits('LB', ht, wp)) mv('LB', `LB weight by 22 (${sz}; NFL LBs: 10th pct ${Math.round(SZ.LB.wt.p10)} lb); tackles per snap ${th(tk)}: WILL / big-nickel fit`);
      else if (wp <= SZ.S.wt.p25 && ht <= SZ.CB.ht.p90 && le(cov, 0.3) && ge(fi, 0.6)) mv('CB', `CB size (${sz}); ${r.rtg} rating allowed, ${r.fi}% forced incompletions: nickel / CB fit`);
      else if (wp <= SZ.S.wt.p10 && ht <= SZ.CB.ht.p90 && le(cov, 0.4)) mv('CB', `CB weight at 22 (${sz}; NFL safeties: 10th pct ${Math.round(SZ.S.wt.p10)} lb); coverage ${th(1 - cov)}: nickel fit`);
    } else if (p.g === 'CB') {
      const mt = r.mt != null ? P('mt') : null, tk = P('tklSnap', perSnap('tkl'));
      // tall corners whose coverage trails stay corners: 0 of 6 flagged by that path moved to safety at the 2025-26
      // combines (scripts/cfb_move_backtest.mjs). Only safety weight with a tackler's game is left
      if (wp >= SZ.S.wt.p50 && ge(tk, 0.6) && le(mt, 0.5) && fits('S', ht, wp))
        mv('S', `S weight by 22 (${sz}; NFL safeties: median ${Math.round(SZ.S.wt.p50)} lb); tackles per snap ${th(tk)}: S fit`);
    } else if (p.g === 'WR') {
      const yac = P('yac');
      if (ht >= 76 && wp >= 225 && le(yac, 0.45) && fits('TE', ht, wp + 10)) mv('TE', `TE frame (${sz}); ${r.yac} YAC (${th(yac)}): move-TE fit`);
      // both receivers used at TE from the 2020-26 combines were this size (2 of 3 flagged; the old cut at TE 25th
      // pct height found 1) (scripts/cfb_move_backtest.mjs)
      else if (ht >= SZ.TE.ht.p10 && wp >= SZ.TE.wt.p10 - 12 && fits('TE', ht, wp + 12)) mv('TE', `TE size by 22 (${sz}; NFL TEs: 10th pct ${ftIn(SZ.TE.ht.p10)}, ${Math.round(SZ.TE.wt.p10)} lb): move-TE / big-slot fit`);
    } else if (p.g === 'TE') {
      const rc = P('recPg', recPg);
      // light receiving tight ends stay tight ends: 0 of 11 flagged by a light-blocker path were used at WR, and
      // none of 127 TEs at the 2020-26 combines moved there. Only receiver weight is left
      if (wp < SZ.TE.wt.p10 - 10 && ge(rc, 0.5) && fits('WR', ht, wp)) mv('WR', `WR weight at 22 (${sz}; NFL TEs: 10th pct ${Math.round(SZ.TE.wt.p10)} lb); receiving ${th(rc)}: big-slot fit`);
    } else if (p.g === 'OL') {
      const tackle = /T$/.test(p.pfnPos || ''), pb = P('pbScore');
      if (tackle && ht < SZ.OT.ht.p10 && (r.rbScore ?? 0) - (r.pbScore ?? 0) >= 4) mv('IOL', `under NFL OT height (${sz}; 10th pct ${ftIn(SZ.OT.ht.p10)}); run block ${r.rbScore} vs pass block ${r.pbScore}: guard fit`);
      // 2 of 2 at the 2025-26 combines (the IOL 25th-pct weight floor this had missed one); 3 of the 6 tackles
      // 6-4 or shorter moved inside, against 6 of 46 taller ones
      else if (tackle && ht <= SZ.OT.ht.p10 && le(pb, 0.35) && wp >= SZ.IOL.wt.p10) mv('IOL', `guard build (${sz}; NFL tackles: 10th pct ${ftIn(SZ.OT.ht.p10)}); pass block ${th(pb)} at OT: guard fit`);
      // (no guard-to-tackle paths: none of 43 interior linemen at the 2025-26 combines played tackle; the old
      // flags went 0 for 4)
    } else if (p.g === 'QB') {
      // (RB: no move to WR. None of 175 backs at the 2020-26 combines was used at receiver, small receiving backs
      // included, and the old flags went 0 for 3)
      const ny = P('nypa'), ry = (r.ryds || 0) / Math.max(1, r.gp || 1);
      // a small runner moves whatever the passing: both QBs 6-0 and under 200 lb with 50+ rush yards a game at the
      // 2020-26 combines went to RB / WR (2 of 2, a small sample; the passing path below found neither)
      if (ry >= 50 && ht <= SZ.QB.ht.p10 - 1 && wp <= SZ.QB.wt.p10 - 12) mv('ATH', `${Math.round(ry)} rush yds a game; ${sz}, under NFL QB size (10th pct ${ftIn(SZ.QB.ht.p10)}, ${Math.round(SZ.QB.wt.p10)} lb): athlete (RB / WR) fit`);
      else if (ry >= 50 && le(ny, 0.25) && ht <= SZ.QB.ht.p10) mv('ATH', `${Math.round(ry)} rush yds a game; ${r.nypa} yds an attempt (${th(ny)}); ${ftIn(ht)}: athlete (RB / WR) fit`);
    }
    // the odds at each spot the model covers
    const m = MF[measured ? 'post' : 'pre'], fromM = from === 'G' || from === 'C' ? 'IOL' : from;
    let best = null;
    for (const to of MF.targets[fromM] || []) {
      const a = m.a[`${fromM}-${to}`]; if (a == null) continue;
      const fit = to === 'ATH' ? 0 : sizeFit(ht, wp, MF.from_[fromM], to);
      const was = played[to] || (to === 'IOL' && (played.G || played.C)), rec = (MF.hsAt[to] || []).includes(p.rec?.pos);
      const odds = 1 / (1 + Math.exp(-(a + m.b.flag * (rule?.to === to) + m.b.size * fit + m.b.hist * (was || rec ? 1 : 0))));
      const c = { to, odds, fit, was, rec };
      if (!best || odds > best.odds) best = c;
      const same = x => x.pos === to || (to === 'IOL' && (x.pos === 'G' || x.pos === 'C'));   // a guard or center has played inside
      if (odds >= MF.also && !multi.some(same)) multi.push({ pos: to, how: 'fits', odds: rd2(odds) });
      else if (odds >= MF.also) Object.assign(multi.find(same), { odds: rd2(odds) });
    }
    // a rule for a move the model can't score (LB to EDGE: a 3-4 outside backer lists as a linebacker; TE to WR, never
    // made at the 2020-26 combines) keeps the rule's flag, without odds
    if (rule && !(MF.targets[fromM] || []).includes(rule.to)) p.move = { to: rule.to, why: rule.why, odds: null };
    else if (best && best.odds >= MF.cut) {
      const to = best.to, nfl = MV_NAME[to] || to, own = MV_NAME[fromM] || fromM;
      const why = rule?.to === to ? rule.why
        : `frame closer to NFL ${nfl}s than ${own}s (${sz})`;
      const hist = best.was ? `; played there (${(played[to] || played.G || played.C).seasons.join(', ')})` : best.rec ? `; recruited as a ${p.rec.pos}` : '';
      p.move = { to, why: why + hist, odds: rd2(best.odds) };
    }
    p.multi = multi.length ? multi : null;
  }
  // sack conversion (sacks per pressure) doesn't repeat (season-to-season r ~0; pressure rate ~.5), so it's
  // context only: a pass rusher far above or below the average conversion is due to regress
  {
    const rush = players.filter(p => (p.g === 'EDGE' || p.g === 'DL') && (p.row?.prs ?? 0) >= 10);
    const avg = rush.reduce((a, p) => a + (p.row.sk || 0), 0) / Math.max(1, rush.reduce((a, p) => a + p.row.prs, 0));
    for (const p of rush) p.conv = { rate: (p.row.sk || 0) / p.row.prs, avg, sk: p.row.sk || 0, prs: p.row.prs };
  }
  // youth rarity by position: first-year share of the 150+ snap players
  const rare = {};
  {
    const play = players.filter(p => (p.snaps ?? 0) >= FV_RARE.snaps && p.cls);
    const pool = play.filter(p => p.cls.elig === 1).length / Math.max(1, play.length);
    for (const g of Object.keys(STARTERS)) {
      const grp = play.filter(p => p.g === g), sh = grp.filter(p => p.cls.elig === 1).length / Math.max(1, grp.length);
      rare[g] = Math.round(Math.max(FV_RARE.lo, Math.min(FV_RARE.hi, sh > 0 ? Math.sqrt(pool / sh) : FV_RARE.hi)) * 100) / 100;
    }
  }
  youthRarity = rare;
  // supporting cast (FV_CAST): cast z, the fitted context effect, and production over expectation
  if (!FCS) {
    const tz = q => q.on3?.grade != null && q.zOn3 != null ? q.zOn3 : -1;
    const byT = {};
    for (const q of players) if (q.tid && (q.snaps ?? 0) > 0) (byT[q.tid] ||= []).push(q);
    const pick = (ps, self, [g, n, how]) => {
      const xs = ps.filter(q => q.g === g && q !== self).sort((a, b) => (b.snaps ?? 0) - (a.snaps ?? 0)).slice(0, n).map(tz);
      return xs.length ? (how === 'max' ? Math.max(...xs) : xs.reduce((a, b) => a + b, 0) / xs.length) : -1;
    };
    castFit = {};
    for (const [g, [A, wa, B, wb]] of Object.entries(FV_CAST.spec)) {
      const grp = players.filter(p => p.g === g && p.tid && (p.snaps ?? 0) >= 100 && p.zPfn != null);
      const raw = grp.map(p => { const ps = byT[p.tid] || []; return wa * Math.max(...A.map(x => pick(ps, p, x))) + wb * Math.max(...B.map(x => pick(ps, p, x))); });
      const m = raw.reduce((a, b) => a + b, 0) / Math.max(1, raw.length), sd = Math.sqrt(raw.reduce((a, x) => a + (x - m) ** 2, 0) / Math.max(1, raw.length)) || 1;
      grp.forEach((p, i) => { p.castRaw = (raw[i] - m) / sd; });
      // OLS on [1, own talent, cast] over the graded regulars
      const fit = grp.filter(p => (p.snaps ?? 0) >= FV_CAST.snaps && p.on3?.grade != null && p.zOn3 != null);
      let b = [0, 0, 0], se = null;
      if (fit.length >= FV_CAST.min) {
        const X = fit.map(p => [1, p.zOn3, p.castRaw]), y = fit.map(p => p.zPfn);
        const xtx = [0, 1, 2].map(i => [0, 1, 2].map(j => X.reduce((a, r) => a + r[i] * r[j], 0))), xty = [0, 1, 2].map(i => X.reduce((a, r, k) => a + r[i] * y[k], 0));
        const inv = inv3(xtx);
        if (inv) {
          b = [0, 1, 2].map(i => inv[i].reduce((a, v, j) => a + v * xty[j], 0));
          const res = y.map((v, k) => v - X[k].reduce((a, x, j) => a + x * b[j], 0)), s2 = res.reduce((a, r) => a + r * r, 0) / Math.max(1, fit.length - 3);
          se = Math.sqrt(s2 * inv[2][2]);
        }
      }
      const wD = se ? 1 / se ** 2 : 0, wP = 1 / FV_CAST.priorSd ** 2;
      const post = Math.max(0, Math.min(FV_CAST.cap, (wD * b[2] + wP * FV_CAST.prior) / (wD + wP)));
      const rd = x => Math.round(x * 100) / 100;
      castFit[g] = { n: fit.length, a: rd(b[0]), talent: rd(b[1]), cast: rd(b[2]), se: se == null ? null : rd(se), post: rd(post) };
      for (const p of grp) {
        p.castZ = p.castRaw; p.castAdj = -FV_W.pfn * post * p.castRaw;
        // production over expectation, given his own talent grade and his cast (graded players only)
        p.prodOver = p.on3?.grade != null && p.zOn3 != null && se ? p.zPfn - (b[0] + b[1] * p.zOn3 + b[2] * p.castRaw) : null;
        const best = (byT[p.tid] || []).filter(q => q !== p && (g === 'QB' ? (q.g === 'WR' || q.g === 'TE') : g === 'RB' ? q.g === 'OL' : q.g === 'QB') && (q.snaps ?? 0) >= 60)
          .sort((x, y) => tz(y) - tz(x))[0];
        p.castBest = best ? best.name : null;
      }
    }
  }
  for (const p of players) {
    // the age term reads the age it was fit on (17.9 + years on campus, cfb_fv_refit.mjs), never the birthdate: what a real
    // date adds past the class read worse held out on 522 drafted final seasons (`--eval --agecheck`, t -1.56, 0 of 4 classes;
    // young side alone -0.24, old side -2.21; Dec 31 2026). The birthdate stays for the age shown
    const ageFit = p.cls ? 17.9 + p.cls.years : p.ageEst;
    const am = FV_AGE_POS[p.g] ?? 1, d = ageFit == null ? 0 : FV_AGE.pivot - ageFit;
    // youth is worth something when the player is already producing or graded as a top talent: the bonus
    // scales with the better of production and 0.6 x the talent grade; being old costs in full either way
    const gate = Math.min(1, Math.max(0, (Math.max(p.zPfn, 0.6 * (p.zOn3 ?? -1)) + 1) / 2.5));
    let a = (d * FV_AGE.perYear + (d > 0 ? FV_AGE.curveYoung : FV_AGE.curve) * d * Math.abs(d)) * am;
    p.ageZ = a > 0 ? Math.min(a, FV_AGE.capYoung * am) * gate : FV_AGE.oldScale * Math.max(a, -FV_AGE.capOld * am);
    // class: runway, first-year bonus, young for the class
    let c = 0;
    if (p.cls) {
      const runway = Math.max(0, Math.min(4, 5 - p.cls.years));
      c += FV_CLASS.perYear * (runway - 2.5) * (runway > 2.5 ? gate : 1);
      if (p.cls.elig === 1 && ((p.snaps ?? 0) >= FV_RARE.snaps || p.zPfn >= 0.3)) c += FV_CLASS.fr;
      if (p.age != null && FV_CLASS.youngForClass) c += FV_CLASS.youngForClass * clamp(17.9 + p.cls.years - p.age, 1) * (p.age < 17.9 + p.cls.years ? gate : 1);
    }
    p.classZ = c;
    p.sizeZ ??= 0; p.sosZ ??= 0; p.statZ ??= 0; p.snapZ ??= 0; p.hsZ ??= 0; p.breakZ ??= 0;
    // production counts less for players who were never blue-chips (backtest: tier = 22.5 + 3.2 prod +
    // 3.1 bluechip + 3.2 prod x bluechip, i.e. half as much); On3 and PFN partly re-rate them, so 0.75
    const blue = FCS || (p.rec?.stars ?? 0) >= 4 || p.on3?.grade != null;
    p.prodEff = p.zPfn * (blue || p.zPfn < 0 ? 1 : 1 - 0.25 * (FV_NONBLUE_POS[p.g] ?? 1));
    p.teamZ = clamp(FV_TEAM * (teamSp[p.tid] ?? 0), 0.15);
    p.talentTerm = FCS ? p.ctxZ : FV_W.on3 * p.zOn3;
    p.castAdj ??= 0; p.oeZ ??= 0;
    p.prodW = FV_W.pfn * (FV_PROD_POS[p.g] ?? 1);
    p.comp = p.talentTerm + p.prodW * p.prodEff + p.ageZ + p.classZ + p.snapZ + p.breakZ + p.sosZ + p.statZ + p.hsZ + p.teamZ + p.castAdj + p.oeZ;
  }
  // FCS move-up odds (FBS%): FCS_UP; a move-up candidate clears FCS_UP.flag (about 3x the base rate). The draft cap
  // is applied once Draft% is in (writeAll)
  if (FCS) {
    const extra = p => FCS_UP.conf * (p.lvl?.confZ ?? 0) + FCS_UP.hs * (p.hsRaw ?? -1);
    const mExtra = players.reduce((a, p) => a + extra(p), 0) / Math.max(1, players.length);
    for (const p of players) {
      const e = p.cls?.elig != null ? Math.max(1, p.cls.elig) : 3;
      const cl = e >= 5 ? 5 : e < 4 ? e : FCS_FIFTH && p.espn?.id ? (FCS_FIFTH.has(String(p.espn.id)) ? 5 : 4) : 'srPooled';
      const x = FCS_UP.c + (FCS_UP.prod + (cl === 5 ? FCS_UP.prod5th : 0)) * p.zPfn + FCS_UP.team * (p.lvl?.teamZ ?? 0) + FCS_UP.cls[cl] + (FCS_UP.pos[p.g] ?? 0) + extra(p) - mExtra;
      p.upOdds = 1 / (1 + Math.exp(-x)); p.moveUp = p.upOdds >= FCS_UP.flag;
    }
  }
  // the composite as a rank-normal score within the position (every position the same shape, honest
  // tails), shifted by position strength: a position whose top players grade lower on On3's one scale
  // gets fewer high grades (FV_POS_STRENGTH of the gap). Then expected talent = r * z, where r is the
  // composite's validity, and its percentile sets an expected rank for the scarcity tiers.
  const topTalent = {};
  for (const g of Object.keys(STARTERS)) {
    const top = players.filter(p => p.g === g && p.zGrade != null).map(p => p.zGrade).sort((a, b) => b - a).slice(0, 5 * STARTERS[g]);
    topTalent[g] = top.reduce((a, b) => a + b, 0) / Math.max(1, top.length);
  }
  const avgTop = Object.values(topTalent).reduce((a, b) => a + b, 0) / Object.keys(topTalent).length;
  const posShift = {};
  for (const g of Object.keys(STARTERS)) {
    const grp = players.filter(p => p.g === g).sort((a, b) => b.comp - a.comp), N = grp.length;
    // standardized, not ranked: a player far ahead of the next one (a Jeremiah Smith) keeps the gap
    const m0 = grp.reduce((a, q) => a + q.comp, 0) / N, sd0 = Math.sqrt(grp.reduce((a, q) => a + (q.comp - m0) ** 2, 0) / N) || 1;
    // FCS takes the FBS position-strength shift (a property of the position, not the division)
    const shift0 = FCS ? other?.posShift?.[g] ?? 0 : FV_POS_STRENGTH * (topTalent[g] - avgTop), r = FV_RELIABILITY[g];
    // one NFL scarcity scale for both divisions: expected talent t in FBS units (an FCS player's is
    // FCS_TR.off + slope x r x z), ranked against FBS talent ~ N(0, 1) and FCS talent ~ N(off, slope^2)
    const nFbs0 = FCS ? other?.n?.[g] ?? 0 : N, nFcs0 = FCS ? N : other?.n?.[g] ?? 0;
    NORM_LIVE[div][g] = { m: m0, sd: sd0, shift: shift0, nFbs: nFbs0, nFcs: nFcs0 };
    // the frozen reference population (NORM_FILE) when there is one: the grade is then a fixed function of the composite
    const fz = NORM?.[div]?.[g];
    const m = fz?.m ?? m0, sd = fz?.sd ?? sd0, shift = fz?.shift ?? shift0, nFbs = fz?.nFbs ?? nFbs0, nFcs = fz?.nFcs ?? nFcs0;
    posShift[g] = shift;
    // FCS talent in FBS units: a split normal at off (sd slope above, 1 below)
    const fcsAbove = t => t >= FCS_TR.off ? 0.5 * 2 * (1 - phi((t - FCS_TR.off) / FCS_TR.slope)) : 1 - phi(t - FCS_TR.off);
    const rankAt = t => nFbs * (1 - phi(t)) + nFcs * fcsAbove(t);
    grp.forEach((p, i) => {
      p.compZ = (p.comp - m) / sd + shift;
      p.talentT = FCS ? FCS_TR.off + (p.compZ > 0 ? FCS_TR.slope : 1) * r * p.compZ : r * p.compZ;
      const expRank = Math.max(0.5, rankAt(p.talentT));
      p.fvBase = fvFromRank(expRank / FV_COHORTS, g, (nFbs + nFcs) / FV_COHORTS);
      // after the scarcity grade: NFL frame, and time spent in college: -FV_YEARS_W per year past three, twice that
      // at QB and S (each extra year at the same draft slot costs ~0.8-2 tiers in the backtest, but age and runway
      // already sit in the composite). Halved Oct 25 2026 (scripts/cfb_fv_refit.mjs --wide --target, 2015-24 drafts one
      // class held out): within-position Spearman t 5.5 (10/10 classes) on NFL AV and 1.9 on WAR, Pearson t 4.1 / 2.5;
      // dropping it entirely ranks as well but over-grades 6th-year players, half keeps every years-on-campus band
      // calibrated (5th years were under-graded: .115 promised vs .192 AV a season realized; now .151)
      p.frameFV = Math.round(frameFV(p) * 10) / 10;
      // in-position height (scripts/cfb_frame.mjs heightFV): measured height at the spot he projects to
      p.htFV = Math.round(heightFV(g, p.move?.to || g, p.meas?.ht, CAL.size) * 10) / 10;
      const extra = Math.max(0, (p.cls?.years ?? 3) - 3);
      p.yearsFV = -FV_YEARS_W * extra * (g === 'QB' || g === 'S' ? 2 : 1);
      // fvx: the unrounded grade, carried through every adjustment below; it breaks ties within a displayed FV
      p.fvx = Math.max(20, Math.min(80, p.fvBase + p.frameFV + p.htFV + p.yearsFV));
      p.fv = Math.round(p.fvx);
      // the grade's steps for the FV inputs dropdown (fvSteps at write: + the 20-80 limits, mean outcome, returns)
      p.fvs = [['g', p.fvBase], ['fr', p.frameFV], ...(p.htFV ? [['ht', p.htFV]] : []), ['yr', p.yearsFV]];
      p.posRank = i + 1;
    });
  }
  // scouting consensus (draft-eligible prospects on PFN's industry board): FV moves toward the grade
  // the consensus rank implies, by CONS_W x sqrt(share of the seven boards that rank him)
  const byName = {};
  for (const p of players) (byName[norm(p.name)] ||= []).push(p);
  const divTeams = new Set(players.map(p => p.tid).filter(Boolean)), otherTeams = new Set(other?.tids || []);
  for (const c of consensus || []) {
    const cands = byName[norm(c.name)] || [], tid = idx.resolve(c.school);
    // a unique name stands in for a school that doesn't resolve, never for a school in the other division
    const p = cands.find(q => q.tid === tid) || (cands.length === 1 && (!tid || !divTeams.has(tid)) && !otherTeams.has(tid) ? cands[0] : null) || variant(players.filter(q => q.tid === tid), c.name);
    if (!p || p.fv == null) continue;
    const n = Object.keys(c.ranks || {}).length, w = CONS_W * Math.sqrt(Math.min(n, CONS_BOARDS) / CONS_BOARDS), cf = consFV(c.avg);
    p.cons = { rank: c.rank, avg: c.avg, med: c.med ?? null, n, fv: Math.round(cf) };
    p.fvModel = p.fv; p.consAdj = Math.round((cf - p.fv) * w * 10) / 10;
    const fv0 = p.fvx;
    p.fvx = Math.max(20, Math.min(80, p.fvx + (cf - p.fvx) * w));
    p.fvs?.push(['cs', Math.round((p.fvx - fv0) * 100) / 100]);
    p.fv = Math.round(p.fvx);       // from the exact grade, not the rounded one (55.46 showed 56, 54.32 showed 55)
  }
  // health (data/cfb_injuries.json): out for the season costs FV_HEALTH
  for (const p of players) {
    const i = (health[p.tid] || []).find(x => norm(x.name) === norm(p.name));
    p.inj = i?.status || null; p.healthFV = 0;
    if (p.fv != null && i && /season/i.test(i.status)) {
      p.healthFV = /acl|achilles|reconstruct|torn/i.test(i.detail || '') ? FV_HEALTH.major : FV_HEALTH.season;
      const fv0 = p.fvx;
      p.fv = Math.max(20, p.fv + p.healthFV); p.fvx = Math.max(20, p.fvx + p.healthFV);
      p.fvs?.push(['hl', Math.round((p.fvx - fv0) * 100) / 100]);
    }
  }
  // riser: a draft-eligible prospect the model grades well above the consensus boards (RISER.gap FV over
  // the grade his consensus rank implies), or a 55+ the boards don't rank at all
  const consLoaded = (consensus || []).length >= 50;
  for (const p of players) {
    const draft = (p.cls?.years ?? 0) >= 3;
    p.riser = !!(p.fv != null && draft && (p.cons ? p.fvModel - p.cons.fv >= RISER.gap : consLoaded && p.fv >= RISER.unranked));
    p.riserWhy = p.riser ? (p.cons ? `model ${p.fvModel} FV vs consensus ${p.cons.fv} (#${p.cons.rank})` : 'unranked on consensus boards') : null;
  }
  // stars: hand-picked favourites, the ARKLIST (data/arklist.json, college-football)
  const stars = new Set([...(manual.stars || []), ...(ARKLIST['college-football'] || [])]);
  for (const p of players) p.star = stars.has(`${p.name}|${p.team}`) || stars.has(p.name);
  // position rank by the final grade (the composite breaks ties)
  for (const g of Object.keys(STARTERS)) players.filter(p => p.g === g && p.fv != null)
    .sort((a, b) => b.fv - a.fv || (b.fvx ?? b.fv) - (a.fvx ?? a.fv) || b.comp - a.comp).forEach((p, i) => { p.posRank = i + 1; });
  if (!FCS) posStrength = Object.fromEntries(Object.entries(topTalent).map(([g, v]) => [g, Math.round((v - avgTop) * 100) / 100]));
  for (const p of players) {
    if (p.fv == null) p.fv = null;                  // ATH: no NFL position to grade against yet
    // "+" removed (Oct 31 2026): the old rule (On3 z >= 1.5, age <= 20.5, On3 z - production z >= .75) failed held out
    // on the 2019-23 boards (5,769 rows, 247 pedigree in On3's place, class out): star odds beyond the FV t -.71 (55+),
    // -.34 (60+), 2/5 and 1/5 classes; no threshold variant passes. A "+" returns only with a signal that passes.
    // plus stays false for older readers
    p.plus = false;
  }
  // FV as a distribution (scripts/fv_dist.mjs, data/fv_dist.json): the odds of each outcome tier around the final
  // grade, its 80% range (p.fvd, the scouting report's FV outlook) and the expected NFL AV a season over the tiers
  // (p.eav), which xNIL can price on (nilFit.valueTest 'ev') and team talent sums
  for (const p of players) {
    const d = p.fvx != null && p.g !== 'K' && p.g !== 'P' ? fvDist('cfb', p.fvx, cfbZ({ pos: p.g, years: p.cls?.years ?? null, cls: p.cls?.label, noRec: !p.rec, cons: !!p.cons, fv: p.fvx })) : null;
    p.fvd = fvdOf(d); p.eav = d?.ev != null ? Math.round(d.ev * 1000) / 1000 : null;
  }
  // season AV (scripts/cfb_av.mjs): each FBS player's worth to his team this season, p.sav (AV a season), and
  // p.war (college WAR); set here so xNIL below can price on-field value with it. FCS players get p.war only
  seasonAv(players, p => p.g, { warOnly: div === 'FCS' });

  // NIL, three numbers (FCS players priced off the FBS fit, see the FCS block below), all fitted to On3's NIL valuations (~270
  // players, the top of the market) with ridge regressions on log(valuation):
  //   yNIL (year NIL): what he was likely paid going into the season. Only what was known before it: last
  //     seasons' production (the Marcel blend without this season), On3 grade, 247 recruiting rating,
  //     position, QB x production, the prior-season playing time. Pay comes out of a program's budget, so
  //     each program splits one: its reported roster budget (data/nil_budgets.json: the 68 power-conference programs,
  //     $10M to $52M, mean $27M) or, without one, ~$3M in the Group of Five (~$20M for an unlisted Power 4 program),
  //     tilted by roster talent (x e^(.3 z)); shares follow e^(XNIL.k x index)
  //   xNIL (expected NIL): what he's worth on the open market now, wherever he plays: on-field value (the
  //     expected AV at this season's FV, and playing time) at his position's market price, program held out.
  //     On3's prices alone barely move with FV once position and program are known (+18% per 10 FV), so
  //     they set position prices only, and the FV scale sets value. Two markets (Power 4, Group of Five), each priced off its own programs' total pay;
  //     a G5 player good enough to start at P4 is priced in the P4 market, as the portal would
  //   zNIL = xNIL - yNIL: value gained (or lost) since the season's pay was set. Summed by team it measures
  //     development: how much a staff grew its roster's market value
  {
    // Power 4 and Notre Dame (ESPN 87), not the other FBS independents (UConn), as cfb_model.mjs isP4 and the coach tier
    const P4C = new Set(['SEC', 'Big Ten', 'Big 12', 'ACC']), P4 = { has: (conf, tid) => P4C.has(conf) || String(tid) === '87' };
    const posList = Object.keys(STARTERS), dummies = p => posList.slice(1).map(g => (p.g === g ? 1 : 0));
    // ridge on log(On3 NIL); returns the coefficient vector
    const ridge = (X, y, lam = 0.5) => {
      const k = X[0].length;
      const A = Array.from({ length: k }, (_, i) => Array.from({ length: k }, (_, j) => X.reduce((a, r) => a + r[i] * r[j], 0) + (i === j && i ? lam : 0)));
      const bv = Array.from({ length: k }, (_, i) => X.reduce((a, r, n) => a + r[i] * y[n], 0));
      for (let c = 0; c < k; c++) {           // Gauss-Jordan
        const piv = A[c][c] || 1e-9;
        for (let j = c; j < k; j++) A[c][j] /= piv; bv[c] /= piv;
        for (let r = 0; r < k; r++) if (r !== c) { const f = A[r][c]; for (let j = c; j < k; j++) A[r][j] -= f * A[c][j]; bv[r] -= f * bv[c]; }
      }
      return bv;
    };
    const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
    // preseason features (yNIL)
    const preF = p => { const z = p.zPre ?? 0; return [1, z, z * z, P4.has(p.conf, p.tid) ? 1 : 0, ...dummies(p), p.g === 'QB' ? z : 0,
      Math.min(1, (p.marcelPreW ?? 0) / 1500), ((p.on3?.grade ?? 85) - 90) / 5, p.rec?.rating != null ? (p.rec.rating - 0.85) / 0.04 : -1]; };
    // worth-now features (xNIL); slot 3 is the Power 4 control, zeroed when pricing
    const nowF = (p, p4 = P4.has(p.conf, p.tid) ? 1 : 0) => { const f = (p.fv - 50) / 10; return [1, f, f * f, p4, ...dummies(p), p.g === 'QB' ? f : 0, Math.min(1, (p.playSnaps ?? 0) / 250)]; };
    const train = players.filter(p => p.fv != null && p.on3?.nil > 0);
    if (!FCS && train.length > 50) {
      // the fits' target: On3's valuation, moved toward a reported deal from the last year (On3 follows reports months later)
      const y = train.map(p => { const d = dealNow(p); return Math.log(p.on3.nil) + (d ? XNIL.deal * Math.log(d.amount / p.on3.nil) : 0); });
      const bPre = ridge(train.map(preF), y), bNow = ridge(train.map(p => nowF(p)), y);
      const byTeam = {};
      for (const p of players) if (p.fv != null && p.tid) (byTeam[p.tid] ||= []).push(p);
      // roster talent: mean On3 talent z of each team's projected starters, as z across FBS
      const tal = Object.fromEntries(Object.entries(byTeam).map(([tid, ps]) => {
        const st = [];
        for (const [g, n] of Object.entries(STARTERS)) st.push(...ps.filter(p => p.g === g).sort((a, b) => b.zOn3 - a.zOn3).slice(0, n));
        return [tid, st.reduce((a, p) => a + p.zOn3, 0) / Math.max(1, st.length)];
      }));
      const tv = Object.values(tal), tm = tv.reduce((a, b) => a + b, 0) / tv.length, tsd = Math.sqrt(tv.reduce((a, b) => a + (b - tm) ** 2, 0) / tv.length) || 1;
      let pool = 0;
      for (const [tid, ps] of Object.entries(byTeam)) {
        const rep = NIL_BUDGET[ps[0].team];     // reported budget, $M low and high
        const budget = (1 - (NIL_BENCH[`FBS|${ps[0].team}`] || 0)) * (rep ? (rep[0] + rep[1]) / 2 * 1e6 : (P4.has(ps[0].conf, ps[0].tid) ? XNIL.p4 : XNIL.g5) * Math.exp(XNIL.tilt * (tal[tid] - tm) / tsd));
        const w = ps.map(p => Math.exp(XNIL.k * dot(preF(p), bPre) + posPay(p.g))), sw = w.reduce((a, b) => a + b, 0);
        // a reported deal for this season: his share moves toward it, his teammates split the rest
        const raw = w.map(x => budget * x / sw), fix = ps.map((p, i) => { const d = dealOf(p); return d && d.season === SEASON ? raw[i] * (d.amount / raw[i]) ** XNIL.deal : null; });
        const fs_ = fix.reduce((a, x) => a + (x || 0), 0), rs = raw.reduce((a, x, i) => a + (fix[i] == null ? x : 0), 0), sc = fs_ < budget && rs > 0 ? (budget - fs_) / rs : 1;
        ps.forEach((p, i) => { p.ynil = Math.round((fix[i] != null && sc !== 1 ? fix[i] : raw[i] * sc) / 1000) * 1000; pool += p.ynil; });
      }
      // two markets, each sharing its own programs' total pay (yNIL) by worth: Power 4 and Group of Five. A G5
      // player good enough to start at P4 (FV at or above the median P4 projected starter at his position) is
      // priced on the P4 curve, as the portal would
      const all = Object.values(byTeam).flat(), isP4 = p => P4.has(p.conf, p.tid);
      const fvP4 = {};                         // per position: the median FV of P4 projected starters
      for (const [g, n] of Object.entries(STARTERS)) {
        const st = [];
        for (const [tid, ps] of Object.entries(byTeam)) if (isP4(ps[0])) st.push(...ps.filter(p => p.g === g).sort((a, b) => b.fv - a.fv).slice(0, n).map(p => p.fv));
        st.sort((a, b) => a - b); fvP4[g] = st[Math.floor(st.length / 2)] ?? 50;
      }
      // worth = position price (the fit's position and QB terms: what the market pays a QB over a guard at the
      // same grade) x on-field value: expected NFL AV a season at his FV (avOf, the FV scale's own value
      // curve) plus a floor (AV at FV 30) so a depth player is worth something, x playing time (half for
      // being on the roster, half for snaps)
      const mkt = p => isP4(p) || p.fv >= (fvP4[p.g] ?? 99) ? 'p4' : 'g5';
      const posTerm = p => { const v = nowF(p, 0); return dot(v.slice(4, 4 + posList.length - 1), bNow.slice(4, 4 + posList.length - 1)) + (p.g === 'QB' ? bNow[4 + posList.length - 1] * (p.fv - 50) / 10 : 0) + posPay(p.g); };
      // on-field value, three candidates, kept by fit to On3's valuations (log RMSE, players with an On3 value):
      //   fv:      expected NFL AV at his FV x playing time (above)
      //   sav:     this season's college AV (p.sav, scripts/cfb_av.mjs) rescaled to the avOf units, falling back to
      //            avOf(FV) without one, x playing time
      //   savRaw:  the same without the playing-time factor (season AV already counts the snaps)
      const play = p => 0.5 + 0.5 * Math.min(1, (p.playSnaps ?? 0) / 250);
      const withSav = all.filter(p => p.sav != null && p.sav > 0);
      const savK = withSav.length > 50 ? withSav.reduce((a, p) => a + avOf(p.fv), 0) / withSav.reduce((a, p) => a + p.sav, 0) : null;
      const avNow = p => (savK != null && p.sav != null ? savK * Math.max(0, p.sav) : avOf(p.fv));
      //   ev:      expected NFL AV a season over the FV distribution's tiers (p.eav) x playing time
      const VALUE = { fv: p => (avOf(p.fv) + avOf(30)) * play(p), sav: p => (avNow(p) + avOf(30)) * play(p), savRaw: p => avNow(p) + avOf(30),
        ev: p => ((p.eav ?? avOf(p.fv)) + avOf(30)) * play(p) };
      // each pool is its programs' pay (by program); its normaliser sums the players priced in that market (mkt: a G5
      // player at P4 starter level is paid from the P4 pool), so each pool is spent exactly
      const pools = { p4: 0, g5: 0 }; for (const p of all) pools[isP4(p) ? 'p4' : 'g5'] += p.ynil;
      const curveOf = (vf, a = 1) => { const z = { p4: 0, g5: 0 }, w = p => Math.exp(posTerm(p)) * vf(p) ** a;
        for (const p of all) z[mkt(p)] += w(p); return p => pools[mkt(p)] * w(p) / z[mkt(p)]; };
      const fitSet = train.filter(p => p.ynil != null);
      const sse = pr => fitSet.reduce((e, p) => e + (Math.log(p.on3.nil) - Math.log(pr(p))) ** 2, 0);
      const valueTest = Object.fromEntries(Object.entries(VALUE).map(([k, vf]) => [k, Math.round(Math.sqrt(sse(curveOf(vf)) / fitSet.length) * 1000) / 1000]));
      const valueKey = savK == null ? 'fv' : Object.keys(valueTest).reduce((a, b) => (valueTest[b] < valueTest[a] ? b : a));
      const val = new Map(all.map(p => [p, { pos: posTerm(p), v: VALUE[valueKey](p) }]));
      const curve = a => curveOf(p => val.get(p).v, a);
      // linear in value ($ per AV, so $ per college WAR: nilFit.perWar): fitting the exponent to On3 drives it to the floor (On3's
      // prices ignore grade), which would make xNIL another estimate of pay. On3 is kept as a diagnostic
      const kNow = 1, pr = curve(kNow);
      const best = sse(pr);
      // yNIL against On3's valuations (the fit's own target): mean and SD of log(yNIL / On3), the hover range on yNIL
      const yl = fitSet.map(p => Math.log(p.ynil / p.on3.nil)), yMu = yl.reduce((a, b) => a + b, 0) / yl.length;
      const ySd = Math.sqrt(yl.reduce((a, b) => a + (b - yMu) ** 2, 0) / yl.length);
      // a deal reported in the last year is a market price for him: xNIL moves toward it, the rest of his market keeps the pool whole
      { const x0 = new Map(all.map(p => [p, pr(p)])), adj = new Map(), moved = { p4: 0, g5: 0 }, was = { p4: 0, g5: 0 }, sum = { p4: 0, g5: 0 };
        for (const p of all) { const d = dealNow(p, asof), x = x0.get(p); sum[mkt(p)] += x; if (d && x > 0) { const v = x * (d.amount / x) ** XNIL.deal; adj.set(p, v); moved[mkt(p)] += v; was[mkt(p)] += x; } }
        const sc = m => (sum[m] - was[m] > 0 && sum[m] > moved[m] ? (sum[m] - moved[m]) / (sum[m] - was[m]) : 1);
        for (const p of all) { p.xnil = Math.round((adj.get(p) ?? x0.get(p) * sc(mkt(p))) / 1000) * 1000; p.znil = p.xnil - p.ynil; p.nilMkt = mkt(p); } }
      // the FBS curves for the FCS build: worth weight sums by market, pools, starter lines, coefficients
      const fvG5 = {};
      for (const [g, n] of Object.entries(STARTERS)) {
        const st = [];
        for (const ps of Object.values(byTeam)) if (!isP4(ps[0])) st.push(...ps.filter(p => p.g === g).sort((a, b) => b.fv - a.fv).slice(0, n).map(p => p.fv));
        st.sort((a, b) => a - b); fvG5[g] = st[Math.floor(st.length / 2)] ?? 40;
      }
      const zs = { p4: 0, g5: 0 }; for (const p of all) { const x = val.get(p); zs[mkt(p)] += Math.exp(x.pos) * x.v; }
      nilMarket = { bPre, bNow, fvP4, fvG5, pools, zs, valueKey, savK, price: { p4: pools.p4 / zs.p4, g5: pools.g5 / zs.g5 } };
      // perWar: the market's price of one college WAR a season (a position-average player), P4 and G5
      nilFit = { n: train.length, yN: yl.length, yBias: Math.round(yMu * 100) / 100, ySd: Math.round(ySd * 100) / 100, value: valueKey, perWar: { p4: Math.round(pools.p4 / zs.p4 / CWAR_PER_AV / 1000) * 1000, g5: Math.round(pools.g5 / zs.g5 / CWAR_PER_AV / 1000) * 1000 }, valueTest, savN: withSav.length, pool: Math.round(pool), fvP4, kNow: Math.round(kNow * 100) / 100, rmseLog: Math.round(Math.sqrt(best / train.length) * 100) / 100,
        pos: XNIL.pos, pre: bPre.map(x => Math.round(x * 1000) / 1000), now: bNow.map(x => Math.round(x * 1000) / 1000) };
    }
  }

  // FCS NIL, from the FBS fit (On3 values no FCS players). yNIL: each FCS program splits XNIL.fcs (tilted by
  // its SRS) by the FBS preseason index. xNIL: worth (position price x on-field value, as in FBS) in the
  // market he could play in: an FCS player at or above the median G5 starter's FV at his position is priced on
  // the G5 curve (P4 starter's FV: P4 curve), as a move-up would be paid; everyone else shares the FCS pool
  // (the yNIL total) by worth. The discount is the budgets: an FCS dollar pool is ~1/8 of a G5 program's
  if (FCS && nilMarket) {
    const { bPre, bNow, fvP4, fvG5, pools, zs, valueKey, savK } = nilMarket, posList = Object.keys(STARTERS), nd = posList.length - 1;
    const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0), dummies = p => posList.slice(1).map(g => (p.g === g ? 1 : 0));
    const preF = p => { const z = p.zPre ?? 0; return [1, z, z * z, 0, ...dummies(p), p.g === 'QB' ? z : 0,
      Math.min(1, (p.marcelPreW ?? 0) / 1500), -1, p.rec?.rating != null ? (p.rec.rating - 0.85) / 0.04 : -1]; };
    const posTerm = p => dot(dummies(p), bNow.slice(4, 4 + nd)) + (p.g === 'QB' ? bNow[4 + nd] * (p.fv - 50) / 10 : 0) + posPay(p.g);
    // the same on-field value the FBS fit kept (nilFit.value)
    const avNow = p => (valueKey === 'ev' ? p.eav ?? avOf(p.fv) : valueKey !== 'fv' && savK != null && p.sav != null ? savK * Math.max(0, p.sav) : avOf(p.fv));
    const worth = p => Math.exp(posTerm(p)) * (avNow(p) + avOf(30)) * (valueKey === 'savRaw' ? 1 : 0.5 + 0.5 * Math.min(1, (p.playSnaps ?? 0) / 250));
    const byTeam = {};
    for (const p of players) if (p.fv != null && p.tid) (byTeam[p.tid] ||= []).push(p);
    let pool = 0;
    for (const ps of Object.values(byTeam)) {
      const budget = (1 - (NIL_BENCH[`FCS|${ps[0].team}`] || 0)) * XNIL.fcs * Math.exp(XNIL.tilt * (ps[0].lvl?.teamZ ?? 0));
      const w = ps.map(p => Math.exp(XNIL.k * dot(preF(p), bPre) + posPay(p.g))), sw = w.reduce((a, b) => a + b, 0);
      ps.forEach((p, i) => { p.ynil = Math.round(budget * w[i] / sw / 1000) * 1000; pool += p.ynil; });
    }
    const all = Object.values(byTeam).flat(), mkt = p => p.fv >= (fvP4[p.g] ?? 99) ? 'p4' : p.fv >= (fvG5[p.g] ?? 99) ? 'g5' : 'fcs';
    // a move-up's price is only collected if he transfers up, so it's discounted (XNIL.fcsMove), never below his FCS
    // price. Both prices are per unit of worth, so a whole move-up market is paid from the FCS pool when its price is
    // the lower: zf sums everyone paid from that pool (fixed point; adding a market only lowers the FCS price)
    const upPrice = m => XNIL.fcsMove * pools[m] / zs[m], fromFcs = new Set(['fcs']);
    let zf;
    for (;;) {
      zf = all.filter(p => fromFcs.has(mkt(p))).reduce((a, p) => a + worth(p), 0) || 1;
      const add = ['g5', 'p4'].filter(m => !fromFcs.has(m) && upPrice(m) <= pool / zf);
      if (!add.length) break;
      add.forEach(m => fromFcs.add(m));
    }
    for (const p of all) {
      const m = mkt(p), xf = pool * worth(p) / zf, x = fromFcs.has(m) ? xf : Math.max(xf, upPrice(m) * worth(p));
      p.xnil = Math.round(x / 1000) * 1000; p.znil = p.xnil - p.ynil; p.nilMkt = m;
    }
    nilMarket.price.fcs = pool / zf;    // $ per unit of worth in the FCS pool (the team builder reprices move-ups)
  }

  // the headline FV at the mean outcome: everything above ran on the grade, which stays as fvg (the
  // distribution reads it; the mock, Draft% and the recruit fit are on its scale); fv and fvx from here on are the mean
  // of the FV distribution, the expected outcome (AV check: the mean averages .454 AV a season vs .469 realized, the
  // grade .529)
  for (const p of players) if (p.fvx != null) atMean(p, cfbZ({ pos: p.g, years: p.cls?.years ?? null, cls: p.cls?.label, noRec: !p.rec, cons: !!p.cons, fv: p.fvx }));
  // return production (Noah, Nov 2 2026; scripts/research/st_value/cfb_fv_ret_test.py -> data/cfb_fv_returns.json): kick
  // and punt return yards over expected from the catch spot, shrunk (KR 36, PR 20 returns), career to date, a team game
  // in the seasons he returned (this one counted by the weeks played), held to [-2, 4]. RB and WR: realized NFL AV a
  // season beyond FV rises beta (.185) per unit, held out by draft class 2015-23 (t 3.4, 8 of 9 classes, forward 6 of
  // 6, top 32 AV 2.20 -> 2.26; raw return averages failed Oct 31, the catch spot is the difference). The lift is the FV that
  // gain buys: on realized RB/WR AV at FV 20-30, on the board's AV map above. CB and S return too but have no graded
  // history to test on
  { let R = null, S = null;
    try { R = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'cfb_ret_fv.json'), 'utf8')); S = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_fv_returns.json'), 'utf8')).ship; } catch { /* no file: no term */ }
    if (R && S) {
      // AV a season by FV: realized RB/WR at 20-30 (S.avReal), the board's map past the last knot
      const K = S.avReal, kf = K.at(-1)[0], ka = K.at(-1)[1];
      const avAt = f => { if (f >= kf) return ka + avOf(f) - avOf(kf); if (f <= K[0][0]) return K[0][1];
        for (let i = 1; i < K.length; i++) if (f <= K[i][0]) return K[i - 1][1] + (K[i][1] - K[i - 1][1]) * (f - K[i - 1][0]) / (K[i][0] - K[i - 1][0]); };
      const fvOfAv = a => { let lo = 20, hi = 80; for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (avAt(m) < a) lo = m; else hi = m; } return (lo + hi) / 2; };
      const frac = Math.min(1, (R.week || 12) / S.gamesPerSeason);
      for (const p of players) {
        if (!S.pos.includes(p.g) || p.fvx == null || !p.espn?.id) continue;
        const x = R.p[p.espn.id]; if (!x) continue;
        const [kr, kry, pr, pry, ns, cur] = x;
        const seasons = Math.max(1, ns - (cur ? 1 - frac : 0));
        const retY = (kry / (kr + S.k.kr) * kr + pry / (pr + S.k.pr) * pr) / (S.gamesPerSeason * seasons);
        const c = Math.max(S.clip[0], Math.min(S.clip[1], retY));
        const d = fvOfAv(avAt(p.fvx) + S.beta * c) - p.fvx;
        p.retY = Math.round(retY * 100) / 100; p.retN = kr + pr;
        if (!isFinite(d) || Math.abs(d) < 0.05) continue;
        p.retFV = Math.round(d * 100) / 100;
        p.fvx = Math.max(20, Math.min(80, p.fvx + d)); p.fv = Math.round(p.fvx);
      }
      // Returner badge (Nov 2 2026): the tier of the same career return yards over expected that feeds FV above
      // (RB / WR, 10+ returns), so the badge shows the tested driver, not a second term
      const pool = players.filter(p => S.pos.includes(p.g) && p.retY != null && p.retN >= 10);
      const srt = pool.map(p => p.retY).sort((a, b) => a - b);
      if (srt.length >= 20) for (const p of pool) {
        const pc = (srt.filter(v => v < p.retY).length + 0.5 * srt.filter(v => v === p.retY).length) / srt.length;
        const t = BADGE_TIERS.find(([, q]) => pc >= q);
        if (!t) continue;
        p.badges = (p.badges || []).concat([{ k: 'ret', name: 'Returner', tier: t[0], pct: Math.round(100 * pc), v: p.retY, stat: 'career return yards over expected a team game' }]);
        p.badges.sort((a, b) => ({ platinum: 4, gold: 3, silver: 2, bronze: 1 })[b.tier] - ({ platinum: 4, gold: 3, silver: 2, bronze: 1 })[a.tier] || b.pct - a.pct);
      }
    }
  }
  // one row per graded player; the board is the subset that meets a board rule
  const r1 = x => Math.round(x * 10) / 10, r2 = x => Math.round(x * 100) / 100;
  const rows = [];
  for (const p of players) {
    const on3g = p.on3?.grade ?? null;
    const fr = p.cls ? p.cls.elig === 1 : false;
    const avg = p.pfn != null && on3g != null ? (p.pfn + on3g) / 2 : null;
    const why = [];
    if (p.pfn != null && p.pfn >= RULES.pfn) why.push('pfn');
    if (on3g != null && on3g >= RULES.on3) why.push('on3');
    if (avg != null && avg >= RULES.avg) why.push('avg');
    if (fr && on3g != null) why.push('fr-on3');
    if (fr && p.pfn != null && p.pfn >= RULES.frPfn) why.push('fr-pfn');
    const m = manual.players?.[`${p.name}|${p.team}`] || manual.players?.[p.name] || {};
    rows.push({
      name: p.name, pos: p.g, spot: olSpot(p.pfnPos || (p.on3?.pos && p.on3.pos !== p.g ? p.on3.pos : null)),   // OL: OT / G / C, not the side
      team: p.team, tid: p.tid || null, logo: p.logo, color: p.color, conf: p.conf, div: p.div,
      cls: p.cls?.label ?? null, elig: p.cls?.elig ?? null, rs: !!p.cls?.label?.startsWith('RS'),
      age: p.age, ageEst: p.age == null && p.ageEst != null ? r1(p.ageEst) : null, dob: p.dob,
      ht: p.espn?.ht?.replace(/[' "]+/g, '-').replace(/-$/, '') || p.on3?.ht || null, wt: p.espn?.wt || p.on3?.wt || null,
      // measured (scripts/cfb_measure.mjs mz): [ht to a quarter inch, wt, BMI, group, ESPN ht, wt, 247 class, ht, wt, On3 ht, wt]
      mz: p.meas?.mz ?? null,
      pfn: p.pfn, pfnLabel: p.label, snaps: p.snaps, gp: p.gp,
      on3: on3g, on3Rank: p.on3?.overallRank ?? null, on3PosRank: p.on3?.posRank ?? null,
      hsStars: p.on3?.hsStars ?? null, hsGrade: p.on3?.hsGrade ?? null, transfer: p.on3?.transfer ?? null,
      xnil: p.xnil ?? null, ynil: p.ynil ?? null, znil: p.znil ?? null, nilMkt: p.nilMkt ?? null,
      cons: p.cons?.avg ?? null, consRk: p.cons?.rank ?? null, consN: p.cons?.n ?? null, fvModel: p.fvModel ?? null, consAdj: p.consAdj ?? null,
      avg: avg == null ? null : r1(avg),
      photo: p.espn?.headshot || null, qbr: p.qbr ?? null, arch: p.arch, badges: p.badges?.length ? p.badges.map(b => [b.name, b.tier[0], b.pct, b.stat]) : null, rbRole: p.rbRole || null, rbSd: p.rbRole ? p.rbSd : null, rbPd: p.rbRole ? p.rbPd : null, snapShare: p.snapShare != null ? r2(p.snapShare) : null,
      move: p.move?.to ?? null, moveWhy: p.move?.why ?? null, moveOdds: p.move?.odds ?? null, multi: p.multi?.length ? p.multi : null, up: p.upOdds != null ? r2(p.upOdds) : null, moveUp: p.moveUp || null,
      fv: p.fv, fvx: p.fvx != null ? Math.round(p.fvx * 100) / 100 : null, fvg: p.fvg ?? null, fvd: p.fvd ?? null, eav: p.eav ?? null, plus: p.plus, star: p.star || null, riser: p.riser || null, riserWhy: p.riserWhy, inj: p.inj, healthFV: p.healthFV || null,
      posRank: p.posRank ?? null,
      // war: college WAR; a player with no PFN grade and no snaps has added nothing yet, so 0. waa: wins over an
      // average starter at his position (scripts/cfb_av.mjs), the position-adjusted view. xv: ARKV, WAR on the parts of the
      // stat line that track winning (scripts/cfb_av.mjs XV_W)
      sav: p.sav ?? null, savQ: p.savQ ?? null, war: p.war ?? (p.pfn == null && !p.snaps ? 0 : null), waa: p.waa ?? (p.pfn == null && !p.snaps ? 0 : null),
      xv: p.xv ?? (p.pfn == null && !p.snaps ? 0 : null),
      comp: Math.round(p.comp * 1000) / 1000, prodZ: r2(p.zPfn), talentZ: r2(p.zOn3),
      castZ: p.castZ != null ? r2(p.castZ) : null, castAdj: p.castAdj ? r2(p.castAdj) : null, oeZ: p.oeZ ? r2(p.oeZ) : null, prodOver: p.prodOver != null ? r2(p.prodOver) : null,
      ageZ: r2(p.ageZ), classZ: r2(p.classZ), wtProj: p.wtProj ? Math.round(p.wtProj) : null, sizeZ: r2(p.sizeZ), sosZ: r2(p.sosZ), statZ: r2(p.statZ), hsZ: r2(p.hsZ),
      // what each feeder adds to the composite (weighted), in the order the breakdown shows them
      parts: [p.talentTerm, p.prodW * p.prodEff, p.ageZ + p.classZ, p.breakZ, p.statZ + p.snapZ, p.hsZ, p.sosZ + p.teamZ + p.castAdj + p.oeZ, (p.frameFV + (p.htFV || 0)) / 10].map(r2),
      fvBase: p.fvBase, frameFV: p.frameFV, htFV: p.htFV ?? null, yearsFV: p.yearsFV, fvs: p.fvs ?? null, retFV: p.retFV ?? null,
      breakYear: p.breakYear, priorOnly: !!p.priorOnly,
      report: scoutReport(p),
      bmi: p.bmi ? r1(p.bmi) : null,
      draft27: p.cls ? p.cls.years >= 3 : null,
      note: m.note || null, why,
      links: {
        on3: p.on3 ? `https://www.on3.com/rivals/${p.on3.slug}/` : null,
        espn: p.espn ? `https://www.espn.com/college-football/player/_/id/${p.espn.id}` : null,
      },
    });
    // the lineman's side too (LT, LG, C, RG, RT) for the team builder's line, kept off every written file
    if (p.g === 'OL' && p.pfnPos) Object.defineProperty(rows.at(-1), '_lane', { value: p.pfnPos });
    // the profile historical comps match on (scripts/cfb_comps.mjs, written with cfb-all.json), kept off every written file
    Object.defineProperty(rows.at(-1), '_comp', { value: { g: p.g, z: p.pfn != null ? p.zPfn : null, hs: p.hsRaw ?? null, years: p.cls?.years ?? null, ht: rows.at(-1).ht, wt: rows.at(-1).wt, lvl: teamSp[p.tid] ?? null, ath: p.athZ ?? null } });
  }
  const byFv = (a, b) => (b.fv ?? -1) - (a.fv ?? -1) || (b.plus - a.plus) || (b.fvx ?? b.fv) - (a.fvx ?? a.fv) || b.comp - a.comp;
  rows.sort(byFv);
  // positional rank by grade (hand grades included), e.g. WR3
  const seen = {};
  for (const r of rows) r.posRank = r.fv == null ? null : (seen[r.pos] = (seen[r.pos] || 0) + 1);
  rows.forEach((r, i) => { r.ovr = i + 1; });
  // the players worth exact birthdates and a place in data/cfb.json: the top 400 by FV
  const board = rows.filter(r => r.fv != null).slice(0, 400);
  board.forEach((p, i) => { p.rk = i + 1; });
  // FV distribution, 5-point tiers: the whole graded population and the board
  const dist = (list) => {
    const d = {};
    for (const r of list) if (r.fv != null) { const t = Math.min(80, Math.floor(r.fv / 5) * 5); d[t] = (d[t] || 0) + 1; }
    return d;
  };
  // FV -> xNIL ranges by 5-point tier: 10th/25th/50th/75th/90th percentile, and the QBs' median (QBs price higher)
  const nilCurve = {};
  for (let t = 20; t <= 80; t += 5) {
    const tier = rows.filter(r => r.xnil && r.fv != null && Math.min(80, Math.floor(r.fv / 5) * 5) === t);
    if (tier.length < 3) continue;
    const q = (xs, f) => { const v = xs.map(r => r.xnil).sort((a, b) => a - b); return v[Math.min(v.length - 1, Math.floor(f * v.length))]; };
    const qbs = tier.filter(r => r.pos === 'QB');
    nilCurve[t] = { n: tier.length, p10: q(tier, 0.1), p25: q(tier, 0.25), p50: q(tier, 0.5), p75: q(tier, 0.75), p90: q(tier, 0.9), qb: qbs.length >= 2 ? q(qbs, 0.5) : null };
  }
  // FV -> AV and WAR a season by 5-point tier (65+ pooled, too few above): expected NFL AV (avOf, the FV scale's value
  // curve) and NFL WAR next to this season's college AV (row.sav, scripts/cfb_av.mjs) and college WAR: median and 90th
  // percentile of the tier (college WAR: row.war, over the WAR replacement line)
  const avCurve = {};
  for (let t = 20; t <= 65; t += 5) {
    const v = rows.filter(r => r.sav != null && r.fv != null && Math.min(65, Math.floor(r.fv / 5) * 5) === t).map(r => r.sav).sort((a, b) => a - b);
    if (v.length < 3) continue;
    const w = rows.filter(r => r.sav != null && r.war != null && r.fv != null && Math.min(65, Math.floor(r.fv / 5) * 5) === t).map(r => r.war).sort((a, b) => a - b);
    const q = (f, v) => v[Math.min(v.length - 1, Math.floor(f * v.length))];
    avCurve[t] = { n: v.length, nfl: r2(avOf(t)), p50: q(0.5, v), p90: q(0.9, v), nflWar: nwar(avOf(t)), war50: q(0.5, w), war90: q(0.9, w) };
  }
  const unmatched = players.filter(p => !p.tid).map(p => p.team);
  if (unmatched.length) console.log('teams without an ESPN match:', [...new Set(unmatched)].join(', '));
  return {
    asof: asof.toISOString().slice(0, 10), season: SEASON, rules: RULES, div, posShift,
    population: rows.filter(r => r.fv != null).length, count: board.length,
    dist: { all: dist(rows), draft: dist(rows.filter(r => r.draft27)) }, nilCurve, avCurve, nilFit: FCS ? null : nilFit,
    summary: { graded: rows.filter(r => r.fv != null).length, n60: rows.filter(r => r.fv >= 60).length, n50: rows.filter(r => r.fv >= 50).length,
      draft: rows.filter(r => r.draft27 && r.fv != null).length, fr: rows.filter(r => r.elig === 1 && r.fv != null).length },
    posStrength, youthRarity, frameSlope, statRel, pbpRel, model: { stats: Object.fromEntries(Object.entries(FV_STATS).map(([g, l]) => [g, l.map(([f, w]) => [f, w])])), stat: FV_STAT, hs: FV_HS, weights: FV_WEIGHTS, k: FV_K, w: FV_W, prodPos: FV_PROD_POS, age: FV_AGE, agePos: FV_AGE_POS, size: FV_SIZE, sos: FV_SOS, cohorts: FV_COHORTS, reliability: FV_RELIABILITY, consensus: { w: CONS_W, boards: CONS_BOARDS }, tiers: TIERS, posValue: FV_POS_VALUE, starters: STARTERS, team: FV_TEAM, cast: { ...FV_CAST, fit: castFit }, oe: FV_OE, badge: FV_BADGE, ath: FV_ATH },
    players: board,
    all: rows,
  };
}

// ---- scouting report ------------------------------------------------------------------------------
// The FV feeders as a short report: a role on the football FV chart, then strengths (+) and concerns (-),
// each a stat line in scout shorthand ("Pressure rate 17.2% (94th pct EDGE)"). Thresholds are on the same
// z scale as the model; percentiles are within the position group.
const ROLE = [[80, '5+ time All-Pro'], [75, '3+ time All-Pro'], [70, '2-time All-Pro'], [65, 'All-Pro or 3+ Pro Bowls'], [60, 'Pro Bowler'],
  [55, '6+ yr starter'], [50, '4+ yr starter'], [45, '2+ yr starter'], [40, 'rotation, 48+ games'],
  [35, 'backup, 16+ games'], [30, 'drafted / camp roster'], [20, 'non-NFL']];
const STAT_NAME = { ypr: 'YPRR', intRate: 'INT rate', rushYpg: 'Rush yds/g', recYpg: 'Rec yds/g', yac: 'YAC',
  skAllwd: 'Sacks allowed', skRate: 'Sack rate', tacklePct: 'Tackle rate', tflRate: 'TFL rate', catchAllowed: 'Catch rate allowed', nypa: 'Y/A', cmpPct: 'Comp', elu: 'Elusive rating', ypc: 'YPC', tgtSh: 'Target share',
  epaTar: 'EPA/target', blk: 'Block grade', prsRate: 'Pressure rate', rbScore: 'Run-block score', mt: 'Missed tackles',
  rtg: 'Rating allowed', fi: 'Forced inc rate' };
const STAT_PCT = new Set(['intRate', 'skRate', 'tacklePct', 'catchAllowed', 'cmpPct', 'tgtSh', 'prsRate', 'fi']);
const nth = n => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
function scoutReport(p) {
  const plus = [], minus = [], g = p.g;
  const pct = z => `${nth(Math.min(99, Math.max(1, Math.round(100 * phi(z)))))} pct ${g}`;   // z signed so + is good
  const sg = (x, d) => { const t = x.toFixed(d); return +t === 0 ? '+' + (0).toFixed(d) : (x > 0 ? '+' : '') + t; }, comp = x => `${sg(x, 2)} comp`;
  const role = p.fv == null ? null : ROLE.find(([f]) => p.fv >= f)?.[1];
  const o = p.on3;
  // talent
  if (o?.grade != null) {
    const line = `On3 ${o.grade}${o.posRank ? ` (#${o.posRank} ${o.pos})` : ''}`;
    (p.zOn3 >= 1 ? plus : minus).push(line);
  } else if (p.div === 'FCS') {
    // FCS: level of play stands in for the talent grade
    const l = p.lvl || {}, lz = (l.teamZ ?? 0) + (l.confZ ?? 0);
    const at = [l.teamRank && l.teams ? `#${l.teamRank}/${l.teams} FCS SRS` : null, l.conf ? `${l.conf}${l.confRank ? ` (#${l.confRank} conf)` : ''}` : null].filter(Boolean).join(', ');
    if (lz >= 1.2 || lz <= -1.2) (lz > 0 ? plus : minus).push(`FCS level: ${at}`);
    minus.push(`FCS, FBS-translated (avg FCS team ${FCS_GAP} pts/g below avg FBS)`);
  } else minus.push(`On3: outside top 75 ${g}`);
  // scouting consensus (moves FV after the model grade)
  if (p.cons) {
    const line = `Consensus #${p.cons.rank} (${p.cons.med != null ? `median board ${p.cons.med}` : `avg ${p.cons.avg}`}, ${p.cons.n}/10 boards); model FV ${p.fvModel}, ${sg(Math.round(p.consAdj), 0)} FV`;
    (p.consAdj >= 1 || (p.consAdj > -1 && p.cons.n > 2) ? plus : minus).push(line);
  }
  // production: this season's score and the regressed blend's standing are separate facts
  const span = p.seasons > 1 ? `${p.seasons}-yr blend` : '1-yr, regressed';
  if (p.pfn != null || p.priorOnly) {
    const line = `${p.label} ${p.pfn != null ? p.pfn.toFixed(1) : 'prior yrs'} (${pct(p.zPfn)}, ${span})`;
    if (p.zPfn >= 0.75) plus.push(line); else if (p.zPfn < 0) minus.push(line);
    if (p.marcelW < 1000) minus.push(`Sample: ${p.snaps ?? 0} snaps${p.seasons > 1 ? '' : ', no prior year'} (heavy regression)`);
  }
  // supporting cast and production over expectation (FV_CAST)
  if (p.castZ != null && Math.abs(p.castZ) >= 1) {
    const who = p.castBest ? `; ${p.g === 'QB' ? 'top target' : p.g === 'RB' ? 'top OL' : 'QB'} ${p.castBest}` : '';
    (p.castZ >= 1 ? minus : plus).push(`Cast talent ${pct(p.castZ)}${who}${p.castAdj ? `; ${comp(p.castAdj)}` : ''}`);
  }
  if (p.prodOver != null && Math.abs(p.prodOver) >= 1) (p.prodOver > 0 ? plus : minus).push(`Prod vs expected ${sg(p.prodOver, 1)} SD (talent + cast)`);
  // actual vs expected (FV_OE): this season's rate over expected when it stands out, and the context correction
  {
    const o = p.oe?.[SEASON], d = o?.drop, c = o?.cmp, r = o?.rush, t = o?.tgt;
    if (g === 'QB' && d?.n >= FV_OE.min.drop && d.oe != null && Math.abs(d.oe) >= 0.5)
      (d.oe > 0 ? plus : minus).push(`ANY/A over exp ${sg(d.oe, 2)}/db${c?.n >= FV_OE.min.cmp && c.oe != null ? `, CPOE ${sg(100 * c.oe, 1)}%` : ''} (${d.n} db)`);
    if (g === 'RB' && r?.n >= FV_OE.min.rush && r.oe != null && Math.abs(r.oe) >= 0.25)
      (r.oe > 0 ? plus : minus).push(`RYOE ${sg(r.oe, 2)}/carry (${r.n} car)`);
    if ((g === 'WR' || g === 'TE') && t?.n >= FV_OE.min.tgt && t.oe != null && Math.abs(t.oe) >= 0.25)
      (t.oe > 0 ? plus : minus).push(`ANY/A over exp ${sg(t.oe, 2)}/target (${t.n} tgt)`);
    if (p.oeZ && Math.abs(p.oeZ) >= 0.02) (p.oeZ < 0 ? minus : plus).push(`Context adj ${comp(p.oeZ)} (raw ${p.oeZ < 0 ? 'above' : 'below'} over-expected)`);
  }
  if (p.priorOnly) minus.push(`No PFN line this season (${p.seasons} prior yr${p.seasons > 1 ? 's' : ''})`);
  else if (p.pfn == null) minus.push('No PFN line (injury, depth or redshirt)');
  if (p.athFV && Math.abs(p.athFV) >= 0.03) (p.athFV > 0 ? plus : minus).push(`Combine testing ${p.athZ > 0 ? '+' : ''}${p.athZ.toFixed(2)} SD (${comp(p.athFV)})`);
  // badges that predict NFL careers (FV_BADGE)
  if (p.badgeFV && Math.abs(p.badgeFV) >= 0.03) {
    const names = Object.keys(FV_BADGE.w[p.g] || {}).map(k => (p.badges || []).find(b => b.k === k)).filter(Boolean).map(b => `${b.tier[0].toUpperCase() + b.tier.slice(1)} ${b.name}`);
    (p.badgeFV > 0 ? plus : minus).push(`NFL-predictive badges: ${names.length ? names.join(', ') : p.badgeFV > 0 ? 'above avg' : 'below avg'} (${comp(p.badgeFV)})`);
  }
  // return production (cfb_fv_returns.json)
  if (p.retFV) (p.retFV > 0 ? plus : minus).push(`Returns ${p.retY > 0 ? '+' : ''}${p.retY.toFixed(2)} yds over exp a team game (${p.retN} KR + PR, ${p.retFV > 0 ? '+' : ''}${p.retFV.toFixed(1)} FV)`);
  // ARKV parts that predict NFL careers (FV_XV)
  if (p.xvFV && Math.abs(p.xvFV) >= 0.03) (p.xvFV > 0 ? plus : minus).push(`NFL-predictive ${Object.entries(p.xvZ || {}).map(([k, z]) => `${FV_XV[p.g][k][4]} ${z > 0 ? '+' : ''}${z.toFixed(2)} SD`).join(', ')} (${comp(p.xvFV)})`);
  // efficiency stats
  for (const d of p.statDetail || []) {
    const v = (Number.isInteger(d.v) ? d.v : d.v.toFixed(1)) + (STAT_PCT.has(d.f) ? '%' : ''), line = `${STAT_NAME[d.f] || d.f} ${v} (${pct(d.z)})`;
    if (d.z >= 1.25) plus.push(line); else if (d.z <= -1) minus.push(line);
  }
  // age
  const age = p.age ?? p.ageEst, est = p.age == null ? '~' : '';
  if (age != null && Math.abs(p.ageZ) >= 0.3) (p.ageZ > 0 ? plus : minus).push(`Age ${est}${age.toFixed(1)} (${p.ageZ > 0 ? 'young' : 'old'} for output)`);
  // pedigree and development: the model credits the high school grade (hsZ); the rise since is shown
  // as context, never as a plus the model doesn't give
  if (o?.hsGrade != null && o.grade != null) {
    const dev = o.grade - o.hsGrade, line = `HS ${o.hsStars ? `${o.hsStars}-star` : 'recruit'} (${Math.round(o.hsGrade)})${dev >= 6 ? `, now ${o.grade}` : ''}`;
    if (p.hsZ >= 0.05) plus.push(line); else if (p.hsZ <= -0.05) minus.push(line);
    if (dev <= -4) minus.push(`On3 ${o.grade} vs HS ${Math.round(o.hsGrade)} (${Math.round(dev)})`);
  }
  // schedule and frame
  if (Math.abs(p.sosZ) >= 0.12) (p.sosZ > 0 ? plus : minus).push(`SOS ${comp(p.sosZ)}`);   // QBs only (see sosZ)
  const frame = [p.espn?.ht?.replace(/[' "]+/g, '-').replace(/-$/, '') || p.on3?.ht, p.wtLb ? `${p.wtLb} lb` : null,
    p.bmi ? `BMI ${p.bmi.toFixed(1)}` : null].filter(Boolean).join(', ');
  // the frame FV counts is frameFV (size against drafted NFL players at the position); sizeZ isn't in the composite
  if (Math.abs(p.frameFV ?? 0) >= 0.5) (p.frameFV > 0 ? plus : minus).push(`NFL frame ${frame} (${sg(p.frameFV, 1)} FV)`);
  if (Math.abs(p.htFV ?? 0) >= 0.5) (p.htFV > 0 ? plus : minus).push(`height ${Math.floor(p.meas.ht / 12)}-${p.meas.ht % 12} measured, at ${p.move?.to || p.g} (${sg(p.htFV, 1)} FV)`);
  // playing time, QBR, class, availability, consensus
  if (p.snapShare != null && (p.snaps ?? 0) >= 100) {
    const pc = Math.round(p.snapShare * 100);
    if (pc >= 85) plus.push(`Snap share ${pc}%`);
    else if (pc >= 50 && (p.cls?.elig ?? 9) <= 2) plus.push(`Snap share ${pc}% (yr ${p.cls.elig})`);
    else if (pc < 35 && p.cls?.years >= 3) minus.push(`Snap share ${pc}% (yr ${p.cls.years})`);
  }
  if (p.qbr != null && Math.abs(p.qbrZ) >= 0.06) (p.qbrZ > 0 ? plus : minus).push(`QBR ${p.qbr} (SOS-adj)`);
  if (p.classZ >= 0.12) plus.push(`Early contributor: ${p.cls?.label}`);
  if (p.rbRole) plus.push(`${RB_ROLE_NAME[p.rbRole]}: ${Math.round(p.rbSd * 100)}% SD / ${Math.round(p.rbPd * 100)}% PD snaps (est)`);
  if (p.riser) plus.push(`Riser: ${p.riserWhy}`);
  // play-by-play rates (shown when he has the volume) and pass-rush conversion
  const pb = p.pbp, side = p.pbpZ >= 0.03 ? plus : p.pbpZ <= -0.03 ? minus : [];
  if (pb && g === 'RB' && pb.car >= 20) side.push(`EPA/carry ${sg(pb.rEpa / pb.car, 2)}; 15+ yd ${Math.round(100 * pb.rExp / pb.car)}%; ${pb.rTd} TD (${pb.rzCar} RZ car)`);
  if (pb && (g === 'WR' || g === 'TE') && pb.tgt >= 12) side.push(`20+ yd catch ${Math.round(100 * pb.cExp / pb.tgt)}% of tgt; ${pb.cTd} TD (${pb.rzTgt} RZ tgt)`);
  const cv = p.conv, conv = cv && `Sack conv ${Math.round(100 * cv.rate)}% vs ${Math.round(100 * cv.avg)}% avg (${cv.sk} sk / ${cv.prs} prs)`;
  if (cv && cv.sk >= 4 && cv.rate >= 1.6 * cv.avg) minus.push(`${conv}: expect regression down`);
  if (cv && cv.prs >= 20 && cv.rate <= 0.5 * cv.avg) plus.push(`${conv}: expect regression up`);
  if (p.inj) minus.push(`Injury: ${p.inj}${p.healthFV ? ` (${p.healthFV} FV)` : ''}`);
  return { role, plus, minus, type: p.arch ? p.arch + (p.rbRole ? ' · ' + RB_ROLE_NAME[p.rbRole] : '') : null };
}

// ---- team logos ------------------------------------------------------------------------------
// Needs ImageMagick; without it the board hotlinks ESPN's logo instead. Logos are served as ESPN draws them: trimmed and centred on a 256 px transparent square, full colour,
// big enough for the GFX cards (drawn up to ~300 px) and crisp at the page's 20-56 px on any screen
const LOGO_ARGS = ['-trim', '+repage', '-resize', '256x256', '-background', 'none', '-gravity', 'center', '-extent', '256x256', '-strip'];
async function teamLogos(out) {
  let im = null;
  for (const bin of ['magick', 'convert']) {
    try { execFileSync(bin, ['-version'], { stdio: 'ignore' }); im = bin; break; } catch {}
  }
  if (!im) { console.log('no ImageMagick: hotlinking ESPN logos'); return; }
  fs.mkdirSync(LOGOS, { recursive: true });
  const done = {};
  for (const p of out.all) {
    const m = /teamlogos\/ncaa\/500\/(\d+)\.png/.exec(p.logo || '');
    if (!m) continue;
    const id = m[1], file = path.join(LOGOS, `${id}.png`);
    if (!(id in done)) {
      done[id] = fs.existsSync(file);
      if (!done[id]) {
        try {
          const r = await fetch(p.logo, { headers: { 'user-agent': UA } });
          if (!r.ok) throw new Error(r.status);
          const tmp = path.join(CACHE, `logo-${id}.png`);
          fs.writeFileSync(tmp, Buffer.from(await r.arrayBuffer()));
          execFileSync(im, [tmp, ...LOGO_ARGS, file]);
          done[id] = true;
        } catch (e) { console.log(`logo ${id}: ${e.message}`); }
      }
    }
    if (done[id]) p.logo = `/img/cfb/logos/${id}.png`;
  }
  console.log(`logos: ${Object.values(done).filter(Boolean).length} team logos`);
}

// NFL team logos for the mock draft: ESPN's PNGs through the same step
async function nflLogos(picks) {
  let im = null;
  for (const bin of ['magick', 'convert']) { try { execFileSync(bin, ['-version'], { stdio: 'ignore' }); im = bin; break; } catch {} }
  fs.mkdirSync(NFL_LOGOS, { recursive: true });
  const done = {};
  for (const k of picks) {
    const a = k.team.toLowerCase(), file = path.join(NFL_LOGOS, `${a}.png`), url = `https://a.espncdn.com/i/teamlogos/nfl/500/${a}.png`;
    if (!(a in done)) {
      done[a] = fs.existsSync(file);
      if (!done[a] && im) {
        try {
          const r = await fetch(url, { headers: { 'user-agent': UA } }); if (!r.ok) throw new Error(r.status);
          const tmp = path.join(CACHE, `nfl-${a}.png`); fs.writeFileSync(tmp, Buffer.from(await r.arrayBuffer()));
          execFileSync(im, [tmp, ...LOGO_ARGS, file]);
          done[a] = true;
        } catch (e) { console.log(`nfl logo ${a}: ${e.message}`); }
      }
    }
    k.teamLogo = done[a] ? `/img/nfl/${a}.png` : url;
  }
}

// ---- dates of birth --------------------------------------------------------------------------
const WIKI_UA = 'arkndjl.net ARKBOARD (https://arkndjl.net; site maintenance)';
async function getRetry(url, ua = WIKI_UA) {
  for (let i = 0; ; i++) {
    const r = await fetch(url, { headers: { 'user-agent': ua, accept: 'application/json,text/html' } });
    if (r.status === 404) return null;
    if (r.status === 429 && i < 4) { await sleep(1000 * (+r.headers.get('retry-after') || 20)); continue; }
    if (!r.ok) throw new Error(`${r.status} ${url.slice(0, 80)}`);
    return r.text();
  }
}

async function wikidataDobs(names) {
  const vals = names.map(n => JSON.stringify(n) + '@en').join(' ');
  const q = `SELECT ?name ?dob (GROUP_CONCAT(DISTINCT ?tl; separator="|") AS ?teams) WHERE {
    VALUES ?name { ${vals} } ?p rdfs:label ?name; wdt:P106 wd:Q19204627; wdt:P569 ?dob.
    OPTIONAL { ?p wdt:P54|wdt:P69 ?t. ?t rdfs:label ?tl FILTER(lang(?tl)="en") } } GROUP BY ?name ?p ?dob`;
  const t = await getRetry('https://query.wikidata.org/sparql?format=json&query=' + encodeURIComponent(q));
  const out = {};
  for (const b of JSON.parse(t).results.bindings)
    (out[b.name.value] ||= []).push({ dob: b.dob.value.slice(0, 10), teams: b.teams.value.toLowerCase() });
  return out;
}

async function wikipediaDobs(titles) {
  const u = 'https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&rvsection=0'
    + '&redirects=1&format=json&formatversion=2&titles=' + encodeURIComponent(titles.join('|'));
  const r = JSON.parse(await getRetry(u)).query;
  const back = {};
  for (const x of [...(r.redirects || []), ...(r.normalized || [])]) back[x.to] = back[x.from] || x.from;
  const out = {};
  for (const p of r.pages || []) {
    const wt = p.revisions?.[0]?.slots?.main?.content || '';
    const m = /\{\{\s*birth[ _]date(?: and age)?\s*\|(?:\s*\w+\s*=[^|}]*\|)*\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})/i.exec(wt);
    out[back[p.title] || p.title] = { dob: m ? `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}` : null, wt: wt.toLowerCase() };
  }
  return out;
}

const dayGap = (a, b) => Math.abs(new Date(a) - new Date(b)) / 864e5;
// a college player is 16-27; anything else is a namesake
const plausible = d => !!d && +d.slice(0, 4) >= SEASON - 27 && +d.slice(0, 4) <= SEASON - 16;

async function fetchDobs(players, store) {
  const today = new Date().toISOString().slice(0, 10);
  const todo = players.filter(p => {
    const s = store[`${p.name}|${p.team}`];
    return !s || (!s.dob && dayGap(s.checked, today) >= 7);
  });
  if (!todo.length) return 0;
  const names = [...new Set(todo.map(p => p.name))];
  const wd = {}, wp = {};
  for (let i = 0; i < names.length; i += 60) {
    try { Object.assign(wd, await wikidataDobs(names.slice(i, i + 60))); } catch (e) { console.log(`wikidata: ${e.message}`); }
  }
  const titles = names.flatMap(n => [`${n} (American football)`, n]);
  for (let i = 0; i < titles.length; i += 50) {
    try { Object.assign(wp, await wikipediaDobs(titles.slice(i, i + 50))); } catch (e) { console.log(`wikipedia: ${e.message}`); }
    await sleep(1000);
  }
  let found = 0;
  for (const p of todo) {
    const school = p.team.toLowerCase(), first = school.split(' ')[0];
    const hits = wd[p.name] || [];
    let a = hits.find(h => h.teams.includes(school) || h.teams.includes(`${first} `))?.dob || null;  // school must match
    if (!plausible(a)) a = null;
    let b = null;
    for (const t of [`${p.name} (American football)`, p.name]) {
      const w = wp[t];
      if (plausible(w?.dob) && w.wt.includes('football') && w.wt.includes(first)) { b = w.dob; break; }
    }
    let dob = a || b, src = a ? 'wikidata' : b ? 'wikipedia' : null;
    if (a && b && dayGap(a, b) > 3) src = 'wikidata (wikipedia disagrees)';   // structured source wins
    store[`${p.name}|${p.team}`] = dob ? { dob, src } : { dob: null, checked: today };
    if (dob) found++;
  }
  console.log(`dates of birth: ${found} found of ${todo.length} looked up`);
  return todo.length;
}

// ---- main ------------------------------------------------------------------------------------
fs.mkdirSync(CACHE, { recursive: true });
const manual = fs.existsSync(MANUAL) ? JSON.parse(fs.readFileSync(MANUAL, 'utf8')) : {};
const ARKLIST_FILE = path.join(ROOT, 'data', 'arklist.json');
const ARKLIST = fs.existsSync(ARKLIST_FILE) ? JSON.parse(fs.readFileSync(ARKLIST_FILE, 'utf8')) : {};
let pfn, on3, espn;
if (OFFLINE) {
  pfn = readCache('pfn.json'); on3 = readCache('on3.json'); espn = readCache('espn.json');
} else {
  pfn = await fetchPfn(); writeCache('pfn.json', pfn);
  if (ARGS.has('--skip-on3') && hasCache('on3.json')) on3 = readCache('on3.json');
  else {
    try { on3 = await fetchOn3(); }
    catch (e) {   // a Cloudflare challenge shouldn't sink the update: reuse the last good pull
      if (!hasCache('on3.json')) throw e;
      console.log(`ON3 failed (${e.message.slice(0, 120)}); using the cached pull`);
      on3 = readCache('on3.json');
    }
  }
  writeCache('on3.json', on3);
  const names = [...new Set([...Object.values(pfn).flat().filter(r => r.season === SEASON && r.division === 'FBS').map(r => r.team),
                             ...on3.map(o => o.team).filter(Boolean)])];
  espn = await fetchEspn(names); writeCache('espn.json', espn);
}
// a PFN name with a letter lost to a bad encoding ("Dakota Qui��onez", Duke) never matched his ESPN roster
// row, so he sat on the board twice: the name is read back from the one roster name at his school that fits around
// the lost letter
function repairName(name, rosterNames) {
  if (!/�/.test(name || '')) return name;
  const re = new RegExp('^' + name.split(/�+/).map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.{1,2}') + '$', 'i');
  const hits = [...new Set((rosterNames || []).filter(n => re.test(n) || re.test(n.normalize('NFD').replace(/[̀-ͯ]/g, ''))))];
  return hits.length === 1 ? hits[0] : name;
}
{ const ix = teamIndex(espn.teams || {}), fixed = {};
  for (const r of Object.values(pfn).flat()) {
    if (!/�/.test(r?.name || '')) continue;
    const k = r.name + '|' + r.team;
    if (!(k in fixed)) fixed[k] = repairName(r.name, (espn.rosters?.[ix.resolve(r.team)] || []).map(a => a.name));
    r.name = fixed[k];
  }
  const done = Object.entries(fixed).filter(([k, v]) => !k.startsWith(v + '|'));
  if (Object.keys(fixed).length) console.log(`PFN names with a lost letter: ${Object.keys(fixed).length}, ${done.length} read back from ESPN rosters`);
}
// team-level inputs: games, the projected draft order and needs, coaching staffs. Each falls back
// to its last good pull (cache) so one bad source doesn't stop the update.
async function source(name, fn) {
  if (OFFLINE && hasCache(name) && !NEWS.has(name)) return readCache(name);
  try { const v = await fn(); writeCache(name, v); return v; }
  catch (e) { console.log(`${name}: ${e.message.slice(0, 120)}${hasCache(name) ? '; using the cached pull' : ''}`); return hasCache(name) ? readCache(name) : null; }
}
const games = await source('games.json', () => fetchGames(SEASON));
const lastGames = await source(`games${SEASON - 1}.json`, () => hasCache(`games${SEASON - 1}.json`) ? readCache(`games${SEASON - 1}.json`) : fetchGames(SEASON - 1));
const espnInjuries = await source('injuries.json', fetchInjuries) || {};
// availability log (data/cfb_injuries.json): Rotoballer's news (the last ~5 days, read for a status) and
// ESPN's report, matched to rosters; the newest item per player wins. Short-term statuses lapse after 9
// days without news; season-ending ones stand until news says he's back. Manual entries (cfb_manual.json)
// override both.
const INJ_LOG = path.join(ROOT, 'data', 'cfb_injuries.json');
const injuries = await (async () => {
  const log = fs.existsSync(INJ_LOG) ? JSON.parse(fs.readFileSync(INJ_LOG, 'utf8')) : { players: {} };
  const P = log.players;
  const people = [];
  for (const [tid, list] of Object.entries(espn.rosters)) for (const a of list) people.push({ ...a, tid, n: norm(a.name) });
  const byNorm = {}; for (const a of people) (byNorm[a.n] ||= []).push(a);
  const teamNames = Object.fromEntries(Object.entries(espn.teams).map(([id, t]) => [id, [t.name, t.full].filter(Boolean).map(x => x.toLowerCase())]));
  // the newest item per player wins; `first`/`firstSrc` keep the earliest report of the status he holds now (which
  // source had it first, and when), carried across runs while the status stands
  const put = (a, status, date, note, src) => { const k = a.id, cur = P[k], same = cur && cur.status === status;
    const f0 = same ? (cur.first || cur.date) : null, first = same && f0 <= date ? [f0, cur.firstSrc || cur.src] : [date, src];
    if (cur && cur.date > date && cur.src !== 'manual') { if (same) [cur.first, cur.firstSrc] = first; return; }
    P[k] = { name: a.name, tid: a.tid, pos: a.pos, status, date, note: note?.slice(0, 160) || null, src, first: first[0], firstSrc: first[1] }; };
    const news = await source('rotoballer.json', () => fetchRotoballer()) || [];
    let matched = 0;
    const findIn = (words, body) => {
      const toks = words.replace(/[^A-Za-z.'\- ]/g, ' ').split(/\s+/).filter(Boolean);
      for (let i = 0; i < toks.length; i++) for (let j = Math.min(toks.length, i + 4); j > i + 1; j--) {
        const cands = byNorm[norm(toks.slice(i, j).join(' '))]; if (!cands) continue;
        const b = body.toLowerCase(), hit = cands.length === 1 ? cands[0] : cands.find(c => teamNames[c.tid]?.some(n => b.includes(n)));
        if (hit) return hit;
      }
      return null;
    };
    for (const it of news) {
      // each headline clause: its player and its status; the blurb's first sentence when the headline has none
      const clauses = headlineClauses(it.title);
      const firstSentence = it.body.split(/(?<=\.)\s/)[0] || '';
      for (const c of clauses) {
        const a = findIn(c.text, it.body); if (!a) continue;
        const st = c.status || statusOf(firstSentence, true); if (!st) continue;
        matched++; put(a, st, it.date, it.title, 'rotoballer');
      }
    }
    // On3/Rivals and ESPN college football headlines (Google News RSS, last 4 days; cfb_teams.mjs fetchNewsHeadlines):
    // each clause's player (matched on the roster, school in the headline when the name is shared) and strict status
    const heads = await source('headlines.json', () => fetchNewsHeadlines()) || [];
    let hMatched = 0;
    for (const it of heads) for (const c of headlineClauses(it.title, headlineStatus)) {
      if (!c.status) continue;
      const a = findIn(c.text, it.body); if (!a) continue;
      hMatched++; put(a, c.status, it.date, `${it.title} (${it.src === 'on3' ? 'On3' : 'ESPN'})`, it.src);
    }
    console.log(`headlines: ${heads.length} On3/ESPN items, ${hMatched} matched with a status`);
    // RotoWire's injury news (scripts/rotowire.py, polled every half hour into scripts/data/rotowire_news.json; this
    // build polls once more first): player, school and exact publish time given, status read from the headline
    // ("Won't play Saturday"), else the news sentence; the last 9 days (older statuses lapse anyway)
    let rwMatched = 0, rwN = 0, rwLong = 0;
    const longTerm = [];
    try {
      const rw = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'rotowire_news.json'), 'utf8')).items || {};
      const ixT = teamIndex(espn.teams), since = Date.now() / 1000 - 9 * 86400, teamM = {};
      for (const it of Object.values(rw).filter(v => v.sport === 'cfootball' && v.ts >= since).sort((x, y) => x.ts - y.ts)) {
        rwN++;
        const st = statusOf(it.head) || statusOf(it.body.split(/(?<=\.)\s/)[0] || '', true); if (!st) continue;
        const tid = ixT.resolve(it.team); if (!tid) continue;
        let a = (byNorm[norm(it.player)] || []).find(x => x.tid === tid);
        if (!a) { teamM[tid] ||= new Matcher(people.filter(x => x.tid === tid), { name: 'name', team: null, pos: 'pos' }); a = teamM[tid].find(it.player, { pos: it.pos })?.[0] || null; }
        if (!a) continue;
        rwMatched++; put(a, st, new Date(it.ts * 1000).toISOString(), `${it.head}: ${it.body}`, 'rotowire');
      }
      // long-term injuries (scripts/rotowire_history.py: the season's RotoWire news and each player's injury card):
      // out for the season, or Out until the card's estimated return (else the end of the quoted timeline). Dated
      // by his newest injury news, so later news still wins; kept past the 9-day lapse until that return, and marked
      // long so the game model absorbs him into the team's ratings like a season-ending absence
      const lt = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'rotowire_long.json'), 'utf8')).sports?.cfootball || {};
      const today = new Date().toISOString().slice(0, 10);
      for (const v of Object.values(lt)) {
        const until = v.season ? null : (v.ret || v.window?.[1] || null);
        if (!v.season && !(until && until > today)) continue;
        const tid = ixT.resolve(v.team); if (!tid) continue;
        let a = (byNorm[norm(v.player)] || []).find(x => x.tid === tid);
        if (!a) { teamM[tid] ||= new Matcher(people.filter(x => x.tid === tid), { name: 'name', team: null, pos: 'pos' }); a = teamM[tid].find(v.player, { pos: v.pos })?.[0] || null; }
        if (!a) continue;
        const st = v.season ? 'Out (season)' : 'Out', date = `${v.last_d}T12:00:00.000Z`;
        put(a, st, date, `${v.injury || 'injury'}${until ? `, est. return ${until}` : ', out for the season'} (RotoWire): ${v.note}`, 'rotowire');
        longTerm.push([a.id, st, until]);
      }
    } catch (e) { console.log(`rotowire: ${e.message}`); }
    console.log(`rotowire: ${rwN} news items, ${rwMatched} matched with a status`);
    // RotoWire's move news (scripts/rotowire_moves.py, odds-snap every half hour): a player who left the program in
    // season (dismissed, entered the portal, medically retired, left the team) is out for the season
    try {
      const mv = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'rotowire_moves', 'cfootball.json'), 'utf8')).exits || [];
      const ixT = teamIndex(espn.teams); let nx = 0;
      for (const m of mv) {
        const tid = ixT.resolve(m.team); if (!tid) continue;
        const a = (byNorm[norm(m.player)] || []).find(x => x.tid === tid); if (!a) continue;
        nx++; put(a, 'Out (season)', `${m.d}T12:00:00.000Z`, `${m.head} (RotoWire)`, 'rotowire');
      }
      console.log(`rotowire: ${nx} program exits`);
    } catch (e) { console.log(`rotowire moves: ${e.message}`); }
    for (const [tid, list] of Object.entries(espnInjuries)) for (const i of list) {
      const a = (byNorm[norm(i.name)] || []).find(x => x.tid === tid); if (!a) continue;
      const st = /season/i.test(i.detail || '') ? 'Out (season)' : /^out/i.test(i.status || '') ? 'Out' : i.status;
      put(a, st, i.date, i.detail, 'espn');
    }
    // long-term holds stand while his newest status (any source) is still that Out
    for (const e of Object.values(P)) { delete e.until; delete e.long; }
    for (const [k, st, until] of longTerm) if (P[k] && P[k].status === st && P[k].src !== 'manual') { P[k].until = until; P[k].long = true; rwLong++; }
    console.log(`rotowire: ${longTerm.length} long-term injuries matched, ${rwLong} still standing`);
    // the conference availability reports (SEC, ACC, MAC, American; scripts/cfb_avail_reports.mjs, refreshed by the
    // workflow): each team's report for its next game replaces the news for the players it lists, and a news status
    // from before that week's reports (four days out) lapses for a player his team's report leaves off
    for (const [k, e] of Object.entries(P)) if (e.src === 'report') delete P[k];
    const rep = (() => { try { return weekStatuses(loadReports().rows, games || [], people); } catch (e) { console.log(`availability reports: ${e.message}`); return { list: [], teams: new Set() }; } })();
    const listed = new Set(rep.list.map(x => x.a.id)), nowIso = new Date().toISOString();
    for (const [k, e] of Object.entries(P)) if (rep.teams.has(e.tid) && !listed.has(k) && e.src !== 'manual' && !seasonOut(e.status)
      && Date.parse(e.date) < Date.parse(rep.list.find(x => x.a.tid === e.tid)?.d || nowIso) - 4 * 864e5) delete P[k];
    const prevNews = Object.fromEntries(rep.list.map(x => [x.a.id, P[x.a.id]]).filter(([, e]) => e));
    for (const x of rep.list) {
      if (P[x.a.id]?.src === 'manual') continue;
      // a report's Out doesn't undo news that he's out for the season (or out long-term): the news stands
      const pn = prevNews[x.a.id];
      if (pn && /^out/i.test(x.status) && (seasonOut(pn.status) || pn.long)) { if (!/availability report/.test(pn.note || '')) pn.note = `${pn.note || ''}; ${x.raw} on the availability report`.slice(0, 220); continue; }
      P[x.a.id] = { name: x.a.name, tid: x.a.tid, pos: x.a.pos, status: x.status, date: nowIso, note: `${x.raw} on the ${x.stage === 'gd' ? 'game-day' : 'conference'} availability report${x.streak ? ` (listed out the last ${x.streak})` : ''}`,
        src: 'report', stage: x.stage, streak: x.streak };
    }
    console.log(`availability reports: ${rep.list.length} listed for ${rep.teams.size} teams' next games`);
    // manual: by name and school
    const ix = teamIndex(espn.teams);
    const manualLive = (manual.injuries || []).filter(m => !m.until || Date.now() < Date.parse(m.until + 'T12:00:00Z'));
    for (const m of manualLive) {
      const tid = ix.resolve(m.team), a = (byNorm[norm(m.name)] || []).find(x => !tid || x.tid === tid);
      if (a) P[a.id] = { name: a.name, tid: a.tid, pos: a.pos, status: m.status, date: new Date().toISOString(), note: m.note || null, src: 'manual' };
    }
    const now = Date.now();
    for (const [k, e] of Object.entries(P)) {
      const manualStill = e.src !== 'manual' || manualLive.some(m => norm(m.name) === norm(e.name));
      const held = e.until && now < Date.parse(e.until + 'T23:59:59Z');      // a long-term injury, until its return date
      if (!manualStill || e.status === 'Active' && now - Date.parse(e.date) > 9 * 864e5 || !seasonOut(e.status) && !held && now - Date.parse(e.date) > 9 * 864e5) delete P[k];
    }
    log.asof = new Date().toISOString().slice(0, 10);
    fs.writeFileSync(INJ_LOG, JSON.stringify(log, null, 1) + '\n');
    console.log(`availability: ${news.length} news items, ${matched} matched to a player; ${Object.keys(P).length} listed, ${Object.values(P).filter(e => seasonOut(e.status)).length} out for the season`);
    const out = {};
    for (const e of Object.values(P)) if (e.status !== 'Active') (out[e.tid] ||= []).push({ name: e.name, pos: e.pos, status: e.status, detail: e.note, date: e.date, src: e.src,
      ...(e.stage ? { stage: e.stage, streak: e.streak } : {}), ...(e.long ? { long: true, until: e.until || null } : {}) });
    return out;
})();
// CFBD: last season's SP+ (once; it doesn't change) and this season's advanced team stats (each run)
const spLast = await source(`sp${SEASON - 1}.json`, () => hasCache(`sp${SEASON - 1}.json`) ? readCache(`sp${SEASON - 1}.json`) : cfbd(`ratings/sp?year=${SEASON - 1}`));
const advanced = await source('advanced.json', () => cfbd(`stats/season/advanced?year=${SEASON}&excludeGarbageTime=true`));
// 2027 draft order (projected from current NFL standings) and team needs (depth charts + contracts), ESPN
const tank = await source('nfl_order.json', async () => { const o = await fetchNflOrder(SEASON); o.needs = await fetchNflNeeds(o.teams); return o; });
// picks already traded for that draft (Wikipedia's list of trades): each moves to the team that holds it, keeping its original team
// plus this season's deals from the transactions log that Wikipedia hasn't listed yet
const nflTrades = ledgerNflTrades(SEASON + 1, await source(`nfl_trades${SEASON + 1}.json`, () => fetchNflTrades(SEASON + 1)));
if (tank) { addCompPicks(tank.order, SEASON + 1, tank.teams); applyNflTrades(tank.order, nflTrades, tank.teams); }
// each team's round-1 positions in the last two drafts (nflverse): the mock's repeat-position term (REPEAT_LN)
const recentR1 = await source(`nfl_r1_${SEASON + 1}.json`, () => fetchNflRecentR1(SEASON + 1));
if (tank && recentR1) tank.recentR1 = recentR1;
// next year's picks already traded (the mock's projected trades can only send next-year picks a team still holds)
const nflTradesNext = ledgerNflTrades(SEASON + 2, await source(`nfl_trades${SEASON + 2}.json`, () => fetchNflTrades(SEASON + 2)));
// recruiting (CFBD, 247 composite): every high school and JUCO class since 2019, keyed by ESPN athlete id.
// Past classes never change, so each is fetched once and cached; the newest class refreshes each run.
const recruitNames = [];   // [name, school, record]: most FCS recruits carry no athlete id
async function fetchRecruits() {
  const out = {};
  for (let y = SEASON - 7; y <= SEASON; y++) for (const kind of ['HighSchool', 'JUCO']) {
    const name = `recruits-${y}-${kind}.json`;
    let list = hasCache(name) && y < SEASON ? readCache(name) : null;
    if (!list) { try { list = await cfbd(`recruiting/players?year=${y}&classification=${kind}`); writeCache(name, list); } catch (e) { console.log(`recruits ${y} ${kind}: ${e.message}`); list = hasCache(name) ? readCache(name) : []; } }
    for (const r of list) {
      const v = { year: r.year, kind, stars: r.stars, rating: r.rating, rank: r.ranking, pos: r.position, ht: r.height, wt: r.weight };
      if (r.athleteId) out[r.athleteId] = v;
      if (r.committedTo) recruitNames.push([r.name, r.committedTo, v]);
    }
  }
  return out;
}
// team strength for the FV composite: last season's SP+ by ESPN team id, as z across FBS
const teamSp = (() => {
  const ix = teamIndex(espn.teams), list = (spLast || []).filter(x => x.rating != null);
  const m = list.reduce((a, x) => a + x.rating, 0) / Math.max(1, list.length), sd = Math.sqrt(list.reduce((a, x) => a + (x.rating - m) ** 2, 0) / Math.max(1, list.length)) || 1;
  return Object.fromEntries(list.map(x => [ix.resolve(x.team), (x.rating - m) / sd]).filter(([k]) => k));
})();
const recruits = process.env.CFBD_API_KEY || hasCache(`recruits-${SEASON - 1}-HighSchool.json`) ? await fetchRecruits() : {};
console.log(`recruits: ${Object.keys(recruits).length} with ESPN ids`);
// this season's team plays (CFBD advanced box scores) for snap shares; refreshed each run, and the game model
// below reuses the box scores
const advNow = await source(`gameadv${SEASON}.json`, () => cfbd(`stats/game/advanced?year=${SEASON}&excludeGarbageTime=true`)) || [];
const teamPlays = (() => {
  const ix = teamIndex(espn.teams), o = {};
  for (const r of advNow) { const t = ix.resolve(r.team); if (!t) continue; const x = (o[t] ||= { off: 0, def: 0 }); x.off += r.offense?.plays || 0; x.def += r.defense?.plays || 0; }
  return o;
})();
const qbr = await source(`qbr${SEASON}.json`, () => fetchQbr(SEASON)) || {};
// the draft year's combine (nflverse), empty until it's held in late February: athletic testing feeds FV (FV_ATH),
// the invite list and 40 times the mock draft
const combine = await source(`combine${SEASON + 1}.json`, () => fetchCombine(SEASON + 1));
// play-by-play (CFBD plays, one call a week, slim): a finished week is pulled once; the latest is refreshed
const playsNow = [], playsEspnWeeks = [];
{
  const weeks = [...new Set((games || []).filter(g => g.done).map(g => g.week))].sort((a, b) => a - b);
  const last = weeks.at(-1);
  for (const w of weeks) {
    const name = `plays${SEASON}w${w}.json`;
    const pull = async () => (await cfbd(`plays?year=${SEASON}&week=${w}&seasonType=regular&classification=fbs`)).map(p => ({ g: p.gameId, o: p.offense, d: p.defense, h: p.home,
      q: p.period, ytg: p.yardsToGoal, dn: p.down, ds: p.distance, y: p.yardsGained, t: p.playType, x: p.playText, ppa: p.ppa, sc: p.scoring }));
    let list = hasCache(name) && (w !== last || OFFLINE) ? readCache(name) : await source(name, pull);
    // CFBD out (spent monthly quota) and nothing cached: the week from ESPN's play-by-play (scripts/cfb_espn_pbp.py
    // --current), the same plays and text with our own EPA as ppa; not cached, so CFBD fills the week once it's back
    if (!list) {
      list = espnPlays((games || []).filter(g => g.done && g.week === w).map(g => g.id), id => espn.teams[id]?.full || espn.teams[id]?.name || String(id));
      if (list.length) playsEspnWeeks.push(w); else list = null;
    }
    if (list) playsNow.push(...list);
  }
  if (playsEspnWeeks.length) console.log(`play-by-play: weeks ${playsEspnWeeks.join(', ')} from ESPN (CFBD unavailable)`);
}
const pbpGames = pbpByGame(playsNow), pbp = Object.fromEntries(Object.entries(pbpGames).map(([k, a]) => { const { _byGame, ...rest } = a; return [k, rest]; }));
// pbpByGame keeps per-game splits; the season line is the sum
for (const [k, a] of Object.entries(pbpGames)) {
  const t = pbp[k]; for (const f of ['car', 'ry', 'rEpa', 'rExp', 'rzCar', 'rTd', 'tgt', 'rec', 'recY', 'cEpa', 'cExp', 'rzTgt', 'cTd', 'hur', 'sk', 'sdO', 'pdO', 'sdT', 'pdT']) t[f] = 0;
  t.games = {};
  for (const [g, x] of Object.entries(a._byGame)) { for (const f of ['car', 'ry', 'rEpa', 'rExp', 'rzCar', 'rTd', 'tgt', 'rec', 'recY', 'cEpa', 'cExp', 'rzTgt', 'cTd', 'hur', 'sk', 'sdO', 'pdO', 'sdT', 'pdT']) t[f] += x[f]; t.games[g] = (x.car + x.tgt); }
}
const pbpRel = {
  rEpaCar: splitHalf(Object.values(pbpGames), v => v.rEpa, v => v.car, 40).r,
  xRecTgt: splitHalf(Object.values(pbpGames), v => v.cExp, v => v.tgt, 24).r,
  rzTd: splitHalf(Object.values(pbpGames), v => v.rTd + v.cTd, v => v.rzCar + v.rzTgt, 12).r,
  xRushCar: splitHalf(Object.values(pbpGames), v => v.rExp, v => v.car, 40).r,
  cEpaTgt: splitHalf(Object.values(pbpGames), v => v.cEpa, v => v.tgt, 24).r,
};
const pbpDowns = pbpTeamDowns(playsNow);
// actual vs expected (scripts/cfb_oe.mjs) for this season and last; last season's plays are pulled once (a week a call) and kept
const playsLast = [];
for (const w of [...new Set((lastGames || []).filter(g => g.done && g.week <= 16).map(g => g.week))].sort((a, b) => a - b)) {
  const name = `plays${SEASON - 1}w${w}.json`;
  const list = hasCache(name) ? readCache(name) : process.env.CFBD_API_KEY ? await source(name, async () => (await cfbd(`plays?year=${SEASON - 1}&week=${w}&seasonType=regular&classification=fbs`))
    .map(p => ({ g: p.gameId, o: p.offense, d: p.defense, ytg: p.yardsToGoal, dn: p.down, ds: p.distance, y: p.yardsGained, t: p.playType, x: p.playText }))) : null;
  if (list) playsLast.push(...list);
}
const oeSeasons = {};
for (const [sn, list] of [[SEASON, playsNow], [SEASON - 1, playsLast]]) if (list.length) oeSeasons[sn] = overExpected(parsePlays(list));
console.log('actual vs expected:', Object.entries(oeSeasons).map(([sn, O]) => `${sn} ${Object.keys(O).length} players`).join(', ') || 'no plays');
console.log(`play-by-play: ${playsNow.length} plays, ${Object.keys(pbp).length} players; split-half reliability`, pbpRel);
const staffData = fs.existsSync(STAFF_IN) ? JSON.parse(fs.readFileSync(STAFF_IN, 'utf8')) : null;
const dobStore = fs.existsSync(DOBS) ? JSON.parse(fs.readFileSync(DOBS, 'utf8')) : {};
let consFresh = false;
const consensus = await source('consensus.json', async () => { const v = await fetchConsensus(); consFresh = true; return v; }) || [];
// weekly archive of the consensus boards (scripts/data/consensus/cfb/<Monday>.json, the week's latest fresh pull):
// no source keeps its in-season boards, so CONS_W has only two PFF boards to test on, pooled over positions. A season
// of snapshots lets the weight be scored by position (and by month) against the draft and NFL outcomes later
if (consFresh && consensus.length >= 50) {
  const d = new Date(), monday = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - (d.getUTCDay() + 6) % 7));
  const dir = path.join(ROOT, 'scripts', 'data', 'consensus', 'cfb');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, `${monday.toISOString().slice(0, 10)}.json`), JSON.stringify({ pulled: d.toISOString(), draft: SEASON + 1,
    rows: consensus.map(r => ({ rank: r.rank, name: r.name, pos: r.pos, school: r.school, avg: r.avg, mean: r.meanAvg ?? null, med: r.med ?? null, ranks: r.ranks, ...(r.pffGrade != null ? { pffGrade: r.pffGrade } : {}) })) }));
}
// ---- FCS inputs: ESPN rosters for every FCS team on PFN's FCS boards (class, size, headshots), cached;
// recruits by name + school; team and conference strength from an SRS over this season's FBS + FCS games
const fcsNames = [...new Set(Object.values(pfn).flat().filter(r => r.season === SEASON && r.division === 'FCS').map(r => r.team))];
const idxAll = teamIndex(espn.teams);
const espnFcs = { teams: espn.teams, rosters: OFFLINE && hasCache('espn_fcs.json') ? readCache('espn_fcs.json')
  : await source('espn_fcs.json', async () => { const r = await fetchRosters(new Set(fcsNames.map(n => idxAll.resolve(n)).filter(id => id && !espn.rosters[id])), espn.teams); console.log(`ESPN ${Object.keys(r).length} FCS rosters`); return r; }) || {} };
const recByName = {};
for (const [n, school, v] of recruitNames) { const t = idxAll.resolve(school); if (t) recByName[norm(n) + '|' + t] = v; }
// every recruiting record by name, any school: CFBD's classes plus the 247 composite snapshot (scripts/cfb_recruit_247.json)
const recAll = {};
for (const [n, , v] of recruitNames) (recAll[norm(n)] ||= []).push(v);
{ const f = path.join(ROOT, 'scripts', 'cfb_recruit_247.json');
  if (fs.existsSync(f)) for (const [y, list] of Object.entries(JSON.parse(fs.readFileSync(f, 'utf8')).composite || {}))
    for (const r of list) { const k = norm(r[0]); if (!(recAll[k] || []).some(v => v.year === +y)) (recAll[k] ||= []).push({ year: +y, kind: 'HighSchool', rating: r[2], rank: r[3], src: '247' }); } }
// CFBD's schedule with results; when the pull fails (its monthly quota ran out mid-October 2026) the cached copy stops
// at the last good pull, so ESPN's scoreboard (same game ids) fills in the scores since: Elo, records and the
// season sim stay current, and efficiency catches up when CFBD answers again
const gamesCfbdNow = withEspnScores(await source(`games${SEASON}cfbd.json`, () => cfbd(`games?year=${SEASON}&seasonType=both`)), games);
function withEspnScores(list, espnGames) {
  const by = Object.fromEntries((espnGames || []).filter(g => g.done && isFinite(g.hs) && isFinite(g.as)).map(g => [String(g.id), g]));
  let n = 0;
  // ESPN's game note ("SEC Championship") where CFBD has none: the season sim plays a listed title game as listed
  const note = Object.fromEntries((espnGames || []).filter(g => g.note).map(g => [String(g.id), g.note]));
  for (const g of list || []) if (!g.notes && note[String(g.id)]) g.notes = note[String(g.id)];
  for (const g of list || []) {
    const e = by[String(g.id)]; if (g.completed || !e) continue;
    const pts = id => String(id) === String(e.home) ? e.hs : String(id) === String(e.away) ? e.as : null;
    const hp = pts(g.homeId), ap = pts(g.awayId); if (hp == null || ap == null) continue;
    Object.assign(g, { completed: true, homePoints: hp, awayPoints: ap }); n++;
  }
  if (n) console.log(`CFBD schedule: ${n} results filled in from ESPN`);
  return list;
}
const gamesCfbdLast = await source(`games${SEASON - 1}cfbd.json`, () => hasCache(`games${SEASON - 1}cfbd.json`) ? readCache(`games${SEASON - 1}cfbd.json`) : cfbd(`games?year=${SEASON - 1}&seasonType=both`));
const fcsCtx = (() => {
  // SRS: margin (capped at 28) = home - away + 2.5 home field, solved by Gauss-Seidel with a ridge toward last
  // season's rating (worth 4 games), so a team two games in isn't rated on two games alone
  const srs = (games, prior = {}, lam = 2) => {
    const gs = (games || []).filter(g => g.completed && g.homePoints != null && ['fbs', 'fcs'].includes(g.homeClassification) && ['fbs', 'fcs'].includes(g.awayClassification));
    const r = {}, by = {}, cls = {}, conf = {};
    for (const g of gs) {
      const m = Math.max(-28, Math.min(28, g.homePoints - g.awayPoints)) - (g.neutralSite ? 0 : 2.5);
      (by[g.homeTeam] ||= []).push([g.awayTeam, m]); (by[g.awayTeam] ||= []).push([g.homeTeam, -m]);
      cls[g.homeTeam] = g.homeClassification; cls[g.awayTeam] = g.awayClassification; conf[g.homeTeam] = g.homeConference; conf[g.awayTeam] = g.awayConference;
    }
    for (const t of Object.keys(by)) r[t] = prior[t] ?? 0;
    for (let it = 0; it < 200; it++) for (const [t, list] of Object.entries(by))
      r[t] = (list.reduce((a, [o, m]) => a + m + r[o], 0) + lam * (prior[t] ?? 0)) / (list.length + lam);
    return { r, cls, conf };
  };
  const last = srs(gamesCfbdLast), now = srs(gamesCfbdNow, last.r, 4);
  const teams = Object.keys(now.r).length ? now : last;
  const fcsT = Object.keys(teams.r).filter(t => teams.cls[t] === 'fcs'), fbsT = Object.keys(teams.r).filter(t => teams.cls[t] === 'fbs');
  const mean = xs => xs.reduce((a, b) => a + b, 0) / Math.max(1, xs.length), sdv = xs => { const m = mean(xs); return Math.sqrt(mean(xs.map(x => (x - m) ** 2))) || 1; };
  const fv = fcsT.map(t => teams.r[t]), m = mean(fv), sd = sdv(fv);
  FCS_GAP = Math.round(mean(fbsT.map(t => teams.r[t])) - m);
  const confs = {};
  for (const t of fcsT) (confs[teams.conf[t] || 'FCS Independents'] ||= []).push(teams.r[t]);
  const cm = Object.fromEntries(Object.entries(confs).filter(([, v]) => v.length >= 4).map(([c, v]) => [c, mean(v)]));
  const cmv = Object.values(cm), cmm = mean(cmv), cms = sdv(cmv);
  const confRank = Object.fromEntries(Object.entries(cm).sort((a, b) => b[1] - a[1]).map(([c], i) => [c, i + 1]));
  const order = fcsT.slice().sort((a, b) => teams.r[b] - teams.r[a]);
  const out = {};
  order.forEach((t, i) => {
    const tid = idxAll.resolve(t); if (!tid) return;
    const c = teams.conf[t] || null;
    out[tid] = { team: t, srs: Math.round(teams.r[t] * 10) / 10, teamZ: (teams.r[t] - m) / sd, conf: c, confZ: cm[c] != null ? (cm[c] - cmm) / cms : 0,
      confRank: confRank[c] ?? null, teamRank: i + 1, teams: order.length };
  });
  console.log(`FCS SRS: ${order.length} teams, average FCS team ${FCS_GAP} points a game below the average FBS team; ${Object.keys(cm).length} conferences`);
  return out;
})();
const pfnCount = d => Object.fromEntries(POS.map(p => [p.g, new Set(pfn[p.g].filter(r => r.season === SEASON && r.division === d).map(r => norm(r.name) + '|' + r.team)).size]));
const nFbs = pfnCount('FBS'), nFcs = pfnCount('FCS');
const baseIn = () => ({ pfn, on3, espn, manual, dobStore, recruits, recByName, recAll, teamSp, consensus, health: injuries || {}, teamPlays, qbr, pbp, pbpRel, pbpDowns, oe: oeSeasons, combine });
const gradeAll = () => {
  const fcsTids = [...new Set([...Object.keys(fcsCtx), ...Object.keys(espnFcs.rosters)])];
  const fbs0 = build({ ...baseIn(), other: { n: nFcs, tids: fcsTids } });
  const fcs = build({ ...baseIn(), espn: espnFcs, div: 'FCS', ctx: fcsCtx, other: { n: nFbs, posShift: fbs0.posShift, tids: Object.keys(espn.rosters) } });
  // again with the FCS pool as graded (safeties split off the corner board by ESPN position)
  const nGraded = {}; for (const r of fcs.all) nGraded[r.pos] = (nGraded[r.pos] || 0) + 1;
  const fbs = build({ ...baseIn(), other: { n: nGraded, tids: fcsTids } });
  return [fbs, fcs];
};
// calibration (--calibrate-fcs): the FCS translation offset that gives FCS players their share of NFL outcomes
if (ARGS.has('--calibrate-fcs')) {
  const share = (a, b, f) => { const x = b.all.filter(r => r.fv >= f).length, y = a.all.filter(r => r.fv >= f).length; return x / Math.max(1, x + y); };
  if (process.env.SLOPE) FCS_TR.slope = +process.env.SLOPE;
  for (const off of (process.env.OFFS || '-1.0,-1.1,-1.2,-1.3,-1.4,-1.5').split(',').map(Number)) {
    FCS_TR.off = off; const [a, b] = gradeAll();
    const top = b.all.slice(0, 3).map(r => `${r.name} ${r.fv}`).join(', ');
    console.log(`slope ${FCS_TR.slope} off ${off}: top ${top}; FCS share FV30+ ${share(a, b, 30).toFixed(3)} (target .048) 40+ ${share(a, b, 40).toFixed(3)} 45+ ${share(a, b, 45).toFixed(3)} (.043) 50+ ${share(a, b, 50).toFixed(3)} (.040) 55+ ${share(a, b, 55).toFixed(3)} (.026) 60+ ${share(a, b, 60).toFixed(3)} (.02-.04) 70+ ${share(a, b, 70).toFixed(3)} (.018)`);
  }
  process.exit(0);
}
let [out, outFcs] = gradeAll();
if (!ARGS.has('--no-dob') && await fetchDobs(out.players, dobStore)) {
  const sorted = Object.fromEntries(Object.entries(dobStore).sort(([a], [b]) => a.localeCompare(b)));
  fs.writeFileSync(DOBS, JSON.stringify(sorted, null, 1) + '\n');
  [out, outFcs] = gradeAll();   // ages feed the model, so grade again
}
if (!NORM && !ARGS.has('--calibrate-fcs')) {
  fs.writeFileSync(NORM_FILE, JSON.stringify({ asof: new Date().toISOString().slice(0, 10), season: SEASON,
    note: 'the FV reference population per position (scripts/fetch_cfb.mjs NORM): composite mean, SD, position shift, pool sizes',
    ...JSON.parse(JSON.stringify(NORM_LIVE, (k, v) => typeof v === 'number' ? Math.round(v * 1e6) / 1e6 : v)) }, null, 1) + '\n');
  console.log(`froze the FV reference population in ${NORM_FILE}`);
}
await teamLogos(out);
await teamLogos(outFcs);
{
  const share = f => { const x = outFcs.all.filter(r => r.fv >= f).length, y = out.all.filter(r => r.fv >= f).length; return Math.round(1000 * x / Math.max(1, x + y)) / 1000; };
  out.fcs = { population: outFcs.population, gap: FCS_GAP, tr: FCS_TR, w: FCS_W, up: FCS_UP, hist: FCS_HIST,
    share: { 30: share(30), 45: share(45), 50: share(50), 60: share(60) }, target: { 30: 0.048, 45: 0.043, 50: 0.04, 60: 0.042 },
    moveUp: outFcs.all.filter(r => r.moveUp).length, dist: outFcs.dist.all, nilCurve: outFcs.nilCurve, nilDiscount: nilDiscount(outFcs.nilCurve, out.nilCurve),
    teams: [...new Set(outFcs.all.map(r => r.team))].sort(), confs: [...new Set(outFcs.all.map(r => r.conf).filter(Boolean))].sort() };
  console.log('FCS:', JSON.stringify({ population: out.fcs.population, share: out.fcs.share, moveUp: out.fcs.moveUp }));
}

// movers: each update keeps a snapshot of every grade; the board shows the change since the weekly post, against the
// newest snapshot on or before last Wednesday (re-runs on the same day replace that day's snapshot; the window's snapshots and
// the one before it are kept). Snapshots carry the model version, so a model change starts the movers over instead of
// reporting its own churn.
const MODEL_VERSION = 'mean-2026-10';   // the headline FV at the mean outcome: no movers against the old grades
const key = r => `${r.name}|${r.team}|${r.pos}`;
const hist = fs.existsSync(HISTORY) ? JSON.parse(fs.readFileSync(HISTORY, 'utf8')) : { snapshots: [] };
// the weekly CFB post is Wednesday morning in the regular season and Monday from Dec 7 2026 through the bowls (Noah,
// Nov 28 2026; data/seasons/cfb.json "post", scripts/season.mjs; POST_HOUR 10 New York): moves count from the board as
// last posted. Snapshots are dated on that post clock: the New York date, the next day once the post day's post has
// gone out, so later runs that day never overwrite the posted snapshot
const POST_HOUR = 10;
const BOARD_DAY = (() => {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit',
    day: '2-digit', hour: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value]));
  const t = new Date(`${p.year}-${p.month}-${p.day}T12:00:00Z`);
  const day = t.toISOString().slice(0, 10);
  return (t.getUTCDay() === postWd('cfb', day, 3) && +p.hour >= POST_HOUR ? new Date(+t + 86400e3) : t).toISOString().slice(0, 10);
})();
const WEEK_AGO = lastPost('cfb', BOARD_DAY, 3);
const base = hist.snapshots.filter(h => h.date <= WEEK_AGO && h.v === MODEL_VERSION).at(-1)
  ?? hist.snapshots.filter(h => h.date < BOARD_DAY && h.v === MODEL_VERSION)[0];   // a history under a week old: its oldest
out.since = base?.date ?? null;
// FBS and FCS in one list, ranked together (ovr): the holistic board
const merged = () => {
  const e = [...out.all, ...outFcs.all].sort((a, b) => (b.fv ?? -1) - (a.fv ?? -1) || (b.plus - a.plus) || (b.fvx ?? b.fv) - (a.fvx ?? a.fv) || (b.comp ?? 0) - (a.comp ?? 0));
  e.forEach((r, i) => { r.ovr = i + 1; });
  return e;
};
const everyone = merged();
// the move is in rank, not in the grade (Noah, Nov 26 2026): the player's place by FV among everyone graded then against
// his place by FV among everyone graded now (the snapshots hold FV only, so players level on FV share a place; + = up)
const placeBy = fvs => { const v = fvs.filter(x => x != null).sort((a, b) => b - a);
  return x => { let lo = 0, hi = v.length; while (lo < hi) { const m = (lo + hi) >> 1; if (v[m] > x) lo = m + 1; else hi = m; } return lo + 1; }; };
const placeThen = base ? placeBy(Object.values(base.fv)) : null, placeNow = placeBy(everyone.map(r => r.fv));
for (const r of everyone) {
  const was = base?.fv[key(r)];
  // FCS players are new to the snapshots: no movers for them until a snapshot carries them
  r.delta = base && r.fv != null && (r.div !== 'FCS' || base.fcs) ? (was == null ? 'new' : placeThen(was) - placeNow(r.fv)) : null;
}
hist.snapshots = hist.snapshots.filter(h => h.date !== BOARD_DAY);
hist.snapshots.push({ date: BOARD_DAY, v: MODEL_VERSION, fcs: true, fv: Object.fromEntries(everyone.filter(r => r.fv != null).map(r => [key(r), r.fv])) });
{
  const keep = hist.snapshots.filter(h => h.date <= WEEK_AGO).at(-1)?.date ?? '';
  hist.snapshots = hist.snapshots.filter(h => h.date >= keep);
}
fs.writeFileSync(HISTORY, JSON.stringify(hist) + '\n');

// every graded player, for the database view: column arrays keep it small (fetched by the page)
for (const r of everyone) { r.on3l = r.links.on3; r.espnl = r.links.espn; }
const COLS = ['report', 'on3l', 'espnl', 'photo', 'star', 'riser', 'riserWhy', 'inj', 'arch', 'badges', 'rbRole', 'rbSd', 'rbPd', 'snapShare', 'name', 'pos', 'spot', 'team', 'logo', 'conf', 'cls', 'elig', 'age', 'ageEst', 'ht', 'wt', 'pfn', 'pfnLabel',
              'snaps', 'on3', 'cons', 'consRk', 'consN', 'xnil', 'ynil', 'znil', 'fv', 'plus', 'posRank', 'ovr', 'draft27', 'parts', 'bmi', 'delta', 'div', 'move', 'moveWhy', 'moveOdds', 'multi', 'up', 'moveUp', 'draftP', 'retP', 'dect', 'dectL', 'dectD', 'dectM', 'dectP', 'dectT', 'kp', 'fvx',
              'transferP', 'stayP', 'lock', 'tWhy', 'homeMi', 'inState', 'sav', 'war', 'waa', 'xv', 'carried', 'src', 'fvd', 'fvg', 'mk', 'fvs', 'mz'];
// carried over: a player PFN stops listing mid-season (its playing-time cutoff moves; ~620 low-snap backups fell
// off on Oct 19) keeps the row he had when last listed, marked with that date, until PFN lists him again or the
// season turns. Read before the first write; the ARKLIST star is re-applied
const PREV_ALL = readCfbAll(ROOT);   // cfb-all + cfb-detail merged (scripts/cfb_all.mjs)
const carriedRows = now => {
  if (!PREV_ALL?.asof || PREV_ALL.asof < `${SEASON}-08-01`) return [];
  // the same player listed again under another spelling ("Roosevelt Andrews III" / "Roosevelt Andrews") or found by
  // his ESPN id isn't carried: the shared name rules (scripts/names.mjs) on his team, at a position that fits. ESPN
  // backups are rebuilt on every write, so they aren't carried either
  const espnId = r => (/\/id\/(\d+)/.exec(r.espnl || '') || [])[1] || null;
  const ids = new Set(now.map(espnId).filter(Boolean)), m = new Matcher(now, { name: 'name', team: 'team', pos: 'pos', id: espnId });
  const ark = new Set(ARKLIST['college-football'] || []);
  // a row kept under a source's old school name (Sam Houston State) is read under the name the alias gives it, so the
  // roster listed again under that name isn't carried a second time
  const aliasTeam = r => { const t = r.team && (TEAM_ALIAS[r.team.toLowerCase().replace(/\s+/g, '')] || TEAM_ALIAS[norm(r.team)]);
    return t && t !== r.team ? { ...r, team: t, logo: r.logo || now.find(x => x.team === t && x.logo)?.logo || null } : r; };
  // and a row kept from before the lost-letter repair ("Dakota Qui��onez") is read back from his school's ESPN roster
  const tix = teamIndex({ ...(espnFcs?.teams || {}), ...(espn?.teams || {}) });
  const roster = t => [...now.filter(x => x.team === t).map(x => x.name),
    ...(espn?.rosters?.[tix.resolve(t)] || espnFcs?.rosters?.[tix.resolve(t)] || []).map(a => a.name)];
  const fixName = r => /�/.test(r.name || '') ? { ...r, name: repairName(r.name, roster(r.team)) } : r;
  // a row kept from before its school had a logo takes the school's (the ESPN backups find board players by the logo's
  // team id, so without it UTRGV's carried rows came back a second time as backups)
  const logoOf = {}; for (const x of now) if (x.team && x.logo) logoOf[x.team] ??= x.logo;
  // one carried row a player: two kept under the old and new school name (Sam Houston State / Sam Houston) both
  // survive the alias, so the latest listing stays (a specialist's K and P rows are two rows on purpose)
  const once = new Set(), onceKey = r => `${norm(r.name || '')}|${r.team}|${r.pos === 'K' || r.pos === 'P' ? r.pos : ''}`;
  return PREV_ALL.rows.map(a => fixName(aliasTeam(Object.fromEntries(PREV_ALL.cols.map((c, j) => [c, a[j]])))))
    .filter(r => r.src !== 'espn' && !(espnId(r) && ids.has(espnId(r))) && !m.find(r.name, { team: r.team, pos: r.pos, id: espnId(r), crossTeam: 'none' })[0])
    .sort((a, b) => String(b.carried || PREV_ALL.asof).localeCompare(String(a.carried || PREV_ALL.asof)))
    .filter(r => !once.has(onceKey(r)) && once.add(onceKey(r)))
    .map(r => ({ ...r, ...(r.age > 35 ? { age: null, ageEst: r.elig ? r1(18.4 + r.elig) : null } : {}),   // an impossible age kept from an older build
      logo: r.logo || logoOf[r.team] || null,
      carried: r.carried || PREV_ALL.asof, delta: null, ovr: null, star: ark.has(r.name) || ark.has(`${r.name}|${r.team}`) || null }));
};
// yNIL for the players the pay split doesn't list, from the same budget as the listed ones (NIL_BENCH). A carried row
// keeps the yNIL he had against his teammates' (moved by the median change of the listed players since that board), his
// xNIL and zNIL in step with it. An ESPN backup is paid XNIL.bench x the median listed player at his position on the
// team, a kicker or punter XNIL.spec x e^(XNIL.specFv (FV - 37)) x the team's median listed player (XNIL.specBench for
// an ESPN backup); both held out on the College Sports Commission's pay percentiles (scripts/research/nil_nov27).
// Their xNIL: each group's pay in a market (P4, G5, FCS) shared by worth (position price x AV at FV for backups, the
// FV curve for specialists), so the group's zNIL sums to zero and reads who is paid over or under his group's rate
const P4_CONFS = new Set(['SEC', 'Big Ten', 'Big 12', 'ACC']);
const benchNil = (now, kept, extra) => {
  const key = r => `${r.div}|${r.team}`, med = v => { const s = [...v].sort((a, b) => a - b); return s.length ? (s[(s.length - 1) >> 1] + s[s.length >> 1]) / 2 : null; };
  const spec = r => r.pos === 'K' || r.pos === 'P', k1 = x => Math.round(x / 1000) * 1000;
  const kb = x => (x < 1e4 ? Math.max(100, Math.round(x / 100) * 100) : k1(x));     // small pay to the nearest $100
  const live = {}, prev = new Map();
  for (const r of now) if (r.ynil > 0 && !spec(r)) (live[key(r)] ||= []).push(r);
  if (PREV_ALL?.rows) { const c = Object.fromEntries(PREV_ALL.cols.map((k, i) => [k, i]));
    for (const a of PREV_ALL.rows) if (a[c.ynil] > 0 && !a[c.carried] && a[c.src] !== 'espn') prev.set(`${a[c.div]}|${a[c.team]}|${a[c.name]}|${a[c.pos]}`, a[c.ynil]); }
  const by = {}, slot = r => (by[key(r)] ||= { c: [], e: [], s: [] });
  for (const r of kept) if (r.ynil > 0 && !spec(r)) slot(r).c.push(r);
  for (const r of extra) (spec(r) ? slot(r).s : slot(r).e).push(r);
  for (const r of [...now, ...kept]) if (spec(r)) slot(r).s.push(r);
  const posList = Object.keys(STARTERS), bNow = nilMarket?.bNow;
  const posW = g => { const i = posList.indexOf(g === 'DT' ? 'DL' : g); return (bNow && i > 0 ? Math.exp(bNow[3 + i]) : 1) * Math.exp(posPay(g === 'DT' ? 'DL' : g)); };
  const specW = r => (r.src === 'espn' ? XNIL.specBench / XNIL.spec : Math.exp(XNIL.specFv * ((r.fv ?? 37) - 37)));
  const pools = {};      // market|group -> { y, w, rows }
  for (const [k, { c, e, s }] of Object.entries(by)) {
    const ps = live[k]; if (!ps) { for (const r of [...c, ...s]) r.xnil = r.ynil = r.znil = null; continue; }
    const sh = NIL_BENCH[k] || 0, y0 = p => p.ynil / (1 - sh), B = ps.reduce((a, p) => a + y0(p), 0);
    const S = med(ps.filter(p => prev.has(`${k}|${p.name}|${p.pos}`)).map(p => prev.get(`${k}|${p.name}|${p.pos}`) / y0(p))) ?? 1 - sh;
    const all = med(ps.map(y0)), at = {};
    for (const p of ps) (at[p.pos] ||= []).push(y0(p));
    const wc = c.map(r => r.ynil / S), we = e.map(r => XNIL.bench * (med(at[r.pos] || []) ?? all)), ws = s.map(r => XNIL.spec * specW(r) * all);
    const W = B + [...wc, ...we, ...ws].reduce((a, b) => a + b, 0);
    c.forEach((r, i) => { const y = Math.max(1000, k1(B * wc[i] / W)), x = r.xnil != null ? k1(r.xnil * y / r.ynil) : null;
      r.ynil = y; r.xnil = x; r.znil = x != null ? x - y : null; });
    const m = ps[0].div === 'FCS' ? 'fcs' : P4_CONFS.has(ps[0].conf) || String(ps[0].tid) === '87' ? 'p4' : 'g5';
    const put = (r, y, g, w) => { r.ynil = kb(y); r.xnil = r.znil = null; if (r.ynil) { const q = (pools[`${m}|${g}`] ||= { y: 0, w: 0, rows: [] }); q.y += r.ynil; q.w += w; q.rows.push([r, w]); } };
    e.forEach((r, i) => put(r, B * we[i] / W, 'e', posW(r.pos) * (avOf(r.fv ?? 20) + avOf(30))));
    s.forEach((r, i) => put(r, B * ws[i] / W, 's', specW(r)));
  }
  for (const q of Object.values(pools)) for (const [r, w] of q.rows) { r.xnil = kb(q.y * w / q.w); r.znil = r.xnil - r.ynil; }
};
fs.mkdirSync(path.dirname(ALL_OUT), { recursive: true });
const PRIORS = path.join(ROOT, 'data', 'cfb_draft_priors.json');
// pre-draft meetings by NFL team (scripts/nfl_meetings.py -> scripts/data/nfl_meetings/<draft year>.json, logged by the
// board workflow once WalterFootball's page exists): { team: { compact name: 2 (top-30 visit or private workout) | 1 } }
// for the mock's MEET_LN (cfb_teams.mjs); {} before the page exists
const MEET_F = path.join(ROOT, 'scripts', 'data', 'nfl_meetings', `${SEASON + 1}.json`);
const meetings = (() => {
  const out = {};
  if (!fs.existsSync(MEET_F)) return out;
  for (const [team, rows] of Object.entries(JSON.parse(fs.readFileSync(MEET_F, 'utf8')).teams || {}))
    for (const [name, , , tags] of rows) {
      const k = compact(name), v = (tags || []).some(t => t === 'T30' || t === 'PRI') ? 2 : 1;
      (out[team] ||= {})[k] = Math.max(out[team][k] || 0, v);
    }
  return out;
})();
const draftPriors = () => ({ ...(fs.existsSync(PRIORS) ? JSON.parse(fs.readFileSync(PRIORS, 'utf8')) : {}), combine, meetings });
// Draft% (draftOdds in cfb_teams.mjs) is refreshed on every write, so it follows the latest FV and consensus;
// Transfer% (cfb_transfer.mjs) once its inputs are in (tctx, below), after Draft%, which sets its floor on leaving
let tctx = null;
// carried prospects (Noah, Dec 21): a draft-eligible player PFN stopped listing who is still on a consensus board (Ahmad Hardy,
// Brauntae Johnson) stays in the draft pool, so Draft% and the mocks see him; built once from the first write's carried rows,
// and each write's carried row takes his draft fields from it (CARRY_DRAFT)
let carriedPros = null;
const prosOf = () => carriedPros ??= carriedRows(merged()).filter(r => r.draft27 && r.consRk != null && r.fv != null);
const CARRY_DRAFT = ['draftP', 'retP', 'dect', 'dectL', 'dectD', 'dectM', 'dectP', 'dectT', 'retLock', 'portLock', 'mk'];
let payK = null;      // school pay per market dollar from the last written roster (bench and carried rows in), for DECT's college side
let offRows = [];     // the last write's carried rows and ESPN backups: on the board file, outside the graded pool (the portal leans read them)
const idOfTeam = r => /logos\/(\w+)\.png/.exec(r.logo || '')?.[1] || null;      // the school's ESPN id, from his logo
const writeAll = () => {
  // a reported return for next season from Nov 20 on (the declare window scripts/return_news.py tested) keeps him in school
  if (tctx?.locks) for (const r of [...out.all, ...outFcs.all]) { const lk = tctx.locks.get(tctx.norm(r.name) + '|' + r.tid); r.retLock = lk && lk.date >= `${SEASON}-${RET_FROM}` ? 1 : null; }
  // the declaration tracker's newest report rules (Noah, Dec 15): returning (headline, re-sign, Noah's word) locks him in school
  // (Dec 11), in the transfer portal locks him out of the draft (portLock), declared after either clears both
  try {
    const dec = JSON.parse(fs.readFileSync(new URL('../static/data/cfb-declare.json', import.meta.url), 'utf8'));
    if (dec.draft === SEASON + 1) for (const r of [...out.all, ...outFcs.all, ...prosOf()]) {
      const st = dec.by[`${r.name}|${r.team}`]?.[0];
      r.portLock = st === 'P' ? 1 : null; r.decLock = st === 'D' ? 1 : null;
      // U: a lone return report for a top prospect, held until a second outlet backs it (scripts/cfb_declare_track.py held())
      if (st === 'R') r.retLock = 1; else if (st === 'D' || st === 'P' || st === 'U') r.retLock = null;
    }
  } catch { /* no tracker file yet */ }
  let inPortal = null, backAt = null;
  // the declare file lists draft-eligible players only: an underclassman in the portal (data/cfb_portal_track.json, open or
  // committed) is in the portal too. The draft pool is draft-eligible rows, so this moves no draft odds
  try {
    const K = JSON.parse(fs.readFileSync(new URL('../data/cfb_portal_track.json', import.meta.url), 'utf8'));
    if (K.cycle === SEASON + 1) {
      const inP = new Set(K.players.filter(x => x.st === 'open' || x.st === 'done').map(x => `${x.name}|${x.from}`));
      for (const r of [...out.all, ...outFcs.all]) if (!r.draft27 && !r.retLock && inP.has(`${r.name}|${r.team}`)) r.portLock = 1;
      inPortal = inP; backAt = new Set(K.players.filter(x => x.st === 'back').map(x => `${x.name}|${x.from}`));
    }
  } catch { /* no portal tracker file yet */ }
  draftOdds([...out.all, ...outFcs.all, ...prosOf()], { ...draftPriors(), asof: out.asof, draftYear: SEASON + 1, ...(payK ? { payK } : {}) });
  // FBS% can't exceed the chance he isn't drafted
  for (const r of outFcs.all) if (r.up != null) { r.upRaw ??= r.up; r.up = Math.min(r.upRaw, Math.round((1 - (r.draftP || 0)) * 100) / 100); r.moveUp = r.up >= FCS_UP.flag || null; }
  if (tctx) transferOdds([...out.all, ...outFcs.all], tctx);
  const now = merged(), kept = carriedRows(now);
  if (kept.length) console.log(`cfb-all: ${kept.length} players carried over (no longer listed by PFN), ${prosOf().length} of them in the draft pool`);
  { const pk = new Map(prosOf().map(p => [`${p.name}|${p.team}|${p.pos}`, p]));
    for (const r of kept) { const p = pk.get(`${r.name}|${r.team}|${r.pos}`); if (p) for (const c of CARRY_DRAFT) r[c] = p[c] ?? null; } }
  // a carried row keeps the Transfer% of the last build that graded him, so what is known since then goes over it (knownOdds in
  // scripts/cfb_transfer.mjs, as for a graded row): in the portal, or back at his school by a report
  if (tctx && inPortal) for (const r of kept) {
    const k = `${r.name}|${r.team}`, tid = idOfTeam(r), lk = tid ? tctx.locks?.get(tctx.norm(r.name) + '|' + tid) : null;
    r.portLock = inPortal.has(k) ? 1 : null;
    if (r.portLock) { if (r.draftP != null) r.draftP = Math.min(r.draftP, PORTAL_LOCK); }
    else if (backAt.has(k)) r.retLock = 1;
    const kn = knownOdds(r, !!lk, tctx.lockP, tctx.stay, (r.snaps ?? 0) > 0);
    if (kn) { r.transferP = Math.round(kn.transferP * 1000) / 1000; r.stayP = Math.round(kn.stayP * 1000) / 1000; r.tWhy = null; }
    r.lock = lk && !r.portLock ? [lk.state === 'pending' ? 'pending' : 'signed', lk.amt ?? null, lk.date] : null;
  }
  // ESPN backups (scripts/cfb_espn_backups.mjs): roster players the board doesn't grade, scored up from the 20 floor
  const extra = espnBackups([...now, ...kept], [{ div: 'FBS', ...espn }, { div: 'FCS', ...espnFcs }],
    { season: SEASON, stars: new Set(ARKLIST['college-football'] || []), recById: recruits, log: s => { if (!(writeAll.logged ||= new Set()).has(s)) console.log(s); writeAll.logged.add(s); } });
  benchNil(now, kept, extra);
  offRows = [...kept, ...extra];
  // carried players rank in with the rest (board rank and position rank in FV order), in the file only
  // ESPN backups and carried rows: the FV outlook from the board fields they have
  // (from the grade, fvg; a row carried from a file written before the mean headline has its grade in fvx), then the
  // headline at the mean like everyone else
  for (const r of [...kept, ...extra]) {
    const g = r.fvg ?? r.fvx, z = g != null ? cfbZ({ pos: r.pos === 'DT' ? 'DL' : r.pos, cls: r.cls, years: r.years, noRec: !!r.noRec, cons: r.consRk != null, fv: g }) : null;
    // a carried row keeps the headline and range it was built with (its recruiting record isn't in the file, so a
    // recomputed range would read a walk-on as recruited); a backup gets both from the same z
    if (g != null && r.pos !== 'K' && r.pos !== 'P' && !(r.fvg != null && r.fvd)) r.fvd = fvdOf(fvDist('cfb', g, z));
    if (z) atMean(r, z);
  }
  const rows = [...now, ...kept, ...extra].sort((a, b) => (b.fv ?? -1) - (a.fv ?? -1) || (b.plus - a.plus) || (b.fvx ?? b.fv) - (a.fvx ?? a.fv) || (b.comp ?? 0) - (a.comp ?? 0));
  { const k = schoolPayK(rows); payK = Object.fromEntries([...new Set(rows.map(r => r.team))].map(t => [t, k(t)]).filter(([, v]) => v != null)); }
  const ovr = new Map(rows.map((r, i) => [r, i + 1])), prk = new Map(), seen = {};
  if (kept.length || extra.length) for (const r of rows) if (r.fv != null && r.posRank != null) { const k = `${r.div}|${r.pos}`; prk.set(r, seen[k] = (seen[k] || 0) + 1); }   // position rank is within the division, as build()
  const val = (r, c) => c === 'fvs' ? fvSteps(r) : c === 'ovr' ? ovr.get(r) : c === 'posRank' && prk.has(r) ? prk.get(r) : c === 'photo' ? photoCode(r) : c === 'fv' && r.fv != null ? fvOf('cfb', r.fvx, r.fv) : r[c] ?? null;
  // two files (scripts/cfb_all.mjs): the table's columns in cfb-all.json, the scouting report's in cfb-detail.json
  const size = writeCfbAll({ asof: out.asof, cols: COLS, rows: rows.map(r => COLS.map(c => val(r, c))), measure: measureWeights() }, ROOT);
  writeComps(rows.filter(r => r._comp).map(r => ({ key: `${r.name}|${r.team}`, ...r._comp })), COMPS_OUT);
  // Cloudflare Pages refuses any one file over 25 MiB, and the whole deploy with it
  for (const [k, b] of Object.entries(size)) { const mib = b / 2 ** 20;
    if (mib > 23) console.log(`cfb-${k}: WARNING ${mib.toFixed(1)} MiB, Cloudflare's per-file limit is 25 MiB`); } };
// the FV inputs dropdown's steps (assets/js/cfb.js): [key, FV] from the first grade to the unrounded headline fvx, in
// the order the build applies them: g scarcity grade of the composite, fr NFL frame, yr years in college, cs consensus
// boards, hl out for the season, kp specialist grade (K/P), b/ac/pd ESPN-backup parts, cl the 20-80 limits (whatever
// the steps above don't account for), mn mean outcome (grade fvg -> mean of its FV distribution), rt return production
// (after the mean). They sum to fvx; the page adds the headline scale (fvOf stretch + rounding). A carried row keeps
// the steps it was written with
function fvSteps(r) {
  const s = r.fvs; if (!s || r.fvx == null) return null;
  if (s.some(x => x[0] === 'mn' || x[0] === 'rt' || x[0] === 'cl')) return s;
  const r2 = x => Math.round(x * 100) / 100, out = s.filter(x => x[1]).map(x => [x[0], r2(x[1])]);
  const pre = r.fvg ?? r.fvx - (r.retFV || 0), sum = out.reduce((a, x) => a + x[1], 0);
  if (Math.abs(pre - sum) >= 0.01) out.push(['cl', r2(pre - sum)]);
  if (r.fvg != null && Math.abs(r.fvx - (r.retFV || 0) - r.fvg) >= 0.01) out.push(['mn', r2(r.fvx - (r.retFV || 0) - r.fvg)]);
  if (r.retFV) out.push(['rt', r.retFV]);
  return out;
}
// photo: 1 when it is ESPN's standard headshot for the player's ESPN id (espnl), which the readers rebuild
// (layouts/partials/cfbjs.html, scripts/backup_watch_cfb.mjs); 24k copies of the URL were 1.9 MB of cfb-all.json
const ESPN_HS = 'https://a.espncdn.com/i/headshots/college-football/players/full/';
function photoCode(r) {
  const id = /\/id\/(\d+)/.exec(r.espnl || '')?.[1];
  return id && r.photo === `${ESPN_HS}${id}.png` ? 1 : r.photo ?? null;
}
writeAll();
// the first pass names the first and second year backups whose ESPN stat line is needed (a sitter is one with none)
if (await refreshLines(SEASON).catch(e => { console.log('ESPN backup stat lines not read:', e.message); return 0; })) writeAll();
// teams, staff, mock draft
const fbsIds = new Set(Object.keys(espn.rosters));
const idxTeams = teamIndex(espn.teams);
const byEspn = (list, f) => Object.fromEntries((list || []).map(x => [idxTeams.resolve(x.team), f(x)]).filter(([k]) => k));
const gone = new Set(out.all.filter(r => /season/i.test(r.inj || '')).map(r => `${r.name}|${r.team}|${r.pos}`));
const teamList = games ? teamModels(out.all, espn.teams, games, fbsIds, { gone,
  lastGames, sp: byEspn(spLast, x => x.rating), adv: byEspn(advanced, x => x) }) : [];
// the coming week: the earliest week with a game still to kick off. A week whose last games are under way (a late
// Saturday build) or postponed rolls to the next one, so the slate, projections and game table aren't left on 2 games
const nextWeek = games?.filter(g => !g.done && !(Date.parse(g.date) <= Date.now())).map(g => g.week).sort((a, b) => a - b)[0] ?? null;
// projected top performers: this season's player stat lines (CFBD, one call a run)
// the game model (scripts/cfb_model.mjs): CFBD games, advanced box scores and closing lines for this season
// and the two before (past seasons pulled once), venues, talent, returning production, QB EPA; weather from
// Open-Meteo, cached by game. A failed source falls back to its cache; with none, the slate keeps Elo alone.
const once = (name, q) => source(name, () => hasCache(name) ? readCache(name) : cfbd(q));
const cur = (name, q) => source(name, () => cfbd(q));
const MD = { games: {}, adv: {}, lines: {}, sp: {}, talent: {}, returning: {}, drives: {} };
for (const S of [SEASON - 2, SEASON - 1, SEASON]) {
  const get = S === SEASON ? cur : once;
  MD.games[S] = S === SEASON && gamesCfbdNow?.length ? gamesCfbdNow : S === SEASON - 1 && gamesCfbdLast?.length ? gamesCfbdLast : await get(`games${S}cfbd.json`, `games?year=${S}&seasonType=both`);
  MD.adv[S] = S === SEASON && advNow.length ? advNow : await get(`gameadv${S}.json`, `stats/game/advanced?year=${S}&excludeGarbageTime=true`);
  // drives (special teams), kept slim: a season of raw drives is ~15 MB
  MD.drives[S] = await source(`drives${S}.json`, async () => S < SEASON && hasCache(`drives${S}.json`) ? readCache(`drives${S}.json`) : slimDrives(await cfbd(`drives?year=${S}`)));
  if (S > SEASON - 2) {
    MD.lines[S] = await get(`lines${S}.json`, `lines?year=${S}`);
    MD.talent[S] = await once(`talent${S}.json`, `talent?year=${S}`);
    MD.returning[S] = await once(`returning${S}.json`, `player/returning?year=${S}`);
  }
  if (S < SEASON) MD.sp[S] = await once(`sp${S}.json`, `ratings/sp?year=${S}`);
}
// situational splits (early downs, 3rd downs, red zone) and coach decisions (4th downs, pass rate by situation)
// for this season and last, from CFBD plays: one call per
// week, reduced on arrival to counts per game and offense (sitByGame); finished weeks pulled once, the latest refreshed
MD.sit = {};
for (const S of [SEASON - 1, SEASON]) {
  const weeks = [...new Set((MD.games[S] || []).filter(g => g.completed).map(g => `${g.seasonType}|${g.week}`))]
    .map(k => k.split('|')).sort((a, b) => (a[0] === b[0] ? 0 : a[0] === 'postseason' ? 1 : -1) || a[1] - b[1]);
  MD.sit[S] = {};
  for (const [i, [type, w]] of weeks.entries()) {
    const name = `sit2-${S}${type === 'postseason' ? 'p' : 'w'}${w}.json`, latest = S === SEASON && i === weeks.length - 1;
    const pull = async () => sitByGame((await cfbd(`plays?year=${S}&week=${w}&seasonType=${type}&classification=fbs`)).map(p => ({ g: p.gameId, o: p.offense,
      q: p.period, ytg: p.yardsToGoal, dn: p.down, ds: p.distance, y: p.yardsGained, t: p.playType,
      sm: p.offenseScore != null && p.defenseScore != null ? p.offenseScore - p.defenseScore : null })));
    const v = hasCache(name) && (!latest || OFFLINE) ? readCache(name) : await source(name, pull);
    Object.assign(MD.sit[S], v || {});
  }
  console.log(`situational splits ${S}: ${Object.keys(MD.sit[S]).length} team games`);
}
MD.venues = await once('venues.json', 'venues');
MD.teamsFbs = await once(`teamsfbs.json`, `teams/fbs?year=${SEASON}`);
MD.ppaqb = await cur(`ppaqb${SEASON}.json`, `ppa/players/season?year=${SEASON}&position=QB&excludeGarbageTime=true`);
MD.weather = hasCache('weather.json') ? readCache('weather.json') : {};
// returning production for the game model, a backtestable stand-in for FV (which has no history): each team's
// returning players valued at their season S-1 PFN score (z within position and season, either division on the FBS
// curve) times S-1 snaps (per 700); the QB (the team's highest) and everyone else, each as a z across FBS. Every
// season from 2020 (PFN starts in 2019): the history fit learns the weight on 2020 on. Membership is what was known in
// August (scripts/cfb_ret_war.mjs returning(), shared with the walk-forward): the S-1 players less that April's
// draftees and those on another team's rows in S; PFN's season-S rows (who went on to play there) no longer decide it
MD.pfnRet = returning(Object.fromEntries(POS.map(p => [p.g, pfn[p.g] || []])), { resolve: t => idxTeams.resolve(t) ?? null,
  volume: (q, g) => volume(q, false, g), drafted: await draftsBy(), last: SEASON });
for (const [S, R] of Object.entries(MD.pfnRet)) console.log(`returning production ${S}: ${Object.keys(R).length} teams`);
// roster turnover for the preseason prior (scripts/cfb_roster_prior.py, refreshed by hand each season after week 2):
// 247 class talent, returning QB and skill yards, transfers in, by season and team
{ const f = path.join(ROOT, 'data', 'cfb_roster_prior.json'); MD.roster = fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')).feats || {} : {}; }
// research: the game model's whole input (MD) and the live FV talent, gzipped, for scripts/cfb_game_backtest.mjs
if (process.env.CFB_MD_DUMP) {
  const tl = teamList.filter(t => t.talent != null);
  fs.writeFileSync(process.env.CFB_MD_DUMP, (await import('node:zlib')).gzipSync(JSON.stringify({ ...MD, fvTalent: Object.fromEntries(tl.map(t => [String(t.tid), t.talent])) })));
  console.log(`game model input written to ${process.env.CFB_MD_DUMP}`);
  if (process.env.CFB_MD_DUMP_ONLY) process.exit(0);
}
let model = null;
// the game model fit on history (scripts/cfb_espn_md.mjs: every FBS game since 2015 from ESPN play-by-play, built
// by our own EP model; scripts/cfb_espn_pbp.py --current refreshes this season). The prior and margin weights are
// pooled over every season since 2016, not last season's alone, with returning production (PFN) and 4th-down
// aggressiveness in: held out 2021-26 log loss .4828 vs .4858 and MAE 12.72 vs 12.91 for the CFBD fit on the last
// two seasons (scripts/cfb_hist_backtest.mjs, data/cfb_hist_backtest.json). CFBD stays the fallback, and still
// feeds weather and QB EPA
try {
  const GM = liveInput(SEASON), rf = path.join(ROOT, 'scripts', 'data', 'cfb_roster_feats.json');
  if (GM && GM.games[SEASON]?.some(g => g.completed)) {
    // QB EPA from ESPN's play-by-play (the scale the QB charge is fit on, scripts/cfb_qb_backup.mjs, and current when
    // CFBD's quota is spent); CFBD's season PPA only without it
    const nm = {}; for (const g of GM.games[SEASON]) { nm[g.homeId] = g.homeTeam; nm[g.awayId] = g.awayTeam; }
    const qbE = espnQbPpa(GM.games[SEASON].filter(g => g.completed).map(g => g.id), id => nm[id] || String(id), GM.ep);
    if (qbE.length >= 100) { MD.ppaqb = qbE; console.log(`QB EPA: ${qbE.length} QBs from ESPN play-by-play`); }
    // ESPN FPI runs (scripts/public_ratings.py: history committed, this season refreshed by the cfb-board workflow)
    const ff = path.join(ROOT, 'scripts', 'data', 'public_ratings', 'cfb_fpi.json.gz');
    Object.assign(GM, { ppaqb: MD.ppaqb, weather: MD.weather, pfnRet: MD.pfnRet, roster: fs.existsSync(rf) ? JSON.parse(fs.readFileSync(rf, 'utf8')).feats : MD.roster,
      fpi: fs.existsSync(ff) ? JSON.parse((await import('node:zlib')).gunzipSync(fs.readFileSync(ff))) : null });
    model = await runModel(GM, SEASON, { hist: HIST_FIT });
    writeCache('weather.json', GM.weather);
  }
} catch (e) { console.log(`model (history fit): ${e.stack?.slice(0, 400)}; CFBD fit instead`); }
try {
  if (!model && Object.values(MD.games).every(x => x?.length) && Object.values(MD.adv).every(x => x?.length)) {
    // FV team talent isn't an input: it has no preseason history, and in-season it scored worse on top of the prior
    // (scripts/cfb_weight_audit.mjs). Talent enters through the prior as the 247 composite
    model = await runModel(MD, SEASON);
    writeCache('weather.json', MD.weather);
  }
} catch (e) { console.log(`model: ${e.stack?.slice(0, 400)}`); }
try {
  if (model) {
    const t = model.report.test || model.report.train;
    console.log(`model: test ${model.report.seasons.test ?? model.report.seasons.train} log loss ${t.logLoss} · MAE ${t.mae} (market ${t.maeMarket}) · ATS ${t.ats.all.pct}`);
    // inputs as served against the rows the weights were fit on (cfb_model.mjs inputDrift; check_build.py warns on it)
    const dr = model.report.inputDrift;
    if (dr) console.log(`model inputs: ${dr.n} rows this season through week ${dr.week} against ${dr.nHist} · coverage ${JSON.stringify(dr.cover)} · ` +
      (dr.bad.length ? `OFF THEIR HISTORY: ${dr.bad.map(k => dr.by[k] ? `${k} (d ${dr.by[k].d} sd, sd x${dr.by[k].ratio})` : k).join(', ')}` : 'all inside their history'));
  }
} catch (e) { console.log(`model: ${e.stack?.slice(0, 400)}`); }
const pstats = await source('player_stats.json', () => cfbd(`stats/player/season?year=${SEASON}`));
const gp = {}; for (const g of games || []) if (g.done) for (const id of [g.home, g.away]) gp[id] = (gp[id] || 0) + 1;
// every division's games (CFBD), for per-game player lines: an FCS team plays most of its games off the FBS schedule
const gpAll = { ...gp };
{ const n = {}; for (const g of gamesCfbdNow || []) if (g.completed) for (const t of [g.homeTeam, g.awayTeam]) { const id = idxAll.resolve(t); if (id) n[id] = (n[id] || 0) + 1; }
  for (const [id, k] of Object.entries(n)) gpAll[id] = Math.max(gpAll[id] || 0, k);
  // no CFBD count for a non-FBS team (CFBD down): no per-game line rather than an inflated one
  for (const id of Object.keys(gpAll)) if (!fbsIds.has(id) && !n[id]) delete gpAll[id]; }
// points a game this season, every division's games: scales lines in FBS-FCS games (gamesModel)
const ppgAll = {};
{ const t = {}; for (const g of gamesCfbdNow || []) if (g.completed && g.homePoints != null && g.awayPoints != null)
    for (const [n, pts] of [[g.homeTeam, g.homePoints], [g.awayTeam, g.awayPoints]]) { const id = idxAll.resolve(n); if (id) { const x = (t[id] ||= [0, 0]); x[0] += pts; x[1]++; } }
  for (const [id, [p, c]] of Object.entries(t)) if (c) ppgAll[id] = p / c; }
// kickers and punters (no PFN or On3 grades): each team's field goals over expected and punt value (from
// CFBD drives, scripts/cfb_model.mjs) credited to its kickers and punters by share of attempts, regressed
// (8 kicks, 10 punts), as z across FBS specialists with the longest make (K) and gross average (P). FV on
// a specialist's scale: an NFL team carries one of each and drafts few, so the best college kicker is a
// 50, an average starter ~37. The primary kicker's points over expected per game also price his absence
// in the game projections (special-teams weight from the game model).
const kp = (() => {
  if (!model?.units || !pstats) return { rows: [], byTeam: {} };
  const S = {};
  for (const x of pstats) if (x.category === 'kicking' || x.category === 'punting') {
    const k = `${x.category}|${x.playerId}`; (S[k] ||= { cat: x.category, id: String(x.playerId), name: x.player, team: x.team })[x.statType] = +x.stat;
  }
  const list = Object.values(S).map(r => ({ ...r, tid: idxTeams.resolve(r.team) })).filter(r => r.tid && fbsIds.has(r.tid));
  const tot = {}; for (const r of list) { const t = (tot[r.tid] ||= { fga: 0, no: 0 }); if (r.cat === 'kicking') t.fga += r.FGA || 0; else t.no += r.NO || 0; }
  const z = (xs, x) => { const v = xs.filter(n => n != null), m = v.reduce((a, b) => a + b, 0) / Math.max(1, v.length), sd = Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / Math.max(1, v.length)) || 1; return x == null ? 0 : (x - m) / sd; };
  const K = [], P = [];
  for (const r of list) {
    const u = model.units[r.team] || null; if (!u) continue;
    if (r.cat === 'kicking' && ((r.FGA || 0) >= 1 || (r.XPA || 0) >= 3)) {
      const share = tot[r.tid].fga ? (r.FGA || 0) / tot[r.tid].fga : 0, poe = u.fgPoe * share;
      K.push({ ...r, pos: 'K', poe, rate: poe / ((r.FGA || 0) + 8), poeG: poe / Math.max(1, u.games), xp: r.XPA ? r.XPM / r.XPA : null });
    }
    if (r.cat === 'punting' && (r.NO || 0) >= 3) {
      const share = tot[r.tid].no ? r.NO / tot[r.tid].no : 0, val = u.puntVal * share;
      P.push({ ...r, pos: 'P', val, rate: val / (r.NO + 10), ypp: r.YPP ?? (r.YDS / r.NO), in20: r['In 20'] != null ? r['In 20'] / r.NO : null });
    }
  }
  const qk = K.filter(k => (k.FGA || 0) >= 3), qp = P.filter(p => p.NO >= 8);
  for (const k of K) k.score = z(qk.map(x => x.rate), k.rate) + 0.25 * z(qk.map(x => x.LONG), k.LONG) + 0.15 * z(qk.map(x => x.xp), k.xp);
  for (const p of P) p.score = 0.6 * z(qp.map(x => x.rate), p.rate) + 0.3 * z(qp.map(x => x.ypp), p.ypp) + 0.1 * z(qp.map(x => x.in20), p.in20);
  // punter FV input: career net yards over expected a punt (against punts from the same line, same
  // season), shrunk: sum / (punts + 14), from scripts/st_kickers.py (data/st_kickers_cfb.json pcar, by ESPN id). Held out
  // by class (final college seasons 2011-20, NFL seasons as the primary punter within 5 years): with the score log loss
  // better in 8/10 classes, t 3.5, forward 2016-20 better; the kicker grade failed (t 1.5). Weight 1.45 score units a
  // yard (logistic weight ratio), then rescaled to the old score's spread so the specialist FV scale holds.
  try {
    const pc = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'st_kickers_cfb.json'), 'utf8')).pcar || {};
    for (const p of P) { const e = (espn.rosters[p.tid] || []).find(a => a.id === p.id) || (espn.rosters[p.tid] || []).find(a => norm(a.name) === norm(p.name)) || {};
      p.netc = pc[e.id]?.[1] ?? null; }
    const nv = qp.map(x => x.netc).filter(v => v != null), nm = nv.reduce((a, b) => a + b, 0) / Math.max(1, nv.length);
    if (nv.length >= 20) {
      const sdOf = xs => { const m = xs.reduce((a, b) => a + b, 0) / xs.length; return Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length) || 1; };
      const s0 = sdOf(qp.map(x => x.score));
      for (const p of P) p.score2 = p.score + 1.45 * ((p.netc ?? nm) - nm);
      const k = s0 / sdOf(qp.map(x => x.score2));
      for (const p of P) p.score = p.score2 * k;
      console.log(`punters: career net yards over expected for ${nv.length} of ${qp.length}`);
    }
  } catch (e) { console.log(`punters: no st_kickers_cfb.json (${e.message})`); }
  // punter badges (Nov 2 2026): Field Flipper = career net yards over expected (the FV input above, t 3.5 held out);
  // Big Leg = this season's gross yards over expected, shrunk (st_kickers_cfb.json p rows 'leg', year to year r .46).
  // No kicker badge: no kicker stat repeats in college (FG over expected r .10, kickoffs .12) and the kicker grade
  // failed as an FV input (t 1.5)
  { const tierOf = (pool, v) => { const srt = pool.slice().sort((a, b) => a - b); const pc = (srt.filter(x => x < v).length + 0.5 * srt.filter(x => x === v).length) / srt.length;
      const t = BADGE_TIERS.find(([, q]) => pc >= q); return t ? [t[0][0], Math.round(100 * pc)] : null; };
    let legs = {}; try { const d = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'st_kickers_cfb.json'), 'utf8'));
      if (d.pleg) for (const [id, [, v]] of Object.entries(d.pleg)) legs[id] = v; else for (const r of d.p.rows) legs[r.id] = r.leg; } catch { /* no file */ }
    const nf = qp.filter(x => x.netc != null).map(x => x.netc), lg = qp.map(x => legs[x.id]).filter(v => v != null);
    for (const p of P) {
      const b = [];
      if (p.netc != null && nf.length >= 20 && p.NO >= 8) { const t = tierOf(nf, p.netc); if (t) b.push(['Field Flipper', t[0], t[1], 'career net yards over expected a punt']); }
      if (legs[p.id] != null && lg.length >= 20 && p.NO >= 8) { const t = tierOf(lg, legs[p.id]); if (t) b.push(['Big Leg', t[0], t[1], 'gross yards over expected a punt, shrunk']); }
      if (b.length) p.badges = b.sort((x, y) => 'pgsb'.indexOf(x[1]) - 'pgsb'.indexOf(y[1]) || y[2] - x[2]);
    }
  }
  const T = Object.fromEntries(teamList.map(t => [t.tid, t])), stars = new Set([...(manual.stars || []), ...(ARKLIST['college-football'] || [])]);
  const rows = [];
  for (const s of [...K, ...P]) {
    const e = (espn.rosters[s.tid] || []).find(a => a.id === s.id) || (espn.rosters[s.tid] || []).find(a => norm(a.name) === norm(s.name)) || {};
    const t = espn.teams[s.tid] || {}, years = e.years ?? null;
    const fvx = Math.max(25, Math.min(50, 37 + 4.5 * s.score)), fv = Math.round(fvx);
    const line = s.pos === 'K' ? `${s.FGM ?? 0}/${s.FGA ?? 0} FG (long ${s.LONG ?? '—'}), ${s.XPM ?? 0}/${s.XPA ?? 0} XP · ${s.poe >= 0 ? '+' : ''}${r1(s.poe)} pts over expected`
      : `${s.NO} punts, ${r1(s.ypp)} avg, ${s['In 20'] ?? 0} inside the 20 · ${s.val >= 0 ? '+' : ''}${r1(s.val)} pts of field position${s.netc != null ? ` · career net ${s.netc >= 0 ? '+' : ''}${r1(s.netc)} yds over expected a punt` : ''}`;
    const age = e.dob && +e.dob.slice(0, 4) >= SEASON - 35 ? (Date.now() - Date.parse(e.dob)) / 31557600000 : null;   // the board's rule: ESPN's date unless impossible
    rows.push({ name: e.name || s.name, pos: s.pos, spot: null, team: t.name || s.team, tid: s.tid, logo: T[s.tid]?.logo || t.logo || null, color: t.color ? `#${t.color}` : null,
      conf: T[s.tid]?.conf || null, cls: years ? CLASS_NAMES[Math.min(years, 5) - 1] : null, elig: years, age: age ? Math.round(age * 100) / 100 : null, ageEst: !age && years ? r1(18.4 + years) : null,
      ht: e.ht?.replace(/[' "]+/g, '-').replace(/-$/, '') || null, wt: e.wt || null, bmi: bmiOf(inchesOf(e.ht), e.wt) ? r1(bmiOf(inchesOf(e.ht), e.wt)) : null, pfn: null, pfnLabel: line, snaps: null, on3: null, cons: null, xnil: null,
      ...atMean({ fv, fvx: Math.round(fvx * 100) / 100 }, cfbZ({ pos: s.pos, years, fv: fvx })), fvs: [['kp', Math.round(fvx * 100) / 100]], plus: false, star: stars.has(`${e.name || s.name}|${t.name}`) || stars.has(e.name || s.name) || null, draft27: years ? years >= 3 : null, parts: null,
      badges: s.badges || null,
      report: { role: s.pos === 'K' ? 'kicker' : 'punter', plus: s.score >= 0.5 ? [line] : [], minus: s.score <= -0.5 ? [line] : [], line },
      espnl: e.id ? `https://www.espn.com/college-football/player/_/id/${e.id}` : null, photo: e.headshot || null, poeG: s.poeG, score: s.score,
      war: specialistWar(s.pos === 'K' ? s.poe : s.val, model.units[s.team]?.games) });
    rows.at(-1).waa = rows.at(-1).xv = rows.at(-1).war;   // already over an average kicker or punter (ARKV: no parts to add)
  }
  for (const g of ['K', 'P']) rows.filter(r => r.pos === g).sort((a, b) => b.score - a.score).forEach((r, i) => { r.posRank = i + 1; });
  // K+ / P+ for the board's Stat+ column: PFN has no specialist score, so a specialist's percentile at his position
  // is read off the FBS PFN distribution (the same percentile on the scale every other position uses)
  const pf = out.all.map(r => r.pfn).filter(x => x != null).sort((a, b) => a - b);
  for (const g of ['K', 'P']) { const gs = rows.filter(r => r.pos === g);
    for (const r of gs) r.kp = pf.length ? r1(pf[Math.min(pf.length - 1, Math.floor((1 - (r.posRank - 0.5) / gs.length) * pf.length))]) : null; }
  const byTeam = {};
  for (const r of rows.filter(r => r.pos === 'K')) if (!byTeam[r.tid] || (K.find(k => k.name === r.name)?.FGA || 0) > (byTeam[r.tid].fga || 0))
    byTeam[r.tid] = { name: r.name, poeG: r.poeG, fga: K.find(k => k.name === r.name)?.FGA || 0 };
  console.log(`specialists: ${rows.filter(r => r.pos === 'K').length} K, ${rows.filter(r => r.pos === 'P').length} P`);
  return { rows, byTeam };
})();
if (kp.rows.length) {
  // specialists join after the movers pass: give them a division and their own movers (snapshots marked kp carry
  // these grades; older ones hold the replaced PFN-based ones, so no change is reported against those)
  const snap = hist.snapshots.at(-1); snap.kp = true;
  for (const r of kp.rows) {
    r.div = 'FBS'; const was = base?.fv[key(r)];
    snap.fv[key(r)] = r.fv;
  }
  const kpNow = placeBy(Object.values(snap.fv));
  for (const r of kp.rows) { const was = base?.fv[key(r)]; r.delta = base?.kp ? (was == null ? 'new' : placeThen(was) - kpNow(r.fv)) : null; }
  fs.writeFileSync(HISTORY, JSON.stringify(hist) + '\n');
  out.all = [...out.all.filter(r => r.pos !== 'K' && r.pos !== 'P'), ...kp.rows].sort((a, b) => (b.fv ?? -1) - (a.fv ?? -1) || (b.fvx ?? b.fv) - (a.fvx ?? a.fv) || (b.comp ?? 0) - (a.comp ?? 0));
  out.all.forEach((r, i) => { r.ovr = i + 1; });
  writeAll();
}
// Transfer% (scripts/cfb_transfer.mjs, fit in data/cfb_transfer_fit.json by scripts/cfb_transfer_fit.py): ESPN's
// recruiting grades (class year and rank; past classes pulled once), PFN this season, who has played (CFBD stat
// lines), team records (CFBD games, FBS and FCS), hometowns (ESPN rosters) and this season's transfers in (CFBD portal)
const TFIT = path.join(ROOT, 'data', 'cfb_transfer_fit.json');
const portal = await source(`portal${SEASON}.json`, () => cfbd(`player/portal?year=${SEASON}`)) || [];
// the cycle now open (players entering from December for next season): CFBD lists it under next season's year, one call
// a run inside the 6-hour memo, kept slim in scripts/data/cfb_portal_next.json for scripts/cfb_portal_track.py
{
  const n = new Date(), CY = n.getUTCMonth() >= 6 ? n.getUTCFullYear() + 1 : n.getUTCFullYear();
  const nx = CY === SEASON ? portal : await source(`portal${CY}.json`, () => cfbd(`player/portal?year=${CY}`));
  if (Array.isArray(nx)) fs.writeFileSync(path.join(ROOT, 'scripts', 'data', 'cfb_portal_next.json'), JSON.stringify({ cycle: CY, rows: nx.filter(m => m.origin && (m.firstName || m.lastName))
    .map(m => [`${m.firstName || ''} ${m.lastName || ''}`.trim(), m.position || null, m.origin, m.destination || null, m.transferDate?.slice(0, 10) || null, m.stars ?? null, m.rating ?? null]) }) + '\n');
}
const geo = loadGeo(ROOT);
if (fs.existsSync(TFIT)) {
  const ESPN_CORE = 'https://sports.core.api.espn.com/v2/sports/football/leagues/college-football';
  const espnRec = {};
  for (let y = SEASON - 10; y <= SEASON; y++) {
    const name = `espnrec-${y}.json`;
    let list = hasCache(name) && (y < SEASON || OFFLINE) ? readCache(name) : null;
    if (!list) {
      list = await source(name, async () => {
        const acc = [];
        for (let pg = 1; pg <= 10; pg++) {
          const d = await get(`${ESPN_CORE}/recruiting/${y}/athletes?limit=1000&page=${pg}`, 'json');
          for (const it of d.items || []) if (it.athlete?.alternateId) acc.push([it.athlete.alternateId, +it.grade || 0]);
          if (pg >= (d.pageCount || 1)) break;
          await sleep(150);
        }
        return acc;
      }) || [];
    }
    for (const [id, grade] of list) espnRec[id] = { year: y, grade };
  }
  // former schools: every FBS/FCS team whose ESPN season roster listed him, 2021 (the NIL era) through last season,
  // pulled once per season (a past season's lists don't change). The team builder never sends a player back to one.
  const pastTeams = {};
  for (let y = 2021; y < SEASON; y++) {
    const name = `espnros-${y}.json`;
    const lists = hasCache(name) ? readCache(name) : await source(name, async () => {
      const ids = [], out = {};
      for (const g of [80, 81]) for (const it of (await get(`${ESPN_CORE}/seasons/${y}/types/2/groups/${g}/teams?limit=400`, 'json')).items || []) ids.push(/teams\/(\d+)/.exec(it.$ref)[1]);
      for (let i = 0; i < ids.length; i += 16) await Promise.all(ids.slice(i, i + 16).map(async t => {
        out[t] = ((await get(`${ESPN_CORE}/seasons/${y}/teams/${t}/athletes?limit=400`, 'json')).items || []).map(it => /athletes\/(\d+)/.exec(it.$ref)?.[1]).filter(Boolean); }));
      return out;
    });
    for (const [t, list] of Object.entries(lists || {})) for (const a of list) (pastTeams[a] ||= new Set()).add(t);
  }
  for (const r of [...out.all, ...outFcs.all]) { const id = /\/id\/(\d+)/.exec(r.espnl || '')?.[1], s = id && pastTeams[id];
    if (s) { s.delete(r.tid); if (s.size) r._past = s; } }
  console.log(`former schools: ${Object.keys(pastTeams).length} ESPN athletes 2021-${SEASON - 1}, ${[...out.all, ...outFcs.all].filter(r => r._past).length} board players with one`);
  const roster = {};
  for (const src of [espn.rosters, espnFcs.rosters]) for (const list of Object.values(src || {})) for (const a of list) roster[a.id] = a;
  const winp = {}, wl = {};
  for (const g of gamesCfbdNow || []) if (g.completed && g.homePoints != null && g.awayPoints != null) {
    const h = idxAll.resolve(g.homeTeam), a = idxAll.resolve(g.awayTeam);
    if (h) { const x = (wl[h] ||= [0, 0]); x[g.homePoints > g.awayPoints ? 0 : 1]++; }
    if (a) { const x = (wl[a] ||= [0, 0]); x[g.awayPoints > g.homePoints ? 0 : 1]++; }
  }
  for (const [tid, [w, l]] of Object.entries(wl)) if (w + l) winp[tid] = w / (w + l);
  // games played: each player's games with a stat line in CFBD box scores (FBS and FCS, one call per week and
  // division; a finished week's are cached), over his team's games
  const gpl = {}, teamGames = {};
  for (const [tid, [w, l]] of Object.entries(wl)) teamGames[tid] = w + l;
  const wkDone = {};
  for (const g of gamesCfbdNow || []) if (g.seasonType === 'regular') { const x = (wkDone[g.week] ||= [0, 0]); x[1]++; if (g.completed) x[0]++; }
  // a week with a game that never finished (cancelled, postponed) is final once a later week has results: it was
  // pulled again on every run (16 calls a run by week 13 of 2026)
  const lastWk = Math.max(0, ...Object.entries(wkDone).filter(([, [d]]) => d).map(([w]) => +w));
  for (const [w, [d, n]] of Object.entries(wkDone)) {
    if (!d) continue;
    for (const cls of ['fbs', 'fcs']) {
      const name = `gplayers${SEASON}w${w}${cls === 'fbs' ? '' : 'fcs'}.json`;
      const boxes = hasCache(name) && (d === n || +w < lastWk || OFFLINE) ? readCache(name)
        : await source(name, () => cfbd(`games/players?year=${SEASON}&week=${w}&seasonType=regular&classification=${cls}`));
      for (const g of boxes || []) {
        const seen = new Set();
        for (const t of g.teams || []) for (const c of t.categories || []) for (const ty of c.types || []) for (const a of ty.athletes || []) seen.add(String(a.id));
        for (const id of seen) gpl[id] = (gpl[id] || 0) + 1;
      }
    }
  }
  const newcomers = new Set();
  for (const m of portal) { const to = m.destination ? idxAll.resolve(m.destination) : null; if (to) newcomers.add(to + '|' + norm(`${m.firstName} ${m.lastName}`)); }
  // the coaching market's last run (data/cfb_coach_market.json, written later in this script): each FBS job's chance
  // of opening, and coaches' moves for the team builder
  let coachMkt = null; try { coachMkt = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_coach_market.json'), 'utf8')); } catch {}
  const coachOpen = coachMkt ? Object.fromEntries(coachMkt.teams.filter(t => t.open != null).map(t => [t.tid, t.open])) : null;
  // reported returns for next season (scripts/college_returns.py, data/college_returns.json): locked to the roster
  const locks = new Map(); let lockP = null;
  try {
    const CR = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'college_returns.json'), 'utf8')), c = CR.sports?.cfb;
    if (c && c.target === SEASON + 1) for (const x of c.locks || []) { const t = idxAll.resolve(x.team); if (t) locks.set(norm(x.name) + '|' + t, x); }
    lockP = CR.lockP?.cfb ?? null;
  } catch {}
  console.log(`return reports: ${locks.size} locked for ${SEASON + 1}${lockP != null ? `, Transfer% ${lockP}` : ', tag only'}`);
  let stay = null; try { stay = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_portal_stay.json'), 'utf8')); } catch {}
  tctx = { stay, locks, lockP, coachOpen, fit: JSON.parse(fs.readFileSync(TFIT, 'utf8')), season: SEASON, geo, norm, roster, recruits: espnRec, winp, newcomers,
    pfnIx: pfnIndex(pfn, SEASON, n => idxAll.resolve(n), norm, volume), played: new Set((pstats || []).map(x => String(x.playerId))),
    gp: Object.keys(gpl).length ? gpl : null, teamGames };
  writeAll();
  const all = [...out.all, ...outFcs.all], tp = all.filter(r => r.transferP != null);
  console.log(`transfer%: ${tp.length} players, mean ${(tp.reduce((a, r) => a + r.transferP, 0) / Math.max(1, tp.length)).toFixed(3)}; ` +
    `${Object.keys(espnRec).length} ESPN recruits, ${tp.filter(r => r.homeMi != null).length} with a hometown`);
  // team builder (static/data/cfb-builder.json, loaded by the page on demand): each FBS program's offseason plan
  if (teamList.length && nilMarket?.price) {
    // young players' projected next-season FV from the recruit thread's last run (static/data/cfb-recruits.json)
    const RJ = path.join(ROOT, 'static', 'data', 'cfb-recruits.json'), young = {};
    // and next season's newcomers for the depth charts: the class and the players with no snaps, each on the field here
    // with his P(on the field) x the measured chance he's still at this school (the recruit fit's away rates)
    const adds = {};
    try {
      const R = JSON.parse(fs.readFileSync(RJ, 'utf8')), F = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_recruit_fit.json'), 'utf8'));
      for (const y of R.young || []) young[y.tid + '|' + y.name] = y.next;
      const put = (x, here, kind) => { if (x.tid && x.g && x.fvOn != null) (((adds[x.tid] ||= {})[x.g]) ||= []).push({ name: x.name, fv: x.fvOn, stay: x.pOn * here, kind, spot: x.pos, ark: x.ark ?? null }); };
      for (const x of R.redshirts || []) put(x, 1 - (F.redshirt?.away ?? 0), 'redshirt');
      for (const x of R.class || []) put(x, 1 - (F.away1 ?? 0), 'recruit');
    } catch {}
    // portal entrants who have committed (data/cfb_portal_track.json): off the market, and on the new school's roster
    try {
      const K = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_portal_track.json'), 'utf8'));
      if (K.cycle === SEASON + 1) {
        const at = Object.fromEntries(teamList.map(t => [t.team, t.tid])), row = Object.fromEntries(all.map(r => [norm(r.name) + '|' + r.team, r]));
        for (const x of K.players) {
          const r = row[norm(x.name) + '|' + x.from], tid = at[x.to], g = r?.pos === 'DT' ? 'DL' : r?.pos; if (x.st !== 'done' || !x.to || !r) continue;       // done = committed (scripts/cfb_portal_track.py)
          r.portTo = x.to;
          if (tid && g && r.fv != null) (((adds[tid] ||= {})[g]) ||= []).push({ name: r.name, fv: r.fv, stay: 1 - (tctx.stay?.stay ?? 0), kind: 'new', team: r.team, ...(r.spot ? { spot: r.spot } : {}) });
        }
      }
    } catch (e) { console.log(`portal commitments: ${e.message.slice(0, 160)}`); }
    let dev = null; try { dev = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_dev_fit.json'), 'utf8')); } catch {}   // scripts/cfb_dev_fit.py
    // the entrants outside the graded pool (ESPN backups and carried rows), copied so that the team builder never sees them: the
    // transfer model's own inputs (hometown, recruiting grade, playing time) for the leans
    const ledP = (() => { try { return Object.values(JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'cfb_portal_ledger.json'), 'utf8')).players || {}).filter(p => p.st === 'open' && p.bn); } catch { return []; } })();
    const inLed = new Set(ledP.map(p => p.bn + '|' + p.bt)), off = offRows.filter(r => inLed.has(r.name + '|' + r.team) && idOfTeam(r))
      .map(r => ({ ...r, tid: idOfTeam(r), pos: r.pos === 'DT' ? 'DL' : r.pos }));
    for (const r of off) { const id = /\/id\/(\d+)/.exec(r.espnl || '')?.[1], s = id && pastTeams[id]; if (s) { const t = new Set(s); t.delete(r.tid); if (t.size) r._past = t; } }
    transferOdds(off, tctx);
    // On3's portal profiles (scripts/cfb_on3_portal.mjs --live, then cfb_on3_portal.py --pack): for each entrant the schools
    // that offered him out of high school and the share of experts whose latest pick since he entered names each school,
    // two landing terms (scripts/cfb_landing_fit.py) the team builder's targets and the leans read. A missing or stale file leaves both at zero.
    try {
      const pk = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_on3_portal.json'), 'utf8'));
      const sn = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'school_slugs.json'), 'utf8')).cfb;
      const tidOf = slug => slug && sn[slug] ? idxAll.resolve(sn[slug]) : null;
      const by = new Map(); for (const r of [...off, ...all]) if (r.tid) by.set(nameKey(r.name) + '|' + r.tid, r);
      let n = 0, nh = 0, np = 0;
      for (const q of pk.players || []) {
        if (q.to && q.st !== 'None') continue;   // committed: the lean is settled
        const r = by.get(nameKey(q.n) + '|' + tidOf(q.f)); if (!r) continue;
        n++;
        const hs = new Set(q.hs.map(tidOf).filter(t => t && t !== r.tid)); if (hs.size) { r._hsOff = hs; nh++; }
        const last = {}; for (const [d, sch, ex] of q.pk.slice().sort((a, b) => a[0] < b[0] ? -1 : 1)) if (d >= q.e) last[ex] = tidOf(sch);
        const v = Object.values(last).filter(Boolean);
        if (v.length) { r._pk = {}; for (const t of v) r._pk[t] = (r._pk[t] || 0) + 1 / v.length; np++; }
      }
      console.log(`On3 portal profiles (${pk.asof}): ${n} entrants joined, ${nh} with high school offers, ${np} with expert picks`);
    } catch (e) { if (e.code !== 'ENOENT') console.log(`On3 portal profiles: ${e.message.slice(0, 160)}`); }
    const tb = teamBuilder(all, teamList, { fit: tctx.fit, geo, price: nilMarket.price, season: SEASON, young, adds, dev, coachFlows: coachMkt?.flows || [],
      coachOpen: Object.fromEntries((coachMkt?.teams || []).map(t => [t.tid, t.open ?? 0])) });
    fs.writeFileSync(path.join(ROOT, 'static', 'data', 'cfb-builder.json'), JSON.stringify({ asof: out.asof, ...tb }, FVR));
    // transfer watch: the likeliest movers and where they land (the coaching watch is added with the coach market below)
    try {
      const w = transferWatch(all, teamList, { fit: tctx.fit, geo, coachFlows: coachMkt?.flows || [], coachOpen: Object.fromEntries((coachMkt?.teams || []).map(t => [t.tid, t.open ?? 0])) });
      if (w) { writeWatch({ asof: out.asof, season: SEASON, players: w }); console.log(`transfer watch: ${w.length} players`); }
      // the players already in the portal (scripts/data/cfb_portal_ledger.json, scripts/cfb_portal_track.py): the same landing
      // model for each, read by the portal leaderboard
      try {
        const inP = inLed;
        if (inP.size) {
          const e = transferWatch(all, teamList, { fit: tctx.fit, geo, coachFlows: coachMkt?.flows || [], coachOpen: Object.fromEntries((coachMkt?.teams || []).map(t => [t.tid, t.open ?? 0])), also: off, pick: r => inP.has(r.name + '|' + r.team) });
          if (e) { writeWatch({ entered: e.map(({ name, team, dest }) => ({ name, team, dest })) }); console.log(`portal leans: ${e.length} of ${inP.size} players in the portal`); }
        }
      } catch (e) { if (e.code !== 'ENOENT') console.log(`portal leans: ${e.message.slice(0, 200)}`); }
    } catch (e) { console.log(`transfer watch: ${e.stack?.slice(0, 300)}`); }
    console.log(`team builder: ${tb.teams.length} plans, ${tb.teams.reduce((a, t) => a + t.plan.length, 0)} signings; development x${tb.dev.k} (league next/now: ${tb.dev.flat} flat, ${tb.dev.measured} measured, ${tb.dev.level} scaled)`);
  }
  for (const r of all) { delete r._home; delete r._past; delete r._hsOff; delete r._pk; }
}
// availability for the projections tab (scripts/cfb_avail.mjs, fit by scripts/cfb_avail_backtest.mjs): ESPN box
// scores of this season's games (each pulled once, cached) say who has been playing; with the statuses above, each
// player's chance to play and the work his teammates pick up
let avail = null, boxesSeason = null;
try {
  const fit = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_avail_fit.json'), 'utf8'));
  boxesSeason = await fetchBoxes((games || []).filter(g => g.done));
  avail = { fit, tl: timelines(games || [], boxesSeason) };
} catch (e) { console.log(`availability: ${e.message.slice(0, 200)}`); }
// bowl opt-outs and coaching changes (scripts/cfb_optout.py): this season's yard shares, ESPN's current head coaches
// and the season-start ones; used only for bowl games (not the CFP)
let optout = null;
try {
  const fit = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cfb_optout.json'), 'utf8'));
  const hs = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'cfb_hc_start.json'), 'utf8'));
  // the two ledgers are read apart from the fit: without one the term stands on the other, and says so
  const rdj = (...p) => { try { return JSON.parse(fs.readFileSync(path.join(ROOT, ...p), 'utf8')); } catch (e) { console.log(`bowl opt-outs: ${p.at(-1)} not read (${e.message.slice(0, 80)})`); return {}; } };
  const declared = rdj('static', 'data', 'cfb-declare.json'), ptrack = rdj('data', 'cfb_portal_track.json');
  if (games?.some(g => g.week === 17 && !g.done) && boxesSeason) optout = { fit, share: yardShares(games, boxesSeason, fit.minShare),
    names: boxNames(boxesSeason), ledger: ledger(declared.draft === SEASON + 1 ? declared.by : {}, ptrack.cycle === SEASON + 1 ? ptrack.players : []),
    coach: Object.fromEntries(Object.entries(espn?.teams || {}).filter(([, t]) => t.coach).map(([id, t]) => [id, t.coach])),
    start: hs.season === SEASON ? hs.coaches : {} };
} catch (e) { console.log(`bowl opt-outs: ${e.message.slice(0, 200)}`); }
const slate = nextWeek ? gamesModel(games.filter(g => g.week === nextWeek && !g.done && +g.home > 0 && +g.away > 0), teamList, out.all, injuries || {},
  { adv: byEspn(advanced, x => x), rates: playerRates(pstats, n => idxTeams.resolve(n), gpAll), ppg: ppgAll, gp, model, kickers: kp.byTeam, avail, optout: nextWeek === 17 ? optout : null }) : [];
fs.writeFileSync(GAMES_OUT, JSON.stringify({ asof: out.asof, week: nextWeek, injuriesAsof: injuries ? out.asof : null, games: slate }, FVR, 1) + '\n');
// bowls (data/cfb_bowls.json, layouts/shortcodes/cfbbowls.html): every postseason game ESPN lists, bowls and the CFP, as
// soon as a slot is filled; a game with both teams set is priced by the same games model as the week's slate (opt-outs
// and coaching changes included), a slot still open keeps its bowl, date and site with TBD
try {
  const post = (games || []).filter(g => g.week === 17), tids = new Set(teamList.map(t => String(t.tid)));
  const set = g => tids.has(String(g.home)) && tids.has(String(g.away));
  const priced = Object.fromEntries(gamesModel(post.filter(g => !g.done && set(g)), teamList, out.all, injuries || {},
    { adv: byEspn(advanced, x => x), rates: playerRates(pstats, n => idxTeams.resolve(n), gpAll), ppg: ppgAll, gp, model, kickers: kp.byTeam, avail, optout })
    .map(x => [String(x.id), x]));
  // the bracket plays a listed playoff game at the margin its card shows, injuries included
  const inj = Object.fromEntries(post.filter(g => /playoff|national championship/i.test(g.note || '') && priced[String(g.id)]?.proj?.parts?.inj)
    .map(g => [String(g.id), priced[String(g.id)].proj.parts.inj]));
  if (model?.resim && Object.keys(inj).length) { model.sim = model.resim(inj); console.log(`playoff sim: injuries in ${Object.keys(inj).length} listed games`); }
  const T = Object.fromEntries(teamList.map(t => [String(t.tid), t]));
  const side = (id, name, rank) => { const t = T[String(id)]; return t ? { id: t.tid, name: t.team, logo: t.logo || null, rec: `${t.rec.w}-${t.rec.l}`, rank: rank ?? null } : (name && !/^TBD$/i.test(name) ? { id: null, name, logo: null, rec: null, rank: null } : null); };
  const rows = post.map(g => { const m = priced[String(g.id)];
    return { id: g.id, date: g.date, bowl: g.note || null, cfp: /playoff|national championship/i.test(g.note || ''), venue: g.venue, city: g.city || null, tv: g.tv, done: g.done,
      away: side(g.away, g.awayName, g.awayRank), home: side(g.home, g.homeName, g.homeRank), score: g.done ? { away: g.as, home: g.hs } : null,
      ...(m ? { pHome: m.pHome, spread: m.spread, total: m.proj?.total ?? null, proj: m.proj ? { home: m.proj.home, away: m.proj.away } : null } : {}) }; });
  if (rows.length) {
    fs.writeFileSync(path.join(ROOT, 'data', 'cfb_bowls.json'), JSON.stringify({ asof: out.asof, season: SEASON, games: rows }, null, 1) + '\n');
    console.log(`bowls: ${rows.length} postseason games, ${rows.filter(r => r.home && r.away).length} set, ${Object.keys(priced).length} priced`);
  }
} catch (e) { console.log(`bowls: ${e.stack?.slice(0, 300)}`); }
// top performers (data/cfb_top.json): the latest week with nearly every game played, from CFBD box scores
// (one call a week; a played week's box scores don't change, so each is cached)
{
  const wk = {}; for (const g of games || []) { const x = (wk[g.week] ||= { n: 0, done: 0 }); x.n++; if (g.done) x.done++; }
  const last = Object.entries(wk).filter(([, x]) => x.done / x.n >= 0.8).map(([w]) => +w).sort((a, b) => b - a)[0];
  if (last) {
    const name = `gplayers${SEASON}w${last}.json`;
    const cfbdBoxes = hasCache(name) && readCache(name).length >= 0.8 * wk[last].n * 0.5 ? readCache(name)
      : await source(name, () => cfbd(`games/players?year=${SEASON}&week=${last}&seasonType=regular&classification=fbs`));
    // CFBD out of quota (429) or empty: the same box scores from ESPN
    const boxes = cfbdBoxes?.length ? cfbdBoxes : await fetchFullBoxes(games.filter(g => g.week === last && g.done));
    if (!cfbdBoxes?.length) console.log(`top performers: week ${last} from ESPN box scores (${boxes.length} games)`);
    const byEspnId = {}; for (const r of out.all) { const id = /\/id\/(\d+)/.exec(r.espnl || '')?.[1]; if (id) byEspnId[id] = r; }
    const roster = {}; for (const [tid, list] of Object.entries(espn.rosters)) for (const a of list) roster[a.id] = { ...a, tid };
    const TL = Object.fromEntries(teamList.map(t => [t.tid, t]));
    const posOf = (id, nm, team) => byEspnId[id]?.pos || ESPN_GROUP(roster[id]?.pos);
    const teamOf = x => { const r = byEspnId[x.id], tid = r?.tid || roster[x.id]?.tid || idxTeams.resolve(x.team), t = TL[tid];
      return { team: t?.team || x.team, logo: t?.logo || null, fv: r?.fv ?? null, star: r?.star || null, cls: r?.cls || null }; };
    const top = boxes ? topPerformers(boxes, posOf, teamOf) : null;
    if (top) fs.writeFileSync(path.join(ROOT, 'data', 'cfb_top.json'), JSON.stringify({ asof: out.asof, week: last, groups: TOP_GROUPS, top }, FVR, 1) + '\n');
  }
}
// transfer portal (data/cfb_portal.json): CFBD's portal list for this season matched to the board at the
// destination school (FV, position, class), with each team's net: expected NFL value (AV a season by FV)
// brought in minus sent out
{
  const byTeamName = {}; for (const r of out.all) if (r.tid) byTeamName[r.tid + '|' + norm(r.name)] = r;
  const TL = Object.fromEntries(teamList.map(t => [t.tid, t]));
  const moves = [];
  for (const m of portal) {
    const name = `${m.firstName} ${m.lastName}`.trim(), to = m.destination ? idxTeams.resolve(m.destination) : null, from = idxTeams.resolve(m.origin);
    const r = to ? byTeamName[to + '|' + norm(name)] || variant(out.all.filter(x => x.tid === to), name) : null;
    if (!r && !(from && TL[from]) && !(to && TL[to])) continue;
    moves.push({ name: r?.name || name, pos: r?.pos || m.position, fv: r?.fv ?? null, star: r?.star || null, cls: r?.cls || null, photo: r?.photo || null,
      from: TL[from]?.team || m.origin, fromLogo: TL[from]?.logo || null, to: to ? TL[to]?.team || m.destination : m.destination || null, toLogo: to ? TL[to]?.logo || null : null,
      stars: m.stars ?? null, rating: m.rating ?? null, date: m.transferDate?.slice(0, 10) || null, fromTid: from, toTid: to });
  }
  // CFBD lists some moves twice (Mathias Smith-Davis, Central State to Northern Illinois twice; Corey Clark from
  // Mississippi State with and without his destination; A'mari Wilson to Southern Miss from two schools): one row
  // a player, the one with a destination. Same name and position with the same school left, or the same school joined
  const dupOf = (a, b) => norm(a.name) === norm(b.name) && a.pos === b.pos
    && ((a.from === b.from && (a.to === b.to || !a.to)) || (a.to && a.to === b.to));
  const once = [], byName = {};
  for (const m of moves) {
    const L = (byName[norm(m.name)] ||= []), k = L.findIndex(i => dupOf(m, once[i]) || dupOf(once[i], m));
    if (k < 0) { L.push(once.length); once.push(m); } else if (m.to && !once[L[k]].to) once[L[k]] = m;
  }
  moves.splice(0, moves.length, ...once);
  const net = {};
  for (const mv of moves) if (mv.fv != null) {
    const av = avOf(mv.fv);
    if (mv.toTid && TL[mv.toTid]) { const x = (net[mv.toTid] ||= { in: 0, out: 0, nIn: 0, nOut: 0 }); x.in += av; x.nIn++; }
    if (mv.fromTid && TL[mv.fromTid]) { const x = (net[mv.fromTid] ||= { in: 0, out: 0, nIn: 0, nOut: 0 }); x.out += av; x.nOut++; }
  }
  const teams = Object.entries(net).map(([tid, x]) => ({ team: TL[tid].team, logo: TL[tid].logo, conf: TL[tid].conf, in: r1(x.in), out: r1(x.out), net: r1(x.in - x.out), nIn: x.nIn, nOut: x.nOut }))
    .sort((a, b) => b.net - a.net);
  fs.writeFileSync(path.join(ROOT, 'data', 'cfb_portal.json'), JSON.stringify({ asof: out.asof, season: SEASON,
    moves: moves.sort((a, b) => (b.fv ?? 0) - (a.fv ?? 0) || (b.rating ?? 0) - (a.rating ?? 0)).map(({ fromTid, toTid, ...m }) => m), teams }, FVR, 1) + '\n');
  console.log(`portal: ${moves.length} moves, ${moves.filter(m => m.fv != null).length} graded`);
}
// breakout watch (data/cfb_breakout.json): first- and second-year players whose touches + targets per game
// over their last two games run well ahead of their earlier games (play-by-play), with their FV
{
  const when = Object.fromEntries((games || []).map(g => [String(g.id), g.date]));
  const byKey = {}; for (const r of out.all) if (r.tid && ['QB', 'RB', 'WR', 'TE'].includes(r.pos)) byKey[r.tid + '|' + pbpKey(r.name)] = r;
  const list = [];
  for (const a of Object.values(pbp)) {
    const tid = idxTeams.resolve(a.team), r = tid ? byKey[tid + '|' + a.key] : null;
    if (!r || !(r.elig <= 2)) continue;
    const gs = Object.entries(a.games || {}).sort((x, y) => (when[x[0]] || '').localeCompare(when[y[0]] || '')).map(([, n]) => n);
    if (gs.length < 4) continue;
    const last = (gs.at(-1) + gs.at(-2)) / 2, before = gs.slice(0, -2).reduce((s, n) => s + n, 0) / (gs.length - 2);
    if (last >= 6 && last - before >= 4 && last >= 1.5 * Math.max(1, before) && gs.at(-1) > before)
      list.push({ name: r.name, pos: r.pos, team: r.team, logo: r.logo, photo: r.photo || null, cls: r.cls, fv: r.fv, fvx: r.fvx, star: r.star || null, games: gs, before: r1(before), last: r1(last), jump: r1(last - before) });
  }
  list.sort((a, b) => b.jump - a.jump);
  fs.writeFileSync(path.join(ROOT, 'data', 'cfb_breakout.json'), JSON.stringify({ asof: out.asof, players: list.slice(0, 60) }, FVR, 1) + '\n');
  console.log(`breakouts: ${list.length}`);
}
// scheme fingerprints for the staff tab: offense tempo (plays a game), run rate, 4th-down go rate (plays
// on 4th down that aren't punts or field goals, of all 4th-down decisions), defense havoc, stuff rate and
// explosiveness allowed (CFBD advanced season stats and play-by-play); percentile among FBS teams
const scheme = (() => {
  const gpT = {}; for (const g of games || []) if (g.done) for (const id of [g.home, g.away]) gpT[id] = (gpT[id] || 0) + 1;
  const go = {};
  for (const p of playsNow) if (p.dn === 4 && !/Penalty|Timeout|End|Kickoff/.test(p.t || '')) {
    const tid = idxTeams.resolve(p.o); if (!tid) continue;
    const x = (go[tid] ||= { go: 0, n: 0 }); x.n++; if (!/Punt|Field Goal/.test(p.t)) x.go++;
  }
  const S = {};
  for (const a of advanced || []) {
    const tid = idxTeams.resolve(a.team); if (!tid || !gpT[tid]) continue;
    S[tid] = { tempo: (a.offense?.plays ?? 0) / gpT[tid], run: a.offense?.rushingPlays?.rate ?? null, go: go[tid]?.n >= 5 ? go[tid].go / go[tid].n : null,
      havoc: a.defense?.havoc?.total ?? null, stuff: a.defense?.stuffRate ?? null, xpl: a.defense?.explosiveness ?? null,
      // over the league's rate in the same situations (game model, scripts/cfb_model.mjs): 4th-down go rate, pass rate
      goOe: model?.coach?.[tid]?.f4n >= 5 ? model.coach[tid].goOe : null, proe: model?.coach?.[tid]?.pn >= 100 ? model.coach[tid].proe : null };
  }
  const pct = (k, low = false) => { const v = Object.values(S).map(x => x[k]).filter(x => x != null).sort((a, b) => a - b);
    for (const x of Object.values(S)) if (x[k] != null) { const i = v.findIndex(y => y >= x[k]); x[k + 'P'] = Math.round(100 * (low ? 1 - i / v.length : i / v.length)); } };
  for (const k of ['tempo', 'run', 'go', 'goOe', 'proe', 'havoc', 'stuff']) pct(k); pct('xpl', true);
  return S;
})();
// edge log (data/cfb_edges.json): each run records the model's line on every coming game with a market line,
// replacing the earlier entry until kickoff; played games are graded against the closing line (CFBD), so the
// record by edge size is the model's, at the price it would have been bet
const EDGES = path.join(ROOT, 'data', 'cfb_edges.json');
const edgeLog = fs.existsSync(EDGES) ? JSON.parse(fs.readFileSync(EDGES, 'utf8')) : { games: {} };
for (const g of slate) if (g.proj && g.market != null && Date.parse(g.date) > Date.now())
  edgeLog.games[g.id] = { week: nextWeek, date: g.date, home: g.home.name, away: g.away.name, model: r1(-g.proj.margin), market: g.market,
    total: g.proj.total, ou: g.total ?? null, at: out.asof };
const closing = Object.fromEntries((MD.lines[SEASON] || []).map(l => [String(l.id), l]));
const bucket = e => e < 3 ? '0-3' : e < 7 ? '3-7' : '7+';
const rec = { all: { w: 0, l: 0, p: 0 }, '0-3': { w: 0, l: 0, p: 0 }, '3-7': { w: 0, l: 0, p: 0 }, '7+': { w: 0, l: 0, p: 0 } }, ouRec = { w: 0, l: 0, p: 0 };
for (const [id, e] of Object.entries(edgeLog.games)) {
  const c = closing[id], ln = c?.lines?.find(l => l.provider === 'consensus') || c?.lines?.find(l => l.provider === 'ESPN Bet') || c?.lines?.find(l => l.spread != null);
  if (!c || c.homeScore == null || c.awayScore == null || ln?.spread == null) continue;
  // spreads from the home side, negative = home favoured; the model's side is the one it likes more than the close
  const edge = ln.spread - e.model, cover = (c.homeScore - c.awayScore) + ln.spread;
  e.close = ln.spread; e.result = `${c.awayScore}-${c.homeScore}`; e.edge = r1(Math.abs(edge));
  e.ats = Math.abs(edge) < 0.5 ? null : cover === 0 ? 'P' : Math.sign(edge) === Math.sign(cover) ? 'W' : 'L';
  if (e.ats) for (const k of ['all', bucket(Math.abs(edge))]) rec[k][e.ats.toLowerCase()]++;
  if (e.total != null && ln.overUnder != null) {
    const d = e.total - ln.overUnder, actual = c.homeScore + c.awayScore - ln.overUnder;
    e.ou = Math.abs(d) < 1 ? null : actual === 0 ? 'P' : Math.sign(d) === Math.sign(actual) ? 'W' : 'L';
    if (e.ou) ouRec[e.ou.toLowerCase()]++;
  }
}
edgeLog.record = rec; edgeLog.ou = ouRec; edgeLog.asof = out.asof;
fs.writeFileSync(EDGES, JSON.stringify(edgeLog, null, 1) + '\n');
// picks (data/cfb_picks.json, scripts/cfb_picks.mjs): moneyline and spread bets that beat the price after the model is
// shrunk toward the market, only for markets whose threshold held up out of sample; the log keeps each pick at its
// flag-time line and grades it, with closing line value, once played
if (model) {
  try {
    const PICKS = path.join(ROOT, 'data', 'cfb_picks.json');
    const prev = fs.existsSync(PICKS) ? JSON.parse(fs.readFileSync(PICKS, 'utf8')) : {};
    const byId = Object.fromEntries(Object.entries(MD.lines).map(([S, ls]) => [S, Object.fromEntries((ls || []).map(l => [String(l.id), l]))]));
    // upset picks: the model flips the winner to the market underdog by more than 4 points; favorite
    // picks (same day): the market favorite at -105 to -200 that the model makes a bigger favorite by more than 4.
    // The gated markets (backtest/livePicks in cfb_picks.mjs) are off the tab: none ever passed
    const btRows = backtestRows(model, byId, fitBeta), upsetBt = upsetBacktest(btRows), favBt = { ...favBacktest(btRows), cuts: favCuts(btRows) };
    const sig = btRows.reduce((a, g) => a + g.sigma, 0) / Math.max(1, btRows.length), live = [...liveUpsets(slate, sig, upsetBt), ...liveFavs(slate, sig, favBt)];
    // grading falls back to ESPN's finals and the odds archive's close (scripts/data/odds, written by games_picks.py)
    // for games CFBD hasn't scored: its quota ran out in October 2026 and the picks went ungraded
    const now = { ...(byId[SEASON] || {}) }, arch = {};
    const odir = path.join(ROOT, 'scripts', 'data', 'odds');
    if (fs.existsSync(odir)) for (const f of fs.readdirSync(odir).filter(f => /^cfb-.*\.jsonl$/.test(f)).sort())
      for (const ln of fs.readFileSync(path.join(odir, f), 'utf8').split('\n')) { if (!ln.trim()) continue; const r = JSON.parse(ln); if (r.t < r.k) arch[r.id] = r; }
    for (const g of games || []) {
      const id = String(g.id), c = now[id];
      if (!g.done || !isFinite(g.hs) || !isFinite(g.as) || c?.homeScore != null) continue;
      const a = arch[id], lines = c?.lines?.length ? c.lines : a ? [{ provider: 'archive', spread: -a.L, homeMoneyline: a.mlH, awayMoneyline: a.mlA }]
        : g.spread != null ? [{ provider: 'ESPN', spread: g.spread, homeMoneyline: g.ml?.home ?? null, awayMoneyline: g.ml?.away ?? null }] : [];
      now[id] = { ...(c || { id: g.id }), homeScore: g.hs, awayScore: g.as, lines };
    }
    const log = prev.log || {}, record = updateLog(log, live, now, out.asof, nextWeek, keyTable(btRows));
    // this week: every pick flagged for a game not yet kicked off, at its flag-time line, and whether it still
    // qualifies at the current one
    const nowK = Object.fromEntries(live.map(p => [`${p.id}|${p.type}`, p]));
    const open = Object.entries(log).filter(([, e]) => !e.result && Date.parse(e.date) > Date.now())
      .map(([k, e]) => ({ ...e, now: nowK[k] ? { line: nowK[k].line ?? null, odds: nowK[k].odds, edge: nowK[k].edge, units: nowK[k].units ?? null } : null })).sort((a, b) => b.edge - a.edge);
    const picks = open.filter(e => e.type === 'upset' || e.type === 'fav').map(e => ({ ...e, units: e.stake ?? 1 }));   // units: the stake (the log's own units field is the graded result)
    fs.writeFileSync(PICKS, JSON.stringify({ asof: out.asof, week: nextWeek, picks, upsetBt, favBt, record, log }, null, 1) + '\n');
    console.log(`picks: ${picks.filter(p => p.type === 'fav').length} favorites (backtest ML ${favBt.ml.w}-${favBt.ml.l}, ROI ${favBt.ml.roi}); ${picks.filter(p => p.type === 'upset').length} upsets this week (backtest ML ${upsetBt.ml.w}-${upsetBt.ml.l}, ROI ${upsetBt.ml.roi}, sized ${upsetBt.ml.sized.roi}; points at the open ${upsetBt.open.w}-${upsetBt.open.l}, ROI ${upsetBt.open.roi})`);
  } catch (e) { console.log(`picks: ${e.stack?.slice(0, 400)}`); }
}
// the model report and season simulation: data/cfb_model.json
if (model) {
  const T = Object.fromEntries(teamList.map(t => [t.tid, t]));
  // the regular season is over by the calendar's phase (data/seasons/cfb.json; Army-Navy still to play doesn't hold it
  // open) or once the schedule has no regular-season game left
  const regDone = !!model.sim.regDone || ['postseason', 'offseason'].includes(seasonValue('cfb', 'phase'));
  fs.writeFileSync(path.join(ROOT, 'data', 'cfb_model.json'), JSON.stringify({ asof: out.asof, regDone, ccgLeft: model.sim.ccgLeft ?? null, report: model.report, live: { record: rec, ou: ouRec },
    sim: model.sim.filter(s => T[s.tid]).map(s => ({ ...s, team: T[s.tid].team, abbr: T[s.tid].abbr, logo: T[s.tid].logo, rating: r1(model.rating[s.tid] ?? 0), situ: model.situ?.[s.tid] || null,
      ratingRk: null })).sort((a, b) => b.rating - a.rating).map((s, i) => ({ ...s, ratingRk: i + 1 })) }, null, 1) + '\n');
  // projected CFP bracket: data/brackets/cfb.json (layouts/shortcodes/bracket.html)
  const bk = model.sim.bracket;
  if (bk) {
    const tm = id => T[id] ? { n: T[id].team, a: T[id].abbr, logo: T[id].logo } : { n: id };
    const teams = Object.fromEntries(Object.keys(bk.odds).map(id => [id, tm(id)]));
    fs.mkdirSync(path.join(ROOT, 'data', 'brackets'), { recursive: true });
    fs.writeFileSync(path.join(ROOT, 'data', 'brackets', 'cfb.json'), JSON.stringify({ asof: out.asof, sims: 10000, regDone, ...bk, teams,
      groups: [{ name: 'CFP', n: 12, seeds: bk.seeds }] }) + '\n');
  }
}
// player projections for the week (PPR): the top 300, plus each team's top PROJ_PER_TEAM so a team filter
// always finds its game (a weak offense such as Tulane's can have no one in the top 300): data/cfb_proj.json
const PROJ_PER_TEAM = 5;
const projPlayers = (() => {
  const all = slate.players || [], seen = {};
  return all.filter((p, i) => { const k = p.game + '|' + p.team; seen[k] = (seen[k] || 0) + 1; return i < 300 || seen[k] <= PROJ_PER_TEAM; });
})();
fs.writeFileSync(PROJ_OUT, JSON.stringify({ asof: out.asof, week: nextWeek, players: projPlayers }, FVR) + '\n');
const coaches = teamList.length ? staffModels(out.all, teamList, staffData?.teams) : [];
const r2s = x => x == null ? null : Math.round(x * 100) / 100;
// coach photos: each coach's Wikipedia article image (pageimages, 50 titles a call), cached by title; the
// staff tab and the coach GFX card frame them, falling back to the team logo
{
  const store = hasCache('coachphotos.json') ? readCache('coachphotos.json') : {};
  const titleOf = u => decodeURIComponent((/\/wiki\/([^#?]+)/.exec(u || '') || [])[1] || '').replace(/_/g, ' ');
  const want = [...new Set(coaches.flatMap(c => [c.wiki, ...Object.values(c.wikis || {})]).map(titleOf).filter(t => t && !(t in store)))];
  for (let i = 0; i < want.length; i += 50) {
    try {
      const q = `https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&piprop=thumbnail&pithumbsize=400&redirects=1&titles=${encodeURIComponent(want.slice(i, i + 50).join('|'))}`;
      const d = JSON.parse(await getRetry(q));
      const back = {}; for (const n of d.query?.normalized || []) back[n.to] = n.from; for (const n of d.query?.redirects || []) back[n.to] = back[n.from] || n.from;
      for (const pg of Object.values(d.query?.pages || {})) store[back[pg.title] || pg.title] = pg.thumbnail?.source || null;
      for (const t of want.slice(i, i + 50)) if (!(t in store)) store[t] = null;
    } catch (e) { console.log(`coach photos: ${e.message.slice(0, 80)}`); break; }
  }
  writeCache('coachphotos.json', store);
  for (const c of coaches) {
    const ts = c.wikis ? Object.values(c.wikis).map(titleOf) : [titleOf(c.wiki)];
    c.photo = ts.map(t => store[t]).find(Boolean) || null;
  }
  console.log(`coach photos: ${coaches.filter(c => c.photo).length} of ${coaches.length}`);
}
for (const c of coaches) { const x = scheme?.[c.tid]; if (!x) continue;
  c.scheme = c.role === 'DC' ? { havoc: r2s(x.havoc), havocP: x.havocP, stuff: r2s(x.stuff), stuffP: x.stuffP, xpl: r2s(x.xpl), xplP: x.xplP }
    : c.role === 'OC' ? { tempo: Math.round(x.tempo), tempoP: x.tempoP, run: r2s(x.run), runP: x.runP, proe: x.proe, proeP: x.proeP }
    : { go: r2s(x.go), goP: x.goP, goOe: x.goOe, goOeP: x.goOeP, tempo: Math.round(x.tempo), run: r2s(x.run), proe: x.proe, proeP: x.proeP }; }
// coaching market (scripts/cfb_coach.mjs, fit by scripts/cfb_coach_fit.py): each coach's market value against his
// public pay, the chance each job opens after the season, likely hires, and where coaches go; the moves
// (data/cfb_coach_market.json) are what the team builder reads for players following a coach
// transfer + coaching watch (data/cfb_watch.json, the portal and coaching jobs tabs in season): players from the
// transfer block, coaches from the coach market; each part replaces its own key. Live from August until the January
// portal window closes; off season the tabs show the portal moves
function writeWatch(part) {
  const F = path.join(ROOT, 'data', 'cfb_watch.json'); let cur = {}; try { cur = JSON.parse(fs.readFileSync(F, 'utf8')); } catch {}
  const day = nyDate(), m = +day.slice(5, 7);      // January: until the portal window closes by the calendar (data/seasons/cfb.json)
  const shut = calendar('cfb').events.filter(e => e.k === 'portal' && e.d.slice(0, 4) === day.slice(0, 4)).map(e => e.to || e.d).sort().at(-1);
  const live = m >= 8 || (m === 1 && day <= (shut || `${day.slice(0, 4)}-01-16`));
  fs.writeFileSync(F, JSON.stringify({ ...cur, ...part, live }, null, 0) + '\n');
}
// each FBS head coach: P(out: fired, retired, NFL), P(hired to another FBS head job) and the jobs he'd likeliest take
// (P(job | hired away), the hire model's share of each opening x its odds of opening)
const r3w = x => x == null ? null : Math.round(x * 1000) / 1000;
function coachWatch(coaches, market) {
  const T = Object.fromEntries(market.teams.map(t => [t.tid, t]));
  return coaches.filter(c => c.role === 'HC' && c.move && T[c.tid]).map(c => { const t = T[c.tid], mv = c.move.moved || 0;
    return { name: c.name, team: c.team, logo: c.logo || null, conf: c.conf, photo: c.photo || null, ten: t.tenure, wp: t.wp, interim: t.interim || null,
      leave: r3w(t.open), out: r3w(t.out), moved: r3w(mv), pay: c.pay || null, buyout: c.buyout || null,
      dest: mv > 0 ? c.move.dest.slice(0, 3).map(d => ({ team: d.team, logo: T[d.tid]?.logo || null, p: d.s ?? r3w(d.p / mv) })) : [] }; })
    .sort((a, b) => b.leave - a.leave);
}
let market = null;
{
  const CFIT = path.join(ROOT, 'data', 'cfb_coach_fit.json'), CPAY = path.join(ROOT, 'data', 'cfb_coach_pay.json');
  if (coaches.length && fs.existsSync(CFIT) && fs.existsSync(CPAY)) {
    try {
      market = coachMarket(coaches, teamList, { fit: JSON.parse(fs.readFileSync(CFIT, 'utf8')), history: JSON.parse(fs.readFileSync(CPAY, 'utf8')),
        sim: model?.sim, loc: geo.loc, start: (() => { try { const hs = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'data', 'cfb_hc_start.json'), 'utf8'));
          return hs.season === SEASON ? hs.coaches : null; } catch { return null; } })() });
      if (market) {
        writeWatch({ coaches: coachWatch(coaches, market) });
        fs.writeFileSync(path.join(ROOT, 'data', 'cfb_coach_market.json'), JSON.stringify({ asof: out.asof, ...market }, null, 1) + '\n');
        console.log(`coach market: ${market.teams.length} jobs, ${market.teams.reduce((a, t) => a + t.open, 0).toFixed(1)} expected openings, ${market.flows.length} moves`);
      }
    } catch (e) { console.log(`coach market: ${e.stack?.slice(0, 300)}`); }
  }
}
fs.writeFileSync(TEAMS_OUT, JSON.stringify({ asof: out.asof, games: games?.filter(g => g.done).length ?? 0,
  weeks: games?.length ? Math.max(...games.filter(g => g.done).map(g => g.week)) : 0, teams: teamList, coaches }, FVR, 1) + '\n');
// recruits (scripts/cfb_recruit.mjs, fit in data/cfb_recruit_fit.json by scripts/cfb_recruit_fit.py): the next
// class's commitments (ESPN) and every rostered player without snaps, projected to FV, and next season's
// rosters with them (data/cfb_recruits.json for the page, static/data/cfb-recruits.json for the team builder)
try { await writeRecruits(ROOT, { offline: OFFLINE }); } catch (e) { console.log(`recruits: ${e.stack?.slice(0, 400)}`); }
// team rankings (data/cfb_rank.json, scripts/cfb_rank.mjs): the AP and Coaches polls (and the CFP's once it
// ranks) from ESPN, next to our power ranking of every FBS team, with the backtest against the polls (CFBD's weekly
// polls, the past season pulled once)
if (model && teamList.length) {
  try {
    const RANK_OUT = path.join(ROOT, 'data', 'cfb_rank.json');
    const espnPolls = await source('polls.json', () => get('https://site.api.espn.com/apis/site/v2/sports/football/college-football/rankings', 'json'));
    const hist = {};
    for (const S of [SEASON - 1, SEASON]) hist[S] = await (S < SEASON ? once : cur)(`rankings${S}.json`, `rankings?year=${S}&seasonType=regular`);
    const tl = teamList.filter(t => t.talent != null), tm = tl.reduce((x, t) => x + t.talent, 0) / Math.max(1, tl.length);
    const ts = Math.sqrt(tl.reduce((x, t) => x + (t.talent - tm) ** 2, 0) / Math.max(1, tl.length)) || 1;
    const prev = fs.existsSync(RANK_OUT) ? JSON.parse(fs.readFileSync(RANK_OUT, 'utf8')) : null;
    const weeksPlayed = games?.some(g => g.done) ? Math.max(...games.filter(g => g.done).map(g => g.week)) : 0;
    // a poll missing from the site feed (AP or CFP not out yet this week): the latest week's from the core API
    const polls = readPolls(espnPolls);
    for (const [key, id] of [['ap', 1], ['cfp', 21]]) {
      if (polls[key]) continue;
      for (let w = (nextWeek ?? weeksPlayed + 1) + 1; w >= Math.max(1, weeksPlayed - 2) && !polls[key]; w--) {
        try {
          const doc = await source(`poll-${key}-${w}.json`, () => fetch(`https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/seasons/${SEASON}/types/2/weeks/${w}/rankings/${id}`, { headers: { 'user-agent': UA } }).then(r => r.ok ? r.json() : null));
          const p = corePoll(doc); if (p) polls[key] = p;
        } catch (e) { /* that week has none */ }
      }
    }
    const R = teamRankings({ model, teamList, talentZ: Object.fromEntries(tl.map(t => [String(t.tid), (t.talent - tm) / ts])), late: (nextWeek ?? 0) >= 5,
      polls, hist, resolve: n => idxTeams.resolve(n), prev, week: weeksPlayed, inj: slate.inj || null });
    fs.writeFileSync(RANK_OUT, JSON.stringify({ asof: out.asof, ...R }, FVR, 1) + '\n');
    const ev = R.evidence;
    console.log(`rankings: ${R.teams.length} teams · polls ${Object.keys(R.polls).join(', ')} · ` +
      (ev.vsPolls || []).map(v => `${v.season} ${v.poll} ${v.pollPct} vs ours ${v.oursPct} (n ${v.n})`).join(' · '));
  } catch (e) { console.log(`::error title=CFB ranking not written::rankings: ${e.stack?.slice(0, 400).replace(/\n/g, ' ')}`); }
}
// Kalshi's round 1 and top 10 draft markets for the predictive mock (kalshiSlots in cfb_teams.mjs, used only in the
// last 30 days before the draft): { [nameKey]: { 32: mid, 10: mid } }, an open market's mid when both sides quote inside
// 30 cents (the futures consensus rule, scripts/futures_markets.py). Empty when Kalshi lists no such market yet
async function fetchKalshiDraft(year) {
  const out = {}, yy = String(year).slice(2);
  for (const [ev, T] of [['R1', 32], ['10', 10]]) {
    let j = null;
    for (let i = 0; i < 4 && !j?.markets; i++) {
      try { j = await get(`https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker=KXNFLDRAFTTOP-${yy}-${ev}&status=open&limit=1000`, 'json'); } catch { j = null; }
      if (!j?.markets) await sleep(1500 * (i + 1));
    }
    let n = 0;
    for (const m of j?.markets || []) {
      const b = parseFloat(m.yes_bid_dollars), a = parseFloat(m.yes_ask_dollars), who = m.custom_strike?.Person || m.yes_sub_title;
      if (!who || !(a > 0) || !(b >= 0) || a - b > 0.3) continue;
      (out[nameKey(who)] ||= {})[T] = Math.round((a + b) / 2 * 1000) / 1000; n++;
    }
    console.log(`kalshi draft ${ev}: ${n} priced of ${(j?.markets || []).length}`);
  }
  return out;
}
const kalshiDraft = tank ? await fetchKalshiDraft(SEASON + 1).catch(e => (console.log(`kalshi draft: ${e.message.slice(0, 100)}`), {})) : {};
if (tank) {
  // predictive (data/cfb_mock_pred.json), blended (data/cfb_mock.json) and conviction (data/cfb_mock_conv.json) mocks, graded by each other
  const { pred, blend, conv } = mockDrafts([...out.all, ...outFcs.all, ...prosOf()], tank, 7, { ...draftPriors(), futureTrades: nflTradesNext || [], draftYear: SEASON + 1, kalshi: kalshiDraft });
  // the probabilistic mock (mockSims): each prospect's P(round 1), 80% pick range and likeliest team, on his board row
  // (mk: [r1, lo, hi, team, share]; the dropdown) and in each pick's report. Noise fit: data/cfb_mock_noise.json
  const NZ = path.join(ROOT, 'data', 'cfb_mock_noise.json'), nz = fs.existsSync(NZ) ? JSON.parse(fs.readFileSync(NZ, 'utf8')) : null;
  const sims = mockSims([...out.all, ...outFcs.all, ...prosOf()], tank, 7, { ...draftPriors(), asof: out.asof, draftYear: SEASON + 1, kalshi: kalshiDraft,
    noise: nz?.live ? { beta: nz.live.beta, sp: nz.live.sp, k: nz.live.k } : undefined });
  for (const r of [...out.all, ...outFcs.all, ...prosOf()]) { const x = sims.players[`${r.name}|${r.team}`]; r.mk = x ? [x.r1, x.lo, x.hi, x.tm, x.tp] : null; }
  const pc = x => x >= 0.995 ? '>99%' : x < 0.005 ? '<1%' : `${Math.round(x * 100)}%`;
  for (const picks of [pred, blend, conv]) for (const k of picks) {
    const x = sims.players[`${k.name}|${k.school}`];
    k.sim = x ? { r1: x.r1, p1: x.p1, lo: x.lo, hi: x.hi, tm: x.tm, tp: x.tp } : null;
    const i = k.rep.lines.findIndex(([h]) => h === 'Slot');
    k.rep.lines.splice(i + 1, 0, ['Sims', x ? `${x.p1 >= 0.005 ? `#1 overall ${pc(x.p1)}; ` : ''}round 1 ${pc(x.r1)}; ${x.lo == null ? `undrafted in 90%+ of` : `picks ${x.lo}-${x.hi ?? 'UDFA'} in 80% of`} ${sims.sims} simulated drafts; likeliest team ${x.tm} (${pc(x.tp)}).`
      : `drafted in under 1% of ${sims.sims} simulated drafts.`]);
  }
  console.log(`mock sims: ${sims.sims} drafts, board shock sd ${sims.sp}, ${Object.keys(sims.players).length} prospects drafted in 1%+`);
  // each mock's picks and its UDFA signings (the best left after round 7, to the team with the most room)
  for (const [f, picks] of [[MOCK_PRED_OUT, pred], [MOCK_OUT, blend], [MOCK_CONV_OUT, conv]]) {
    const udfa = picks.udfa || [];
    await nflLogos([...picks, ...udfa]);
    // each pick's ESPN headshot from his board row (the mock tables' photos)
    const ph = new Map([...out.all, ...outFcs.all, ...prosOf()].map(r => [`${r.name}|${r.team}`, r.photo === 1 ? photoUrl(r) : r.photo]));
    function photoUrl(r) { const id = /\/id\/(\d+)/.exec(r.espnl || '')?.[1]; return id ? `${ESPN_HS}${id}.png` : null; }
    for (const k of [...picks, ...udfa]) k.photo = ph.get(`${k.name}|${k.school}`) || null;
    fs.writeFileSync(f, JSON.stringify({ asof: out.asof, rounds: Math.max(...picks.map(p => p.round)), first: sims.first, picks, udfa }, FVR, 1) + '\n');
  }
}
if (tank) writeAll();   // the board rows again, now with the mock sims (mk)
console.log(`teams: ${teamList.length} (${games?.length ?? 0} games) · coaches: ${coaches.length} · mock: ${tank ? 'yes' : 'no'}`);
const { all, ...boardOut } = out;
fs.writeFileSync(OUT, JSON.stringify(boardOut, FVR, 1) + '\n');
const tiers = {};
for (const p of out.players) { const t = Math.floor(p.fv / 5) * 5; tiers[t] = (tiers[t] || 0) + 1; }
console.log(`board: ${out.count} players of ${out.population} graded · FV tiers`, tiers);
