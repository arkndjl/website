#!/usr/bin/env python3
"""Calibration cuts on the rows of rows.py (diagnostics, no model change). Residual = became minus given; t clustered by
board season. Preseason model board: 2009-16 class held out on the career outcome, 2017-20 forward on the six-season
outcome. Draft day: final seasons, exits 2009-16 class held out, exits 2017-20 forward, career outcome.
    python3 scripts/research/fv_audit_dec07/cbb_players/cuts.py  -> cuts.json"""
import gzip, json, math, os, pickle, sys
import numpy as np
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_fit as F
from fv_dist import fv_dist, cbb_z
R = pickle.load(gzip.open('/tmp/cbb_audit_rows.pkl.gz', 'rb'))
MID = {'A10', 'Amer', 'MWC', 'WCC', 'MVC', 'CUSA'}
OUT = {}


def ct(res, cl):
    """mean and cluster-robust t of residuals"""
    res = np.asarray(res, float); n = len(res)
    if n < 2: return (float(res.mean()) if n else None, None)
    m = res.mean(); g = defaultdict(float)
    for r, c in zip(res - m, cl): g[c] += r
    G = len(g)
    if G < 2: return float(m), None
    se = math.sqrt(sum(v * v for v in g.values()) * G / (G - 1)) / n
    return float(m), (float(m / se) if se > 0 else None)


def table(name, rows, key, given='h', out='y', minn=8):
    by = defaultdict(list)
    for r in rows:
        k = key(r)
        if k is not None: by[k].append(r)
    T = []
    for k in sorted(by, key=str):
        v = by[k]
        if len(v) < minn: continue
        m, t = ct([r[out] - r[given] for r in v], [r['year'] for r in v])
        T.append({'cut': str(k), 'n': len(v), 'given': round(float(np.mean([r[given] for r in v])), 1), 'became': round(float(np.mean([r[out] for r in v])), 1), 'diff': round(m, 2), 't': None if t is None else round(t, 2)})
    OUT[name] = T
    print('\n' + name)
    for x in T: print(f"  {x['cut']:22s} n {x['n']:5d}  given {x['given']:5.1f}  became {x['became']:5.1f}  diff {x['diff']:+6.2f}  t {x['t']}")


def band(h, cuts=(30, 35, 40, 45)):
    if h < cuts[0]: return None
    b = max(c for c in cuts if h >= c)
    return f'{b}+' if b == cuts[-1] else f'{b}-{cuts[cuts.index(b) + 1] - 1}'


def b2(h): return None if h < 30 else ('30-39' if h < 40 else '40+')
def lvl(c): return 'high' if c in F.POWER else 'mid' if c in MID else 'low'


