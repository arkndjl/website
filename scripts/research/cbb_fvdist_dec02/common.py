#!/usr/bin/env python3
"""Shared pieces for the Dec 2 2026 FV distribution tests: the in-season rows (build.py) scored out of fold, the board
stage refit by class fold, simulated draft boards on each date, and the live board's headline arithmetic (cbb_live.main)
in numpy. Everything a 2010-16 board row is graded with held out his college class (five class folds, the shipped
drivers and penalties), as scripts/cbb_draftday.py grades the all-time list."""
import gzip, json, math, os, pickle, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import cbb_data as D
import cbb_fit as F
import cbb_live as L
import names as N
from fv_dist import fv_dist, cbb_z

ROWS = os.path.join(D.CACHE, 'fvdist_rows.pkl.gz')
SCORED = os.path.join(D.CACHE, 'fvdist_scored.pkl.gz')
FIT = json.load(open(F.OUT))
LF = json.load(open(L.LIVE_FIT))
ENDM = json.load(open(os.path.join(D.ROOT, 'data', 'cbb_end_map.json')))
BOARD_Y = list(range(2010, 2017))      # in-season boards whose players all have six NBA seasons or more
FWD_Y = list(range(2017, 2021))        # forward look, on the six-season outcome (cbb_fit.horizon_fv)
CHECK = [(11, 20), (12, 1), (12, 15), (1, 1), (1, 15), (2, 1), (2, 15), (3, 1), (3, 15)]
DATE = {'12/1': 1, '1/1': 3, '2/1': 5, '3/1': 7}
G = np.arange(20, 80.001, 0.25)


def sig(x): return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def fold_models():
    """the board's two models refit with each college class fold held out (shipped drivers and penalties), and the
    board stage refit on those out-of-fold preseason scores the same way"""
    careers = json.load(open(os.path.join(D.CACHE, 'careers.json')))
    thr = F.xpm_scale(careers)
    for c in careers: c['nba']['fvx'] = F.xpm_fv(c, thr)
    F.horizon_fv(careers); F.set_context(careers)
    import cbb_xpm_hist as XH
    by = {c['pid']: c for c in careers}
    rows = []
    for c in careers:
        if c['last'] > 2020: continue
        for i, s in enumerate(c['seasons']):
            if s['year'] not in F.TRAIN: continue
            f = F.features(c, i)
            if f.get('pxpm2') is not None and not f['newcomer']:
                pv = [x['year'] for x in c['seasons'] if x['year'] < s['year']]
                v = XH.get(c['pid'], pv[-1], 'px2') if pv else None
                if v is not None: f['pxpm2'] = v
            rows.append({'pid': c['pid'], 'name': c['name'], 'team': s['team'], 'year': s['year'], 'cls': (c['last'] - 2009) % F.FOLDS, 'y': c['nba']['fvx'], 'f': f})
    tops = [c['nba']['fvx'] for c in careers if c['last'] in F.SCALE_CLASSES and c['nba']['fvx'] >= 60]
    F.TOP_MEAN = round(float(np.mean(tops)), 2)
    M = {}
    for grp in ('newcomer', 'returner'):
        mod = FIT['models'][grp]
        tr = [r for r in rows if r['f']['newcomer'] == (grp == 'newcomer')]
        X = F.matrix(tr, mod['kept']); idx = list(range(len(mod['kept']))); fo = np.array([r['cls'] for r in tr])
        full = F.fit(tr, X, idx, mod['lam'])
        print(grp, 'refit vs shipped weights, max abs diff', max(float(np.abs(np.array(a) - np.array(b)).max()) for a, b in zip(full['w'], mod['w'])))
        M[grp] = {}
        for k in range(F.FOLDS):
            m = F.fit([r for r, t in zip(tr, fo != k) if t], X[fo != k], idx, mod['lam'])
            M[grp][k] = {'m': m['std'].m, 's': m['std'].s, 'w': [np.array(w) for w in m['w']]}
            for r, e in zip([r for r, t in zip(tr, fo == k) if t], F.predict(m, X[fo == k])[2]): r['e'] = float(e)
        M[grp]['full'] = {'m': np.array(mod['mean']), 's': np.array(mod['sd']), 'w': [np.array(w) for w in mod['w']]}
    # the board stage by class fold (C's penalties), on the out-of-fold preseason scores and the June boards
    jr, sch, seen = F.june_ranks(), F.june_schools(), defaultdict(int)
    for r in rows: seen[(r['year'], D.norm(r['name']))] += 1
    rr = []
    for r in rows:
        k = (r['year'], D.norm(r['name'])); v = jr.get(k)
        if v is not None and seen[k] > 1 and not any(N.same_team(r['team'], x) for x in sch.get(k, ())): v = None
        rr.append({'pid': r['pid'], 'y': r['y'], 'year': r['year'], 'cls': r['cls'], 'f': {'e': r['e'], 'lr': v if v is not None else F.CONS_FILL}})
    C = FIT['boards']; X = F.matrix(rr, ['e', 'lr']); fo = np.array([r['cls'] for r in rr]); S = {}
    for k in range(F.FOLDS):
        m = F.fit([r for r, t in zip(rr, fo != k) if t], X[fo != k], [0, 1], C['withBoards']['lam'], None)
        S[k] = {'mean': np.array(m['std'].m), 'sd': np.array(m['std'].s), 'w': [np.array(w) for w in m['w']]}
    S['full'] = {'mean': np.array(C['mean']), 'sd': np.array(C['sd']), 'w': [np.array(w) for w in C['w']]}
    return M, S, F.TOP_MEAN


