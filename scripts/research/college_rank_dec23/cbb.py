#!/usr/bin/env python3
"""Dec 23 2026: the CBB ARK Ranking's own weights, and ESPN's forecasts of earlier games as a team's running gap
(prereg.md). Needs walks.py base (scripts/research/cbb_vs_public_dec09).
    python3 scripts/research/college_rank_dec23/cbb.py tune    # 2016-20 only
    python3 scripts/research/college_rank_dec23/cbb.py held    # the registered arms, once"""
import json, os, pickle, sys
from collections import defaultdict
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'scripts'), os.path.join(HERE, '..', 'cbb_vs_public_dec09')]
import cbb_games as C
import test as T
OWN = ['eff', 'elo', 'home', 'gc', 'confh', 'hatt']


def setup():
    rows = T.load('base')['rows']
    B = T.score(rows, T.BASE)
    D = B['D']; by = defaultdict(list)
    for g in C.load_hist():
        by[g['season']].append(g)
    d1s = {s: C.d1_set(v) for s, v in by.items()}
    B['both'] = B['d1'] & np.array([g['home'] in d1s[g['season']] and g['away'] in d1s[g['season']] for g, _, _ in D])
    B['day'] = np.array(B['day'])
    B['X0'] = np.array([[x[f] for f in OWN] for _, x, _ in D])
    j = T.BASE.index('bpi'); fb = B['X'][:, 0] + C.BPI_HOME * B['X'][:, T.BASE.index('home')]
    f = B['X'][:, j]; B['espn'] = np.where(np.abs(f - fb) > 1e-9, f, np.nan)
    return B


def gap(B, X, ref, k):
    """a team's running gap between ref (the close, or ESPN's forecast) and the margin X gives, read before its day"""
    return C.dis_col(B['D'], X, B['y'], B['S'], B['d1'], ref, -1, k=k)


def arm(B, ke=None, km=C.DIS_K, cols=None):
    X = B['X0'] if cols is None else B['X0'][:, cols]
    if ke:
        X = np.column_stack([X, gap(B, X, B['espn'], ke)])
    if km:
        X = np.column_stack([X, gap(B, X, B['line'], km)])
    return C.walk_pred(X, B['y'], B['S'], B['d1']), X


def cmp(B, p, q, m):
    e = np.abs(p - B['y']) - np.abs(q - B['y'])
    sq = (p - B['y']) ** 2 - (q - B['y']) ** 2; L = np.abs(p - B['line']) - np.abs(q - B['line'])
    ln = m & ~np.isnan(B['line'])
    return dict(n=int(m.sum()), mae=round(float(np.abs(p - B['y'])[m].mean()), 4), base=round(float(np.abs(q - B['y'])[m].mean()), 4),
                t=round(T.ct(e[m], B['day'][m]), 2), tSq=round(T.ct(sq[m], B['day'][m]), 2),
                toClose=round(float(L[ln].mean()), 4), tClose=round(T.ct(L[ln], B['day'][ln]), 2))


def main(mode):
    B = setup(); S, ln = B['S'], ~np.isnan(B['line'])
    tune = B['both'] & (S >= C.SCORE0) & (S <= C.TUNE_END); held = B['both'] & (S > C.TUNE_END)
    if mode == 'tune':
        print('model', cmp(B, B['p'], B['pr'], tune & ln))
        for ke in (None, .05, .1, .15, .2, .3):
            for km in (.1, .15, .2, .25, .3):
                p, _ = arm(B, ke, km)
                print('espn step', ke, 'close step', km, cmp(B, p, B['pr'], tune & ln), flush=True)
    if mode == 'held':
        p, X = arm(B); q = B['pr']; y, d1 = B['y'], B['d1']
        def sd(X_, col=None):                                # each season's sd from the fit on the seasons before
            v = np.full(len(y), np.nan)
            for s in range(C.SCORE0, C.LAST + 1):
                tr = d1 & (S < s); b = np.linalg.lstsq(X_[tr], y[tr], rcond=None)[0]; v[S == s] = np.std(y[tr] - X_[tr] @ b)
            return v
        lp, lq = T.ll(np.nan_to_num(p), y, sd(X)), T.ll(np.nan_to_num(q), y, B['sd'])
        def blk(m):
            return dict(cmp(B, p, q, m), ll=round(float(lp[m].mean()), 5), llBase=round(float(lq[m].mean()), 5), tLl=round(T.ct((lp - lq)[m], B['day'][m]), 2),
                        model=round(float(np.abs(B['p'] - y)[m].mean()), 4), tModel=round(T.ct((np.abs(p - y) - np.abs(B['p'] - y))[m], B['day'][m]), 2))
        res = {'tuneLined': blk(tune & ln), 'heldLined': blk(held & ln), 'heldAll': blk(held), 'heldEveryListed': blk(d1 & (S > C.TUNE_END)),
               'last2Lined': blk(held & ln & (S >= 2025)), 'bySeason': {int(s): blk(B['both'] & ln & (S == s)) for s in range(C.SCORE0, C.LAST + 1)}}
        tr = d1 & (S > C.FIRST); b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        res['coef'] = dict(zip(OWN + ['mdis'], (round(float(v), 4) for v in b)))
        b0 = np.linalg.lstsq(B['X0'][tr], y[tr], rcond=None)[0]; res['coef0'] = dict(zip(OWN, (round(float(v), 4) for v in b0)))
        save('cbb', res)


def save(k, v):
    out = os.path.join(ROOT, 'data', 'college_rank_research.json'); R = json.load(open(out)) if os.path.exists(out) else {}
    R[k] = v; json.dump(R, open(out, 'w'), indent=1); print(json.dumps(v, indent=0)[:6000])


if __name__ == '__main__':
    main(sys.argv[1])
