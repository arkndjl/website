"""Tests T1 to T5 of prereg.md. Reads the frozen rows, writes results.json in this folder only."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

W, rows, sc, tr, y, cls = load()
picks = np.array([r['pick'] for r in tr])
F, p0 = draft_oof(tr, y, cls)
KEPT = FITD['kept']
R = {}


def spearman(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def tval(d):
    return float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if len(d) > 2 and d.std() > 0 else 0.0


def checks(p, q, yy, cc, pk):
    """top-64 class-out and forward readings of class-out grade p and forward grade q (q covers 2016-19 rows)"""
    top = pk <= 64; te = cc >= 2016; tt = top[te]
    return {'topMse': float(np.mean((p[top] - yy[top]) ** 2)), 'topRho': spearman(p[top], yy[top]),
            'fwdMse': float(np.mean((q - yy[te]) ** 2)), 'fwdTopMse': float(np.mean((q[tt] - yy[te][tt]) ** 2))}


def fwd(Fx, yy, cc, cols):
    X = np.array([[f[c] for c in cols] for f in Fx]); trm, te = cc <= 2015, cc >= 2016
    return np.clip(H.pred(H.ols(X[trm], yy[trm]), X[te]), 20, 80)


def gateG(Fx, yy, cc, pk, base, col):
    s0, pa = H.score(Fx, yy, cc, base); s1, pb = H.score(Fx, yy, cc, base + [col])
    d = s0 - s1
    c0 = checks(pa, fwd(Fx, yy, cc, base), yy, cc, pk); c1 = checks(pb, fwd(Fx, yy, cc, base + [col]), yy, cc, pk)
    X = np.array([[f[c] for c in base + [col]] for f in Fx]); b = H.ols(X, yy)
    o = {'mse0': round(float(s0.mean()), 3), 'mse1': round(float(s1.mean()), 3), 'gain': round(float(d.mean()), 3), 't': round(tval(d), 2),
         'wins': int((d > 0).sum()), 'of': len(d), 'coef': round(float(b[-1]), 3), 'nz': int(sum(1 for f in Fx if f[col] != 0)),
         'dTopMse': round(c1['topMse'] - c0['topMse'], 3), 'dTopRho': round(c1['topRho'] - c0['topRho'], 4),
         'dFwdMse': round(c1['fwdMse'] - c0['fwdMse'], 3), 'dFwdTopMse': round(c1['fwdTopMse'] - c0['fwdTopMse'], 3)}
    o['pass'] = bool(o['t'] >= 2 and o['wins'] >= math.ceil(len(d) * 2 / 3) and o['dTopMse'] <= 0 and o['dTopRho'] >= 0 and o['dFwdMse'] <= 0 and o['dFwdTopMse'] <= 0)
    return o


# ---- T1 birth month
def bm(r):
    b = r.get('birth')
    return (int(b[5:7]) - 6.5) / 5.5 if b else 0.0
for f, r in zip(F, tr): f['bm'] = bm(r)
R['T1'] = {'draft': gateG(F, y, cls, picks, KEPT, 'bm')}
print('T1 draft', R['T1']['draft'])
stage = {}
for k in range(1, 5):
    stage[k] = stage_oof(tr, y, cls, p0, sc, k)
sub, Fk, yk, ck, pk_ = stage[1]
for f, r in zip(Fk, sub): f['bm'] = bm(r)
R['T1']['k1'] = gateG(Fk, yk, ck, np.array([r['pick'] for r in sub]), FITD['stages']['1']['kept'], 'bm')
print('T1 k1', R['T1']['k1'])

# ---- T2 where he plays
JR = lambda l: (not H.is_pro(l)) and l not in H.CHL and H.group_of(l) != 'ncaa' and l not in ('NHL', 'AHL')
R['T2'] = {}
for k in (2, 3, 4):
    sub, Fk, yk, ck, pk_ = stage[k]
    for f, r in zip(Fk, sub):
        q = r['post'].get(k); l = H.canon(q['lg']) if q else None
        f['eur'] = int(bool(l) and H.is_pro(l) and l not in ('NHL', 'AHL'))
        f['ojr'] = int(bool(l) and JR(l))
    for c in ('eur', 'ojr'):
        R['T2'][f'k{k} {c}'] = gateG(Fk, yk, ck, np.array([r['pick'] for r in sub]), FITD['stages'][str(k)]['kept'], c)
        print('T2', k, c, R['T2'][f'k{k} {c}'])

# ---- T3 top hinge
KNOT = 55.0
def hinge(Fx, yy, cc, cols):
    X = np.array([[f[c] for c in cols] for f in Fx]); base = np.zeros(len(yy)); adj = np.zeros(len(yy)); cs_ = []
    def fitc(Xa, ya):
        b = H.ols(Xa, ya); g = np.clip(H.pred(b, Xa), 20, 80); h = np.maximum(0, g - KNOT)
        c = float((h * (ya - g)).sum() / max((h * h).sum(), 1e-9)); return b, c
    for c_ in sorted(set(cc)):
        m = cc == c_; b, c = fitc(X[~m], yy[~m]); g = np.clip(H.pred(b, X[m]), 20, 80)
        base[m] = g; adj[m] = np.clip(g + c * np.maximum(0, g - KNOT), 20, 80); cs_.append(c)
    top = base >= KNOT
    cl = [c_ for c_ in sorted(set(cc)) if (top & (cc == c_)).sum()]
    d = np.array([np.mean((base[top & (cc == c_)] - yy[top & (cc == c_)]) ** 2) - np.mean((adj[top & (cc == c_)] - yy[top & (cc == c_)]) ** 2) for c_ in cl])
    trm, te = cc <= 2015, cc >= 2016
    b, c = fitc(X[trm], yy[trm]); g = np.clip(H.pred(b, X[te]), 20, 80); ga = np.clip(g + c * np.maximum(0, g - KNOT), 20, 80)
    ft = g >= KNOT
    ball, call = fitc(X, yy)
    o = {'n_top': int(top.sum()), 'c_folds': [round(v, 3) for v in cs_], 'c_all': round(call, 3), 'top_mse0': round(float(np.mean((base[top] - yy[top]) ** 2)), 2),
         'top_mse1': round(float(np.mean((adj[top] - yy[top]) ** 2)), 2), 'top_bias0': round(float((yy[top] - base[top]).mean()), 2), 'top_bias1': round(float((yy[top] - adj[top]).mean()), 2),
         't': round(tval(d), 2), 'wins': int((d > 0).sum()), 'of': len(d), 'all_mse0': round(float(np.mean((base - yy) ** 2)), 3), 'all_mse1': round(float(np.mean((adj - yy) ** 2)), 3),
         'fwd_c': round(c, 3), 'fwd_n_top': int(ft.sum()), 'fwd_top_mse0': round(float(np.mean((g[ft] - yy[te][ft]) ** 2)), 2) if ft.sum() else None,
         'fwd_top_mse1': round(float(np.mean((ga[ft] - yy[te][ft]) ** 2)), 2) if ft.sum() else None}
    o['pass'] = bool(o['t'] >= 2 and o['wins'] >= math.ceil(len(d) * 2 / 3) and o['all_mse1'] <= o['all_mse0'] and ft.sum() and o['fwd_top_mse1'] < o['fwd_top_mse0'])
    return o
R['T3'] = {'draft': hinge(F, y, cls, KEPT)}
print('T3 draft', R['T3']['draft'])
for k in (1, 2, 3):
    sub, Fk, yk, ck, pk_ = stage[k]
    R['T3'][f'k{k}'] = hinge(Fk, yk, ck, FITD['stages'][str(k)]['kept']); print('T3', k, R['T3'][f'k{k}'])

# ---- T4 goalie odds
def logit_fit(X, t, lam=1e-3):
    b = np.zeros(X.shape[1])
    for _ in range(60):
        z = np.clip(X @ b, -30, 30); q = 1 / (1 + np.exp(-z)); w = q * (1 - q)
        b = b + np.linalg.solve(X.T @ (X * w[:, None]) + lam * np.eye(X.shape[1]), X.T @ (t - q) - lam * b)
    return b
def ll(q, t):
    q = np.clip(q, 1e-6, 1 - 1e-6); return -(t * np.log(q) + (1 - t) * np.log(1 - q))
G = np.array([float(r['G']) for r in tr]); x = p0 - 30
X0 = np.column_stack([np.ones(len(x)), x]); X1 = np.column_stack([np.ones(len(x)), x, G, G * x])
R['T4'] = {}
for nm, cut in (('p30', 30), ('p40', 40), ('p50', 50), ('p60', 60)):
    t_ = (y >= cut).astype(float); l0 = np.zeros(len(y)); l1 = np.zeros(len(y)); q1 = np.zeros(len(y)); q0 = np.zeros(len(y))
    for c_ in sorted(set(cls)):
        m = cls == c_
        q0[m] = 1 / (1 + np.exp(-(X0[m] @ logit_fit(X0[~m], t_[~m])))); q1[m] = 1 / (1 + np.exp(-(X1[m] @ logit_fit(X1[~m], t_[~m]))))
    l0, l1 = ll(q0, t_), ll(q1, t_)
    d = np.array([(l0 - l1)[cls == c_].mean() for c_ in sorted(set(cls))])
    trm, te = cls <= 2015, cls >= 2016
    f0 = ll(1 / (1 + np.exp(-(X0[te] @ logit_fit(X0[trm], t_[trm])))), t_[te]).mean(); f1 = ll(1 / (1 + np.exp(-(X1[te] @ logit_fit(X1[trm], t_[trm])))), t_[te]).mean()
    g = G > 0
    o = {'ll0': round(float(l0.mean()), 5), 'll1': round(float(l1.mean()), 5), 't': round(tval(d), 2), 'wins': int((d > 0).sum()), 'of': len(d),
         'goalie_ll0': round(float(l0[g].mean()), 4), 'goalie_ll1': round(float(l1[g].mean()), 4), 'goalie_given0': round(float(q0[g].mean()), 3), 'goalie_given1': round(float(q1[g].mean()), 3),
         'goalie_was': round(float(t_[g].mean()), 3), 'fwd_ll0': round(float(f0), 5), 'fwd_ll1': round(float(f1), 5), 'coef_all': [round(float(v), 4) for v in logit_fit(X1, t_)]}
    # goalies by grade band, given vs was
    o['goalie_bands'] = [{'band': lo, 'n': int((g & (p0 >= lo) & (p0 < lo + 5)).sum()), 'given0': round(float(q0[g & (p0 >= lo) & (p0 < lo + 5)].mean()), 3),
                          'given1': round(float(q1[g & (p0 >= lo) & (p0 < lo + 5)].mean()), 3), 'was': round(float(t_[g & (p0 >= lo) & (p0 < lo + 5)].mean()), 3)}
                         for lo in (20, 25, 30, 35) if (g & (p0 >= lo) & (p0 < lo + 5)).sum() >= 5]
    o['pass'] = bool(o['t'] >= 2 and o['wins'] >= 8 and f1 < f0)
    R['T4'][nm] = o; print('T4', nm, o)

# ---- T5 shrunk league offsets
def lg(r):
    l = H.canon((r.get('d0') or {}).get('lg') or '') if r.get('d0') else None
    if l is None: return 'no line'
    if l in ('OHL', 'WHL', 'QMJHL', 'SHL', 'Liiga'): return l
    if l in ('USHL', 'NTDP', 'USDP', 'USNTDP'): return 'USHL/NTDP'
    if l in H.NCAA or l == 'NCAA': return 'NCAA'
    if l in ('KHL', 'MHL', 'VHL'): return 'KHL/MHL/VHL'
    g_ = H.group_of(l)
    return 'Europe pro other' if g_ == 'epro' else 'NA jr A other' if g_ == 'usjr' else 'Europe jr / other'
LG = np.array([lg(r) for r in tr]); KS = 50.0
X = np.array([[f[c] for c in KEPT] for f in F])
def offs(Xa, ya, la):
    b = H.ols(Xa, ya); res = ya - np.clip(H.pred(b, Xa), 20, 80)
    return b, {g_: float(res[la == g_].sum() / ((la == g_).sum() + KS)) for g_ in set(la)}
base = np.zeros(len(y)); adj = np.zeros(len(y))
for c_ in sorted(set(cls)):
    m = cls == c_; b, o_ = offs(X[~m], y[~m], LG[~m]); g = np.clip(H.pred(b, X[m]), 20, 80)
    base[m] = g; adj[m] = np.clip(g + np.array([o_.get(v, 0.0) for v in LG[m]]), 20, 80)
d = np.array([np.mean((base[cls == c_] - y[cls == c_]) ** 2) - np.mean((adj[cls == c_] - y[cls == c_]) ** 2) for c_ in sorted(set(cls))])
trm, te = cls <= 2015, cls >= 2016
b, o_ = offs(X[trm], y[trm], LG[trm]); q0 = np.clip(H.pred(b, X[te]), 20, 80); q1 = np.clip(q0 + np.array([o_.get(v, 0.0) for v in LG[te]]), 20, 80)
c0 = checks(base, q0, y, cls, picks); c1 = checks(adj, q1, y, cls, picks)
_, oall = offs(X, y, LG)
o = {'mse0': round(float(np.mean([np.mean((base[cls == c_] - y[cls == c_]) ** 2) for c_ in sorted(set(cls))])), 3), 'gain': round(float(d.mean()), 3), 't': round(tval(d), 2), 'wins': int((d > 0).sum()), 'of': len(d),
     'dTopMse': round(c1['topMse'] - c0['topMse'], 3), 'dTopRho': round(c1['topRho'] - c0['topRho'], 4), 'dFwdMse': round(c1['fwdMse'] - c0['fwdMse'], 3),
     'dFwdTopMse': round(c1['fwdTopMse'] - c0['fwdTopMse'], 3), 'offsets_all': {k: round(v, 2) for k, v in sorted(oall.items())}, 'offsets_2008_15': {k: round(v, 2) for k, v in sorted(o_.items())}}
o['pass'] = bool(o['t'] >= 2 and o['wins'] >= 8 and o['dTopMse'] <= 0 and o['dTopRho'] >= 0 and o['dFwdMse'] <= 0 and o['dFwdTopMse'] <= 0)
R['T5'] = o; print('T5', o)
json.dump(R, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