P = R['pre']
sets = {'pre 2009-16 OOF': ([r for r in P if r['oof']], 'y'), 'pre 2017-20 fwd': ([r for r in P if 2017 <= r['year'] <= 2020 and r['yh'] is not None], 'yh')}
for nm, (rs, o) in sets.items():
    print('\n=====', nm, len(rs))
    m, t = ct([r[o] - r['h'] for r in rs], [r['year'] for r in rs]); print('all rows diff', round(m, 3), t)
    top = []
    for Y in sorted({r['year'] for r in rs}):
        b = sorted([r for r in rs if r['year'] == Y], key=lambda r: -r['h'])
        for k, r in enumerate(b): r['rk'] = k + 1
    table(f'{nm}: rank band', rs, lambda r: '001-010' if r['rk'] <= 10 else '011-025' if r['rk'] <= 25 else '026-050' if r['rk'] <= 50 else '051-100' if r['rk'] <= 100 else '101-300' if r['rk'] <= 300 else None, out=o)
    table(f'{nm}: headline band', rs, lambda r: band(r['h']), out=o)
    g = [r for r in rs if r['h'] >= 30]; t100 = [r for r in rs if r['rk'] <= 100]
    for lab, S in (('h30+', g), ('top100', t100)):
        table(f'{nm}: path x band [{lab}]', S, lambda r: ('new ' if r['new'] else 'ret ') + (b2(r['h']) or '<30'), out=o)
        table(f'{nm}: season position (returners: last season; newcomers: this season, not known preseason) [{lab}]', S, lambda r: ('new ' if r['new'] else 'ret ') + (r['pos'] if r['new'] else r['ppos']), out=o)
        table(f'{nm}: position x band [{lab}]', S, lambda r: (r['pos'] if r['new'] else r['ppos']) + ' ' + (b2(r['h']) or '<30'), out=o)
        table(f'{nm}: class [{lab}]', S, lambda r: ('new ' if r['new'] else 'ret ') + str(r['yr']), out=o)
        table(f'{nm}: returner age [{lab}]', [r for r in S if not r['new']], lambda r: (lambda a: '<19.5' if a < 19.5 else '19.5-20.5' if a < 20.5 else '20.5-21.5' if a < 21.5 else '21.5-22.5' if a < 22.5 else '22.5+')(r['fd']['age']), out=o)
        table(f'{nm}: returner age against class [{lab}]', [r for r in S if not r['new'] and r['yr'] in F.CLS], lambda r: (lambda d: 'young for class (-.5)' if d < -.5 else 'old for class (+.5)' if d > .5 else 'on age')(r['fd']['age'] - (17.9 + F.CLS[r['yr']])), out=o)
        table(f'{nm}: newcomer age [{lab}]', [r for r in S if r['new']], lambda r: 'unknown' if not r['fd']['age_new'] else '<18.5' if r['fd']['age_new'] < 18.5 else '18.5-19.2' if r['fd']['age_new'] < 19.2 else '19.2+', out=o)
        table(f'{nm}: conference level [{lab}]', S, lambda r: ('new ' if r['new'] else 'ret ') + lvl(r['conf']), out=o)
        table(f'{nm}: returner transfer [{lab}]', [r for r in S if not r['new']], lambda r: 'up' if r['fd']['tr_up'] else 'down' if r['fd']['tr_down'] else 'lateral' if r['fd']['transfer'] else 'stayed', out=o)
        table(f'{nm}: returner birth date [{lab}]', [r for r in S if not r['new']], lambda r: 'known' if r['fd']['age_known'] else 'unknown', out=o)
        table(f'{nm}: recruit rank on file [{lab}]', S, lambda r: ('new ' if r['new'] else 'ret ') + ('unranked' if r['fd']['unranked2'] else 'top 25' if r['fd']['rg_lrk'] > -math.log(25.5) else 'top 100' if r['fd']['rg_lrk'] > -math.log(100.5) else 'ranked 100+'), out=o)
        table(f'{nm}: returner minutes last season [{lab}]', [r for r in S if not r['new']], lambda r: '<300' if r['fd']['mpt'] < 300 else '300-700' if r['fd']['mpt'] < 700 else '700+', out=o)
        table(f'{nm}: season [{lab}]', S, lambda r: r['year'], out=o)
    # the odds: P(40+), P(50+), P(60+) off the grade against what happened
    for lab, S in (('top 25', [r for r in rs if r['rk'] <= 25]), ('top 100', t100), ('h30+', g)):
        T = np.array([fv_dist('cbb', r['g'], cbb_z(r['yr'], r['new'], r['pos'], r['g']))['tiers'] for r in S]); y = np.array([r[o] for r in S]); cl = [r['year'] for r in S]
        row = {}
        for th, p in ((30, 1 - T[:, 0]), (40, T[:, 2] + T[:, 3] + T[:, 4]), (50, T[:, 3] + T[:, 4]), (60, T[:, 4])):
            m, t = ct((y >= th) - p, cl); row[th] = {'given': round(float(p.mean()), 3), 'became': round(float((y >= th).mean()), 3), 't': None if t is None else round(t, 2)}
        OUT[f'{nm}: odds [{lab}]'] = dict(row, n=len(S)); print(f'\n{nm}: odds [{lab}] n {len(S)}', row)

