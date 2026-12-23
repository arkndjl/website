#!/usr/bin/env python3
"""Round 6 (prereg.md): the new stage under the preseason map, the shipped stage under the season-end map, blended by minutes.
Needs /tmp/r3.pkl (round3.py) and /tmp/rc.pkl.gz (role_change_nov23's dated scores). -> round6.json"""
import gzip, json, os, pickle, sys
import numpy as np
from multiprocessing import Pool
import round4 as R4, round3 as R3, stage as G, confirm as CF
K, F, A, S, TA = R3.K, R3.F, R3.A, R3.S, CF.TA
DATES = (('12/1', 1, (12, 1)), ('1/1', 3, (1, 1)), ('2/1', 5, (2, 1)))
E3, D = pickle.load(open('/tmp/r3.pkl', 'rb')); EB = E3['base']; EP = EB[0][R3.IX]; P = R3.P; CLS = R3.CLS; FOLD = R3.FOLD; TOPS = R4.TOPS


def dated():
    r = pickle.load(gzip.open('/tmp/rc.pkl.gz', 'rb')); at = {(str(p), int(y)): i for i, (p, y) in enumerate(zip(A['pid'], A['y']))}
    ix = np.array([at.get((str(p), int(y)), -1) for p, y in zip(r['pid'], r['meta']['y'])]); out = {}; rng = np.random.default_rng(7)
    rows = np.concatenate([D['cal']['rows'], D['fwd']['rows']])
    for nm, j, md in DATES:
        m = r['J'] == j; i = ix[r['I'][m]]; ok = i >= 0; e = np.full(A['n'], np.nan); n = np.zeros(A['n']); e[i[ok]] = r['e_proj'][m][ok]; n[i[ok]] = r['N'][m][ok]
        w = np.where(np.isnan(e), 0, K.blend_w(n, A['new'])); b = (1 - w) * EP + w * np.nan_to_num(e); LR = np.full((S.SIMS, len(rows)), np.nan); pr = K.nc_pairs(md)
        for s in range(S.SIMS):
            for y in np.unique(A['y'][rows]):
                q = np.where(A['y'][rows] == y)[0]; LR[s, q] = K.sim_board(rng, b[rows[q]], A['lr_june'][rows[q]], *pr[:3])
        out[nm] = {'rows': rows, 'e': b[rows], 'w': w[rows], 'lr': LR}
    return out


def stage_fit(form):
    hd = [i for i, r in enumerate(P) if r['hard']]; lr = np.array([P[i]['lr'] for i in hd])
    return G.fit_stage(form, EB[0][hd], lr, (lr != F.CONS_FILL).astype(float), np.array([P[i]['y'] for i in hd], float), CLS[hd])


def run(st, rows, e, LR, att):
    fo = FOLD[rows]; E = np.zeros(LR.shape)
    for k in range(5):
        f = fo == k
        for s in range(len(LR)): E[s, f] = G.board_e(st[0], st[1][k], e[f], LR[s, f], att)
    return E


def job(form):
    """every reading's stage score, and the form's maps (one a held-out season, and all of 2010-16)"""
    st = (form, stage_fit(form)); T = pickle.load(open('/tmp/r6d.pkl', 'rb')); o = {}
    rc, rf = D['cal']['rows'], D['fwd']['rows']; rows = np.concatenate([rc, rf]); yr = A['y'][rows]; cal = yr <= 2016
    lr = np.concatenate([D['cal']['lr'], D['fwd']['lr']], 1); w = K.blend_w(A['full_n'][rows], A['new'][rows]); ej = (1 - w) * EP[rows] + w * EB[1][rows]
    o['pre'] = run(st, rows, EP[rows], lr, K.C0['att']); o['june'] = run(st, rows, ej, A['lr_june'][rows][None], S.ATT_JUNE)
    for nm in T: o[nm] = run(st, rows, T[nm]['e'], T[nm]['lr'], K.C0['att'])
    maps = {}
    for rd in ('pre', 'june'):
        for Y in list(K.BOARD_Y) + [0]: t = cal & (yr != Y); maps[rd, Y] = F.emap_cal(TA.rows_for(A, rows[t]), o[rd][:, t])
    g = {}
    for rd in o:
        for mp in ('pre', 'june'):
            z = np.zeros(o[rd].shape)
            for Y in list(K.BOARD_Y) + [0]: t = yr == Y if Y else ~cal; z[:, t] = K.gmap(maps[mp, Y], o[rd][:, t])
            g[rd, mp] = z
    e = np.arange(20, 60, .25); mono = min(np.diff(G.at(form, st[1]['full'], e, np.full(len(e), l), 1.0)).min() for l in -np.log([1, 3, 10, 30, 60, 100, 150]))
    return g, float(mono)


def comp(hb, ha, yr, y):
    out = {}
    for n in TOPS:
        d, lv, rz = [], [], []
        for Y in np.unique(yr):
            m = np.where((yr == Y) & ~np.isnan(y))[0]; q = []
            for s in range(len(hb)):
                a, b = (m[np.argsort(-h[s, m], kind='stable')[:n]] for h in (ha, hb)); u = np.union1d(a, b)
                q.append((((hb[s, u] - y[u]) ** 2).mean(), ((ha[s, u] - y[u]) ** 2).mean(), hb[s, b].mean(), y[b].mean(), ha[s, a].mean(), y[a].mean()))
            q = np.mean(q, 0); lv.append(q); d.append(q[1] - q[0])
        lv = np.mean(lv, 0); out[f'top{n}'] = {'mse': [round(float(x), 2) for x in lv[:2]], 't': round(K.tstat(d), 2), 'wins': int((np.array(d) < 0).sum()), 'of': len(d), 'given_became': [round(float(x), 1) for x in lv[2:]]}
    return out


if __name__ == '__main__':
    T = dated(); pickle.dump(T, open('/tmp/r6d.pkl', 'wb')); forms = ('base', 'D1', 'D3', 'D4')
    with Pool(4) as p: R = dict(zip(forms, p.map(job, forms, chunksize=1)))
    rows = np.concatenate([D['cal']['rows'], D['fwd']['rows']]); yr = A['y'][rows]; y = np.where(yr <= 2016, A['out'][rows].astype(float), A['outh'][rows].astype(float))
    W = {'pre': np.zeros(len(rows)), 'june': K.blend_w(A['full_n'][rows], A['new'][rows]), **{k: v['w'] for k, v in T.items()}}; OUT = {}; H = {}
    for f in forms:
        for rd, w in W.items():
            g = (1 - w) * R[f][0][rd, 'pre'] + w * R['base'][0][rd, 'june']; H[f, rd] = np.array([K.mean_of(x, A['yr'][rows], A['new'][rows], A['pos'][rows]) for x in g])
    for f in forms[1:]:
        print('\n==', f, 'smallest step in E', R[f][1]); OUT[f] = {'monotone': R[f][1] >= 0}
        for rd in ('pre', '12/1', '1/1', '2/1', 'june'):
            c = comp(H['base', rd], H[f, rd], yr, y); OUT[f][rd] = c; print(f'  {rd:5s}', '  '.join(f"{k} {v['t']:+.2f} {v['wins']}/{v['of']} {v['mse'][0]}>{v['mse'][1]}" for k, v in c.items())); print('        given/became base, arm', c['top25']['given_became'], c['top5']['given_became'])
    json.dump(OUT, open(os.path.join(G.HERE, 'round6.json'), 'w'), indent=1)
