#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Position-scaled NFL OVR vs one scale (Nov 28 2026): does grading pXP/60 within each position group (z within the group's
300+ snap players) track next season's points of value better than the one pooled rate? Seasons 2016-24 -> next season.
Reads the prep.py caches; writes posScale into research/nfl_poscredit.json. It lost (r .395 to .324); Noah shipped it anyway."""
import json, math, os, statistics as st
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
D = {y: {r['id']: r for r in json.load(open(os.path.join(ROOT, f'scripts/.cache/nfl/poscredit_{y}.json')))['rows']} for y in range(2016, 2026)}
K = json.load(open(os.path.join(ROOT, 'data/nfl_rate_fit.json')))['model']['K']


def pear(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


rp, rg = [], []
for y in range(2016, 2025):
    m = {}
    for r in D[y].values():
        m.setdefault(r['grp'], [0, 0]); m[r['grp']][0] += r['pts']; m[r['grp']][1] += r['sn']
    m = {g: v[0] / v[1] * 60 for g, v in m.items()}
    rows = []
    for pid, r in D[y].items():
        q = D[y + 1].get(pid)
        if r['grp'] not in K or r['sn'] < 300 or not q: continue
        rows.append((r['grp'], (r['pts'] / r['sn'] * 60 * r['sn'] + m[r['grp']] * K[r['grp']]) / (r['sn'] + K[r['grp']]), q['pts']))
    by = {}
    for g, x, _ in rows: by.setdefault(g, []).append(x)
    mu = {g: st.mean(v) for g, v in by.items()}; sd = {g: st.pstdev(v) for g, v in by.items()}
    tgt = [t for *_, t in rows]
    rp.append(pear([x for _, x, _ in rows], tgt)); rg.append(pear([(x - mu[g]) / sd[g] for g, x, _ in rows], tgt))
d = [a - b for a, b in zip(rg, rp)]
out = {'pooled': round(st.mean(rp), 3), 'byPos': round(st.mean(rg), 3), 't': round(st.mean(d) / (st.stdev(d) / len(d) ** .5), 2),
       'wins': sum(1 for x in d if x > 0), 'of': len(d), 'seasons': [2016, 2024], 'shipped': 'Noah, Nov 28 2026'}
f = os.path.join(ROOT, 'research/nfl_poscredit.json'); R = json.load(open(f)); R['posScale'] = out
open(f, 'w').write(json.dumps(R, indent=1) + '\n'); print(out)
