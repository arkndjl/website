#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS research, step 2: shrink every part, fit the weights a position on next season's on-field read (PM), and run
the registered gates (prereg.md) walk forward on the held-out seasons.

    python3 scripts/research/xps_dec17/build.py --lam    # first (parts + PM)
    python3 scripts/nfl_rate_research.py --prep          # the board's pXP/60 rows, the rival
    python3 scripts/research/xps_dec17/fit.py            # -> results_r1.json
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
C = os.path.join(ROOT, 'scripts', '.cache', 'nfl', 'xps')
OUT_R = os.path.join(HERE, 'results_r1.json')
YEARS = list(range(2016, 2026))
TUNE = list(range(2017, 2022))        # target seasons (S+1) for tuning
HELD = list(range(2022, 2026))
OFF = ('QB', 'RB', 'WR', 'TE', 'OL')
DEF = ('EDGE', 'IDL', 'LB', 'CB', 'S')
GROUPS = OFF + DEF
MIN_NEXT = 100
KS = (5, 10, 20, 40, 80, 150, 300, 600, 1200, 2500, 5000, 10000)

# (name, numerator, denominator, sign); a numerator or denominator joined with + is a sum of columns
COV = [('tgtA', 'def_targets', 'ddb', -1), ('ydsA', 'def_yards_allowed', 'ddb', -1), ('tdA', 'def_receiving_td_allowed', 'ddb', -1),
       ('cmpA', 'def_completions_allowed', 'def_targets', -1), ('pd', 'dpd', 'ddb', 1), ('int', 'dint', 'ddb', 1)]
TKL = [('stop', 'dstop', 'drun', 1), ('stopP', 'dstopp', 'ddb', 1), ('mtk', 'def_missed_tackles', 'def_tackles_combined+def_missed_tackles', -1),
       ('pen', 'pen', 'dsn', -1)]
RUSH = [('prs', 'def_pressures', 'ddb', 1), ('sack', 'dsack', 'ddb', 1), ('hit', 'dhit', 'ddb', 1), ('tfl', 'dtfl', 'dsn', 1)]
REC = [('repa', 'tgtepa', 'odb', 1), ('yprr', 'ryd', 'odb', 1), ('tprr', 'tgt', 'odb', 1), ('fdrr', 'rfd', 'odb', 1),
       ('croe', 'cpoe', 'cpn', 1), ('yacoe', 'yacoe', 'yacn', 1), ('drop', 'pfr_receiving_drop', 'tgt', -1)]
PARTS = {
    'QB': [('epa', 'qepa', 'qdb', 1), ('cpoe', 'qcpoe', 'qcpn', 1), ('sk', 'qsk', 'qdb', -1), ('int', 'qint', 'qdb', -1),
           ('scr', 'qscrepa', 'qdb', 1), ('run', 'carepa', 'car', 1)],
    'RB': [('cepa', 'carepa', 'car', 1), ('csu', 'carsu', 'car', 1), ('yco', 'pfr_rushing_yards_after_contact', 'pfr_carries', 1),
           ('btk', 'pfr_rushing_broken_tackles+pfr_receiving_broken_tackles', 'car+tgt', 1), ('repa', 'tgtepa', 'odb', 1),
           ('yprr', 'ryd', 'odb', 1), ('tprr', 'tgt', 'odb', 1), ('fum', 'fum', 'car', -1)],
    'WR': REC + [('btk', 'pfr_receiving_broken_tackles', 'tgt', 1)],
    'TE': REC + [('blk', 'orunepa', 'orun', 1), ('pen', 'pen', 'osn', -1)],
    'OL': [('pen', 'pen', 'osn', -1), ('penyd', 'penyd', 'osn', -1), ('prA', 'opr', 'oprn', -1), ('skA', 'osk', 'odb', -1),
           ('blk', 'orunepa', 'orun', 1)],
    'EDGE': RUSH + TKL + [('runD', 'drunfail', 'drun', 1)],
    'IDL': RUSH + TKL + [('runD', 'drunfail', 'drun', 1)],
    'LB': TKL + [('prs', 'def_pressures', 'ddb', 1), ('tfl', 'dtfl', 'dsn', 1)] + COV,
    'CB': COV + TKL,
    'S': COV + TKL,
}
PUBLIC = {'QB': [('EPA/db', 'epa'), ('EPA+CPOE', 'epacpoe')], 'RB': [('EPA/car', 'cepa')], 'WR': [('YPRR', 'yprr')],
          'TE': [('YPRR', 'yprr')], 'EDGE': [('Prs%', 'prs')], 'IDL': [('Prs%', 'prs')], 'CB': [('Rtg allowed', 'rtgA')],
          'S': [('Rtg allowed', 'rtgA')]}


