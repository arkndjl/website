#!/usr/bin/env python3
"""Round 7 (prereg.md): the draft board map read by date. Needs /tmp/r3.pkl and /tmp/r6d.pkl (round6.py). -> round7.json"""
import datetime, json, math, os, pickle
import numpy as np
from multiprocessing import Pool
import round6 as R6, stage as G
K, F, A, D, TA, S = R6.K, R6.F, R6.A, R6.D, R6.TA, R6.S
NC, ES = F.nc_espn(); CL = [y for y in sorted(NC) if ES.get(y)]


def pts(y, md):
    """(-ln board rank, -ln June rank) on the class's version nearest the date"""
    t = datetime.date(y - 1 if md[0] >= 10 else y, *md); ds = [k for k in NC[y] if len(NC[y][k]) >= 44] or list(NC[y])
    d = min(ds, key=lambda k: abs((datetime.date.fromisoformat(k) - t).days)); dep = max(ES[y].values())
    return [(-math.log(r), -math.log(ES[y].get(k, 1.5 * dep))) for k, r in NC[y][d].items()], d


def lin(p):
    X, Y = np.array(p).T; b, a = np.polyfit(X, Y, 1); return {'a': float(a), 'b': float(b), 'sd': float(np.std(Y - a - b * X, ddof=2))}


def ll(m, p): X, Y = np.array(p).T; z = (Y - m['a'] - m['b'] * X) / m['sd']; return float(np.mean(-.5 * z * z - math.log(m['sd'])))


def job(a):
    nm, att = a; T = pickle.load(open('/tmp/r6d.pkl', 'rb'))[nm]; st = ('base', pickle.load(open('/tmp/r7s.pkl', 'rb')))
    return R6.run(st, T['rows'], T['e'], T['lr'], att)


if __name__ == '__main__':
    old = K.C0['att']; OUT = {'att': {}}; AT = {}
    for nm, _, md in R6.DATES:
        q = {y: pts(y, md) for y in CL}; first = {y: [(-math.log(r), -math.log(ES[y].get(k, 1.5 * max(ES[y].values())))) for k, r in NC[y][min(NC[y])].items()] for y in CL}
        AT[nm] = lin(sum((q[y][0] for y in CL), [])); d = [(ll(lin(sum((first[z] for z in CL if z != y), [])), q[y][0]), ll(lin(sum((q[z][0] for z in CL if z != y), [])), q[y][0])) for y in CL]
        OUT['att'][nm] = {**AT[nm], 'boards': [q[y][1] for y in CL], 'logScore': np.mean(d, 0).round(4).tolist(), 'better': sum(b > a for a, b in d), 'of': len(d)}; print(nm, OUT['att'][nm])
    print('shipped', old)
    st = R6.stage_fit('base'); pickle.dump(st, open('/tmp/r7s.pkl', 'wb')); jobs = [(nm, a) for nm in AT for a in (old, AT[nm])]
    rows = np.concatenate([D['cal']['rows'], D['fwd']['rows']]); yr = A['y'][rows]; y = np.where(yr <= 2016, A['out'][rows].astype(float), A['outh'][rows].astype(float)); cal = yr <= 2016
    lr = np.concatenate([D['cal']['lr'], D['fwd']['lr']], 1); wj = K.blend_w(A['full_n'][rows], A['new'][rows]); ej = (1 - wj) * R6.EP[rows] + wj * R6.EB[1][rows]
    EE = {'pre': R6.run(('base', st), rows, R6.EP[rows], lr, old), 'june': R6.run(('base', st), rows, ej, A['lr_june'][rows][None], S.ATT_JUNE)}
    with Pool(4) as p: res = p.map(job, jobs, chunksize=1)
    maps = {(rd, Y): F.emap_cal(TA.rows_for(A, rows[t]), EE[rd][:, t]) for rd in EE for Y in list(K.BOARD_Y) + [0] for t in [cal & (yr != Y)]}
    T = pickle.load(open('/tmp/r6d.pkl', 'rb')); by = []
    for i, nm in enumerate(AT):
        h = []
        for E in res[2 * i:2 * i + 2]:
            g = np.zeros(E.shape); w = T[nm]['w']
            for Y in list(K.BOARD_Y) + [0]:
                t = yr == Y if Y else ~cal; g[:, t] = (1 - w[t]) * K.gmap(maps['pre', Y], E[:, t]) + w[t] * K.gmap(maps['june', Y], E[:, t])
            h.append(np.array([K.mean_of(x, A['yr'][rows], A['new'][rows], A['pos'][rows]) for x in g]))
        c = R6.comp(h[0], h[1], yr, y); OUT[nm] = c; print(nm, '  '.join(f"{k} {v['t']:+.2f} {v['wins']}/{v['of']} {v['mse'][0]}>{v['mse'][1]}" for k, v in c.items())); print('    given/became', {k: v['given_became'] for k, v in c.items() if k in ('top25', 'top10', 'top5')})
        d = []
        for Y in np.unique(yr):
            m = np.where((yr == Y) & ~np.isnan(y))[0]; d.append(np.mean([((h[1][s, u] - y[u]) ** 2).mean() - ((h[0][s, u] - y[u]) ** 2).mean() for s in range(len(h[0])) for u in [np.union1d(*[m[np.argsort(-q[s, m], kind='stable')[:300]] for q in h])]]))
        by.append(d)
    b = np.mean(by, 0); OUT['pooled'] = {'t': round(K.tstat(b), 2), 'wins': int((b < 0).sum()), 'd': round(float(b.mean()), 2)}; print('pooled top300', OUT['pooled'])
    json.dump(OUT, open(os.path.join(G.HERE, 'round7.json'), 'w'), indent=1)
