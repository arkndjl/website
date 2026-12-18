#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""D2 (prereg.md): keeper goals saved read on shots on target only, against the live measure (every non-penalty shot
faced), split-half inside a season. Needs the Understat match cache (scripts/.cache/soccer/us, usm).
    python3 scripts/research/arkmetrics_dec17/soccer/d2_keepers.py -> results.json 'D2', and the keeper-season totals
    in scripts/.cache/soccer/arkm_gk.json.gz for P1"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import soccer_data as D, soccer_players as P, soccer_sv as ARKSV
from common import put, tstat

S1 = 2026
GRID = [0, 250, 500, 1000, 1500, 2000, 3000, 4000, 6000, 8000, 12000, 20000, 40000, 1e9]
SIT = ('OpenPlay', 'FromCorner', 'SetPiece', 'DirectFreekick')
CACHE = os.path.join(ROOT, 'scripts', '.cache', 'soccer', 'arkm_gk.json.gz')
f = P.f


def keeper_spells(m):
    """per side: [(player id, minute on, minute off)] of the starting keeper and any keeper who came on, as parse_match"""
    out = {}
    for s in 'ha':
        rs = {}
        for r in m['ro'][s]:
            if all(str(q.get('player_id')) != str(r.get('player_id')) for q in rs.values()):
                rs[r['id']] = r
        start = {}
        for r in rs.values():
            if int(f(r.get('positionOrder'))) < 17 and str(r.get('roster_out')) in ('0', 'None', ''):
                start[r['id']] = 0
        for _ in range(6):
            for r in rs.values():
                ro_ = str(r.get('roster_out') or '0')
                if r['id'] not in start and ro_ in start and ro_ in rs:
                    start[r['id']] = start[ro_] + int(f(rs[ro_]['time']))
        sp = []
        for r in rs.values():
            mins = int(f(r['time']))
            if r['position'] != 'GK' or mins <= 0 or r['id'] not in start:
                continue
            a = start[r['id']]; b = min(90, a + mins)
            sp.append((str(r['player_id']), a, b, b - a if b > a else mins))
        out[s] = sp
    return out


def collect():
    """one record a keeper-match: [lg, S, pid, match order, minutes, live goals saved, [[xG, situation, goal] on target]]"""
    if os.path.exists(CACHE):
        return D.load(CACHE)
    recs = []
    for S in range(P.FIRST, S1 + 1):
        for lg in D.BIG5:
            d = D.us_league(lg, S)
            ms = sorted((m for m in (d or {}).get('matches', []) if m['res']), key=lambda m: str(m.get('t')))
            for i, mt in enumerate(ms):
                m = D.us_match(mt['id'])
                if not m:
                    continue
                sp = keeper_spells(m)
                for s in 'ha':
                    o = 'a' if s == 'h' else 'h'
                    for pid, a, b, mins in sp[s]:
                        live, sot = 0.0, []
                        for x in m['sh'].get(o, []):
                            mn = int(f(x[0]))
                            if x[4] == 'Penalty' or not (a <= mn < b or (b >= 90 and mn >= 90)):
                                continue
                            live += f(x[1]) - (x[3] == 'Goal')
                            if x[3] in ('Goal', 'SavedShot'):
                                sot.append([round(f(x[1]), 4), SIT.index(x[4]) if x[4] in SIT else 0, int(x[3] == 'Goal')])
                        recs.append([lg, S, pid, i, mins, round(live, 4), sot])
        print(S, len(recs), flush=True)
    D.save(CACHE, recs)
    return recs


def design(shots):
    a = np.array(shots, float)
    x = np.clip(a[:, 0], .005, .98)
    X = np.zeros((len(a), 2 + len(SIT) - 1)); X[:, 0] = 1; X[:, 1] = np.log(x / (1 - x))
    for j in range(1, len(SIT)):
        X[:, 1 + j] = a[:, 1] == j
    return X, a[:, 2]


def logit_fit(X, y, it=25):
    b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ b)); w = p * (1 - p)
        b += np.linalg.solve(X.T @ (X * w[:, None]) + 1e-6 * np.eye(len(b)), X.T @ (y - p))
    return b


def saved_sot(recs):
    """goals saved on target for every record: each season's shots priced by the curve fit on the other seasons"""
    by = defaultdict(list)
    for i, r in enumerate(recs):
        for s in r[6]:
            by[r[1]].append((i, s))
    out = np.zeros(len(recs)); curve = {}
    for S in sorted(by):
        Xo, yo = design([s for T in by if T != S for _, s in by[T]])
        b = logit_fit(Xo, yo); curve[S] = [round(float(v), 4) for v in b]
        Xs, ys = design([s for _, s in by[S]])
        p = 1 / (1 + np.exp(-Xs @ b))
        for (i, _), pi, yi in zip(by[S], p, ys):
            out[i] += pi - yi
    return out, curve


def halves(recs, vals):
    acc = {}
    for r, v in zip(recs, vals):
        a = acc.setdefault((r[0], r[1], r[2]), [[0, 0.0], [0, 0.0]])
        h = a[r[3] % 2]; h[0] += r[4]; h[1] += v
    mu = defaultdict(lambda: [0.0, 0.0])
    for (lg, S, p), a in acc.items():
        for h in a:
            mu[(lg, S)][0] += h[1]; mu[(lg, S)][1] += h[0]
    pairs = []
    for (lg, S, p), ((ma, va), (mb, vb)) in acc.items():
        if ma < 90 or mb < 90:
            continue
        m = mu[(lg, S)][0] / mu[(lg, S)][1]
        pairs.append((S, ma, (va / ma - m) * 90, mb, (vb / mb - m) * 90))
    return pairs


