#!/usr/bin/env python3
"""Addendum A1 (prereg.md): an increasing map of the WTA prospect headline onto the outcome, nested by birth year.

    python3 scripts/research/audit_dec21/soctennis/a1_wta_map.py      -> a1_results.json

Needs scripts/.cache/tennis/rows.pkl and base.pkl (tennis_prospects.build_rows on the match archive)."""
import json, math, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import tennis_prospects as T

TOUR, TUNE = 'wta', (1979, 1988)


def pav(x, y):
    """isotonic regression of y on x: block means (x mean, y mean), increasing"""
    o = np.argsort(x, kind='stable')
    B = [[float(a), float(b), 1.0] for a, b in zip(x[o], y[o])]
    out = []
    for b in B:
        out.append(b)
        while len(out) > 1 and out[-2][1] >= out[-1][1]:
            a, c = out[-2], out[-1]
            w = a[2] + c[2]
            out[-2:] = [[(a[0] * a[2] + c[0] * c[2]) / w, (a[1] * a[2] + c[1] * c[2]) / w, w]]
    return np.array([b[0] for b in out]), np.array([b[1] for b in out])


def apply(m, h):
    return np.interp(h, m[0], m[1])


def head_of(F, y, pos, by, kept, hold):
    """headline for birth year `hold` from fits without it, and the nested cohort-out headlines of the others"""
    tr = by != hold
    P, MU = np.zeros(len(F)), np.zeros(len(F))
    for b in np.unique(by[tr]):
        te = by == b
        bl, bo = T.hurdle(F, y, pos, kept, tr & ~te)
        P[te], MU[te] = T.hpred(F[te], kept, bl, bo)
    bl, bo = T.hurdle(F, y, pos, kept, tr)
    te = by == hold
    P[te], MU[te] = T.hpred(F[te], kept, bl, bo)
    edges, q = T.resid_bands(MU[tr], y[tr], pos[tr])
    return T.dist(P, MU, edges, q)[0]


def tstat(d, keys):
    ks = np.unique(keys)
    s = np.array([d[keys == k].sum() for k in ks])
    n = len(d)
    return float(d.mean()), float(s.sum() / n / (math.sqrt(len(ks) / (len(ks) - 1) * (s ** 2).sum()) / n + 1e-15))


def main():
    rows = pickle.load(open(T.ROWS, 'rb'))
    kept = json.load(open(T.FIT))[TOUR]['kept']
    R = []
    for md in T.SNAPS:
        snap = '%02d-%02d' % md
        X, F, y, pos, by = T.snap_rows(rows, TOUR, snap)
        h0, h1 = np.zeros(len(y)), np.zeros(len(y))
        for b in np.unique(by):
            h = head_of(F, y, pos, by, kept, b)
            te = by == b
            m = pav(h[~te], y[~te])
            h0[te], h1[te] = h[te], apply(m, h[te])
        se = X.season.values
        top = np.zeros(len(y), bool)
        rk = np.zeros(len(y), int)
        for s in np.unique(se):
            i = np.where(se == s)[0]
            o = i[np.argsort(-h0[i])]
            top[o[:300]] = True
            rk[o] = np.arange(1, len(o) + 1)
        R.append(dict(snap=np.full(len(y), snap), by=by, y=y, h0=h0, h1=h1, top=top, rk=rk, se=se))
        print(snap, len(y), flush=True)
    Z = {k: np.concatenate([r[k] for r in R]) for k in R[0]}
    d = (Z['h1'] - Z['y']) ** 2 - (Z['h0'] - Z['y']) ** 2
    tune = (Z['by'] >= TUNE[0]) & (Z['by'] <= TUNE[1])
    out = {'tour': TOUR, 'kept': kept, 'n': int(len(d))}
    for nm, m in (('tune', tune), ('held', ~tune)):
        t3 = m & Z['top']
        g, t = tstat(d[t3], Z['by'][t3])
        ga, ta = tstat(d[m], Z['by'][m])
        out[nm] = {'top300': {'n': int(t3.sum()), 'mse0': round(float(((Z['h0'] - Z['y']) ** 2)[t3].mean()), 3),
                              'mse1': round(float(((Z['h1'] - Z['y']) ** 2)[t3].mean()), 3), 'd': round(g, 4), 't': round(t, 2)},
                   'all': {'n': int(m.sum()), 'd': round(ga, 5), 't': round(ta, 2)},
                   'bySnap': {s: [round(x, 3) for x in tstat(d[t3 & (Z['snap'] == s)], Z['by'][t3 & (Z['snap'] == s)])]
                              for s in np.unique(Z['snap'])},
                   'bands': {str(k): {'n': int((m & (Z['rk'] <= k)).sum()),
                                      'given0': round(float(Z['h0'][m & (Z['rk'] <= k)].mean()), 2),
                                      'given1': round(float(Z['h1'][m & (Z['rk'] <= k)].mean()), 2),
                                      'became': round(float(Z['y'][m & (Z['rk'] <= k)].mean()), 2)} for k in (10, 25, 100)}}
        print(nm, json.dumps(out[nm]))
    json.dump(out, open(os.path.join(HERE, 'a1_results.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
