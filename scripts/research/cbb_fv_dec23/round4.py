#!/usr/bin/env python3
"""Round 4 (prereg.md): stage forms that keep the top of the board. Needs /tmp/r3.pkl (round3.py). -> round4.json"""
import json, os, pickle, sys
import numpy as np
from multiprocessing import Pool
import round3 as R3, stage as G, confirm as CF
K, F, A = R3.K, R3.F, R3.A
KNEE = 30.0


def hinge(e):
    k = KNEE - 20 + .25; return np.where(e <= KNEE, G.lg(e), np.log(k) + (np.asarray(e, float) - KNEE) / k)


G.FORMS.update(D1=lambda e, lr, on: [e, G.lg(e), lr], D2=lambda e, lr, on: [np.sqrt(np.maximum(e - 20, 0)), lr], D4=lambda e, lr, on: [hinge(e), lr],
               D3=lambda e, lr, on: [G.lg(e), e, lr])
_fit, _at = G.fit_stage, G.at


def fit_stage(form, e, lr, on, y, cls):
    if form != 'D3': return _fit(form, e, lr, on, y, cls)
    a, b = _fit('B1', e, lr, on, y, cls), _fit('base', e, lr, on, y, cls)
    o = {k: (a[k], b[k]) for k in list(range(5)) + ['full']}; o['lam'] = a['lam'][:2] + b['lam'][2:]; return o


def at(form, m, e, lr, on):
    if form != 'D3': return _at(form, m, e, lr, on)
    lr = np.maximum(lr, F.CONS_FILL); pa = F.predict(m[0], G.des('B1', e, lr, on))[1]; mb = m[1]
    Z = mb['std'](G.des('base', e, lr, on)); C = 1 / (1 + np.exp(-np.clip(np.hstack([np.ones((len(Z), 1)), Z]) @ np.array(mb['w']).T, -30, 30)))
    P = np.column_stack([pa[:, 0], pa[:, 1], pa[:, 1] * C[:, 2], pa[:, 1] * C[:, 2] * C[:, 3]]); return F.expected(P)


G.fit_stage, G.at = fit_stage, at
TOPS = (300, 100, 25, 10, 5)


def one(a):
    s, f = a; E, D = pickle.load(open('/tmp/r3.pkl', 'rb')); c = R3.chain(D, f, *E[s]); D0 = {k: D[k] for k in ('cal', 'fwd')}
    return c, CF.headline(D0, c[0])


def top5(c, H, D):
    out = {}
    for rd in ('pre', 'june'):
        g, r = [], []
        for era, key in (('cal', 'out'), ('fwd', 'outh')):
            rows = D[era]['rows']; y = A[key][rows].astype(float); yr = A['y'][rows]
            for Y in np.unique(yr):
                m = np.where((yr == Y) & ~np.isnan(y))[0]
                for t in range(len(H[era, rd])):
                    o = m[np.argsort(-c[0][era, rd][t, m], kind='stable')[:5]]; g.append(H[era, rd][t, o].mean()); r.append(y[o].mean())
        out[rd] = [round(float(np.mean(g)), 1), round(float(np.mean(r)), 1)]
    return out


if __name__ == '__main__':
    arms = [('base', 'base')] + ([('base', f) for f in ('B1', 'D1', 'D2', 'D3', 'D4')] if '--alone' in sys.argv else [('S1', f) for f in ('base', 'B1', 'D1', 'D2', 'D3', 'D4')])
    with Pool(4) as p: res = dict(zip(arms, p.map(one, arms, chunksize=1)))
    E, D = pickle.load(open('/tmp/r3.pkl', 'rb')); D0 = {k: D[k] for k in ('cal', 'fwd')}; b, hb = res[arms[0]]; OUT = {'base': {'top5': top5(b, hb, D0)}}
    print('base top five headline / became', OUT['base'])
    for a in arms[1:]:
        c, hc = res[a]; o = {}
        for nm, x, y in (('own', c, b), ('headline', (c[0], hc), (b[0], hb))):
            q = G.compare(A, D0, x, y, TOPS); o[nm] = {f'{rd}{n}': R3.eleven(q, rd, n) for rd in ('pre', 'june') for n in TOPS}
        o['fresh'] = CF.fresh(D, c, b); o['top5'] = top5(c, hc, D0); OUT[' '.join(a)] = o; print('\n==', a)
        for k in ('own', 'headline'): print(' ', k, {q: v[:3:2] + (v[3],) if False else (v[0], f'{v[1]}/{v[2]}', v[3]) for q, v in o[k].items()})
        print('  fresh', {k: (v['t'], v.get('mse', v.get('v'))) for k, v in o['fresh'].items()}); print('  top5', o['top5'])
    json.dump(OUT, open(os.path.join(G.HERE, 'round5.json' if '--alone' in sys.argv else 'round4.json'), 'w'), indent=1)