# ---------------------------------------------------------------- draft day
Dd = [r for r in R['dd'] if r['final'] and r['last'] <= 2020]
for r in Dd: r['h'] = r['fvx']
for nm, rs in (('draft day exits 2009-16 OOF', [r for r in Dd if r['oof']]), ('draft day exits 2017-20 fwd', [r for r in Dd if not r['oof'] and 2017 <= r['year'] <= 2020])):
    print('\n=====', nm, len(rs))
    bb = lambda h: None if h < 30 else '30-39' if h < 40 else '40-49' if h < 50 else '50-59' if h < 60 else '60+'
    table(f'{nm}: headline band', rs, lambda r: bb(r['h']))
    g = [r for r in rs if r['h'] >= 30]
    table(f'{nm}: position x band', g, lambda r: r['pos'] + ' ' + ('30-44' if r['h'] < 45 else '45+'))
    table(f'{nm}: class', g, lambda r: ('one-and-done' if r['nprev'] == 1 and r['yr'] == 'Fr' else str(r['yr'])))
    table(f'{nm}: class x band', g, lambda r: ('Fr' if r['yr'] == 'Fr' else 'So' if r['yr'] == 'So' else 'Jr/Sr') + ' ' + ('30-44' if r['h'] < 45 else '45+'))
    table(f'{nm}: age at next Nov 1', g, lambda r: '<20.5' if r['age'] < 20.5 else '20.5-21.5' if r['age'] < 21.5 else '21.5-22.5' if r['age'] < 22.5 else '22.5+')
    table(f'{nm}: power conference', g, lambda r: 'power' if r['power'] else 'other')
    table(f'{nm}: on a June board', g, lambda r: ('on ' if r['on'] else 'off ') + ('30-44' if r['h'] < 45 else '45+'))
    table(f'{nm}: June rank', [r for r in g if r['on']], lambda r: (lambda k: '01-05' if k <= 5.5 else '06-14' if k <= 14.5 else '15-30' if k <= 30.5 else '31-60' if k <= 60.5 else '61+')(math.exp(-r['lr'])))
    table(f'{nm}: season', g, lambda r: r['year'])

# ---------------------------------------------------------------- internationals against D-I at equal draft-day grade
import cbb_data as D
p = os.path.join(D.ROOT, 'scripts', 'data', 'cbb_intl_draftday.json.gz')
if os.path.exists(p):
    I = json.load(gzip.open(p))['rows']; tr = [r for r in I if r['oof']]
    e = np.array([r['e'] for r in tr]); y = np.array([r['y'] for r in tr], float); fo = np.array([F.fold_of(r['pid']) for r in tr])
    b_of = lambda m: float(((e[m] - 20) * (y[m] - 20)).sum() / ((e[m] - 20) ** 2).sum())
    bk = {k: b_of(fo != k) for k in range(F.FOLDS)}
    for r in tr: r['h'] = float(np.clip(20 + bk[F.fold_of(r['pid'])] * (r['e'] - 20), 20, 80))
    print('\ninternationals 2009-20 with held-out line', len(tr))
    table('internationals draft day: headline band', tr, lambda r: None if r['h'] < 25 else '25-29' if r['h'] < 30 else '30-39' if r['h'] < 40 else '40-49' if r['h'] < 50 else '50+')
    table('internationals draft day: June rank', tr, lambda r: (lambda k: '01-05' if k <= 5.5 else '06-14' if k <= 14.5 else '15-30' if k <= 30.5 else '31-60' if k <= 60.5 else '61+')(r['june']))
    table('internationals draft day: position', [r for r in tr if r['h'] >= 30], lambda r: str(r['pos']))
    table('internationals draft day: era', [r for r in tr if r['h'] >= 30], lambda r: '2009-14' if r['year'] <= 14 + 2000 else '2015-20')
    table('D-I draft day (2009-20 exits) for the same bands', [r for r in Dd if r['h'] >= 25], lambda r: '25-29' if r['h'] < 30 else '30-39' if r['h'] < 40 else '40-49' if r['h'] < 50 else '50+')
json.dump(OUT, open(os.path.join(HERE, 'cuts.json'), 'w'), indent=1)
