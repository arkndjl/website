#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""pXP/60 + XPS for WRs and OL on next-season on-field PM, XPS of the same season (lag0) and of the season before (lag1,
the only form a live in-season board has). Run from the repo root."""
import json
import sys

import numpy as np
sys.path.insert(0, 'scripts/research/xps_dec17'); sys.path.insert(0, 'scripts')
import fit as F1
d = F1.load(); Z = F1.zparts(d); K = F1.split_k(d, Z); P = F1.pairs(d); F = F1.pooled(d, Z, K, (1.0, .5))
PX = F1.pxp_rows(); A = d[d.half == 'all']
out = {}
for g in ('WR', 'OL'):
    E0, E1, E2, W = [], [], [], []
    for ty in F1.HELD:
        Wt = F1.train(P, F, list(range(2017, ty)), 300)
        a = A[A.grp == g]
        xs = dict(zip(zip(a.season, a.pid), F1.predict(F, Wt, g, a.index) * 60))
        def rows(sub):
            px = np.array([PX.get((s, p), (np.nan,))[0] for s, p in zip(sub.season, sub.pid)])
            x0 = np.array([xs.get((s, p), np.nan) for s, p in zip(sub.season, sub.pid)])
            x1 = np.array([xs.get((s - 1, p), 0.0) for s, p in zip(sub.season, sub.pid)])
            return px, x0, x1, sub.pm1.to_numpy(), sub.sn1.to_numpy().astype(float)
        tr = P[(P.season1 < ty) & (P.grp == g)]; te = P[(P.season1 == ty) & (P.grp == g)]
        R = rows(tr); T = rows(te)
        hb = ~np.isnan(R[0]) & ~np.isnan(R[1]); ha = ~np.isnan(T[0]) & ~np.isnan(T[1])
        for E, cols in ((E0, [0]), (E1, [0, 1]), (E2, [0, 2])):
            Xb = np.column_stack([np.ones(hb.sum())] + [R[i][hb] for i in cols]); wb = R[4][hb]
            c, *_ = np.linalg.lstsq(Xb * np.sqrt(wb)[:, None], R[3][hb] * np.sqrt(wb), rcond=None)
            Xa = np.column_stack([np.ones(ha.sum())] + [T[i][ha] for i in cols])
            E.append((Xa @ c - T[3][ha]) ** 2)
        W.append(T[4][ha])
    E0, E1, E2, W = map(np.concatenate, (E0, E1, E2, W))
    m = lambda e: round(float(np.sum(W * e) / W.sum()) * 1e4, 3)
    out[g] = {'pxp': m(E0), 'lag0': m(E1), 't0': round(F1.tpaired(E1, E0, W), 2), 'lag1': m(E2), 't1': round(F1.tpaired(E2, E0, W), 2), 'n': len(W)}
json.dump(out, open("scripts/research/xps_dec17/merge_g2.json", "w"), indent=1); print(out)
