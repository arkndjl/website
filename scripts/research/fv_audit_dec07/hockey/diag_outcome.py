"""Diagnostic 3: the outcome ladder. It is cut on raw pWAR (pw0). The site shows calibrated pWAR and WAR since Nov 28.
Same ladder (rarity cuts) rebuilt on each column: what the cuts are in shown units, how many picks change rung, and how
the live draft grade's class-out error reads against each. Also: NHL games counted on an 82-game schedule in short
seasons, and the 84-game season from 2026-27."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
out = {}
res = {}
for nm, val in (('pw0 (live)', None), ('pwar (shown)', 'pwar'), ('war (shown)', 'war')):
    W, rows, sc, tr, y, cls = load(val)
    F, p0 = draft_oof(tr, y, cls)
    res[nm] = (y, p0, [r['peak'] for r in tr], sc)
    print(nm, 'cuts', [(f, round(v, 2)) for f, v in sc['cuts']], 'LOCO mse', round(float(np.mean((p0 - y) ** 2)), 2))
    out[nm] = {'cuts': [[f, round(v, 2)] for f, v in sc['cuts']], 'mse': round(float(np.mean((p0 - y) ** 2)), 2)}
y0 = res['pw0 (live)'][0]
W, rows, sc, tr, y, cls = load()
g = np.array([bool(r['G']) for r in tr])
for nm in ('pwar (shown)', 'war (shown)'):
    y1 = res[nm][0]; m = ~g
    rung = lambda v: np.where(v >= 60, 60, np.where(v >= 50, 50, np.where(v >= 40, 40, 20)))
    d = {'r_fv': round(float(np.corrcoef(y0[m], y1[m])[0, 1]), 3), 'mean_abs_diff': round(float(np.abs(y0 - y1)[m].mean()), 2),
         'mean_abs_diff_40+': round(float(np.abs(y0 - y1)[m & ((y0 >= 40) | (y1 >= 40))].mean()), 2),
         'rung_changed_40+': int((rung(y0) != rung(y1))[m & ((y0 >= 40) | (y1 >= 40))].sum()), 'n_40+': int((m & ((y0 >= 40) | (y1 >= 40))).sum()),
         'moved_5+': int((np.abs(y0 - y1)[m] >= 5).sum()), 'moved_10+': int((np.abs(y0 - y1)[m] >= 10).sum())}
    for pos, pm in (('F', np.array([not r['G'] and not r['D'] for r in tr])), ('D', np.array([bool(r['D']) for r in tr]))):
        d['mean_' + pos] = [round(float(y0[pm].mean()), 2), round(float(y1[pm].mean()), 2)]
        d['60+_' + pos] = [int((y0[pm] >= 60).sum()), int((y1[pm] >= 60).sum())]
        d['50+_' + pos] = [int((y0[pm] >= 50).sum()), int((y1[pm] >= 50).sum())]
    out['vs ' + nm] = d; print(nm, d)
    big = sorted(zip(y1 - y0, [r['name'] for r in tr], y0, y1), key=lambda t: -abs(t[0]))[:12]
    print('  biggest moves', [(n, round(a), round(b)) for _, n, a, b in big])
    out['vs ' + nm]['biggest'] = [[n, round(float(a)), round(float(b))] for _, n, a, b in big]
# what the stated rungs are in shown units: the peak (best three of seven, per 82) of the pick at each rarity
print('ladder in each unit (peak, mean of best three seasons):')
for fv, per in H.CUTS:
    print(' ', fv, per, {nm: round(dict(res[nm][3]['cuts'])[fv], 2) for nm in res})
# games on an 82 game schedule in the short seasons (the WAR is scaled, the games are not)
Wt = H.war_tables()
def gp82(r):
    return sum((Wt.get(S, {}).get(r.get('id')) or {}).get('gp', 0) * 82 / H.SHORT.get(S, 82) for S in range(r['year'] + 1, r['year'] + 1 + H.WINDOW))
ys = []
for r in tr:
    q = dict(r); q['nhl_gp'] = gp82(r); ys.append(H.fv_of(q, sc))
ys = np.array(ys)
era = np.array(['2008-11' if c <= 2011 else '2012-15' if c <= 2015 else '2016-19' for c in cls])
out['gp82'] = {e: [round(float(y[era == e].mean()), 3), round(float(ys[era == e].mean()), 3)] for e in ('2008-11', '2012-15', '2016-19')}
print('mean outcome FV, games as counted vs games per 82', out['gp82'], 'rows moved', int((np.abs(ys - y) > .01).sum()),
      'goalies crossing the 50 game gate', int(sum(1 for r in tr if r['G'] and r['nhl_gp'] < 50 <= gp82(r))))
# SHORT against the season files' own team games
out['short'] = {str(S): [H.SHORT[S], json.load(open(os.path.join(H.WARD, f'{S}.json')))['games']] for S in H.SHORT}
print('SHORT vs season file games', out['short'], '| season_len 2027', D.season_len(2027), 'outcome() scales to 82 and reads 82 for every season not in SHORT')
# goalie rung hole
gy = y[g]
print('goalie outcome FV histogram', {b: int(((gy >= b) & (gy < b + 5)).sum()) for b in range(20, 80, 5)})
out['goalie_hist'] = {str(b): int(((gy >= b) & (gy < b + 5)).sum()) for b in range(20, 80, 5)}
sy = y[~g]
out['skater_hist'] = {str(b): int(((sy >= b) & (sy < b + 5)).sum()) for b in range(20, 80, 5)}
print('skater', out['skater_hist'])
json.dump(out, open(os.path.join(HERE, 'diag_outcome.json'), 'w'), indent=1)
