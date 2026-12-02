#!/usr/bin/env python3
"""Test A (prereg.md): calibration by date on the simulated in-season boards.

    python3 scripts/research/cbb_fvdist_dec02/sim.py && python3 scripts/research/cbb_fvdist_dec02/test_a.py   # -> test_a.json
"""
import gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import sim as S
F = K.F
NAMES = [s[0] for s in S.STAGES]


def rows_for(A, rows):
    return [{'yr': A['yr'][i], 'f': {'newcomer': bool(A['new'][i])}, 'brole': A['brole'][i], 'y': float(A['out'][i])} for i in rows]


def loso_maps(A, R, name, E=None):
    """one calibration map a held-out season (cbb_fit.emap_cal on the other seasons' simulated boards), applied to it"""
    rows = R['rows']; yr = A['y'][rows]; E = R[name]['E'] if E is None else E
    head = np.zeros_like(E); grade = np.zeros_like(E)
    for Y in K.BOARD_Y:
        tr = np.where(yr != Y)[0]; te = np.where(yr == Y)[0]
        M = F.emap_cal(rows_for(A, rows[tr]), E[:, tr])
        g = K.gmap(M, E[:, te]); grade[:, te] = g
        head[:, te] = np.array([K.mean_of(g[s], A['yr'][rows[te]], A['new'][rows[te]], A['pos'][rows[te]]) for s in range(E.shape[0])])
    return head, grade


def gate(A, R, name, cand, base=None, key='out', years=K.BOARD_Y, n=300):
    """squared error on each board's top n by the shipped headline, candidate minus shipped: per-season means, t, wins,
    the same on the top 25, and both top-25 means against what they became"""
    rows = R['rows']; y = A[key][rows].astype(float); yr = A['y'][rows]; base = R[name]['head'] if base is None else base
    d, d25, b0, b1 = [], [], [], []
    for Y in years:
        ds, d2, x0, x1 = [], [], [], []
        for s in range(base.shape[0]):
            m = np.where((yr == Y) & ~np.isnan(y))[0]; o = m[np.argsort(-base[s, m], kind='stable')]
            ds.append(((cand[s, o[:n]] - y[o[:n]]) ** 2 - (base[s, o[:n]] - y[o[:n]]) ** 2).mean())
            d2.append(((cand[s, o[:25]] - y[o[:25]]) ** 2 - (base[s, o[:25]] - y[o[:25]]) ** 2).mean())
            o1 = m[np.argsort(-cand[s, m], kind='stable')][:25]
            x0.append((base[s, o[:25]] - y[o[:25]]).mean()); x1.append((cand[s, o1] - y[o1]).mean())
        d.append(np.mean(ds)); d25.append(np.mean(d2)); b0.append(np.mean(x0)); b1.append(np.mean(x1))
    return {'dMse': round(float(np.mean(d)), 3), 't': round(K.tstat(d), 2), 'wins': int((np.array(d) < 0).sum()), 'of': len(d),
            'dMse25': round(float(np.mean(d25)), 2), 't25': round(K.tstat(d25), 2), 'wins25': int((np.array(d25) < 0).sum()),
            'bias25': [round(float(np.mean(b0)), 2), round(float(np.mean(b1)), 2)]}


def main():
    A = K.load()
    R = pickle.load(gzip.open(S.OUT, 'rb'))
    rows = R['rows']; out = {}
    w_date = {'pre': 0.0, '12/1': 0.17, '1/1': 0.37, '2/1': 0.58, '3/1': 0.77, 'june': 1.0}   # season share elapsed (Nov 4 to the draft-week board)
    for name in NAMES:
        r = R[name]; res = {}
        h1, g1 = loso_maps(A, R, name)
        res['A1 map by date'] = gate(A, R, name, h1)
        # A2: the shipped two maps, the season-end one weighted by date
        g2 = (1 - w_date[name]) * r['g_pre'] + w_date[name] * r['g_end']
        h2 = np.array([K.mean_of(g2[s], A['yr'][rows], A['new'][rows], A['pos'][rows]) for s in range(g2.shape[0])])
        res['A2 end map by date'] = gate(A, R, name, h2)
        # A3: stretches of the shipped headline
        H = r['head']; yr = A['y'][rows]
        for lab, f in (('A3 stretch 1.10', lambda h, c: c + 1.10 * (h - c)), ('A3 stretch 1.25', lambda h, c: c + 1.25 * (h - c)),
                       ('A3 top stretch 1.25 above 40', lambda h, c: np.where(h > 40, 40 + 1.25 * (h - 40), h))):
            Hc = H.copy()
            for s in range(H.shape[0]):
                for Y in K.BOARD_Y:
                    m = np.where(yr == Y)[0]; o = m[np.argsort(-H[s, m], kind='stable')][:300]
                    Hc[s, m] = f(H[s, m], H[s, o].mean())
            res[lab] = gate(A, R, name, np.clip(Hc, 20, 80))
        out[name] = res
        print(name)
        for k, v in res.items(): print(f'  {k:30s}', v)
    json.dump(out, open(os.path.join(HERE, 'test_a.json'), 'w'), indent=1)
    pickle.dump({n: loso_maps(A, R, n)[0] for n in NAMES}, gzip.open(os.path.join(K.D.CACHE, 'fvdist_a1.pkl.gz'), 'wb'))


if __name__ == '__main__':
    main()
