#!/usr/bin/env python3
"""CFB: a market rating beside the ranking's own rating and FPI (prereg.md, "After FPI").
python3 scripts/research/rank_vs_public_dec09/cfb_market.py   (after cfb.mjs)

mkt(team, week) = ridge ratings on what the season's earlier closes said beyond the ranking's own gap: for every lined
FBS game before the week, close - (own gap + home) = r_h - r_a, ridge lam, so a team with no closes sits at 0. The
ranking's margin is then a x own gap + c x mkt gap (+ b x FPI gap from 2023) + home, weights from the seasons before."""
import gzip, json, os, sys
from datetime import datetime, timedelta
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core as K


def main():
    W = json.load(gzip.open(os.path.join(K.CA, 'cfb', 'walk.json.gz'), 'rt')); feats = W['feats']
    F = json.load(gzip.open(os.path.join(K.ROOT, 'scripts', 'data', 'public_ratings', 'cfb_fpi.json.gz'), 'rt'))
    runs = {int(S): sorted((datetime.strptime(lu[:16], '%Y-%m-%dT%H:%M'), v) for lu, v in L) for S, L in F.items()}
    G = sorted([g for g in W['games'] if g['y'] is not None and not g['fcs']], key=lambda g: g['date'])
    def rgap(g):
        b = W['betas'].get(str(g['S'])); T = W['snaps'][str(g['S'])].get(str(g['w']))
        return sum(b[j + 1] * (T[g['h']][j] - T[g['a']][j]) for j in range(len(feats))) if b and T else np.nan
    def fgap(g):
        k = datetime.strptime(g['date'][:16], '%Y-%m-%dT%H:%M') - timedelta(hours=6); b = None
        for t, v in runs.get(g['S'], []):
            if t <= k:
                b = v
        return b[g['h']] - b[g['a']] if b and g['h'] in b and g['a'] in b else np.nan
    S = np.array([g['S'] for g in G]); y = np.array([g['y'] for g in G], float); wk = np.array([g['w'] for g in G])
    home = np.array([0. if g['n'] else 1. for g in G]); line = np.array([g['line'] if g['line'] is not None else np.nan for g in G])
    day = np.array([(datetime.strptime(g['date'][:16], '%Y-%m-%dT%H:%M') - timedelta(hours=5)).strftime('%Y-%m-%d') for g in G])
    rg = np.array([rgap(g) for g in G]); fg = np.array([fgap(g) for g in G])
    def mkt(lam, hfa=2.5):
        out = np.full(len(G), np.nan)
        for s in sorted(set(S)):
            for w in sorted(set(wk[S == s])):
                te = np.where((S == s) & (wk == w))[0]; tr = np.where((S == s) & (wk < w) & ~np.isnan(line) & ~np.isnan(rg))[0]
                if not len(tr):
                    out[te] = 0; continue
                ts = sorted({G[i][k] for i in tr for k in 'ha'}); ix = {t: j for j, t in enumerate(ts)}
                A = np.zeros((len(tr), len(ts)))
                for r, i in enumerate(tr):
                    A[r, ix[G[i]['h']]] = 1; A[r, ix[G[i]['a']]] = -1
                e = line[tr] - (rg[tr] + hfa * home[tr])
                r_ = np.linalg.solve(A.T @ A + lam * np.eye(len(ts)), A.T @ e)
                out[te] = [r_[ix[G[i]['h']]] if G[i]['h'] in ix else 0 for i in te]
                out[te] -= [r_[ix[G[i]['a']]] if G[i]['a'] in ix else 0 for i in te]
        return out
    def wf(cols, first, base_cols):
        ok = ~np.isnan(line) & ~np.isnan(rg) & np.all(~np.isnan(np.column_stack(cols + base_cols)), axis=1)
        pb, ps = np.full(len(G), np.nan), np.full(len(G), np.nan); co = {}
        for s in sorted(set(S[ok])):
            tr = ok & (S < s) & (S >= first - 1 if first > 2020 else True); te = ok & (S == s)
            if s < first or tr.sum() < 400:
                continue
            Xb = np.column_stack(base_cols + [home]); Xs = np.column_stack(base_cols + cols + [home])
            pb[te] = Xb[te] @ np.linalg.lstsq(Xb[tr], y[tr], rcond=None)[0]
            c = np.linalg.lstsq(Xs[tr], y[tr], rcond=None)[0]; ps[te] = Xs[te] @ c; co[int(s)] = [round(float(v), 3) for v in c]
        return pb, ps, co
    def blk(pb, ps, m):
        m = m & ~np.isnan(ps); d = np.abs(ps - y) - np.abs(pb - y)
        return {'n': int(m.sum()), 'base': round(float(np.abs(pb - y)[m].mean()), 4), 'with': round(float(np.abs(ps - y)[m].mean()), 4), 't': round(K.ct(d[m], day[m]), 2)}
    out = {'lam': {}}
    # lam picked on 2018-21 alone, beside the own rating (no FPI values before 2023)
    for lam in (.25, .5, 1, 2, 4, 8):
        mg = mkt(lam); pb, ps, co = wf([mg], 2018, [rg])
        out['lam'][lam] = {'tune2018_21': blk(pb, ps, (S >= 2018) & (S <= 2021)), 'held2022_25': blk(pb, ps, S >= 2022)}
        print(lam, json.dumps(out['lam'][lam]))
    best = min(out['lam'], key=lambda l: out['lam'][l]['tune2018_21']['with']); mg = mkt(best); out['pick'] = best
    # beside the ranking with FPI: 2024-25 (weights from 2023 on)
    pb, ps, co = wf([mg], 2024, [rg, fg]); out['withFpi'] = {'held2024_25': blk(pb, ps, S >= 2024), 'coef': co,
        'bySeason': {int(s): blk(pb, ps, S == s) for s in (2024, 2025)}}
    okf = ~np.isnan(ps)
    Xf = np.column_stack([fg, home]); pf = np.full(len(G), np.nan)
    for s in (2024, 2025):
        tr = ~np.isnan(fg) & ~np.isnan(line) & (S == 2023) | (~np.isnan(fg) & ~np.isnan(line) & (S < s) & (S >= 2023)); te = okf & (S == s)
        pf[te] = Xf[te] @ np.linalg.lstsq(Xf[tr], y[tr], rcond=None)[0]
    m = okf & (S >= 2024); d = np.abs(ps - y) - np.abs(pf - y)
    out['withFpi']['fpiAlone'] = round(float(np.abs(pf - y)[m].mean()), 4); out['withFpi']['tVsFpi'] = round(K.ct(d[m], day[m]), 2)
    out['withFpi']['close'] = round(float(np.abs(line - y)[m].mean()), 4)
    print(json.dumps(out['withFpi']))
    # the live ranking's own market term (MDIS in cfb_model.mjs: a running gap of the close over the game model's margin,
    # k .2 a game), point in time, as the thing the ridge rating has to beat
    d = {}; cur = None; mdv = {}
    for g in sorted([g for g in W['games'] if g['y'] is not None], key=lambda g: g['date']):
        if g['S'] != cur:
            d = {}; cur = g['S']
        mdv[g['id']] = d.get(g['h'], 0) - d.get(g['a'], 0)
        if g['line'] is not None:
            e = (g['line'] - g['m']) - mdv[g['id']]; d[g['h']] = d.get(g['h'], 0) + .2 * e; d[g['a']] = d.get(g['a'], 0) - .2 * e
    md = np.array([mdv[g['id']] for g in G]); live = {}
    for nm, base, add in (('mdisOnFpi', [rg, fg], [md]), ('ridgeOnLive', [rg, fg, md], [mg]), ('ridgeForMdis', [rg, fg, md], None)):
        if add is None:
            _, p1, _ = wf([md], 2024, [rg, fg]); _, p2, _ = wf([mg], 2024, [rg, fg]); live[nm] = blk(p1, p2, S >= 2024)
        else:
            pb, ps, co = wf(add, 2024, base); live[nm] = blk(pb, ps, S >= 2024); live[nm]['coef'] = co
        print(nm, json.dumps(live[nm]))
    for nm, base, add in (('mdisOwn', [rg], [md]),):
        pb, ps, co = wf(add, 2018, base); live[nm] = {'tune2018_21': blk(pb, ps, (S >= 2018) & (S <= 2021)), 'held2022_25': blk(pb, ps, S >= 2022)}; print(nm, json.dumps(live[nm]))
    _, p1, _ = wf([md], 2018, [rg]); _, p2, _ = wf([mg], 2018, [rg]); live['ridgeForMdisOwn'] = {'tune2018_21': blk(p1, p2, (S >= 2018) & (S <= 2021)), 'held2022_25': blk(p1, p2, S >= 2022)}
    print('ridgeForMdisOwn', json.dumps(live['ridgeForMdisOwn']))
    # the live form against FPI alone, and the running gap's speed (k .2 shipped) picked on 2018-21
    _, p1, _ = wf([md], 2024, [rg, fg]); m = ~np.isnan(p1) & ~np.isnan(pf) & (S >= 2024); dd = np.abs(p1 - y) - np.abs(pf - y)
    live['liveVsFpi'] = {'n': int(m.sum()), 'live': round(float(np.abs(p1 - y)[m].mean()), 4), 'fpi': round(float(np.abs(pf - y)[m].mean()), 4),
                         'close': round(float(np.abs(line - y)[m].mean()), 4), 't': round(K.ct(dd[m], day[m]), 2)}
    print('liveVsFpi', json.dumps(live['liveVsFpi']))
    def mdk(k):
        d = {}; cur = None; v = {}
        for g in sorted([g for g in W['games'] if g['y'] is not None], key=lambda g: g['date']):
            if g['S'] != cur:
                d = {}; cur = g['S']
            v[g['id']] = d.get(g['h'], 0) - d.get(g['a'], 0)
            if g['line'] is not None:
                e = (g['line'] - g['m']) - v[g['id']]; d[g['h']] = d.get(g['h'], 0) + k * e; d[g['a']] = d.get(g['a'], 0) - k * e
        return np.array([v[g['id']] for g in G])
    _, pk0, _ = wf([md], 2018, [rg]); live['k'] = {}
    for k in (.1, .3, .4, .5):
        _, pk, _ = wf([mdk(k)], 2018, [rg]); live['k'][k] = {'tune2018_21': blk(pk0, pk, (S >= 2018) & (S <= 2021)), 'held2022_25': blk(pk0, pk, S >= 2022)}
        print('k', k, json.dumps(live['k'][k]))
    out['live'] = live
    R = json.load(open(K.OUT)); R['cfb']['marketArm'] = out; json.dump(R, open(K.OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
