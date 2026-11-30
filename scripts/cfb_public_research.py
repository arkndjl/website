#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""College WAR against the one public player grade the board carries (Nov 30 2026), the comparison the other value
cards show. The board holds one season, so this is the same-season test only: each FBS team's players summed, against
the team's win share this season.
  WAR            summed over the roster (ours)
  PFSN grade     the public grade (PFSN impact, 0-100), weighted by snap share: sum of snap share x (grade - the FBS
                 median at his position), and the plain snap-weighted mean
  consensus      the recruiting consensus rating, snap-weighted (what a team was when it signed, a floor for any value metric)
R2 across teams, and P(WAR higher) over 2,000 resamples of the teams. No next-season test until a second season is on file
(retest cfb_war_public_next).
-> data/cfb_public_research.json      python3 scripts/cfb_public_research.py"""
import json, os, statistics as st
from collections import defaultdict
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def main():
    d = json.load(open(os.path.join(ROOT, 'static', 'data', 'cfb-all.json'))); C = d['cols']
    rows = [dict(zip(C, r)) for r in d['rows'] if dict(zip(C, r)).get('div') == 'FBS']
    T = {t['team']: t for t in json.load(open(os.path.join(ROOT, 'data', 'cfb_teams.json')))['teams']}
    med = {p: st.median([r['pfn'] for r in rows if r['pos'] == p and r['pfn'] is not None and (r['snapShare'] or 0) >= .3] or [70]) for p in {r['pos'] for r in rows}}
    A = defaultdict(lambda: defaultdict(float))
    for r in rows:
        a = A[r['team']]; s = r['snapShare'] or 0
        if r['war'] is not None: a['war'] += r['war']
        if r['pfn'] is not None and s: a['pf'] += s * (r['pfn'] - med[r['pos']]); a['pfm'] += s * r['pfn']; a['pfw'] += s
        if r['cons'] is not None and s: a['cm'] += s * r['cons']; a['cw'] += s
    out = []
    for tm, a in A.items():
        rec = (T.get(tm) or {}).get('rec') or {}
        w, l = rec.get('w'), rec.get('l')
        if w is None or not (w + l) or not a['pfw'] or not a['cw']: continue
        out.append((w / (w + l), a['war'], a['pf'], a['pfm'] / a['pfw'], a['cm'] / a['cw']))
    X = np.array(out); r2 = lambda i, ix=slice(None): float(np.corrcoef(X[ix, 0], X[ix, i])[0, 1] ** 2)
    rng = np.random.default_rng(0); bs = [rng.integers(0, len(X), len(X)) for _ in range(2000)]
    names = {1: 'WAR', 2: 'PFSN grade over the position median', 3: 'PFSN grade, mean', 4: 'recruiting consensus'}
    res = {'season': 2026, 'teams': len(X), 'metrics': {}}
    for i, n in names.items():
        res['metrics'][n] = {'describe': round(r2(i), 4)}
        if i > 1: res['metrics'][n]['p_war_better'] = round(float(np.mean([r2(1, b) > r2(i, b) for b in bs])), 3)
        print(n, res['metrics'][n])
    json.dump(res, open(os.path.join(ROOT, 'data', 'cfb_public_research.json'), 'w'), indent=1)


if __name__ == '__main__': main()
