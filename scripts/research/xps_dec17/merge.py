#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS into pXP/60 for WRs and OL (Noah's call, Dec 17 2026, after XPS failed its own gate; card + "just merge XPS
into pXP/60"). pXP/60 + c x XPS, c a group fit on earlier pairs (weighted LS of next season's rXP/60 less pXP/60 on
XPS, no intercept, so pXP/60's level is kept), scored on pXP/60's own target: next season's rXP/60, 100+ snaps,
weighted by next season's snaps, held out 2022-25 walk forward.

  lag 0   XPS of season S beside pXP/60 of season S (the form once a season's participation file is out)
  lag 1   XPS of season S-1 (pooled with S-2) beside pXP/60 of season S: the live form during a season, since
          nflverse posts participation only after it (pbp_participation_2026 404 on Dec 17 2026)

    python3 scripts/research/xps_dec17/merge.py          -> merge.json
    python3 scripts/research/xps_dec17/merge.py --live   also writes scripts/data/nfl_xps.json (values for a live merge)
    merge_g2.py: the same two lags on the study's own target (next-season on-field PM) -> merge_g2.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit as F1   # noqa: E402
import nfl_rate_research as RR   # noqa: E402

GRPS = ('WR', 'OL')
WTS, LAM = (1.0, .5), 300


def main():
    d = F1.load()
    Z = F1.zparts(d)
    K = F1.split_k(d, Z)
    P = F1.pairs(d)
    F = F1.pooled(d, Z, K, WTS)
    A = d[d.half == 'all']
    g2p, p2g = {}, {}
    for y in F1.YEARS:
        r = pd.read_parquet(os.path.join(F1.C, f'roster_{y}.parquet'), columns=['pfr_id', 'gsis_id'])
        for a, b in zip(r.pfr_id, r.gsis_id):
            if isinstance(a, str) and isinstance(b, str):
                g2p[b] = a; p2g[a] = b
    D = RR.load()
    targets = list(range(2017, 2026))
    # XPS a (weights season, player season) -> {pfr: value}; weights see only targets before the scored one
    W_by = {ty: F1.train(P, F, list(range(2017, ty)), LAM) for ty in range(2018, 2027)}

    def xps_of(ty, s):
        W = W_by[ty]
        out = {}
        for g in GRPS:
            a = A[(A.season == s) & (A.grp == g)]
            for pid, v in zip(a.pid, F1.predict(F, W, g, a.index) * 60):
                if pid in g2p:
                    out[g2p[pid]] = float(v)
        return out
    rows = []
    for ty in targets[1:]:
        tr = [t for t in targets if t != ty]
        m, b, xb = RR.means(D, tr)
        mq = RR.mslopes(D, tr, m) if RR.MK.load() else None
        Kp = RR.fit_k(D, tr, 'marcelM', m, b, xb, mq=mq)
        x0, x1 = xps_of(ty, ty - 1), xps_of(ty, ty - 2)
        for y, pid, t, sn in RR.pairs(D, [ty - 1]):
            g = D[y][pid]['grp']
            if g not in GRPS:
                continue
            rows.append({'ty': ty, 'g': g, 'y': t, 'w': sn, 'pxp': RR.pred(D, y, pid, 'marcelM', Kp, m, b, xb, mq=mq),
                         'x0': x0.get(pid, 0.0), 'x1': x1.get(pid, 0.0)})
    T = pd.DataFrame(rows)
    res = {'groups': GRPS}
    for g in GRPS:
        o = {}
        for lag in ('x0', 'x1'):
            e0, e1, w = [], [], []
            cs = {}
            for ty in F1.HELD:
                tr, te = T[(T.g == g) & (T.ty < ty)], T[(T.g == g) & (T.ty == ty)]
                c = float(np.sum(tr.w * tr[lag] * (tr.y - tr.pxp)) / np.sum(tr.w * tr[lag] ** 2))
                cs[ty] = round(c, 3)
                e0.append((te.pxp - te.y).to_numpy() ** 2); e1.append((te.pxp + c * te[lag] - te.y).to_numpy() ** 2)
                w.append(te.w.to_numpy().astype(float))
            e0, e1, w = np.concatenate(e0), np.concatenate(e1), np.concatenate(w)
            o[lag] = {'pxp': round(float(np.sum(w * e0) / w.sum()), 4), 'merged': round(float(np.sum(w * e1) / w.sum()), 4),
                      't': round(F1.tpaired(e1, e0, w), 2), 'n': int(len(w)), 'c': cs}
        a = T[T.g == g]
        o['c_all'] = {lag: round(float(np.sum(a.w * a[lag] * (a.y - a.pxp)) / np.sum(a.w * a[lag] ** 2)), 3) for lag in ('x0', 'x1')}
        res[g] = o
    json.dump(res, open(os.path.join(F1.HERE, 'merge.json'), 'w'), indent=1)
    print(json.dumps(res, indent=1))
    if '--live' not in sys.argv:
        return
    # live values: XPS of the last season with participation (weights on every pair), WR and OL, by PFR id
    last = max(F1.YEARS)
    W = F1.train(P, F, list(range(2017, last + 1)), LAM)
    vals = {}
    for g in GRPS:
        a = A[(A.season == last) & (A.grp == g)]
        for pid, v in zip(a.pid, F1.predict(F, W, g, a.index) * 60):
            if pid in g2p:
                vals[g2p[pid]] = round(float(v), 3)
    live = {'season': last, 'asof': __import__('datetime').date.today().isoformat(), 'groups': list(GRPS),
            'c': {g: {'lag0': res[g]['c_all']['x0'], 'lag1': res[g]['c_all']['x1']} for g in GRPS},
            'test': {g: {k: {kk: res[g][k][kk] for kk in ('pxp', 'merged', 't', 'n')} for k in ('x0', 'x1')} for g in GRPS},
            'weights': {g: {n: round(float(c) * 60, 3) for n, c in zip(W[g][2], W[g][0])} for g in GRPS},
            'xps': vals}
    with open(os.path.join(F1.ROOT, 'scripts', 'data', 'nfl_xps.json'), 'w') as f:
        json.dump(live, f, separators=(',', ':'))
    print(len(vals), 'live values')


if __name__ == '__main__':
    main()
