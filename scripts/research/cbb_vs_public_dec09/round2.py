#!/usr/bin/env python3
"""Dec 9 2026: amendment 3 of prereg.md (walks.py base and otreg first).
    python3 scripts/research/cbb_vs_public_dec09/round2.py   -> data/cbb_vs_public_research.json 'round2'
"""
import gzip, json, os, sys
from collections import defaultdict
from datetime import date
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
import cbb_games as C
import cbb_polls_hist as PH
import test as T
OUT = os.path.join(ROOT, 'data', 'cbb_vs_public_research.json')
F0 = T.BASE[:-1]


def dn(d):
    return date(int(d[:4]), int(d[5:7]), int(d[8:10])).toordinal()


def by_day(D):
    by = defaultdict(lambda: defaultdict(list))
    for i, (g, _, _) in enumerate(D):
        by[g['season']][C.et_date(g['date'])].append(i)
    return by


def memory(D, val, k, carry=0.0):
    """each team's running value of val (home minus away, nan = no reading), read before the day's games"""
    out = np.zeros(len(D)); by = by_day(D); prev = {}
    for s in sorted(by):
        d = defaultdict(float)
        if carry:
            for t, v in prev.items():
                d[t] = carry * v
        for day in sorted(by[s]):
            for i in by[s][day]:
                out[i] = d[D[i][0]['home']] - d[D[i][0]['away']]
            for i in by[s][day]:
                if val[i] != val[i]:
                    continue
                h, a = D[i][0]['home'], D[i][0]['away']
                e = val[i] - (d[h] - d[a])
                d[h] += k * e; d[a] -= k * e
        prev = dict(d)
    return out


