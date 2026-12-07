"""Diagnostic 1: class-out draft grade against the outcome, cut every way the brief names. No model change."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

W, rows, sc, tr, y, cls = load()
out = {}
print('cuts now', [(f, round(v, 3)) for f, v in sc['cuts']]); print('cuts fit', FITD['cuts'])
out['cuts_now'] = [[f, round(v, 3)] for f, v in sc['cuts']]; out['cuts_fit'] = FITD['cuts']
F, p0 = draft_oof(tr, y, cls)
print('LOCO mse', round(float(np.mean((p0 - y) ** 2)), 2), 'fit file', FITD['mse'])
band = lambda v: int(min(max(v, 20), 69.99) // 5 * 5)
table('band', [band(v) for v in p0], p0, y, cls, out)
table('position', ['G' if r['G'] else 'D' if r['D'] else 'F' for r in tr], p0, y, cls, out)


def lg(r):
    l = H.canon((r.get('d0') or {}).get('lg') or '') if r.get('d0') else None
    if l is None: return 'no line'
    if l in ('OHL', 'WHL', 'QMJHL'): return l
    if l in ('USHL', 'NTDP', 'USDP', 'USNTDP'): return 'USHL/NTDP'
    if l in H.NCAA or l == 'NCAA': return 'NCAA'
    if l in ('SHL', 'Liiga'): return l
    if l in ('KHL', 'MHL', 'VHL'): return 'KHL/MHL/VHL'
    g = H.group_of(l)
    if g == 'epro': return 'Europe pro other'
    if g == 'usjr': return 'NA jr A other'
    return 'Europe jr / other'
L = [lg(r) for r in tr]
table('league (draft-year line)', L, p0, y, cls, out)
table('league, skaters only', [l if not r['G'] else None for l, r in zip(L, tr)], p0, y, cls, out, order=sorted(set(L)))
table('league, top 64 picks', [l if r['pick'] <= 64 else None for l, r in zip(L, tr)], p0, y, cls, out, order=sorted(set(L)))


def agegrp(r):
    b = r.get('birth')
    if not b or r.get('age') is None: return 'no birth date'
    a = r['age']
    if a >= 19.71: return 'overager (2nd+ year)'
    if a >= 18.71: return 'late birthday (Sep 16-Dec 31)'
    mth = int(b[5:7])
    return 'Jan-Apr' if mth <= 4 else 'May-Sep 15'
A = [agegrp(r) for r in tr]
table('age', A, p0, y, cls, out)
table('age, top 64 picks', [a if r['pick'] <= 64 else None for a, r in zip(A, tr)], p0, y, cls, out, order=sorted(set(A)))
table('age, picks 65+', [a if r['pick'] > 64 else None for a, r in zip(A, tr)], p0, y, cls, out, order=sorted(set(A)))
sb = lambda p: '1-5' if p <= 5 else '6-15' if p <= 15 else '16-32' if p <= 32 else '33-64' if p <= 64 else '65-100' if p <= 100 else '101-150' if p <= 150 else '151+'
SO = ['1-5', '6-15', '16-32', '33-64', '65-100', '101-150', '151+']
table('slot band', [sb(r['pick']) for r in tr], p0, y, cls, out, order=SO)
for pos in 'FDG':
    table('slot band, ' + pos, [sb(r['pick']) if ('G' if r['G'] else 'D' if r['D'] else 'F') == pos else None for r in tr], p0, y, cls, out, order=SO, minn=5)
table('class', [int(c) for c in cls], p0, y, cls, out)
table('class, top 32', [int(c) if r['pick'] <= 32 else None for c, r in zip(cls, tr)], p0, y, cls, out, order=sorted(set(int(c) for c in cls)))
table('era', ['2008-11' if c <= 2011 else '2012-15' if c <= 2015 else '2016-19' for c in cls], p0, y, cls, out)
# class drift: residual on class year, one point a class
cm = np.array([(y - p0)[cls == c].mean() for c in sorted(set(cls))]); cy = np.array(sorted(set(cls)), float)
sl = np.polyfit(cy, cm, 1); r_ = np.corrcoef(cy, cm)[0, 1]
print('drift: residual slope a class', round(float(sl[0]), 3), 'r', round(float(r_), 2)); out['drift'] = {'slope': round(float(sl[0]), 3), 'r': round(float(r_), 2)}
# missing inputs
n = len(tr)
gaps = {'no id': sum(1 for r in tr if not r.get('id')), 'no birth': sum(1 for r in tr if not r.get('birth')), 'no ht': sum(1 for r in tr if not r.get('ht')),
        'skater no draft-year line': sum(1 for r in tr if not r['G'] and (not r.get('d0') or r['d0'].get('nhle') is None)), 'n': n}
allr = [r for r in rows if r['year'] >= 2020]
gaps['2020-26'] = {'n': len(allr), 'no id': sum(1 for r in allr if not r.get('id')), 'no birth': sum(1 for r in allr if not r.get('birth')),
                   'skater no draft-year line': sum(1 for r in allr if not r['G'] and (not r.get('d0') or r['d0'].get('nhle') is None))}
print(gaps); out['gaps'] = gaps
table('skater draft-year line', ['line' if (r.get('d0') and r['d0'].get('nhle') is not None) else 'no line' if not r['G'] else None for r in tr], p0, y, cls, out, order=['line', 'no line'])
# headline as displayed (stretched) against the outcome
import fv_scale as FS
hd = np.array([FS.fv_of('hockey', float(v)) for v in p0], float)
table('displayed FV band', [band(v) for v in hd], hd, y, cls, out)
# odds rungs by position and band
rung = {**FITD['odds'], **H.odds_fit(p0, y, (('p30', 30), ('p60', 60)))}
sig = lambda k, x: 1 / (1 + np.exp(-(rung[k][0] + rung[k][1] * (x - 30))))
od = []
for nm, m in [('all', np.ones(len(y), bool)), ('F', np.array([not r['G'] and not r['D'] for r in tr])), ('D', np.array([bool(r['D']) for r in tr])), ('G', np.array([bool(r['G']) for r in tr])),
              ('grade 45+', p0 >= 45), ('grade 55+', p0 >= 55), ('top 10 picks', np.array([r['pick'] <= 10 for r in tr]))]:
    row = {'g': nm, 'n': int(m.sum())}
    for k, c in (('p40', 40), ('p50', 50), ('p60', 60)):
        row[k + '_given'] = round(float(sig(k, p0[m]).mean()), 3); row[k + '_was'] = round(float((y[m] >= c).mean()), 3)
    od.append(row); print(row)
out['odds'] = od
# rarity: shares a class against the ladder (45 / 20 / 5 picks a class of ~212)
rar = []
for c in sorted(set(cls)):
    m = cls == c
    rar.append({'class': int(c), 'n': int(m.sum()), '40+': int((y[m] >= 40).sum()), '50+': int((y[m] >= 50).sum()), '60+': int((y[m] >= 60).sum()), '70+': int((y[m] >= 70).sum()),
                'G40+': int(sum(1 for r, v in zip(tr, y) if r['year'] == c and r['G'] and v >= 40)), 'G': int(sum(1 for r in tr if r['year'] == c and r['G']))})
    print(rar[-1])
out['rarity'] = rar
tot = {k: round(float(np.mean([r[k] for r in rar])), 1) for k in ('40+', '50+', '60+', '70+', 'G40+', 'G')}
print('mean a class', tot, 'ladder 45 / 20 / 5 / 1'); out['rarity_mean'] = tot
g = np.array([bool(r['G']) for r in tr])
print('goalies: n', int(g.sum()), 'share 40+', round(float((y[g] >= 40).mean()), 3), '50+', round(float((y[g] >= 50).mean()), 3), '60+', round(float((y[g] >= 60).mean()), 3),
      '| skaters 40+', round(float((y[~g] >= 40).mean()), 3), '50+', round(float((y[~g] >= 50).mean()), 3), '60+', round(float((y[~g] >= 60).mean()), 3))
out['goalie_share'] = {'n': int(g.sum()), '40+': round(float((y[g] >= 40).mean()), 3), '50+': round(float((y[g] >= 50).mean()), 3), '60+': round(float((y[g] >= 60).mean()), 3),
                       'sk40+': round(float((y[~g] >= 40).mean()), 3), 'sk50+': round(float((y[~g] >= 50).mean()), 3), 'sk60+': round(float((y[~g] >= 60).mean()), 3),
                       'gp50+': int(sum(1 for r in tr if r['G'] and r['nhl_gp'] >= 50)), 'gp1-49': int(sum(1 for r in tr if r['G'] and 0 < r['nhl_gp'] < 50))}
print(out['goalie_share'])
json.dump(out, open(os.path.join(HERE, 'diag_draft.json'), 'w'), indent=1)
