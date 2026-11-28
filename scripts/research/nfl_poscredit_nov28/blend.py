#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL OVR blend (Nov 28 2026, Noah: one scale won held out but "i dont want the whole board to just be QBs / skill position
players"). Grade = (1 - w) x the pooled pXP/60 z + w x the z within his position group, w on a grid. Held out the same way as
posscale.py (seasons 2016-24 -> next season's points, 300+ snaps); w chosen leave one season out. The position mix of the top 30
and top 100 on today's board (static/data/nfl-war.json, qualified) for each w.
python3 scripts/research/nfl_poscredit_nov28/blend.py -> research/nfl_poscredit.json 'blend'"""
import json, math, os, statistics as st, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
D = {y: {r['id']: r for r in json.load(open(os.path.join(ROOT, f'scripts/.cache/nfl/poscredit_{y}.json')))['rows']} for y in range(2016, 2026)}
K = json.load(open(os.path.join(ROOT, 'data/nfl_rate_fit.json')))['model']['K']
W = [i / 10 for i in range(11)]
SKILL = {'QB', 'WR', 'RB', 'TE'}


def pear(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def grade(rows, w):
    """rows (grp, rate) -> blended z"""
    by = {}
    for g, x in rows: by.setdefault(g, []).append(x)
    mu = {g: st.mean(v) for g, v in by.items()}; sd = {g: st.pstdev(v) or 1 for g, v in by.items()}
    a = [x for _, x in rows]; m, s = st.mean(a), st.pstdev(a)
    return [(1 - w) * (x - m) / s + w * (x - mu[g]) / sd[g] for g, x in rows]


R = {w: [] for w in W}
for y in range(2016, 2025):
    m = {}
    for r in D[y].values():
        m.setdefault(r['grp'], [0, 0]); m[r['grp']][0] += r['pts']; m[r['grp']][1] += r['sn']
    m = {g: v[0] / v[1] * 60 for g, v in m.items()}
    rows, tgt = [], []
    for pid, r in D[y].items():
        q = D[y + 1].get(pid)
        if r['grp'] not in K or r['sn'] < 300 or not q: continue
        rows.append((r['grp'], (r['pts'] / r['sn'] * 60 * r['sn'] + m[r['grp']] * K[r['grp']]) / (r['sn'] + K[r['grp']]))); tgt.append(q['pts'])
    for w in W: R[w].append(pear(grade(rows, w), tgt))
n = len(R[0.0])
loso = []   # w picked on the other seasons, scored on the held-out one
for i in range(n):
    best = max(W, key=lambda w: st.mean([v for j, v in enumerate(R[w]) if j != i])); loso.append(R[best][i])


def tstat(a, b):
    d = [x - y for x, y in zip(a, b)]; s = st.stdev(d)
    return round(st.mean(d) / (s / len(d) ** .5), 2) if s > 1e-12 else 0.0


live = [p for p in json.load(open(os.path.join(ROOT, 'static/data/nfl-war.json')))['players'] if p.get('pxp') is not None and p.get('q')]
mix = {}
for w in W:
    z = grade([(p.get('pos'), p['pxp']) for p in live], w)
    o = [p for _, p in sorted(zip(z, live), key=lambda t: -t[0])]
    mix[str(w)] = {'top30': dict(collections.Counter(p['pos'] for p in o[:30]).most_common()), 'skill30': sum(p['pos'] in SKILL for p in o[:30]),
                   'skill100': sum(p['pos'] in SKILL for p in o[:100]), 'top5': [p['n'] + ' ' + p['pos'] for p in o[:5]]}
out = {'r': {str(w): round(st.mean(R[w]), 3) for w in W}, 't_vs_pos': {str(w): tstat(R[w], R[1.0]) for w in W},
       't_vs_pooled': {str(w): tstat(R[w], R[0.0]) for w in W}, 'loso': round(st.mean(loso), 3), 'mix': mix, 'seasons': [2016, 2024]}
f = os.path.join(ROOT, 'research/nfl_poscredit.json'); A = json.load(open(f)); A['blend'] = out
open(f, 'w').write(json.dumps(A, indent=1) + '\n')
for w in W: print(w, out['r'][str(w)], out['t_vs_pos'][str(w)], out['t_vs_pooled'][str(w)], mix[str(w)]['skill30'], mix[str(w)]['skill100'], mix[str(w)]['top5'][:3])
print('loso', out['loso'])