def ev(mod, X, top):
    Z = np.clip(np.nan_to_num((X - mod['m']) / mod['s']), -4, 4)
    A = np.hstack([np.ones((len(Z), 1)), Z])
    P = np.cumprod(np.column_stack([sig(A @ w) for w in mod['w']]), axis=1)
    return F.FLOOR + 10 * (P[:, 0] + P[:, 1] + P[:, 2]) + (top - 50) * P[:, 3], P


def load():
    """rows as arrays: one entry a player-season; e_pre, e_full, e_now[date] out of fold (class) through 2020 exits"""
    if os.path.exists(SCORED): return pickle.load(gzip.open(SCORED, 'rb'))
    R = pickle.load(gzip.open(ROWS, 'rb'))
    rows = R['rows']; n = len(rows)
    M, S, top = fold_models()
    A = {'n': n, 'top': top, 'stage': S, 'extra': R['extra']}
    for k in ('y', 'pid', 'name', 'team', 'yr', 'brole', 'last', 'new', 'out', 'outh', 'draft', 'pick', 'final', 'full_n'):
        A[k] = np.array([r[k] if r[k] is not None else np.nan for r in rows], dtype=object if k in ('pid', 'name', 'team', 'yr', 'brole') else float)
    A['new'] = A['new'].astype(bool)
    A['fold'] = np.array([int((r['last'] - 2009) % F.FOLDS) if r['last'] <= 2020 else -1 for r in rows])
    ND = len(R['check'])
    A['e_pre'] = np.zeros(n); A['e_full'] = np.zeros(n); A['e_now'] = np.full((n, ND), np.nan); A['mins'] = np.zeros((n, ND))
    A['p_pre'] = np.zeros(n)
    A['ex_pre'] = np.array([r['ex_pre'] for r in rows], float); A['ex_full'] = np.array([r['ex_full'] for r in rows], float)
    A['ex_now'] = np.full((n, ND, len(R['extra'])), np.nan); A['bpm_td'] = np.full((n, ND), np.nan); A['usg_td'] = np.full((n, ND), np.nan); A['mp_td'] = np.full((n, ND), np.nan)
    for i, r in enumerate(rows):
        for j, d in enumerate(r['dates']):
            if d:
                A['mins'][i, j] = d['n']; A['ex_now'][i, j] = d['ex']
                for k in ('bpm_td', 'usg_td', 'mp_td'): A[k][i, j] = d[k] if d[k] is not None else np.nan
    for fk in list(range(F.FOLDS)) + ['full']:
        sel = np.where(A['fold'] == (fk if fk != 'full' else -1))[0]
        for grp in ('newcomer', 'returner'):
            ix = sel[A['new'][sel] == (grp == 'newcomer')]
            if len(ix):
                e, P = ev(M[grp][fk], np.array([rows[i]['x_pre'] for i in ix], float), top)
                A['e_pre'][ix] = e; A['p_pre'][ix] = P[:, 0]
        if not len(sel): continue
        A['e_full'][sel] = ev(M['returner'][fk], np.array([rows[i]['x_full'] for i in sel], float), top)[0]
        for j in range(ND):
            ix = [i for i in sel if rows[i]['dates'][j]]
            if ix: A['e_now'][ix, j] = ev(M['returner'][fk], np.array([rows[i]['dates'][j]['x'] for i in ix], float), top)[0]
    # the June boards (draft year = the season)
    jr, sch, seen = F.june_ranks(), F.june_schools(), defaultdict(int)
    for nm, y in zip(A['name'], A['y']): seen[(int(y), D.norm(nm))] += 1
    lr = np.full(n, np.nan)
    for i in range(n):
        k = (int(A['y'][i]), D.norm(A['name'][i])); v = jr.get(k)
        if v is not None and seen[k] > 1 and not any(N.same_team(A['team'][i], x) for x in sch.get(k, ())): v = None
        if v is not None: lr[i] = v
    A['lr_june'] = lr
    A['pos'] = np.array([F.POS3.get(b, 'F') for b in A['brole']], dtype=object)
    pickle.dump(A, gzip.open(SCORED, 'wb'))
    return A


