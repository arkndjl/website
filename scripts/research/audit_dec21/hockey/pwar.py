#!/usr/bin/env python3
"""NHL pWAR, tests P1 (career term) and P2 (state-space rates) of prereg.md. python3 pwar.py -> pwar.json.
Needs scripts/research/arkmetrics_dec17/nhl/warm.py once. Seasons through 2025-26 only."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'arkmetrics_dec17', 'nhl'))
import score as SC
from score import P, H
LAST, FITTO = SC.LAST, 2016
CUR = {g: SC.CAL['groups'][g].get('cols') or ['pw'] for g in 'FDG'}


def panel(D, g, key):
    """ids, rates and minutes / 1000 of a group, players x seasons 2008..LAST (0 minutes = no season)"""
    pos = {}
    for S in range(2009, LAST + 1):
        for i, p in D.F[S].items(): pos.setdefault(i, p['grp'])
    ids = sorted(i for i, q in pos.items() if q == g); ix = {i: j for j, i in enumerate(ids)}
    Y = np.zeros((len(ids), LAST - 2007)); T = np.zeros_like(Y)
    for S in range(2008, LAST + 1):
        if key == 'war':
            for i, p in D.F.get(S, {}).items():
                if i in ix and p['toi']: Y[ix[i], S - 2008] = p['war'] / p['toi'] * 60; T[ix[i], S - 2008] = p['toi'] / 1000
        else:
            c = P.HPM_IN.get(key, key)
            for i, r in D.MP[S].items():
                if i in ix: Y[ix[i], S - 2008] = r[c] if c in r else r[key]; T[ix[i], S - 2008] = r['toi'] / 60000
    return ix, Y, T


def kalman(Y, T, mu, v, q):
    """local level filter with r = 1 (variance ratios): levels after each season, sum log F, sum e^2 / F, n"""
    n, m = Y.shape; a = np.full(n, mu); p = np.full(n, v); seen = np.zeros(n, bool); L = np.zeros_like(Y); lf = se = 0.0; k = 0
    for t in range(m):
        p = np.where(seen, p + q, p); o = T[:, t] > 0
        F = p + 1 / np.where(o, T[:, t], 1); e = Y[:, t] - a; K = np.where(o, p / F, 0.0)
        lf += np.log(F[o]).sum(); se += (e[o] ** 2 / F[o]).sum(); k += int(o.sum())
        a = a + K * e; p = p * (1 - K); seen |= o; L[:, t] = a
    return L, lf, se, k


def fit(Y, T):
    m = FITTO - 2007; Y0, T0 = Y[:, :m], T[:, :m]; mu = (Y0 * T0).sum() / T0.sum()
    def nll(x):
        _, lf, se, k = kalman(Y0, T0, mu, np.exp(x[0]), np.exp(x[1])); return k * np.log(se / k) + lf
    best, st = min(((nll((a, b)), (a, b)) for a in np.arange(-4, 4, 1.) for b in np.arange(-7, 2, 1.)), key=lambda z: z[0]), .5
    while st > .05:
        c = min(((nll((best[1][0] + i * st, best[1][1] + j * st)), (best[1][0] + i * st, best[1][1] + j * st)) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda z: z[0])
        if c[0] < best[0] - 1e-9: best = c
        else: st /= 2
    return mu, float(np.exp(best[1][0])), float(np.exp(best[1][1]))


def main():
    D = SC.Data(); out = {'P1': {}, 'P2': {}}
    for g in 'FDG':
        rows = D.rows(g); cols = CUR[g]
        car = {}; tot = {}
        for S in range(2009, LAST + 1):
            for i, p in D.F[S].items(): car[i] = car.get(i, 0) + p['toi']; tot[(S, i)] = car[i]
        K = float(np.median([tot[(r['S'], r['id'])] for r in rows if r['S'] <= FITTO]))
        for r in rows: n = tot[(r['S'], r['id'])]; r['pwR'] = r['pw'] * n / (n + K)
        S_, y, w, col, mk = SC.mats(rows); base = H.evaluate(S_, mk(cols), y, w)
        def test(cs):
            ev = H.evaluate(S_, mk(cs), y, w); r = H.gate(S_, y, w, base, ev); r['r'] = [round(SC.H_wcorr(base[0], y, w), 4), round(SC.H_wcorr(ev[0], y, w), 4)]
            r['coef'] = dict(zip(['const'] + cs, [round(float(c), 5) for c in H.wfit(mk(cs), y, w)])); return r
        out['P1'][g] = dict(test(cols + ['pwR']), K=round(K)); print('P1', g, json.dumps(out['P1'][g]), flush=True)
        if g == 'G': continue
        new, par = [], {}
        for c in cols:
            if c.startswith('c_') or c == 'pm':
                key = 'war' if c == 'pm' else c[2:]; ix, Y, T = panel(D, g, key); mu, v, q = fit(Y, T); L = kalman(Y, T, mu, v, q)[0]
                par[key] = [round(mu, 5), round(v, 4), round(q, 4)]
                for r in rows: r['k_' + key] = L[ix[r['id']], r['S'] - 2008] if r['id'] in ix else mu
                new.append('k_' + key)
            else: new.append(c)
        S_, y, w, col, mk = SC.mats(rows)
        out['P2'][g] = dict(test(new), params=par); print('P2', g, json.dumps(out['P2'][g]), flush=True)
    json.dump(out, open(os.path.join(HERE, 'pwar.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
