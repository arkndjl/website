#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS research, round 3 (prereg.md amendment 2): round 1's form (weights on next season's PM) with
  M   the market's read as one more part a position (draft slot on a rookie deal, cap share after it: the same signal
      pXP/60's prior reads, scripts/nfl_market.py), oriented up = paid or picked higher, weight >= 0
  and blends that ask what XPS adds to pXP/60 (both in one calibration a position, fit on earlier seasons).
Every read is the registered G1 / G2, walk forward on 2022-25; pooling (1, .5) and ridge 300 are round 1's tune picks.

    python3 scripts/research/xps_dec17/fit3.py   -> results_r3.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit as F1   # noqa: E402
import nfl_market as MK   # noqa: E402

WTS, LAM = (1.0, .5), 300


def market_parts(d):
    """('g','mr'), ('g','mv') Series on the 'all' rows: z of the signal inside group, season and kind"""
    MK.load()
    A = d[d.half == 'all']
    g2p = {}
    for y in F1.YEARS:
        r = pd.read_parquet(os.path.join(F1.C, f'roster_{y}.parquet'), columns=['pfr_id', 'gsis_id'])
        g2p.update({b: a for a, b in zip(r.pfr_id, r.gsis_id) if isinstance(a, str) and isinstance(b, str)})
    sig = {i: MK.signal(g2p.get(p), y) if g2p.get(p) else None for i, p, y in zip(A.index, A.pid, A.season)}
    out = {}
    for g in F1.GROUPS:
        a = A[A.grp == g]
        for kind, nm in (('r', 'mr'), ('v', 'mv')):
            s = pd.Series({i: sig[i][1] for i in a.index if sig[i] and sig[i][0] == kind}, dtype=float)
            z = pd.Series(0.0, index=a.index)
            for y in F1.YEARS:
                ii = [i for i in s.index if a.at[i, 'season'] == y]
                if len(ii) > 5:
                    v = s[ii]; z[ii] = ((v - v.mean()) / (v.std() or 1)).clip(-3, 3)
            out[(g, nm)] = z
    return out


