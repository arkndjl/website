#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, tennis (Dec 17 2026): the registered tests (prereg.md) -> results.json.
Needs `passes.py full` and `passes.py half` first (scripts/.cache/tennis/arkm_dec17)."""
import json, math, os, pickle, sys
from collections import defaultdict
import numpy as np
from scipy import stats as ss_
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(SCRIPTS, 'research', 'ovr_nov28'))
OUT = os.path.join(SCRIPTS, '.cache', 'tennis', 'arkm_dec17')
Y0, Y1 = 2011, 2025
NEED = ('rpa', 'spw', 'rpw', 'dr')
LN2 = math.log(2)
SURF = ('H', 'C', 'G')


def pool(s, minm):
    return {p: o for p, o in s.items() if o['m'] >= minm and all(o.get(k) is not None for k in NEED)}


def r4(x): return round(float(x), 4)


# ---------------------------------------------------------------- match log loss on one gap (X tests, the picks again)
def fit_b(x):
    b = 0.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-b * x))
        b += np.sum((1 - p) * x) / (np.sum(p * (1 - p) * x * x) + 1e-9)
    return b


def gaps(snaps, matches, lag, minm, fns):
    """per outcome season: (tournament ids, tours, surfaces, {name: winner minus loser})"""
    pools = {y: pool(s, minm) for y, s in snaps.items()}
    by = defaultdict(list)
    for y, tour, tid, w, l, sf, bo, st in matches:
        ys = y - lag
        if not (Y0 <= ys <= Y1): continue
        P = pools.get(ys, {})
        if w in P and l in P:
            by[y].append((tid, tour, sf, [f(P[w], sf) - f(P[l], sf) for f in fns.values()]))
    out = {}
    for y, v in by.items():
        out[y] = (np.array([t for t, _, _, _ in v]), np.array([t for _, t, _, _ in v]), np.array([s for _, _, s, _ in v]),
                  {k: np.array([x[3][i] for x in v]) for i, k in enumerate(fns)})
    return out


def loso_nll(data, k):
    ys = sorted(data); out = {}
    for y in ys:
        b = fit_b(np.concatenate([data[z][3][k] for z in ys if z != y]))
        out[y] = np.logaddexp(0, -b * data[y][3][k])
    return out


def paired(data, base, cand, mask=None):
    pb, pc = loso_nll(data, base), loso_nll(data, cand)
    d, tids, better, n_s = [], [], 0, 0
    lb = lc = 0.0
    for y in sorted(data):
        mk = np.ones(len(pb[y]), bool) if mask is None else mask(data[y])
        if not mk.any(): continue
        dd = (pc[y] - pb[y])[mk]
        d.append(dd); tids.append(data[y][0][mk]); better += dd.mean() < 0; n_s += 1
        lb += pb[y][mk].sum(); lc += pc[y][mk].sum()
    d = np.concatenate(d); t_ = np.concatenate(tids)
    cl = defaultdict(float)
    for tid, v in zip(t_, d): cl[tid] += v
    c = np.array(list(cl.values()))
    se = math.sqrt(len(c) * np.sum((c - c.mean()) ** 2) / (len(c) - 1)) / len(d)
    t = d.mean() / se
    return {'base': base, 'cand': cand, 'base_ll': round(float(lb / len(d)), 5), 'cand_ll': round(float(lc / len(d)), 5),
            'base_r2': r4(1 - lb / len(d) / LN2), 'cand_r2': r4(1 - lc / len(d) / LN2),
            'd_ll_1e4': round(float(d.mean() * 1e4), 2), 't': round(float(t), 2), 'p1': float(ss_.norm.cdf(t)),
            'seasons_better': f'{better}/{n_s}', 'n': int(len(d)), 'clusters': len(c)}


# ---------------------------------------------------------------- serve points (S tests)
def serve_rows(snaps, matches, lag, minm, pairs):
    """a row a server in a scored match with statistics: season, tournament, tour x surface cell, serve points, won, and
    for each named pair (serve number of the server, return number of the returner)"""
    pools = {y: pool(s, minm) for y, s in snaps.items()}
    rows = []
    for y, tour, tid, w, l, sf, bo, st in matches:
        ys = y - lag
        if st is None or not (Y0 <= ys <= Y1): continue
        P = pools.get(ys, {})
        if w not in P or l not in P: continue
        cell = (tour == 'wta') * 3 + SURF.index(sf)
        for srv, ret, n, k in ((w, l, st[0], st[1]), (l, w, st[2], st[3])):
            if n <= 0: continue
            rows.append((y, tid, cell, tour, n, k, [(fs(P[srv]), fr(P[ret])) for fs, fr in pairs.values()]))
    return rows


def irls(X, n, k, it=25):
    b = np.zeros(X.shape[1])
    b[:6] = math.log(0.6 / 0.4)
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ b))
        W = n * p * (1 - p)
        g = X.T @ (k - n * p)
        Hm = (X * W[:, None]).T @ X + 1e-8 * np.eye(X.shape[1])
        step = np.linalg.solve(Hm, g)
        b += step
        if np.max(np.abs(step)) < 1e-9: break
    return b


def serve_test(rows, names, base, cand):
    y = np.array([r[0] for r in rows]); tid = np.array([r[1] for r in rows]); cell = np.array([r[2] for r in rows])
    tour = np.array([r[3] for r in rows]); n = np.array([r[4] for r in rows], float); k = np.array([r[5] for r in rows], float)
    C = np.eye(6)[cell]
    feats = {nm: np.column_stack([C, [r[6][i][0] for r in rows], [-r[6][i][1] for r in rows]]) for i, nm in enumerate(names)}
    feats['none'] = C
    nll = {}
    coef = {}
    rr = {}
    for nm, X in feats.items():
        out = np.zeros(len(rows)); ph = np.zeros(len(rows))
        for s in sorted(set(y)):
            te = y == s
            b = irls(X[~te], n[~te], k[~te])
            p = np.clip(1 / (1 + np.exp(-X[te] @ b)), 1e-9, 1 - 1e-9)
            out[te] = -(k[te] * np.log(p) + (n[te] - k[te]) * np.log(1 - p)); 
            ph[te] = p
        nll[nm] = out
        # held-out r between the predicted and the actual serve-point share a match, each over its tour and surface mean
        act = k / n - np.array([np.average((k / n)[cell == c], weights=n[cell == c]) for c in range(6)])[cell]
        ph = ph - np.array([np.average(ph[cell == c], weights=n[cell == c]) for c in range(6)])[cell]
        rr[nm] = r4(np.sum(n * ph * act) / math.sqrt(np.sum(n * ph * ph) * np.sum(n * act * act))) if nm != 'none' else None
        coef[nm] = [r4(v) for v in irls(X, n, k)[6:]]
    N = n.sum()

    def cmp_(b_, c_, mk=None):
        mk = np.ones(len(rows), bool) if mk is None else mk
        d = (nll[c_] - nll[b_])[mk]
        cl = defaultdict(float)
        for t_, v in zip(tid[mk], d): cl[t_] += v
        c = np.array(list(cl.values())); Nn = n[mk].sum()
        se = math.sqrt(len(c) * np.sum((c - c.mean()) ** 2) / (len(c) - 1)) / Nn
        better = sum(1 for s in sorted(set(y[mk])) if d[y[mk] == s].sum() < 0)
        return {'d_ll_1e4': round(float(d.sum() / Nn * 1e4), 3), 't': round(float(d.sum() / Nn / se), 2),
                'seasons_better': f'{better}/{len(set(y[mk]))}'}
    table = {nm: {'ll': round(float(v.sum() / N), 6), 'r2': r4(1 - v.sum() / nll['none'].sum()), 'r': rr.get(nm), 'slopes': coef.get(nm)}
             for nm, v in nll.items()}
    out = cmp_(base, cand)
    out.update({'base': base, 'cand': cand, 'base_ll': table[base]['ll'], 'cand_ll': table[cand]['ll'],
                'base_r2': table[base]['r2'], 'cand_r2': table[cand]['r2'], 'base_r': table[base]['r'], 'cand_r': table[cand]['r'], 'p1': float(ss_.norm.cdf(out['t'])),
                'atp_t': cmp_(base, cand, tour == 'atp')['t'], 'wta_t': cmp_(base, cand, tour == 'wta')['t'],
                'points': int(N), 'rows': len(rows), 'clusters': len(set(tid))})
    return out, table


# ---------------------------------------------------------------- side reliability (reported)
def side_r(snaps, keys):
    out = {}
    for k in keys:
        xs, ys, ws = [], [], []
        for y in range(Y0, Y1 + 1):
            a, b = pool(snaps.get(y, {}), 10), pool(snaps.get(y + 1, {}), 10)
            for tour in ('atp', 'wta'):
                ps = [p for p in a if p in b and a[p]['tour'] == tour]
                if len(ps) < 20: continue
                u = np.array([a[p][k] for p in ps]); v = np.array([b[p][k] for p in ps]); w = np.array([b[p]['m'] for p in ps], float)
                xs.append(u - np.average(u, weights=w)); ys.append(v - np.average(v, weights=w)); ws.append(w)
        u, v, w = np.concatenate(xs), np.concatenate(ys), np.concatenate(ws)
        out[k] = r4(np.sum(w * u * v) / math.sqrt(np.sum(w * u * u) * np.sum(w * v * v)))
    return out


# ---------------------------------------------------------------- OVR rows
def ovr_rows(snaps, tour, ykey):
    rows = []
    for y in range(Y0, Y1 + 1):
        a, b = pool(snaps.get(y, {}), 10), snaps.get(y + 1, {})
        for p, o in a.items():
            if o['tour'] != tour: continue
            nx = b.get(p)
            Y = Yn = None
            if nx and nx['m']:
                Yn = nx['m']
                Y = nx['sv'] / nx['m'] if ykey == 'sv' else nx.get('rpa_k')
            rows.append({'s': y, 'id': p, 'pos': None, 'age': o.get('age'), 'P': o['pipe_ark'], 'D': o['rpa_k'], 'n': o['m'],
                         'car': max(o['nm'] - o['m'], 0), 'Y': Y, 'Yn': Yn})
    return rows


def holm(items, alpha=0.05):
    """items: [(name, p)] -> {name: holm p}"""
    order = sorted(items, key=lambda z: z[1]); m = len(order); prev = 0.0; out = {}
    for i, (nm, p) in enumerate(order):
        prev = max(prev, min(1.0, (m - i) * p)); out[nm] = prev
    return out


def main():
    full = pickle.load(open(os.path.join(OUT, 'full.pkl'), 'rb'))
    half = pickle.load(open(os.path.join(OUT, 'half.pkl'), 'rb'))
    res = {'asof': '2026-12-17', 'lock': 20261110, 'seasons': [Y0, Y1]}

    # the standing picks again on this run (a check that the passes reproduce the Nov 24 table)
    one = {'ark': lambda o, sf: o['pipe_ark'], 'elo': lambda o, sf: o['elo'], 'ppa': lambda o, sf: o['ppa'],
           'rpa': lambda o, sf: o['rpa_k'], 'sv': lambda o, sf: o['sv'], 'war': lambda o, sf: o['pipe_war'],
           'arkS': lambda o, sf: o['ark' + sf],
           'paS': lambda o, sf: 100 * (o['surf'][sf][0] + 3 * o['rpa_k']) / (o['surf'][sf][1] + 300)}
    dpr = gaps(full['snaps'], full['matches'], 1, 10, one)
    dho = gaps(half['snaps'], half['matches'], 0, 5, one)
    res['picks'] = {}
    for k in ('ark', 'elo', 'ppa', 'rpa', 'sv', 'war'):
        row = {}
        for nm, data in (('predict', dpr), ('describe_held', dho)):
            v = loso_nll(data, k); tot = sum(x.sum() for x in v.values()); n = sum(len(x) for x in v.values())
            row[nm] = {'r2': r4(1 - tot / n / LN2), 'll': round(float(tot / n), 5), 'n': int(n)}
        res['picks'][k] = row
    res['picks']['ppa_vs_rpa_describe'] = paired(dho, 'rpa', 'ppa')
    res['picks']['ark_vs_elo_predict'] = paired(dpr, 'elo', 'ark')
    print(json.dumps(res['picks'], indent=None)[:900], flush=True)

    # family S
    pairs = {'kalman': (lambda o: o['ks'], lambda o: o['kr']), 'pa_decay': (lambda o: o['psa'] / 100, lambda o: o['pra'] / 100),
             'pa_season': (lambda o: o['rsa'] / 100, lambda o: o['rra'] / 100),
             'raw': (lambda o: o['spw'], lambda o: o['rpw'])}      # raw SPW / RPW over the season
    S = {}
    rp = serve_rows(full['snaps'], full['matches'], 1, 10, pairs)
    S['S1'], S['S1_table'] = serve_test(rp, list(pairs), 'kalman', 'pa_decay')
    rh = serve_rows(half['snaps'], half['matches'], 0, 5, pairs)
    S['S2'], S['S2_table'] = serve_test(rh, list(pairs), 'raw', 'pa_season')
    S['S2_vs_kalman'] = serve_test(rh, list(pairs), 'kalman', 'pa_season')[0]
    S['S2_decay_vs_season'] = serve_test(rh, list(pairs), 'pa_season', 'pa_decay')[0]
    S['S1_season_vs_kalman'] = serve_test(rp, list(pairs), 'kalman', 'pa_season')[0]
    S['next_season_r'] = side_r(full['snaps'], ('ks', 'kr', 'psa', 'pra', 'rsa', 'rra', 'spw', 'rpw'))
    hp = holm([('S1', S['S1']['p1']), ('S2', S['S2']['p1'])])
    for k in ('S1', 'S2'):
        c = S[k]; nb = int(c['seasons_better'].split('/')[0])
        c['holm_p'] = round(hp[k], 6); c['pass'] = bool(hp[k] < 0.05 and nb >= 9 and c['atp_t'] < 0 and c['wta_t'] < 0)
    res['S'] = S
    print('S1', S['S1']); print('S2', S['S2']); print(S['S1_table']); print(S['S2_table']); print(S['next_season_r'], flush=True)

    # family X
    X = {'X1': paired(dpr, 'ark', 'arkS'), 'X2': paired(dho, 'rpa', 'paS')}
    X['X1_by_surface'] = {s: paired(dpr, 'ark', 'arkS', lambda d, s=s: d[2] == s) for s in SURF}
    X['X2_by_surface'] = {s: paired(dho, 'rpa', 'paS', lambda d, s=s: d[2] == s) for s in SURF}
    X['X2_ppa_vs_surface'] = paired(dho, 'ppa', 'paS')
    X['X1_by_tour'] = {t: paired(dpr, 'ark', 'arkS', lambda d, t=t: d[1] == t) for t in ('atp', 'wta')}
    hp = holm([('X1', X['X1']['p1']), ('X2', X['X2']['p1'])])
    for k in ('X1', 'X2'):
        c = X[k]; nb = int(c['seasons_better'].split('/')[0])
        c['holm_p'] = round(hp[k], 6); c['pass'] = bool(hp[k] < 0.05 and nb >= 9)
    res['X'] = X
    print('X1', X['X1']); print('X2', X['X2']); print({s: (v['d_ll_1e4'], v['t']) for s, v in X['X1_by_surface'].items()},
                                                    {s: (v['d_ll_1e4'], v['t']) for s, v in X['X2_by_surface'].items()}, flush=True)

    # family O (the OVR suite)
    import suite
    O = {}
    ps = []
    for ykey in ('sv', 'rpa'):
        for tour in ('atp', 'wta'):
            rows = [r for r in ovr_rows(full['snaps'], tour, ykey) if r['Y'] is not None and (r['Yn'] or 0) >= 10]
            out, _ = suite.run(rows, 60, lambda r: 0.0, [], min_yn=10, age0=26.0, rookie=False, sub=False, skip=('pos',))
            keep = {k: out[k] for k in ('n', 'seasons', 'nSeasons', 'consts', 'tests', 'holisticBeta', 'ship', 'beta', 'bands') if k in out}
            if 'combo' in out: keep['combo'] = out['combo']
            keep['consts'] = {k: v for k, v in keep['consts'].items() if k != 'pos'}
            O[f'{tour}_{ykey}'] = keep
            if ykey == 'sv':
                for v, c in out['tests'].items():
                    if v == 'base': continue
                    df = c['of'] - 1
                    # the gate's deciding t: the better of the two targets (rate error down, value r up)
                    tb = max(-c['t'], c['tR'])
                    c['p1'] = float(ss_.t.sf(tb, df)); ps.append((f'{tour}:{v}', c['p1']))
    hp = holm(ps)
    for nm, p in hp.items():
        tour, v = nm.split(':'); c = O[f'{tour}_sv']['tests'][v]
        c['holm_p'] = round(p, 5); c['ship'] = bool(c['pass'] and p < 0.05)
    res['O'] = O
    # read after the gate, not registered: the same suite on the 200 best by ARK a tour-season (the rows the board shows)
    G = {}
    for tour in ('atp', 'wta'):
        rows = [r for r in ovr_rows(full['snaps'], tour, 'sv') if r['Y'] is not None and (r['Yn'] or 0) >= 10]
        top = []
        for y in sorted({r['s'] for r in rows}):
            top += sorted((r for r in rows if r['s'] == y), key=lambda r: -r['P'])[:200]
        out, _ = suite.run(top, 60, lambda r: 0.0, [], min_yn=10, age0=26.0, rookie=False, sub=False, skip=('pos',))
        G[tour] = {'n': out['n'], 'tests': out['tests'], 'ship': out['ship'], 'beta': out['beta'], 'combo': out.get('combo')}
        print('guard top200', tour, out['n'], {a: (b.get('mse'), b.get('base'), b.get('t'), b.get('tR'), b.get('wins'), b.get('pass')) for a, b in out['tests'].items()}, out['ship'], out['beta'])
    res['O_guard_top200'] = G
    # what scripts/ovr.py serves (research/ovr_tennis_research.json): the registered combination, on the registered pool's
    # pooled beta, only where the board's 200 keep the same inputs
    ship = {}
    for tour in ('atp', 'wta'):
        o = O[f'{tour}_sv']; reg = [v for v in o['ship'] if o['tests'][v].get('ship')]
        same = set(reg) == set(G[tour]['ship'])
        ship[tour] = {'ship': reg if (reg and same) else [], 'registered': reg, 'top200': G[tour]['ship'],
                      'beta': o['beta'] if (reg and same) else None, 'consts': o['consts'], 'bands': o['bands'],
                      'combo': o.get('combo'), 'n': o['n'], 'seasons': o['seasons'],
                      'form': 'P = ARK as log-odds, D = rARKPA (52 weeks, shrunk by 300 points), age on the day; Dec 31 rows 2011-25; '
                              "Y = next season's ARKSV a match"}
    res['O_ship'] = ship
    json.dump(dict(asof=res['asof'], src='scripts/research/arkmetrics_dec17/tennis/score.py', **ship),
              open(os.path.join(os.path.dirname(SCRIPTS), 'research', 'ovr_tennis_research.json'), 'w'), indent=1)
    for k, v in O.items():
        print(k, v['n'], {a: (b.get('mse'), b.get('base'), b.get('t'), b.get('tR'), b.get('wins'), b.get('pass'), b.get('holm_p')) for a, b in v['tests'].items()}, v['bands'])
    json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
