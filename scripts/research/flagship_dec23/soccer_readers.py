#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The models that read soccer p/90, on p/90 with the market value term (soccer.py M1), each on its own test.
  ovr     OVR's kept inputs on the new p/90 against the same on the p/90 before (the season files at BEFORE), then each kept input
          left out; the weights refit
  watch   the backup watch's second gap: the raw rate the fit reads (pg0) against the new p/90, forward by season
  proj    the value as a term on the 1Y / 3Y GAR projection of a finished season
python3 scripts/research/flagship_dec23/soccer_readers.py [--ship] -> soccer_readers.json (--ship: the OVR weights)"""
import copy, gzip, inspect, json, math, os, subprocess, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..')); SHIP = '--ship' in sys.argv
sys.argv = sys.argv[:1]; sys.path[:0] = [os.path.join(ROOT, 'scripts', 'research', 'arkmetrics_dec17', 'ovr'), os.path.join(ROOT, 'scripts')]
BEFORE = '359b4e9'                                    # main before the term
YR = lambda s: json.load(open(os.path.join(ROOT, 'static', 'data', 'soccer-war', f'{s}.json')))


def ovr(res):
    import refit as O
    old = {}
    for s in range(2015, 2023):
        d = json.loads(subprocess.run(['git', 'show', f'{BEFORE}:static/data/soccer-war/{s}.json'], cwd=ROOT, capture_output=True, check=True).stdout)
        for p in d['players']:
            if p.get('min') and p.get('pg90') is not None and p.get('gar90') is not None: old[s, p['p']] = p['pg90']
    A = json.load(open(O.RES)); x, kept = O.block(A, 'soccer'); load = O.round2.load

    def was(sport):
        rows, kw, key = load(sport)
        for r in rows: r['P'] = old[r['s'], r['id']]
        return rows, kw, key
    E, B, consts = O.form('soccer'); O.round2.load = was; E0, B0, _ = O.form('soccer'); O.round2.load = load
    sc = lambda E, B, fs, nm: E.score(lambda tr: O.suite.feats(B, fs), nm)
    new, before = sc(E, B, kept, 'new'), sc(E0, B0, kept, 'before')
    f = O.suite.feats(B, kept); beta = [round(b, 5) for b in O.suite.wls([[1.0] + f(r) for r in E.rows], [r['Y'] for r in E.rows], [E.w(r) for r in E.rows])]
    res['ovr'] = {'kept': kept, 'newVsBefore': O.cmp(new, before), 'score': [[round(v[k], 5) for k in ('MSE', 'R', 'TEAM')] for v in (before, new)],
                  'out': {k: O.cmp(new, sc(E, B, [y for y in kept if y != k], 'without ' + k)) for k in kept}, 'beta': beta}
    print(json.dumps(res['ovr'], indent=0)[:1800], flush=True)
    if SHIP:
        x['beta'] = beta; x['consts'] = dict(x.get('consts') or {}, **consts); x['refit'] = 'scripts/research/flagship_dec23/soccer_readers.py'
        json.dump(A, open(O.RES, 'w'), indent=1)


def watch(res):
    import backup_age_fit as F
    link = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'soccer_mv_link.json.gz'), 'rt')); dob = {u: link['dob'].get(str(t)) for u, t in link['p'].items()}
    sage = lambda p, y: (y - 1 + 8 / 12 - (int(dob[p['p']][:4]) + (int(dob[p['p']][5:7]) - 1) / 12)) if dob.get(p['p']) else None
    raw = F.soccer_fit(F.seasons('soccer-war'), sage); S = F.seasons('soccer-war')
    for d in S.values():
        for p in d['players']: p.pop('pg0', None)
    new = F.soccer_fit(S, sage); res['watch'] = {'raw rate': raw, 'new p/90': new}; print(res['watch'], flush=True)


def proj(res):
    import soccer_proj_research as Q
    import soccer_players as SP
    SF, SV, dob = Q.season_files(), Q.season_sv(), SP.proj_dobs(); MV = {}
    for s in range(2015, 2027):
        v = {p['p']: math.log(p['mv']) for p in YR(s)['players'] if p.get('mv')}; m = float(np.mean(list(v.values()))); MV[s] = {k: a - m for k, a in v.items()}
    for tgt, last in (('1y', 2025), ('3y', 2023)):
        X, Y, SS = [], [], []
        for S in range(2017, last + 1):
            for p, (mn, g, pos, lg) in SF[S].items():
                if p not in SF.get(S + 1, {}) or p not in dob: continue
                a, b = SF[S - 1].get(p), SF[S - 2].get(p); q = (a or [0, 0.])[:2] + (b or [0, 0.])[:2]
                sv = (SV[S - 1].get(p, 0.) if a else 0.) + (SV[S - 2].get(p, 0.) if b else 0.); x = SP.proj_x(mn, g, pos, SP.age_on(S, dob[p]), q, 1., sv); m = MV[S].get(p, 0.)
                X.append(x + [m, m * mn / 900]); SS.append(S)
                Y.append(SF[S + 1][p][1] if tgt == '1y' else sum(SF.get(S + k, {}).get(p, [0, 0.])[1] for k in (1, 2, 3)))
        X, Y, SS = map(np.array, (X, Y, SS)); e = []
        for n in (len(X[0]) - 2, len(X[0])):
            pr = np.zeros(len(Y))
            for s in np.unique(SS): tr = SS != s; pr[~tr] = X[~tr][:, :n] @ np.linalg.lstsq(X[tr][:, :n], Y[tr], rcond=None)[0]
            e.append((pr - Y) ** 2)
        d = np.array([e[1][SS == s].mean() - e[0][SS == s].mean() for s in np.unique(SS)])
        res['proj ' + tgt] = {'rmse': [round(float(v.mean() ** .5), 4) for v in e], 't by season': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'won': int((d < 0).sum()), 'of': len(d)}
        print(tgt, res['proj ' + tgt], flush=True)


res = {}
ovr(res); watch(res); proj(res)
json.dump(res, open(os.path.join(HERE, 'soccer_readers.json'), 'w'), indent=1)
