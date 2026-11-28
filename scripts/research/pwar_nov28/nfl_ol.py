#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL OL OVR (Nov 28 2026, Noah: "OL OVR is heavily deflated"). Same rows and target as
scripts/research/nfl_poscredit_nov28/blend.py (2016-24 -> next season's points, 300+ snaps, the group's K shrink). The
board grade is (1 - w) x pooled z + w x within-position z with w = .5 for every group. Candidates move one group's w
(OL, then each other group for comparison) and score next season's points r per season; paired t over the 9 seasons
against the shipped blend, and the OL share of the top 100 on today's board.
python3 scripts/research/pwar_nov28/nfl_ol.py -> research/pwar_round2.json 'nfl_ol'"""
import json, math, os, statistics as st, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
D = {y: {r['id']: r for r in json.load(open(os.path.join(ROOT, f'scripts/.cache/nfl/poscredit_{y}.json')))['rows']} for y in range(2016, 2026)}
K = json.load(open(os.path.join(ROOT, 'data/nfl_rate_fit.json')))['model']['K']
GR = ['QB', 'RB', 'WR', 'TE', 'OL', 'DL', 'LB', 'DB']


def pear(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def grade(rows, W):
    by = {}
    for g, x in rows: by.setdefault(g, []).append(x)
    mu = {g: st.mean(v) for g, v in by.items()}; sd = {g: st.pstdev(v) or 1 for g, v in by.items()}
    a = [x for _, x in rows]; m, s = st.mean(a), st.pstdev(a)
    return [(1 - W.get(g, .5)) * (x - m) / s + W.get(g, .5) * (x - mu[g]) / sd[g] for g, x in rows]


def seasons(W, tgt='pts'):
    out = []
    for y in range(2016, 2025):
        m = {}
        for r in D[y].values():
            m.setdefault(r['grp'], [0, 0]); m[r['grp']][0] += r['pts']; m[r['grp']][1] += r['sn']
        m = {g: v[0] / v[1] * 60 for g, v in m.items()}
        rows, t = [], []
        for pid, r in D[y].items():
            q = D[y + 1].get(pid)
            if r['grp'] not in K or r['sn'] < 300 or not q: continue
            rows.append((r['grp'], (r['pts'] / r['sn'] * 60 * r['sn'] + m[r['grp']] * K[r['grp']]) / (r['sn'] + K[r['grp']]))); t.append(q[tgt])
        out.append(pear(grade(rows, W), t))
    return out


def tstat(a, b):
    d = [x - y for x, y in zip(a, b)]; s = st.stdev(d)
    return round(st.mean(d) / (s / len(d) ** .5), 2) if s > 1e-12 else 0.0


base = seasons({})
res = {'base_r': round(st.mean(base), 4), 'OL': {}, 'each_w1': {}}
for w in (0, .25, .5, .6, .7, .75, .8, .9, 1.0):
    r = seasons({'OL': w}); res['OL'][str(w)] = {'r': round(st.mean(r), 4), 't': tstat(r, base)}
    print('OL w', w, res['OL'][str(w)], flush=True)
for g in GR:
    r = seasons({g: 1.0}); res['each_w1'][g] = {'r': round(st.mean(r), 4), 't': tstat(r, base)}
print(res['each_w1'])
live = [p for p in json.load(open(os.path.join(ROOT, 'static/data/nfl-war.json')))['players'] if p.get('pxp') is not None and p.get('q')]
mix = {}
for w in (.5, .75, 1.0):
    z = grade([(p.get('pos'), p['pxp']) for p in live], {'OL': w})
    o = [p for _, p in sorted(zip(z, live), key=lambda t: -t[0])]
    mix[str(w)] = {'OL_top100': sum(p['pos'] == 'OL' for p in o[:100]), 'OL_top30': sum(p['pos'] == 'OL' for p in o[:30]),
                   'bestOLrank': next(i for i, p in enumerate(o) if p['pos'] == 'OL') + 1}
res['mix'] = mix
print(mix)
f = os.path.join(ROOT, 'research/pwar_round2.json'); A = json.load(open(f)) if os.path.exists(f) else {}
A['nfl_ol'] = res; json.dump(A, open(f, 'w'), indent=1)
