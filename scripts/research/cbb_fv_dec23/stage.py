#!/usr/bin/env python3
"""Round 2 (prereg.md): the form of the board stage, on the live board's arithmetic. python3 stage.py -> stage.json"""
import json, math, os, pickle, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'cbb_fvdist_dec02')); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import common as K, sim as S, cbb_draftday as DD
F = K.F
FORMS = {'base': lambda e, lr, on: [e, lr], 'B1': lambda e, lr, on: [lg(e), lr], 'B2': lambda e, lr, on: [e, lr, on],
         'B3': lambda e, lr, on: [lg(e), lr, on], 'B4': lambda e, lr, on: [lg(e), lr, on, lg(e) * on]}
GRID = (1, 3, 10, 30, 100, 300)


def lg(e): return np.log(np.maximum(e - 20, 0) + .25)
def des(form, e, lr, on): return np.column_stack([np.broadcast_to(x, e.shape) for x in FORMS[form](e, lr, on)])


def fit_stage(form, e, lr, on, y, cls):
    X = des(form, e, lr, on); rr = [{'y': v} for v in y]; idx = list(range(X.shape[1])); devs = []
    for g in GRID:
        P = np.zeros((len(y), 4))
        for k in range(5):
            P[cls == k] = F.predict(F.fit([r for r, t in zip(rr, cls != k) if t], X[cls != k], idx, g, None), X[cls == k])[1]
        devs.append(F.rung_dev(P, y))
    lam = [GRID[int(np.argmin([d[j] for d in devs]))] for j in range(4)]
    out = {}
    for k in list(range(5)) + ['full']:
        t = cls != k if k != 'full' else np.ones(len(y), bool)
        out[k] = F.fit([r for r, q in zip(rr, t) if q], X[t], idx, lam, None)
    out['lam'] = lam; out['dev'] = [round(min(d[j] for d in devs), 4) for j in range(4)]
    return out


def at(form, m, e, lr, on):
    """E after the stage at a June -ln rank (on: a board lists him)"""
    return F.predict(m, des(form, e, np.maximum(lr, F.CONS_FILL), on))[2]


def board_e(form, m, e, lr_now, att):
    """common.board_e's arithmetic with the stage's form free"""
    out = np.zeros(len(e)); L = ~np.isnan(lr_now)
    sp = lambda x, mu, sd: sum(w * at(form, m, x, mu + sd * z, 1.0) for z, w in zip(K._GX, K._GW))
    if L.any(): out[L] = sp(e[L], att['a'] + att['b'] * lr_now[L], att['sd'])
    if (~L).any():
        x = e[~L]; z = at(form, m, x, np.full(len(x), F.CONS_FILL), 0.0); vs = []
        for A in (K.C0, K.ABSENT):
            p = K.sig(A['onLogit'][0] + A['onLogit'][1] * x); vs.append((1 - p) * z + p * sp(x, A['onRank'][0] * x + A['onRank'][1], A['onSd']))
        out[~L] = np.minimum(*vs)
    return out


def data():
    A = K.load(); rng = np.random.default_rng(7); D = {}
    for era, years in (('cal', K.BOARD_Y), ('fwd', K.FWD_Y)):
        rows = np.where(np.isin(A['y'], years))[0]; pairs = K.nc_pairs((11, 5)); LR = np.full((S.SIMS, len(rows)), np.nan)
        for s in range(S.SIMS):
            for y in years:
                m = np.where(A['y'][rows] == y)[0]; LR[s, m] = K.sim_board(rng, A['e_pre'][rows[m]], A['lr_june'][rows[m]], *pairs[:3])
        D[era] = {'rows': rows, 'lr': LR}
    return A, D


def scores(A, D, form, st, e_pre=None, e_full=None):
    e_pre = A['e_pre'] if e_pre is None else e_pre; e_full = A['e_full'] if e_full is None else e_full; R = {}
    for era, d in D.items():
        rows = d['rows']; w = K.blend_w(A['full_n'][rows], A['new'][rows]); fo = A['fold'][rows]
        for rd, e, LR, att in (('pre', e_pre[rows], d['lr'], K.C0['att']), ('june', (1 - w) * e_pre[rows] + w * e_full[rows], A['lr_june'][rows][None], S.ATT_JUNE)):
            E = np.zeros(LR.shape)
            for k in set(fo):
                f = fo == k; m = st[k if k >= 0 else 'full']
                for s in range(len(LR)): E[s, f] = board_e(form, m, e[f], LR[s, f], att)
            R[era, rd] = E
    return R


