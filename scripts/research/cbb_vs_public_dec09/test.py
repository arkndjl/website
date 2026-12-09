#!/usr/bin/env python3
"""Dec 9 2026: AP poll votes and a lighter-prior efficiency in the CBB game model (prereg.md; walks.py first).
    python3 scripts/research/cbb_vs_public_dec09/test.py   -> data/cbb_vs_public_research.json 'inputs'
"""
import json, math, os, pickle, sys
from collections import defaultdict
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cbb_games as C
import cbb_polls_hist as PH
CA = os.path.join(ROOT, 'scripts', '.cache', 'cbb', 'vs_public')
OUT = os.path.join(ROOT, 'data', 'cbb_vs_public_research.json')
BASE = ['eff', 'elo', 'home', 'gc', 'confh', 'hatt', 'bpi', 'mdis']


def load(arm):
    return pickle.load(open(os.path.join(CA, arm + '.pkl'), 'rb'))


def ct(d, cl):
    """t of a mean difference with errors clustered (by game day)"""
    s = defaultdict(float); n = len(d)
    m = d.mean()
    for v, c in zip(d - m, cl):
        s[c] += v
    G = len(s)
    var = sum(v * v for v in s.values()) / (n * n) * G / (G - 1)
    return float(m / math.sqrt(var)) if var > 0 else 0.0


def feats_with(extra):
    return BASE[:-1] + list(extra) + ['mdis']


def add_poll_cols(rows, polls):
    fs = {}
    gp = defaultdict(int)
    for g, x, _ in rows:
        s = g['season']
        if s not in fs:
            fs[s] = PH.share_at(polls, s)
        f, f0 = fs[s]
        day = C.et_date(g['date']); h, a = g['home'], g['away']
        x['ap0'] = f0(h) - f0(a)
        x['apw'] = f(h, day) - f(a, day)
        x['_gp'] = min(gp[(s, h)], gp[(s, a)], 15) / 15.0
        gp[(s, h)] += 1; gp[(s, a)] += 1


def score(rows, feats):
    D, X, y, TX, ty, S, line, tline, d1 = C.matrices(rows, feats)
    p = C.walk_pred(X, y, S, d1)
    # the ranking's margin: same weights, the stand-in served in the forecast's place
    j = feats.index('bpi'); fb = X[:, feats.index('eff')] + C.BPI_HOME * X[:, feats.index('home')]
    pr = np.full(len(y), np.nan); sd = np.full(len(y), np.nan)
    for s in range(C.SCORE0, C.LAST + 1):
        tr, te = (S < s) & d1, S == s
        b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        Xs = X[te].copy(); Xs[:, j] = fb[te]; pr[te] = Xs @ b
        sd[te] = np.std(y[tr] - X[tr] @ b)
    return dict(D=D, X=X, y=y, S=S, line=line, d1=d1, p=p, pr=pr, sd=sd, ids=[g['id'] for g, _, _ in D],
                day=[C.et_date(g['date']) for g, _, _ in D])


def ll(p, y, sd):
    q = np.clip(np.array([C.phi(v) for v in p / sd]), 1e-6, 1 - 1e-6)
    w = (y > 0).astype(float)
    return -(w * np.log(q) + (1 - w) * np.log(1 - q))


