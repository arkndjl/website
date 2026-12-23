#!/usr/bin/env python3
"""Round 3's confirm (prereg.md): C2 (and B1 beside it) on the 2021-25 boards no round has read, the leak check, then the
shipped maps and headline (emap_cal, outcome odds). python3 confirm.py -> confirm.json"""
import json, os, pickle, sys
import numpy as np
from multiprocessing import Pool
import round3 as R3, stage as G
K, F, A = R3.K, R3.F, R3.A
sys.path.insert(0, os.path.join(G.HERE, '..', 'cbb_fvdist_dec02')); import test_a as TA


def auc(s, b): return F.auc(s, b) if b.any() else np.nan


def fresh(D, c, b):
    out = {}; rows = D['new']['rows']; y = A['outh'][rows].astype(float); yr = A['y'][rows]
    for rd in ('pre', 'june'):
        for n in (300, 100, 25):
            d, lv = [], []
            for Y in (2021, 2022, 2023):
                m = np.where((yr == Y) & ~np.isnan(y))[0]
                for s in [range(len(c[0]['new', rd]))]:
                    q = []
                    for t in s:
                        u = np.union1d(*[m[np.argsort(-z[0]['new', rd][t, m], kind='stable')[:n]] for z in (b, c)])
                        q.append([((z[1]['new', rd][t, u] - y[u]) ** 2).mean() for z in (b, c)])
                    q = np.mean(q, 0); lv.append(q); d.append(q[1] - q[0])
            out[f'{rd} top{n}'] = {'mse': [round(float(x), 2) for x in np.mean(lv, 0)], 't': round(K.tstat(d), 2), 'by': [round(float(x), 2) for x in d]}
    dr, pk = A['draft'][rows].astype(float), A['pick'][rows].astype(float)
    for nm, cut in (('lottery', 14), ('first round', 30), ('drafted', 60)):
        v = []
        for Y in (2021, 2022, 2023, 2024, 2025):
            m = np.where(yr == Y)[0]; hit = (dr[m] == Y) & (pk[m] <= cut); g = []
            for t in range(len(c[0]['new', 'pre'])):
                u = np.zeros(len(m), bool); u[np.argsort(-b[0]['new', 'pre'][t, m], kind='stable')[:300]] = True
                g.append([auc(z[0]['new', 'pre'][t, m][u], hit[u]) for z in (b, c)])
            v.append(np.mean(g, 0))
        v = np.array(v); out[f'{nm} AUC'] = {'v': [round(float(x), 4) for x in v.mean(0)], 't': round(K.tstat(v[:, 1] - v[:, 0]), 2), 'wins': int((v[:, 1] > v[:, 0]).sum()), 'of': 5}
    return out


def headline(D, R):
    """the shipped two maps' form on each score: 2010-16 with the season held out, 2017-20 on all of 2010-16"""
    H = {}; r0 = D['cal']['rows']; yr = A['y'][r0]
    hd = lambda M, E, rows: np.array([K.mean_of(K.gmap(M, e), A['yr'][rows], A['new'][rows], A['pos'][rows]) for e in E])
    for rd in ('pre', 'june'):
        E = R['cal', rd]; H['cal', rd] = np.zeros_like(E)
        for Y in K.BOARD_Y:
            t = yr != Y; H['cal', rd][:, ~t] = hd(F.emap_cal(TA.rows_for(A, r0[t]), E[:, t]), E[:, ~t], r0[~t])
        H['fwd', rd] = hd(F.emap_cal(TA.rows_for(A, r0), E), R['fwd', rd], D['fwd']['rows'])
    return H


def one(a):
    s, f, E, D = a; c = R3.chain(D, f, *E[s]); D0 = {k: D[k] for k in ('cal', 'fwd')}
    return c, headline(D0, c[0])


if __name__ == '__main__':
    E, D = pickle.load(open('/tmp/r3.pkl', 'rb')); OUT = {}; D0 = {k: D[k] for k in ('cal', 'fwd')}
    with Pool(4) as p:
        E['S1pit'] = R3.score_arm(p, 'S1', 2020)      # leak check: no draft after 2020 in the training
        res = dict(zip(('base', 'B1', 'C2', 'C2pit'), p.map(one, [('base', 'base', E, D), ('base', 'B1', E, D), ('S1', 'B1', E, D), ('S1pit', 'B1', E, D)], chunksize=1)))
    b, hb = res['base']
    for nm in ('B1', 'C2', 'C2pit'):
        c, hc = res[nm]; o = {'fresh': fresh(D, c, b)}; q = G.compare(A, D0, (c[0], hc), (b[0], hb)); o['headline'] = q
        o['eleven'] = {f'{rd}{n}': R3.eleven(q, rd, n) for rd in ('pre', 'june') for n in (300, 100, 25)}; OUT[nm] = o
        print('\n==', nm); [print('  fresh', k, v) for k, v in o['fresh'].items()]; print('  headline, eleven boards', o['eleven']); G.show(q)
    json.dump(OUT, open(os.path.join(G.HERE, 'confirm.json'), 'w'), indent=1)