def col(df, expr):
    s = 0.0
    for c in expr.split('+'):
        s = s + (df[c] if c in df else 0.0)
    return s


def side(g):
    return 'o' if g in OFF else 'd'


def load():
    d = pd.read_parquet(os.path.join(C, 'ps.parquet'))
    d = d[d.grp.notna()].copy()
    d['sn'] = np.where(d.grp.isin(OFF), d.osn, d.dsn)
    d['pm'] = np.where(d.grp.isin(OFF), d.pmo, d.pmd)
    return d


def zparts(d):
    """rate, its denominator and z (inside group and season, moments from the 'all' rows weighted by the denominator,
    sd from players at or above the median denominator) for every part; halves use the season's moments"""
    Z = {}
    for g, parts in PARTS.items():
        dg = d[d.grp == g]
        for name, num, den, sgn in parts + [('pm', 'pm', 'sn', 1)]:
            n = col(dg, den).astype(float)
            r = np.where(n > 0, col(dg, num) / n.replace(0, np.nan), np.nan) if name != 'pm' else dg.pm.to_numpy()
            r = pd.Series(r, index=dg.index)
            z = pd.Series(np.nan, index=dg.index)
            for y in YEARS:
                a = (dg.season == y) & (dg.half == 'all') & (n > 0) & r.notna()
                if a.sum() < 20:
                    continue
                w = n[a]
                mu = np.average(r[a], weights=w)
                big = a & (n >= n[a].median())
                sd = math.sqrt(np.average((r[big] - mu) ** 2, weights=n[big])) if big.sum() > 5 else float(r[a].std())
                if name == 'pm':        # the ridge already shrank it: z on every player's own value
                    sd = float(r[a].std())
                m = (dg.season == y) & (n > 0) & r.notna()
                z[m] = (sgn * (r[m] - mu) / sd).clip(-4, 4) if sd > 0 else 0.0
            Z[(g, name)] = pd.DataFrame({'n': n, 'z': z, 'r': r})
    return Z


def split_k(d, Z):
    """K a part: r between odd and even halves in bins of half-sample against n / (n + K)"""
    out = {}
    for (g, name), T in Z.items():
        dg = d.loc[T.index]
        h0 = T[dg.half == '0'].assign(pid=dg.pid, season=dg.season).dropna()
        h1 = T[dg.half == '1'].assign(pid=dg.pid, season=dg.season).dropna()
        m = h0.merge(h1, on=['pid', 'season'], suffixes=('0', '1'))
        m = m[(m.n0 > 0) & (m.n1 > 0)]
        if len(m) < 60:
            out[(g, name)] = 10000; continue
        m['hn'] = 2 / (1 / m.n0 + 1 / m.n1)
        qs = np.quantile(m.hn, [0, .25, .5, .75, 1.0])
        rb = []
        for lo, hi in zip(qs[:-1], qs[1:]):
            q = m[(m.hn >= lo) & (m.hn <= hi)]
            if len(q) > 20 and q.z0.std() > 0 and q.z1.std() > 0:
                rb.append((q.hn.mean(), np.corrcoef(q.z0, q.z1)[0, 1], len(q)))
        if not rb:
            out[(g, name)] = 10000; continue
        out[(g, name)] = min(KS, key=lambda k: sum(c * (rr - max(0.0, s / (s + k))) ** 2 for s, rr, c in rb))
    return out