def versus(a, b):
    """arm a against arm b (same games in the same order)"""
    assert a['ids'] == b['ids']
    y, S, line, d1 = a['y'], a['S'], a['line'], a['d1']
    ok = d1 & ~np.isnan(a['p']) & ~np.isnan(b['p']); lined = ~np.isnan(line); day = np.array(a['day'])
    B = {'tune': ok & (S <= C.TUNE_END), 'held': ok & (S > C.TUNE_END), 'heldLined': ok & (S > C.TUNE_END) & lined,
         'tuneLined': ok & (S <= C.TUNE_END) & lined, 's2025_26': ok & (S >= 2025)}
    ea, eb = np.abs(a['p'] - y), np.abs(b['p'] - y)
    ra, rb = np.abs(a['pr'] - y), np.abs(b['pr'] - y)
    la, lb = ll(a['p'], y, a['sd']), ll(b['p'], y, b['sd'])
    out = {}
    for k, m in B.items():
        out[k] = {'n': int(m.sum()), 'mae': round(float(ea[m].mean()), 4), 'base': round(float(eb[m].mean()), 4),
                  't': round(ct((ea - eb)[m], day[m]), 2),
                  'rankMae': round(float(ra[m].mean()), 4), 'rankBase': round(float(rb[m].mean()), 4), 'rankT': round(ct((ra - rb)[m], day[m]), 2),
                  'll': round(float(la[m].mean()), 5), 'llBase': round(float(lb[m].mean()), 5), 'llT': round(ct((la - lb)[m], day[m]), 2)}
        if 'Lined' in k:
            out[k]['close'] = round(float(np.abs(line - y)[m].mean()), 4)
    out['heldSeasonsWorse'] = int(sum(float((ea - eb)[ok & (S == s)].mean()) > 0 for s in range(C.TUNE_END + 1, C.LAST + 1)))
    out['bySeasonLined'] = {int(s): [round(float(ea[ok & lined & (S == s)].mean()), 3), round(float(eb[ok & lined & (S == s)].mean()), 3),
                                     round(float(np.abs(line - y)[ok & lined & (S == s)].mean()), 3)] for s in range(C.SCORE0, C.LAST + 1)}
    return out


def weights(a, feats):
    X, y, S, d1 = a['X'], a['y'], a['S'], a['d1']
    tr = d1 & (S > C.FIRST)
    b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]; r = y[tr] - X[tr] @ b
    cov = (r @ r / (tr.sum() - len(b))) * np.linalg.inv(X[tr].T @ X[tr])
    return {f: [round(float(v), 4), round(float(v / math.sqrt(cov[i, i])), 1)] for i, (f, v) in enumerate(zip(feats, b))}


def main():
    polls = PH.load()
    base = load('base'); rows = base['rows']
    add_poll_cols(rows, polls)
    lam2 = {g['id']: x['eff'] for g, x, _ in load('lam2')['rows']}
    for g, x, _ in rows:
        x['efflt'] = lam2[g['id']]; x['efflt_g'] = x['efflt'] * x['_gp']; x['eff_g'] = x['eff'] * x['_gp']
    A = {'base': score(rows, BASE)}
    res = {'arms': {}, 'weights': {}}
    for arm in ('appre', 'appre_s'):
        d = load(arm); A[arm] = score(d['rows'], BASE)
        res['weights'][arm + '_prior'] = {str(s): round(c.get('appre', 0.0), 3) for s, c in sorted(d['pcoef'].items())}
    for arm, extra in (('ap0', ['ap0']), ('apw', ['apw']), ('efflt', ['efflt']), ('efflt_g', ['efflt', 'efflt_g', 'eff_g'])):
        A[arm] = score(rows, feats_with(extra)); res['weights'][arm] = weights(A[arm], feats_with(extra))
    res['weights']['base'] = weights(A['base'], BASE)
    for arm in A:
        if arm != 'base':
            res['arms'][arm] = versus(A[arm], A['base'])
            v = res['arms'][arm]
            print(arm, 'tune', v['tune']['mae'], v['tune']['base'], v['tune']['t'], '| held', v['held']['mae'], v['held']['base'], v['held']['t'],
                  '| lined', v['heldLined']['mae'], v['heldLined']['base'], v['heldLined']['t'], 'close', v['heldLined']['close'],
                  '| rank held', v['held']['rankMae'], v['held']['rankBase'], v['held']['rankT'], '| ll', v['held']['llT'], '| worse', v['heldSeasonsWorse'], flush=True)
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R['inputs'] = res
    json.dump(R, open(OUT, 'w'), indent=1)
    pickle.dump({k: {q: v[q] for q in ('p', 'pr', 'sd', 'ids')} for k, v in A.items()}, open(os.path.join(CA, 'preds.pkl'), 'wb'))


if __name__ == '__main__':
    main()
