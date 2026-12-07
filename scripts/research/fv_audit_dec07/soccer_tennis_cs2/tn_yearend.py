"""Registered retest tennis_year_end (prereg.md part A): gluck, gapmx, recency h=4, WTA age top slope, ATP tree forward.
    python3 tn_yearend.py  -> tn_yearend.json in this folder"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tn_common as C  # noqa: E402

T = C.T
B, ROWS, D, NOTES = C.load()
OUT = {'notes': NOTES, 'folds': list(C.NEW_COHORTS)}


def one(g):
    g = np.asarray(g, float)
    t = g.mean() / (g.std(ddof=1) / math.sqrt(len(g)))
    return float(t), float(stats.t.sf(t, len(g) - 1))


# ---------------------------------------------------------------- 1, 2: gluck, gapmx (Nov 1 forms)
def nov01_features():
    """the Nov 1 script's own functions (source run up to its results loop), on the October rows only"""
    src = open(os.path.join(C.ROOT, 'scripts', 'research', 'tn_drivers_nov01.py')).read()
    src = src[:src.index('\nres = {}\n')]
    argv = sys.argv
    sys.argv = ['x']
    ns = {'__file__': os.path.join(C.ROOT, 'scripts', 'research', 'tn_drivers_nov01.py'), '__name__': 'nov01'}
    exec(compile(src, 'tn_drivers_nov01.py', 'exec'), ns)
    sys.argv = argv
    ns['rows'] = {t: D[t]['X'] for t in T.TOURS}      # October rows, births 1979-98, in the harness order
    out = {}
    for tour in T.TOURS:
        X, E, _ = ns['extra'](tour)
        assert (X.pid.values == D[tour]['X'].pid.values).all() and (X.season.values == D[tour]['X'].season.values).all()
        Fn = ns['design_new'](E, tour)
        out[tour] = Fn[['gluck', 'gapmx']].reset_index(drop=True)
    return out


NEW = nov01_features()
OUT['drivers'] = {}
for tour in T.TOURS:
    d = D[tour]
    F = pd.concat([d['F'], NEW[tour]], axis=1)
    y, pos, by, se, kept = d['y'], d['pos'], d['by'], d['season'], d['kept']
    E0 = T.loso(F, y, pos, by, kept)[2]
    m0 = T.fold_mse(E0, y, by)
    f0 = T.forward(F, y, pos, by, se, kept)
    t0 = C.top50(E0, y, se)
    OUT['drivers'][tour] = {'_base': dict(mse=round(float(np.mean((E0 - y) ** 2)), 3), top50=round(t0, 3),
                                          fwdMse=round(f0[0], 3), fwdTop50=round(f0[1], 3), n=int(len(y)))}
    # the 19 old folds alone (the Nov 1 sample with the patched 2026 season), for reference
    old = by <= 1997
    for c in ('gluck', 'gapmx'):
        cols = kept + [c]
        E1 = T.loso(F, y, pos, by, cols)[2]
        m1 = T.fold_mse(E1, y, by)
        g = m0 - m1
        t, p = one(g)
        f1 = T.forward(F, y, pos, by, se, cols)
        bl, bo = T.hurdle(F, y, pos, cols, np.ones(len(F), bool))
        E0o = T.loso(F[old].reset_index(drop=True), y[old], pos[old], by[old], kept)[2]
        E1o = T.loso(F[old].reset_index(drop=True), y[old], pos[old], by[old], cols)[2]
        go = T.fold_mse(E0o, y[old], by[old]) - T.fold_mse(E1o, y[old], by[old])
        r = dict(gain=round(float(g.mean()), 4), t=round(t, 2), p=round(p, 4), wins=int((g > 0).sum()), of=len(g),
                 gain1998=round(float(g[-1]), 4), top50=round(C.top50(E1, y, se) - t0, 3),
                 fwdMse=round(f0[0] - f1[0], 4), fwdTop50=round(f1[1] - f0[1], 3),
                 coefL=round(float(bl[-1]), 3), coefO=round(float(bo[-1]), 3),
                 old19=dict(t=round(one(go)[0], 2), wins=int((go > 0).sum())))
        r['gate'] = bool(r['t'] >= 2 and r['wins'] >= 13 and r['fwdTop50'] >= 0)
        OUT['drivers'][tour][c] = r
        print(tour, c, r, flush=True)

