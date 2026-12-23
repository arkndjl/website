#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College basketball game projections for the College Basketball ARKBOARD (data/cbb_games.json), the model behind them
(data/cbb_games_fit.json).

    python3 scripts/cbb_games.py --fit     # walk-forward backtest 2016-2026 against the closing line, tune, select inputs
    python3 scripts/cbb_games.py --smoke   # the availability snapshot on a runner's mixed player ids, no network (build gate)
    python3 scripts/cbb_games.py           # today's and tomorrow's games, power ratings, season odds (run by cbb-board)

The same design as the football models (scripts/cfb_model.mjs, scripts/nfl_games.py): a rating core, market ratings
from earlier closing lines, availability, a player-based preseason prior, candidate inputs kept only on out-of-sample
evidence, win probability calibrated to results, everything judged against the closing line on held-out seasons.

Margin (home minus away, points) is a linear model, fit on the seasons before the one it scores, on:
    eff     opponent-adjusted efficiency: each team's offense and defense in points per 100 possessions, solved each day
            from this season's games (a ridge regression on both teams' points a possession, home court and the league
            average, recent games weighted up) and pulled toward the preseason prior; times the game's expected
            possessions (tempo solved the same way)
    elo     Elo difference (K, margin multiplier, part carried over each summer: tuned)
    mkt     market rating: each team's points against an average team as EARLIER games' closing spreads priced it
            (never the game's own line), part carried over each summer
    home    1 at a true home game, 0 neutral
    + candidates kept only when they cut 2016-20 error at t <= -1.5 (CANDS; data/cbb_games_fit.json 'select')
    mdis    market disagreement: each team's running gap between the closing spreads of its EARLIER games this season
            and the margin the inputs above gave those games (DIS_K a game, 0 at the season's start); tdis the same
            on the total
Preseason prior (the efficiency solve's starting point): last season's final rating and the roster, by player from
Barttorvik's lines: returning minutes, returners' projected BPM x projected minutes share (scripts/cbb_roster.py),
incoming transfers' BPM x minutes, freshmen by recruiting rank (On3, 247), newcomers with no D-I line (juco,
international), top-5 board FV, age, the head coach's tenure; weights fit on the seasons before
(scripts/data/cbb_team_prior.json; live rosters from scripts/cbb_prior.json.gz, written with cbb_roster.py --prior).
A school with no roster rows (non-D-I) starts at the mean final of those before it.
Total: the efficiency total (both offenses against both defenses, times possessions from the opponent-adjusted tempo
solve) and the market total rating, the market weighted up over each team's first 10 games ('early').
Win probability: normal around the margin with sd fit to results on the training seasons.
Data: ESPN (schedule, scores, every book's lines, scripts/cbb_games_hist.py), Barttorvik (possessions; per-game
player minutes for availability; player seasons for the prior).
"""
import gzip
import json
import math
import os
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta

for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')        # one thread: the daily 780-team solves run 4x faster than with BLAS threads
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, '.cache', 'cbb', 'games')
HIST = os.path.join(HERE, 'data', 'cbb_games_hist.json.gz')
TPRIOR = os.path.join(HERE, 'data', 'cbb_team_prior.json')
STATE = os.path.join(HERE, 'data', 'cbb_games_state.json')
FIT = os.path.join(ROOT, 'data', 'cbb_games_fit.json')
OUT = os.path.join(ROOT, 'data', 'cbb_games.json')
BTLOG = os.path.join(HERE, '.cache', 'cbb', 'games_bt')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36'
FIRST, SCORE0, TUNE_END, LAST = 2014, 2016, 2020, 2026
# Oct 21 2026, shared harness re-score (scripts/harness_rescore.py, data/model_ledger.json; cluster-robust paired t by
# game day x home team-season, one FDR family over every model): mkt (the market rating) and alt (altitude) were noise
# with the rest in (mkt: 2016-20 t +1.2, 2021-26 +.2 without it; alt: -1.9 tune but +1.5 held out), and so were the
# prior's fr, lastret and newmin. All five out together: 2016-20 MAE 9.3865 -> 9.3770 (t -2.1), 2021-26 9.7308 ->
# 9.7221 (t -3.4) on every D-I game; the rest re-scored in the reduced model and stayed
BASE = ['eff', 'elo', 'home']
CANDS = ['inj', 'rest', 'confh', 'early', 'tourn', 'form', 'mkteff', 'bpi', 'gc', 'gm', 'hatt', 'pinj']
# pinj (Oct 31 2026, Noah): players with a line last season (200+ minutes) who haven't played for the team yet this
# season and sit this game, valued as avail() values a player who sat (pre_out). History reads the absence off the box
# score (the players who play later in the season); live, off the injury report (Covers out / questionable at SIT),
# matched to last season's Barttorvik line at the school or, for a transfer, at his old one. avail() takes over once he
# has played. On the shipped inputs: 2016-20 MAE -.0016 (t -1.63), 2021-26 -.0033 (t -3.1), lined 2021-26 t -2.8;
# result minus close on the prediction change, clustered by day: 2016-20 slope .71 (t 1.45), 2021-26 .94 (t 2.8);
# 9 of 11 seasons better; weight .40 (inj .48). Folding it into inj as one column fails 2016-20 (t -1.1)
# hatt (Oct 29 2026, edge sweep, scripts/cbb_edge_research.py): home court x the home team's trailing home crowd, log of
# (attendance / 1000 + 1) over this season's earlier home games with last season's mean worth ATT_K games, minus ATT_MID
# (ESPN scoreboard attendance; a 2021 empty arena counts as 0). Setting home to 0 in 2021's empty arenas fails
ATT_K, ATT_MID, EMPTY = 3.0, 1.43, {2021}
# bpi (team model idea 9, scripts/public_ratings_cbb.py, Oct 23 2026): ESPN BPI's own forecast margin for the game
# (scripts/public_ratings.py --cbb-bpi), written the morning of the game (median 15 hours before the tip), used only
# when written before the tip; otherwise the efficiency margin plus BPI_HOME at home stands in. On the shipped model:
# 2016-20 MAE -0.041 (t -4.1), 2021-26 -0.006 (t -0.4), lined games 2021-26 -0.038 (t -5.3). Barttorvik T-Rank from
# its time machine adds nothing (r .95 with eff; 2016-20 t +3.0)
BPI = {}
BPI_HOME = 3.0
BPI_MIN_COVER = 0.9                       # fit() stops under this share of games with a forecast (bpi_cover)
_BPI_COVER = None
# gc (team model idea 8, scripts/control_ratings.py): the home-minus-away game-control rating before the game (the
# time-weighted mean of each game's win probability from score and clock, opponent-adjusted by ridge, last season's
# rating carried whole), filled by load_all from scripts/data/cbb_control_hist.json.gz and live by cbb_games_live;
# gm: the same long-memory rating on final margins (scripts/control_ratings.py CBB_FIT). Oct 23 2026, each on top of the
# shipped inputs (eff, elo, home, confh, bpi, inj), paired abs error clustered by day x home team-season
# (data/control_research_cbb.json):
#   gc  2016-20 t -3.4 (MAE -.033), 2021-26 t -2.0 (-.023), lined games 2021-26 t -2.6   <- kept (tuning rule)
#   gm  2016-20 t -3.1 (-.043),     2021-26 t -1.5 (-.022), lined 2021-26 t -2.5; both together add nothing
# so most of the gain is the multi-season memory; control edges the margin twin on tuning. Forward selection from
# scratch puts the rating in first and then drops bpi, which is worse on lined games
GC = {'gc': {}, 'gm': {}}


def bpi_cover(games):
    """share of finished games that carry an ESPN forecast written before the tip. A fit run with the forecast cache
    missing (scripts/.cache/cbb/bpi, not in the repo) reads the stand-in on every row: bpi turns into eff + 3 x home,
    home comes out collinear and is dropped, and the weights no longer fit the real forecasts the live build serves.
    The Nov 23 2026 refit did exactly that and ran live for 16 days (scripts/research/cbb_bpi_refit_dec09)"""
    fin = [g for g in games if g.get('hs') is not None]
    ok = sum(1 for g in fin if (v := BPI.get(str(g.get('id', '')))) and v[1] is not None and v[0] and v[0][:16] <= g['date'][:16])
    return ok / len(fin) if fin else 0.0


def bpi_x(g, x):
    v = BPI.get(str(g.get('id', '')))
    if v and v[1] is not None and v[0] and v[0][:16] <= g['date'][:16]:
        return float(v[1])
    return x['eff'] + BPI_HOME * x['home']
TFEATS = ['efft', 'tmkt', 'one', 'early']
# totals (Oct 19 2026, scripts/cbb_games_research.py totals2): the tempo knobs tuned on 2016-20 total error (tempo
# prior weight tlam 4 -> 2 games, tempo carried over 0.6 -> 1.0, market total step 0.2 -> 0.5) and 'early' (the
# efficiency total's gap to the market total, fading over each team's first 10 games) kept at t -2.3: totals MAE
# 13.798 -> 13.756 on 2016-20 (t -5.4), 13.551 -> 13.508 held out (t -6.1); the margin gains too (t -4.2 / -5.6).
# Not kept: the total split into its possessions and efficiency parts (-1.3), home (-1.2), conference game, postseason
# thl (Oct 29 2026, pace research): the total's possessions from its own copy of the tempo solve, decayed with a 20-day
# half-life (the margin's tempo keeps the season-long weights, hl). Recent tempo is worth more to the total than early-
# season games: totals MAE 2016-20 13.741 -> 13.712 (t -2.2), 2021-26 13.475 -> 13.432 (t -2.8); on top of the closing
# total (stack of close + model gap) t -4.1 / -1.1. 45 days: -4.0 / -3.8, close -2.9 / -1.2 (20 has the lower tuning MAE)
TKNOBS = {'tlam': [1.0, 2.0, 3.0, 4.0], 'tcarry': [0.6, 0.8, 0.9, 1.0], 'tk': [0.2, 0.3, 0.4, 0.5, 0.7]}
# fvtop and agew: the board's FV model on the roster, kept Oct 19 2026 (fv_test: top-5 E[FV] t -3.6 on 2016-20, -4.0
# on 2021-26; minutes-weighted age on top of it t -5.0 / -8.8). Not kept: minutes-weighted E[FV] (+3.9 on top),
# freshmen E[FV] (+0.4, held out +4.5), minutes-weighted 3-season BPM (+1.7)
# rret, newmin, tenure (scripts/cbb_roster.py, Oct 21 2026; forward selection on 2016-20, t -2.2 / -5.1 / -3.6): the
# returners' projected BPM x projected minutes share in place of ret, the minutes share projected for non-freshman
# newcomers (juco, international, sit-outs), the head coach's seasons at the school
# Oct 23 2026 (scripts/cbb_returners_research.py): rret also counts players back from a lost season (injury, a sit-out
# year), projected off their last healthy line: 2016-20 t -3.7, 2021-26 t -0.9 (lined -2.6)
# fvfrm (scripts/fv_mean_games.py cbb, Oct 21 2026): freshmen's E[FV] at the mean of its outcome odds (the board's
# headline since PR #335), above 20, summed; t -3.4 on 2016-20, 2021-26 -.0009 (not worse). At the grade it passes
# tuning too (-3.5) but is worse held out (+.0003). fvtop stays on the grade (at the mean: +3.3 on 2016-20)
# Oct 30 2026 audit: history's fvtop/agew/fvfrm rebuilt (fvfrm had been cached under an older fv_dist map, +.55 a
# team live over history) with the board's age date, guard and power flags; live unranked freshmen count at FR_PLAY.
# History error unchanged (2021-26 MAE +.0001, t .5; lined t -.2); the live prior sits .28 lower, flat (sd .10)
# market disagreement (scripts/cbb_mdis_research.py, data/cbb_mdis_research.json; pre-registered, Holm over 5): where the
# close and the model disagree about a team, they disagree again in its next game (r .45) and the close is mostly right.
# d_team starts each season at 0; after each day, e = (close - p0) - (d_home - d_away), both sides move DIS_K x e, p0
# the other inputs' margin (walk-forward weights in the history, 'coef0' live). mdis = d_home - d_away is one more
# input; tdis the same on totals (d_home + d_away). Lined games 2021-26: margin MAE 9.057 -> 9.009 (t -8.6; close
# 8.986), totals 13.401 -> 13.366 (t -5.6); 2016-20 t -4.3 / -5.0; 2025-26 (closes after the line source changed)
# -.044 / -.033. Constant .2 picked on 2016-20 (.1-.5, 1/n gains, a season carry and a daily ridge solve all flat)
DIS_K = 0.2
GAPF = False                  # margin's gap as the filter (MarketGap) in place of DIS_K steps
PRIOR_F = ['one', 'last', 'retmin', 'tr', 'trmin', 'fvtop', 'agew', 'tenure', 'rret', 'fvfrm', 'nohist', 'ptrdn', 'cres']   # fr, lastret, newmin out Oct 21 2026
# nohist (Oct 26 2026, scripts/cbb_ark_research.py): 1 for a season with no final ratings the season before (2014, where
# the history starts). Every 2014 team's 'last' was the -8 stand-in, so those rows bent the 'last' coefficient (and the
# terms that stand in for it) in every later prior fit; the indicator gives them their own intercept. Never 1 live.
# Found by a placebo while testing T-Rank's preseason rating: 2016-20 margin MAE t -1.8, 2021-26 -0.0015 (t -8.4), lined
# 2021-26 t -6.3
# ptrdn (Oct 26 2026, scripts/cbb_ark_research.py): transfers' minutes share x their step down in level (new team's box
# margin minus the old one's, when negative) / 10, from the 2020-21 transfer waiver on (0 before 2021). Players who drop
# a level beat the roster projection (coef ~-4.7: a team whose transfers fill half the minutes, each from a team 10 pts
# better, gains ~2.4). Judged inside the portal era: 2021-23 margin MAE t -3.2, held out 2024-26 t -4.1 (lined -3.0);
# the same term over all seasons fails 2016-20 (few transfers then). Step-up transfers (ptrup) add nothing
# cres (Oct 30 2026, scripts/cbb_oct30_research.py, built by scripts/cbb_coach_prior.py): the head coach's misses
# against this preseason prior (final net - prior net) in his earlier seasons, any school, summed over (seasons + 2).
# Coaches who beat the roster projection keep doing it (coef ~.6). 2016-20 margin MAE t -1.85, 2021-26 -.0046 (t -3.9),
# lined -.0026 (t -2.4), 2021-23 t -2.8 and 2024-26 t -2.7. Failed the same day: the coach's misses at the current
# school only (cres_s, lined held out flat), the program's last three misses (pres), last season's late-season residual
# carried by the returning minutes (ltrend), projected-minutes-weighted roster height (hgt), and blowout damping in
# the efficiency solve (bcap: raw or from the expected margin, 15-30 pts per 100; helps 2016-20, worse 2021-26)
X = 'X'                                   # every non-D-I opponent, one rating
LG = '__lg__'                             # the prior's league-level entry (tempo, efficiency: P['lgcar'])
NOFEAT = True                             # roster-less teams take the mean final of earlier ones (Oct 21 2026)
# home courts a mile up or close (feet): Air Force, Colorado, Colorado St., Denver, Wyoming, Utah, Utah St., BYU,
# Utah Valley, Utah Tech, Southern Utah, Weber St., New Mexico, Northern Arizona, Montana St., Idaho St., Nevada, UNLV?
# (UNLV 2,000 ft, left out), Northern Colorado, Grand Canyon (1,100, left out)
ALT = {'2005', '38', '36', '2172', '2751', '254', '328', '252', '3084', '3101', '253', '2692', '167', '2464', '147', '304', '2440', '2458'}


def box_poss(summary):
    """a game's possessions from ESPN's box score: each side's FGA - offensive rebounds + turnovers + .475 x FTA, the
    two averaged. Barttorvik's count to within .06 a game (647 games of 2026-27, r .999): the stand-in when its
    schedule file doesn't come"""
    v = []
    for t in (summary.get('boxscore') or {}).get('teams') or []:
        st = {x.get('name'): x.get('displayValue') for x in t.get('statistics') or []}
        try:
            fga = float(st['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1])
            fta = float(st['freeThrowsMade-freeThrowsAttempted'].split('-')[1])
            v.append(fga - float(st['offensiveRebounds']) + float(st.get('totalTurnovers') or st['turnovers']) + 0.475 * fta)
        except (KeyError, ValueError, IndexError, AttributeError, TypeError):
            return None
    return round(sum(v) / 2, 1) if len(v) == 2 and min(v) > 30 else None


def poss_secs(plays, home, away):
    """ESPN summary play-by-play -> (home, away) seconds with the ball, or None when the log is partial (under 60 shots).
    The same reading as cbb_edge_research.pbp_secs on hoopR: running clock only, time between two events goes to the
    side that had the ball after the first; a made shot or free throw or a turnover hands it over, a rebound, steal or
    jump ball goes to its team, a miss keeps it until the rebound."""
    home, away = str(home), str(away)
    opp = {home: away, away: home}
    sec = {home: 0.0, away: 0.0}
    own = prev = per = None
    nshot = 0
    # game order = period, then the clock running down, then ESPN's sequence (its sequence numbers alone are out of
    # order on some games: plays inserted late carry later numbers)
    rows = []
    for r in plays:
        c = str((r.get('clock') or {}).get('displayValue') or '')
        try:
            m, s = c.split(':') if ':' in c else ('0', c)
            rows.append((int((r.get('period') or {}).get('number')), -(float(m) * 60 + float(s)),
                         float(r.get('sequenceNumber') or 0), r))
        except (TypeError, ValueError):
            continue
    rows.sort(key=lambda x: x[:3])
    for pn, nclk, _, r in rows:
        clk = -nclk
        if pn != per:
            per, prev, own = pn, clk, None
        T = str((r.get('team') or {}).get('id') or '') or None
        if T not in opp:
            T = None
        ty = str((r.get('type') or {}).get('text') or '')
        tx = f" {str(r.get('text') or '').lower()} "
        shoot, score = bool(r.get('shootingPlay')), bool(r.get('scoringPlay'))
        dt = prev - clk
        if dt > 0:
            o = own
            if o is None and T is not None and (shoot or 'Turnover' in ty):
                o = T
            if o is not None:
                sec[o] += dt
        prev = clk
        if T is None:
            continue
        if 'FreeThrow' in ty or 'Free Throw' in ty:
            own = opp[T] if ' made ' in tx else T
        elif shoot:
            nshot += 1
            own = opp[T] if score else T
        elif 'Rebound' in ty or 'Jumpball' in ty or 'Steal' in ty:
            own = T
        elif 'Turnover' in ty:
            own = opp[T]
    if nshot < 60:
        return None
    return [round(sec[home], 1), round(sec[away], 1)]


def et_date(iso):
    """a tip's US game day, the date Barttorvik keys its logs by: UTC minus 8 h keeps 10 pm Pacific and 9 pm Hawaii
    tips on their own day (UTC minus 5 moved them to the next one, so their inj, pinj and luck joins missed)"""
    return (datetime.fromisoformat(iso.replace('Z', '+00:00')) - timedelta(hours=8)).strftime('%Y-%m-%d')


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


# ---------------------------------------------------------------- data
def load_hist():
    return json.load(gzip.open(HIST))


def bt_map(games, prior_rows=None):
    """ESPN team id -> Barttorvik name (the possessions join carries both)"""
    m = defaultdict(lambda: defaultdict(int))
    for g in games:
        if 'hb' in g:
            m[g['home']][g['hb']] += 1; m[g['away']][g['ab']] += 1
    out = {t: max(c, key=c.get) for t, c in m.items()}
    return out


def d1_set(games):
    """D-I teams: the ones Barttorvik rates (non-D-I games have no Barttorvik row)"""
    c = defaultdict(int)
    for g in games:
        if 'hb' in g:
            c[g['home']] += 1; c[g['away']] += 1
    return {t for t, n in c.items() if n >= 3}


BT_LIVE_SEASON = 2027   # the season in progress: its logs are re-pulled each run
_BT_PULLED = set()


def bt_logs(season):
    """Barttorvik per-game player rows: team -> [(date, {pid: (min, gbpm)})] in date order"""
    p = os.path.join(BTLOG, f'{season}.json.gz')
    # a past season's file once; the season in progress once a run (the cached copy stays when Barttorvik answers
    # with a page instead of the file, so a blocked pull keeps the last logs rather than none)
    live = season >= BT_LIVE_SEASON and season not in _BT_PULLED
    if live or not os.path.exists(p) or os.path.getsize(p) < 2000:
        os.makedirs(BTLOG, exist_ok=True)
        if live:
            # a page in place of the file: the games the cached logs lack come from ESPN's box scores in Barttorvik's
            # row shape (scripts/cbb_espn_logs.py: box counts exact, game BPM by a held-out regression)
            import cbb_espn_logs as EL
            EL.pull(season, p, ua=UA)
        else:
            subprocess.run(['curl', '-s', '-m', '300', '-A', UA, f'https://barttorvik.com/{season}_all_advgames.json.gz', '-o', p + '.new'], check=False)
            try:
                with open(p + '.new', 'rb') as fh:
                    good = fh.read(2) == b'\x1f\x8b'
            except OSError:
                good = False
            if good:
                os.replace(p + '.new', p)
            else:
                print(f'barttorvik {season} game logs: got a page, not the file' + (', keeping the cached logs' if os.path.exists(p) else ''))
        _BT_PULLED.add(season)
    rows = bt_rows(season)
    by = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        try:
            d = str(r[0]); d = f'{d[:4]}-{d[4:6]}-{d[6:8]}'
            if (r[8] or 0) > 0:
                by[r[47]][d][r[51]] = (float(r[8]), float(r[44] or 0))
        except (IndexError, TypeError, ValueError):
            continue
    return {t: sorted(v.items()) for t, v in by.items()}


_PRIOR_ROWS = {}


def bt_rows(season):
    """Barttorvik's per-game player rows for a season (bt_logs pulls them). A past season whose file this run lacks
    (Barttorvik answers CI with a page: the live injury report's last-season lines) comes from the board's careers
    (cbb_prior.json.gz): each player's line that season as gp games of his minutes a game at his season BPM, in the
    row shape the readers use (date, min, game BPM, team, name, pid); [] when neither has it"""
    try:
        return json.load(gzip.open(os.path.join(BTLOG, f'{season}.json.gz')))
    except Exception:
        pass
    if season >= BT_LIVE_SEASON:
        return []
    if season in _PRIOR_ROWS:
        return _PRIOR_ROWS[season]
    try:
        d = json.load(gzip.open(os.path.join(HERE, 'cbb_prior.json.gz')))
    except (OSError, ValueError):
        return []
    K = {k: i for i, k in enumerate(d['keep'])}; ni = d['cols'].index('name')
    lines = []
    for row, c in zip(d['rows'], d['careers']):
        if not str(c.get('pid') or '').isdigit():
            continue
        for x in c['seasons']:
            if x[K['year']] == season and x[K['gp']] and x[K['mp']] and x[K['bpm']] is not None:
                lines.append((x[K['team']], row[ni], int(c['pid']), int(round(x[K['gp']])), float(x[K['mp']]), float(x[K['bpm']])))
    day0 = datetime(season - 1, 11, 1)   # a team's games: as many as its most-used player played
    out = []
    for t, nm, pid, g, mp, bpm in lines:
        for k in range(g):
            r = [None] * 52
            r[0] = int((day0 + timedelta(days=k)).strftime('%Y%m%d')); r[8] = mp; r[44] = bpm
            r[47], r[48], r[51] = t, nm, pid
            out.append(r)
    if out:
        print(f'barttorvik {season} game logs: none this run; {len(lines)} season lines from the board careers stand in')
    _PRIOR_ROWS[season] = out
    return out


def bt_shoot(season):
    """Barttorvik per-game player rows summed by team: (team, date) -> [3PM, 3PA, FTM, FTA, points]"""
    bt_logs(season)
    try:
        rows = json.load(gzip.open(os.path.join(BTLOG, f'{season}.json.gz')))
    except Exception:
        return {}
    out = defaultdict(lambda: [0.0] * 5)
    for r in rows:
        try:
            d = str(r[0]); d = f'{d[:4]}-{d[4:6]}-{d[6:8]}'
            v = out[(r[47], d)]
            for i, c in enumerate((25, 26, 27, 28, 33)):
                v[i] += float(r[c] or 0)
        except (IndexError, TypeError, ValueError):
            continue
    return dict(out)


# a rotation player who sat his team's last game sits the next one at these rates, by games missed in a row (1, 2, 3,
# 4+; Barttorvik logs 2016-20, weighted by the term's player value; all games 2016-26: .644); SIT_AGAIN is the
# all-streak rate the 'inj' weight was fit on. Weighting each player by his streak's rate (avail streak=True) fails:
# 2016-20 t +0.2, 2021-26 +0.65 (scripts/cbb_inj_research.py, Oct 21 2026), so the live term counts every one at 1
SIT_STREAK = {1: 0.518, 2: 0.678, 3: 0.765, 4: 0.863}
SIT_AGAIN = 0.644
# the absent player's value is over his own team's bench, shrunk to the flat -3 by this many bench minutes (Oct 21 2026,
# scripts/cbb_inj_research.py: 400 min t -1.77 on 2016-20, -1.86 on 2021-26; 150 min -1.28 / -1.20)
BENCH = 400.0
# the share of a player's absence the ratings already hold: each sitter's value x (1 - ABSORB x games he has missed /
# (team games + ABSORB_LAM)), the efficiency solve's weight on the games without him (hl 0: every game alike, lam
# prior games with him). Off (0): scripts/cbb_inj_research.py absorb (Nov 2 2026): ABSORB 1 passes 2016-20 (MAE t -2.48)
# but not held out (2021-26 MAE 9.5756 both, t -0.3; edge shrunk to the close 8.9631 both, t 0.0; further from the
# close on both spans, t +5.6 / +1.7); ABSORB .5 t -0.87 / -0.44
ABSORB, ABSORB_LAM = 0.0, 4.0


def avail(logs, repl=-3.0, n0=150.0, streak=False, listed=None, bench=BENCH, prior=None, pk=0.0, absorb=None, alam=None):
    """value of the rotation players who sat out the team's last game, per 100 possessions against a replacement:
    (BPM to date, shrunk to -1 by n0 minutes, minus repl) x his minutes a team game / 40. Rotation: 12+ minutes when he
    plays and in 60% of the team's games, 3+ games in. Keyed (team, date of the game it applies to); 'next' = after the last.
    streak: each player who sat at his chance to sit again by his run of missed games (SIT_STREAK) over SIT_AGAIN, the
    rate the term's weight was fit on. listed: team -> {pid: chance he sits} from the injury report, for the 'next'
    game: a listed player counts at that chance over SIT_AGAIN, whether or not he played the last game. bench: the
    replacement level is the team's own bench (its non-rotation players' minutes-weighted BPM to date, shrunk to repl
    by `bench` minutes) in place of the flat repl: the value lost is the absent player's over who takes his minutes.
    prior / pk (in-season values, team idea 4): a player with a line last season (prior: pid -> his BPM then, shrunk)
    is shrunk to that with pk minutes in place of the flat -1 with n0 (scripts/cbb_inseason_research.py).
    absorb / alam: the ratings' share of his absence taken off (ABSORB above)"""
    absorb = ABSORB if absorb is None else absorb
    alam = ABSORB_LAM if alam is None else alam
    out = {}
    for t, gl in logs.items():
        st = {}            # pid -> [games, minutes, gbpm x minutes]
        run = defaultdict(int)
        L = (listed or {}).get(t, {})
        for k in range(len(gl) + 1):
            v = 0.0
            if k >= 3:
                last = gl[k - 1][1]
                rp = repl
                if bench:
                    bs = [(mn, bm) for g, mn, bm in st.values() if g < 0.6 * k or mn / g < 12]
                    rp = (sum(b for _, b in bs) + repl * bench) / (sum(m for m, _ in bs) + bench)
                for pid, (g, mn, bm) in st.items():
                    if g < 0.6 * k or mn / g < 12:
                        continue
                    if k == len(gl) and pid in L:
                        f = L[pid] / SIT_AGAIN
                    elif pid in last:
                        continue
                    else:
                        f = SIT_STREAK[min(run[pid], 4)] / SIT_AGAIN if streak else 1.0
                    if prior and pk and pid in prior:
                        bpm = (bm + prior[pid] * pk) / (mn + pk)
                    else:
                        bpm = (bm + -1.0 * n0) / (mn + n0)
                    if absorb:
                        f *= max(0.0, 1 - absorb * (k - g) / (k + alam))
                    v += f * max(0.0, bpm - rp) * (mn / k) / 40
            out[(t, gl[k][0] if k < len(gl) else 'next')] = round(v, 3)
            if k < len(gl):
                for pid, (mn, gb) in gl[k][1].items():
                    s = st.setdefault(pid, [0, 0.0, 0.0])
                    s[0] += 1; s[1] += mn; s[2] += gb * mn
                for pid in st:
                    run[pid] = 0 if pid in gl[k][1] else run[pid] + 1
    return out


def pre_out(logs, prev, repl=-3.0, n0=150.0, minmin=200.0, bench=BENCH, listed=None, absent=None):
    """value of players with a line last season (minmin+ minutes, any team) who haven't played for the team yet this
    season, per 100 possessions against a replacement: (last season's minute-weighted game BPM, shrunk to -1 by n0
    minutes, minus the bench) x his minutes a team game then / 40. History: the team's players who play later in the
    season (the opening absences an injury report shows); live (listed: team -> {pid: chance he sits}): the report's
    players who haven't played yet, at that chance. avail() counts a player once he has played; this is the part
    before. Keyed (team, date of the game), 'next' after the last"""
    tot = defaultdict(lambda: [0.0, 0.0, defaultdict(float)])
    ng = {t: len(gl) for t, gl in prev.items()}
    for t, gl in prev.items():
        for _, d in gl:
            for pid, (mn, gb) in d.items():
                z = tot[pid]; z[0] += mn; z[1] += gb * mn; z[2][t] += mn
    val = {}
    for pid, (m, b, by) in tot.items():
        if m >= minmin:
            main = max(by, key=by.get)
            val[pid] = ((b - n0) / (m + n0), m / max(1, ng[main]))
    out = {}
    teams = set(logs) | set(listed or {})
    for t in teams:
        gl = logs.get(t, [])
        if listed is not None:
            pre = {pid: f for pid, f in (listed.get(t) or {}).items() if pid in val}
        else:
            pre = {pid: 1.0 for _, d in gl for pid in d if pid in val}
            # history with ABSENT: the team's lost-season players too (no game this season; back the season after)
            pre.update({pid: 1.0 for pid in (absent or {}).get(t, ()) if pid in val})
        seen, st = set(), {}
        for k in range(len(gl) + 1):
            rp = repl
            if bench and k >= 3:
                bs = [(mn, bm) for g, mn, bm in st.values() if g < 0.6 * k or mn / g < 12]
                rp = (sum(b for _, b in bs) + repl * bench) / (sum(m for m, _ in bs) + bench)
            # history: absent from this game too (the box score stands in for the report); live: the report's players
            now = gl[k][1] if listed is None and k < len(gl) else {}
            v = sum(f * max(0.0, val[pid][0] - rp) * val[pid][1] / 40 for pid, f in pre.items() if pid not in seen and pid not in now)
            out[(t, gl[k][0] if k < len(gl) else 'next')] = round(v, 3)
            if k < len(gl):
                for pid, (mn, gb) in gl[k][1].items():
                    seen.add(pid)
                    z = st.setdefault(pid, [0, 0.0, 0.0]); z[0] += 1; z[1] += mn; z[2] += gb * mn
    return out


PINJ = {}                                 # (Barttorvik team, date) -> pre_out value ('pinj')


def last_bpm(season, n0=150.0):
    """pid -> his minutes-weighted game BPM over the season before, shrunk to -1 by n0 minutes (any team: a transfer
    keeps his Barttorvik id)"""
    tot = defaultdict(lambda: [0.0, 0.0])
    for t, gl in bt_logs(season - 1).items():
        for _, d in gl:
            for pid, (mn, gb) in d.items():
                tot[pid][0] += mn; tot[pid][1] += gb * mn
    return {pid: (b - n0) / (m + n0) for pid, (m, b) in tot.items() if m > 0}


# ABSENT (research toggle, scripts/cbb_prior_lookahead_research.py): history rosters hold only the players who logged
# minutes that season; live rosters hold everyone. With ABSENT, a player with minutes for a team the season before and a
# line for the same team the season after but none in between (a lost season: injury, redshirt) is put back on that
# season's roster with no line of his own, as the preseason roster had him, and the pinj history counts him out all
# season, as the injury report would
ABSENT = False
RESEARCH = '/mnt/project-files/cbb/backtest/research_seasons.csv'


def season_after():
    """pid -> Barttorvik team for the season after the research seasons (the frozen live prior's rosters)"""
    d = json.load(gzip.open(os.path.join(HERE, 'cbb_prior.json.gz')))
    return {str(c['pid']): c['bt'] for c in d['careers'] if c.get('pid') and c.get('bt')}


def season_after_logs(season):
    """season_after() in game-log ids: the players with no line in season (the last finished one) whose line the
    season before is for the team the live rosters have them on, matched by name (names.py) within that team's logs"""
    import names as NM
    d = json.load(gzip.open(os.path.join(HERE, 'cbb_prior.json.gz')))
    K = {k: i for i, k in enumerate(d['keep'])}
    ci = {k: i for i, k in enumerate(d['cols'])}
    pn = defaultdict(dict)
    try:
        for r in json.load(gzip.open(os.path.join(BTLOG, f'{season - 1}.json.gz'))):
            pn[r[47]][r[51]] = r[48]
    except Exception:
        return {}
    out = {}
    for row, c in zip(d['rows'], d['careers']):
        yrs = {x[K['year']]: x[K['team']] for x in c['seasons']}
        t = c.get('bt')
        if t and season not in yrs and yrs.get(season - 1) == t and pn.get(t):
            hit, _ = NM.Matcher([{'pid': p, 'name': n} for p, n in pn[t].items()], team=None, pos=None, sport='basketball').find(row[ci['name']])
            if hit:
                out[hit['pid']] = t
    return out


def absent_players(lines, after=None):
    """lines: year -> pid -> team (seasons with a line), after: pid -> team the season after the last. Returns
    year -> {pid: team} for players with a line for a team in y - 1 and for the same team in y + 1, none in y"""
    ys = sorted(lines)
    out = {}
    for y in ys[1:]:
        nxt = lines.get(y + 1) if y + 1 in lines else (after if y == ys[-1] else None)
        if nxt is None:
            continue
        out[y] = {pid: t for pid, t in lines[y - 1].items() if pid not in lines[y] and nxt.get(pid) == t}
    return out


def research_seasons():
    """year -> pid -> research row; with ABSENT, lost-season players added back with an empty line (see ABSENT)"""
    import csv
    by = defaultdict(dict)                     # year -> pid -> row
    for r in csv.DictReader(open(RESEARCH)):
        by[int(r['year'])][r['pid']] = r
    if ABSENT:
        lines = {y: {pid: r['team'] for pid, r in v.items() if r['min_per'] not in ('', '0', '0.0')} for y, v in by.items()}
        lines_any = {y: {pid: r['team'] for pid, r in v.items()} for y, v in by.items()}
        for y, A in absent_players(lines, season_after()).items():
            for pid, t in A.items():
                if pid in lines_any[y]:
                    continue
                r = dict(by[y - 1][pid])
                r.update({'team': t, 'year': str(y), 'min_per': '', 'bpm': '', 'gp': '0'})
                by[y][pid] = r
    return by


def team_prior_hist():
    """scripts/data/cbb_team_prior.json from the board's Barttorvik research seasons (one row per player season):
    season -> Barttorvik team -> roster features (see PRIOR_F)"""
    by = research_seasons()
    out = {}
    for y in range(FIRST, LAST + 1):
        T = defaultdict(lambda: {'ret': 0.0, 'retmin': 0.0, 'tr': 0.0, 'trmin': 0.0, 'fr': 0.0})
        for pid, r in by[y].items():
            f = T[r['team']]
            p = by[y - 1].get(pid)
            if p and p['min_per']:
                share = float(p['min_per']) / 100
                v = share * float(p['bpm'] or 0)
                if p['team'] == r['team']:
                    f['ret'] += v; f['retmin'] += share / 5
                else:
                    f['tr'] += v; f['trmin'] += share / 5
            elif r['yr'] == 'Fr':
                f['fr'] += recruit_pts(r.get('on3rk'), r.get('rk247'))
        out[y] = {t: {k: round(v, 3) for k, v in f.items()} for t, f in T.items()}
        for t, f in team_fv(y, by).items():
            out[y].setdefault(t, {}).update(f)
    out = {str(y): v for y, v in out.items()}
    import cbb_roster
    cbb_roster.add_terms(out)
    return out


FV_CANDS = ['fvw', 'fvfr', 'fvtop', 'bpm3w', 'agew']


def player_fv(feats, grp):
    """E[FV] for the prior's roster FV terms (fvtop, fvfrm), from the board's models as they stood when those terms'
    history was built (scripts/data/cbb_prior_fvfit.json, Oct 30 2026), not the board's models of the day. Read from
    data/cbb_fit.json it moved with every board refit while the history it was weighted on stayed put: after the
    Nov 3 and Nov 26 returner refits (ht_g, splus, pxpm kept, none of them fed here) the live fvtop averaged .87
    (sd 1.41) against the 2.16 (sd 3.30) the weights were fit on, and the rosters with the most FV started up to 4
    points per 100 low all season (scripts/research/cbb_prior_fv_dec09, Dec 9 2026). A rebuild of the history on
    newer models replaces this file and refits the prior in the same change (prior_drift() is the build gate's check)"""
    global _FVFIT
    try:
        _FVFIT
    except NameError:
        _FVFIT = json.load(open(os.path.join(HERE, 'data', 'cbb_prior_fvfit.json')))['models']
    m = _FVFIT[grp]
    z = []
    for k, mu, sd in zip(m['kept'], m['mean'], m['sd']):
        v = feats.get(k)
        z.append(0.0 if v is None or sd == 0 else max(-4.0, min(4.0, (v - mu) / sd)))
    z = np.array(z)
    ps, c = [], 1.0
    for w in m['w']:
        c *= 1 / (1 + math.exp(-max(-30, min(30, w[0] + np.dot(w[1:], z)))))
        ps.append(c)
    return 20 + 10 * (ps[0] + ps[1] + ps[2]) + (m['topMean'] - 50) * ps[3]


def research_feats(p, team, full=False):
    """a player's preseason FV inputs for the season after research row p (Barttorvik line, cbb/backtest columns);
    full: also porpag, ht_g and Stat+ (returner drivers since PR #734; scripts/cbb_nov03_research.py)"""
    n = lambda k: float(p[k]) if p.get(k) not in (None, '', 'nan') else None
    age = n('age')
    if full:
        return {**research_feats(p, team), **fv_extra(p['bpm'], p.get('porpag'), p.get('hti'), p.get('role'),
                                                      p.get('min_per'), p.get('gp'))}
    # as the board's model (cbb_fit.features) reads them: age on Nov 1 entering the season (the research age is on Feb 1
    # of the season before, so + .75), guard = point and combo guards only (the research flag also counts wings), and
    # the old Pac-12 a power conference through its last season (Oct 30 2026: history had age +1 and the research
    # flags, so its E[FV] sat below the live board's: top-5 mean -.24 FV)
    return {'on3': n('on3'), 'bpm': n('bpm'), 'bpm3': n('bpm3'), 'dbpm': n('dbpm'), 'trend': n('bpm_trend'), 'min_per': n('min_per'),
            'ast': n('ast'), 'stl': n('stl'), 'blk': n('blk'), 'ftr': n('ftr'), 'rim': n('rim'), 'dporpag': n('dporpag'),
            'power': power(p['conf'], int(p['year'])), 'age': age + 0.75 if age else None,
            'guard': 1.0 if p.get('role') in GUARDS else 0.0, 'transfer': 1.0 if p['team'] != team else 0.0}


GUARDS = {'Pure PG', 'Scoring PG', 'Combo G'}
ROLE3 = {'Pure PG': 'G', 'Scoring PG': 'G', 'Combo G': 'G', 'Wing G': 'W', 'Wing F': 'W', 'Stretch 4': 'B', 'PF/C': 'B', 'C': 'B'}
POS3 = {'Pure PG': 'G', 'Scoring PG': 'G', 'Combo G': 'G', 'Wing G': 'G', 'Wing F': 'F', 'Stretch 4': 'F', 'PF/C': 'C', 'C': 'C'}
SPLUS = {'G': (0.10, 3.85), 'F': (0.50, 4.05), 'C': (0.52, 4.31)}     # cbb_fit.SPLUS


def fv_extra(bpm, porpag, hti, role, min_per=None, gp=None):
    """porpag (shrunk as cbb_fit.season_line, on minutes from Min% x 40 x games), ht_g (height against his role) and
    splus (BPM against his position, cbb_fit.features) for one past line"""
    n = lambda v: float(v) if v not in (None, '', 'nan') else None
    b, pp, ht, mp, g = n(bpm), n(porpag), n(hti), n(min_per), n(gp)
    mpt = (mp or 0) / 100 * 40 * (g or 0)
    mu, sd = SPLUS.get(POS3.get(role, 'F'), SPLUS['F'])
    return {'porpag': (pp * mpt) / (mpt + 300) if pp is not None else 0.0,
            'ht_g': (ht or 77.0) - {'G': 75, 'W': 78, 'B': 81}.get(ROLE3.get(role, 'W'), 78),
            'splus': 100 + 25 * ((b or 0) - mu) / sd}


def power(conf, year):
    """cbb_fit's power flag: the six power conferences, the old Pac-12 through 2024 (P12_LAST)"""
    return 1.0 if conf in {'ACC', 'B10', 'B12', 'SEC', 'BE', 'P12'} and (conf != 'P12' or year <= 2024) else 0.0


def height_pos(hti):
    """a freshman's position from his listed height (known before the season), for the at-mean restatement"""
    h = float(hti) if hti not in (None, '', 'nan') else None
    return 'G' if h is not None and h <= 76 else 'C' if h is not None and h >= 82 else 'F'


def team_fv(y, by):
    """team FV terms for season y: minutes-weighted E[FV] above 20 of returners and transfers (last season's minutes
    share), freshmen's E[FV] above 20 summed, the mean of the top 5 E[FV], minutes-weighted 3-season BPM and age"""
    T = defaultdict(lambda: {'fvw': 0.0, 'fvfr': 0.0, 'fvfrm': 0.0, 'bpm3w': 0.0, 'agen': 0.0, 'aged': 0.0, 'es': []})
    for pid, r in by[y].items():
        f = T[r['team']]
        p = by[y - 1].get(pid)
        if p and p['min_per']:
            share = float(p['min_per']) / 100
            x = research_feats(p, r['team'])
            e = player_fv(x, 'returner')
            f['fvw'] += (e - 20) * share; f['es'].append(e)
            f['bpm3w'] += (x['bpm3'] or 0) * share
            if x['age']:
                f['agen'] += x['age'] * share; f['aged'] += share
        elif r['yr'] == 'Fr':
            lr = [-math.log(min(float(v), 500)) for v in (r.get('on3rk'), r.get('rk247')) if v not in (None, '', 'nan') and float(v) > 0]
            l = sum(lr) / len(lr) if lr else -math.log(600)
            e = player_fv({'rg_lrk': l, 'top': max(0.0, l + math.log(25)), 'top5': max(0.0, l + math.log(5)), 'yr': 1.0}, 'newcomer')
            f['fvfr'] += e - 20; f['es'].append(e)
            # position from height, not the season's own Barttorvik role (that is drawn from the minutes he went on to play)
            f['fvfrm'] += fr_mean(e, height_pos(r.get('hti'))) - 20
    out = {}
    for t, f in T.items():
        es = sorted(f['es'], reverse=True)[:5]
        out[t] = {'fvw': round(f['fvw'], 3), 'fvfr': round(f['fvfr'], 3), 'fvfrm': round(f['fvfrm'], 3), 'fvtop': round(sum(es) / len(es) - 20, 3) if es else 0.0,
                  'bpm3w': round(f['bpm3w'], 3), 'agew': round(f['agen'] / f['aged'] - 21, 3) if f['aged'] else 0.0}
    return out


def fr_mean(e, pos):
    """a freshman's E[FV] restated at the mean of its outcome odds, as the board restates its headline (fv_dist; the
    fitted curve all the way down, the one the game model's terms were fit on)"""
    from fv_dist import at_mean, cbb_z
    return at_mean('cbb', e, cbb_z('Fr', False, pos, e), low=False)


def recruit_pts(*ranks):
    rk = [float(x) for x in ranks if x not in (None, '', 'nan') and float(x) > 0]
    return max(0.0, math.log(300 / min(rk))) if rk else 0.0


def team_prior_live(season, espn_bt=None):
    """the same features for the coming season from the board's frozen prior (scripts/cbb_prior.json.gz: each 2026-27
    player's ESPN team, Barttorvik team and past lines). Returns ({Barttorvik team: features}, {ESPN id: Barttorvik team},
    {ESPN id: board conference})"""
    import re
    d = json.load(gzip.open(os.path.join(HERE, 'cbb_prior.json.gz')))
    K = {k: i for i, k in enumerate(d['keep'])}
    ci = {k: i for i, k in enumerate(d['cols'])}
    T = defaultdict(lambda: {'ret': 0.0, 'retmin': 0.0, 'tr': 0.0, 'trmin': 0.0, 'fr': 0.0})
    bt, conf = {}, {}
    for row, c in zip(d['rows'], d['careers']):
        m = re.search(r'/(\d+)\.png', row[ci['logo']] or '')
        if not m:
            continue
        conf[m[1]] = row[ci['conf']]
        team = c.get('bt') or (espn_bt or {}).get(m[1])      # the board leaves a few schools unmatched; the games join knows them
        if not team:
            continue
        bt[m[1]] = team
        f = T[team]
        prev = [s for s in c['seasons'] if s[K['year']] == season - 1]
        if prev and prev[0][K['min_per']]:
            s = prev[0]; share = s[K['min_per']] / 100; v = share * (s[K['bpm']] or 0)
            if s[K['team']] == team:
                f['ret'] += v; f['retmin'] += share / 5
            else:
                f['tr'] += v; f['trmin'] += share / 5
        elif row[ci['cls']] == 'Fr' and c.get('rec'):
            f['fr'] += recruit_pts(c['rec'].get('on3rk'), c['rec'].get('rk247'))
    out = {t: {k: round(v, 3) for k, v in f.items()} for t, f in T.items()}
    for t, f in team_fv_live(d, bt, season).items():
        out.setdefault(t, {}).update(f)
    # the roster and coach terms for the season, written offline by scripts/cbb_roster.py --prior (they need the
    # research seasons) and the coach's record against the projection (scripts/cbb_coach_prior.py): rosters are frozen
    # once the season starts
    for t, f in (json.load(open(TPRIOR)).get(str(season)) or {}).items():
        if t in out:
            out[t].update({k: v for k, v in f.items() if k in ('rret', 'newmin', 'tenure', 'trdn', 'cres')})
    return out, bt, conf


# unranked freshmen with minutes in the research seasons 2022-26 (735 a season) over unranked freshmen on the 2026-27
# preseason rosters (1,023); ranked freshmen match (about 350 a season against 370 rostered)
FR_PLAY = 0.72


def team_fv_live(d, bt, season):
    """fvtop, agew and fvfrm (team_fv) for the coming season from the frozen prior's careers, the same inputs team_fv reads
    from the research seasons"""
    import re
    from cbb_roster import bpm3_research
    K = {k: i for i, k in enumerate(d['keep'])}
    ci = {k: i for i, k in enumerate(d['cols'])}
    T = defaultdict(lambda: {'agen': 0.0, 'aged': 0.0, 'es': [], 'fvfrm': 0.0})
    for row, c in zip(d['rows'], d['careers']):
        m = re.search(r'/(\d+)\.png', row[ci['logo']] or '')
        team = c.get('bt') or (bt.get(m[1]) if m else None)
        if not team:
            continue
        f = T[team]
        prev = [dict(zip(d['keep'], s)) for s in c['seasons'] if s[K['year']] < season]
        # the latest line, whatever its year: history (team_fv) counts only lines from the season before, so live also
        # counts ~100 players back from a lost season. Kept: served that way on history it is no worse (tune t -3.5,
        # held -1.6; scripts/cbb_fvgap_research.py, Nov 4 2026), and the 2027 prior moves under .1 a team
        if prev and prev[-1]['min_per']:
            p = prev[-1]
            # the research column team_fv reads in history, not the board's shrunk 5/4/3 (cbb_roster.bpm3_research)
            bpm3 = bpm3_research(prev[-3:])
            age = None
            if c.get('dob'):
                try:
                    b = datetime.strptime(c['dob'], '%Y-%m-%d')
                    age = (datetime(season - 1, 11, 1) - b).days / 365.25
                except ValueError:
                    pass
            x = {'on3': (c.get('rec') or {}).get('on3'), 'bpm': p['bpm'], 'bpm3': bpm3, 'dbpm': p['dbpm'],
                 'trend': p['bpm'] - prev[-2]['bpm'] if len(prev) >= 2 and p['bpm'] is not None and prev[-2]['bpm'] is not None else 0.0,
                 'min_per': p['min_per'], 'ast': p['ast'], 'stl': p['stl'], 'blk': p['blk'], 'ftr': p['ftr'], 'rim': p['rim'],
                 'dporpag': p['dporpag'], 'power': power(p['conf'], p['year']), 'age': age,
                 'guard': 1.0 if p['role'] in GUARDS else 0.0, 'transfer': 1.0 if p['team'] != team else 0.0}
            f['es'].append(player_fv(x, 'returner'))
            if age:
                share = p['min_per'] / 100
                f['agen'] += age * share; f['aged'] += share
        elif row[ci['cls']] == 'Fr':
            g = c.get('rec') or {}
            lr = [-math.log(min(float(v), 500)) for v in (g.get('on3rk'), g.get('rk247')) if v]
            l = sum(lr) / len(lr) if lr else -math.log(600)
            e = player_fv({'rg_lrk': l, 'top': max(0.0, l + math.log(25)), 'top5': max(0.0, l + math.log(5)), 'yr': 1.0}, 'newcomer')
            f['es'].append(e)
            # history counts only the freshmen who logged minutes; the live roster lists every one, walk-ons included.
            # An unranked freshman counts at the share of them who play (FR_PLAY), ranked ones in full
            f['fvfrm'] += (fr_mean(e, row[ci['pos']]) - 20) * (1.0 if lr else FR_PLAY)
    out = {}
    for t, f in T.items():
        es = sorted(f['es'], reverse=True)[:5]
        out[t] = {'fvtop': round(sum(es) / len(es) - 20, 3) if es else 0.0, 'agew': round(f['agen'] / f['aged'] - 21, 3) if f['aged'] else 0.0,
                  'fvfrm': round(f['fvfrm'], 3)}
    return out


DRIFT_F = ['retmin', 'tr', 'trmin', 'fvtop', 'agew', 'tenure', 'rret', 'fvfrm', 'trdn', 'cres']


def prior_drift(season, live=None, mean_tol=0.5, sd_lo=0.6, sd_hi=1.6):
    """the live prior's roster inputs against the last history season's (scripts/data/cbb_team_prior.json), the values
    the prior weights were fit on: a list of (input, live mean, live sd, history mean, history sd) for every input
    whose D-I mean sits over mean_tol history sds away or whose sd is outside sd_lo-sd_hi of the history's. An input
    built one way in history and another way live fails here before it reaches a rating (python3 scripts/cbb_games.py
    --smoke, the build gate)"""
    if live is None:
        live = team_prior_live(season, bt_map(load_hist()))[0]
    H = json.load(open(TPRIOR))
    ref = H[str(max(int(y) for y in H if int(y) < season and len(H[y]) > 300))]
    bad = []
    for k in DRIFT_F:
        a = np.array([f[k] for f in live.values() if f.get(k) is not None], float)
        b = np.array([f[k] for f in ref.values() if f.get(k) is not None], float)
        if len(a) < 300 or len(b) < 300 or not b.std():
            bad.append((k, None, None, None, None)); continue
        if abs(a.mean() - b.mean()) > mean_tol * b.std() or not sd_lo <= a.std() / b.std() <= sd_hi:
            bad.append((k, round(float(a.mean()), 3), round(float(a.std()), 3), round(float(b.mean()), 3), round(float(b.std()), 3)))
    return bad


# ---------------------------------------------------------------- the market gap
# the margin's market disagreement as a state-space filter, off (GAPF): it failed held out on lined games on Dec 22 2026
# (9.026 to 9.024, t -0.87; scripts/research/audit_dec21/hoops, second round) and waits on retest cbb_market_gap_filter.
# Every team's gap to the close starts at 0 with sd su and drifts by variance q a day. Once a day is priced, each of its
# games between two D-I teams gives two readings of the home minus away gap net of p0: the close (noise rm) and the
# result (noise rr); an unlined game gives the result alone. A close more than clip sd from the filter's own forecast
# counts at clip sd, so a line stored with its sides swapped moves a team by a bounded amount.
GAP = {'su': 3.0, 'q': 0.06, 'rm': 4.0, 'rr': 110.0, 'clip': 2.5}


class MarketGap:
    """team -> its running gap (gap[t]), read by the history (dis_col) and the live walk (Walk.md)"""

    def __init__(self, **p):
        self.p = {**GAP, **p}
        self.ix, self.mu, self.P, self.day = {}, np.zeros(400), np.zeros((400, 400)), None

    def __getitem__(self, t):
        return float(self.mu[self.ix[t]]) if t in self.ix else 0.0

    def _i(self, t):
        i = self.ix.get(t)
        if i is None:
            i = self.ix[t] = len(self.ix)
            if i >= len(self.mu):
                m, P = np.zeros(2 * i), np.zeros((2 * i, 2 * i))
                m[:i], P[:i, :i] = self.mu, self.P
                self.mu, self.P = m, P
            self.P[i, i] = self.p['su'] ** 2
        return i

    def add(self, day, h, a, close, result):
        """one game of a day (an ordinal): the close (None unlined) and the result (None before it is played), both minus p0"""
        i, j = self._i(h), self._i(a)
        n = len(self.ix)
        if self.day is not None and day > self.day:
            k = np.arange(n)
            self.P[k, k] += self.p['q'] * (day - self.day)
        self.day = day if self.day is None else max(day, self.day)
        for v, R, clip in ((close, self.p['rm'], self.p['clip']), (result, self.p['rr'], None)):
            if v is None:
                continue
            PH = self.P[:n, i] - self.P[:n, j]
            V = PH[i] - PH[j] + R
            e = v - (self.mu[i] - self.mu[j])
            if clip:
                e = max(-clip * V ** 0.5, min(clip * V ** 0.5, e))
            self.mu[:n] += PH * (e / V)
            self.P[:n, :n] -= np.outer(PH, PH / V)


# ---------------------------------------------------------------- ratings
class Ratings:
    """one season's ratings, walked a date at a time"""

    def __init__(self, teams, prior, P, conf=None):
        self.P = P
        self.teams = list(teams) + [X]
        self.ix = {t: i for i, t in enumerate(self.teams)}
        n = self.n = len(self.teams)
        self.pO = np.array([prior.get(t, {}).get('O', -10.0 if t == X else -2.0) for t in self.teams])
        self.pD = np.array([prior.get(t, {}).get('D', -10.0 if t == X else -2.0) for t in self.teams])
        self.pT = np.array([prior.get(t, {}).get('T', 0.0) for t in self.teams])
        # asymmetric tempo (P['aplmix']): each side's seconds a possession, its offense's part plus the opposing
        # defense's, with prior weights aplo / apld games around last season's final
        self.pAo = np.array([prior.get(t, {}).get('ao', 0.0) for t in self.teams])
        self.pAd = np.array([prior.get(t, {}).get('ad', 0.0) for t in self.teams])
        # each team's prior weight as a multiple of lam ('lm'; 1 = the same for every team): research only so far
        # (scripts/cbb_kalman_research.py, a prior's precision by how uncertain the roster makes it)
        self.lm = np.array([prior.get(t, {}).get('lm', 1.0) for t in self.teams])
        # the league's tempo and efficiency before any game: last season's final values (prior[LG], P['lgcar']), else
        # the constants. Team tempo priors are last season's deviations, so a constant league tempo under last
        # season's left every opening day short of possessions
        self.tau0, self.mu0 = prior.get(LG, {}).get('tau', P['tau0']), prior.get(LG, {}).get('mu', P['mu0'])
        # hierarchical prior (team model idea 5): with P['cv'] > 0 each team's offense and defense are its conference's
        # effect plus its own deviation, the conference effect with cv times a team's prior variance, so a result moves
        # every conference-mate's rating a little (precision lam x (I - cv / (1 + cv n_k) J) inside conference k)
        self.PM = None
        cv = P.get('cv', 0.0)
        if cv and conf:
            M = np.eye(n)
            by = defaultdict(list)
            for t, c in conf.items():
                if t in self.ix and t != X:
                    by[c].append(self.ix[t])
            for c, ix in by.items():
                if len(ix) >= 4:
                    M[np.ix_(ix, ix)] -= cv / (1 + cv * len(ix))
            r = np.sqrt(self.lm)
            self.PM = M * np.outer(r, r)
        m = 2 * n + 2
        # the data side of both normal equations, decayed a day at a time (recent games weighted up) and grown by each
        # date's games; solve() adds the prior
        self.A, self.b, self.TA, self.Tb = np.zeros((m, m)), np.zeros(m), np.zeros((n + 1, n + 1)), np.zeros(n + 1)
        # the total's own copy of the tempo solve, on its own half-life (P['thl'], days; none: the same as the margin's)
        self.TA2, self.Tb2 = np.zeros((n + 1, n + 1)), np.zeros(n + 1)
        # the results' change from each side's free throws over expected off its score (ldft), and the asymmetric tempo
        self.dB = np.zeros(m)
        self.dO, self.dD, self.dmu = np.zeros(n), np.zeros(n), 0.0
        self.AA, self.Ab = np.zeros((2 * n + 1, 2 * n + 1)), np.zeros(2 * n + 1)
        self.ao, self.ad, self.ac = self.pAo.copy(), self.pAd.copy(), 1200.0 / self.tau0
        self.day = None
        self.nobs = 0
        self.O, self.D, self.T = self.pO.copy(), self.pD.copy(), self.pT.copy()
        self.T2 = self.T
        self.tau2 = self.tau0
        self.mu, self.h, self.tau = self.mu0, P['h0'], self.tau0
        self.ng = defaultdict(int)

    def i(self, t):
        return self.ix.get(t, self.ix[X])

    def decay(self, day):
        if self.day is not None and self.P['hl'] and day > self.day:
            f = 0.5 ** ((day - self.day) / self.P['hl'])
            self.A *= f; self.b *= f; self.TA *= f; self.Tb *= f; self.dB *= f
        if self.day is not None and self.P.get('thl') and day > self.day:
            f = 0.5 ** ((day - self.day) / self.P['thl'])
            self.TA2 *= f; self.Tb2 *= f; self.AA *= f; self.Ab *= f
        self.day = day

    def add(self, g, day, gap=(0.0, 0.0), luck=(0.0, 0.0), ft=(0.0, 0.0)):
        """gap: (home, away) points per 100 the result is corrected by, for who sat that night (lineup-adjusted
        ratings: half of each side's absences on its offense, half on its defense); luck: (home, away) points of
        shooting luck taken off each side's score (luck-stripped efficiency, P['lw3']); ft: (home, away) free throws
        made over the shooter's FT% to date (the defense ratings' share, P['ldft'])"""
        self.decay(day)
        n = self.n
        h, a = self.i(g['home']), self.i(g['away'])
        poss = g.get('poss') or (g['hs'] + g['as']) / 2.06
        loc = 0.0 if g['neutral'] else 1.0
        # blowout damping (research, P['bcap'] points per 100, off by default): the efficiency margin beyond bcap counts
        # at bslope; P['brel'] measures it from the margin the ratings expected before the game instead of from 0
        damp = 0.0
        if cap := self.P.get('bcap'):
            m = 100 * ((g['hs'] - luck[0]) - (g['as'] - luck[1])) / poss + gap[0] - gap[1]
            e = ((self.O[h] - self.D[a]) - (self.O[a] - self.D[h]) + 2 * self.h * loc) if self.P.get('brel') else 0.0
            r = m - e
            if abs(r) > cap:
                damp = (math.copysign(cap + (abs(r) - cap) * self.P.get('bslope', 0.5), r) - r) / 2
        for off, dfn, pts, l, j in ((h, a, g['hs'] - luck[0], loc, (gap[0] - gap[1]) / 2 + damp),
                                    (a, h, g['as'] - luck[1], -loc, (gap[1] - gap[0]) / 2 - damp)):
            y = 100 * pts / poss + j
            idx = (off, n + dfn, 2 * n, 2 * n + 1)
            val = (1.0, -1.0, 1.0, l)
            for p in range(4):
                for q in range(4):
                    self.A[idx[p], idx[q]] += val[p] * val[q]
                self.b[idx[p]] += val[p] * y
        for off, dfn, f, l in ((h, a, ft[0], loc), (a, h, ft[1], -loc)):
            if f:
                for p, v in zip((off, n + dfn, 2 * n, 2 * n + 1), (1.0, -1.0, 1.0, l)):
                    self.dB[p] -= v * 100 * f / poss
        if self.P.get('aplmix') and g.get('poss'):
            # seconds a possession: each side's from its share of the possession time (play-by-play), else both together
            sec = (2400 + 300 * (g.get('ot') or 0)) / g['poss']
            pt = g.get('pt')
            f = pt[0] / (pt[0] + pt[1]) if pt and pt[0] and pt[1] else None
            if f is not None and 0.3 < f < 0.7:
                rows = [((h, n + a, 2 * n), (1.0, 1.0, 1.0), sec * f), ((a, n + h, 2 * n), (1.0, 1.0, 1.0), sec * (1 - f))]
            else:
                rows = [((h, n + a, a, n + h, 2 * n), (1.0, 1.0, 1.0, 1.0, 2.0), sec)]
            for idx, val, yv in rows:
                for p, vp in zip(idx, val):
                    for q, vq in zip(idx, val):
                        self.AA[p, q] += vp * vq
                    self.Ab[p] += vp * yv
        if g.get('poss'):
            for p in (h, a, n):
                for q in (h, a, n):
                    self.TA[p, q] += 1; self.TA2[p, q] += 1
                self.Tb[p] += poss; self.Tb2[p] += poss
        self.nobs += 1
        self.ng[g['home']] += 1; self.ng[g['away']] += 1

    def solve(self, day):
        P, n = self.P, self.n
        lam = P['lam']
        if not self.nobs:
            return
        self.decay(day)
        pri = np.concatenate([self.pO, self.pD, [self.mu0, P['h0']]])
        prec = np.concatenate([lam * self.lm, lam * self.lm, [0.01, 0.5]])
        prec[self.ix[X]] = prec[n + self.ix[X]] = P.get('xprec', 0.5)
        if self.PM is not None:
            Pm = np.diag(prec)
            Pm[:n, :n] = Pm[n:2 * n, n:2 * n] = lam * self.PM
            Pm[self.ix[X], self.ix[X]] = Pm[n + self.ix[X], n + self.ix[X]] = P.get('xprec', 0.5)
            M, rhs = self.A + Pm, self.b + Pm @ pri
        else:
            M, rhs = self.A + np.diag(prec), self.b + prec * pri
        s = np.linalg.solve(M, np.column_stack([rhs, self.dB]))
        self.O, self.D, self.mu, self.h = s[:n, 0], s[n:2 * n, 0], s[2 * n, 0], s[2 * n + 1, 0]
        # opponent free-throw luck (ldft): the defense ratings from the solve with each side's free throws at the
        # shooter's FT% to date at weight ldft, the offense ratings from the raw one (dO, dmu: research)
        self.dO, self.dD, self.dmu = s[:n, 1], s[n:2 * n, 1], s[2 * n, 1]
        self.D = self.D + P.get('ldft', 0.0) * self.dD
        prec = np.concatenate([np.full(n, P.get('tlam', lam)), [0.01]])
        pt = prec * np.concatenate([self.pT, [self.tau0]])
        s = np.linalg.solve(self.TA + np.diag(prec), self.Tb + pt)
        self.T, self.tau = s[:n], s[n]
        self.T2, self.tau2 = self.T, self.tau
        if P.get('thl'):
            s = np.linalg.solve(self.TA2 + np.diag(prec), self.Tb2 + pt)
            self.T2, self.tau2 = s[:n], s[n]
        if P.get('aplmix'):
            prec = np.concatenate([np.full(n, P['aplo']), np.full(n, P['apld']), [0.01]])
            s = np.linalg.solve(self.AA + np.diag(prec), self.Ab + prec * np.concatenate([self.pAo, self.pAd, [1200.0 / self.tau0]]))
            self.ao, self.ad, self.ac = s[:n], s[n:2 * n], s[2 * n]

    def net(self, t):
        k = self.i(t)
        return self.O[k] + self.D[k]

    def poss(self, h, a):
        return self.tau + self.T[self.i(h)] + self.T[self.i(a)]

    def tposs(self, h, a):
        """possessions for the total: the thl copy of the tempo solve, mixed (aplmix) with 40 minutes over both sides'
        expected seconds a possession (x APLK, its gap to the raw count with overtimes, 2015-26)"""
        p, w = self.tau2 + self.T2[self.i(h)] + self.T2[self.i(a)], self.P.get('aplmix', 0.0)
        if not w:
            return p
        H, A = self.i(h), self.i(a)
        L = 2 * self.ac + self.ao[H] + self.ad[A] + self.ao[A] + self.ad[H]
        return (1 - w) * p + w * APLK * 2400 / L

    def game(self, h, a):
        H, A = self.i(h), self.i(a)
        P = self.poss(h, a)
        eh, ea = self.mu + self.O[H] - self.D[A], self.mu + self.O[A] - self.D[H]
        return (eh - ea) * P / 100, (eh + ea) * self.tposs(h, a) / 100, P


class Walk:
    """every season in order: ratings, Elo, market ratings; feats() before a date's games, then they're added"""

    def new_gap(self):
        return MarketGap() if self.gapf else defaultdict(float)

    def __init__(self, P, tprior, btname, coefs=None, gapf=None):
        self.P, self.tprior, self.btname = P, tprior, btname
        self.elo = defaultdict(lambda: 1500.0)
        self.mkt, self.tm = defaultdict(float), defaultdict(float)
        self.gapf = GAPF if gapf is None else gapf                # margin's market gap: the filter, else DIS_K steps
        self.md, self.td, self.p0 = self.new_gap(), defaultdict(float), {}      # market disagreement
        self.rmd, self.rp0, self.rc0 = defaultdict(float), {}, None      # the ranking's own (rank_fit; live: fit file rank.coef0)
        self.c0 = self.tc0 = None                 # the other inputs' weights (live: fit file coef0 / tcoef0)
        self.tm0 = {}                   # last season's final market total gaps ('tpri')
        self.tlg = 140.0
        self.final = {}                 # season -> team -> {O, D, T, net}
        self.xfinal = {}                # season -> the pooled non-D-I rating X at season end {O, D, T} ('xcar')
        self.pcoef = coefs or {}        # season -> prior coefficients
        self.prior_rows = []            # (season, team, features, target) for the prior regression
        self.nofeat = []                # (season, final net) of teams with no roster rows
        self.conf = {}                  # season -> team -> conference (conferences())
        # luck-stripped efficiency (team model idea 6): each side's made threes over expected (its 3P% to date, shrunk
        # to the league's with lk3 attempts) and free throws over its FT% to date (lkft), times 1 - lw3 / 1 - lwft,
        # come off its score before the result enters the efficiency solve. 1 = raw points
        self.shot = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
        self.lgs = [0.34, 1.0, 0.71, 1.0]
        self.bshoot = {}                # season -> Barttorvik (team, date) -> [3PM, 3PA, FTM, FTA, points]
        self.ftl = (0.0, 0.0)           # the last game's free throws over expected, (home, away) (ldft)
        self.att = defaultdict(list)    # team -> this season's home crowds, log(attendance / 1000 + 1) ('hatt')
        self.attm = {}                  # season -> team -> its mean

    def prior_feats(self, s, t, last):
        bt = self.btname.get(t)
        f = (self.tprior.get(str(s)) or self.tprior.get(s) or {}).get(bt) or {}
        L = last.get(t)
        ln = L['net'] if L else -8.0
        out = {'one': 1.0, 'last': ln, 'lastret': ln * f.get('retmin', 0.0), 'nohist': 0.0 if (s - 1) in self.final else 1.0,
               'ptrdn': f.get('trdn', 0.0) if int(s) >= 2021 else 0.0}
        if 'clast' in PRIOR_F:
            out['clast'] = self.conf_last(s, t, last)
        for k in PRIOR_F:
            if k not in out:
                out[k] = f.get(k, 0.0)
        return out

    def conf_last(self, s, t, last):
        """the mean final rating last season of the team's conference-mates this season (the team left out), minus last
        season's D-I mean; 0 for a team with no conference"""
        cf = self.conf.get(s) or {}
        c = cf.get(t)
        if c is None:
            return 0.0
        v = [last[u]['net'] for u, k in cf.items() if k == c and u != t and u in last]
        allv = [r['net'] for u, r in last.items() if u in cf]
        return float(np.mean(v) - np.mean(allv)) if len(v) >= 3 and allv else 0.0

    def prior_coef(self, s):
        if s in self.pcoef:
            return self.pcoef[s]
        R = [r for r in self.prior_rows if r[0] < s]
        if len({r[0] for r in R}) < 1:
            c = {k: 0.0 for k in PRIOR_F}; c['last'] = 0.6; c['one'] = -1.0
        else:
            Xp = np.array([[r[2][k] for k in PRIOR_F] for r in R]); y = np.array([r[3] for r in R])
            A = Xp.T @ Xp + np.diag([0.0] + [5.0] * (len(PRIOR_F) - 1))
            c = dict(zip(PRIOR_F, np.linalg.solve(A, Xp.T @ y)))
        self.pcoef[s] = c
        return c

    def season_prior(self, s, teams):
        last = self.final.get(s - 1, {})
        c = self.prior_coef(s)
        out, feats = {}, {}
        keep = self.P['split']
        tp = self.tprior.get(str(s)) or self.tprior.get(s) or {}
        # a team with no roster rows (a non-D-I school with a few D-I games) takes the mean final of those before it:
        # the roster terms at zero read as an average D-I roster
        nf = [n for (ss, n) in self.nofeat if ss < s]
        nfm = sum(nf) / len(nf) if nf and NOFEAT else None
        for t in teams:
            f = self.prior_feats(s, t, last); feats[t] = f
            pn = sum(c[k] * f[k] for k in PRIOR_F)
            if tp and self.btname.get(t) not in tp:
                feats.pop(t)
                if nfm is not None:
                    pn = nfm
            L = last.get(t)
            if L:
                d = pn - keep * (L['O'] + L['D'])
                out[t] = {'O': keep * L['O'] + d / 2, 'D': keep * L['D'] + d / 2, 'T': L['T'] * self.P['tcarry'], 'net': pn,
                          'ao': L.get('ao', 0.0), 'ad': L.get('ad', 0.0)}
            else:
                out[t] = {'O': pn / 2, 'D': pn / 2, 'T': 0.0, 'net': pn}
        # the pooled non-D-I opponent X starts from last season's final X instead of a flat -10 / -10 (xcar: share of
        # its gap to -10 carried). Flat, every opener's non-D-I games ran ~12 pts under the result (2016-26, days 0-1)
        xl, xc = self.xfinal.get(s - 1), self.P.get('xcar', 0.0)
        if xl and xc:
            out[X] = {'O': -10.0 + xc * (xl['O'] + 10.0), 'D': -10.0 + xc * (xl['D'] + 10.0), 'T': xc * xl['T']}
        lc = self.P.get('lgcar', 0.0)
        if xl and lc and xl.get('tau'):
            out[LG] = {'tau': self.P['tau0'] + lc * (xl['tau'] - self.P['tau0']), 'mu': self.P['mu0'] + lc * (xl['mu'] - self.P['mu0'])}
        return out, feats

    def new_season(self, s):
        P = self.P
        for t in list(self.elo):
            self.elo[t] = 1500 + (self.elo[t] - 1500) * P['ecarry']
        for t in list(self.mkt):
            self.mkt[t] *= P['mrev']
        self.md, self.td, self.p0 = self.new_gap(), defaultdict(float), {}
        self.rmd, self.rp0 = defaultdict(float), {}
        self.tm0 = dict(self.tm)
        for v in self.shot.values():
            v[:] = [x * 0.5 for x in v]
        if self.att:
            self.attm[s - 1] = {t: sum(v) / len(v) for t, v in self.att.items() if v}
        self.att = defaultdict(list)
        for t in list(self.tm):
            self.tm[t] *= P.get('tcar', 0.0)

    def market(self, g):
        L = -g['spread'] if g.get('spread') is not None else None
        h, a = g['home'], g['away']
        if L is not None:
            e = L - (self.mkt[h] - self.mkt[a] + (0 if g['neutral'] else 3.0))
            self.mkt[h] += self.P['mk'] * e; self.mkt[a] -= self.P['mk'] * e
        if g.get('total'):
            e = g['total'] - (self.tlg + self.tm[h] + self.tm[a])
            self.tm[h] += self.P['tk'] * e; self.tm[a] += self.P['tk'] * e; self.tlg += 0.005 * e
        r = self.rp0.get(g.get('id'))
        if r is not None and L is not None:
            e = (L - r) - (self.rmd[h] - self.rmd[a])
            self.rmd[h] += DIS_K * e; self.rmd[a] -= DIS_K * e
        p = self.p0.get(g.get('id'))
        if p:
            if self.gapf and h != X and a != X:
                self.md.add(datetime.strptime(et_date(g['date']), '%Y-%m-%d').toordinal(), h, a, None if L is None else L - p[0],
                            None if g.get('hs') is None else g['hs'] - g['as'] - p[0])
            elif L is not None and not self.gapf:
                e = (L - p[0]) - (self.md[h] - self.md[a])
                self.md[h] += DIS_K * e; self.md[a] -= DIS_K * e
            if g.get('total'):
                e = (g['total'] - p[1]) - (self.td[h] + self.td[a])
                self.td[h] += DIS_K * e; self.td[a] += DIS_K * e

    def luck(self, g, d):
        """(home, away) points of shooting luck to take off each score, and the shooting lines to add after"""
        P = self.P
        w3, wf = 1 - P.get('lw3', 1.0), 1 - P.get('lwft', 1.0)
        self.ftl = (0.0, 0.0)
        if not (w3 or wf or P.get('ldft')):
            return (0.0, 0.0), None
        s = g['season']
        if s not in self.bshoot:
            self.bshoot[s] = bt_shoot(s)
        bs = self.bshoot[s]
        ln = [bs.get((self.btname.get(t), d)) for t in (g['home'], g['away'])]
        if not all(ln):
            return (0.0, 0.0), None
        k3, kf = P.get('lk3', 600.0), P.get('lkft', 300.0)
        out, ft = [], []
        for t, v in zip((g['home'], g['away']), ln):
            st = self.shot[t]
            x3 = (st[0] + k3 * self.lgs[0] / self.lgs[1]) / (st[1] + k3)
            xf = (st[2] + kf * self.lgs[2] / self.lgs[3]) / (st[3] + kf)
            out.append(w3 * 3 * (v[0] - v[1] * x3) + wf * (v[2] - v[3] * xf))
            ft.append(v[2] - v[3] * xf)
        self.ftl = tuple(ft)
        return tuple(out), ln

    def hatt(self, g):
        """home x the home side's trailing crowd (log scale) minus ATT_MID; 0 at a neutral site"""
        if g['neutral']:
            return 0.0
        v = self.att.get(g['home']) or []
        pm = self.attm.get(g['season'] - 1, {}).get(g['home'])
        den = len(v) + (ATT_K if pm is not None else 0)
        return (sum(v) + (ATT_K * pm if pm is not None else 0.0)) / den - ATT_MID if den else 0.0

    def add_att(self, g):
        a = g.get('att')
        if not g['neutral'] and a is not None and (a > 0 or g['season'] in EMPTY):
            self.att[g['home']].append(math.log1p(a / 1000))

    def add_shot(self, g, ln):
        a = 0.5 ** (1 / self.P.get('lshl', 30.0))
        for t, v in zip((g['home'], g['away']), ln):
            st = self.shot[t]
            st[:] = [st[0] * a + v[0], st[1] * a + v[1], st[2] * a + v[2], st[3] * a + v[3]]
            if v[1] and v[3]:
                self.lgs[0] = self.lgs[0] * 0.999 + v[0] / v[1]; self.lgs[1] = self.lgs[1] * 0.999 + 1
                self.lgs[2] = self.lgs[2] * 0.999 + v[2] / v[3]; self.lgs[3] = self.lgs[3] * 0.999 + 1

    def elo_update(self, g, shift=0.0):
        """shift: the home side's expected margin moved by who sat that night (points; 25 Elo a point)"""
        h, a = g['home'], g['away']
        hfa = 0 if g['neutral'] else self.P['ehfa']
        d = self.elo[h] - self.elo[a] + hfa + 25 * shift
        exp = 1 / (1 + 10 ** (-d / 400))
        m = g['hs'] - g['as']
        res = 1.0 if m > 0 else 0.0
        mult = math.log(abs(m) + 1) * 2.2 / ((d if m > 0 else -d) * 0.001 + 2.2)
        k = self.P['K'] * mult * (res - exp)
        self.elo[h] += k; self.elo[a] -= k


def conferences(games, d1):
    """team -> conference for one season: the groups that the season's conference games join (ESPN flags each one), 4
    teams or more; independents and the rest are left out"""
    par = {t: t for t in d1}

    def f(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for g in games:
        if g.get('conf') and g['home'] in par and g['away'] in par:
            par[f(g['home'])] = f(g['away'])
    n = defaultdict(int)
    for t in d1:
        n[f(t)] += 1
    return {t: f(t) for t in d1 if n[f(t)] >= 4}


def realized(av):
    """(team, date) -> value of the rotation players who sat THAT game (avail's key for a game holds who sat the one
    before it, so each game takes the next game's value; the season's last takes 'next')"""
    by = defaultdict(list)
    for (t, d), v in av.items():
        if d != 'next':
            by[t].append(d)
    out = {}
    for t, ds in by.items():
        ds.sort()
        for i, d in enumerate(ds):
            out[(t, d)] = av.get((t, ds[i + 1]) if i + 1 < len(ds) else (t, 'next'), 0.0)
    return out


def season_walk(W, s, games, d1, av, collect, live_prior=None, upto=None):
    """walk one season's games (sorted by date). collect(g, x, tx, R) is called for every game before its date is
    added. Returns the Ratings at the end."""
    P = W.P
    W.new_season(s)
    teams = sorted(d1)
    W.conf[s] = conferences(games, d1)
    if live_prior is not None:
        pri, pfeats = live_prior
    else:
        pri, pfeats = W.season_prior(s, teams)
    R = Ratings(teams, pri, P, W.conf.get(s))
    btn = W.btname
    av = av or {}
    by_day = defaultdict(list)
    for g in games:
        by_day[et_date(g['date'])].append(g)
    day0 = datetime(s - 1, 11, 1)
    lastday = {}                      # team -> ordinal of its last game
    resid = defaultdict(list)         # team -> recent (margin - eff expectation), own side
    lk, lke = P.get('lk', 0.0), P.get('lke', 0.0)  # lineup-adjusted ratings: share of who sat taken off results
    rz = realized(av) if (lk or lke) else {}
    for d in sorted(by_day):
        if upto and d > upto:
            break
        day = (datetime.strptime(d, '%Y-%m-%d') - day0).days
        R.solve(day)
        for g in by_day[d]:
            h, a = g['home'], g['away']
            m, tot, poss = R.game(h, a)
            home = 0.0 if g['neutral'] else 1.0
            ph, pa = pri.get(h, {}).get('net', -8.0), pri.get(a, {}).get('net', -8.0)
            ng = min(R.ng[h], R.ng[a])
            rest = lambda t: max(1, min(7, day - lastday[t])) if t in lastday else 7
            ih = av.get((btn.get(h), d), av.get((btn.get(h), 'next'), 0.0) if g.get('hs') is None else 0.0)
            ia = av.get((btn.get(a), d), av.get((btn.get(a), 'next'), 0.0) if g.get('hs') is None else 0.0)
            fr = lambda t: sum(resid[t][-5:]) / max(1, len(resid[t][-5:]))
            post = 1.0 if (g.get('stype') == 3 or 'tournament' in (g.get('note') or '').lower() or 'championship' in (g.get('note') or '').lower()) else 0.0
            x = {'eff': m, 'elo': (W.elo[h] - W.elo[a]) / 25, 'mkt': W.mkt[h] - W.mkt[a], 'home': home,
                 'inj': (ia - ih) * poss / 100, 'rest': rest(h) - rest(a), 'confh': home * (1.0 if g.get('conf') else 0.0),
                 'alt': home * (1.0 if h in ALT else 0.0), 'early': (ph - pa) * poss / 100 * max(0.0, 1 - ng / 10),
                 'tourn': post * m, 'form': fr(h) - fr(a), 'mkteff': (W.mkt[h] - W.mkt[a]) * max(0.0, 1 - ng / 10)}
            x['bpi'] = bpi_x(g, x)
            x['gc'] = GC['gc'].get(str(g.get('id', '')), 0.0)
            x['gm'] = GC['gm'].get(str(g.get('id', '')), 0.0)
            x['hatt'] = W.hatt(g)
            pk = lambda t: PINJ.get((btn.get(t), d), PINJ.get((btn.get(t), 'next'), 0.0) if g.get('hs') is None else 0.0)
            x['pinj'] = (pk(a) - pk(h)) * poss / 100
            tm = W.tlg + W.tm[h] + W.tm[a]
            tph = P.get('tphl', 80.0)
            tx = {'efft': tot, 'tmkt': tm, 'one': 1.0, 'early': (tot - tm) * max(0.0, 1 - ng / 10),
                  # last season's closing totals, team by team, fading as each team plays
                  'tpri': sum(W.tm0.get(t, 0.0) * tph / (tph + R.ng[t]) for t in (h, a)),
                  # tempo clash (Nov 3 2026, scripts/cbb_tclash_research.py): the product of the two sides' tempo
                  # deviations (total's tempo solve) and of their market total ratings
                  'tclash': R.T2[R.i(h)] * R.T2[R.i(a)], 'mclash': W.tm[h] * W.tm[a] / 10}
            # market disagreement: live from the walk's own state; the history walk leaves 0 and matrices() fills it
            x['mdis'] = W.md[h] - W.md[a]; tx['tdis'] = W.td[h] + W.td[a]
            if W.c0 and W.tc0:
                W.p0[g['id']] = (sum(v * x[f] for f, v in W.c0.items()), sum(v * tx[f] for f, v in W.tc0.items()))
            if W.rc0:
                W.rp0[g['id']] = sum(v * x[f] for f, v in W.rc0.items())
            collect(g, x, tx, R)
        for g in by_day[d]:
            W.market(g)
            if g.get('hs') is None:
                continue
            m, _, _ = R.game(g['home'], g['away'])
            hc = (R.h * 2) * R.poss(g['home'], g['away']) / 100 if not g['neutral'] else 0.0
            r = (g['hs'] - g['as']) - (m + hc)
            resid[g['home']].append(r); resid[g['away']].append(-r)
            vh, va = rz.get((btn.get(g['home']), d), 0.0), rz.get((btn.get(g['away']), d), 0.0)
            pp = R.poss(g['home'], g['away']) / 100
            W.elo_update(g, lke * (va - vh) * pp)
            lu, ln = W.luck(g, d)
            R.add(g, day, (lk * vh, lk * va), lu, W.ftl)
            W.add_att(g)
            if ln:
                W.add_shot(g, ln)
            lastday[g['home']] = lastday[g['away']] = day
    if not upto:
        R.solve((datetime(s, 4, 10) - day0).days)
        W.final[s] = {t: {'O': float(R.O[R.ix[t]]), 'D': float(R.D[R.ix[t]]), 'T': float(R.T[R.ix[t]]),
                          'net': float(R.O[R.ix[t]] + R.D[R.ix[t]]), 'ao': float(R.ao[R.ix[t]]), 'ad': float(R.ad[R.ix[t]])} for t in teams}
        W.xfinal[s] = {'O': float(R.O[R.ix[X]]), 'D': float(R.D[R.ix[X]]), 'T': float(R.T[R.ix[X]]), 'tau': float(R.tau), 'mu': float(R.mu)}
        for t in teams:
            if t in pfeats and R.ng[t] >= 15:
                W.prior_rows.append((s, t, pfeats[t], W.final[s][t]['net']))
            elif t not in pfeats and R.ng[t] >= 3:
                W.nofeat.append((s, W.final[s][t]['net']))
    return R, pri, pfeats


# tcar: share of each team's market total rating (its gap to the league's closing totals) carried into the next season,
# where it used to start at 0 (scripts/cbb_market_prior.py, Oct 21 2026): totals 2016-20 MAE -0.0135 (t -3.4), 2021-26
# -0.0149 (t -3.9) at .75; .5 -0.012 / -0.014, 1.0 -0.012 / -0.011. Last season's totals as their own fading input
# (tpri) fail 2016-20 (t +1 to +1.8) though they help 2021-26
# cv (team model idea 5, scripts/conf_hier_research.py, Oct 23 2026): hierarchical conference ratings, each team's
# offense and defense its conference's effect plus its own deviation, the conference effect with cv x a team's prior
# variance (Ratings). On the shipped model, every D-I game: 2016-20 MAE -0.0053 (t -3.2), 2021-26 -0.0106 (t -3.1),
# non-conference games 2021-26 -0.024 (t -3.0); lined games -0.0049 / -0.0005. Larger cv gains more on all games (cv 1:
# 2021-26 -0.062) but loses on lined ones (+0.017), so .1. Last season's conference-mates as a prior term (clast) fails
# held out (t +2.9)
# lw3 (team model idea 6, scripts/luck_research.py cbb, Oct 23 2026): luck-stripped efficiency, half of each side's
# threes made over expected (its 3P% to date, shrunk to the league's with 600 attempts) off its score before the result
# enters the efficiency solve (shooting from Barttorvik's game lines). Picked on 2016-20 from .75/.5/.25/0: margin MAE
# -0.039 (t -5.2), 2021-26 -0.071 (t -9.7); totals -0.012 (t -1.9), 2021-26 -0.019 (t -3.9). All threes at expected
# (0) is worse on 2016-20 (t +0.8); free throws at the team's FT% (lwft .5) -0.004 (t -1.6) on margin, hurts totals
# ldft, aplmix, hatt (Oct 29 2026, edge sweep, scripts/cbb_edge_research.py, data/cbb_edge_research.json; on top of
# thl). Judged against the close: result minus closing line on the change in the walk-forward prediction, clustered by
# day, 2016-20 and 2021-26 apart, then the held-out squared error of the close moved by the 2016-20 fit (BH over 31 tests)
#   ldft .5   the defense ratings take half of each opponent's free throws over the shooter's FT% to date off (a defense
#             has no say over them; a shooter's FT% persists, so the offense keeps raw points): margin vs close t 2.6 /
#             5.1, SE t -3.4, MAE -.0029 (t -2.7) / -.0030 (t -3.2); totals t 2.1 / 3.9, SE t -2.8. Both sides (lwft)
#             gain less on the margin and hurt totals; ldft 1 passes too, smaller on totals
#   aplmix .5 (aplo 1, apld 4)  the total's possessions half from an asymmetric tempo in seconds a possession
#             (offense + opposing defense, possession time from play-by-play): totals vs close t 3.5 / 4.8, SE t -2.5,
#             MAE -.058 (t -7.2) / -.038 (t -4.3); alone (no mix) t 2.6 / 3.8. The symmetric version in seconds
#             (aplo = apld 2) fails the close; on the margin it hurts, so the margin keeps the tempo solve
#   hatt      margin vs close t 3.7 / 3.1, SE t -2.4, MAE -.0125 (t -2.9) / -.0044 (t -2.3)
# all three: margin vs close t 4.4 / 5.2 (SE t -4.1), MAE -.016 / -.008; totals t 3.9 / 5.7 (SE t -3.1), MAE -.058 /
# -.041. A new head coach's own tempo as the tempo prior fails (4 variants: movers' old-school tempo at full or half
# weight, other new coaches' carried tempo halved; none beats the close)
# xcar (Nov 4 2026, ARK/game-model sweep): every non-D-I opponent shares one rating X, which started each season at a
# flat -10 / -10, so on the opening days the D-I side's margin ran 12.1 pts under the result (2016-26, every season
# +6.7 to +16.4) and those blowouts inflated the D-I sides' own ratings. X now starts from last season's final X.
# Walk-forward, shipped inputs: non-D-I games MAE -0.50 (t -2.06) 2016-20 / -0.40 (t -2.22) 2021-26; D-I games -0.031
# (t -2.43) / -0.038 (t -3.12); lined D-I -0.0078 (t -4.9) / -0.0065 (t -2.8); first 14 days -0.16 / -0.17. Half carry
# (.5) gains less on 2016-20; X's prior precision (xprec 4, 30) flat
APLK = 1.0107
# data/cbb_games_fit.json runs lam 8 (tune() kept 4): re-picking the settings each season on the seasons before it beat
# the fixed ones held out 2021-26 (scripts/wf_retune.py, Nov 23 2026: -.00065 log loss, t by month -2.52, 27/36; lam 8 every season).
# The refit at lam 8 then dropped 'home': with mdis built from the other columns it is collinear, and lam 8 without it
# scores the same held out (log loss -.00065, t -2.52, 27/36, slope .997; margin MAE 9.527 vs 9.490 shipped, all D-I games)
DEFAULT = {'xcar': 1.0, 'ldft': 0.5, 'aplmix': 0.5, 'aplo': 1.0, 'apld': 4.0, 'thl': 20.0, 'lw3': 0.5, 'cv': 0.1, 'hl': 45.0, 'lam': 4.0, 'mu0': 103.0, 'h0': 1.4, 'tau0': 68.0, 'split': 0.5, 'tcarry': 1.0, 'ecarry': 0.6,
           'mrev': 0.0, 'mk': 0.15, 'tk': 0.5, 'K': 25.0, 'ehfa': 80.0, 'tlam': 2.0, 'tcar': 0.75}


def run_walk(P, games, tprior, btname, d1s, av_by_season, seasons=None):
    """the full history walk: rows of (game, x, tx) for every game with a result"""
    W = Walk(P, tprior, btname)
    by_s = defaultdict(list)
    for g in games:
        by_s[g['season']].append(g)
    out = []
    for s in sorted(by_s):
        if seasons and s not in seasons:
            continue
        gs = sorted(by_s[s], key=lambda g: (g['date'], g['id']))
        season_walk(W, s, gs, d1s[s], av_by_season.get(s), lambda g, x, tx, R: out.append((g, x, tx)) if g.get('hs') is not None else None)
    return W, out


# ---------------------------------------------------------------- fit
def load_all():
    import public_ratings
    BPI.update(public_ratings.bpi_load())
    games = load_hist()
    import control_ratings
    for k, v in control_ratings.cbb_feat_hist(games).items():
        GC[k].update(v)
    btname = bt_map(games)
    by = defaultdict(list)
    for g in games:
        by[g['season']].append(g)
    d1s = {s: d1_set(v) for s, v in by.items()}
    if not os.path.exists(TPRIOR):
        tp = team_prior_hist()
        with open(TPRIOR, 'w') as f:
            json.dump(tp, f, separators=(',', ':'))
    tprior = json.load(open(TPRIOR))
    avc = os.path.join(CACHE, f'avail_b{int(BENCH)}.json.gz')
    if os.path.exists(avc):
        avs = {int(s): {tuple(k.split('|')): v for k, v in d.items()} for s, d in json.load(gzip.open(avc)).items()}
    else:
        avs = {}
        for s in sorted(by):
            avs[s] = avail(bt_logs(s))
            print('avail', s, len(avs[s]), flush=True)
        os.makedirs(CACHE, exist_ok=True)
        with gzip.open(avc, 'wt') as f:
            json.dump({s: {'|'.join(k): v for k, v in d.items()} for s, d in avs.items()}, f)
    pc = os.path.join(CACHE, f'pinj_b{int(BENCH)}' + ('_abs' if ABSENT else '') + '.json.gz')
    if os.path.exists(pc):
        PINJ.update({tuple(k.split('|')): v for k, v in json.load(gzip.open(pc)).items()})
    else:
        ab = {}
        if ABSENT:
            # the season after the last finished one comes from the frozen live rosters, not the season in progress
            lines = {s: {pid: t for t, gl in bt_logs(s).items() for _, d in gl for pid in d} for s in range(min(by) - 1, max(by) + 1)}
            lines = {s: v for s, v in lines.items() if v}
            for s, A in absent_players(lines, season_after_logs(max(lines))).items():
                for pid, t in A.items():
                    ab.setdefault(s, {}).setdefault(t, set()).add(pid)
        for s in sorted(by):
            PINJ.update(pre_out(bt_logs(s), bt_logs(s - 1), absent=ab.get(s)))
        with gzip.open(pc, 'wt') as f:
            json.dump({'|'.join(k): v for k, v in PINJ.items()}, f)
    return games, btname, d1s, tprior, avs


def matrices(rows, feats, tfeats=TFEATS, cuts=None, states=None, gapf=None):
    """'mdis' in feats / 'tdis' in tfeats: the market-disagreement column is built here from the other columns'
    walk-forward prediction (dis_col), so every reader of the history walk gets the same input"""
    D = [(g, x, tx) for g, x, tx in rows if g['season'] >= FIRST + 1]
    Xm = np.array([[x[f] for f in feats] for _, x, _ in D]); y = np.array([g['hs'] - g['as'] for g, _, _ in D], float)
    TX = np.array([[tx[f] for f in tfeats] for _, _, tx in D]); ty = np.array([g['hs'] + g['as'] for g, _, _ in D], float)
    S = np.array([g['season'] for g, _, _ in D])
    line = np.array([-g['spread'] if g.get('spread') is not None else np.nan for g, _, _ in D])
    tline = np.array([g['total'] if g.get('total') else np.nan for g, _, _ in D])
    d1 = np.array([g['home'] != X and g['away'] != X and 'hb' in g for g, _, _ in D])
    if 'mdis' in feats:
        j = list(feats).index('mdis'); o = [i for i in range(len(feats)) if i != j]
        Xm[:, j] = dis_col(D, Xm[:, o], y, S, d1, line, -1, cuts=cuts, states=states, gapf=gapf)
    if 'tdis' in tfeats:
        j = list(tfeats).index('tdis'); o = [i for i in range(len(tfeats)) if i != j]
        TX[:, j] = dis_col(D, TX[:, o], ty, S, d1, tline, +1)
    return D, Xm, y, TX, ty, S, line, tline, d1


def dis_col(D, X0, y, S, d1, line, sign, k=None, cuts=None, states=None, gapf=None):
    """the market-disagreement input for every history game (DIS_K): the other inputs X0 give each game's margin
    walk-forward (the first season, with none before it, from its own fit: training rows only), and each team's
    running gap to the close is read before its day's lines are added. sign -1: margin (home minus away), +1: total.
    cuts {season: [cut dates]} with states {}: states gets {(season, cut date): {team: d}}, each team's gap the morning
    of the cut (before that day's games), as the live walk's W.md reads it"""
    k = DIS_K if k is None else k
    gapf = False if sign > 0 else GAPF if gapf is None else gapf
    p0 = walk_pred(X0, y, S, d1, first=int(S.min()) + 1)
    nn = np.isnan(p0)
    if nn.any():
        tr = nn & d1
        p0[nn] = X0[nn] @ np.linalg.lstsq(X0[tr], y[tr], rcond=None)[0]
    out = np.zeros(len(D))
    by = defaultdict(lambda: defaultdict(list))
    for i, (g, _, _) in enumerate(D):
        by[g['season']][et_date(g['date'])].append(i)
    cuts = cuts or {}
    for s in sorted(by):
        d = MarketGap(**(gapf if isinstance(gapf, dict) else {})) if gapf else defaultdict(float)
        snap = lambda: {t: d[t] for t in (d.ix if gapf else d)}
        pend = sorted(cuts.get(s, ()))
        for day in sorted(by[s]):
            while pend and day >= pend[0]:
                states[(s, pend.pop(0))] = snap()
            for i in by[s][day]:
                out[i] = d[D[i][0]['home']] + sign * d[D[i][0]['away']]
            for i in by[s][day]:
                h, a = D[i][0]['home'], D[i][0]['away']
                if gapf:
                    if h != X and a != X:
                        d.add(datetime.strptime(day, '%Y-%m-%d').toordinal(), h, a, None if line[i] != line[i] else line[i] - p0[i], y[i] - p0[i])
                    continue
                if line[i] != line[i]:
                    continue
                e = (line[i] - p0[i]) - (d[h] + sign * d[a])
                d[h] += k * e; d[a] += sign * k * e
        for c in pend:
            states[(s, c)] = snap()
    return out


def rank_fit(rows, feats):
    """the ARK Ranking's own weights: a team's rating has no opponent, so it has no ESPN forecast, and its weights are fit
    with that input out and the market gap read against the margin the rest gives (Noah's call, Dec 23 2026: held out win
    log loss t -5.05, error t -1.13; scripts/research/college_rank_dec23, retest cbb_rank_own_weights) -> {coef, coef0}"""
    f = [k for k in feats if k not in ('bpi', 'mdis')] + ['mdis']
    D, X_, y, _, _, S, *_, d1 = matrices(rows, f)
    tr = d1 & (S > FIRST)
    fit = lambda n: {k: round(float(v), 4) for k, v in zip(f, np.linalg.lstsq(X_[tr][:, :n], y[tr], rcond=None)[0])}
    return {'coef': fit(len(f)), 'coef0': fit(len(f) - 1)}


def walk_pred(Xm, y, S, d1, first=SCORE0, ridge=0.0):
    """each season from the seasons before it (D-I games only in training)"""
    pred = np.full(len(y), np.nan)
    for s in range(first, LAST + 1):
        tr, te = (S < s) & d1, S == s
        if not te.any():
            continue
        A = Xm[tr].T @ Xm[tr] + ridge * np.eye(Xm.shape[1])
        pred[te] = Xm[te] @ np.linalg.solve(A, Xm[tr].T @ y[tr])
    return pred


def paired_t(a, b):
    d = a - b
    return float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if len(d) > 2 else 0.0


def ml_prob(mlh, mla):
    """no-vig home win chance from both moneylines"""
    imp = lambda o: 100 / (o + 100) if o > 0 else -o / (-o + 100)
    a, b = imp(mlh), imp(mla)
    return a / (a + b)


def fit():
    t0 = time.time()
    games, btname, d1s, tprior, avs = load_all()
    print('loaded', len(games), f'{time.time() - t0:.0f}s', flush=True)
    global _BPI_COVER
    _BPI_COVER = bpi_cover(games)
    if os.environ.get('CBB_NO_BPI') and 'bpi' in CANDS:
        CANDS.remove('bpi')
    if _BPI_COVER < BPI_MIN_COVER and not os.environ.get('CBB_NO_BPI'):
        sys.exit(f'cbb fit: only {_BPI_COVER:.0%} of games carry an ESPN forecast (the cache, scripts/.cache/cbb/bpi, is missing or thin). '
                 'A fit on the stand-in does not hold for the forecasts served live: unpack the cache '
                 '(python3 scripts/public_ratings.py --cbb-bpi rebuilds it), or set CBB_NO_BPI=1 to fit with the forecast out')

    def score(P, feats):
        W, rows = run_walk(P, games, tprior, btname, d1s, avs)
        D, Xm, y, TX, ty, S, line, tline, d1 = matrices(rows, feats)
        pred = walk_pred(Xm, y, S, d1)
        k = (S >= SCORE0) & (S <= TUNE_END) & d1 & ~np.isnan(pred)
        return float(np.mean(np.abs(pred[k] - y[k]))), W, rows

    # 1. rating memory, tuned on 2016-20 margin error with the base inputs, one knob at a time from the defaults
    #    (coordinate search, two passes); 2021-26 is never looked at here
    P = dict(DEFAULT)
    if '--keep-params' in sys.argv and os.path.exists(FIT):
        # reuse the last tuning (the grid is the slow part); everything after it reruns
        P = json.load(open(FIT))['params']
        P.setdefault('cv', DEFAULT['cv'])
        P.setdefault('lw3', DEFAULT['lw3'])
        P.setdefault('xcar', DEFAULT['xcar'])
        for k in ('thl', 'ldft', 'aplmix', 'aplo', 'apld'):
            P.setdefault(k, DEFAULT[k])
        log = json.load(open(FIT))['grid']
        W, rows = run_walk(P, games, tprior, btname, d1s, avs)
        return after_tune(P, W, rows, log)
    grid = {'hl': [0.0, 30.0, 45.0, 70.0], 'lam': [2.0, 4.0, 8.0], 'K': [15.0, 25.0, 40.0], 'ecarry': [0.4, 0.6, 0.8],
            'mk': [0.08, 0.15, 0.25], 'mrev': [0.0, 0.3], 'split': [0.3, 0.5, 0.7]}
    log = []
    best, _, _ = score(P, BASE)
    log.append([round(best, 4), dict(P)]); print('base', round(best, 4), flush=True)
    for rnd in range(2):
        changed = False
        for k, vals in grid.items():
            for v in vals:
                if v == P[k]:
                    continue
                Q = dict(P, **{k: v})
                e, _, _ = score(Q, BASE)
                log.append([round(e, 4), {k: v}]); print(rnd, k, v, round(e, 4), flush=True)
                if e < best - 1e-4:
                    best, P, changed = e, Q, True
        if not changed:
            break
    print('tuned', P, round(best, 4), f'{time.time() - t0:.0f}s', flush=True)
    # 1b. the tempo and market-total knobs (TKNOBS), the same search on 2016-20 total error with the total inputs
    def tscore(Q):
        W, rows = run_walk(Q, games, tprior, btname, d1s, avs)
        D, Xm, y, TX, ty, S, line, tline, d1 = matrices(rows, BASE)
        tp = walk_pred(TX, ty, S, d1)
        k = (S >= SCORE0) & (S <= TUNE_END) & d1 & ~np.isnan(tp) & ~np.isnan(tline)
        return float(np.mean(np.abs(tp[k] - ty[k])))
    tbest = tscore(P)
    for rnd in range(2):
        changed = False
        for k, vals in TKNOBS.items():
            for v in vals:
                if v == P[k]:
                    continue
                Q = dict(P, **{k: v})
                e = tscore(Q)
                log.append([round(e, 4), {k: v}, 'total']); print('total', rnd, k, v, round(e, 4), flush=True)
                if e < tbest - 1e-4:
                    tbest, P, changed = e, Q, True
        if not changed:
            break
    W, rows = run_walk(P, games, tprior, btname, d1s, avs)
    return after_tune(P, W, rows, log)


def after_tune(P, W, rows, log):
    D, Xa, y, TX, ty, S, line, tline, d1 = matrices(rows, BASE + CANDS)
    col = {f: i for i, f in enumerate(BASE + CANDS)}
    tune = (S >= SCORE0) & (S <= TUNE_END) & d1
    held = (S > TUNE_END) & d1

    def pr(feats):
        return walk_pred(Xa[:, [col[f] for f in feats]], y, S, d1)

    # 2. candidates: forward selection on 2016-20 absolute error, a candidate kept only at paired t <= -1.5;
    #    2021-26 reported for each, never used to choose. CBB_FEATS=a,b,... fixes the inputs instead (Oct 23 2026: the
    #    shipped set plus gc, see the note at GC; greedy reselection let gm push out bpi, worse on lined games)
    feats = list(BASE)
    base = pr(feats)
    cand_log = []
    if os.environ.get('CBB_FEATS'):
        feats = os.environ['CBB_FEATS'].split(',')
        base = pr(feats)
    while not os.environ.get('CBB_FEATS'):
        tries = []
        for c in CANDS:
            if c in feats:
                continue
            p = pr(feats + [c])
            e0, e1 = np.abs(base - y), np.abs(p - y)
            tries.append((paired_t(e1[tune], e0[tune]), c, p,
                          {'cand': c, 'with': feats + [c], 'tuneMae': round(float(e1[tune].mean()), 4), 'baseMae': round(float(e0[tune].mean()), 4),
                           't': round(paired_t(e1[tune], e0[tune]), 2), 'heldMae': round(float(e1[held].mean()), 4),
                           'heldBase': round(float(e0[held].mean()), 4), 'heldT': round(paired_t(e1[held], e0[held]), 2)}))
        if not tries:
            break
        tries.sort(key=lambda z: z[0])
        cand_log.extend(z[3] for z in tries)
        for z in tries:
            print('cand', z[3], flush=True)
        if tries[0][0] > -1.5:
            break
        feats.append(tries[0][1]); base = tries[0][2]
        print('kept', tries[0][1], flush=True)
    # each core input taken out, same test: one whose removal cuts 2016-20 error at t <= -1.5 is dropped (worst first,
    # then the rest re-tested), so the core earns its place the way a candidate does
    drop_log = []
    while True:
        tries = []
        for f in BASE:
            if f not in feats or f == 'eff':
                continue
            p = pr([z for z in feats if z != f])
            e0, e1 = np.abs(base - y), np.abs(p - y)
            tries.append((paired_t(e1[tune], e0[tune]), f, p, {'drop': f, 'without': [z for z in feats if z != f], 't': round(paired_t(e1[tune], e0[tune]), 2),
                                                               'heldT': round(paired_t(e1[held], e0[held]), 2)}))
        tries.sort(key=lambda z: z[0])
        drop_log.extend(z[3] for z in tries)
        if not tries or tries[0][0] > -1.5:
            break
        feats.remove(tries[0][1]); base = tries[0][2]
        print('dropped', tries[0][1], flush=True)
    pred = base
    return P, W, rows, log, feats, pred, cand_log, drop_log, (D, Xa, y, TX, ty, S, line, tline, d1, col)


def report():
    P, W, rows, log, feats, pred, cand_log, drop_log, M = fit()
    D, Xa, y, TX, ty, S, line, tline, d1, col = M
    Xm = Xa[:, [col[f] for f in feats]]
    tpred = walk_pred(TX, ty, S, d1)
    # the market-disagreement inputs go in after the selection: each is built from the selected inputs' own
    # walk-forward prediction (DIS_K, dis_col)
    pred0, tpred0, feats0, tfeats = pred, tpred, list(feats), TFEATS + ['tdis']
    Xm = np.column_stack([Xm, dis_col(D, Xm, y, S, d1, line, -1)]); feats = feats + ['mdis']
    TX = np.column_stack([TX, dis_col(D, TX, ty, S, d1, tline, +1)])
    pred, tpred = walk_pred(Xm, y, S, d1), walk_pred(TX, ty, S, d1)
    ok = ~np.isnan(pred) & d1
    tune = ok & (S <= TUNE_END); held = ok & (S > TUNE_END)
    mlh = np.array([g.get('mlh') or np.nan for g, _, _ in D]); mla = np.array([g.get('mla') or np.nan for g, _, _ in D])
    pm = np.array([ml_prob(a, b) if a == a and b == b else np.nan for a, b in zip(mlh, mla)])
    win = (y > 0).astype(float)

    # win probability: sd of a normal around the margin, by maximum likelihood on 2016-20 (and checked on 2021-26)
    def ll(p, k):
        p = np.clip(p, 1e-4, 1 - 1e-4)
        return float(-np.mean(win[k] * np.log(p[k]) + (1 - win[k]) * np.log(1 - p[k])))
    Phi = np.vectorize(phi)
    k = tune & (y != 0)
    sds = np.arange(9.0, 14.01, 0.1)
    sd0 = float(sds[np.argmin([ll(Phi(pred / s), k) for s in sds])])
    # walk-forward and weighted to recent seasons (half-life 2), as the NBA's: the noise around the model has grown,
    # and one sd fit on 2016-20 (11.3) left 2021-26 chances too sure. Each season priced with the sd fit on the seasons
    # before it (2016, the first, with the 2016-20 fit); live, the same fit through the last season
    # (scripts/cbb_kalman_research.py, Oct 2026: 2021-26 log loss .49859 -> .49805, live 12.0)
    seas = sorted({int(s_) for s_ in S[ok]})
    LLs = {s_: np.array([ll(Phi(pred / x), ok & (S == s_) & (y != 0)) * int((ok & (S == s_) & (y != 0)).sum()) for x in sds]) for s_ in seas}
    wsd = lambda s_: float(sds[np.argmin(sum(0.5 ** ((s_ - 1 - t) / 2) * LLs[t] for t in seas if t < s_))]) if any(t < s_ for t in seas) else sd0
    sd_by = {s_: wsd(s_) for s_ in seas}
    sd = wsd(max(seas) + 1)
    pw = Phi(pred / np.array([sd_by.get(int(s_), sd) for s_ in S]))
    # blend with the market's line (share of the model's edge that holds up), fit on 2016-20
    has = ~np.isnan(line)
    ws = np.arange(0, 1.01, 0.05)
    wb = float(ws[np.argmin([np.mean(np.abs(w * pred[tune & has] + (1 - w) * line[tune & has] - y[tune & has])) for w in ws])])

    def block(k):
        k = k & has
        e = pred[k] - line[k]; r = y[k] - line[k]
        res = {'games': int(k.sum()), 'maeModel': round(float(np.mean(np.abs(pred[k] - y[k]))), 3),
               'maeLine': round(float(np.mean(np.abs(line[k] - y[k]))), 3),
               'maeBlend': round(float(np.mean(np.abs(wb * pred[k] + (1 - wb) * line[k] - y[k]))), 3),
               'tVsLine': round(paired_t(np.abs(pred[k] - y[k]), np.abs(line[k] - y[k])), 2),
               'rModelVsLine': round(float(np.corrcoef(pred[k], line[k])[0, 1]), 3),
               'edgeSlope': round(float(np.polyfit(e, r, 1)[0]), 3)}
        for th in (1, 2, 3, 4):
            pick = (np.abs(e) >= th) & (r != 0)
            n = int(pick.sum())
            res[f'ats{th}'] = {'n': n, 'pct': round(float((np.sign(e[pick]) == np.sign(r[pick])).mean()), 3) if n else None}
        km = k & ~np.isnan(pm) & (y != 0)
        res['llModel'], res['llMarket'], res['mlGames'] = ll(pw, km), ll(pm, km), int(km.sum())
        res['llModel'] = round(res['llModel'], 4); res['llMarket'] = round(res['llMarket'], 4)
        kt = k & ~np.isnan(tline) & ~np.isnan(tpred)
        res['totalMaeModel'] = round(float(np.mean(np.abs(tpred[kt] - ty[kt]))), 3)
        res['totalMaeLine'] = round(float(np.mean(np.abs(tline[kt] - ty[kt]))), 3)
        return res

    test = {'2016-20 (tuning)': block(tune), '2021-26 (held out)': block(held), 'all 2016-26': block(ok)}
    by_season = {int(s): block(ok & (S == s)) for s in range(SCORE0, LAST + 1)}
    # calibration: model win chance in bins against how often the side won, held out
    cal = []
    kk = held & (y != 0)
    for lo in np.arange(0.5, 1.0, 0.05):
        fav = np.maximum(pw, 1 - pw)
        b = kk & (fav >= lo) & (fav < lo + 0.05)
        if b.sum():
            won = np.where(pw[b] >= 0.5, win[b], 1 - win[b])
            cal.append({'bin': round(float(lo), 2), 'n': int(b.sum()), 'model': round(float(fav[b].mean()), 3), 'won': round(float(won.mean()), 3)})
    # final weights on every D-I season
    tr = ok | ((S < SCORE0) & d1 & (S > FIRST))
    b = np.linalg.lstsq(Xm[tr], y[tr], rcond=None)[0]
    res = y[tr] - Xm[tr] @ b; cov = (res @ res / (tr.sum() - len(b))) * np.linalg.inv(Xm[tr].T @ Xm[tr])
    tb = np.linalg.lstsq(TX[tr], ty[tr], rcond=None)[0]
    b0 = np.linalg.lstsq(Xm[tr][:, :-1], y[tr], rcond=None)[0]
    tb0 = np.linalg.lstsq(TX[tr][:, :-1], ty[tr], rcond=None)[0]

    def dis_test(new, old, yy, ln):
        r = {}
        for nm, kk in (('tune', tune), ('held', held), ('2025-26', ok & (S >= 2025))):
            kk = kk & ~np.isnan(ln) & ~np.isnan(new) & ~np.isnan(old)
            e1, e0 = np.abs(new[kk] - yy[kk]), np.abs(old[kk] - yy[kk])
            r[nm] = {'games': int(kk.sum()), 'maeWithout': round(float(e0.mean()), 4), 'mae': round(float(e1.mean()), 4), 't': round(paired_t(e1, e0), 2)}
        return r
    tsd = float(np.std((tpred - ty)[ok & ~np.isnan(tpred)]))
    # the preseason prior: walk-forward fit (each season's weights from the seasons before) against the season's final rating
    pri = W.prior_rows
    pr_test = []
    for s in range(SCORE0, LAST + 1):
        c = W.pcoef.get(s)
        R = [r for r in pri if r[0] == s]
        if not c or not R:
            continue
        p = np.array([sum(c[k] * r[2][k] for k in PRIOR_F) for r in R]); t = np.array([r[3] for r in R])
        l = np.array([r[2]['last'] for r in R])
        pr_test.append({'season': s, 'teams': len(R), 'rPrior': round(float(np.corrcoef(p, t)[0, 1]), 3), 'rLast': round(float(np.corrcoef(l, t)[0, 1]), 3),
                        'maePrior': round(float(np.mean(np.abs(p - t))), 2)})
    pc = W.prior_coef(LAST + 1)
    out = {'params': P, 'feats': feats, 'coef': {f: round(float(v), 4) for f, v in zip(feats, b)},
           't': {f: (round(float(v / math.sqrt(cov[i, i])), 1) if cov[i, i] > 0 else None) for i, (f, v) in enumerate(zip(feats, b))},
           'tcoef': {f: round(float(v), 4) for f, v in zip(tfeats, tb)}, 'tfeats': tfeats,
           'coef0': {f: round(float(v), 4) for f, v in zip(feats0, b0)}, 'tcoef0': {f: round(float(v), 4) for f, v in zip(TFEATS, tb0)},
           'dis': {'k': DIS_K, 'margin': dis_test(pred, pred0, y, line), 'total': dis_test(tpred, tpred0, ty, tline)}, 'sd': round(sd, 2), 'sdBySeason': {str(k_): round(v, 2) for k_, v in sd_by.items()}, 'sdFixed2016_20': round(sd0, 2), 'tsd': round(tsd, 2), 'blend': wb,
           'prior': {k: round(float(v), 4) for k, v in pc.items()}, 'priorTest': pr_test,
           'test': test, 'bySeason': by_season, 'calib': cal, 'select': cand_log, 'drop': drop_log,
           'grid': log, 'seasons': [SCORE0, LAST], 'tune': [SCORE0, TUNE_END]}
    if 'bpi' in feats and 'mdis' in feats:
        out['rank'] = rank_fit(rows, feats)
    out['bpiCover'] = None if _BPI_COVER is None else round(_BPI_COVER, 3)
    if os.path.exists(FIT):
        # the FV tests (--fv-test) run apart from the fit; keep their record
        out.update({k: v for k, v in json.load(open(FIT)).items() if k.startswith('fvTest')})
    with open(FIT, 'w') as f:
        json.dump(out, f, indent=1)
    # the state the daily build starts the next season from
    st = {'elo': {t: round(v, 1) for t, v in W.elo.items()}, 'mkt': {t: round(v, 2) for t, v in W.mkt.items()}, 'tlg': round(W.tlg, 2),
          'tm': {t: round(v, 2) for t, v in W.tm.items()},
          'final': {t: {k: round(v, 3) for k, v in r.items()} for t, r in W.final[LAST].items()}, 'season': LAST,
          'att': {t: round(sum(v) / len(v), 4) for t, v in W.att.items() if v},
          'xfinal': {k: round(v, 3) for k, v in W.xfinal.get(LAST, {}).items()}}
    with open(STATE, 'w') as f:
        json.dump(st, f, separators=(',', ':'))
    print(json.dumps({k: v for k, v in out.items() if k not in ('grid', 'select', 'bySeason')}, indent=1))




def fv_test():
    """the board's FV grades and drivers as team terms in the preseason prior, each added on its own (and all together,
    and in place of the BPM terms), against the shipped model on 2016-20 margin error (paired t; kept at t <= -1.5 with
    2021-26 not worse) -> data/cbb_games_fit.json 'fvTest'"""
    global PRIOR_F
    games, btname, d1s, tprior, avs = load_all()
    F = json.load(open(FIT))
    P, feats = F['params'], F['feats']
    base_pf = list(PRIOR_F)

    def run(pf):
        global PRIOR_F
        PRIOR_F = pf
        W, rows = run_walk(P, games, tprior, btname, d1s, avs)
        D, Xm, y, TX, ty, S, line, tline, d1 = matrices(rows, feats)
        pred = walk_pred(Xm, y, S, d1)
        pr = []
        for s in range(SCORE0, LAST + 1):
            c = W.pcoef.get(s); R = [r for r in W.prior_rows if r[0] == s]
            if c and R:
                p = np.array([sum(c[k] * r[2][k] for k in pf) for r in R]); t = np.array([r[3] for r in R])
                pr.append(float(np.mean(np.abs(p - t))))
        return pred, y, S, d1, float(np.mean(pr)), W.prior_coef(LAST + 1)
    b, y, S, d1, bpr, _ = run(base_pf)
    ok = ~np.isnan(b) & d1
    tune, held = ok & (S <= TUNE_END), ok & (S > TUNE_END)
    out = []
    trials = [[c] for c in FV_CANDS] + [FV_CANDS, ['fvw', 'fvfr']]
    for add in trials:
        for repl in (False, True):
            if repl and add not in (FV_CANDS, ['fvw', 'fvfr']):
                continue
            pf = [k for k in base_pf if not (repl and k in ('ret', 'tr', 'fr'))] + add
            p, _, _, _, ppr, pc = run(pf)
            e0, e1 = np.abs(b - y), np.abs(p - y)
            r = {'add': add, 'replaceBpm': repl, 't': round(paired_t(e1[tune], e0[tune]), 2), 'heldT': round(paired_t(e1[held], e0[held]), 2),
                 'tuneMae': round(float(e1[tune].mean()), 4), 'baseTune': round(float(e0[tune].mean()), 4),
                 'heldMae': round(float(e1[held].mean()), 4), 'baseHeld': round(float(e0[held].mean()), 4),
                 'priorMae': round(ppr, 3), 'basePriorMae': round(bpr, 3), 'coef': {k: round(float(pc[k]), 3) for k in add}}
            print(r, flush=True)
            out.append(r)
    PRIOR_F = base_pf
    F['fvTest'] = out
    with open(FIT, 'w') as f:
        json.dump(F, f, indent=1)


if __name__ == '__main__':
    if '--fv-test' in sys.argv:
        fv_test()
    elif '--fit' in sys.argv:
        report()
    elif '--injuries' in sys.argv:
        import cbb_games_live
        cbb_games_live.refresh_injuries()
    elif '--smoke' in sys.argv:
        import cbb_games_live
        cbb_games_live.smoke()
    else:
        import cbb_games_live
        cbb_games_live.build()