# ---------------------------------------------------------------- the board stage, vectorized (cbb_fit.board_e)
_GX, _GW = np.polynomial.hermite_e.hermegauss(9); _GW = _GW / _GW.sum()
C0 = FIT['boards']
ABSENT = F.board_absent()


def stage_at(e, lr, S, top=None):
    top = C0['topMean'] if top is None else top
    z0 = (e - S['mean'][0]) / S['sd'][0]; z1 = (np.maximum(lr, C0['fill']) - S['mean'][1]) / S['sd'][1]
    ps = np.cumprod(np.column_stack([sig(w[0] + w[1] * z0 + w[2] * z1) for w in S['w']]), axis=1)
    return F.FLOOR + 10 * (ps[:, 0] + ps[:, 1] + ps[:, 2]) + (top - 50) * ps[:, 3], ps


def stage_spread(e, m, s, S):
    out = np.zeros(len(e)); P = np.zeros((len(e), 4))
    for x, w in zip(_GX, _GW):
        v, ps = stage_at(e, m + s * x, S); out += w * v; P += w * ps
    return out, P


def board_e(e, lr_now, S, att, live=True, m_shift=None):
    """cbb_fit.board_e on arrays: lr_now NaN = on no board today. m_shift: added to the forecast June -ln rank (tests).
    Returns E[FV] after the stage and the rung probabilities."""
    e = np.asarray(e, float); lr_now = np.asarray(lr_now, float); on = ~np.isnan(lr_now)
    out = np.zeros(len(e)); P = np.zeros((len(e), 4))
    if on.any():
        m = att['a'] + att['b'] * lr_now[on] + (m_shift[on] if m_shift is not None else 0)
        out[on], P[on] = stage_spread(e[on], m, att['sd'], S)
    if (~on).any():
        eo = e[~on]

        def off(Af):
            p_on = sig(Af['onLogit'][0] + Af['onLogit'][1] * eo)
            a, pa = stage_at(eo, np.full(len(eo), C0['fill']), S); b, pb = stage_spread(eo, Af['onRank'][0] * eo + Af['onRank'][1], Af['onSd'], S)
            return (1 - p_on) * a + p_on * b, (1 - p_on)[:, None] * pa + p_on[:, None] * pb
        v, pv = off(C0)
        if live and ABSENT:
            v2, pv2 = off(ABSENT); lo = v2 < v
            v = np.where(lo, v2, v); pv = np.where(lo[:, None], pv2, pv)
        out[~on], P[~on] = v, pv
    return out, P


