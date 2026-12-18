#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, CBB (Dec 17 2026), amendment 1 of prereg.md: R1 (which column should lead the returning tab) and P2
(availability on pARKPM). Reads the committed history files and the cached Barttorvik team results and game logs
(nothing from 2026-27), and adds its blocks to results.json.        python3 scripts/research/arkmetrics_dec17/cbb/run2.py"""
import json, math, os
from collections import defaultdict
import numpy as np
from run import H, HC, WHO, CACHE, HERE, GC, f, load, paired, REPL, PACE, WPP


def net_rating(y):
    t = json.load(open(os.path.join(CACHE, 'team_adj', f'tr{y}.json')))
    return {r[1]: float(r[4]) - float(r[6]) for r in t}


def main():
    res = json.load(open(os.path.join(HERE, 'results.json')))
    by = defaultdict(dict)                                   # season -> pid -> (team, minutes, xpm)
    for key, v in H['rows'].items():
        pid, y = key.split('|'); y = int(y); tm = WHO.get((pid, y))
        if tm and v[HC['xpm']] is not None and (v[HC['e']] or 0) > 0: by[y][pid] = (tm, float(v[HC['e']]), float(v[HC['xpm']]))

    def vorx(y):
        mu = sum(e * x for _, e, x in by[y].values()) / sum(e for _, e, _ in by[y].values())
        return {p: ((x * e + mu * 100) / (e + 100) - REPL) * e / 40 * PACE * WPP for p, (_, e, x) in by[y].items()}

    # ---- R1: the returning tab's lead column against next season's adjusted net rating
    KR = ('retmin', 'retv', 'retin', 'net'); D = {}
    for y in range(2008, 2026):
        v = vorx(y); nr0, nr1 = net_rating(y), net_rating(y + 1); tmin, tv, rmin, rv, inv = (defaultdict(float) for _ in range(5))
        for p, (tm, e, _) in by[y].items():
            tmin[tm] += e; tv[tm] += v[p]; nx = by[y + 1].get(p)
            if not nx: continue
            if nx[0] == tm: rmin[tm] += e; rv[tm] += v[p]
            else: inv[nx[0]] += v[p]
        rows = [(100 * rmin[t] / tmin[t], rv[t], rv[t] + inv[t], rv[t] + inv[t] - tv[t], nr1[t], nr1[t] - nr0[t])
                for t in nr1 if t in nr0 and tmin[t] >= 4000]
        D[y + 1] = np.array(rows, float)
    out = {}
    for ti, tn in ((4, 'next_rating'), (5, 'rating_change')):
        sse = {k: {} for k in KR}; sst = {}
        for n in D:
            tr = np.vstack([D[s] for s in D if s != n]); te = D[n]; sst[n] = float(((te[:, ti] - tr[:, ti].mean()) ** 2).mean())
            for j, k in enumerate(KR):
                b = np.polyfit(tr[:, j], tr[:, ti], 1); sse[k][n] = float(((te[:, ti] - np.polyval(b, te[:, j])) ** 2).mean())
        o = {}
        for k in KR:
            o[k] = {'r2': round(1 - sum(sse[k].values()) / sum(sst.values()), 4)}
            if k != 'retmin':
                t, w, m = paired([sse[k][n] - sse['retmin'][n] for n in D]); o[k].update({'t_vs_retmin': t, 'seasons_better': f'{w}/{m}'})
        out[tn] = o
    best = max((k for k in KR if k != 'retmin'), key=lambda k: out['next_rating'][k]['r2']); bt = out['next_rating'][best]
    w, m = map(int, bt['seasons_better'].split('/'))
    res['R1'] = {'what': 'one column of the returning tab against next season\'s Barttorvik adjusted net rating, slope fit on the other seasons, next seasons 2008-09 to 2025-26',
                 'team_seasons': int(sum(len(v) for v in D.values())), **out, 'best': best,
                 'pass': bool(bt['t_vs_retmin'] <= -2 and w > m - w and bt['r2'] > out['next_rating']['retmin']['r2'])}
    print('R1', json.dumps(res['R1']), flush=True)

    # ---- P2: availability (share of his team's games missed) on pARKPM board form, walking forward
    miss = {}
    for y in range(2017, 2026):
        gp, tg = defaultdict(set), defaultdict(set)
        for r in load(y):
            gp[str(r[GC['pid']])].add(r[GC['muid']]); tg[r[GC['team']]].add(r[GC['muid']])
        team_of = {}
        for r in load(y): team_of[str(r[GC['pid']])] = r[GC['team']]
        for p in gp: miss[(p, y)] = 1 - len(gp[p]) / max(1, len(tg[team_of[p]]))
    rows = defaultdict(list)
    for key, v in H['rows'].items():
        pid, y = key.split('|'); y = int(y); nx = H['rows'].get(f'{pid}|{y + 1}')
        if (pid, y) not in miss or not nx or v[HC['px2']] is None or nx[HC['xpm']] is None or (v[HC['e']] or 0) < 200 or (nx[HC['e']] or 0) < 200: continue
        rows[y].append((v[HC['px2']], miss[(pid, y)], nx[HC['xpm']], nx[HC['e']]))
    sse = {0: {}, 1: {}}; bs = []
    for n in range(2019, 2026):
        tr = np.array([r for s in rows if s < n for r in rows[s]], float); te = np.array(rows[n], float); w = np.sqrt(tr[:, 3])
        for a in (0, 1):
            X = np.column_stack([np.ones(len(tr)), tr[:, 0]] + ([tr[:, 1]] if a else [])); b = np.linalg.lstsq(X * w[:, None], tr[:, 2] * w, rcond=None)[0]
            Xh = np.column_stack([np.ones(len(te)), te[:, 0]] + ([te[:, 1]] if a else []))
            sse[a][n] = float((te[:, 3] * (te[:, 2] - Xh @ b) ** 2).sum() / te[:, 3].sum())
            if a: bs.append(float(b[2]))
    t, k, n_ = paired([sse[1][n] - sse[0][n] for n in sse[0]])
    res['P2'] = {'what': 'pARKPM board form + b x share of his team\'s games missed, against pARKPM recalibrated the same way, next-season rARKPM of 200+ minute returners, origins 2019-2025 (fit on the origins before, from 2017)',
                 'before_rmse': round(math.sqrt(np.mean(list(sse[0].values()))), 4), 'after_rmse': round(math.sqrt(np.mean(list(sse[1].values()))), 4),
                 't': t, 'seasons_better': f'{k}/{n_}', 'b_mean': round(float(np.mean(bs)), 4), 'pairs': int(sum(len(rows[n]) for n in range(2019, 2026))),
                 'mean_missed': round(float(np.mean([r[1] for n in rows for r in rows[n]])), 4), 'pass': bool(t <= -2 and k > n_ - k)}
    print('P2', json.dumps(res['P2']), flush=True)

    # Holm over all six (one-sided p from t on seasons - 1 degrees of freedom)
    from scipy import stats
    ps = {k: v['p'] for k, v in res['holm'].items() if k in ('S1', 'S2', 'S3', 'P1')}
    ps['R1'] = float(stats.t.cdf(bt['t_vs_retmin'], len(D) - 1)); ps['P2'] = float(stats.t.cdf(res['P2']['t'], 6))
    order = sorted(ps, key=ps.get); adj = {}; run_max = 0.0
    for i, kx in enumerate(order): run_max = max(run_max, min(1.0, (len(order) - i) * ps[kx])); adj[kx] = round(run_max, 5)
    res['holm6'] = {k: {'p': round(float(ps[k]), 5), 'p_holm': adj[k]} for k in ps}
    json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
    print(json.dumps(res['holm6']))


if __name__ == '__main__':
    main()
