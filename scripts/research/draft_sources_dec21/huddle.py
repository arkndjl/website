# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Does a board's accuracy repeat? The Huddle Report's 5-year big board and mock scores (prereg.md, test 2).
python3 scripts/research/draft_sources_dec21/huddle.py -> huddle.json"""
import csv, io, json, os, urllib.request
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SETS = {'board': 'https://datawrapper.dwcdn.net/E37yz/15/dataset.csv', 'mock': 'https://datawrapper.dwcdn.net/ZVark/1/dataset.csv'}
OURS = ['Mel Kiper', 'Dane Brugler', 'CBS Sports', 'Jordan Reid', 'Matt Miller', 'Drafttek', 'Daniel Jeremiah', 'Lance Zierlein']
out = {}
for k, u in SETS.items():
    R = list(csv.reader(io.StringIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})).read().decode()), delimiter='\t'))
    h = [c.strip().strip('"') for c in R[0]]; ys = [i for i, c in enumerate(h) if c.isdigit()]
    rows = []
    for r in R[1:]:
        try: rows.append((r[1].strip(), [float(r[i]) for i in ys]))
        except (ValueError, IndexError): pass
    M = np.array([v for _, v in rows]); yrs = [h[i] for i in ys]
    rep = {yrs[j]: round(float(np.corrcoef(M[:, j], M[:, j + 1:].mean(1))[0, 1]), 3) for j in range(len(ys) - 1)}
    # share of the spread between boards that is skill: mean adjacent-year r (test-retest)
    adj = [float(np.corrcoef(M[:, j], M[:, j + 1])[0, 1]) for j in range(len(ys) - 1)]
    out[k] = dict(boards=len(M), years=yrs, sd=[round(float(s), 2) for s in M.std(0)], vsPrior=rep, adjacent=round(float(np.mean(adj)), 3),
                  ours={n: dict(zip(yrs, v)) for n, v in rows if any(o.lower() in n.lower() for o in OURS)})
print(json.dumps(out, indent=1)); json.dump(out, open(os.path.join(HERE, 'huddle.json'), 'w'), indent=1)