def main():
    rows = T.load('base')['rows']
    games = C.load_hist(); byS = defaultdict(list)
    for g in games:
        byS[g['season']].append(g)
    d1s = {s: C.d1_set(v) for s, v in byS.items()}
    D, X0, y, TX, ty, S, line, tl, d1 = C.matrices(rows, F0)
    both = d1 & np.array([g['home'] in d1s[g['season']] and g['away'] in d1s[g['season']] for g, _, _ in D])
    day = np.array([C.et_date(g['date']) for g, _, _ in D]); lined = ~np.isnan(line)
    N = len(D)
    p0 = C.walk_pred(X0, y, S, d1, first=int(S.min()) + 1)
    nn = np.isnan(p0); tr = nn & d1
    p0[nn] = X0[nn] @ np.linalg.lstsq(X0[tr], y[tr], rcond=None)[0]
    md = C.dis_col(D, X0, y, S, d1, line, -1)
    assert np.allclose(md, memory(D, line - p0, C.DIS_K))

    def fit(X):
        p = C.walk_pred(X, y, S, d1, ridge=1e-8); sd = np.full(N, np.nan)
        for s in range(C.SCORE0, C.LAST + 1):
            m = (S < s) & d1
            sd[S == s] = np.std(y[m] - X[m] @ np.linalg.lstsq(X[m], y[m], rcond=None)[0])
        return p, sd
    Xb = np.column_stack([X0, md]); pb, sdb = fit(Xb); eb = np.abs(pb - y); lb = T.ll(pb, y, sdb)
    ok = both & ~np.isnan(pb)
    B = {'tune': ok & (S <= C.TUNE_END), 'held': ok & (S > C.TUNE_END), 'tuneLined': ok & (S <= C.TUNE_END) & lined,
         'heldLined': ok & (S > C.TUNE_END) & lined, 's2025_26Lined': ok & (S >= 2025) & lined}

    def versus(p, sd, pbase=None, sdbase=None, ids=None):
        e = np.abs(p - y); la = T.ll(p, y, sd)
        e0 = eb if pbase is None else np.abs(pbase - y); l0 = lb if pbase is None else T.ll(pbase, y, sdbase)
        o = {}
        for nm, m in B.items():
            o[nm] = {'mae': round(float(e[m].mean()), 4), 'base': round(float(e0[m].mean()), 4), 't': round(T.ct((e - e0)[m], day[m]), 2),
                     'll': round(float(la[m].mean()), 5), 'llBase': round(float(l0[m].mean()), 5), 'llT': round(T.ct((la - l0)[m], day[m]), 2)}
        o['heldSeasonsWorseLined'] = [int(s) for s in range(C.TUNE_END + 1, C.LAST + 1) if (e - e0)[ok & lined & (S == s)].mean() > 0]
        return o

    def pick(cands):
        """cands: {setting: X}; the setting with the lowest 2016-20 lined MAE"""
        best = None; grid = {}
        for k, X in cands.items():
            p, sd = fit(X); v = float(np.abs(p - y)[B['tuneLined']].mean()); grid[str(k)] = round(v, 4)
            if best is None or v < best[0]:
                best = (v, k, X, p, sd)
        return best[1], best[2], best[3], best[4], grid
    res = {'n': {k: int(m.sum()) for k, m in B.items()}, 'arms': {}}

    def record(name, k, X, p, sd, grid, cols):
        r = versus(p, sd); r['pick'] = k; r['grid'] = grid
        tr = d1 & (S > C.FIRST)
        b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        r['weights'] = {c: round(float(b[X.shape[1] - len(cols) + i]), 4) for i, c in enumerate(cols)}
        res['arms'][name] = r
        print(name, 'pick', k, grid, '| tune', r['tune']['mae'], r['tune']['base'], r['tune']['t'], '| held', r['held']['t'], '| heldLined', r['heldLined']['mae'],
              r['heldLined']['base'], r['heldLined']['t'], '| ll held', r['held']['llT'], '| worse', r['heldSeasonsWorseLined'], r['weights'], flush=True)

    # mfast
    k, X, p, sd, grid = pick({kk: np.column_stack([X0, memory(D, line - p0, kk), md]) for kk in (0.4, 0.6)})
    record('mfast', k, X, p, sd, grid, ['mfast', 'mdis'])
    # mcarry
    k, X, p, sd, grid = pick({c: np.column_stack([X0, memory(D, line - p0, C.DIS_K, carry=c)]) for c in (0.25, 0.5)})
    record('mcarry', k, X, p, sd, grid, ['mdis'])
    # lmv
    wf = {r['id']: r for r in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'games_wf', 'cbb.json.gz')))}
    mv = np.full(N, np.nan)
    for i, (g, _, _) in enumerate(D):
        r = wf.get(g['id']); lo = r.get('Lo') if r else None
        if lo is None and g.get('open') is not None:
            lo = -g['open']
        if lo is not None and line[i] == line[i]:
            mv[i] = line[i] - lo
    res['lmvCover'] = {int(s): round(float((~np.isnan(mv))[ok & lined & (S == s)].mean()), 3) for s in range(2015, C.LAST + 1) if (ok & lined & (S == s)).any() or s == 2015}
    k, X, p, sd, grid = pick({kk: np.column_stack([X0, memory(D, mv, kk), md]) for kk in (0.1, 0.2, 0.3)})
    record('lmv', k, X, p, sd, grid, ['lmv', 'mdis'])
    # cov
    k, X, p, sd, grid = pick({kk: np.column_stack([X0, memory(D, y - line, kk), md]) for kk in (0.05, 0.1, 0.2)})
    record('cov', k, X, p, sd, grid, ['cov', 'mdis'])
    # hbreak
    jh = F0.index('home')
    brk = np.array([1.0 if (day[i][5:] >= '12-16' or day[i][5:] <= '01-05') and day[i][5:7] in ('12', '01') else 0.0 for i in range(N)])
    X = np.column_stack([X0, X0[:, jh] * brk]); Xh = np.column_stack([X, C.dis_col(D, X, y, S, d1, line, -1)])
    p, sd = fit(Xh); record('hbreak', None, Xh, p, sd, {}, ['hbreak', 'mdis'])
    # spots
    polls = PH.load(); fs = {}
    seq = defaultdict(list)
    for i, (g, _, _) in enumerate(D):
        seq[(g['season'], g['home'])].append(i); seq[(g['season'], g['away'])].append(i)
    let = np.zeros(N); look = np.zeros(N); look2 = np.zeros(N)
    for (s, t), ix in seq.items():
        if s not in fs:
            fs[s] = PH.share_at(polls, s)[0]
        f = fs[s]
        for j, i in enumerate(ix):
            sign = 1.0 if D[i][0]['home'] == t else -1.0
            if j > 0:
                q = ix[j - 1]; gq = D[q][0]
                if line[q] == line[q] and dn(day[i]) - dn(day[q]) <= 7:
                    tl_ = line[q] if gq['home'] == t else -line[q]; tm = y[q] if gq['home'] == t else -y[q]
                    if tl_ <= -5 and tm > 0:
                        let[i] += sign
            if j + 1 < len(ix):
                q = ix[j + 1]; gq = D[q][0]
                if dn(day[q]) - dn(day[i]) <= 5:
                    nxt = gq['away'] if gq['home'] == t else gq['home']
                    opp = D[i][0]['away'] if D[i][0]['home'] == t else D[i][0]['home']
                    if f(nxt, day[i]) >= 0.1 and f(opp, day[i]) == 0:
                        look[i] += sign
                        if not gq.get('note') and not gq['neutral']:
                            look2[i] += sign
    res['spotsN'] = {'letdown': int((let != 0)[ok].sum()), 'lookahead': int((look != 0)[ok].sum())}
    X = np.column_stack([X0, let, look]); Xs = np.column_stack([X, C.dis_col(D, X, y, S, d1, line, -1)])
    p, sd = fit(Xs); record('spots', None, Xs, p, sd, {}, ['letdown', 'lookahead', 'mdis'])
    # Amendment 4: lookahead only when the next game was on the schedule beforehand (a campus game with no event tag)
    res['spotsN']['lookahead2'] = int((look2 != 0)[ok].sum())
    for nm, cols_, lab in (('spots2', [let, look2], ['letdown', 'lookahead']), ('letdown', [let], ['letdown']), ('lookahead2', [look2], ['lookahead'])):
        X = np.column_stack([X0] + cols_); Xs2 = np.column_stack([X, C.dis_col(D, X, y, S, d1, line, -1)])
        p, sd = fit(Xs2); record(nm, None, Xs2, p, sd, {}, lab + ['mdis'])
    # otreg (second walk)
    try:
        rows2 = T.load('otreg')['rows']
        D2, X2, y2, _, _, S2, line2, _, d12 = C.matrices(rows2, T.BASE)
        assert [g['id'] for g, _, _ in D2] == [g['id'] for g, _, _ in D]
        p, sd = fit(X2); record('otreg', None, X2, p, sd, {}, ['mdis'])
    except FileNotFoundError:
        print('otreg: no walk on file')
    # sdpace
    et = np.array([tx['efft'] for _, _, tx in D])
    best = None
    for a in (0.5, 1.0):
        sda = sdb.copy()
        for s in range(C.SCORE0, C.LAST + 1):
            m = (S < s) & d1
            sda[S == s] = sdb[S == s] * (et[S == s] / et[m].mean()) ** a
        la = T.ll(pb, y, sda); v = float(la[B['tune']].mean())
        if best is None or v < best[0]:
            best = (v, a, sda)
    r = versus(pb, best[2]); r['pick'] = best[1]; res['arms']['sdpace'] = r
    print('sdpace pick', best[1], 'll tune', r['tune']['ll'], r['tune']['llBase'], r['tune']['llT'], 'held', r['held']['ll'], r['held']['llBase'], r['held']['llT'], 'heldLined', r['heldLined']['llT'])
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R['round2'] = res
    R = json.loads(json.dumps(R), parse_constant=lambda c: None)      # no bare NaN in a data file (build gate)
    json.dump(R, open(OUT, 'w'), indent=1, allow_nan=False)


if __name__ == '__main__':
    main()
