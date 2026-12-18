#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA O-ARKPM / D-ARKPM round 3 (Nov 30 2026): on-off by side (bbref team on-off pages: the team's and the opponents' points
a 100 with him on and off the floor).

Same test and gate as round2.py. The box blend of a side takes b x z(on-off), z over the season by minutes and damped by
mp / (mp + k), then the team adjustment again. Terms: own = the side's own on-off (defense: opponents' rating off less
on), net = both sides' on-off, onc = the on-court rating alone. b and k are picked on the other eight pairs.
SIDE=o|d python3 scripts/research/dxpm_nov30/round3.py -> round3_<side>.json; SIDE=net scores ARKPM with both sides' picks"""
import json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault('SIDE', 'd')
import round2 as R2
R = R2.R; SD = R2.SD
OO = os.path.join(R2.ROOT, 'scripts', '.cache', 'nba', 'onoff')
fl = lambda s: float(re.sub(r'<[^>]+>', '', s).replace('&minus;', '-').replace('+', '') or 'nan')


def onoff(y):
    """pid -> {'o': on-off offense, 'd': on-off defense (+ = better), 'on_o', 'on_d'} (stints by on-court minutes)"""
    acc = {}
    for fn in sorted(os.listdir(OO)):
        if not fn.startswith(f'{y}_'): continue
        h = open(os.path.join(OO, fn), encoding='utf-8', errors='replace').read(); i = h.find('id="on_off"')
        if i < 0: continue
        cur = None
        for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', h[i:].split('</table>')[0], re.S):
            c = dict(re.findall(r'data-stat="([^"]+)"[^>]*>(.*?)</t[dh]>', tr, re.S)); pid = re.search(r'players/\w/(\w+)\.html', tr)
            sp = re.sub(r'<[^>]+>', '', c.get('split_id', ''))
            try:
                if sp == 'On Court' and pid: cur = (pid.group(1), fl(c['mp']), fl(c['off_rtg']), fl(c['opp_off_rtg']))
                elif sp == 'Off Court' and cur:
                    o, d = cur[2] - fl(c['off_rtg']), fl(c['opp_off_rtg']) - cur[3]
                    if np.isfinite(o) and np.isfinite(d) and cur[1] > 0: acc.setdefault(cur[0], []).append((cur[1], o, d))
                    cur = None
            except (KeyError, ValueError): cur = None
    out = {}
    for pid, st in acc.items():
        w = sum(s[0] for s in st); out[pid] = {'o': sum(s[0] * s[1] for s in st) / w, 'd': sum(s[0] * s[2] for s in st) / w}
        out[pid]['net'] = out[pid]['o'] + out[pid]['d']
    return out


def zdamp(n, key, k, OF):
    ids = list(R2.base(n)); mp = np.array([R.S[n]['p'][i]['mp'] for i in ids], float)
    x = np.array([OF[n].get(i, {}).get(key, np.nan) for i in ids], float); ok = np.isfinite(x)
    mu = np.average(x[ok], weights=mp[ok]); sd = np.sqrt(np.average((x[ok] - mu) ** 2, weights=mp[ok]))
    return dict(zip(ids, (np.where(ok, (x - mu) / sd, 0.0) * mp / (mp + k)).tolist()))


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    OF = {n: onoff(n) for n in R.TEAMPAIRS}
    print({n: len(OF[n]) for n in OF}, flush=True)
    B0 = {n: R2.base(n) for n in R.TEAMPAIRS}; LIVE = {n: R2.rows(R2.adjust(B0[n], n), n) for n in R.TEAMPAIRS}
    res = {'side': SD, 'pairs': R.TEAMPAIRS, 'live': round(R.r2(sum(LIVE.values(), [])), 4), 'terms': {}}
    BET = (0, .2, .4, .6, .8, 1.0, 1.3, 1.6, 2.0); KS = (250, 500, 1000, 2000)
    for term in (SD, 'net', {'o': 'd', 'd': 'o'}[SD]):
        G = {}
        for k in KS:
            Z = {n: zdamp(n, term, k, OF) for n in R.TEAMPAIRS}
            for b in BET: G[(b, k)] = {n: R2.rows(R2.adjust({i: v + b * Z[n][i] for i, v in B0[n].items()}, n), n) for n in R.TEAMPAIRS}
        Q, picks = {}, {}
        for h in R.TEAMPAIRS:
            best = max(G, key=lambda p: R.r2(sum((G[p][n] for n in R.TEAMPAIRS if n != h), []))); picks[h] = best; Q[h] = G[best][h]
        full = max(G, key=lambda p: R.r2(sum(G[p].values(), [])))
        res['terms'][term] = {**R2.verdict(Q, LIVE, pk), 'picks': {h: list(p) for h, p in picks.items()}, 'full': list(full),
                              'grid': {f'{b}|{k}': round(R.r2(sum(G[(b, k)].values(), [])), 4) for b, k in G}}
        print(term, {a: v for a, v in res['terms'][term].items() if a != 'grid'}, flush=True)
        print('   ', {a: v for a, v in res['terms'][term]['grid'].items() if a.endswith('|500')}, flush=True)
    json.dump(res, open(os.path.join(HERE, f'round3_{SD}.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
