"""Calibration tables, CFB signees 2011-19 (diagnostic, no prereg needed): grade given against FV reached."""
import json, os, collections
import numpy as np
from common import load, HERE, tstat
rows = load()
years = sorted({r['year'] for r in rows})
# rank of the held-out index inside the class (the ARK star tiers are counts a class: 6 / 35 / 102 / 265 / 611)
for y in years:
    cl = sorted([r for r in rows if r['year'] == y], key=lambda r: -r['idx'])
    for i, r in enumerate(cl): r['ir'] = i + 1
def tier(r):
    i = r['ir']; return '6 (1-6)' if i <= 6 else '5 (7-41)' if i <= 41 else '4 (42-143)' if i <= 143 else '3 (144-408)' if i <= 408 else '2 (409-1019)' if i <= 1019 else '1 (1020+)'
def cband(r):
    c = r.get('cRank')
    if not r.get('comp') or not c: return 'unrated'
    return '0001-3' if c <= 3 else '0004-10' if c <= 10 else '0011-25' if c <= 25 else '0026-60' if c <= 60 else '0061-143' if c <= 143 else '0144-400' if c <= 400 else '0401-1000' if c <= 1000 else '1001+'
def nsrc(r): return str((r['grade'] >= 60) + bool(r.get('comp')) + bool(r.get('ind'))) + ' services'
def srcset(r): return ('E' if r['grade'] >= 60 else '-') + ('C' if r.get('comp') else '-') + ('I' if r.get('ind') else '-')
CUTS = {'idx tier': tier, 'composite rank': cband, 'position': lambda r: r['g'], 'services': nsrc, 'service set (ESPN, 247 comp, On3 industry)': srcset,
        'level': lambda r: r['level'], 'class': lambda r: str(r['year']), 'size listed': lambda r: 'ht+wt' if r['ht'] and r['wt'] else 'missing',
        'era': lambda r: '2011-13' if r['year'] <= 2013 else '2014-16' if r['year'] <= 2016 else '2017-19'}
def cell(v):
    y = np.array([r['rfv'] for r in v]); o = {'n': len(v), 'reached': round(float(y.mean()), 2), 'r40': round(float((y >= 40).mean()), 3), 'r50': round(float((y >= 50).mean()), 3)}
    for k in ('idx', 'x1', 'y1', 'on1', 'x3'):
        o[k] = round(float(np.mean([r[k] for r in v])), 2 if k != 'on1' else 3)
    b = [r for r in v if r['B'] is not None]
    o['B'] = round(float(np.mean([r['B'] for r in b])), 2) if b else None
    o['B_reached'] = round(float(np.mean([r['rfv'] for r in b])), 2) if b else None
    # per-class bias t of each grade (given - reached), clustered by class
    for k in ('idx', 'x1', 'B'):
        d = []
        for yy in years:
            w = [r for r in v if r['year'] == yy and r.get(k) is not None]
            if len(w) >= 3: d.append(np.mean([r[k] - r['rfv'] for r in w]))
        o['t_' + k] = round(tstat(d), 2) if len(d) >= 4 else None
    return o
out = {}
for name, fn in CUTS.items():
    g = collections.defaultdict(list)
    for r in rows: g[fn(r)].append(r)
    out[name] = {k: cell(g[k]) for k in sorted(g)}
    print('\n##', name)
    print(f"{'cell':14s} {'n':>6s} {'reach':>6s} {'idx':>6s} {'xFV1':>6s} {'Y1FV':>6s} {'On1':>5s} {'xFV3':>6s} {'B':>6s} | bias t idx / xFV1 / B | 40+ 50+")
    for k, o in out[name].items():
        print(f"{k:14s} {o['n']:6d} {o['reached']:6.1f} {o['idx']:6.1f} {o['x1']:6.1f} {o['y1']:6.1f} {o['on1']:5.2f} {o['x3']:6.1f} {o['B'] if o['B'] is not None else float('nan'):6.1f} | {o['t_idx']} / {o['t_x1']} / {o['t_B']} | {o['r40']:.3f} {o['r50']:.3f}")
# overall error of each headline candidate
y = np.array([r['rfv'] for r in rows]); S = {}
for k in ('idx', 'x1', 'y1', 'x3'):
    p = np.array([r[k] for r in rows]); per = [float(np.mean([(r[k] - r['rfv']) ** 2 for r in rows if r['year'] == yy])) for yy in years]
    S[k] = {'mse': round(float(((p - y) ** 2).mean()), 2), 'bias': round(float((p - y).mean()), 2), 'r': round(float(np.corrcoef(p, y)[0, 1]), 3), 'slope': round(float(np.polyfit(p, y, 1)[0]), 2), 'byClass': [round(v, 1) for v in per]}
d = [np.mean([(r['x1'] - r['rfv']) ** 2 - (r['idx'] - r['rfv']) ** 2 for r in rows if r['year'] == yy]) for yy in years]
S['x1_minus_idx'] = {'gain': round(float(np.mean(d)), 2), 't': round(tstat(d), 2), 'won': f"{sum(v > 0 for v in d)}/9"}
top = [r for r in rows if r['ir'] <= 41]
d2 = [np.mean([(r['x1'] - r['rfv']) ** 2 - (r['idx'] - r['rfv']) ** 2 for r in top if r['year'] == yy]) for yy in years]
S['x1_minus_idx_top41'] = {'gain': round(float(np.mean(d2)), 2), 't': round(tstat(d2), 2), 'won': f"{sum(v > 0 for v in d2)}/9"}
# the two outcome paths on the same signee
bb = [r for r in rows if r['B'] is not None]
S['idx_vs_B'] = {'n': len(bb), 'r': round(float(np.corrcoef([r['idx'] for r in bb], [r['B'] for r in bb])[0, 1]), 3), 'meanDiff': round(float(np.mean([r['idx'] - r['B'] for r in bb])), 2),
                 'absDiff': round(float(np.mean([abs(r['idx'] - r['B']) for r in bb])), 2), 'share3plus': round(float(np.mean([abs(r['idx'] - r['B']) >= 3 for r in bb])), 3),
                 'mse_idx': round(float(np.mean([(r['idx'] - r['rfv']) ** 2 for r in bb])), 2), 'mse_B': round(float(np.mean([(r['B'] - r['rfv']) ** 2 for r in bb])), 2)}
dd = [np.mean([(r['B'] - r['rfv']) ** 2 - (r['idx'] - r['rfv']) ** 2 for r in bb if r['year'] == yy]) for yy in years]
S['idx_vs_B']['gain_idx_over_B'] = round(float(np.mean(dd)), 2); S['idx_vs_B']['t'] = round(tstat(dd), 2); S['idx_vs_B']['won'] = f"{sum(v > 0 for v in dd)}/9"
print('\n', json.dumps(S, indent=1))
out['summary'] = S
json.dump(out, open(os.path.join(HERE, 'calib_cfb.json'), 'w'), indent=1)