# ---------------------------------------------------------------- 3: recency h = 4 (Nov 7 form, fixed h)
sys.path.insert(0, '/mnt/project-files/fv/sweep-nov07/scripts')
from recency import walk  # noqa: E402


def wlogit(X, y, w, l2=1e-3, it=40):
    b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        H = X.T @ (X * (w * p * (1 - p) + 1e-9)[:, None]) + l2 * np.eye(len(b))
        dd = np.linalg.solve(H, X.T @ (w * (y - p)) - l2 * b)
        b += dd
        if np.abs(dd).max() < 1e-8:
            break
    return b


OUT['recency_h4'] = {}
for tour in T.TOURS:
    d = D[tour]
    y, pos, by, se, kept = d['y'], d['pos'], d['by'], d['season'], d['kept']
    Xa = np.column_stack([np.ones(len(y)), d['F'][kept].values])

    def fp(a, b, w):
        bl = wlogit(Xa[a], pos[a].astype(float), w)
        m = pos[a]
        A = Xa[a][m]
        sw = np.sqrt(w[m])
        bo = np.linalg.lstsq(A * sw[:, None], y[a][m] * sw, rcond=None)[0]
        p = 1 / (1 + np.exp(-np.clip(Xa[b] @ bl, -30, 30)))
        return (1 - p) * 20 + p * (Xa[b] @ bo)
    Tg = list(range(1987, 1999))
    R1 = walk(fp, by, Tg, lambda m: 4)
    R0 = walk(fp, by, Tg, lambda m: math.inf)
    p0 = np.full(len(y), np.nan)
    p1 = p0.copy()
    g = []
    for c in Tg:
        m = by == c
        p0[m], p1[m] = R0[c][1], R1[c][1]
        g.append(np.mean((p0[m] - y[m]) ** 2) - np.mean((p1[m] - y[m]) ** 2))
    msk = ~np.isnan(p0)
    t, p = one(g)
    t11, p11 = one(g[:-1])
    r = dict(gain=round(float(np.mean(g)), 4), t=round(t, 2), p=round(p, 4), wins=int(sum(x > 0 for x in g)), of=len(g),
             gain1998=round(float(g[-1]), 4), old11=dict(t=round(t11, 2), p=round(p11, 4)),
             top50=[round(C.top50(p0[msk], y[msk], se[msk]), 3), round(C.top50(p1[msk], y[msk], se[msk]), 3)],
             byTarget=[round(float(x), 3) for x in g])
    r['gate'] = bool(r['t'] >= 2 and r['top50'][1] >= r['top50'][0])
    OUT['recency_h4'][tour] = r
    print(tour, 'recency_h4', r, flush=True)


# ---------------------------------------------------------------- 4: WTA age-dependent top slope (Nov 4 T1)
def heads_lobo(F, y, pos, by, kept, years):
    m = np.isin(by, years)
    P, MU = np.zeros(len(y)), np.zeros(len(y))
    for b in years:
        te = by == b
        bl, bo = T.hurdle(F, y, pos, kept, m & ~te)
        P[te], MU[te] = T.hpred(F[te], kept, bl, bo)
    edges, q = T.resid_bands(MU[m], y[m], pos[m])
    h = np.zeros(len(y))
    h[m] = T.dist(P[m], MU[m], edges, q)[0]
    return h, edges, q


def rdesign(head, age):
    h = np.maximum(head - 40, 0)
    return np.column_stack([h, h * np.clip(21 - age, 0, 5)])


def slope_test(tour):
    d = D[tour]
    F, y, pos, by, kept, X = d['F'], d['y'], d['pos'], d['by'], d['kept'], d['X']
    age = X.age.values
    yrs = np.unique(by)
    head, _, _ = heads_lobo(F, y, pos, by, kept, yrs)
    new = head.copy()
    coefs = []
    for b in yrs:
        inner = yrs[yrs != b]
        hi, _, _ = heads_lobo(F, y, pos, by, kept, inner)
        m = np.isin(by, inner)
        c = np.linalg.lstsq(rdesign(hi[m], age[m]), y[m] - hi[m], rcond=None)[0]
        coefs.append(c)
        te = by == b
        new[te] = np.clip(head[te] + rdesign(head[te], age[te]) @ c, 20, 80)
    e0, e1 = (head - y) ** 2, (new - y) ** 2
    g = np.array([e0[by == b].mean() - e1[by == b].mean() for b in yrs])
    t, p = one(g)
    r = dict(mse=[round(float(e0.mean()), 4), round(float(e1.mean()), 4)], gain=round(float(g.mean()), 4), t=round(t, 2),
             p=round(p, 4), wins=int((g > 0).sum()), of=len(g), gain1998=round(float(g[-1]), 4),
             coefMean=np.round(np.mean(coefs, 0), 4).tolist(),
             top50real=[round(C.top50(head, y, d['season']), 2), round(C.top50(new, y, d['season']), 2)])
    r['gate'] = bool(r['t'] >= 2)
    return r, head