def pooled(d, Z, K, wts):
    """per (group, part): the shrunk, season-pooled z for every 'all' row: sum w_i n_i z_i / (sum w_i n_i + K)"""
    A = d[d.half == 'all']
    key = {(p, y): i for i, p, y in zip(A.index, A.pid, A.season)}
    F = {}
    for (g, name), T in Z.items():
        TA = T.loc[T.index.intersection(A.index)]
        z = TA.z.fillna(0.0).to_dict(); n = TA.n.where(TA.z.notna(), 0.0).to_dict()
        k = K[(g, name)]
        vals = {}
        for i in TA.index:
            p, y = A.at[i, 'pid'], A.at[i, 'season']
            num = den = 0.0
            for lag, w in enumerate(wts):
                j = key.get((p, y - lag))
                if j is None or A.at[j, 'grp'] != g or j not in z:
                    continue
                num += w * n[j] * z[j]; den += w * n[j]
            vals[i] = num / (den + k) if den + k > 0 else 0.0
        F[(g, name)] = pd.Series(vals)
    return F


def pairs(d):
    A = d[d.half == 'all'][['pid', 'season', 'grp', 'sn', 'pm', 'team', 'osn', 'dsn']]
    nxt = A.rename(columns={c: c + '1' for c in A.columns if c not in ('pid',)}).assign(season=lambda x: x.season1 - 1)
    P = A.reset_index().merge(nxt, on=['pid', 'season'])
    return P[(P.grp == P.grp1) & (P.sn1 >= MIN_NEXT)].set_index('index')


def design(F, g, idx):
    names = [n for n, *_ in PARTS[g]] + ['pm']
    X = np.column_stack([F[(g, n)].reindex(idx).fillna(0.0).to_numpy() for n in names])
    return X, names


def fit_w(X, y, w, lam):
    """ridge with every weight >= 0 (parts are oriented), intercept free: weighted, on the augmented system"""
    sw = np.sqrt(w)
    ym = np.average(y, weights=w)
    xm = np.average(X, axis=0, weights=w)
    A = np.vstack([(X - xm) * sw[:, None], np.sqrt(lam) * np.eye(X.shape[1])])
    b = np.concatenate([(y - ym) * sw, np.zeros(X.shape[1])])
    r = lsq_linear(A, b, bounds=(0, np.inf))
    return r.x, ym - xm @ r.x


def train(P, F, targets, lam):
    W = {}
    for g in GROUPS:
        tr = P[(P.grp == g) & P.season1.isin(targets)]
        if len(tr) < 30:
            continue
        X, names = design(F, g, tr.index)
        coef, b0 = fit_w(X, tr.pm1.to_numpy(), tr.sn1.to_numpy().astype(float), lam)
        W[g] = (coef, b0, names)
    return W


def predict(F, W, g, idx):
    if g not in W:
        return np.zeros(len(idx))
    X, _ = design(F, g, idx)
    return X @ W[g][0]          # position-relative: no intercept


def wmse(e, w):
    return float(np.sum(w * e * e) / np.sum(w))


def tpaired(a, b, w=None):
    d = a - b
    w = np.ones(len(d)) if w is None else w
    W = w.sum(); mu = np.sum(w * d) / W
    var = np.sum(w * (d - mu) ** 2) / W
    neff = W ** 2 / np.sum(w * w)
    return float(mu / math.sqrt(var / neff)) if var > 0 else 0.0


