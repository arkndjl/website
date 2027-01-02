# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""S1 and S3 of prereg.md: the lineup the season sims run on, and newcomers in the lineup value.
    python3 scripts/research/hockey_jan02/sims.py [--guard]"""
import bisect
import datetime as dt
import json
import os
import sys
from collections import defaultdict, deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import harness as H                                     # noqa: E402
import nhl_games as G                                   # noqa: E402

LAST = 2026
ARMS = ('last', 'none', 'm10', 'season')
HZ = (14, 30, 60)
OUT = os.path.join(HERE, 'results.json')


def walk():
    fit = json.load(open(G.FIT))
    hist = [g for g in G.load_hist() if g['S'] <= LAST]
    m = G.Model(fit['params'])
    rows, daily = [], {}                     # daily[S] = ([days], [{team: (elo, xg, last, m10, season)}])
    run, ten, n = {}, {}, defaultdict(int)   # team -> lineup values this season; skater -> games dressed this season
    nw = {}
    cur = (None, None)
    for g in hist:
        if (g['S'], g['day']) != cur:
            if g['S'] != cur[0]:
                run, ten, n, nw = defaultdict(list), defaultdict(lambda: deque(maxlen=10)), defaultdict(int), {}
            m.advance(g['day'], g['S'])
            cur = (g['S'], g['day'])
            if not g['po'] and g['S'] >= 2012 and m.lv:
                mu = {a: np.mean([f(t) for t in m.lv]) for a, f in (('last', lambda t: m.lv[t]), ('m10', lambda t: np.mean(ten[t])), ('season', lambda t: np.mean(run[t])))}
                snap = {t: (round((m.elo.r[t] - 1505) / 100, 5), m.xg.strength(t), m.lv[t] - mu['last'] if t in m.lv else 0.0,
                            float(np.mean(ten[t])) - mu['m10'] if t in m.lv else 0.0,
                            float(np.mean(run[t])) - mu['season'] if t in m.lv else 0.0) for t in G.TEAMS}
                d = daily.setdefault(g['S'], ([], []))
                d[0].append(dt.date.fromisoformat(g['day']).toordinal()); d[1].append(snap)
        if g['S'] >= 2012 and g.get('hs') is not None:
            f = m.feats(g)
            f['nw'] = nw.get(g['h'], 0.0) - nw.get(g['a'], 0.0) if g['h'] in nw and g['a'] in nw else 0.0
            rows.append((g, f))
        m.update(g)
        w = G._war(g['S'])
        for t in (g['h'], g['a']):
            ids = G._lineups(g['S']).get(str(g['id']), {}).get(t)
            if ids:
                if t in m.lv:
                    run[t].append(m.lv[t]); ten[t].append(m.lv[t])
                nw[t] = sum(n[x[:-1]] / (n[x[:-1]] + 20) for x in ids if w and x[:-1] not in w[0])
                for x in ids:
                    n[x[:-1]] += 1
    return fit, hist, rows, daily


def coefs(rows, feats, seasons):
    X, y = G.design(rows, feats), np.array([g['hs'] > g['as'] for g, f in rows], float)
    S = np.array([g['S'] for g, f in rows])
    return {s: dict(zip(feats, G.logit_fit(X[S < s], y[S < s]))) for s in seasons}


def s1(rows, daily, cf):
    L, cl, Ss = {a: [] for a in ARMS}, [], []
    for g, _ in rows:
        if g['po'] or g['S'] not in cf:
            continue
        days, snaps = daily[g['S']]
        o = dt.date.fromisoformat(g['day']).toordinal()
        c, y = cf[g['S']], float(g['hs'] > g['as'])
        ls = {a: [] for a in ARMS}
        for h in HZ:
            i = bisect.bisect_right(days, o - h) - 1
            if i < 0:
                continue
            A, B = snaps[i][g['h']], snaps[i][g['a']]
            base = c['home'] + c['elo'] * (A[0] - B[0]) + c['xg'] * (A[1] - B[1])
            for a, k in (('last', 2), ('none', None), ('m10', 3), ('season', 4)):
                p = G.sig(base + (c['rv'] * (A[k] - B[k]) if k else 0.0))
                ls[a].append(-np.log(p if y else 1 - p))
        if ls['last']:
            for a in ARMS:
                L[a].append(np.mean(ls[a]))
            cl.append(f"{g['S']}-{g['day'][5:7]}"); Ss.append(g['S'])
    cl, Ss = np.array(cl), np.array(Ss)
    L = {a: np.array(v) for a, v in L.items()}
    out = {}
    for lab, mk in (('tune', Ss <= 2020), ('held', Ss >= 2021)):
        out[lab] = {'n': int(mk.sum())}
        for a in ARMS:
            r = H.paired(L[a][mk], L['last'][mk], cl[mk]) if a != 'last' else {'t': 0}
            out[lab][a] = {'ll': round(float(L[a][mk].mean()), 5), 't': round(float(r['t']), 2),
                           'won': int(sum(L[a][Ss == s].mean() < L['last'][Ss == s].mean() for s in set(Ss[mk])))}
    return out


if __name__ == '__main__':
    fit, hist, rows, daily = walk()
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    cf = coefs(rows, fit['feats'], range(2014, LAST + 1))
    res['S1'] = s1(rows, daily, cf)
    print(json.dumps(res['S1'], indent=1))
    res['S3'] = G.evidence(rows, fit['feats'], ['nw'])['nw']
    json.dump(res, open(OUT, 'w'), indent=1)
