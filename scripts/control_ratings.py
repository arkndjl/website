#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Game-control ratings: how much of each game a team spent in control, opponent-adjusted, as a second rating next
to margin (team model idea 8, Oct 2026). Research and the live feature both come from here.

Control in one game: the time-weighted mean of the home side's win probability over regulation, from score and
clock alone (scripts/espn_control.py control(): Phi(lead / (sd x sqrt(share left))), sd fit to who won from each
state, no pregame prior), so a team that led all night gets near 1 however the margin ended, and garbage-time points
barely move it. Ratings: a ridge (Massey) fit of probit(control) on team and home columns, games before each date,
weighted by a half-life in days, shrunk toward last season's final rating x carry. Feature = home minus away, in
probit units.
  python3 scripts/control_ratings.py sd cfb|cbb|nba      # fit the score-state sd on the cache
  python3 scripts/control_ratings.py cfbhist [last]      # scripts/data/cfb_control_hist.json from the summary cache
  python3 scripts/control_ratings.py cfblive [season]    # the live CFB input (cfb-board workflow, after cfb_espn_pbp)
  python3 scripts/control_ratings.py cbbhist [last]      # scripts/data/cbb_control_hist.json.gz (2014-last + finals)
  python3 scripts/control_ratings.py cfbfeat <md.gz>     # research variants for scripts/cfb_control_backtest.mjs
