#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md W1: the split of a season's ARKPM inside each team, read from that season's lineups. The layer is fit on the odd games and
scored on the even ones. Needs the stint cache (python3 scripts/nba_lineups.py --pull 2013 2026).
python3 scripts/research/flagship_dec23/nba_credit.py -> nba_credit.json"""
import importlib.util, json, os, pickle, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
_s = importlib.util.spec_from_file_location('within', os.path.join(HERE, '..', 'arkpm_within_dec21', 'test.py')); W = importlib.util.module_from_spec(_s); _s.loader.exec_module(W)
R, NOX = W.R, W.NOX
LAMS, GS, SEAS = (5000, 15000, 50000), (.5, 1, 2), list(range(2014, 2027))
TMP = os.path.join(ROOT, 'scripts', '.cache', 'nba', 'flagship_credit.pkl')


def shown(n):
    return {p: tuple(r['t0'][:2]) if r.get('t0') else (r['toxpm'], r['tdxpm']) for p, r in R.S[n]['p'].items() if r.get('toxpm') is not None}   # t0: ARKPM before the layer, now that it is on the board


def part(s, keep):
    k = np.flatnonzero(keep); return {'off': [s['off'][i] for i in k], 'de': [s['de'][i] for i in k], 'num': s['num'][k], 'tm': [s['tm'][i] for i in k]}


def layers(n, s):
    """{penalty: {ARKPM id: centred (offense, defense)}} from season n's rows"""
    V = shown(n); w = W.WT(s); P = w.n; o0 = np.full(P, NOX[0]); d0 = np.full(P, NOX[1])
    for p, i in w.ix.items():
        if p in V: o0[i], d0[i] = V[p]
    a = s['num']; Q = 2 * P + 3; m = len(a)
    I = np.c_[w.O, P + w.D, np.full(m, 2 * P), np.full(m, 2 * P + 1), np.full(m, 2 * P + 2)]
    X = np.c_[np.ones((m, 5)), -np.ones((m, 5)), (a[:, 2] % 2 == 0), np.clip(a[:, 3], -25, 25) / 10, np.ones(m)]
    y = w.y - (o0[w.O].sum(1) - d0[w.D].sum(1)); A = np.zeros(Q * Q); b = np.zeros(Q)
    for c in range(0, m, 40000):
        i_, x_, w_ = I[c:c + 40000], X[c:c + 40000], w.w[c:c + 40000]
        A += np.bincount((i_[:, :, None] * Q + i_[:, None, :]).ravel(), weights=(x_[:, :, None] * x_[:, None, :] * w_[:, None, None]).ravel(), minlength=Q * Q)
        b += np.bincount(i_.ravel(), weights=(x_ * (w_ * y[c:c + 40000])[:, None]).ravel(), minlength=Q)
    out = {}
    for lam in LAMS:
        reg = np.full(Q, float(lam)); reg[-3:] = 1e-6; d = np.linalg.solve(A.reshape(Q, Q) + np.diag(reg), b)
        out[lam] = W.centre(n, {p: np.array([d[i], d[P + i]]) for p, i in w.ix.items() if p in V})
    return out


def add(V, L, g):
    return {p: (o + g * L[p][0], d + g * L[p][1]) if p in L else (o, d) for p, (o, d) in V.items()}


def one(n):
    s = W.load(n); gi = s['num'][:, 2].astype(int) // 2; odd = layers(n, part(s, gi % 2 == 1)); ev = W.WT(part(s, gi % 2 == 0)); V = shown(n)
    r = {'games': int(gi.max() + 1), 'base': ev.mse(V), 'grid': {(l, g): ev.mse(add(V, odd[l], g)) for l in LAMS for g in GS}, 'full': layers(n, s)}
    print(n, r['games'], round(r['base'], 2), {k: round(v - r['base'], 3) for k, v in r['grid'].items()}, flush=True); return n, r


def main():
    if os.path.exists(TMP): Z = pickle.load(open(TMP, 'rb'))
    else:
        with ProcessPoolExecutor(4) as ex: Z = dict(ex.map(one, SEAS))
        pickle.dump(Z, open(TMP, 'wb'))
    K = list(Z[SEAS[0]]['grid']); gain = lambda n, k: Z[n]['grid'][k] - Z[n]['base']
    pick = {n: min(K, key=lambda k: sum(gain(m, k) for m in SEAS if m != n)) for n in SEAS}; d = np.array([gain(n, pick[n]) for n in SEAS])
    TP = [n for n in R.TEAMPAIRS if n in SEAS]; tot = lambda V: {p: o + x for p, (o, x) in V.items()}; pool = lambda Q, k: R.r2(sum((Q[n] for n in k), []))
    A = {n: R.team_rows(tot(shown(n)), n) for n in TP}; T = {k: {n: R.team_rows(tot(add(shown(n), Z[n]['full'][k[0]], k[1])), n) for n in TP} for k in K}
    C = {n: T[pick[n]][n] for n in TP}; rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    res = {'games': {n: Z[n]['games'] for n in SEAS}, 'within': [round(float(np.mean([Z[n]['base'] for n in SEAS])), 3), round(float(np.mean([Z[n]['base'] for n in SEAS]) + d.mean()), 3)],
           't': round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), 'won': int((d < 0).sum()), 'of': len(d), 'team': [round(pool(A, TP), 4), round(pool(C, TP), 4)],
           'p': round(float(np.mean([pool(C, k) > pool(A, k) for k in bk])), 3), 'pairsWon': int(sum(R.r2(C[n]) > R.r2(A[n]) for n in TP)), 'pairs': len(TP), 'picks': {n: str(v) for n, v in pick.items()},
           'grid': {str(k): [round(float(np.mean([gain(n, k) for n in SEAS])), 3), round(pool(T[k], TP), 4)] for k in K}}
    print(json.dumps(res, indent=0)); json.dump(res, open(os.path.join(HERE, 'nba_credit.json'), 'w'), indent=1)


if __name__ == '__main__': sys.argv = sys.argv[:1]; main()
