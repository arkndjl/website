#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Extend (short term) against Extend (long term), and age curves by position, for the pro team builder verdicts
(Noah, Nov 29, after the Ravens' Calais Campbell read Extend at 40).

    python3 scripts/research/pro_builder_nov28/short_long.py [nfl nba nhl]   -> research/pro_builder_short_long.json

Rows, walk-forward folds and the replacement line set (deals with a new team in the NFL and NHL, every new deal in the NBA)
are replace.py's.

  one season   the same read on one season: his value in s + 1 = c0 + c1 v + c2 cost1 by age group, against the line
               fit on new deals' first season (value in s + 1 on cost1); truth = he beat the all-season line in s + 1.
               Ships (Extend short term) when it beats carry (v against the same line) at t >= 2 and most seasons.
  age by pos   the three-season projection fit by age group within his position group (fallback: the age group) against
               the age group alone, on the three-season truth. Ships when it beats the read in use at t >= 2."""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import replace as R  # noqa: E402
from aging import BINS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, 'research', 'pro_builder_short_long.json')
MIN_CELL = 60


def lines1(tr):
    deals = [r for r in tr if r['new'] and (R.LINE != 'moved' or r['moved'])]
    pool = R.ols([[1, r['c1']] for r in deals], [r['y1'] for r in deals])
    by = {}
    for g in {r['pos'] for r in deals}:
        d = [r for r in deals if r['pos'] == g]
        by[g] = R.ols([[1, r['c1']] for r in d], [r['y1'] for r in d]) if len(d) >= R.MIN_POS else pool
    return by, pool


def proj1(tr):
    xp = lambda r: [1, r['v'], r['c1']]  # noqa: E731
    wf = R.ols([xp(r) for r in tr], [r['y1'] for r in tr])
    return {b: (R.ols([xp(r) for r in tr if r['b'] == b], [r['y1'] for r in tr if r['b'] == b])
                if sum(1 for r in tr if r['b'] == b) > 40 else wf) for b in range(len(BINS))}, xp


def proj_pos(tr):
    W, xp = R.proj(tr)
    out = {}
    for (b, g) in {(r['b'], r['pos']) for r in tr}:
        t = [r for r in tr if r['b'] == b and r['pos'] == g]
        if len(t) >= MIN_CELL:
            out[(b, g)] = R.ols([xp(r) for r in t], [r['sum3'] for r in t])
    return (lambda r: out.get((r['b'], r['pos']), W[r['b']])), xp


def cmp(H, by, a, b, hi=True):
    d = [x - y for x, y in zip(H[a], H[b])]
    won = sum(1 for y in by if sum(by[y][a]) > sum(by[y][b]))
    t = round(R.tstat(d), 2)
    return {'t': t, 'won': f'{won}/{len(by)}', 'pass': t >= 2 and won * 2 > len(by)}


def run(lg):
    R.LINE = 'new' if lg == 'nba' else 'moved'
    rows, last = R.rows_of(lg)
    rows1 = [r for r in rows if r['s'] + 1 <= last]
    years = sorted({r['s'] for r in rows}); first = years[5]
    LT, PT = R.lines(rows); L1T, P1T = lines1(rows)
    H = defaultdict(list); by = defaultdict(lambda: defaultdict(list))
    old = defaultdict(lambda: [0, 0])
    for y in years:
        if y < first:
            continue
        tr3 = [r for r in rows if r['s'] + 3 <= y]; tr1 = [r for r in rows1 if r['s'] + 1 <= y]
        te = [r for r in rows if r['s'] == y]
        if not te or len(tr3) < 200:
            continue
        L, Lp = R.lines(tr3); W, xp = R.proj(tr3); Wp, _ = proj_pos(tr3)
        L1, L1p = lines1(tr1); W1, xp1 = proj1(tr1)
        for r in te:
            rep = R.pred(L.get(r['pos'], Lp), [1, r['c']])
            t3 = r['sum3'] >= R.pred(LT.get(r['pos'], PT), [1, r['c']])
            rep1 = R.pred(L1.get(r['pos'], L1p), [1, r['c1']])
            t1 = r['y1'] >= R.pred(L1T.get(r['pos'], P1T), [1, r['c1']])
            reads = {'read3': (R.pred(W[r['b']], xp(r)) >= rep, t3), 'pos3': (R.pred(Wp(r), xp(r)) >= rep, t3),
                     'read1': (R.pred(W1[r['b']], xp1(r)) >= rep1, t1), 'carry1': (r['v'] >= rep1, t1)}
            for m, (p, t) in reads.items():
                h = 1.0 if p == t else 0.0
                H[m].append(h); by[y][m].append(h)
            if r['age'] >= 34:
                for m in ('read3', 'pos3', 'read1'):
                    old[m][0] += 1; old[m][1] += 1.0 if reads[m][0] == reads[m][1] else 0.0
    # live parts for Extend (short term), shipped on Noah's call (Nov 29) though it ties carry: one-season projection by age
    # group and the one-season line, both on every season
    W1, _ = proj1(rows1)
    L1A, P1A = lines1(rows1)
    live1 = {'b': [[round(x, 5) for x in W1[b]] for b in range(len(BINS))], 'pos': {g: [round(x, 5) for x in w] for g, w in L1A.items()},
             'pool': [round(x, 5) for x in P1A], 'form': 'value next season = c0 + c1 v + c2 cost1 by age group; line = a + b cost1 (cost1 = next season\'s pay above the minimum / cap)'}
    n = len(H['read3'])
    return {'n': n, 'years': f'{min(by)}-{max(by)}', 'line': R.LINE,
            'acc': {m: round(sum(h) / len(h), 4) for m, h in H.items()},
            'one_vs_carry': cmp(H, by, 'read1', 'carry1'), 'pos_vs_read': cmp(H, by, 'pos3', 'read3'),
            'age34': {m: [v[0], round(v[1] / v[0], 4) if v[0] else None] for m, v in old.items()}, 'live1': live1}


def main():
    lgs = sys.argv[1:] or ['nfl', 'nba', 'nhl']
    out = json.load(open(OUT)) if os.path.exists(OUT) else {}
    for lg in lgs:
        out[lg] = run(lg)
        print(lg, json.dumps(out[lg]))
    out['note'] = __doc__.strip()
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
