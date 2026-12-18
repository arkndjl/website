#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Time-decay RAPM (nbarapm.com, /load/timedecay) beside ARKPM, pARKPM and the rest, on the tests in test.py. nbarapm
publishes one TD RAPM table, as of the end of 2025-26 (half life 550 days, no prior), with no season history, so only two
reads are possible: the same-season read on 2025-26 and the read on 2026-27 so far (the lockbox season, read only: 2025-26
values x 2026-27 minutes against point differential a game to date). The TD table is kept in scripts/data/nba_tdrapm_2026.json.gz;
ESPN's standings are read from scripts/.cache/xpmhoops/espn_standings_2027.json. -> the `tdrapm` block of data/xpmhoops_research.json"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
import names
import nba_xpm as X
import nba_pxpm_research as R
from test import theirs, lebron, _desc

C = os.path.join(ROOT, 'scripts', '.cache', 'xpmhoops')
ESPN = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'BKN': 'BRK', 'CHA': 'CHO', 'PHX': 'PHO'}
N = 2026


def td():
    import gzip
    rows = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'nba_tdrapm_2026.json.gz'), 'rt'))['rows']; idx = {}
    for pid, p in R.S[N]['p'].items(): idx.setdefault(names.key(p['n']), []).append(pid)
    o = {}
    for r in rows:
        c = idx.get(names.key(r['player_name']), [])
        if len(c) > 1: c = [q for q in c if R.S[N]['p'][q]['tm'] in (r['team'], ESPN.get(r['team']))] or c[:0]
        if len(c) == 1: o[c[0]] = {'xpm': r['RAPM'], 'o': r['ORAPM'], 'd': r['DRAPM']}
    return o, len(rows), rows[0]['as_of_date'], rows[0]['half_life_days']


def bt(a, b, f, rng=np.random.default_rng(0), k=2000):
    """bootstrap over teams: gap in R2 (a minus b), t"""
    n = len(a); d = []
    for _ in range(k):
        i = rng.integers(0, n, n); d.append(f([a[j] for j in i]) - f([b[j] for j in i]))
    d = np.array(d); return round(float(d.mean()), 4), round(float(d.mean() / d.std()), 2)


def main():
    Hx, _ = theirs(); LB = lebron(); TD, ntd, asof, hl = td()
    same = Hx[N]
    left = {pid: p for pid, p in R.S[N]['p'].items() if pid not in same}
    w = np.array([p['mp'] for p in left.values()], float); v = np.array([p['txpm'] for p in left.values()], float)
    c = float((w * v).sum() / w.sum())
    base = lambda: {pid: c for pid in left}
    pick = lambda src, k: {**base(), **{pid: x[k] for pid, x in src.items() if pid in same}}
    ours = lambda k: {**base(), **{pid: p[k] for pid, p in R.S[N]['p'].items() if pid in same and p.get(k) is not None}}
    # a player in the same set whom a source lacks takes the common value too
    fillsame = lambda d: {**{pid: c for pid in same}, **d}
    M = {'TD RAPM': fillsame(pick(TD, 'xpm')), 'ARKPM': ours('txpm'), 'pARKPM': ours('sxpm'), 'BPM': ours('bpm'), 'DARKO DPM': ours('dpm'),
         'LEBRON': fillsame(pick(LB.get(N, {}), 'xpm')), 'xpmhoops XPM': fillsame(pick(Hx[N], 'xpm'))}
    cover = {'tdInSame': sum(pid in TD for pid in same), 'same': len(same), 'tdRows': ntd, 'tdJoined': len(TD)}
    res = {'asof': asof, 'halfLifeDays': hl, 'cover': cover, 'describe2026': {}, 'read2027': {}}
    D = {m: _desc(v, N) for m, v in M.items()}
    for m in M: res['describe2026'][m] = round(R.r2(D[m]), 4)
    res['describe2026_t'] = {m: bt(D['ARKPM'], D[m], R.r2) for m in M if m != 'ARKPM'}
    # 2026-27 so far: point differential a game (ESPN standings) from 2025-26 values x 2026-27 minutes
    st = json.load(open(f'{C}/espn_standings_2027.json')); dif = {}
    for cf in st['children']:
        for e in cf['standings']['entries']:
            s = {x['name']: x.get('value') for x in e['stats']}; a = e['team']['abbreviation']
            dif[ESPN.get(a, a)] = s['avgPointsFor'] - s['avgPointsAgainst']
    cur = json.load(open(os.path.join(X.OUT, f'{N + 1}.json')))['players']
    tmp = {}
    for p in cur: tmp[p['tm']] = tmp.get(p['tm'], 0) + p['mp']
    T = {}
    for m, vals in M.items():
        rows = {}
        for p in cur:
            if p['tm'] not in tmp or not tmp[p['tm']]: continue
            rows[p['tm']] = rows.get(p['tm'], 0.0) + vals.get(p['id'], c) * 5 * p['mp'] / tmp[p['tm']]
        T[m] = [(rows[t], dif[t]) for t in sorted(rows) if t in dif]
        res['read2027'][m] = round(R.r2(T[m]), 4)
    res['read2027_teams'] = len(T['ARKPM'])
    res['read2027_t'] = {m: bt(T['pARKPM'], T[m], R.r2) for m in M if m != 'pARKPM'}
    print(json.dumps(res, indent=1))
    fn = os.path.join(ROOT, 'data', 'xpmhoops_research.json'); J = json.load(open(fn)); J['tdrapm'] = res
    json.dump(J, open(fn, 'w'), indent=1)


if __name__ == '__main__':
    main()
