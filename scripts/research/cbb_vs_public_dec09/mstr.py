#!/usr/bin/env python3
"""Dec 9 2026: the season's spread against the market's (prereg.md, amendment 2; walks.py base first).
    python3 scripts/research/cbb_vs_public_dec09/mstr.py   -> data/cbb_vs_public_research.json 'mstr'
"""
import json, os, pickle, sys
from collections import defaultdict
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
import cbb_games as C
import test as T
OUT = os.path.join(ROOT, 'data', 'cbb_vs_public_research.json')
F0 = T.BASE[:-1]                         # the inputs under mdis
STR = ['eff', 'elo', 'gc', 'bpi']        # the strength part
GRID = [(k, hl) for k in (100.0, 300.0, 1000.0) for hl in (0.0, 30.0, 14.0)]


def days(d):
    from datetime import date
    return date(int(d[:4]), int(d[5:7]), int(d[8:10])).toordinal()


def strength(D, X0, y, S, d1, line):
    """q and the close less the situational parts, each season on the weights of the seasons before (the first on its own)"""
    q = np.zeros(len(y)); Lq = np.full(len(y), np.nan); v = {}
    jh = F0.index('home'); jb = F0.index('bpi')
    for s in sorted(set(S.tolist())):
        tr = (S < s) & d1
        if not tr.any():
            tr = (S == s) & d1
        b = np.linalg.lstsq(X0[tr], y[tr], rcond=None)[0]
        te = S == s
        full = X0[te] @ b
        qq = sum(b[F0.index(f)] * X0[te][:, F0.index(f)] for f in STR) - b[jb] * C.BPI_HOME * X0[te][:, jh]
        q[te] = qq; Lq[te] = line[te] - (full - qq)
        m = tr & ~np.isnan(line)
        qt = sum(b[F0.index(f)] * X0[m][:, F0.index(f)] for f in STR) - b[jb] * C.BPI_HOME * X0[m][:, jh]
        v[s] = float((qt ** 2).mean())
    return q, Lq, v


def mstr_col(D, q, Lq, v, S, both, k, hl):
    out = np.zeros(len(q)); bb = np.ones(len(q))
    by = defaultdict(lambda: defaultdict(list))
    for i, (g, _, _) in enumerate(D):
        by[g['season']][C.et_date(g['date'])].append(i)
    for s in sorted(by):
        sq = sl = 0.0; last = None
        for day in sorted(by[s]):
            dn = days(day)
            if hl and last is not None:
                f = 0.5 ** ((dn - last) / hl); sq *= f; sl *= f
            last = dn
            b = (sl + k * v[s]) / (sq + k * v[s])
            for i in by[s][day]:
                out[i] = (b - 1.0) * q[i]; bb[i] = b
            for i in by[s][day]:
                if both[i] and Lq[i] == Lq[i]:
                    sq += q[i] * q[i]; sl += q[i] * Lq[i]
    return out, bb


