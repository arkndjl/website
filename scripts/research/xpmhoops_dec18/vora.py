#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""VORA (was VORX) against Basketball-Reference's VORP and win shares, the volume test: each team's next-season wins from
the season-n totals of the players on its next-season roster (each player's total split by his share of next season's
minutes with the team when he played for several), nine season pairs as test.py, 2,000 bootstrap draws by pair.
-> data/xpmhoops_research.json "vora" """
import json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_pxpm_research as R
from nba_xpm import fetch, cell, num

T = __import__('pandas').read_csv(f'{R.PF}/cbb/xpm/teams.csv')
W = {(r.year, r.tm): r.wins * 82 / (r.wins + r.losses) for r in T.itertuples()}


def bbref(n):
    tb = re.search(r'<table[^>]*id="advanced"[^>]*>(.*?)</table>', fetch(n, False), re.S); out = {}
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', tb.group(1), re.S):
        c = dict(re.findall(r'data-stat="([^"]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        pid = re.search(r'/players/\w/(\w+)\.html', c.get('name_display', c.get('player', '')) or '')
        if not pid or pid.group(1) in out: continue
        g = lambda k: num(cell(c.get(k, '')))
        out[pid.group(1)] = {'vorp': g('vorp'), 'ws': g('ws')}
    return out


def rows(vals, n):
    """team n+1 -> sum of season-n totals of its players, split by each player's share of his n+1 minutes"""
    P = R.P[R.P.year == n + 1]; tot = P.groupby('pid').mp.sum().to_dict(); s = {}
    for r in P.itertuples():
        if tot[r.pid] > 0: s[r.tm] = s.get(r.tm, 0.0) + vals.get(r.pid, 0.0) * r.mp / tot[r.pid]
    return [(v, W[(n + 1, t)]) for t, v in s.items() if (n + 1, t) in W]


def main():
    B = {n: bbref(n) for n in R.TEAMPAIRS}
    M = {'VORA': lambda n: {pid: p['vorx'] for pid, p in R.S[n]['p'].items() if p.get('vorx') is not None},
         'VORP': lambda n: {pid: v['vorp'] for pid, v in B[n].items() if v['vorp'] is not None},
         'WS': lambda n: {pid: v['ws'] for pid, v in B[n].items() if v['ws'] is not None}}
    Q = {m: {n: rows(f(n), n) for n in R.TEAMPAIRS} for m, f in M.items()}
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in pk]); a = boot(Q['VORA']); out = {}
    for m in M:
        out[m] = {'r2': round(R.r2(sum(Q[m].values(), [])), 4)}
        if m != 'VORA':
            d = a - boot(Q[m]); out[m].update({'t': round(float(d.mean() / d.std()), 2), 'pairsVoraBetter': int(sum(R.r2(Q['VORA'][n]) > R.r2(Q[m][n]) for n in R.TEAMPAIRS))})
        print(m, out[m])
    fn = os.path.join(ROOT, 'data', 'xpmhoops_research.json'); res = json.load(open(fn)); res['vora'] = out
    json.dump(res, open(fn, 'w'), indent=1)


if __name__ == '__main__':
    main()
