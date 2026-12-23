#!/usr/bin/env python3
"""CFB: the market gap with a share a conference (or a tier) holds in common, tune seasons 2018-21 (prereg.md).
    python3 cfb_confgap.py <dump.json.gz of audit_dec21/football2/dump.mjs>"""
import os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'audit_dec21', 'football2'))
import core as K
import numpy as np
P4 = {'SEC', 'Big Ten', 'Big 12', 'ACC', 'Pac-12'}


def fit(rows, kc, tier=False, k=.2):
    q = sorted(rows, key=lambda r: (r['t'], str(r['id']))); S = None
    grp = lambda c, s: ('P' if c in P4 and not (c == 'Pac-12' and s > 2023) else 'G') if tier else c
    for r in q:
        if r['S'] != S:
            d, g, S = collections.defaultdict(float), collections.defaultdict(float), r['S']
        ch, ca = [grp(c, S) if s == 'fbs' else 'FCS' for c, s in ((r['hconf'], r['hc']), (r['aconf'], r['ac']))]
        r['md2'] = d[r['h']] + g[ch] - d[r['a']] - g[ca]
        if r['L'] is not None:
            e = r['L'] - r['mp'] - r['md2']; d[r['h']] += k * e; d[r['a']] -= k * e
            if ch != ca: g[ch] += kc * e; g[ca] -= kc * e
    for s in sorted({r['S'] for r in q}):
        tr = [r for r in q if r['S'] < s and r['L'] is not None]
        a = sum(r['md2'] * (r['y'] - r['mp']) for r in tr); b = sum(r['md2'] ** 2 for r in tr); c = a / b if len(tr) > 100 and b else 0.
        for r in q:
            if r['S'] == s: r['m2'] = r['mp'] + c * r['md2']
    return q


rows, feats, betas = K.load(sys.argv[1]); rows = K.mdis(K.base(rows, betas))
if len(sys.argv) > 2 and sys.argv[2] == 'held':
    import json
    fit(rows, .04)
    def blk(f):
        t = [r for r in rows if r['L'] is not None and f(r)]; y = np.array([r['y'] for r in t], float); cl = [r['date'][:10] for r in t]
        m, m2, L = (np.array([r[k] for r in t], float) for k in ('m', 'm2', 'L'))
        lg = lambda p: -np.log(np.clip([K.phi(v / 15) if w > 0 else 1 - K.phi(v / 15) for v, w in zip(p, y)], 1e-9, 1))
        d, l, c = np.abs(m2 - y) - np.abs(m - y), lg(m2) - lg(m), np.abs(m2 - L) - np.abs(m - L)
        return dict(n=len(t), base=round(float(np.abs(m - y).mean()), 4), mae=round(float(np.abs(m2 - y).mean()), 4), t=round(K.clt(d, cl), 2),
                    tSq=round(K.clt((m2 - y) ** 2 - (m - y) ** 2, cl), 2), tLl=round(K.clt(l, cl), 2), toClose=round(float(c.mean()), 4), tClose=round(K.clt(c, cl), 2), close=round(float(np.abs(L - y).mean()), 4))
    fbs = lambda r: not r['fcs']; hs = lambda r: K.HELD[0] <= r['S'] <= K.HELD[1]
    res = {'tuneFbs': blk(lambda r: fbs(r) and K.TUNE[0] <= r['S'] <= K.TUNE[1]), 'heldFbs': blk(lambda r: fbs(r) and hs(r)), 'heldAll': blk(hs),
           'bySeason': {s: blk(lambda r: fbs(r) and r['S'] == s) for s in range(2018, 2026)}}
    out = os.path.join(HERE, '..', '..', '..', 'data', 'college_rank_research.json'); R = json.load(open(out)) if os.path.exists(out) else {}
    R['cfbConfGap'] = res; json.dump(R, open(out, 'w'), indent=1); print(json.dumps(res, indent=0)); sys.exit()
T = lambda: [r for r in rows if K.TUNE[0] <= r['S'] <= K.TUNE[1] and r['L'] is not None and not r['fcs']]
for tier in (False, True):
    for kc in (.01, .02, .04, .08):
        fit(rows, kc, tier); t = T(); d = np.array([abs(r['m2'] - r['y']) - abs(r['m'] - r['y']) for r in t]); l = np.array([abs(r['m2'] - r['L']) - abs(r['m'] - r['L']) for r in t])
        cl = [r['date'][:10] for r in t]
        print('tier' if tier else 'conf', kc, len(t), 'mae d %.4f t %.2f | to close %.4f t %.2f' % (d.mean(), K.clt(d, cl), l.mean(), K.clt(l, cl)))
print('every lined game, FBS against FCS ones in')
T = lambda: [r for r in rows if K.TUNE[0] <= r['S'] <= K.TUNE[1] and r['L'] is not None]
for k in (.15, .2, .25):
    for kc in (0, .01, .02, .03, .04, .06):
        fit(rows, kc, False, k); t = T(); d = np.array([abs(r['m2'] - r['y']) - abs(r['m'] - r['y']) for r in t]); cl = [r['date'][:10] for r in t]
        f = np.array([r['fcs'] for r in t], bool); by = {s: round(float(d[[r['S'] == s for r in t]].mean()), 3) for s in range(2018, 2022)}
        print(k, kc, len(t), 'mae d %.4f t %.2f' % (d.mean(), K.clt(d, cl)), 'fcs %.3f' % d[f].mean(), by)