def pxp_rows():
    """the board's pXP/60 for every (season, gsis id), each target season predicted from a fit that leaves it out (the
    published test's own protocol) and rXP/60"""
    import nfl_rate_research as RR
    D = RR.load()
    ros = {}
    for y in YEARS:
        r = pd.read_parquet(os.path.join(C, f'roster_{y}.parquet'), columns=['pfr_id', 'gsis_id'])
        ros.update({a: b for a, b in zip(r.pfr_id, r.gsis_id) if isinstance(a, str) and isinstance(b, str)})
    targets = list(range(2017, 2026))
    out = {}
    for ty in targets:
        tr = [t for t in targets if t != ty and t - 1 in D]
        m, b, xb = RR.means(D, tr)
        mq = RR.mslopes(D, tr, m) if RR.MK.load() else None
        K = RR.fit_k(D, tr, 'marcelM', m, b, xb, mq=mq)
        y = ty - 1
        for pid, r in D[y].items():
            g = ros.get(pid)
            if g:
                out[(y, g)] = (RR.pred(D, y, pid, 'marcelM', K, m, b, xb, mq=mq), RR.R.rate(r))
    return out


def main():
    d = load()
    Z = zparts(d)
    K = split_k(d, Z)
    print('K', {f'{g}:{n}': k for (g, n), k in K.items()})
    P = pairs(d)
    # pooling weights and ridge picked on the tune seasons: leave one tune target out
    best = None
    for wts in ((1.0,), (1.0, .5), (1.0, .7, .5), (1.0, 1.0, 1.0)):
        F = pooled(d, Z, K, wts)
        for lam in (3, 10, 30, 100, 300):
            e, w = [], []
            for ty in TUNE:
                W = train(P, F, [t for t in TUNE if t != ty], lam)
                for g in GROUPS:
                    te = P[(P.grp == g) & (P.season1 == ty)]
                    pr = predict(F, W, g, te.index) + (W[g][1] if g in W else 0)
                    e.append(pr - te.pm1.to_numpy()); w.append(te.sn1.to_numpy())
            s = wmse(np.concatenate(e), np.concatenate(w).astype(float))
            print('tune', wts, lam, round(s * 1e4, 4), flush=True)
            if best is None or s < best[0]:
                best = (s, wts, lam)
    _, WTS, LAM = best
    F = pooled(d, Z, K, WTS)
    PX = pxp_rows()
    # held out, walk forward
    rows = []
    for ty in HELD:
        W = train(P, F, [t for t in range(2017, ty)], LAM)
        tr = P[P.season1 < ty]; te = P[P.season1 == ty]
        for g in GROUPS:
            a = te[te.grp == g]
            if not len(a):
                continue
            b = tr[tr.grp == g]
            xs_tr, xs_te = predict(F, W, g, b.index), predict(F, W, g, a.index)
            px_tr = np.array([PX.get((s, p), (np.nan, np.nan))[0] for s, p in zip(b.season, b.pid)])
            px_te = np.array([PX.get((s, p), (np.nan, np.nan))[0] for s, p in zip(a.season, a.pid)])
            rx_tr = np.array([PX.get((s, p), (np.nan, np.nan))[1] for s, p in zip(b.season, b.pid)])
            rx_te = np.array([PX.get((s, p), (np.nan, np.nan))[1] for s, p in zip(a.season, a.pid)])
            pubs = {}
            for lab, key in PUBLIC.get(g, []):
                pubs[lab] = (public(d, Z, g, key, b.index), public(d, Z, g, key, a.index))

            def cal(xtr, xte):
                ok = ~np.isnan(xtr)
                A = np.column_stack([np.ones(ok.sum()), xtr[ok]])
                c, *_ = np.linalg.lstsq(A * np.sqrt(b.sn1.to_numpy()[ok])[:, None], b.pm1.to_numpy()[ok] * np.sqrt(b.sn1.to_numpy()[ok]), rcond=None)
                fill = np.where(np.isnan(xte), np.nanmean(xtr) if ok.any() else 0.0, xte)
                return c[0] + c[1] * fill
            rec = {'g': g, 'ty': ty, 'pid': a.pid.to_numpy(), 'y': a.pm1.to_numpy(), 'w': a.sn1.to_numpy().astype(float),
                   'xps': cal(xs_tr, xs_te), 'pxp': cal(px_tr, px_te), 'rxp': cal(rx_tr, rx_te), 'zero': np.full(len(a), np.average(b.pm1, weights=b.sn1)),
                   'has_pxp': ~np.isnan(px_te), 'xps_raw': xs_te * 60}
            for lab, (ptr, pte) in pubs.items():
                rec['pub:' + lab] = cal(ptr, pte)
            rows.append(rec)
    res = {'lam_pm': json.load(open(os.path.join(HERE, 'lam.json')))['lam'], 'wts': WTS, 'lam': LAM,
           'K': {f'{g}:{n}': int(k) for (g, n), k in K.items()}}
    # G2: player
    def g2(rs, keep=lambda r: np.ones(len(r['y']), bool)):
        y = np.concatenate([r['y'][keep(r)] for r in rs]); w = np.concatenate([r['w'][keep(r)] for r in rs])
        out = {}
        for k in ('xps', 'pxp', 'rxp', 'zero'):
            e = np.concatenate([r[k][keep(r)] for r in rs]) - y
            out[k] = e * e
        o = {k: round(float(np.sum(w * v) / np.sum(w)) * 1e4, 3) for k, v in out.items()}
        o['t_xps_pxp'] = round(tpaired(out['xps'], out['pxp'], w), 2)
        o['t_xps_zero'] = round(tpaired(out['xps'], out['zero'], w), 2)
        o['t_pxp_zero'] = round(tpaired(out['pxp'], out['zero'], w), 2)
        o['n'] = int(len(y))
        return o
    both = lambda r: r['has_pxp']
    res['G2'] = {'all': g2(rows, both)}
    res['G2']['byPos'] = {g: g2([r for r in rows if r['g'] == g], both) for g in GROUPS}
    res['G2']['bySeason'] = {str(t): g2([r for r in rows if r['ty'] == t], both) for t in HELD}
    pubres = {}
    for g in GROUPS:
        rs = [r for r in rows if r['g'] == g]
        for lab, _ in PUBLIC.get(g, []):
            y = np.concatenate([r['y'] for r in rs]); w = np.concatenate([r['w'] for r in rs])
            e_p = (np.concatenate([r['pub:' + lab] for r in rs]) - y) ** 2
            e_x = (np.concatenate([r['xps'] for r in rs]) - y) ** 2
            pubres[f'{g}:{lab}'] = {'pub': round(float(np.sum(w * e_p) / w.sum()) * 1e4, 3), 'xps': round(float(np.sum(w * e_x) / w.sum()) * 1e4, 3),
                                    't': round(tpaired(e_x, e_p, w), 2)}
    res['public'] = pubres
    # G1: team, next season EPA a play margin from season-S metric x next-season snap share
    res['G1'] = team_gate(d, P, F, PX, LAM)
    res['stability'] = stability(d, F, P)
    final = train(P, F, list(range(2017, 2026)), LAM)
    res['weights'] = {g: {n: round(float(c) * 60, 3) for n, c in zip(W_[2], W_[0])} for g, W_ in final.items()}
    json.dump(res, open(OUT_R, 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('wts', 'lam', 'G2', 'G1', 'public', 'weights')}, indent=1))


