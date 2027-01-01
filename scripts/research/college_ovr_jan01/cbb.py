# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College OVR (CBB) rate pick, registered in prereg.md (basketball section): which season rate reads next season's college
production best. Target = next season's rARKPM (xpm) for players with 300+ minutes in it, weighted by those minutes; the
predictors are this season's point-in-time columns of scripts/data/cbb_xpm_hist.json.gz: rARKPM (xpm), core pARKPM (px) and
the board's pARKPM (px2, what the board's pxn is for a returner). Target seasons through 2025-26 (2026-27 is the lockbox).
A pair by season: squared error difference against the arm before it, t on the season means. Newcomers and freshmen have no
row the season before; their part of pxn is the preseason prior that passed in scripts/research/ctx_nov27/cbb (r1b.json).
    python3 scripts/research/college_ovr_jan01/cbb.py   -> res_cbb.json"""
import gzip, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
d = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cbb_xpm_hist.json.gz')))
C = d['cols']; R = d['rows']
rows = R.items() if isinstance(R, dict) else R
by = {}
for k, v in rows:
    pid, y = k.rsplit('|', 1); by[(pid, int(y))] = dict(zip(C, v))
ARMS = ['xpm', 'px', 'px2']
sea = {}
for (pid, y), r in by.items():
    n = by.get((pid, y + 1))
    if not n or y + 1 > 2026 or (n.get('e') or 0) < 300 or n.get('xpm') is None: continue
    if any(r.get(a) is None for a in ARMS): continue
    sea.setdefault(y + 1, []).append((n['e'], n['xpm'], [r[a] for a in ARMS]))
def wmse(L, i): return sum(w * (t - p[i]) ** 2 for w, t, p in L) / sum(w for w, _, _ in L)
def wr(L, i):
    W = sum(w for w, _, _ in L); mx = sum(w * p[i] for w, _, p in L) / W; my = sum(w * t for w, t, _ in L) / W
    sxy = sum(w * (p[i] - mx) * (t - my) for w, t, p in L); sx = sum(w * (p[i] - mx) ** 2 for w, _, p in L); sy = sum(w * (t - my) ** 2 for w, t, _ in L)
    return sxy / math.sqrt(sx * sy)
allL = [x for L in sea.values() for x in L]
out = {'target': 'next-season rARKPM, 300+ minutes, minute weighted', 'n': len(allL), 'seasons': sorted(sea),
       'arms': {a: {'mse': round(wmse(allL, i), 4), 'r': round(wr(allL, i), 4)} for i, a in enumerate(ARMS)}, 'pairs': {}}
for j in (1, 2):
    dd = [wmse(sea[s], j) - wmse(sea[s], j - 1) for s in sorted(sea)]
    m = sum(dd) / len(dd); sd = math.sqrt(sum((x - m) ** 2 for x in dd) / (len(dd) - 1))
    out['pairs'][ARMS[j] + '_vs_' + ARMS[j - 1]] = {'d': round(m, 4), 't': round(m / (sd / math.sqrt(len(dd))), 2),
                                                   'better': sum(x < 0 for x in dd), 'of': len(dd)}
r1b = json.load(open(os.path.join(ROOT, 'scripts', 'research', 'ctx_nov27', 'cbb', 'r1b.json')))
out['newcomer_prior'] = {'src': 'scripts/research/ctx_nov27/cbb/r1b.json', 'mse': [r1b['mse_no_shrink'], r1b['mse_flat_prior_K300']], 't': r1b['t'], 'of': r1b['n']}
bar = json.load(open(os.path.join(ROOT, 'data', 'gate_bar_research.json')))['bar']['t']
out['bar'] = bar
out['ship'] = all(abs(p['t']) >= bar and p['d'] < 0 for p in out['pairs'].values())
json.dump(out, open(os.path.join(HERE, 'res_cbb.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