OUT['wta_age_top_slope'], HEAD_W = slope_test('wta')
print('wta_age_top_slope', OUT['wta_age_top_slope'], flush=True)

# ---------------------------------------------------------------- 5: ATP tree blend, forward
d = D['atp']
F, y, pos, by, se, kept, X = d['F'], d['y'], d['pos'], d['by'], d['season'], d['kept'], d['X']
gc = T.tree_cols(F)
G = F[gc].values


def fwd_blend(target, upto):
    tr, te = by <= upto, by == target
    bl, bo = T.hurdle(F, y, pos, kept, tr)
    p, mu = T.hpred(F[te], kept, bl, bo)
    lin = (1 - p) * 20 + p * mu
    tree = np.clip(T.tree_fit(G[tr], y[tr]).predict(G[te]), 20, 80)
    bl_ = np.clip(lin + T.TREE_W * (tree - lin), 20, 80)
    return lin, bl_, tree


lin, bld, tree = fwd_blend(1998, 1997)
te = by == 1998
dlt = pd.Series((lin - y[te]) ** 2 - (bld - y[te]) ** 2).groupby(X.pid.values[te]).mean()
t, p = one(dlt.values)
o0, o1 = np.argsort(-lin), np.argsort(-bld)
top = lambda o: float(pd.Series(y[te][o]).groupby(se[te][o]).head(50).mean())  # noqa: E731
r = dict(n=int(te.sum()), players=int(len(dlt)), mse=[round(float(np.mean((lin - y[te]) ** 2)), 3), round(float(np.mean((bld - y[te]) ** 2)), 3)],
         mseTree=round(float(np.mean((tree - y[te]) ** 2)), 3), t=round(t, 2), p=round(p, 4), top50=[round(top(o0), 2), round(top(o1), 2)],
         top40mse=[round(float(np.mean((lin - y[te])[lin >= 40] ** 2)), 2), round(float(np.mean((bld - y[te])[lin >= 40] ** 2)), 2)])
wf = []
for c in range(1994, 1999):
    a, b_, _ = fwd_blend(c, c - 1)
    m = by == c
    wf.append(round(float(np.mean((a - y[m]) ** 2) - np.mean((b_ - y[m]) ** 2)), 3))
r['walk1994_98'] = wf
r['gate'] = bool(r['t'] >= 2)
OUT['atp_tree_forward'] = r
print('atp_tree_forward', r, flush=True)

# ---------------------------------------------------------------- Holm
ps = []
for tour in T.TOURS:
    for c in ('gluck', 'gapmx'):
        ps.append((f'{c}_{tour}', OUT['drivers'][tour][c]['p'], OUT['drivers'][tour][c]['gate']))
    ps.append((f'recency_h4_{tour}', OUT['recency_h4'][tour]['p'], OUT['recency_h4'][tour]['gate']))
ps.append(('wta_age_top_slope', OUT['wta_age_top_slope']['p'], OUT['wta_age_top_slope']['gate']))
ps.append(('atp_tree_forward', OUT['atp_tree_forward']['p'], OUT['atp_tree_forward']['gate']))


def holm(items):
    items = sorted(items, key=lambda x: x[1])
    ok, out = True, {}
    for j, (k, p, gate) in enumerate(items):
        a = .05 / (len(items) - j)
        ok = ok and p <= a
        out[k] = dict(p=p, alpha=round(a, 5), holm=bool(ok), ownGate=bool(gate), ships=bool(ok and gate))
    return out


OUT['holm8'] = holm(ps)
best = {}
for k, p, gate in ps:
    key = k.rsplit('_', 1)[0] if k.endswith(('_atp', '_wta')) else k
    if key not in best or p < best[key][1]:
        best[key] = (k, p, gate)
OUT['holm5'] = holm(list(best.values()))
print(json.dumps(OUT['holm8'], indent=1))
print(json.dumps(OUT['holm5'], indent=1))

