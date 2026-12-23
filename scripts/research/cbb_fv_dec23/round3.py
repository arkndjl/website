#!/usr/bin/env python3
"""Round 3 (prereg.md): the surrogate score through the log stage. python3 round3.py -> round3.json, /tmp/r3.pkl"""
import json, os, pickle, sys
import numpy as np
from multiprocessing import Pool
import stage as G, core as C
K, F, S = G.K, G.F, G.S
A, _ = G.data()
P = C.load(); BY = {(r['pid'], r['year']): i for i, r in enumerate(P)}; CLS = np.array([r['cls'] for r in P])
for r in P: r['f']['young_new'] = r['f'].get('young_new')
IX = np.array([BY[(p, int(y))] for p, y in zip(A['pid'], A['y'])])
import gzip
ROWS = pickle.load(gzip.open(K.ROWS, 'rb'))['rows']
XF = np.array([r['x_full'] for r in ROWS], float)
FOLD = CLS[IX]
ERA = {'cal': K.BOARD_Y, 'fwd': K.FWD_Y, 'new': [2021, 2022, 2023, 2024, 2025]}


def fold_job(a):
    """(arm, k): the held-out class's preseason and season-end scores, and the 2009-16 stage rows' scores"""
    arm, k, train_last = a; PL = C.players(P); xt = {True: ['young_new'] if arm == 'S2y' else [], False: []}
    ok = lambda r: r['cls'] != k and (train_last is None or r['last'] <= train_last)
    so = C.slot_odds([p for p in PL if ok(p) and 2009 <= p['last'] <= 2020]); e = np.full(len(P), np.nan); ef = np.full(len(ROWS), np.nan)
    for grp in (True, False):
        mod = C.FIT['models']['newcomer' if grp else 'returner']; cols = mod['kept'] + xt[grp]
        tr = [r for r in P if r['new'] == grp and ok(r) and (r['hard'] or (arm != 'base' and r['soft']))]
        Q = C.hardQ([r['y'] for r in tr])
        if arm != 'base':
            q = so(tr); sf = np.array([not r['hard'] for r in tr]); Q[sf] = q[sf]
            if arm.startswith('S2'): Q[~sf] = .5 * Q[~sf] + .5 * q[~sf]
        m = C.ladder(F.matrix(tr, cols), Q, mod['lam']); ix = [i for i, r in enumerate(P) if r['new'] == grp and r['cls'] == k]
        e[ix] = F.predict(m, F.matrix([P[i] for i in ix], cols))[2]
        if not grp: jx = np.where(FOLD == k)[0]; ef[jx] = F.predict(m, XF[jx])[2]
    return e, ef


def score_arm(pool, arm, train_last=None):
    r = pool.map(fold_job, [(arm, k, train_last) for k in range(5)], chunksize=1)
    e = np.nansum([x[0] for x in r], 0); ef = np.nansum([x[1] for x in r], 0)
    return e, ef


def boards():
    rng = np.random.default_rng(7); D = {}; pairs = K.nc_pairs((11, 5))
    for era, years in ERA.items():
        rows = np.where(np.isin(A['y'], years))[0]; LR = np.full((S.SIMS, len(rows)), np.nan)
        for s in range(S.SIMS):
            for y in years:
                m = np.where(A['y'][rows] == y)[0]; LR[s, m] = K.sim_board(rng, A['e_pre'][rows[m]], A['lr_june'][rows[m]], *pairs[:3])
        D[era] = {'rows': rows, 'lr': LR}
    return D


def chain(D, form, e, ef):
    """scores and each reading's mapped headline, every class held out of the stage by CLS"""
    hd = [i for i, r in enumerate(P) if r['hard']]; lr = np.array([P[i]['lr'] for i in hd])
    st = G.fit_stage(form, e[hd], lr, (lr != F.CONS_FILL).astype(float), np.array([P[i]['y'] for i in hd], float), CLS[hd]); B = dict(A, fold=FOLD)
    R = G.scores(B, D, form, st, e[IX], ef); d2 = {k: D[k] for k in D}
    H = G.maps(A, d2, R)
    r0 = D['cal']['rows']; y0 = A['out'][r0].astype(float)
    if 'new' in D:
        for rd in ('pre', 'june'): E = R['cal', rd]; H['new', rd] = G.DD.apply_map(G.DD.calmap(E.ravel(), np.tile(y0, len(E))), R['new', rd])
    return R, H, st


def eleven(o, rd, n):
    d = o[f'{rd} cal top{n}']['by'] + o[f'{rd} fwd top{n}']['by']; return round(K.tstat(d), 2), int((np.array(d) < 0).sum()), len(d), round(float(np.mean(d)), 2)


if __name__ == '__main__':
    D = boards(); D0 = {k: D[k] for k in ('cal', 'fwd')}; OUT = {}
    with Pool(4) as pool: E = {a: score_arm(pool, a) for a in ('base', 'S1', 'S2', 'S2y')}
    pickle.dump((E, D), open('/tmp/r3.pkl', 'wb'))
    base = chain(D0, 'base', *E['base'])
    for nm, s, f in (('B1', 'base', 'B1'), ('S2', 'S2', 'base'), ('C1', 'S2', 'B1'), ('C2', 'S1', 'B1'), ('C3', 'S2y', 'B1')):
        c = chain(D0, f, *E[s]); o = G.compare(A, D0, c, base); OUT[nm] = o; print(nm, '  eleven boards:', {f'{rd}{n}': eleven(o, rd, n) for rd in ('pre', 'june') for n in (300, 100, 25)}); G.show(o)
    json.dump(OUT, open(os.path.join(G.HERE, 'round3.json'), 'w'), indent=1)
