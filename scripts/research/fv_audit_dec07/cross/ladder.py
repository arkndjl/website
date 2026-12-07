"""Rarity check: today's boards against each board's stated ladder (data/fv_scale.json K = 3 a season, T = one 80 in five
seasons), a dry recompute of K and T from the tables on disk (fv_scale.compute(), no write), and the count at 50+ / 60+ / 70+
a class in history (data/fv_alltime.json, each player once at his draft-day grade; soccer and tennis by season).
    python3 scripts/research/fv_audit_dec07/cross/ladder.py   -> ladder.json
"""
import json, os, sys, collections as C
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import fv_scale
J = lambda p: json.load(open(os.path.join(ROOT, p)))
OUT = {}
cur = J('data/fv_scale.json')['boards']; new = fv_scale.compute()
OUT['scale'] = {b: {'K': cur[b]['K'], 'K_now': new.get(b, {}).get('K'), 'T': cur[b]['T'], 'T_now': new.get(b, {}).get('T')} for b in cur}
print('board  K stored / recomputed   T stored / recomputed')
for b, v in OUT['scale'].items(): print(' ', b, v)
def tab(d): return [dict(zip(d['cols'], r)) for r in d['rows']]
live = {
 'cfb (draft eligible, model rows)': ('cfb', [r for r in tab(J('static/data/cfb-all.json')) if r['draft27'] and r['src'] is None]),
 'cfb (all model rows)': ('cfb', [r for r in tab(J('static/data/cfb-all.json')) if r['src'] is None]),
 'cbb (board)': ('cbb', tab(J('static/data/cbb-all.json'))),
 'cbb (internationals)': ('cbb', tab(J('static/data/cbb-intl.json'))),
 'hockey (2027 draft board)': ('hockey', J('data/hockey.json')['board']),
 'hockey (pipeline, 5 classes)': ('hockey', J('data/hockey.json')['pipe']),
 'soccer': ('soccer', J('data/soccer_prospects.json')['board']),
 'atp': ('atp', J('data/tennis_prospects.json')['atp']['board']), 'wta': ('wta', J('data/tennis_prospects.json')['wta']['board']),
}
OUT['live'] = {}
print('\nlive board: n with mean above K (ladder says about 3 a season), headline 50+ / 60+ / 70+ / 80')
for lab, (b, rows) in live.items():
    K = cur[b]['K']; x = [r.get('fvx') for r in rows if isinstance(r.get('fvx'), (int, float))]; f = [r['fv'] for r in rows if isinstance(r.get('fv'), (int, float))]
    o = {'n': len(rows), 'aboveK': sum(1 for v in x if v > K), 'K': K, 'n50': sum(v >= 50 for v in f), 'n60': sum(v >= 60 for v in f), 'n70': sum(v >= 70 for v in f), 'n80': sum(v >= 80 for v in f), 'top': sorted(f)[-5:]}
    OUT['live'][lab] = o; print(' ', lab, o)
A = J('data/fv_alltime.json'); OUT['hist'] = {}
print('\nhistory (fv_alltime rows, each player once): players a class / season at 50+, 60+, 70+, 80 on the headline')
for sp in ('cfb', 'cbb', 'hockey', 'soccer', 'tennis'):
    rows = A[sp]['rows']; by = C.defaultdict(list)
    for r in rows:
        y = r.get('draft') or r.get('season'); by[y].append(r['fv'])
    ys = sorted(by); n = len(ys)
    o = {'years': [ys[0], ys[-1]], 'n': n, 'listed a year': round(len(rows) / n, 1)}
    for c in (50, 60, 70, 80):
        v = [sum(1 for f in by[y] if f >= c) for y in ys]; o['n%d a year' % c] = round(sum(v) / n, 2); o['n%d range' % c] = [min(v), max(v)]
    o['by year 60+'] = {y: sum(1 for f in by[y] if f >= 60) for y in ys}
    OUT['hist'][sp] = o; print(' ', sp, o)
print('\nkeys of a row:', {sp: list(A[sp]['rows'][0].keys())[:14] for sp in A if isinstance(A[sp], dict) and 'rows' in A[sp]})
json.dump(OUT, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ladder.json'), 'w'), indent=1)
