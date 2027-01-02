#!/usr/bin/env python3
"""Retest cbb_odds_minutes_spread (data/retests.json, Jan 2 2027): test C1 of test_c.py passed on Dec 2 with its term at
the edge of the grid (-.3) in every fold, so its size was never found. Registered trigger: a wider grid and one pooled
term over the dates, the spread times exp(g0 + g1 x w) with w the minutes weight (how much of the grade is this
season), fit with the season held out. Same rows and maps as test_c.py (the refit maps, season held out), but the top
300 of each board by grade as the gate reads. (g0, g1) is picked on the other six seasons pooled over Dec 1, Feb 1 and
draft week, the grade re-solved so the headline (the mean) does not move.

Gate (registered): ranked probability score over the five tiers, t <= -bar and 5 of 7 seasons on each of the three
dates, the pick inside its grid, top 25 reliability of P(60+) and P(under 30) not worse, forward 2017-20 not worse.

    python3 scripts/research/cbb_fvdist_dec02/test_c2.py   # -> test_c2.json
"""
import gzip, json, os, pickle, sys
import numpy as np
from math import erf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import sim as S
import test_a as TA
import fv_dist as FD
F = K.F
G0 = [-.3, -.2, -.1, 0.0, .1, .2, .3]
G1 = [-1.5, -1.2, -.9, -.6, -.45, -.3, -.15, 0.0, .15, .3]
TOPN = 300
DATES = ('12/1', '2/1', 'june')
M = FD.fit()['cbb']
BAR = json.load(open(os.path.join(K.D.ROOT, 'data', 'gate_bar_research.json')))['bar']['t']
_erf = np.vectorize(erf)