# ---------------------------------------------------------------- calibration diagnostics (part C): birth-year-out grades
OUT['calib'] = {}
for tour in T.TOURS:
    d = D[tour]
    F, y, pos, by, se, kept, X = d['F'], d['y'], d['pos'], d['by'], d['season'], d['kept'], d['X']
    P, MU, E = T.loso(F, y, pos, by, kept)
    old = by <= 1997
    # 1998 as a true forward cohort: fit on 1979-97 only
    bl, bo = T.hurdle(F, y, pos, kept, old)
    p98, mu98 = T.hpred(F[~old], kept, bl, bo)
    Ef = E.copy()
    Ef[~old] = (1 - p98) * 20 + p98 * mu98
    A = pd.DataFrame(dict(g=Ef, y=y, by=by, age=X.age.values, pid=X.pid.values, season=se, rk=X['rank'].values))

    def cut(m, key=None):
        s = A[m]
        if not len(s):
            return None
        dd = (s.y - s.g).groupby(s.pid).mean()
        se_ = dd.std(ddof=1) / math.sqrt(len(dd)) if len(dd) > 1 else float('nan')
        return dict(n=int(len(s)), players=int(len(dd)), given=round(float(s.g.mean()), 2), became=round(float(s.y.mean()), 2),
                    diff=round(float((s.y - s.g).mean()), 2), tPlayers=round(float(dd.mean() / se_), 2) if se_ == se_ and se_ > 0 else None,
                    p40=round(float((s.y >= 40).mean()), 3), p50=round(float((s.y >= 50).mean()), 3), p60=round(float((s.y >= 60).mean()), 3))
    bands = [(20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50), (50, 55), (55, 60), (60, 81)]
    cal = {'bands_1979_97': {f'{a}-{b}': cut((A.by <= 1997) & (A.g >= a) & (A.g < b)) for a, b in bands},
           'bands_1998_fwd': {f'{a}-{b}': cut((A.by == 1998) & (A.g >= a) & (A.g < b)) for a, b in [(20, 30), (30, 40), (40, 50), (50, 81)]},
           'age40plus': {f'{a}-{b}': cut((A.by <= 1997) & (A.g >= 40) & (A.age >= a) & (A.age < b)) for a, b in [(14, 17), (17, 18), (18, 19), (19, 20), (20, 21), (21, 22)]},
           'ageAll': {f'{a}-{b}': cut((A.by <= 1997) & (A.age >= a) & (A.age < b)) for a, b in [(14, 17), (17, 18), (18, 19), (19, 20), (20, 21), (21, 22)]},
           'birth40plus': {f'{a}-{b}': cut((A.g >= 40) & (A.by >= a) & (A.by <= b)) for a, b in [(1979, 1983), (1984, 1988), (1989, 1993), (1994, 1997), (1998, 1998)]},
           'birthAll': {f'{a}-{b}': cut((A.by >= a) & (A.by <= b)) for a, b in [(1979, 1983), (1984, 1988), (1989, 1993), (1994, 1997), (1998, 1998)]},
           'top50bySeasonGroup': {}}
    for a, b in [(1996, 2001), (2002, 2007), (2008, 2013), (2014, 2019)]:
        s = A[(A.season >= a) & (A.season <= b)].sort_values('g', ascending=False).groupby('season').head(50)
        cal['top50bySeasonGroup'][f'{a}-{b}'] = dict(n=int(len(s)), given=round(float(s.g.mean()), 2), became=round(float(s.y.mean()), 2))
    # slope of outcome on grade
    for nm, m in (('slope_1979_97', A.by <= 1997), ('slope_1998_fwd', A.by == 1998)):
        s = A[m]
        cal[nm] = round(float(np.polyfit(s.g, s.y, 1)[0]), 3)
    # rarity realised per birth year: how many players per cohort reach each rung (the ladder says 13, 7, 2 per birth year)
    pl = A.sort_values('y', ascending=False).drop_duplicates('pid')
    cal['perBirthYear'] = {str(k): dict(n40=int((v.y >= 40).sum()), n50=int((v.y >= 50).sum()), n60=int((v.y >= 60).sum()), max=round(float(v.y.max()), 1))
                           for k, v in pl.groupby('by') if k >= 1990}
    OUT['calib'][tour] = cal

json.dump(OUT, open(os.path.join(HERE, 'tn_yearend.json'), 'w'), indent=1, default=float)
print('wrote tn_yearend.json')