def main():
    d = F1.load()
    Z = F1.zparts(d)
    K = F1.split_k(d, Z)
    P = F1.pairs(d)
    F = F1.pooled(d, Z, K, WTS)
    PX = F1.pxp_rows()
    M = market_parts(d)
    base_parts = {g: list(v) for g, v in F1.PARTS.items()}
    variants = {}
    for name, extra in (('xps', False), ('xpsM', True)):
        F1.PARTS = {g: base_parts[g] + ([('mr', None, None, 1), ('mv', None, None, 1)] if extra else []) for g in F1.GROUPS}
        FF = dict(F)
        if extra:
            FF.update(M)
        preds = {}
        for ty in F1.HELD + ['final']:
            targets = list(range(2017, ty)) if ty != 'final' else list(range(2017, 2026))
            W = F1.train(P, FF, targets, LAM)
            for g in F1.GROUPS:
                a = d[(d.half == 'all') & (d.grp == g)]
                v = F1.predict(FF, W, g, a.index) * 60
                preds[(ty, g)] = pd.Series(v, index=a.index)
            if ty == 'final':
                variants[name + '_weights'] = {g: {n: round(float(c) * 60, 3) for n, c in zip(W_[2], W_[0])} for g, W_ in W.items()}
        variants[name] = preds
    F1.PARTS = base_parts
    res = {'round': 3, 'wts': WTS, 'lam': LAM}

    def val(kind, ty, g, idx):
        if kind in ('xps', 'xpsM'):
            return variants[kind][(ty, g)].reindex(idx).to_numpy()
        i = 0 if kind == 'pxp' else 1
        return np.array([PX.get((s, p), (np.nan, np.nan))[i] for s, p in zip(P.loc[idx].season, P.loc[idx].pid)])

    def g2(specs):
        """specs: name -> list of predictor kinds; calibrated a position on earlier pairs (multiple regression)"""
        E = {k: [] for k in specs}; Wt = []; G = []
        for ty in F1.HELD:
            tr = P[P.season1 < ty]; te = P[P.season1 == ty]
            for g in F1.GROUPS:
                a = te[te.grp == g]; b = tr[tr.grp == g]
                has = ~np.isnan(val('pxp', ty, g, a.index))
                hb = ~np.isnan(val('pxp', ty, g, b.index))
                for k, kinds in specs.items():
                    Xb = np.column_stack([np.ones(hb.sum())] + [val(q, ty, g, b.index)[hb] for q in kinds])
                    wb = b.sn1.to_numpy()[hb]
                    c, *_ = np.linalg.lstsq(Xb * np.sqrt(wb)[:, None], b.pm1.to_numpy()[hb] * np.sqrt(wb), rcond=None)
                    Xa = np.column_stack([np.ones(has.sum())] + [val(q, ty, g, a.index)[has] for q in kinds])
                    E[k].append((Xa @ c - a.pm1.to_numpy()[has]) ** 2)
                Wt.append(a.sn1.to_numpy()[has].astype(float)); G += [g] * int(has.sum())
        w = np.concatenate(Wt); G = np.array(G)
        E = {k: np.concatenate(v) for k, v in E.items()}
        out = {k: round(float(np.sum(w * v) / w.sum()) * 1e4, 3) for k, v in E.items()}
        return out, E, w, G
    specs = {'pxp': ['pxp'], 'xps': ['xps'], 'xpsM': ['xpsM'], 'pxp+xps': ['pxp', 'xps'], 'pxp+xpsM': ['pxp', 'xpsM']}
    o, E, w, G = g2(specs)
    res['G2'] = o
    res['G2_t'] = {f'{a} vs {b}': round(F1.tpaired(E[a], E[b], w), 2) for a, b in
                   (('xpsM', 'pxp'), ('xps', 'pxp'), ('pxp+xps', 'pxp'), ('pxp+xpsM', 'pxp'), ('xpsM', 'xps'))}
    res['G2_byPos'] = {g: {f'{a} vs {b}': [round(float(np.sum(w[G == g] * E[a][G == g]) / w[G == g].sum()) * 1e4, 3),
                                           round(float(np.sum(w[G == g] * E[b][G == g]) / w[G == g].sum()) * 1e4, 3),
                                           round(F1.tpaired(E[a][G == g], E[b][G == g], w[G == g]), 2)]
                           for a, b in (('xpsM', 'pxp'), ('pxp+xps', 'pxp'))} for g in F1.GROUPS}
    # G1 team: share x value over both sides, calibrated on earlier seasons
    A = d[d.half == 'all']
    rows = []
    for ty in range(2018, 2026):
        prev = A[A.season == ty - 1]
        vals = {}
        for kind in ('xps', 'xpsM'):
            if ty in F1.HELD:
                s = pd.concat([variants[kind][(ty, g)] for g in F1.GROUPS])
            else:      # calibration seasons: the first held-out fit (its weights saw only earlier seasons than 2022)
                s = pd.concat([variants[kind][(2022, g)] for g in F1.GROUPS])
            vals[kind] = {p: s.get(i, 0.0) for i, p in zip(prev.index, prev.pid)}
        px = {p: PX.get((ty - 1, p), (np.nan,))[0] for p in prev.pid}
        pxm = {g: np.nanmean([px[p] for p in prev[prev.grp == g].pid]) for g in F1.GROUPS}
        for t, grp in A[A.season == ty].groupby('team'):
            v = {}
            for sname, S_ in (('o', grp[grp.grp.isin(F1.OFF)]), ('d', grp[grp.grp.isin(F1.DEF)])):
                tot = S_.sn.sum()
                for kind in ('xps', 'xpsM'):
                    v[kind + sname] = sum(sn / tot * vals[kind].get(p, 0.0) for p, sn in zip(S_.pid, S_.sn))
                v['pxp' + sname] = sum(sn / tot * (px.get(p) if px.get(p) == px.get(p) and px.get(p) is not None else pxm[g])
                                       for p, g, sn in zip(S_.pid, S_.grp, S_.sn))
            pt = prev[prev.team == t]
            rows.append({'ty': ty, 'm': float(grp.t_oepa.iloc[0] - grp.t_depa.iloc[0]), **v,
                         'last': float(pt.t_oepa.iloc[0] - pt.t_depa.iloc[0]) if len(pt) else 0.0})
    T = pd.DataFrame(rows)
    E1 = {}
    for name, cols in (('pxp', ['pxpo', 'pxpd']), ('xps', ['xpso', 'xpsd']), ('xpsM', ['xpsMo', 'xpsMd']),
                       ('pxp+xps', ['pxpo', 'pxpd', 'xpso', 'xpsd']), ('pxp+xpsM', ['pxpo', 'pxpd', 'xpsMo', 'xpsMd'])):
        e = []
        for ty in F1.HELD:
            tr, te = T[T.ty < ty], T[T.ty == ty]
            c, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(tr))] + [tr[q] for q in cols]), tr.m, rcond=None)
            e.append((np.column_stack([np.ones(len(te))] + [te[q] for q in cols]) @ c - te.m.to_numpy()) ** 2)
        E1[name] = np.concatenate(e)
    H = T[T.ty.isin(F1.HELD)]
    res['G1'] = {k: {'mse': round(float(v.mean()) * 1e4, 3), 'r2': round(1 - float(v.mean()) / float(H.m.var(ddof=0)), 3)} for k, v in E1.items()}
    res['G1_t'] = {f'{a} vs {b}': round(F1.tpaired(E1[a], E1[b]), 2) for a, b in
                   (('xpsM', 'pxp'), ('xps', 'pxp'), ('pxp+xps', 'pxp'), ('pxp+xpsM', 'pxp'))}
    res['weights'] = {k: variants[k + '_weights'] for k in ('xps', 'xpsM')}
    json.dump(res, open(os.path.join(F1.HERE, 'results_r3.json'), 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('G2', 'G2_t', 'G1', 'G1_t', 'G2_byPos')}, indent=1))


if __name__ == '__main__':
    main()
