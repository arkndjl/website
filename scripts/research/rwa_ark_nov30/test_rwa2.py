#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Q2a round 2 (the amendment in prereg.md): greedy on TUNE from `stab`, then one held read of the final stack
-> data/rwa_ark_research.json "rwa2"
    python3 scripts/research/rwa_ark_nov30/test_rwa2.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')
STAB = dict(L.BASE, s=.25)
D = {}


def data(early):
    if early not in D:
        ms, M, X = L.load(early=early)
        D[early] = (ms, M, L.values(M))
    return D[early]


def xf_of(kap):
    if not kap:
        return None
    return lambda r: [r['gap'] * r['n'] / (r['n'] + kap), r['gap'] * r['b3'] * r['n'] / (r['n'] + kap)]


MEMO = {}


def table(st):
    key = json.dumps({k: st[k] for k in ('early', 'p')}, sort_keys=True)
    if key not in MEMO:
        ms, M, V = data(st['early'])
        MEMO[key] = L.table(ms, L.gaps(ms, M, V, st['p']))
    return MEMO[key]


def tune(st):
    R = table(st)
    a, _ = L.walk(R, L.TUNE_S, xf_of(st['kap']))
    return L.mean(a, R, L.TUNE_S)


def moves(st):
    p = st['p']
    out = []
    for it in (2, 4, 8, 16, 32):
        out.append(('iters %d' % it, dict(st, p=dict(p, it=it))))
    for k in (15, 50, 150, 500, 2000):
        out.append(('anchor %d' % k, dict(st, p=dict(p, k=k))))
    for s in (0, .1, .25):
        out.append(('s %g' % s, dict(st, p=dict(p, s=s))))
    for g in (3., 4., 5., 6.):
        out.append(('g %g' % g, dict(st, p=dict(p, g=g))))
    for e, h in ((False, 100000), (True, 100000), (True, 730), (True, 365)):
        out.append(('early %s h %d' % (e, h), dict(st, early=e, p=dict(p, h=h))))
    for kp in (0, 25, 50, 100, 300):
        out.append(('unc %d' % kp, dict(st, kap=kp)))
    return out


def main():
    st = {'early': False, 'p': dict(STAB), 'kap': 0}
    cur = tune(st)
    path = [{'step': 'stab', 'tune': round(cur, 4)}]
    print('stab', round(cur, 4), file=sys.stderr)
    while True:
        best = None
        for nm, s2 in moves(st):
            if s2 == st:
                continue
            v = tune(s2)
            print('  ', nm, round(v, 4), file=sys.stderr)
            if best is None or v < best[0]:
                best = (v, nm, s2)
        if best is None or cur - best[0] < .0005:
            break
        cur, st = best[0], best[2]
        path.append({'step': best[1], 'tune': round(cur, 4)})
        print('TAKE', best[1], round(cur, 4), file=sys.stderr)
    # one held read
    ms, M, V = data(False)
    Rb = L.table(ms, L.gaps(ms, M, V, L.BASE))
    Rs = table({'early': False, 'p': dict(STAB)})
    Rf = table(st)
    b, slb = L.walk(Rb, L.HELD_S)
    s, sls = L.walk(Rs, L.HELD_S)
    f, slf = L.walk(Rf, L.HELD_S, xf_of(st['kap']))
    fr, slr = L.walk(Rf, L.HELD_S)                      # the rating alone, without the match-level shrink
    res = {'path': path, 'final': {'early': st['early'], 'p': st['p'], 'kap': st['kap']},
           'final_vs_shipped': L.verdict(f, b, Rf), 'final_vs_stab': L.verdict(f, s, Rf), 'rating_only_vs_shipped': L.verdict(fr, b, Rf),
           'rating_only_vs_stab': L.verdict(fr, s, Rf), 'stab_vs_shipped': L.verdict(s, b, Rs),
           'slopes': {'shipped': slb, 'stab': sls, 'final': slf, 'final_rating_only': slr}}
    # the slope by season under each form, every season (does it still climb?)
    for nm, R, xf in (('shipped', Rb, None), ('final', Rf, None)):
        _, sl = L.walk(R, (55, 56, 57, 58, 59), xf, back=1)
        res['slopes'][nm + '_prev_season_fit'] = sl
    for k in ('final_vs_shipped', 'final_vs_stab', 'rating_only_vs_shipped', 'rating_only_vs_stab'):
        v = res[k]
        print(k, v['all'], 'main', v['main'], {s: (x['diff'], x['t']) for s, x in v['seasons'].items()}, 'PASS' if v['pass'] else 'fail', file=sys.stderr)
    print(res['slopes'], file=sys.stderr)
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    old['rwa2'] = res
    json.dump(old, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
