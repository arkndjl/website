#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Q1 of prereg.md: which of ARKRWA and ARK Rating describes better and which predicts better, by page context
-> data/rwa_ark_research.json "q1"
    python3 scripts/research/rwa_ark_nov30/test_q1.py"""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib as L  # noqa: E402

OUT = os.path.join(L.ROOT, 'data', 'rwa_ark_research.json')
ARKP = dict(opp=0.0, h=100000, k=15, g=0.0, nu=0.0, cw=1.0, s=1.0)   # the page's ARK Rating: stat-by-stat shrink, no opponents, no division


def williams(r12, r13, r23, n):
    """t for r12 against r13 (two predictors 2 and 3 of the same target 1), dependent correlations"""
    K = 1 - r12 ** 2 - r13 ** 2 - r23 ** 2 + 2 * r12 * r13 * r23
    den = math.sqrt(2 * K * (n - 1) / (n - 3) + ((r12 + r13) ** 2 / 4) * (1 - r23) ** 3)
    return (r12 - r13) * math.sqrt((n - 1) * (1 + r23)) / den if den else 0.0


def pair(y, a, b):
    r1, r2, r12 = (float(np.corrcoef(u, v)[0, 1]) for u, v in ((y, a), (y, b), (a, b)))
    return {'n': int(len(y)), 'rwa': round(r1, 3), 'ark': round(r2, 3), 't_rwa_minus_ark': round(williams(r1, r2, r12, len(y)), 2)}


def season_vals(M, V, th, p, rows):
    """player -> (season ARK swing as the page shrinks it, raw mean line, season ARKRWA) over `rows` (bool mask)"""
    S, cred, ks = V
    n = len(M.pid)
    w = M.R * rows
    W = np.bincount(M.p, w, n)
    Ws = np.maximum(W, 1e-9)
    ark = np.zeros(n)
    for j in range(S.shape[1]):
        ark += W / (Ws + ks[j]) * np.bincount(M.p, w * S[:, j], n) / Ws
    ark += W / (Ws + L.KTEAM) * np.bincount(M.p, w * cred, n) / Ws
    raw = np.bincount(M.p, w * S.sum(1), n) / Ws
    rawc = np.bincount(M.p, w * (S.sum(1) + cred), n) / Ws
    opp = np.bincount(M.oa, th[M.p][M.ob], len(M.p)) / np.maximum(M.opp_cnt, 1)
    dlev = np.bincount(M.p, w * M.dv, n) / Ws
    prior = p['g'] * dlev + p['nu']
    rwa = (np.bincount(M.p, w * (S.sum(1) + cred + opp), n) + p['k'] * prior) / (W + p['k'])
    return ark, raw, rawc, rwa, W


def main():
    ms, M, X = L.load()
    V = L.values(M)
    S, cred, ks = V
    res = {}
    held_g = M.gseason >= 58
    rows_h = held_g[M.g]
    key = M.g * 2 + M.side
    n2 = len(M.games) * 2
    cnt = np.bincount(key, None, n2)
    y = np.zeros(n2)
    y[key] = 100 * (M.y - .5)
    # D1 one map: the five's sum against the team's round share, held maps. Map ARKRWA = swing + credit + the opposing
    # five's mean ARKRWA from before the map's week
    cuts = L.RW.weekly(ms)
    oppm = np.zeros(len(M.p))
    for k, T in enumerate(cuts):
        T2 = cuts[k + 1] if k + 1 < len(cuts) else 9e12
        sel = (M.d >= T) & (M.d < T2) & rows_h
        if not sel.any():
            continue
        th, W = L.rate(M, V, T, L.BASE)
        thp = np.where(W[M.p] > 0, th[M.p], L.BASE['g'] * M.dv + L.BASE['nu'])
        o = np.bincount(M.oa, thp[M.ob], len(M.p)) / np.maximum(M.opp_cnt, 1)
        oppm[sel] = o[sel]
    th_end, W_end = L.rate(M, V, 9e12, L.BASE)
    centre = float((th_end * W_end).sum() / W_end.sum())
    ok = (cnt == 5) & np.repeat(held_g, 2)
    d1 = {}
    for nm, v in (('ark_stats', S.sum(1)), ('ark', S.sum(1) + cred), ('rwa_map', S.sum(1) + cred + oppm - centre)):
        t = np.bincount(key, v, n2)[ok]
        yy = y[ok]
        d1[nm] = {'r2_as_is': round(1 - float(((yy - t) ** 2).sum() / (yy ** 2).sum()), 4), 'r': round(float(np.corrcoef(t, yy)[0, 1]), 4)}
    d1['n'] = int(ok.sum())
    res['d1_map'] = d1
    # D2 one season: team season round share and win share against the five-man season numbers
    team = np.array([ms_team for ms_team in _teams(ms, M)])
    seas = M.gseason[M.g]
    d2 = {}
    for label, sset in (('held', (58, 59)), ('all', (54, 55, 56, 57, 58, 59))):
        Y, A, B, RAWC, WS, SCH = [], [], [], [], [], []
        for s in sset:
            rs = seas == s
            ark, raw, rawc, rwa, W = season_vals(M, V, th_end, L.BASE, rs)
            tix, tinv = np.unique(team[rs], return_inverse=True)
            R = M.R[rs]
            tw = np.bincount(tinv, R)
            f = lambda v: np.bincount(tinv, R * v[M.p[rs]]) / tw * 5
            ty = np.bincount(tinv, R * 100 * (M.y[rs] - .5)) / tw
            # map wins a team-map (one row a player: /5 by counting side rows once through the mean)
            win = np.bincount(tinv, (M.y[rs] > .5).astype(float)) / np.bincount(tinv)
            # schedule: the mean season margin of the teams it met, by rows
            omarg = np.zeros(len(M.p))
            tmarg = dict(zip(tix.tolist(), ty.tolist()))
            oteam = _opp_team(M, team)
            om = np.array([tmarg.get(t, 0.0) for t in oteam[rs]])
            sch = ty + np.bincount(tinv, R * om) / tw
            maps = np.bincount(tinv) / 5
            keep = maps >= 8
            Y.append(ty[keep]); A.append(f(rwa - centre)[keep]); B.append(f(ark)[keep]); RAWC.append(f(rawc)[keep]); WS.append(100 * (win[keep] - .5)); SCH.append(sch[keep])
        Y, A, B, RAWC, WS, SCH = (np.concatenate(v) for v in (Y, A, B, RAWC, WS, SCH))
        d2[label] = {'round_share': pair(Y, A, B), 'map_win_share': pair(WS, A, B), 'schedule_adjusted': pair(SCH, A, B),
                     'ark_unshrunk_round_share_r': round(float(np.corrcoef(Y, RAWC)[0, 1]), 3)}
    res['d2_season'] = d2
    # P1 the next match: career ARKRWA against career ARK Rating, then each one's season-to-date number
    Gr = L.gaps(ms, M, V, L.BASE)
    Ga = L.gaps(ms, M, V, ARKP)
    Rr, Ra = L.table(ms, Gr), L.table(ms, Ga)
    a, sla = L.walk(Ra, L.HELD_S)
    r, slr = L.walk(Rr, L.HELD_S)
    res['p1_next_match'] = {'rwa_vs_ark': L.verdict(r, a, Rr), 'slopes': {'rwa': slr, 'ark': sla}}
    # P2 the player's next seasons: seasons 53-57 numbers against his 58-59 line (200+ rounds each side)
    T0 = min(m['at'] for m in ms if m['season'] == 58)
    thb, Wb = L.rate(M, V, T0, L.BASE)
    tha, _ = L.rate(M, V, T0, ARKP)
    ark2, raw2, rawc2, rwa2, W2 = season_vals(M, V, th_end, L.BASE, rows_h)
    okp = (Wb >= 200) & (W2 >= 200)
    res['p2_next_season'] = {'later_raw_line': pair(raw2[okp], thb[okp], tha[okp]), 'later_ark': pair(ark2[okp], thb[okp], tha[okp]),
                             'later_rwa': pair(rwa2[okp], thb[okp], tha[okp]),
                             'same_division_only': pair(raw2[okp & _same_div(M, T0)], thb[okp & _same_div(M, T0)], tha[okp & _same_div(M, T0)])}
    for k, v in res.items():
        print(k, json.dumps(v), file=sys.stderr)
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    old['q1'] = res
    json.dump(old, open(OUT, 'w'), indent=1)


def _teams(ms, M):
    """team id a row"""
    by = {m['id']: m for m in ms}
    out = []
    for gi, mid in enumerate(M.mid):
        m = by[mid]
        t = (m['f1']['id'], m['f2']['id'])
        for s in (0, 1):
            out += [t[s]] * len(M.five[gi][s])
    return out


def _opp_team(M, team):
    o = np.empty(len(team), dtype=object)
    o[M.oa] = team[M.ob]
    return o


def _same_div(M, T0):
    """players whose mean division level before and after T0 is the same step"""
    n = len(M.pid)
    b, a = M.d < T0, M.d >= T0
    lb = np.bincount(M.p, M.R * M.dv * b, n) / np.maximum(np.bincount(M.p, M.R * b, n), 1)
    la = np.bincount(M.p, M.R * M.dv * a, n) / np.maximum(np.bincount(M.p, M.R * a, n), 1)
    return np.abs(lb - la) < .5


if __name__ == '__main__':
    main()