def tiers_v(g, isC, lns):
    """vectorised fv_dist('cbb', g, z) tiers and mean, with ln spread lns added to the fit's own terms"""
    g = np.asarray(g, float); H = M['hinges']
    mu = sum(c * ((np.maximum(0, g - H[i - 1]) if i else g - 40) / 10) for i, c in enumerate(M['loc']))
    s = np.exp(np.clip(M['scale'].get('pos_C', 0) * isC + lns, -3, 3))
    Fc = np.stack([0.5 * (1 + _erf((c - mu) / s / np.sqrt(2))) for c in M['cuts']], 1)
    Fc = np.concatenate([np.zeros((len(g), 1)), Fc, np.ones((len(g), 1))], 1)
    p = np.maximum(0, np.diff(Fc, axis=1))
    L = M['low']
    lowm = g < L['from']
    if lowm.any():
        k = L['k0'] + (1 - L['k0']) * np.maximum(0, g - 20) / (L['from'] - 20)
        cal = np.array(L['cal']); k = k * np.interp(g, cal[:, 0], cal[:, 1])
        pl = np.concatenate([(1 - k * (1 - p[:, 0]))[:, None], k[:, None] * p[:, 1:]], 1)
        p = np.where(lowm[:, None], pl, p)
    lo = np.array([20] + M['edges']); ti = np.minimum(4, np.maximum(0, (lo - 20) // 10))
    T = np.zeros((len(g), 5))
    for j in range(p.shape[1]): T[:, ti[j]] += p[:, j]
    return T, p @ np.array(M['binMean'])


def resolve_v(h, isC, lns):
    lo = np.full(len(h), 20.0); hi = np.full(len(h), 80.0)
    for _ in range(22):
        mid = (lo + hi) / 2; m = tiers_v(mid, isC, lns)[1] < h
        lo = np.where(m, mid, lo); hi = np.where(m, hi, mid)
    return (lo + hi) / 2


def rps(P, y):
    t = np.minimum(4, np.maximum(0, (np.asarray(y) - 20) // 10)).astype(int)
    C = np.cumsum(P, 1); O = (np.arange(5)[None, :] >= t[:, None]).astype(float)
    return ((C - O) ** 2).sum(1) / 4


def grades(A, R, rows, name, fit_years, score_years, pre_rows, pre_E, june_E):
    """the refit-map grade of R[name] for rows of score_years, maps fit on fit_years (board rows)"""
    r = R[name]; yr = A['y'][rows]; g = np.zeros_like(r['E'])
    for Y in score_years:
        te = np.where(yr == Y)[0]
        Mp, Me = fit_years(Y)
        g[:, te] = (1 - r['w'][te]) * K.gmap(Mp, r['E'][:, te]) + r['w'][te] * K.gmap(Me, r['E'][:, te])
    return g


def pack(A, R, g, name, key, years):
    rows = R['rows']; yr = A['y'][rows]; y = A[key][rows].astype(float); r = R[name]
    sims = 2 if name != 'june' else 1
    pick = []
    for s in range(sims):
        for Y in years:
            m = np.where((yr == Y) & ~np.isnan(y))[0]
            pick += [(s, i, k) for k, i in enumerate(m[np.argsort(-g[s, m], kind='stable')][:TOPN])]
    S_, I, RK = (np.array(v) for v in zip(*pick))
    G = g[S_, I]; isC = (A['pos'][rows[I]] == 'C').astype(float)
    T0, H = tiers_v(G, isC, 0.0)
    return {'I': I, 'RK': RK, 'H': H, 'isC': isC, 'w': r['w'][I], 'y': y[I], 'ys': yr[I], 'T0': T0, 'base': rps(T0, y[I]), 'sims': sims}


def cand(P, g0, g1):
    lns = g0 + g1 * P['w']
    T = tiers_v(resolve_v(P['H'], P['isC'], lns), P['isC'], lns)[0]
    return T, rps(T, P['y'])


def rel(P, T, m):
    yy = P['y'][m]
    return {'P60': [round(float(T[m, 4].mean()), 3), round(float((yy >= 60).mean()), 3)],
            'Punder30': [round(float(T[m, 0].mean()), 3), round(float((yy < 30).mean()), 3)]}


def main():
    A = K.load(); R = pickle.load(gzip.open(S.OUT, 'rb')); RF = pickle.load(gzip.open(S.OUT.replace('sim.', 'sim_fwd.'), 'rb'))
    rows = R['rows']; yr = A['y'][rows]
    cache = {}

    def maps_wo(Y):
        if Y not in cache:
            tr = np.where(yr != Y)[0]
            cache[Y] = (F.emap_cal(TA.rows_for(A, rows[tr]), R['pre']['E'][:, tr]), F.emap_cal(TA.rows_for(A, rows[tr]), R['june']['E'][:, tr]))
        return cache[Y]
    allmaps = (F.emap_cal(TA.rows_for(A, rows), R['pre']['E']), F.emap_cal(TA.rows_for(A, rows), R['june']['E']))
    Ps, PF = {}, {}
    for n in DATES:
        Ps[n] = pack(A, R, grades(A, R, rows, n, maps_wo, K.BOARD_Y, None, None, None), n, 'out', K.BOARD_Y)
        PF[n] = pack(A, RF, grades(A, RF, RF['rows'], n, lambda Y: allmaps, K.FWD_Y, None, None, None), n, 'outh', K.FWD_Y)
    grid = [(a, b) for a in G0 for b in G1]
    C = {n: {gb: cand(Ps[n], *gb) for gb in grid} for n in DATES}
    print('grid scored', flush=True)

    def pooled(gb, mask_fn):
        return np.concatenate([C[n][gb][1][mask_fn(Ps[n])] for n in DATES]).mean()
    out = {'bar': BAR, 'grid': {'g0': G0, 'g1': G1}, 'dates': {}}
    picks = {}
    for Y in K.BOARD_Y:
        picks[Y] = min(grid, key=lambda gb: pooled(gb, lambda P: P['ys'] != Y))
    full = min(grid, key=lambda gb: pooled(gb, lambda P: np.ones(len(P['ys']), bool)))
    edge = lambda gb: gb[0] in (G0[0], G0[-1]) or gb[1] in (G1[0], G1[-1])
    out['picks'] = {str(Y): list(v) for Y, v in picks.items()}; out['full'] = list(full)
    out['inside'] = not any(edge(v) for v in picks.values()) and not edge(full)
    ok = out['inside']
    for n in DATES:
        P = Ps[n]; d = []
        Tsel = np.zeros_like(P['T0'])
        for Y in K.BOARD_Y:
            te = P['ys'] == Y
            d.append(float((C[n][picks[Y]][1][te] - P['base'][te]).mean()))
            Tsel[te] = C[n][picks[Y]][0][te]
        t = K.tstat(d); wins = int((np.array(d) < 0).sum())
        top = P['RK'] < 25
        r0, r1 = rel(P, P['T0'], top), rel(P, Tsel, top)
        worse = lambda k: abs(r1[k][0] - r1[k][1]) > abs(r0[k][0] - r0[k][1]) + 1e-9
        # forward: the pick on all seven board seasons, scored on 2017-20 against the shipped odds
        Q = PF[n]; Tf, rf = cand(Q, *full)
        fd = [float((rf[Q['ys'] == Y] - Q['base'][Q['ys'] == Y]).mean()) for Y in K.FWD_Y]
        res = {'rps': round(float(P['base'].mean()), 5), 'dRps': round(float(np.mean(d)), 5), 't': round(t, 2), 'wins': wins, 'of': len(d),
               'top25 shipped (given, became)': r0, 'top25 with term': r1, 'relWorse': [k for k in ('P60', 'Punder30') if worse(k)],
               'forward': {'dRps': round(float(np.mean(fd)), 5), 't': round(K.tstat(fd), 2), 'wins': int((np.array(fd) < 0).sum()), 'of': len(fd)}}
        res['pass'] = bool(t <= -BAR and wins >= 5 and not res['relWorse'] and np.mean(fd) <= 0)
        ok = ok and res['pass']
        out['dates'][n] = res
        print(n, json.dumps(res), flush=True)
    out['pass'] = bool(ok)
    print('picks', out['picks'], 'full', full, 'inside', out['inside'], 'PASS' if ok else 'FAIL')
    json.dump(out, open(os.path.join(HERE, 'test_c2.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
