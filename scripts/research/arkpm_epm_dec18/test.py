#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: EPM's stat-by-stat skills (each box stat its own memory and padding, then a plus-minus formula)
as a term on pARKPM. -> data/arkpm_epm_research.json

    python3 scripts/research/arkpm_epm_dec18/test.py [project files dir]"""
import itertools, json, math, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_pxpm_research as R
import nba_xpm as X

RATES = ['fg3a', 'fg2a', 'fta', 'orb', 'drb', 'ast', 'stl', 'blk', 'tov', 'pf']
PCTS = {'fg3_pct': 'fg3a', 'fg2_pct': 'fg2a', 'ft_pct': 'fta'}
STATS = RATES + list(PCTS)
KR = (0, 50, 100, 200, 400, 800); KP = (12, 25, 50, 100, 200, 400, 800, 1600); DS = (0, .2, .35, .5, .7, .85, 1)
LIVE_W = (1.0, .35, .1); LIVE_K = 200.0
LAM = (0, .25, .5, .75, 1); WB = (0, .1, .2, .3, .5)


def load():
    """(year, pid) -> stat rows from Basketball-Reference's per-100 lines, a traded player's team rows summed.
    Attempts are in per-100 x minutes / 100, about 2.1 of them to a real attempt."""
    P = pd.read_csv(f'{R.PF}/cbb/xpm/players.csv', low_memory=False)
    P = P[~P.tm.astype(str).str.match(r'^\dTM$|^TOT$')]
    out = {}
    for (y, pid), g in P.groupby(['year', 'pid']):
        mp = float(pd.to_numeric(g.mp, errors='coerce').fillna(0).sum())
        if mp <= 0: continue
        w = pd.to_numeric(g.mp, errors='coerce').fillna(0).values
        r = {'mp': mp, 'pos': str(g.pos.iloc[0])}
        for s in RATES: r[s] = float(np.nansum(pd.to_numeric(g[f'{s}_per_poss'], errors='coerce').fillna(0).values * w) / mp)
        for s, a in PCTS.items():
            att = pd.to_numeric(g[f'{a}_per_poss'], errors='coerce').fillna(0).values * w / 100
            pc = pd.to_numeric(g[s], errors='coerce').fillna(0).values
            r['n_' + s] = float(att.sum()); r[s] = float((att * pc).sum() / att.sum()) if att.sum() > 0 else None
        out[(int(y), pid)] = r
    return out


B = load()
YEARS = sorted({y for y, _ in B})


def grp(pos): return 0 if 'G' in pos else 2 if 'C' in pos else 1


def den(r, s): return r['mp'] if s in RATES else r['n_' + s]


MU = {}
for y in YEARS:
    for s in STATS:
        for g in (0, 1, 2):
            q = [(r[s], den(r, s)) for (yy, _), r in B.items() if yy == y and grp(r['pos']) == g and r.get(s) is not None and den(r, s) > 0]
            MU[(y, s, g)] = float(np.average([a for a, _ in q], weights=[b for _, b in q]))


def table(s):
    """rows for stat s: season n, pid, value and denominator at n, n-1, n-2, mean, minutes at each, next value and denominator"""
    rows = []
    for (y, pid), r in B.items():
        v, d, m = [], [], []
        for j in (0, 1, 2):
            q = B.get((y - j, pid))
            ok = q is not None and q.get(s) is not None
            v.append(q[s] if ok else 0.0); d.append(den(q, s) if ok else 0.0); m.append(q['mp'] if ok else 0.0)
        nx = B.get((y + 1, pid)); okn = nx is not None and nx.get(s) is not None and den(nx, s) > 0
        age = (R.S.get(y, {'p': {}})['p'].get(pid) or {}).get('age')
        rows.append((y, pid, *v, *d, *m, MU[(y, s, grp(r['pos']))], nx[s] if okn else np.nan, den(nx, s) if okn else 0.0, age if age else np.nan))
    df = pd.DataFrame(rows, columns=['y', 'pid', 'v0', 'v1', 'v2', 'd0', 'd1', 'd2', 'm0', 'm1', 'm2', 'mu', 'nx', 'dn', 'age'])
    return df


T = {s: table(s) for s in STATS}
A = {s: {c: T[s][c].values for c in T[s].columns if c != 'pid'} for s in STATS}


def proj(s, k, d):
    a = A[s]; w = (1.0, d, d * d)
    num = k * a['mu'] + sum(w[j] * a[f'd{j}'] * a[f'v{j}'] for j in range(3)); dn = k + sum(w[j] * a[f'd{j}'] for j in range(3))
    return np.where(dn > 0, num / np.where(dn > 0, dn, 1), a['mu'])


def proj_live(s):
    """the stat projected as pARKPM projects the finished metric: seasons 1 / .35 / .1 by minutes, 200 minutes of padding"""
    a = A[s]
    wd = sum(LIVE_W[j] * a[f'd{j}'] for j in range(3)); wm = sum(LIVE_W[j] * a[f'm{j}'] for j in range(3))
    k = LIVE_K * np.where(wm > 0, wd / np.where(wm > 0, wm, 1), 0)
    num = k * a['mu'] + sum(LIVE_W[j] * a[f'd{j}'] * a[f'v{j}'] for j in range(3)); dn = k + wd
    return np.where(dn > 0, num / np.where(dn > 0, dn, 1), a['mu'])


PJ = {s: {(k, d): proj(s, k, d) for k in (KR if s in RATES else KP) for d in DS} for s in STATS}
PL = {s: proj_live(s) for s in STATS}
ERR = {s: {g: A[s]['dn'] * (np.nan_to_num(p - A[s]['nx'])) ** 2 for g, p in PJ[s].items()} for s in STATS}


def pick(s, hold):
    a = A[s]; m = (a['dn'] > 0) & (a['y'] != hold) & (a['y'] >= 2011)
    return min(PJ[s], key=lambda g: ERR[s][g][m].sum())


def agefit(s, g, hold):
    a = A[s]; m = (a['dn'] > 0) & (a['y'] != hold) & (a['y'] >= 2011) & ~np.isnan(a['age'])
    ag = np.clip(a['age'][m], 20, 36) - 27; Xm = np.c_[np.ones(m.sum()), ag, ag ** 2]; w = a['dn'][m]
    b = np.linalg.solve(Xm.T @ (Xm * w[:, None]), Xm.T @ (w * (a['nx'][m] - PJ[s][g][m])))
    ag = np.clip(np.nan_to_num(a['age'], nan=27), 20, 36) - 27
    return b[0] + b[1] * ag + b[2] * ag ** 2, b


def feats(v):
    """stat arrays -> plus-minus columns: makes and attempts from three ranges, seven other rates"""
    return np.c_[v['fg3a'] * v['fg3_pct'], v['fg3a'], v['fg2a'] * v['fg2_pct'], v['fg2a'], v['fta'] * v['ft_pct'], v['fta'],
                 v['orb'], v['drb'], v['ast'], v['stl'], v['blk'], v['tov'], v['pf']]


IDX = {(int(y), pid): i for i, (y, pid) in enumerate(zip(T['fg3a'].y, T['fg3a'].pid))}
ACT = {s: np.array([B[k].get(s) if B[k].get(s) is not None else MU[(k[0], s, grp(B[k]['pos']))] for k in IDX]) for s in STATS}
KEYS = list(IDX)
YR = np.array([k[0] for k in KEYS])
TGT = np.full((len(KEYS), 2), np.nan); MPW = np.zeros(len(KEYS))
for i, (y, pid) in enumerate(KEYS):
    p = R.S.get(y, {'p': {}})['p'].get(pid)
    if p and p['mp'] >= 500: TGT[i] = (p['oxpm'], X.dboard(p)); MPW[i] = p['mp']
FA = feats(ACT)


def spm(hold):
    """ridge by side on same-season lines, every season but the one after the held-out pair; alpha picked odd against even"""
    m = ~np.isnan(TGT[:, 0]) & (YR != hold + 1)
    mu = np.average(FA[m], axis=0, weights=MPW[m]); sd = np.sqrt(np.average((FA[m] - mu) ** 2, axis=0, weights=MPW[m]))
    Z = (FA - mu) / sd

    def fit(mm, al):
        Xm = np.c_[np.ones(mm.sum()), Z[mm]]; w = MPW[mm]; P_ = np.eye(Xm.shape[1]) * al * w.mean(); P_[0, 0] = 0
        return np.linalg.solve(Xm.T @ (Xm * w[:, None]) + P_, Xm.T @ (TGT[mm] * w[:, None]))
    def loss(al):
        e = 0
        for a_, b_ in ((0, 1), (1, 0)):
            b = fit(m & (YR % 2 == a_), al); mm = m & (YR % 2 == b_)
            e += (MPW[mm, None] * (np.c_[np.ones(mm.sum()), Z[mm]] @ b - TGT[mm]) ** 2).sum()
        return e
    al = min((0, 1, 10, 50, 200), key=loss); b = fit(m, al)
    return (lambda F: np.c_[np.ones(len(F)), (F - mu) / sd] @ b), al


def live(n): return {pid: (p['soxpm'], p['sdxpm']) for pid, p in R.S[n]['p'].items() if p.get('soxpm') is not None}


def tot(v): return {pid: a + b for pid, (a, b) in v.items()}


def fold(hold, age=False):
    """the held-out pair's term arrays: SPM(skills) - SPM(live-style), SPM(skills), by row of KEYS"""
    pk = {s: pick(s, hold) for s in STATS}
    sk = {s: PJ[s][pk[s]].copy() for s in STATS}; ab = {}
    if age:
        for s in PCTS: adj, b = agefit(s, pk[s], hold); sk[s] = sk[s] + adj; ab[s] = [round(float(x), 5) for x in b]
    f, al = spm(hold)
    S1 = f(feats(sk)); S0 = f(feats(PL))
    return S1 - S0, S1, {'k_d': {s: list(pk[s]) for s in STATS}, 'alpha': al, 'age': ab}


