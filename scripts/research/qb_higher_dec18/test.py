# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""QBs go higher than the mock has them: three QB terms on top of the shipped QB premium (prereg.md).

    python3 scripts/draft_backtest.py; python3 scripts/research/qb_higher_dec18/test.py
writes data/qb_higher_research.json.
"""
import os, sys, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_qb_premium as Q

def fmat(s, feats):
    lx = np.array([x[0] for x in s['X']]); q = np.array([x[1] for x in s['X']], float)
    cols = [-lx + q * (Q.BASE['needw'] * (s['need'] - 0.5) - (0 if s['need'] or s['pick'] > 96 else Q.BASE['block']))]
    top = math.exp(-(s['pick'] - 1) / Q.TAU)
    for f in feats:
        cols.append({'need x top': q * s['need'] * top, 'qb': q, 'qb x top': q * top, 'need x qb': q * s['need']}[f])
    return np.stack(cols, 1)
Q.fmat = fmat

BASE = ['need x top']
TERMS = {'H1 qb': ['qb'], 'H2 qb x top': ['qb x top'], 'H3 need x qb': ['need x qb']}
SETS = ('pff fall', 'pff winter', 'pff final', 'drafttek final')

def run():
    BD = Q.boards(); res = {'sets': {}, 'pooled': {}}
    diffs = {h: [] for h in TERMS}
    for lab in SETS:
        ys = sorted(y for (l, y) in BD if l == lab)
        data = {y: Q.states(BD[(lab, y)][1], y) for y in ys}
        each = {}; folds = {}
        for vn, feats in [('base', BASE)] + [(h, BASE + f) for h, f in TERMS.items()]:
            e = []; fo = {}
            for y in ys:
                th = Q.fit([s for yy in ys if yy != y for s in data[yy][0]], feats)
                te = [s for s in data[y][0] if s['ch'] is not None and s['pick'] <= 32]
                n0 = len(e); Q.loglik(th, te, feats, each=e); fo[y] = sum(e[n0:]) / max(1, len(te))
            each[vn] = np.array(e); folds[vn] = fo
        S = {'drafts': ys, 'n': int(len(each['base'])), 'base': round(float(each['base'].mean()), 4)}
        for h in TERMS:
            d = each[h] - each['base']; diffs[h].append(d)
            th = Q.fit([s for y in ys for s in data[y][0]], BASE + TERMS[h])
            S[h] = dict(ll=round(float(each[h].mean()), 4), t=round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2),
                        better=int(sum(folds[h][y] > folds['base'][y] for y in ys)), theta=[round(float(x), 3) for x in th])
        res['sets'][lab] = S; print(lab, json.dumps(S))
    ts = {}
    for h in TERMS:
        d = np.concatenate(diffs[h]); ts[h] = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
        res['pooled'][h] = dict(n=int(len(d)), gain=round(float(d.mean()), 5), t=round(ts[h], 2),
                                setsBetter=sum(res['sets'][l][h]['t'] > 0 for l in SETS), worstT=min(res['sets'][l][h]['t'] for l in SETS))
    # Holm: the k-th best needs t at the normal quantile of .05 / (m - k + 1), one-sided
    from statistics import NormalDist
    for k, h in enumerate(sorted(ts, key=lambda h: -ts[h])):
        need = NormalDist().inv_cdf(1 - 0.05 / (len(ts) - k)); P = res['pooled'][h]
        P['holmT'] = round(need, 2); P['pass'] = bool(ts[h] >= max(2, need) and P['setsBetter'] >= 3 and P['worstT'] > -1)
    print(json.dumps(res['pooled'], indent=1))
    json.dump(res, open(os.path.join(ROOT, 'data', 'qb_higher_research.json'), 'w'), indent=1)

if __name__ == '__main__':
    run()
