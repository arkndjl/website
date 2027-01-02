#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""X1 (prereg.md): xHold / xBreak as shown against the same with a slope on each side, next season's hold and break rates."""
import json
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tennis_nov13'))
from base import M, load_rows, live_P  # noqa: E402
import numpy as np  # noqa: E402


def gather():
    rows, _, _ = load_rows()
    m = M.Model(live_P(), M.CM_LAG); M.mark_two_week(rows)
    G, snaps, cur, yr = {}, [], None, None
    for r in rows:
        y = r[0] // 10000
        if yr is not None and y != yr and 2011 <= yr:
            day = (M.ymd(yr * 10000 + 1231) - M.DAY0).days
            for tour in ('atp', 'wta'):
                act = [p for p in m.last if p[0] == tour[0] and day - m.last[p] <= 364]
                top = sorted(act, key=lambda p: -m.elo[p][0])[:100]
                S = {p: m.pside(p, day) for p in act}
                cs, cr = (float(np.mean([S[p][i] for p in top])) for i in (0, 1))
                kb = [m._pt(p, day) for p in top]
                base = M.sig(m.mu_of(tour, 'H') + float(np.mean([x[0] - x[2] for x in kb])))     # the board's own level
                for p in act: snaps.append((yr, tour, p, S[p][0] - cs, S[p][1] - cr, base))
        yr = y
        if r[10] and r[11] and r[2] in M.TOUR_LV and r[0] >= 20120101:
            for p, a, b in ((r[7], r[10], r[11]), (r[8], r[11], r[10])):
                g = G.setdefault((p, y), [0, 0, 0, 0])
                g[0] += a[4]; g[1] += a[6] - a[5]; g[2] += b[4]; g[3] += b[6] - b[5]
        m.update(r)
    return snaps, G


def shown(d, base, side, k=1.0):
    p = np.clip(base + (d * k / 100 if side == 0 else -d * k / 100), .01, .99)
    g = np.array([M.p_game(x) for x in p])
    return 100 * (g if side == 0 else 1 - g)


if __name__ == '__main__':
    snaps, G = gather(); D = {}
    for y, t, p, s, r, b in snaps:
        g = G.get((p, y + 1))
        if g: D.setdefault((t, y + 1), []).append((s, r, b, g[0], 100 * (1 - g[1] / g[0]) if g[0] else 0, g[2], 100 * g[3] / g[2] if g[2] else 0))
    for k, v in D.items():
        a = np.array(v, float)
        D[k] = a[(a[:, 3] >= (500 if (a[:, 3] >= 500).sum() >= 20 else 150)) & (a[:, 5] >= 150)]
    res, per = {}, {}
    K = np.arange(.3, 1.31, .05)
    for side, nm in ((0, 'hold'), (1, 'break')):
        col = 4 if side == 0 else 6
        for t in ('atp', 'wta'):
            f = lambda y, k: shown(D[(t, y)][:, side], D[(t, y)][:, 2], side, k)  # noqa: E731
            for y in range(2015, 2027):
                tr = [q for q in range(2012, y) if len(D.get((t, q), ())) >= 20]
                if len(tr) < 3 or len(D.get((t, y), ())) < 20: continue      # the WTA's statistics start later
                Y = np.concatenate([D[(t, q)][:, col] for q in tr]); o = D[(t, y)][:, col]
                best = None
                for k in K:
                    X = np.concatenate([f(q, k) for q in tr]); a = (Y - X).mean(); e = ((Y - X - a) ** 2).mean()
                    if best is None or e < best[0]: best = (e, k, a)
                a1 = (Y - np.concatenate([f(q, 1.0) for q in tr])).mean()
                e1, e2 = ((o - f(y, 1.0) - a1) ** 2).mean(), ((o - f(y, best[1]) - best[2]) ** 2).mean()
                per.setdefault(y, []).append(e2 - e1); res.setdefault(f'{t} {nm}', []).append([y, len(o), round(e1, 2), round(e2, 2), round(float(best[1]), 2)])
    d = np.array([np.mean(per[y]) for y in sorted(per)])
    out = dict(d=round(float(d.mean()), 3), t=round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2), better=int((d < 0).sum()), of=len(d), rows=res)
    for k, v in res.items(): print(k, v[-4:], 'mean', np.mean([x[2] for x in v]).round(2), np.mean([x[3] for x in v]).round(2))
    print({k: out[k] for k in ('d', 't', 'better', 'of')})
    if '--ship' in sys.argv:            # the slopes on every season -> data/tennis_xhold.json, read by tennis_model.build
        sl = {}
        for t in ('atp', 'wta'):
            sl[t] = []
            for side, col in ((0, 4), (1, 6)):
                E = []
                for k in np.arange(.3, 1.31, .01):
                    z = np.concatenate([v[:, col] - shown(v[:, side], v[:, 2], side, k) for (q, _), v in D.items() if q == t])
                    E.append((((z - z.mean()) ** 2).mean(), round(float(k), 2)))
                sl[t].append(min(E)[1])
        m_ = {k: [round(float(np.mean([x[i] for x in v])), 2) for i in (2, 3)] for k, v in res.items()}
        json.dump(dict(asof='2026-11-10', slope=sl, t=out['t'], seasons=[out['better'], out['of']], mse=m_), open(os.path.join(HERE, '..', '..', '..', '..', 'data', 'tennis_xhold.json'), 'w'), indent=1)
        print(sl, m_)
    json.dump(out, open(os.path.join(HERE, 'xhold.json'), 'w'))
