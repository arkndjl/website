"""Diagnostic 4: the live board, the pipeline and the provisional path as built today (data/hockey.json, read only),
the rank to slot map at the top, the class strength input, and what ship.patch would move."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
Hj = json.load(open(os.path.join(ROOT, 'data', 'hockey.json')))
out = {}
bd = Hj['board']; real = [b for b in bd if not b.get('prov')]; prov = [b for b in bd if b.get('prov')]
print('board', len(real), 'provisional shown', len(prov), 'counted', Hj['prov']['n'], 'pipeline', len(Hj['pipe']), 'asof', Hj['asof'])
rk = sorted(real, key=lambda b: b['rk'])
print('top ranks: rank -> expected slot, fvx, fv', [(b['rk'], b['xslot'], b['fvx'], b['fv']) for b in rk[:8]])
n = len(real); mlr = sum(math.log(b['rk']) for b in real) / n
print('board mean ln rank', round(mlr, 3), 'rank 1 slot', round(math.exp(mlr * (1 - .811)), 2), 'players with expected slot <= 32:', sum(1 for b in real if b['xslot'] <= 32))
out['board'] = {'n': n, 'prov_shown': len(prov), 'prov_n': Hj['prov']['n'], 'rank1_slot': round(math.exp(mlr * (1 - .811)), 2), 'slot_le_32': sum(1 for b in real if b['xslot'] <= 32),
                'top': [[b['rk'], b['name'], b['xslot'], b['fvx'], b['fv']] for b in rk[:8]]}
gaps = {'no age': sum(1 for b in real if b.get('age') is None), 'age estimated (month only)': sum(1 for b in real if b.get('ageEst')), 'no dob': sum(1 for b in real if not b.get('dob')),
        'no height': sum(1 for b in real if not b.get('ht')), 'no games this season': sum(1 for b in real if not b.get('gp')), 'under 20 games': sum(1 for b in real if (b.get('gp') or 0) < 20),
        'NHLe estimated': sum(1 for b in real if b.get('nhleEst')), 'goalies': sum(1 for b in real if b['pos'] == 'G')}
print('board gaps', gaps); out['board_gaps'] = gaps
from collections import Counter
print('board leagues', Counter(b['league'] for b in real).most_common(25))
unk = [l for l in set(b['league'] for b in real) if H.TK_LEAGUE.get(l, l) not in H.FITTED and not [k for k in H.FITTED if H.canon(k) == H.canon(H.TK_LEAGUE.get(l, l))]]
print('board leagues on the hand fallback factor', {l: sum(1 for b in real if b['league'] == l) for l in unk}); out['board_hand_leagues'] = {l: sum(1 for b in real if b['league'] == l) for l in unk}
print('class strength', Hj['classStrength']['live'], 'past range', min(Hj['classStrength']['byClass'].values()), max(Hj['classStrength']['byClass'].values()),
      {k: v for k, v in Hj['classStrength']['byClass'].items() if int(k) >= 2020})
out['cs'] = Hj['classStrength']
# scale of the two paths
pf = [b['fvx'] for b in prov]; rf = [b['fvx'] for b in real]
print('board fvx min / median / max', min(rf), float(np.median(rf)), max(rf), '| provisional shown fvx min / max', (min(pf), max(pf)) if pf else None,
      '| board rows under the best provisional', sum(1 for v in rf if pf and v < max(pf)))
out['paths'] = {'board_min': min(rf), 'board_max': max(rf), 'prov_max': max(pf) if pf else None, 'prov_min': min(pf) if pf else None, 'board_under_best_prov': sum(1 for v in rf if pf and v < max(pf))}
print('prov fit', {k: Hj['prov']['fit'][k] for k in ('classes', 'boardN', 'n', 'drafted', 'nhl', 'meanFv', 'mse', 'mseFlat', 'mseLate')}, 'calib', Hj['prov']['fit']['calib'])
print('prov fit asof', json.load(open(os.path.join(ROOT, 'data', 'hockey_prov_fit.json')))['asof'], '| draft fit asof', FITD['asof'])
# rank -> slot at the top: Central Scouting NA skaters, midterm rank against the June pick
W, rows, sc, tr, y, cls = load()
r2 = FITD['rank2slot']
for lo, hi in ((1, 3), (4, 10), (11, 30), (31, 100)):
    v = [(math.log(r['css']['mid']), math.log(r['pick'])) for r in rows if (r.get('css') or {}).get('cat') == 1 and r['css'].get('mid') and lo <= r['css']['mid'] <= hi]
    a = np.array(v)
    print(f'CSS midterm NA skater rank {lo}-{hi}: n', len(v), 'mean ln pick', round(float(a[:, 1].mean()), 3), 'line gives', round(float((r2['a'] + r2['b'] * a[:, 0]).mean()), 3),
          'geo mean pick', round(float(np.exp(a[:, 1].mean())), 1), 'vs', round(float(np.exp((r2['a'] + r2['b'] * a[:, 0]).mean())), 1))
# share of midterm-ranked NA skaters who were drafted at all (the line is fit on those drafted only)
# pipeline
pp = Hj['pipe']
print('pipeline by stage', Counter(p['k'] for p in pp), 'no NHLe line (skaters)', sum(1 for p in pp if p['pos'] != 'G' and p.get('nhle') is None), 'estimated line', sum(1 for p in pp if p.get('nhleEst')),
      'no age', sum(1 for p in pp if p.get('age') is None), 'goalies', sum(1 for p in pp if p['pos'] == 'G'))
out['pipe'] = {'by_stage': dict(Counter(str(p['k']) for p in pp)), 'no_line': sum(1 for p in pp if p['pos'] != 'G' and p.get('nhle') is None), 'goalies': sum(1 for p in pp if p['pos'] == 'G')}
# what ship.patch would move: birth month on the board (dob or Tankathon month), other junior at k2 and k4
S = json.load(open(os.path.join(HERE, 'fit_ship.json')))
bmv = []
for b in real:
    d = b.get('dob')
    if d: bmv.append((S['coef']['bm'] * (int(d[5:7]) - 6.5) / 5.5, b['name'], b['fvx'], d))
print('board birth months known', len(bmv), 'of', n, 'by third', Counter('Jan-Apr' if int(d[5:7]) <= 4 else 'May-Aug' if int(d[5:7]) <= 8 else 'Sep-Dec' for *_, d in bmv))
top = sorted(bmv, key=lambda t: -t[2])[:15]
print('top 15 of the board, birth month push', [(nm, d[5:7], round(v, 1)) for v, nm, f, d in top])
out['bm_board'] = [[nm, d, round(v, 2)] for v, nm, f, d in top]
jr = [p for p in pp if p['k'] in (2, 4) and p.get('league') and H.is_pro(p['league']) is False and H.canon(p['league']) not in H.CHL and H.group_of(p['league']) != 'ncaa' and p['league'] not in ('NHL', 'AHL')]
print('pipeline rows at k2 / k4 in junior outside the CHL', len(jr), Counter(p['league'] for p in jr).most_common(8), 'mean fvx', round(float(np.mean([p['fvx'] for p in jr])), 1) if jr else None)
out['ojr_pipe'] = len(jr)
json.dump(out, open(os.path.join(HERE, 'diag_live.json'), 'w'), indent=1)