"""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import espn_control as E

# score-state sd (points over a full game), fit by `sd` on who won from each state (2015-21 games)
SD = {'cfb': 16.0, 'cbb': 13.5, 'nba': 18.0}


def records(sport, seasons=None):
    out = {}
    d = os.path.join(E.CACHE, sport)
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        S = int(f[:4])
        if seasons and S not in seasons:
            continue
        out.update(E.load(sport, S))
    return out


def fit_sd(sport, lo=2015, hi=2021):
    """the sd that best predicts the final winner from (lead, share left), log loss over states every 60 s"""
    R = records(sport, range(lo, hi + 1))
    L, Y = [], []
    for r in R.values():
        f = r.get('fin') or [None, None]
        try:
            m = float(f[0]) - float(f[1])
        except (TypeError, ValueError):
            continue
        if m == 0:
            continue
        sc, i, lead = r['sc'], 0, 0
        for t in range(60, r['len'], 60):
            while i < len(sc) and sc[i][0] <= t:
                lead = sc[i][1] - sc[i][2]; i += 1
            L.append((lead, 1 - t / r['len'])); Y.append(1.0 if m > 0 else 0.0)
    L, Y = np.array(L, float), np.array(Y)
    best = None
    for sd in np.arange(6, 25.01, 0.5):
        z = L[:, 0] / (sd * np.sqrt(L[:, 1]))
        p = np.clip(0.5 * (1 + np.vectorize(math.erf)(z / math.sqrt(2))), 1e-6, 1 - 1e-6)
        ll = float(-np.mean(Y * np.log(p) + (1 - Y) * np.log(1 - p)))
        if best is None or ll < best[0]:
            best = (ll, float(sd))
    return {'sd': best[1], 'logLoss': round(best[0], 4), 'states': len(Y), 'games': len(R)}


def probit(p, lo=0.02):
    p = min(1 - lo, max(lo, p))
    # Acklam-free: Newton on erf (enough here)
    z = 0.0
    for _ in range(30):
        f = 0.5 * (1 + math.erf(z / math.sqrt(2))) - p
        z -= f / (math.exp(-z * z / 2) / math.sqrt(2 * math.pi))
    return z


def game_control(sport, recs=None, sd=None, kind='free'):
    """{game id: home control in [0,1]}; kind 'free' (score and clock) or 'espn' (ESPN's own win probability)"""
    recs = recs if recs is not None else records(sport)
    sd = sd or SD[sport]
    out = {}
    for i, r in recs.items():
        c = E.control(r, sd) if kind == 'free' else E.control_espn(r)
        if c is not None:
            out[i] = c
    return out


def ratings(games, ctl, hl=None, carry=0.5, lam=3.0, form='probit', hca=True, minn=0, prev=None, snap=None):
    """games: [(id, date 'YYYY-MM-DD', season, home, away, neutral)] in date order. Returns {id: home minus away
    rating before the game} and the final ratings by season. Ridge on games before each date; weights
    0.5 ** (days ago / hl) (hl None: every game this season alike). minn: teams with fewer games than this in a
    season share one rating (college basketball's non-D-I opponents). prev: the final ratings of the season before
    the first one in games (the live run starts from the committed history's last season)"""
    y_of = (lambda c: probit(c)) if form == 'probit' else (lambda c: c - 0.5)
    feat, finals = {}, {}
    by_season = defaultdict(list)
    for g in games:
        by_season[g[2]].append(g)
    prev = dict(prev or {})
    for S in sorted(by_season):
        gs = sorted(by_season[S], key=lambda g: g[1])
        if minn:
            cnt = defaultdict(int)
            for g in gs:
                cnt[g[3]] += 1; cnt[g[4]] += 1
            pool = lambda t: t if cnt[t] >= minn else '_other'
            gs = [(g[0], g[1], g[2], pool(g[3]), pool(g[4]), g[5]) for g in gs]
        teams = sorted({t for g in gs for t in (g[3], g[4])})
        ix = {t: k for k, t in enumerate(teams)}
        n = len(teams) + 1                               # + home court
        A = np.zeros((n, n)); b = np.zeros(n)
        pri = np.array([carry * prev.get(t, 0.0) for t in teams] + [0.0])
        reg = np.full(n, lam); reg[-1] = 1e-3
        last_day = None
        r = pri.copy()
        k = 0
        while k < len(gs):
            day = gs[k][1]
            if last_day is not None and hl:
                dd = (np.datetime64(day) - np.datetime64(last_day)).astype(int)
                f = 0.5 ** (dd / hl)
                A *= f; b *= f
            last_day = day
            if A.any():
                M = A + np.diag(reg)
                r = np.linalg.solve(M, b + reg * pri)
            todays = []
            while k < len(gs) and gs[k][1] == day:
                todays.append(gs[k]); k += 1
            if snap is not None:                             # research: every team's rating the morning of each game day
                snap[(S, day)] = {t: float(r[ix[t]]) for t in teams}
            for gid, _, _, h, a, neu in todays:
                feat[gid] = float(r[ix[h]] - r[ix[a]])
            for gid, _, _, h, a, neu in todays:
                c = ctl.get(gid)
                if c is None:
                    continue
                x = np.zeros(n); x[ix[h]] = 1; x[ix[a]] = -1
                if hca and not neu:
                    x[-1] = 1
                A += np.outer(x, x); b += x * y_of(c)
        M = A + np.diag(reg)
        r = np.linalg.solve(M, b + reg * pri)
        finals[S] = {t: float(r[ix[t]]) for t in teams}
        finals[S]['_hca'] = float(r[-1])
        prev = finals[S]
    return feat, finals


def cfb_day(iso):
    """a CFB kickoff's game day for the as-of ratings: the US Eastern date, with kickoffs before 6 a.m. ET (Pacific
    and Hawaii night games) kept on the day before. The UTC date (Nov 5 2026, the leakage sweep) put every kickoff
    from 8 p.m. ET on the next day, so a Saturday night game was rated with that Saturday's results in, the 7 p.m.
    games still being played among them"""
    import datetime
    from zoneinfo import ZoneInfo
    t = datetime.datetime.fromisoformat(iso.replace('Z', '+00:00'))
    return (t.astimezone(ZoneInfo('America/New_York')) - datetime.timedelta(hours=6)).date().isoformat()


CFB_GRID = {'all': dict(hl=None, carry=0.3, lam=3.0), 'all6': dict(hl=None, carry=0.6, lam=3.0),
            'hl42': dict(hl=42, carry=0.3, lam=3.0), 'hl42c6': dict(hl=42, carry=0.6, lam=3.0),
            'all8': dict(hl=None, carry=0.8, lam=3.0), 'all6l6': dict(hl=None, carry=0.6, lam=6.0),
            'all9': dict(hl=None, carry=0.9, lam=3.0), 'all10': dict(hl=None, carry=1.0, lam=3.0), 'all8l15': dict(hl=None, carry=0.8, lam=1.5),
            'all10l15': dict(hl=None, carry=1.0, lam=1.5), 'all10l6': dict(hl=None, carry=1.0, lam=6.0)}


def cfb_feat(md_path, out_path, espn=True):
    """pregame control-rating gaps by game id for every variant of CFB_GRID (and ESPN's win probability at the
    first), for scripts/cfb_control_backtest.mjs"""
    import gzip
    md = json.load(gzip.open(md_path, 'rt'))
    gl = [(str(g['id']), cfb_day(g['startDate']), int(S), str(g['homeId']), str(g['awayId']), bool(g.get('neutralSite')))
          for S, gs in md['games'].items() for g in gs]
    gl.sort(key=lambda g: g[1])
    recs = records('cfb')
    ctl = game_control('cfb', recs)
    out = {'params': {}, 'variants': {}, 'n': len(ctl)}
    for k, p in CFB_GRID.items():
        out['params'][k] = p
        out['variants'][k] = {i: round(v, 4) for i, v in ratings(gl, ctl, **p)[0].items()}
    # the same rating on the final margin (capped at 28) in place of control: whether control itself carries the gain
    mctl = {}
    for i, r in recs.items():
        try:
            m = float(r['fin'][0]) - float(r['fin'][1])
        except (TypeError, ValueError, KeyError):
            continue
        mctl[i] = E.phi(max(-28.0, min(28.0, m)) / SD['cfb'])
    for k in ('all10l15', 'all8l15'):
        out['params']['mov_' + k] = {**CFB_GRID[k], 'kind': 'margin'}
        out['variants']['mov_' + k] = {i: round(v, 4) for i, v in ratings(gl, mctl, **CFB_GRID[k])[0].items()}
    if espn:
        out['params']['espn'] = {**CFB_GRID['all8'], 'kind': 'espn'}
        out['variants']['espn'] = {i: round(v, 4) for i, v in ratings(gl, game_control('cfb', recs, kind='espn'), **CFB_GRID['all8'])[0].items()}
    json.dump(out, open(out_path, 'w'))
    print(len(gl), 'games,', len(ctl), 'with control')


# ---- the live CFB input (scripts/cfb_model.mjs CAND.gc) -----------------------------------------------------------
# shipped setting (scripts/cfb_control_backtest.mjs, Oct 23 2026, picked on 2017-20 log loss): every game this season
# alike, last season's final rating carried whole as the prior, ridge 1.5 games
CFB_LIVE = dict(hl=None, carry=1.0, lam=1.5)
CFB_HIST = os.path.join(HERE, 'data', 'cfb_control_hist.json')
CFB_LIVE_OUT = os.path.join(HERE, '.cache', 'cfb', 'control_live.json')


def cfb_hist(last=2025):
    """the frozen history: every finished FBS-side game's control 2015-last, from the summary cache (or the
    play-by-play cache, scripts/cfb_espn_pbp.py, for games the summary cache lacks), committed so the live job reads
    only this season's play-by-play. Roll it forward with the md history (cfb_espn_md.mjs --hist <S>)"""
    import gzip
    import cfb_espn_pbp as Pb
    recs = records('cfb', range(2015, last + 1))
    out = {i: round(c, 4) for i, c in sorted(game_control('cfb', recs).items())}
    md = json.load(gzip.open(os.path.join(HERE, 'data', 'cfb_hist_md.json.gz'), 'rt'))
    for S, gs in md['games'].items():
        for g in gs:
            i = str(g['id'])
            if int(S) <= last and i not in out and g.get('completed'):
                d = Pb.load(i)
                c = E.control(pbp_record(d), SD['cfb']) if d else None
                if c is not None:
                    out[i] = round(c, 4)
    out = dict(sorted(out.items()))
    json.dump({'sd': SD['cfb'], 'seasons': [2015, last], 'control': out}, open(CFB_HIST, 'w'), separators=(',', ':'))
    print(len(out), 'games written to', CFB_HIST)


def pbp_record(d):
    """a slim play-by-play game (scripts/cfb_espn_pbp.py) as a score timeline"""
    sc, last = [], (0, 0)
    for dr in d.get('drives') or []:
        for p in dr.get('plays') or []:
            q, c, h, a = p.get('q'), E.clock(p.get('c') or ''), p.get('hs'), p.get('as')
            if not p.get('sc') or not q or c is None or h is None or a is None or q > 4 or (h, a) == last:
                continue
            sc.append([round((q - 1) * 900 + 900 - c), int(h), int(a)])
            last = (int(h), int(a))
    fin = {t.get('ha'): t.get('score') for t in d.get('teams') or []}
    return {'len': 3600, 'sc': sorted(sc), 'fin': [fin.get('home'), fin.get('away')]}


def cfb_live(season=None):
    """pregame control-rating gaps for every game 2015 on (this season's unplayed games included) and each team's
    rating now -> scripts/.cache/cfb/control_live.json (read by scripts/cfb_model.mjs)"""
    import datetime
    import gzip
    import cfb_espn_hist as Hh
    import cfb_espn_pbp as Pb
    now = datetime.date.today()
    season = season or (now.year if now.month >= 8 else now.year - 1)
    hist = json.load(open(CFB_HIST))
    ctl = dict(hist['control'])
    md = json.load(gzip.open(os.path.join(HERE, 'data', 'cfb_hist_md.json.gz'), 'rt'))
    gl = [(str(g['id']), cfb_day(g['startDate']), int(S), str(g['homeId']), str(g['awayId']), bool(g.get('neutralSite')))
          for S, gs in md['games'].items() for g in gs]
    # md seasons the committed control history doesn't reach yet: from the play-by-play cache
    for S, gs in md['games'].items():
        if int(S) > hist['seasons'][1]:
            for g in gs:
                i = str(g['id'])
                d = Pb.load(i) if g.get('completed') and i not in ctl else None
                c = E.control(pbp_record(d), SD['cfb']) if d else None
                if c is not None:
                    ctl[i] = c
    for S in range(max(md['seasons']) + 1, season + 1):
        p = os.path.join(Hh.DIR, f'games{S}.json')
        if not os.path.exists(p):
            continue
        for g in json.load(open(p)):
            gl.append((str(g['id']), cfb_day(g['date']), S, str(g['h']), str(g['a']), bool(g.get('n'))))
            if g.get('done') and str(g['id']) not in ctl:
                d = Pb.load(str(g['id']))
                if d:
                    c = E.control(pbp_record(d), SD['cfb'])
                    if c is not None:
                        ctl[str(g['id'])] = c
    gl.sort(key=lambda g: g[1])
    feat, finals = ratings(gl, ctl, **CFB_LIVE)
    out = {'asof': now.isoformat(), 'season': season, 'params': CFB_LIVE, 'sd': SD['cfb'], 'games': len(ctl),
           'feat': {i: round(v, 4) for i, v in feat.items()},
           'team': {t: round(v, 4) for t, v in (finals.get(season) or {}).items() if t != '_hca'}}
    os.makedirs(os.path.dirname(CFB_LIVE_OUT), exist_ok=True)
    json.dump(out, open(CFB_LIVE_OUT, 'w'), separators=(',', ':'))
    print(len(feat), 'games,', len(ctl), 'with control,', len(out['team']), 'team ratings', season, '->', CFB_LIVE_OUT)


# ---- college basketball (scripts/cbb_games.py 'gc' and 'gm' inputs) ----------------------------------------------
# setting picked on 2016-20 margin error (scripts/control_research.py cbb, Oct 23 2026: carry 1.0 beat .3/.6 at every
# half-life; ridge 12 over 6 and 24). 'gm' is the same long-memory rating on final margins (capped at 30), which did
# better than control on 2016-20 (t -4.0 vs -3.3 at ridge 6) and worse held out (-1.6 vs -2.5): both go to the model's
# forward selection (cbb_games.py --fit)
CBB_FIT = dict(hl=None, carry=1.0, lam=12.0, minn=10)
CBB_HIST = os.path.join(HERE, 'data', 'cbb_control_hist.json.gz')


def cbb_gl(games):
    return sorted(((str(g['id']), g['date'][:10], int(g['season']), str(g['home']), str(g['away']), bool(g.get('neutral')))
                   for g in games), key=lambda g: g[1])


def margin_control(games, sport='cbb', cap=30.0):
    """final margins on the control scale (Phi(capped margin / sd)), for the margin twin of the rating"""
    return {str(g['id']): E.phi(max(-cap, min(cap, g['hs'] - g['as'])) / SD[sport]) for g in games if g.get('hs') is not None and g.get('as') is not None}


def cbb_hist(last=2026):
    """every finished game's control 2014-last and last season's final ratings (both twins), from the summary cache"""
    import gzip
    import cbb_games as C
    games = [g for g in C.load_hist() if g['season'] <= last]
    ctl = {i: round(c, 4) for i, c in sorted(game_control('cbb', records('cbb', range(2014, last + 1))).items())}
    gl = cbb_gl(games)
    fin = {k: ratings(gl, c, **CBB_FIT)[1][last] for k, c in (('gc', ctl), ('gm', margin_control(games)))}
    with gzip.open(CBB_HIST, 'wt') as f:
        json.dump({'sd': SD['cbb'], 'params': CBB_FIT, 'seasons': [2014, last], 'control': ctl,
                   'final': {k: {str(last): {t: round(v, 4) for t, v in F.items()}} for k, F in fin.items()}}, f, separators=(',', ':'))
    print(len(ctl), 'games written to', CBB_HIST)


def cbb_feat_hist(games):
    """{'gc': {game id: pregame control gap}, 'gm': {...margin twin}} for the history walk (cbb_games.load_all)"""
    import gzip
    if not os.path.exists(CBB_HIST):
        return {}
    H = json.load(gzip.open(CBB_HIST, 'rt'))
    gl = cbb_gl([g for g in games if g.get('hs') is not None])
    return {'gc': ratings(gl, H['control'], **CBB_FIT)[0], 'gm': ratings(gl, margin_control(games), **CBB_FIT)[0]}


def cbb_feat_live(rows, season, need=('gc', 'gm')):
    """this season's games (cbb_games_live rows): control for the finished ones from ESPN summaries (cached by
    scripts/espn_control.py), ratings from last season's committed finals -> {'gc': {game id: gap}, 'gm': {...}}"""
    import gzip
    if not os.path.exists(CBB_HIST):
        return {}
    H = json.load(gzip.open(CBB_HIST, 'rt'))
    gl = cbb_gl([dict(g, season=season) for g in rows])
    out = {}
    if 'gc' in need:
        E.season('cbb', season, [str(g['id']) for g in rows if g.get('hs') is not None])
        out['gc'], fin = ratings(gl, game_control('cbb', E.load('cbb', season)), prev=H['final']['gc'].get(str(season - 1), {}), **CBB_FIT)
        LIVE_FINAL['gc'] = fin.get(season, {})
    if 'gm' in need:
        out['gm'], fin = ratings(gl, margin_control(rows), prev=H['final']['gm'].get(str(season - 1), {}), **CBB_FIT)
        LIVE_FINAL['gm'] = fin.get(season, {})
    return out


LIVE_FINAL = {}     # cbb_feat_live's team ratings after the finished games (the power table's control parts)


if __name__ == '__main__':
    if sys.argv[1] == 'sd':
        print(json.dumps(fit_sd(sys.argv[2])))
    elif sys.argv[1] == 'cfbhist':
        cfb_hist(int(sys.argv[2]) if len(sys.argv) > 2 else 2025)
    elif sys.argv[1] == 'cbbhist':
        cbb_hist(int(sys.argv[2]) if len(sys.argv) > 2 else 2026)
    elif sys.argv[1] == 'cfblive':
        cfb_live(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif sys.argv[1] == 'cfbfeat':
        cfb_feat(sys.argv[2], os.path.join(HERE, '.cache', 'cfb', 'control_feat.json'))
