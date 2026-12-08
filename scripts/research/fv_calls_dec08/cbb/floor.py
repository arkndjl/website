#!/usr/bin/env python3
"""Dec 8 2026, cbb_nba_rung_two_way: the size of the games floor by the rule in prereg.txt (section 3). Reads the
careers file (scripts/cbb_careers_kit.py) and the kit's NBA season table; scores no model.
    python3 scripts/research/fv_calls_dec08/cbb/floor.py  -> floor.json"""
import json, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_data as D
K = os.environ.get('CBB_KIT', '/mnt/project-files/cbb/kit')
cs = json.load(open(os.path.join(D.CACHE, 'careers.json')))
sea = defaultdict(list)
for s in json.load(open(f'{K}/bbref_nba_seasons.json')): sea[s['bref']].append(s)
OLD, NEW = range(2009, 2016), range(2017, 2021)


def g_of(c, H=None, k='g'):
    return sum((s[k] or 0) for s in sea.get(c['nba']['bref'] or '', []) if H is None or c['last'] < s['year'] <= c['last'] + H)


def per(years, G, H=None, k='g'):
    return sum(1 for c in cs if c['last'] in years and c['nba']['games'] >= 1 and g_of(c, H, k) >= G) / len(years)


assert all(g_of(c) == c['nba']['games'] for c in cs), 'games by season do not sum to the careers file'
N0 = per(OLD, 1)
grid = list(range(1, 151))
c = {G: per(NEW, G) for G in grid}
Gs = min(grid, key=lambda G: (abs(c[G] - N0), G))
gap50 = c[50] / N0 - 1
G5 = int(5 * round(Gs / 5))
G = 50 if abs(gap50) < .125 else G5
out = {'N0_2009_15': round(N0, 2), 'c_2017_20': {str(g): round(c[g], 2) for g in (1, 10, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100)}, 'Gstar': Gs, 'cGstar': round(c[Gs], 2),
       'gap50': round(gap50, 4), 'G5': G5, 'cG5': round(c[G5], 2), 'floor': G,
       'old_era_at_floor': {str(g): round(per(OLD, g), 2) for g in (1, 25, 30, 35, 40, 50, G5, Gs)},
       'by_year': {str(y): {'n1': per([y], 1), f'n{G}': per([y], G), f'n{Gs}': per([y], Gs), 'six1': per([y], 1, 6), f'six{G}': per([y], G, 6)} for y in range(2009, 2024)},
       'six_seasons': {'N0': round(per(OLD, 1, 6), 2), 'c': {str(g): round(per(NEW, g, 6), 2) for g in (1, 25, 30, 35, 40, 45, 50, 60)}},
       'minutes': {'c_2017_20': {str(m): round(per(NEW, m, None, 'mp'), 2) for m in (1, 100, 250, 500, 750, 1000)}, 'old': {str(m): round(per(OLD, m, None, 'mp'), 2) for m in (1, 100, 250, 500, 750, 1000)}}}
# who the floor takes out: drafted or not, by era
for nm, yrs in (('2009-15', OLD), ('2017-20', NEW)):
    cut = [x for x in cs if x['last'] in yrs and 1 <= x['nba']['games'] < G]
    out[f'under_floor_{nm}'] = {'a_class': round(len(cut) / len(yrs), 2), 'undrafted': round(sum(1 for x in cut if not x['nba']['pick']) / len(yrs), 2),
                                'first_round': round(sum(1 for x in cut if x['nba']['pick'] and x['nba']['pick'] <= 30) / len(yrs), 2),
                                'role_tier_over_30': sum(1 for x in cut if x['nba']['fv'] > 30)}
json.dump(out, open(os.path.join(HERE, 'floor.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
