# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Part 2 of prereg.md: trades into the top five for a QB, and trade-downs there by teams with no QB need.

    python3 scripts/research/qb_higher_dec18/trades_top5.py   -> data/qb_trades_research.json
"""
import os, sys, json, math, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'mocks_dec07')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import common as K, trades as T
import nfl_qb_premium as Q


def main():
    ups, pre, pos, rnd = T.load()
    need = lambda y, t: Q.NEED.get(y, {}).get(Q.tf(t), 1) if y in Q.NEED else None
    rows = T.where_rows(ups, pos, rnd)
    for r in rows: pass
    # attach pick number and holder: rebuild keyed rows
    keyed = []
    hit = {(u['y'], u['b']) for u in ups}
    for (y, p), rd in rnd.items():
        if not (T.Y0 <= y <= T.Y1): continue
        first = min(q for (yy, q), rr in rnd.items() if yy == y and rr == rd) if False else None
        keyed.append((y, p, rd))
    firsts = collections.defaultdict(lambda: 999)
    for (y, p), rd in rnd.items(): firsts[(y, rd)] = min(firsts[(y, rd)], p)
    R = []
    for y, p, rd in keyed:
        k = p - firsts[(y, rd)] + 1; top5 = 1.0 if p <= 5 else 0.0; qb = 1.0 if pos.get((y, p)) == 'QB' else 0.0
        h = pre.get((y, p)); nd = need(y, h) if h else 1
        R.append({'y': y, 'yv': 1.0 if (y, p) in hit else 0.0,
                  'base': [1.0] + [1.0 if rd == j else 0.0 for j in range(2, 8)] + [math.log(k), top5],
                  'qb5': top5 * qb, 'noneed5': top5 * (1 - nd), 'swap5': top5 * qb * (1 - nd), 'p': p})
    tests = []
    for f in ('qb5', 'noneed5', 'swap5'):
        r = T.lodo_where(R, [f]); r.update(driver=f, kind='where', p=K.pnorm(r['tDraft'] or 0)); tests.append(r)
    # who: trade-ups to picks 1-10, the candidate's QB need x a QB taken at the pick
    sets, _ = T.who_sets(ups, pre, rnd)
    U = [u for u in ups if T.Y0 <= u['y'] <= T.Y1]
    # rebuild the candidate lists in the same order as who_sets to attach need
    S2 = []
    held = collections.defaultdict(list)
    for (y, p), t in pre.items(): held[(y, t)].append(p)
    for u in U:
        y, b = u['y'], u['b']
        if b > 10: continue
        W = T.WINDOW[min(u['rd'], 7) - 1]; cand = {}
        for p in range(b + 1, b + W + 1):
            t = pre.get((y, p))
            if t and t != u['D'] and t not in cand: cand[t] = p
        if u['U'] not in cand or not (b < u['a'] <= b + W): continue
        cand[u['U']] = u['a']; Tm = sorted(cand); qb = 1.0 if pos.get((y, b)) == 'QB' else 0.0
        X = np.array([[math.log(cand[t] - b), 1.0 if K.DIV.get(t) == K.DIV.get(u['D']) else 0.0, qb * need(y, t)] for t in Tm])
        S2.append({'y': y, 'X': X, 'c': Tm.index(u['U'])})
    ys = sorted({s['y'] for s in S2}); gains, groups = [], []
    for Y in ys:
        tr = [s for s in S2 if s['y'] != Y]; te = [s for s in S2 if s['y'] == Y]
        b1 = K.clogit([(s['X'], s['c']) for s in tr], 3); b0 = K.clogit([(s['X'][:, :2], s['c']) for s in tr], 2)
        gains += list(K.cll([(s['X'], s['c']) for s in te], b1) - K.cll([(s['X'][:, :2], s['c']) for s in te], b0)); groups += [Y] * len(te)
    r = K.paired(gains, groups); r.update(driver='qbneed', kind='who', p=K.pnorm(r['tDraft'] or 0)); tests.append(r)
    K.holm(tests)
    for r in tests:
        r['pass'] = bool(r['holm'] and (r['tDraft'] or 0) >= 2 and r['won'] > r['of'] / 2)
        print(r['kind'], r['driver'], r['gain'], 't', r['t'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", r.get('coef'), 'PASS' if r['pass'] else 'fail')
    # plain counts: top-five picks moved up to, by QB taken and by the holder's QB need
    T5 = [r for r in R if r['p'] <= 5]
    cnt = lambda L: [int(sum(r['yv'] for r in L)), len(L)]
    desc = {'top5': cnt(T5), 'qbTaken': cnt([r for r in T5 if r['qb5']]), 'notQb': cnt([r for r in T5 if not r['qb5']]),
            'holderNoNeed': cnt([r for r in T5 if r['noneed5']]), 'holderNeed': cnt([r for r in T5 if not r['noneed5']]),
            'swap': cnt([r for r in T5 if r['swap5']]), 'p6to10': cnt([r for r in R if 6 <= r['p'] <= 10]), 'whoSets': len(S2)}
    print(desc)
    json.dump({'_readme': 'prereg.md part 2, NFL draft-day trade-ups 2010-26 into the top five', 'counts': desc, 'tests': tests},
              open(os.path.join(ROOT, 'data', 'qb_trades_research.json'), 'w'), indent=1, default=float)


def offseason():
    """Part 3: every trade of a draft's own pick from Jan 1 to the draft; the holder on Jan 1."""
    R, DP = K.rows('trades.csv'), K.rows('draft_picks.csv')
    rnd = {}; pos = {}
    for r in DP: rnd[(int(r['season']), int(r['pick']))] = int(r['round']); pos[(int(r['season']), int(r['pick']))] = K.NG.get(r['position'])
    ch = collections.defaultdict(list)
    for r in R:
        if r['pick_season'] == r['season'] and (r['pick_number'] or '').isdigit() and r['trade_date'][:4] == r['season']:
            ch[(int(r['season']), int(r['pick_number']))].append((r['trade_date'], K.tf(r['gave']), K.tf(r['received'])))
    firsts = collections.defaultdict(lambda: 999)
    for (y, p), rd in rnd.items(): firsts[(y, rd)] = min(firsts[(y, rd)], p)
    fin = {(int(r['season']), int(r['pick'])): K.tf(r['team']) for r in DP}
    Rw = []
    for (y, p), rd in rnd.items():
        if not (T.Y0 <= y <= T.Y1): continue
        L = sorted(ch.get((y, p), [])); h = L[0][1] if L else fin[(y, p)]
        nd = Q.NEED.get(y, {}).get(Q.tf(h), 1) if y in Q.NEED else 1
        k = p - firsts[(y, rd)] + 1; top5 = 1.0 if p <= 5 else 0.0; qb = 1.0 if pos.get((y, p)) == 'QB' else 0.0
        Rw.append({'y': y, 'p': p, 'yv': 1.0 if L else 0.0, 'base': [1.0] + [1.0 if rd == j else 0.0 for j in range(2, 8)] + [math.log(k), top5],
                   'qb5': top5 * qb, 'noneed5': top5 * (1 - nd), 'nd': nd, 'qb': qb})
    tests = []
    for f in ('qb5', 'noneed5'):
        r = T.lodo_where(Rw, [f]); r.update(driver=f, kind='where (offseason)', p=K.pnorm(r['tDraft'] or 0)); tests.append(r)
    K.holm(tests)
    for r in tests:
        r['pass'] = bool(r['holm'] and (r['tDraft'] or 0) >= 2 and r['won'] > r['of'] / 2)
        print(r['kind'], r['driver'], r['gain'], 't', r['t'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", r.get('coef'), 'PASS' if r['pass'] else 'fail')
    T5 = [r for r in Rw if r['p'] <= 5]; cnt = lambda L: [int(sum(r['yv'] for r in L)), len(L)]
    desc = {'top5': cnt(T5), 'qbTaken': cnt([r for r in T5 if r['qb']]), 'notQb': cnt([r for r in T5 if not r['qb']]),
            'holderNoNeed': cnt([r for r in T5 if not r['nd']]), 'holderNeed': cnt([r for r in T5 if r['nd']]),
            'qbTakenHolderNoNeed': cnt([r for r in T5 if r['qb'] and not r['nd']]), 'p6to10': cnt([r for r in Rw if 6 <= r['p'] <= 10])}
    print(desc)
    f = os.path.join(ROOT, 'data', 'qb_trades_research.json'); d = json.load(open(f)); d['offseason'] = {'counts': desc, 'tests': tests}
    json.dump(d, open(f, 'w'), indent=1, default=float)


if __name__ == '__main__':
    main(); offseason()