# ---------------------------------------------------------------- simulated draft boards on a date
def nc_pairs(month_day, tol=25, min_rows=44):
    """(ESPN final rank, No Ceilings rank on the version nearest the date, 0 = off it) for the 2022-26 classes, the
    ranks of that version's players the final board left off, and the version's size"""
    import datetime
    nc, es = F.nc_espn()
    pairs, off, sizes = [], [], []
    for y in sorted(nc):
        if not es.get(y): continue
        m, d = month_day
        target = datetime.date(y - 1 if m >= 10 else y, m, d)
        ds = [(abs((datetime.date.fromisoformat(k) - target).days), k) for k in nc[y] if len(nc[y][k]) >= min_rows]
        if not ds or min(ds)[0] > tol: continue
        b = nc[y][min(ds)[1]]; sizes.append(len(b))
        pairs += [(rk, b.get(k, 0)) for k, rk in es[y].items()]
        off.append([rk for k, rk in b.items() if k not in es[y]])
    return np.array(pairs, float), off, int(np.mean(sizes)), len(sizes)


def sim_board(rng, e_raw, lr_june, pairs, off, size):
    """one simulated board for one season's rows (cbb_fit.preseason_sim's draw): -ln rank today, NaN = unlisted"""
    lj = np.log(pairs[:, 0]); off_per = np.mean([len(o) for o in off]); off_rk = sum(off, [])
    pre = {}
    for i in np.where(~np.isnan(lr_june))[0]:
        near = pairs[np.argsort(np.abs(lj + lr_june[i]), kind='stable')[:15]]
        b = near[rng.integers(len(near)), 1]
        if b: pre[i] = -math.log(b)
    offs = np.where(np.isnan(lr_june))[0]
    pe = sig(C0['onLogit'][0] + C0['onLogit'][1] * e_raw[offs])
    for i in rng.choice(offs, size=min(int(rng.poisson(off_per)), len(offs)), replace=False, p=pe / pe.sum()):
        pre[i] = -math.log(off_rk[rng.integers(len(off_rk))])
    on = sorted(pre, key=lambda i: -pre[i])
    out = np.full(len(e_raw), np.nan)
    for j, i in enumerate(on[:size], 1): out[i] = -math.log(j)
    return out


# ---------------------------------------------------------------- grade and headline
def gmap(M, e):
    x, g = np.array(M['e']), np.array(M['g'])
    return np.clip(np.interp(e, x, g) + M.get('topSlope', 0) * np.maximum(0, e - x[-1]), F.FLOOR, 80.0)


_CURVE = {}


def mean_of(grade, yr, new, pos):
    """the headline: the mean of the outcome odds at a grade (fv_dist.at_mean), by spread group, on a .25 grid"""
    out = np.zeros(len(grade))
    keys = [(a, bool(b), c) for a, b, c in zip(yr, new, pos)]
    for k in set(keys):
        if k not in _CURVE: _CURVE[k] = np.array([max(20.0, min(80.0, fv_dist('cbb', float(g), cbb_z(k[0], k[1], k[2], float(g)))['mean'])) for g in G])
        m = np.array([q == k for q in keys])
        out[m] = np.interp(grade[m], G, _CURVE[k])
    return out


def tiers_of(grade, yr, new, pos):
    """P(<30), P(30s), P(40s), P(50s), P(60+) at a grade (slow: one call a row; use on the top of a board)"""
    return np.array([fv_dist('cbb', float(g), cbb_z(a, bool(b), c, float(g)))['tiers'] for g, a, b, c in zip(grade, yr, new, pos)])


def blend_w(mins, new):
    k = np.where(new, LF['k']['newcomer'], LF['k']['returner'])
    return mins / (mins + k)


def tstat(d):
    d = np.asarray(d, float)
    return float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if len(d) > 1 and d.std(ddof=1) > 0 else 0.0


if __name__ == '__main__':
    A = load()
    print('rows', A['n'], 'seasons', sorted(set(A['y'].astype(int)))[:3], '...')
    m = np.isin(A['y'], BOARD_Y) & (A['last'] <= 2020)
    print('2010-16 board rows', int(m.sum()), 'corr e_pre, out', round(float(np.corrcoef(A['e_pre'][m], A['out'][m].astype(float))[0, 1]), 3),
          'e_full', round(float(np.corrcoef(A['e_full'][m], A['out'][m].astype(float))[0, 1]), 3))