def main():
    rows = T.load('base')['rows']
    games = C.load_hist(); by = defaultdict(list)
    for g in games:
        by[g['season']].append(g)
    d1s = {s: C.d1_set(v) for s, v in by.items()}
    D, X0, y, TX, ty, S, line, tl, d1 = C.matrices(rows, F0)
    both = d1 & np.array([g['home'] in d1s[g['season']] and g['away'] in d1s[g['season']] for g, _, _ in D])
    day = np.array([C.et_date(g['date']) for g, _, _ in D]); lined = ~np.isnan(line)
    gpc = defaultdict(int); gp = np.zeros(len(D))
    for i, (g, _, _) in enumerate(D):
        gp[i] = max(gpc[(g['season'], g['home'])], gpc[(g['season'], g['away'])])
        gpc[(g['season'], g['home'])] += 1; gpc[(g['season'], g['away'])] += 1
    q, Lq, v = strength(D, X0, y, S, d1, line)

    def run(extra=None):
        X = X0 if extra is None else np.column_stack([X0, extra])
        md = C.dis_col(D, X, y, S, d1, line, -1)
        Xm = np.column_stack([X, md])
        p = C.walk_pred(Xm, y, S, d1)
        sd = np.full(len(y), np.nan)
        for s in range(C.SCORE0, C.LAST + 1):
            tr = (S < s) & d1
            sd[S == s] = np.std(y[tr] - Xm[tr] @ np.linalg.lstsq(Xm[tr], y[tr], rcond=None)[0])
        return Xm, p, sd
    Xb, pb, sdb = run(); eb = np.abs(pb - y); ok = both & ~np.isnan(pb)
    B = {'tune': ok & (S <= C.TUNE_END), 'held': ok & (S > C.TUNE_END), 'tuneLined': ok & (S <= C.TUNE_END) & lined,
         'heldLined': ok & (S > C.TUNE_END) & lined, 'heldLinedFirst10': ok & (S > C.TUNE_END) & lined & (gp < 10),
         'heldLinedAfter10': ok & (S > C.TUNE_END) & lined & (gp >= 10), 's2025_26Lined': ok & (S >= 2025) & lined}
    res = {'grid': [], 'n': {k: int(m.sum()) for k, m in B.items()}}
    best = None
    for k, hl in GRID:
        col, bb = mstr_col(D, q, Lq, v, S, both, k, hl)
        Xm, p, sd = run(col); e = np.abs(p - y)
        r = {'k': k, 'hl': hl, 'tuneLined': round(float(e[B['tuneLined']].mean()), 4), 'heldLined': round(float(e[B['heldLined']].mean()), 4)}
        res['grid'].append(r); print(r, flush=True)
        if best is None or r['tuneLined'] < best[0]:
            best = (r['tuneLined'], k, hl, col, bb, Xm, p, sd, e)
    _, k, hl, col, bb, Xm, p, sd, e = best
    la, lb = T.ll(p, y, sd), T.ll(pb, y, sdb)
    res['pick'] = {'k': k, 'hl': hl}
    res['vs'] = {}
    for nm, m in B.items():
        res['vs'][nm] = {'mae': round(float(e[m].mean()), 4), 'base': round(float(eb[m].mean()), 4), 't': round(T.ct((e - eb)[m], day[m]), 2),
                         'll': round(float(la[m].mean()), 5), 'llBase': round(float(lb[m].mean()), 5), 'llT': round(T.ct((la - lb)[m], day[m]), 2)}
        if 'Lined' in nm:
            res['vs'][nm]['close'] = round(float(np.abs(line - y)[m].mean()), 4)
    res['heldSeasonsWorse'] = [int(s) for s in range(C.TUNE_END + 1, C.LAST + 1) if (e - eb)[ok & lined & (S == s)].mean() > 0]
    res['bySeasonLined'] = {int(s): [round(float(e[ok & lined & (S == s)].mean()), 3), round(float(eb[ok & lined & (S == s)].mean()), 3),
                                     round(float(np.abs(line - y)[ok & lined & (S == s)].mean()), 3)] for s in range(C.SCORE0, C.LAST + 1)}
    res['slopeBySeason'] = {int(s): [round(float(np.percentile(bb[ok & (S == s)], 5)), 3), round(float(np.median(bb[ok & (S == s)])), 3),
                                     round(float(np.percentile(bb[ok & (S == s)], 95)), 3)] for s in range(C.SCORE0, C.LAST + 1)}
    tr = d1 & (S > C.FIRST)
    res['weights'] = dict(zip(F0 + ['mstr', 'mdis'], np.round(np.linalg.lstsq(Xm[tr], y[tr], rcond=None)[0], 4).tolist()))
    print(json.dumps({k2: res[k2] for k2 in ('pick', 'vs', 'heldSeasonsWorse', 'bySeasonLined', 'slopeBySeason', 'weights')}, indent=1))
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R['mstr'] = res
    json.dump(R, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
