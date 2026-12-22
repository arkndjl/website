#!/usr/bin/env python3
"""NHL game model, tests G1 and G2 of prereg.md. python3 games.py -> games.json. Seasons through 2025-26 only."""
import json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nhl_games as N
import harness as H
LAST = 2026
FIT = json.load(open(N.FIT)); P, FE = FIT['params'], FIT['feats']
KEYS = {'K': [4, 6, 9], 'reg': [.2, .35, .5], 'hl': [30, 60, 120], 'car': [.3, .5, .7], 'pen': [1.0, 4.0, 12.0]}
HI = [g for g in N.load_hist() if g['S'] <= LAST]
MV = N.hist_moves(HI)


def rows_of(Q):
    fn = '/tmp/hockey/rows_' + '_'.join(f'{k}{Q[k]}' for k in KEYS) + '.pkl'
    if os.path.exists(fn):
        return pickle.load(open(fn, 'rb'))
    _, rows, _ = N.walk(HI, Q, moves=MV)
    d = (N.design(rows, FE), N.arrays(rows), np.array([g['po'] for g, f in rows], bool))
    pickle.dump(d, open(fn, 'wb'))
    return d


def walk(d, L):
    X, (S, y, m, tot, pc, tc, day), po = d
    lined = ~np.isnan(pc); p = np.full(len(y), np.nan)
    t = np.where(lined, (1 - L) * y + L * np.nan_to_num(pc), y)
    for s in range(2021, LAST + 1):
        tr = (S < s) & (lined if L == 1 else True); te = S == s
        p[te] = N.sig(X[te] @ N.logit_fit(X[tr], t[tr]))
    return p


def cmp(d, a, b):
    X, (S, y, m, tot, pc, tc, day), po = d
    lined = ~np.isnan(pc); out = {}
    for k, ok in {'tune': (S <= 2023) & lined, 'held': (S >= 2024) & lined, 'held all': S >= 2024, 'held playoffs': (S >= 2024) & po}.items():
        ok = ok & ~np.isnan(a)
        la, lb = H.logloss(a[ok], y[ok]), H.logloss(b[ok], y[ok]); r = H.paired(la, lb, day[ok])
        out[k] = {'n': int(ok.sum()), 'new': round(float(la.mean()), 5), 'base': round(float(lb.mean()), 5), 't': round(r['t'], 2)}
    for s in range(2021, LAST + 1):
        ok = (S == s) & lined
        out[str(s)] = round(float((H.logloss(a[ok], y[ok]) - H.logloss(b[ok], y[ok])).mean()), 5)
    return out


def main():
    out = {}
    d0 = rows_of(P); base = walk(d0, 0.0); best = None
    for L in (.5, 1.0):
        out[f'G1 L={L}'] = r = cmp(d0, walk(d0, L), base); print(L, json.dumps(r), flush=True)
        if best is None or r['tune']['new'] < best[1]: best = (L, r['tune']['new'], r)
    r = best[2]; ok = r['tune']['t'] < 0 and r['held']['t'] <= -2 and r['held all']['t'] < 1 and r['held playoffs']['t'] < 1
    out['G1'] = {'L': best[0], 'pass': bool(ok)}; L = best[0] if ok else 0.0
    print('G1', out['G1'], flush=True)
    def loss(Q):
        d = rows_of(Q); S, pc = d[1][0], d[1][4]; q = walk(d, L); k = (S >= 2021) & (S <= 2023) & ~np.isnan(pc)
        lg = lambda v: np.log(v / (1 - v))
        return float(((lg(q[k]) - lg(np.clip(pc[k], .02, .98))) ** 2).mean())
    Q, cur = dict(P), loss(P); print('G2 start', cur, flush=True)
    for _ in range(2):
        moved = False
        for k, vs in KEYS.items():
            for v in vs:
                if v == Q[k]: continue
                R = dict(Q); R[k] = v; l = loss(R)
                if l < cur - 1e-6: cur, Q, moved = l, R, True
            print(k, Q[k], round(cur, 6), flush=True)
        if not moved: break
    d1 = rows_of(Q)
    assert np.array_equal(d1[1][1], d0[1][1])
    r = cmp(d0, walk(d1, L), walk(d0, L)); out['G2'] = {'settings': {k: Q[k] for k in KEYS}, 'was': {k: P[k] for k in KEYS}, 'lineMSE': cur, **r}
    print('G2', json.dumps(out['G2']), flush=True)
    json.dump(out, open(os.path.join(HERE, 'games.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
