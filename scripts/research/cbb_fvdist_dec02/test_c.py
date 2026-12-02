#!/usr/bin/env python3
"""Test C (prereg.md): the outcome odds (fvd) on the in-season boards, after the refit maps (season held out).
Reliability of P(60+), P(50+), P(under 30) on each board's top 25 and top 100, then two spread terms the odds fit has
not had: C1 the minutes weight (how much of the grade is this season), C2 age against the class's usual age. A term
multiplies the spread by exp(gamma z) with the grade re-solved so the headline (the mean) does not move; gamma from
{-.3, -.15, .15, .3} is picked on the other seasons, scored on the held-out one (ranked probability score, five tiers).

    python3 scripts/research/cbb_fvdist_dec02/test_c.py   # -> test_c.json
"""
import gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import sim as S
import test_a as TA
import fv_dist as FD
F = K.F
GAM = [-.3, -.15, .15, .3]
TOPN = 150
CLS_AGE = {'Fr': 19.0, 'So': 20.0, 'Jr': 21.0, 'Sr': 22.0}


def tiers(g, yr, new, pos, x=0.0, gamma=0.0):
    z = FD.cbb_z(yr, bool(new), pos, float(g)); z['x'] = x
    FD.fit()['cbb']['scale']['x'] = gamma
    d = FD.fv_dist('cbb', float(g), z)
    return d['tiers'], d['mean']


def resolve(h, yr, new, pos, x, gamma):
    """the grade whose mean is h under the changed spread"""
    lo, hi = 20.0, 80.0
    for _ in range(18):
        mid = (lo + hi) / 2
        if tiers(mid, yr, new, pos, x, gamma)[1] < h: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def rps(P, y):
    t = np.minimum(4, np.maximum(0, (np.asarray(y) - 20) // 10)).astype(int)
    C = np.cumsum(P, 1); O = (np.arange(5)[None, :] >= t[:, None]).astype(float)
    return ((C - O) ** 2).sum(1) / 4


def main():
    A = K.load(); R = pickle.load(gzip.open(S.OUT, 'rb')); rows = R['rows']; yr = A['y'][rows]; y = A['out'][rows].astype(float)
    ai = {k: i for i, k in enumerate(A['extra'])}
    age_rel = A['ex_pre'][rows, ai['age']] - np.array([CLS_AGE.get(c, 20.5) for c in A['yr'][rows]])
    age_rel = np.nan_to_num(age_rel - np.nanmean(age_rel))
    out = {}
    for name in ('12/1', '2/1', 'june'):
        r = R[name]; g = np.zeros_like(r['E'])
        for Y in K.BOARD_Y:
            tr = np.where(yr != Y)[0]; te = np.where(yr == Y)[0]
            Mp = F.emap_cal(TA.rows_for(A, rows[tr]), R['pre']['E'][:, tr]); Me = F.emap_cal(TA.rows_for(A, rows[tr]), R['june']['E'][:, tr])
            g[:, te] = (1 - r['w'][te]) * K.gmap(Mp, r['E'][:, te]) + r['w'][te] * K.gmap(Me, r['E'][:, te])
        sims = 2 if name != 'june' else 1
        pick = []            # (sim, row index) for each board's top TOPN by grade
        for s in range(sims):
            for Y in K.BOARD_Y:
                m = np.where((yr == Y) & ~np.isnan(y))[0]; pick += [(s, i, k) for k, i in enumerate(m[np.argsort(-g[s, m], kind='stable')][:TOPN])]
        S_, I, RK = (np.array(v) for v in zip(*pick))
        G = g[S_, I]; T0 = []; H = []
        for gg, i in zip(G, I):
            t, m = tiers(gg, A['yr'][rows[i]], A['new'][rows[i]], A['pos'][rows[i]]); T0.append(t); H.append(m)
        T0 = np.array(T0); H = np.array(H); yy = y[I]; ys = yr[I]
        rel = {}
        for lab, m in (('top 25', RK < 25), ('top 100', RK < 100)):
            rel[lab] = {'P60': [round(float((T0[m, 4]).mean()), 3), round(float((yy[m] >= 60).mean()), 3)],
                        'P50': [round(float((T0[m, 3] + T0[m, 4]).mean()), 3), round(float((yy[m] >= 50).mean()), 3)],
                        'Punder30': [round(float(T0[m, 0].mean()), 3), round(float((yy[m] < 30).mean()), 3)], 'n': int(m.sum() / sims)}
        base = rps(T0, yy)
        res = {'reliability (given, became)': rel, 'rps': round(float(base.mean()), 5)}
        for lab, xv in (('C1 minutes weight', r['w'][I] - r['w'][I].mean()), ('C2 age against class', age_rel[I])):
            cand = {}
            for gm in GAM:
                T = np.array([tiers(resolve(h, A['yr'][rows[i]], A['new'][rows[i]], A['pos'][rows[i]], x, gm), A['yr'][rows[i]], A['new'][rows[i]], A['pos'][rows[i]], x, gm)[0]
                              for h, i, x in zip(H, I, xv)])
                cand[gm] = rps(T, yy)
            d = []; picks = []
            for Y in K.BOARD_Y:
                tr = ys != Y; te = ys == Y
                best = min(GAM, key=lambda gm: cand[gm][tr].mean()); picks.append(best)
                d.append(float((cand[best][te] - base[te]).mean()))
            res[lab] = {'dRps': round(float(np.mean(d)), 5), 't': round(K.tstat(d), 2), 'wins': int((np.array(d) < 0).sum()), 'of': len(d), 'gamma': picks}
        FD.fit()['cbb']['scale'].pop('x', None)
        out[name] = res
        print(name, json.dumps(res))
    json.dump(out, open(os.path.join(HERE, 'test_c.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