def with_term(n, D, lo, ld):
    out = {}
    for pid, (a, b) in live(n).items():
        i = IDX.get((n, pid))
        out[pid] = (a + lo * D[i, 0], b + ld * D[i, 1]) if i is not None else (a, b)
    return out


def with_blend(n, S1, wo, wd):
    out = {}
    for pid, (a, b) in live(n).items():
        i = IDX.get((n, pid)); p = R.S[n]['p'][pid]
        if i is None or p.get('sxn') is None: out[pid] = (a, b); continue
        ag = p['sxpm'] - p['sxn']
        out[pid] = (a + wo * (S1[i, 0] + .75 * ag - a), b + wd * (S1[i, 1] + .25 * ag - b))
    return out


def main():
    base_p = {n: R.pl_rows(tot(live(n)), n) for n in R.PLPAIRS}; base_t = {n: R.team_rows(tot(live(n)), n) for n in R.TEAMPAIRS}
    rng = np.random.default_rng(0); bk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in bk]); bb = boot(base_t)
    res = {'base': {'player': round(R.rmse(sum(base_p.values(), [])), 4), 'team': round(R.r2(sum(base_t.values(), [])), 4)}, 'tests': {}}
    print('live pARKPM', res['base'], flush=True)
    for name, age, kind in (('skills', False, 'term'), ('skills_age', True, 'term'), ('blend', False, 'blend')):
        G = list(itertools.product(LAM, LAM)) if kind == 'term' else list(itertools.product(WB, WB))
        ph, th, picks, info = {}, {}, {}, {}
        for h in R.PLPAIRS:
            D, S1, inf = fold(h, age); src = D if kind == 'term' else S1; mk = with_term if kind == 'term' else with_blend
            g = min(G, key=lambda g: R.rmse(sum((R.pl_rows(tot(mk(n, src, *g)), n) for n in R.PLPAIRS if n != h), [])))
            v = tot(mk(h, src, *g)); ph[h] = R.pl_rows(v, h); picks[h] = list(g); info[h] = inf
            if h in R.TEAMPAIRS: th[h] = R.team_rows(v, h)
            print(name, h, g, flush=True)
        a = {n: R.rmse(ph[n]) for n in R.PLPAIRS}; b = {n: R.rmse(base_p[n]) for n in R.PLPAIRS}
        d = np.array([a[n] - b[n] for n in R.PLPAIRS]); t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if d.std() > 0 else 0.0
        nb = boot(th)
        o = {'player': round(R.rmse(sum(ph.values(), [])), 4), 'playerT': round(t, 2), 'playerBetter': int((d < 0).sum()),
             'team': round(R.r2(sum(th.values(), [])), 4), 'teamP': round(float((nb > bb).mean()), 3),
             'teamPairsBetter': int(sum(R.r2(th[n]) > R.r2(base_t[n]) for n in R.TEAMPAIRS)),
             'picks': {str(k): v for k, v in picks.items()}, 'stat': info[R.PLPAIRS[-1]]}
        o['pass'] = bool(t <= -2 and o['teamP'] >= .9); res['tests'][name] = o
        print(name, {k: v for k, v in o.items() if k not in ('picks', 'stat')}, flush=True)
    # each stat's own memory, every pair in (descriptive): k in real attempts for the percentages
    full = {s: pick(s, None) for s in STATS}
    res['stats'] = {s: {'k': full[s][0] if s in RATES else round(full[s][0] * 2.1), 'unit': 'minutes' if s in RATES else 'attempts', 'd': full[s][1],
                        'rmse': round(float(np.sqrt(ERR[s][full[s]][(A[s]['dn'] > 0) & (A[s]['y'] >= 2011)].sum() / A[s]['dn'][(A[s]['dn'] > 0) & (A[s]['y'] >= 2011)].sum())), 4),
                        'rmseLive': round(float(np.sqrt((A[s]['dn'] * np.nan_to_num(PL[s] - A[s]['nx']) ** 2)[(A[s]['dn'] > 0) & (A[s]['y'] >= 2011)].sum() / A[s]['dn'][(A[s]['dn'] > 0) & (A[s]['y'] >= 2011)].sum())), 4)}
                    for s in STATS}
    print(json.dumps(res['stats'], indent=0))
    json.dump(res, open(os.path.join(ROOT, 'data', 'arkpm_epm_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