def sse(pairs, k):
    e = z = 0.0
    for _, ma, xa, mb, xb in pairs:
        for m1, x1, m2, x2 in ((ma, xa, mb, xb), (mb, xb, ma, xa)):
            e += m2 * (x2 - x1 * m1 / (m1 + k)) ** 2; z += m2 * x2 ** 2
    return e, z


def split_half(pairs):
    a = np.array([[p[2], p[4]] for p in pairs]); w = np.array([min(p[1], p[3]) for p in pairs], float)
    mu = (a * w[:, None]).sum(0) / w.sum()
    r = float(((a[:, 0] - mu[0]) * (a[:, 1] - mu[1]) * w).sum() / math.sqrt(((a[:, 0] - mu[0]) ** 2 * w).sum() * ((a[:, 1] - mu[1]) ** 2 * w).sum()))
    seasons = sorted({p[0] for p in pairs}); ve, ks = {}, {}
    for S in seasons:
        o = [p for p in pairs if p[0] != S]
        k = min(GRID, key=lambda k: sse(o, k)[0]); ks[S] = k
        e, z = sse([p for p in pairs if p[0] == S], k); ve[S] = 1 - e / z
    kall = min(GRID, key=lambda k: sse(pairs, k)[0])
    e, z = sse(pairs, kall)
    return {'r': round(r, 3), 'n': len(pairs), 'k': kall if kall < 1e9 else None, 've': round(1 - e / z, 4),
            'veBySeason': {str(S): round(v, 4) for S, v in ve.items()}, 'kBySeason': sorted({(int(k) if k < 1e9 else -1) for k in ks.values()})}, ve


def describe(recs, sot, k):
    """ARKSVAR's same-season club goal difference R2 with the live keeper term and with the on-target one at its own k"""
    tot = defaultdict(float)
    for r, v in zip(recs, sot):
        tot[(r[0], r[1], r[2])] += v
    rows = [r for r in D.load(P.ROWS) if r['S'] <= S1]
    F = json.load(open(ARKSV.FIT)); ts = P.team_seasons(P.FIRST, S1)

    def r2(rs, F_):
        A = defaultdict(float)
        for r in ARKSV.sv_rows(rs, F_['shrink'], F_):
            kk = (r['lg'], r['S'], r['tid'])
            if kk in ts:
                A[kk] += r['min'] / (90 * ts[kk]['mp']) * ARKSV.value(r, F_)
        ks = sorted(A); x = np.array([A[q] for q in ks]); y = np.array([ts[q]['gd'] / ts[q]['mp'] for q in ks])
        g = defaultdict(list)
        for i, q in enumerate(ks):
            g[(q[0], q[1])].append(i)
        for ix in g.values():
            x[ix] -= x[ix].mean(); y[ix] -= y[ix].mean()
        return round(1 - float(np.mean((y - x) ** 2)) / float(np.mean(y ** 2)), 4)
    base = r2(rows, F)
    # a keeper's season total on target is shared over his club rows by minutes (two clubs in one league-season are rare)
    mins = defaultdict(float)
    for r in rows:
        if r['pos'] == 'GK':
            mins[(r['lg'], r['S'], r['p'])] += r['min']
    new = [dict(r, gks=tot.get((r['lg'], r['S'], str(r['p'])), 0.0) * r['min'] / max(1.0, mins[(r['lg'], r['S'], r['p'])])) if r['pos'] == 'GK' else r for r in rows]
    return base, r2(new, dict(F, kGk=k if k else 1e9))


def main():
    recs = collect()
    live = np.array([r[5] for r in recs]); sot, curve = saved_sot(recs)
    L, vl = split_half(halves(recs, live)); N, vn = split_half(halves(recs, sot))
    d = [vn[S] - vl[S] for S in sorted(vl)]
    t, p = tstat(d)
    base, new = describe(recs, sot, N['k'])
    res = {'seasons': [P.FIRST, S1], 'keeperMatches': len(recs), 'onTargetShots': int(sum(len(r[6]) for r in recs)), 'curve2026': curve[S1],
           'live': L, 'onTarget': N, 't': t, 'p': p, 'better': f'{sum(1 for x in d if x > 0)}/{len(d)}',
           'svarGdR2': {'live': base, 'onTarget': new},
           'pass': bool(N['r'] > L['r'] and t >= 2 and sum(1 for x in d if x > 0) * 2 > len(d) and new >= base - .002)}
    print(json.dumps(res, indent=1))
    put('D2', res)
    if res['pass']:                                      # the k soccer_sv.py --gkt reads
        fn = os.path.join(ROOT, 'research', 'soccer_sv_shrink.json'); R = json.load(open(fn))
        R['gkt'] = {'k': N['k'], 'splitHalfR': N['r'], 'n': N['n'], 've': N['ve'], 'liveR': L['r'], 'liveVe': L['ve'], 't': t,
                    'better': res['better'], 'seasons': res['seasons'], 'by': 'scripts/research/arkmetrics_dec17/soccer/d2_keepers.py'}
        json.dump(R, open(fn, 'w'), indent=1, allow_nan=False)


if __name__ == '__main__':
    main()
