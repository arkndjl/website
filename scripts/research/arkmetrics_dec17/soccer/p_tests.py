#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""P1 and P2 (prereg.md, Amendment 1) on the p/90 round 2 harness (scripts/research/pwar_nov28/nhl.py: wfit, evaluate,
gate): player-seasons S 2016-25 with 450+ minutes in S and S+1, target ARKSV a 90 in S+1 weighted by its minutes, leave one
season out and the time split at 2020. Season files 2015..2026 only.
    P1  keepers: a Marcel of goals saved on target a 90 over every season to date (1, .5, .25, .25 ...), shrunk to 0 by K
        90s (K picked inside each fit fold), beside the live p/90
    P2  everyone: share of the Marcel weight earned at another club than this season's x (pg0 - position mean), beside the
        live stack (pg0, GAR offense and defense, age by position)
    python3 scripts/research/arkmetrics_dec17/soccer/p_tests.py -> results.json 'P1', 'P2'"""
import json, os, sys
import numpy as np
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'pwar_nov28')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from nhl import wfit, evaluate, gate
import soccer_players as P
from common import put

LAST = 2026
W = (1, .5, .25)
F, T, CL, G = {}, {}, {}, {}
for S in range(2015, LAST + 1):
    d = json.load(open(os.path.join(ROOT, 'static', 'data', 'soccer-war', f'{S}.json'))); G[S] = d.get('games', 38)
    by, tot, cl = {}, {}, {}
    for p in d['players']:
        if not p.get('min'):
            continue
        if p['p'] not in by or p['min'] > by[p['p']]['min']:
            by[p['p']] = p
        a = tot.setdefault(p['p'], [0.0, 0.0, 0.0]); a[0] += p.get('off') or 0.0; a[1] += p.get('def') or 0.0; a[2] += p['min'] / 90
        cl.setdefault(p['p'], {})[p['team']] = p['min'] / 90
    F[S], T[S], CL[S] = by, tot, cl
GKT = json.load(open(os.path.join(ROOT, 'scripts', 'data', 'soccer_gkt.json')))['rows']
SAV = {}                                                # (pid, S) -> [goals saved on target vs the league-season's keepers, 90s]
_lg = {}
for k, v in GKT.items():
    lg, S, tid, p = k.split('|'); S = int(S)
    q = F.get(S, {}).get(p)
    m = sum(x['min'] for x in json.load(open(os.path.join(ROOT, 'static', 'data', 'soccer-war', f'{S}.json')))['players'] if 0) if 0 else None
    _lg.setdefault((lg, S), []).append((p, tid, v))
ROWS = {}
import soccer_data as D
for r in D.load(P.ROWS):
    if r['pos'] == 'GK' and r['S'] <= LAST:
        ROWS[f"{r['lg']}|{r['S']}|{r['tid']}|{r['p']}"] = r['min']
for (lg, S), lst in _lg.items():
    mu = sum(v for _, _, v in lst) / max(1, sum(ROWS[f'{lg}|{S}|{tid}|{p}'] for p, tid, _ in lst))
    for p, tid, v in lst:
        m = ROWS[f'{lg}|{S}|{tid}|{p}']
        a = SAV.setdefault((p, S), [0.0, 0.0]); a[0] += v - mu * m; a[1] += m / 90
MK = 5


def marc(pid, S, i):
    num = den = 0.0
    for j, w in enumerate(W):
        q = T.get(S - j, {}).get(pid)
        if q:
            num += w * q[i]; den += w * q[2]
    return num / (den + MK)


def other_share(pid, S):
    """share of the 1 / .5 / .25 Marcel weight (90s) earned at a club other than his main club of season S"""
    main = F[S][pid]['team']; num = den = 0.0
    for j, w in enumerate(W):
        for team, n in CL.get(S - j, {}).get(pid, {}).items():
            den += w * n; num += w * n * (team != main)
    return num / den if den else 0.0


def saves(pid, S, K):
    num = den = 0.0
    for j in range(0, S - 2014):
        q = SAV.get((pid, S - j))
        if q:
            w = W[j] if j < 3 else .25
            num += w * q[0]; den += w * q[1]
    return num / (den + K)


rows = []
for S in range(2016, LAST):
    for pid, p in F[S].items():
        q = F[S + 1].get(pid)
        if p['min'] < 450 or not q or q['min'] < 450 or p.get('pg90') is None or q.get('sv') is None:
            continue
        a = p.get('age'); pos = p.get('pos')
        r = {'S': S, 'y': q['sv'], 'w': q['min'], 'pg': p.get('pg0', p['pg90']), 'pg90': p['pg90'], 'pos': pos, 'pid': pid,
             'off': marc(pid, S, 0), 'def': marc(pid, S, 1)}
        for ps in ('F', 'M', 'D', 'GK'):
            r['o' + ps] = max(0, a - 29) * (pos == ps) if a else 0.0
            r['u' + ps] = max(0, 29 - a) * (pos == ps) if a else 0.0
        r['oth'] = other_share(pid, S)
        r['xo'] = r['oth'] * (r['pg'] - P.RATE_MU.get(pos, .063))
        rows.append(r)
STACK = ['pg', 'off', 'def'] + [p + x for p in ('o', 'u') for x in ('F', 'M', 'D', 'GK')]


def arr(rs, k):
    return np.array([r[k] for r in rs], float)


def mk(rs, cols):
    return np.c_[np.ones(len(rs)), np.column_stack([arr(rs, c) for c in cols])]


def pval(g, n):
    return round(float(stats.t.sf(abs(g['t']), n - 1)), 6)


def p2():
    S = arr(rows, 'S'); y = arr(rows, 'y'); w = arr(rows, 'w')
    base = evaluate(S, mk(rows, STACK), y, w, cut=2020); cand = evaluate(S, mk(rows, STACK + ['xo']), y, w, cut=2020)
    g = gate(S, y, w, base, cand, cut=2020)
    g['coef'] = round(float(wfit(mk(rows, STACK + ['xo']), y, w)[-1]), 4); g['n'] = len(rows)
    g['moved'] = round(float(np.mean(arr(rows, 'oth') > 0)), 3); g['p'] = pval(g, len(rows))
    main = evaluate(S, mk(rows, STACK + ['oth', 'xo']), y, w, cut=2020)
    g['withMainEffect'] = {k: gate(S, y, w, base, main, cut=2020)[k] for k in ('t', 'split_t', 'won')}
    print('P2', g, flush=True)
    return g


def p1():
    ks = [r for r in rows if r['pos'] == 'GK']
    S = arr(ks, 'S'); y = arr(ks, 'y'); w = arr(ks, 'w')
    KS = (5, 10, 20, 40, 80, 160)
    for r in ks:
        for K in KS:
            r[f's{K}'] = saves(r['pid'], r['S'], K)
        q = SAV.get((r['pid'], r['S'] + 1)); r['ysav'] = q[0] / q[1] if q and q[1] else 0.0
    out = {'n': len(ks)}
    for tgt in ('y', 'ysav'):
        yy = arr(ks, tgt)
        base = evaluate(S, mk(ks, ['pg90']), yy, w, cut=2020)
        # K picked inside each fit fold: leave-one-season-out, and the time split
        pr = np.zeros(len(ks)); pick = {}
        for s in np.unique(S):
            tr, te = S != s, S == s
            best = min(KS, key=lambda K: float(np.sum(w[tr] * (mk(ks, ['pg90', f's{K}'])[tr] @ wfit(mk(ks, ['pg90', f's{K}'])[tr], yy[tr], w[tr]) - yy[tr]) ** 2)))
            X = mk(ks, ['pg90', f's{best}']); pr[te] = X[te] @ wfit(X[tr], yy[tr], w[tr]); pick[int(s)] = best
        tr, te = S <= 2020, S > 2020
        best = min(KS, key=lambda K: float(np.sum(w[tr] * (mk(ks, ['pg90', f's{K}'])[tr] @ wfit(mk(ks, ['pg90', f's{K}'])[tr], yy[tr], w[tr]) - yy[tr]) ** 2)))
        X = mk(ks, ['pg90', f's{best}']); ps = X[te] @ wfit(X[tr], yy[tr], w[tr])
        b = wfit(np.c_[np.ones(len(ks)), pr], yy, w)
        g = gate(S, yy, w, base, (pr, ps, float(b[1])), cut=2020)
        g['K'] = sorted(set(pick.values())); g['p'] = pval(g, len(ks))
        Xf = mk(ks, ['pg90', f's{max(set(pick.values()), key=list(pick.values()).count)}']); g['coef'] = [round(float(c), 4) for c in wfit(Xf, yy, w)]
        e = lambda p_: float(np.sum(w * (p_ - yy) ** 2) / np.sum(w))
        g['r'] = {'base': round(float(np.corrcoef(base[0], yy)[0, 1]), 3), 'cand': round(float(np.corrcoef(pr, yy)[0, 1]), 3)}
        out['sv' if tgt == 'y' else 'saves'] = g
        print('P1', tgt, g, flush=True)
    out['sdLivePg90'] = round(float(np.std(arr(ks, 'pg90'))), 4); out['sdTarget'] = round(float(np.std(y)), 4)
    out['pass'] = bool(out['sv']['pass'] and out['saves']['t'] <= 0)
    out['p'] = out['sv']['p']
    return out


if __name__ == '__main__':
    put('P2', p2())
    put('P1', p1())
