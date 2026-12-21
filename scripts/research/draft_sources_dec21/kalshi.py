# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Kalshi's 2026 draft markets against the boards (prereg.md, test 3). Run kalshi_pull.py first (and pull.sh,
espn_pull.py for the boards), then python3 scripts/research/draft_sources_dec21/kalshi.py -> kalshi.json"""
import glob, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drafttek as B   # boards, picks and the consensus rule
C = os.path.join(B.C, 'kalshi')
EVE, WEEK = 1776916800, 1776916800 - 7 * 86400          # 2026-04-23 04:00Z (midnight ET, the draft at 8 PM ET) and a week before
TH = {'3': 3, '5': 5, '10': 10, 'R1': 32}

def board_rows(D):
    pf, _ = B.pff(D); es, ep = B.espn(D)
    boards = {'pff': {}, 'espn': {}}
    for b, rows in (('pff', pf), ('espn', es)):
        for rk, n, _ in rows: boards[b].setdefault(B.K(n), rk)
    P = sorted(set(boards['pff']) | set(boards['espn']))
    cons = B.consensus(boards, P)
    return {p: (math.log(cons[p]), B.picks.get((D, p), (ep.get(p), 0))[0] or B.UNDRAFTED) for p in P}, boards

def logit_fit(x, y):
    X = np.c_[np.ones(len(x)), x]; w = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (y - p); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(2)
        w += np.linalg.solve(H, g)
    return w

hist = {D: board_rows(D)[0] for D in range(2020, 2026)}
now, boards26 = board_rows(2026)
depth = {b: max(v.values()) for b, v in boards26.items()}
ll = lambda p, y: -(y * math.log(p) + (1 - y) * math.log(1 - p))
lo = lambda p: math.log(p / (1 - p))
res = {}
for ev, T in TH.items():
    x = np.array([v[0] for D in hist for v in hist[D].values()]); y = np.array([float(v[1] <= T) for D in hist for v in hist[D].values()])
    w = logit_fit(x, y)
    mk = json.load(open(os.path.join(C, f'h_{ev}.json'))).get('markets', [])
    for lab, cut in (('eve', EVE), ('week', WEEK)):
        L = []
        for m in mk:
            f = os.path.join(C, f'c_{m["ticker"]}.json')
            if not os.path.exists(f): continue
            cs = [c for c in json.load(open(f)).get('candlesticks', []) if c['end_period_ts'] <= cut and c['yes_bid']['close'] is not None and c['yes_ask']['close'] is not None]
            if not cs: continue
            q = min(.99, max(.01, (float(cs[-1]['yes_bid']['close']) + float(cs[-1]['yes_ask']['close'])) / 2))
            k = B.K(m['custom_strike'].get('Person') or m['yes_sub_title'])
            r = now.get(k)
            xr = r[0] if r else math.log(B.median([boards26[b].get(k, depth[b] + 10) for b in boards26]))
            pb = min(.99, max(.01, 1 / (1 + math.exp(-(w[0] + w[1] * xr)))))
            pm = 1 / (1 + math.exp(-(lo(q) + lo(pb)) / 2))
            yy = float(m['result'] == 'yes')
            L.append((ll(pb, yy), ll(q, yy), ll(pm, yy), m['yes_sub_title'], round(pb, 3), round(q, 3), yy))
        if not L: continue
        A = np.array([l[:3] for l in L]); d = A[:, 1] - A[:, 0]; db = A[:, 2] - A[:, 1]
        t = lambda g: round(float(g.mean() / (g.std(ddof=1) / math.sqrt(len(g)))), 2)
        res[f'{ev}_{lab}'] = dict(n=len(L), yes=int(sum(l[6] for l in L)), board=round(float(A[:, 0].mean()), 4), market=round(float(A[:, 1].mean()), 4),
                                 blend=round(float(A[:, 2].mean()), 4), tMarketVsBoard=t(d), tBlendVsMarket=t(db),
                                 worst=sorted(L, key=lambda l: l[0] - l[1])[:3] if lab == 'eve' else None)
for k, v in res.items(): print(k, {a: b for a, b in v.items() if a != 'worst'})
g = lambda k: res.get(k, {}).get('tMarketVsBoard', 0)
res['pass'] = bool(g('R1_eve') <= -2 and g('10_eve') <= -2 and res['R1_eve']['tBlendVsMarket'] <= 0)
print('pass', res['pass'])
json.dump(res, open(os.path.join(HERE, 'kalshi.json'), 'w'), indent=1)
