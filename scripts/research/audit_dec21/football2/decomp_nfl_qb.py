#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NFL gap to the close by a change of starting quarterback (nflverse games.csv in scripts/.cache/nfl) and by a new
head coach. A change = the starter differs from the club's last played game. Seasons through 2025 only."""
import collections, csv, gzip, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
LAST = 2025
G = [g for g in csv.DictReader(open(os.path.join(ROOT, 'scripts', '.cache', 'nfl', 'games.csv'))) if 2014 <= int(g['season']) <= LAST]
G.sort(key=lambda g: (g['gameday'], g['game_id']))
last, lastc, flag, coach = {}, {}, {}, {}
for g in G:
    f, c = [], []
    for side in ('home', 'away'):
        t, q, hc = g[side + '_team'], g[side + '_qb_id'], g[side + '_coach']
        f.append(int(bool(t in last and q and last[t] != q)))
        c.append(int(bool(t in lastc and hc and lastc[t][0] != hc and lastc[t][1] != g['season'])) if True else 0)
        if q and g['home_score'] != '':
            last[t] = q
    flag[g['game_id']] = f
    coach[g['game_id']] = c
    for side in ('home', 'away'):
        if g[side + '_coach'] and g['home_score'] != '' and g['week'] == '1':
            pass
# a new head coach for the season: the coach in week 1 differs from the coach of the club's last game the season before
first = {}
for g in G:
    for side in ('home', 'away'):
        first.setdefault((g['season'], g[side + '_team']), g[side + '_coach'])
endc = {}
for g in G:
    for side in ('home', 'away'):
        endc[(g['season'], g[side + '_team'])] = g[side + '_coach']
newhc = {k: int(endc.get((str(int(k[0]) - 1), k[1])) not in (None, v)) for k, v in first.items()}
R = [r for r in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'games_wf', 'nfl.json.gz'))) if r['m'] is not None and r['L'] is not None and r['res'] is not None and r['S'] <= LAST]


def clt(d, cl):
    by = collections.defaultdict(float)
    for x, c in zip(d, cl):
        by[c] += x
    v = np.array(list(by.values())); n = len(v)
    return d.sum() / np.sqrt((v ** 2).sum() * n / (n - 1))


for name, key in (('starting quarterbacks changed since the last game (sides)', lambda r: sum(flag.get(r['id'], [0, 0]))),
                  ('new head coach this season (sides), weeks 1-4', lambda r: None if r['wk'] > 4 or r['po'] else newhc.get((str(r['S']), r['home']), 0) + newhc.get((str(r['S']), r['away']), 0)),
                  ('new head coach this season (sides), weeks 5+', lambda r: None if r['wk'] <= 4 else newhc.get((str(r['S']), r['home']), 0) + newhc.get((str(r['S']), r['away']), 0))):
    g = collections.defaultdict(list)
    for r in R:
        k = key(r)
        if k is not None:
            g[k].append(r)
    print('--', name)
    for k in sorted(g):
        rr = g[k]; y = np.array([r['res'] for r in rr]); m = np.array([r['m'] for r in rr]); L = np.array([r['L'] for r in rr]); d = abs(y - m) - abs(y - L)
        print(f"{k:>3} n {len(rr):5d} model {abs(y - m).mean():6.3f} close {abs(y - L).mean():6.3f} gap {d.mean():+.3f} t {clt(d, [(r['S'], r['wk']) for r in rr]):5.2f} |m-L| {abs(m - L).mean():5.2f}")
