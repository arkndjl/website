#!/usr/bin/env python3
"""The coordinator term in the CFB ARK Ranking against the closes of the games that came after each published ranking.
Closes only: no 2026 result is read (the season is the lockbox).
    python3 cfb_staff.py <dump.json.gz> <file of 'sha date' for data/cfb_rank.json>"""
import base64, collections, gzip, json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'audit_dec21', 'football2'))
import core as K
from concurrent.futures import ThreadPoolExecutor
G = [r for r in json.load(gzip.open(sys.argv[1]))['rows'] if r['S'] == 2026 and r['L'] is not None and r['hc'] == r['ac'] == 'fbs']
day = {}
for l in open(sys.argv[2]):
    s, d = l.split(); day.setdefault(d[:10], (s, d))                      # each day's last ranking
def get(x):
    r = subprocess.run(['gh', 'api', '-H', 'Accept: application/vnd.github.raw', f'repos/arkndjl/website/contents/data/cfb_rank.json?ref={x[0]}'], capture_output=True)
    try:
        return x[1], json.loads(r.stdout)
    except ValueError:
        return x[1], None
with ThreadPoolExecutor(8) as ex:
    R = sorted((d, j) for d, j in ex.map(get, day.values()) if j)
print(len(R), 'days', R[0][0], R[-1][0])
rows = []
for g in G:
    b = None
    for d, j in R:
        if d < g['date'][:19]:
            b = j
        else:
            break
    if not b:
        continue
    T = {str(t['tid']): t for t in b['teams']}
    if g['h'] not in T or g['a'] not in T:
        continue
    st = lambda t: T[t]['parts'].get('staff') or 0
    gap = T[g['h']]['score'] - T[g['a']]['score']; s = st(g['h']) - st(g['a'])
    rows.append((g['date'][:10], gap, s, g['L'], 0 if g['n'] else 1, bool(b.get('fpiUsed'))))
d = [r[0] for r in rows]; gap, s, L, h = (np.array([r[i] for r in rows], float) for i in (1, 2, 3, 4))
fp = np.array([r[5] for r in rows])
for nm, m in (('all', fp | ~fp), ('since the ranking reads FPI', fp)):
    if m.sum() < 20: print(nm, int(m.sum())); continue
    hh = float(np.median((L - gap)[m & (h == 1)])); a = np.abs(gap + hh * h - L); b0 = gap - s; h2 = float(np.median((L - b0)[m & (h == 1)])); b = np.abs(b0 + h2 * h - L)
    print(nm, int(m.sum()), 'games, distance to the close with the term %.3f, without %.3f, t %.2f' % (a[m].mean(), b[m].mean(), K.clt((a - b)[m], [x for x, y in zip(d, m) if y])),
          'slope of (close - rest) on the term %.2f' % float((s[m] @ (L - b0 - h2 * h)[m]) / (s[m] @ s[m])), 'sd of the term', round(float(s[m].std()), 2))