def public(d, Z, g, key, idx):
    if key == 'epacpoe':      # the public QB composite: EPA a dropback z plus CPOE z
        return Z[(g, 'epa')].z.reindex(idx).fillna(0).to_numpy() + Z[(g, 'cpoe')].z.reindex(idx).fillna(0).to_numpy()
    if key == 'rtgA':
        A = d.loc[idx]
        att = A.def_targets.clip(lower=1); cmp_ = A.def_completions_allowed; yds = A.def_yards_allowed; td = A.def_receiving_td_allowed
        a = ((cmp_ / att - .3) * 5).clip(0, 2.375); b = ((yds / att - 3) * .25).clip(0, 2.375); c = (td / att * 20).clip(0, 2.375)
        rt = -(a + b + c) / 6 * 100       # passer rating allowed without its interception term, sign flipped (up is good)
        return np.where(A.def_targets.to_numpy() > 0, rt.to_numpy(), np.nan)
    return Z[(g, key)].z.reindex(idx).to_numpy()


def team_gate(d, P, F, PX, lam):
    """team-season S+1: sum over his side's players of next-season snap share x his season-S value (the group's
    average when he has none: 0 for XPS, the season's snap-weighted mean pXP/60 at his group), offense + defense;
    calibrated on earlier seasons, scored held out"""
    A = d[d.half == 'all']
    rows = []
    for ty in range(2018, 2026):
        W = train(P, F, [t for t in range(2017, ty)], lam)
        prev = A[A.season == ty - 1]
        xs, px = {}, {}
        pxm = {}
        for g in GROUPS:
            a = prev[prev.grp == g]
            for pid, v in zip(a.pid, predict(F, W, g, a.index) * 60):
                xs[pid] = v
            vv = [(PX[(ty - 1, p_)][0], sn) for p_, sn in zip(a.pid, a.sn) if (ty - 1, p_) in PX]
            pxm[g] = sum(x * w for x, w in vv) / max(1, sum(w for _, w in vv))
            for p_ in a.pid:
                if (ty - 1, p_) in PX:
                    px[p_] = PX[(ty - 1, p_)][0]
        nxt = A[A.season == ty]
        for t, grp in nxt.groupby('team'):
            v = {}
            for sname, S_ in (('o', grp[grp.grp.isin(OFF)]), ('d', grp[grp.grp.isin(DEF)])):
                tot = S_.sn.sum()
                v['xs' + sname] = sum(sn / tot * xs.get(p_, 0.0) for p_, sn in zip(S_.pid, S_.sn))
                v['px' + sname] = sum(sn / tot * px.get(p_, pxm.get(g, 0.0)) for p_, g, sn in zip(S_.pid, S_.grp, S_.sn))
            m = float(grp.t_oepa.iloc[0] - grp.t_depa.iloc[0])
            pt = prev[prev.team == t]
            last = float(pt.t_oepa.iloc[0] - pt.t_depa.iloc[0]) if len(pt) else 0.0
            rows.append({'ty': ty, 'team': t, 'm': m, 'last': last, **v})
    T = pd.DataFrame(rows)
    out = {}
    E = {}
    for name, cols in (('xps', ['xso', 'xsd']), ('pxp', ['pxo', 'pxd']), ('last', ['last']), ('xps+last', ['xso', 'xsd', 'last']),
                       ('pxp+last', ['pxo', 'pxd', 'last'])):
        e = []
        for ty in HELD:
            tr, te = T[T.ty < ty], T[T.ty == ty]
            Xtr = np.column_stack([np.ones(len(tr))] + [tr[c] for c in cols])
            c, *_ = np.linalg.lstsq(Xtr, tr.m, rcond=None)
            Xte = np.column_stack([np.ones(len(te))] + [te[c] for c in cols])
            e.append((Xte @ c - te.m.to_numpy()) ** 2)
        E[name] = np.concatenate(e)
        H = T[T.ty.isin(HELD)]
        out[name] = {'mse': round(float(E[name].mean()) * 1e4, 3), 'r2': round(1 - float(E[name].mean()) / float(H.m.var(ddof=0)), 3)}
    out['t_xps_pxp'] = round(tpaired(E['xps'], E['pxp']), 2)
    out['t_xpsl_pxpl'] = round(tpaired(E['xps+last'], E['pxp+last']), 2)
    out['n'] = int(len(E['xps']))
    H = T[T.ty.isin(HELD)]
    out['r_xps'] = round(float(np.corrcoef(H.xso + H.xsd, H.m)[0, 1]), 3)
    out['r_pxp'] = round(float(np.corrcoef(H.pxo + H.pxd, H.m)[0, 1]), 3)
    return out


def stability(d, F, P):
    """year-to-year r of the season-alone XPS read (pooling off) and of PM, by group, 300+ snaps both seasons"""
    out = {}
    for g in GROUPS:
        a = P[(P.grp == g) & (P.sn >= 300) & (P.sn1 >= 300)]
        out[g] = {'pm': round(float(np.corrcoef(a.pm, a.pm1)[0, 1]), 3) if len(a) > 10 else None, 'n': int(len(a))}
    return out


if __name__ == '__main__':
    main()