def maps(A, D, R):
    """each reading's own map to the outcome: season held out on 2010-16, every 2010-16 board for 2017-20"""
    H = {}
    r0 = D['cal']['rows']; y0 = A['out'][r0].astype(float); yr = A['y'][r0]
    for rd in ('pre', 'june'):
        E = R['cal', rd]; H['cal', rd] = np.zeros_like(E)
        for Y in K.BOARD_Y:
            t = yr != Y; M = DD.calmap(E[:, t].ravel(), np.tile(y0[t], len(E))); H['cal', rd][:, ~t] = DD.apply_map(M, E[:, ~t])
        H['fwd', rd] = DD.apply_map(DD.calmap(E.ravel(), np.tile(y0, len(E))), R['fwd', rd])
    return H


def compare(A, D, a, b, tops=(300, 100, 25)):
    """a, b = (scores, headlines). rows: the top n of either score. {reading/era/n: mse, t, wins, bias, realized}"""
    out = {}
    for rd in ('pre', 'june'):
        for era, years, key in (('cal', K.BOARD_Y, 'out'), ('fwd', K.FWD_Y, 'outh')):
            rows = D[era]['rows']; y = A[key][rows].astype(float); yr = A['y'][rows]
            for n in tops:
                d, l0, l1, rz = [], [], [], [[], []]; bs = [[], []]
                for Y in years:
                    m = np.where((yr == Y) & ~np.isnan(y))[0]; ds = []
                    for s in range(a[0][era, rd].shape[0]):
                        o = [m[np.argsort(-q[0][era, rd][s, m], kind='stable')[:n]] for q in (b, a)]; u = np.union1d(*o)
                        x0, x1 = (b[1][era, rd][s, u] - y[u]) ** 2, (a[1][era, rd][s, u] - y[u]) ** 2
                        ds.append((x1 - x0).mean()); l0.append(x0.mean()); l1.append(x1.mean())
                        for q, z, i in ((b, 0, 0), (a, 1, 1)): rz[i].append(y[o[i]].mean()); bs[i].append((q[1][era, rd][s, o[i]] - y[o[i]]).mean())
                    d.append(float(np.mean(ds)))
                out[f'{rd} {era} top{n}'] = {'mse': [round(float(np.mean(l0)), 2), round(float(np.mean(l1)), 2)], 't': round(K.tstat(d), 2), 'wins': int((np.array(d) < 0).sum()), 'of': len(d),
                                             'realized': [round(float(np.mean(v)), 2) for v in rz], 'bias': [round(float(np.mean(v)), 2) for v in bs], 'by': [round(x, 2) for x in d]}
    return out


def show(o):
    for k, v in o.items(): print(f"  {k:18s} mse {v['mse']} t {v['t']:+.2f} {v['wins']}/{v['of']} realized {v['realized']} bias {v['bias']}")


def stage_rows(A):
    """the shipped stage's own rows: 2009-16 preseason scores with the class held out and the June boards (common.fold_models)"""
    p = '/tmp/stage_rows.pkl'
    if os.path.exists(p): return pickle.load(open(p, 'rb'))
    import gzip
    P = [r for r in pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))['pre'] if r['year'] in F.TRAIN and r['last'] <= 2020]
    import core
    L = {(r['pid'], r['year']): r['lr'] for r in core.load()}
    lr = np.array([L[(r['pid'], r['year'])] for r in P])
    o = {'e': np.array([r['e'] for r in P]), 'lr': lr, 'on': (lr != F.CONS_FILL).astype(float), 'y': np.array([r['y'] for r in P], float), 'cls': np.array([r['cls'] for r in P])}
    pickle.dump(o, open(p, 'wb')); return o


if __name__ == '__main__':
    A, D = data(); Q = stage_rows(A); B = {}; OUT = {}
    print('stage rows', len(Q['y']), 'listed', int(Q['on'].sum()))
    for f in FORMS:
        st = fit_stage(f, Q['e'], Q['lr'], Q['on'], Q['y'], Q['cls']); R = scores(A, D, f, st); B[f] = (R, maps(A, D, R))
        print(f, 'lam', st['lam'], 'dev', st['dev'], 'w', [[round(float(x), 2) for x in w] for w in st['full']['w']])
        if f == 'base':
            print('  shipped stage check', [[round(x, 2) for x in w] for w in K.C0['w']], K.C0['withBoards']['lam']); continue
        OUT[f] = compare(A, D, B[f], B['base']); show(OUT[f])
    json.dump(OUT, open(os.path.join(HERE, 'stage.json'), 'w'), indent=1)
