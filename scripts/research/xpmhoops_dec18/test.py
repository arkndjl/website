#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Our NBA XPM and pXPM against xpmhoops.com's XPM on the same held-out tests (prereg.md here). Reads their downloads
from scripts/.cache/xpmhoops/ (xpm_past_seasons.csv, xpm_forecasts.csv) -> data/xpmhoops_research.json"""
import json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names
import nba_pxpm_research as R
from nba_rxpm_research import wcorr
from nba_side_research import team_rows as side_rows, SIDE, bbref

C = os.path.join(ROOT, 'scripts', '.cache', 'xpmhoops')
TM = {'BKN': 'BRK', 'CHA': 'CHO', 'PHX': 'PHO', 'NOP': 'NOP'}


def theirs():
    H = pd.read_csv(f'{C}/xpm_past_seasons.csv'); H['year'] = H.season.str[:4].astype(int) + 1
    out, miss = {}, {}
    for y, g in H.groupby('year'):
        if y not in R.S: continue
        idx = {}
        for pid, p in R.S[y]['p'].items(): idx.setdefault(names.key(p['n']), []).append(pid)
        o, m = {}, 0
        for r in g.itertuples():
            c = idx.get(names.key(r.player), [])
            if len(c) > 1: c = [pid for pid in c if R.S[y]['p'][pid]['tm'] in (r.team, TM.get(r.team))] or []
            if len(c) != 1: m += 1; continue
            o[c[0]] = {'xpm': r.xpm, 'o': r.offense, 'd': r.defense}
        out[y], miss[y] = o, (m, len(g))
    return out, miss


def lebron():
    """BBall Index's LEBRON by season (scripts/nba_lebron.json.gz, nbarapm.com's public table) -> {year: {pid: {xpm, o, d}}}"""
    import gzip
    L = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'nba_lebron.json.gz')))['seasons']; out = {}
    for y, rows in L.items():
        y = int(y)
        if y not in R.S: continue
        idx = {}
        for pid, p in R.S[y]['p'].items(): idx.setdefault(names.key(p['n']), []).append(pid)
        o = {}
        for n_, net, of, df, mp, _ in rows:
            c = idx.get(names.key(n_), [])
            if len(c) > 1: c = sorted(c, key=lambda q: abs(R.S[y]['p'][q]['mp'] - mp))[:1]
            if len(c) == 1: o[c[0]] = {'xpm': net, 'o': of, 'd': df}
        out[y] = o
    return out


def main():
    Hx, miss = theirs(); LB = lebron()
    for y in sorted(miss): print(y, 'unmatched', miss[y])
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in pk])
    # the same players rated: their file lists players with 1,000+ possessions, so every other player in season n takes
    # one value for every metric (the minutes-weighted mean of our XPM on that side over the players they leave out)
    def common(n, k):
        out = {pid: p for pid, p in R.S[n]['p'].items() if pid not in Hx[n] and p.get(k) is not None}
        w = np.array([p['mp'] for p in out.values()], float); v = np.array([p[k] for p in out.values()], float)
        c = float((w * v).sum() / w.sum()); return {pid: c for pid in out}
    B = {}

    def pub(n, k):
        """Basketball-Reference's WS/48 and PER as published, on the same players; the rest take the common value"""
        if n not in B: B[n] = bbref(n)
        return {**common(n, 'txpm'), **{pid: v[k] for pid, v in B[n].items() if pid in Hx[n] and v[k] is not None}}
    # LEBRON on the same players (those in the xpmhoops file); one of them LEBRON lacks takes the same common value
    lbr = lambda n, k: {**common(n, CK[k]), **{pid: v[k] for pid, v in LB.get(n, {}).items() if pid in Hx[n]}}
    CK = {'xpm': 'txpm', 'o': 'toxpm', 'd': 'tdxpm', 'txpm': 'txpm', 'sxpm': 'txpm', 'bpm': 'txpm', 'dpm': 'txpm',
          'toxpm': 'toxpm', 'soxpm': 'toxpm', 'tdxpm': 'tdxpm', 'sdxpm': 'tdxpm'}
    sub = lambda n, k: {**common(n, CK[k]), **{pid: v[k] for pid, v in Hx[n].items()}}
    ours = lambda n, k: {**common(n, CK[k]), **{pid: p[k] for pid, p in R.S[n]['p'].items() if pid in Hx[n] and p.get(k) is not None}}
    M = {'net': {'xpmhoops XPM': lambda n: sub(n, 'xpm'), 'our XPM': lambda n: ours(n, 'txpm'), 'our pXPM': lambda n: ours(n, 'sxpm'),
                 'BPM': lambda n: ours(n, 'bpm'), 'DPM': lambda n: ours(n, 'dpm'), 'WS/48': lambda n: pub(n, 'ws48'), 'PER': lambda n: pub(n, 'per'),
                 'LEBRON': lambda n: lbr(n, 'xpm')},
         'o': {'xpmhoops O': lambda n: sub(n, 'o'), 'O-LEBRON': lambda n: lbr(n, 'o'), 'our O-XPM': lambda n: ours(n, 'toxpm'), 'our pO-XPM': lambda n: ours(n, 'soxpm')},
         'd': {'xpmhoops D': lambda n: sub(n, 'd'), 'D-LEBRON': lambda n: lbr(n, 'd'), 'our D-XPM': lambda n: ours(n, 'tdxpm'), 'our pD-XPM': lambda n: ours(n, 'sdxpm')}}
    res = {'pairs': R.TEAMPAIRS, 'unmatched': {str(y): v for y, v in miss.items()}, 'team': {}, 'player': {}, 'describe': {}}
    for side, mm in M.items():
        rows = (lambda v, n: R.team_rows(v, n)) if side == 'net' else (lambda v, n, s=side: side_rows(v, n, SIDE[s]))
        Q = {m: {n: rows(f(n), n) for n in R.TEAMPAIRS} for m, f in mm.items()}
        lead = next(iter(mm)); a = boot(Q[lead]); out = {}
        for m in mm:
            out[m] = {'r2': round(R.r2(sum(Q[m].values(), [])), 4), 'byPair': {n: round(R.r2(Q[m][n]), 3) for n in R.TEAMPAIRS}}
            if m != lead:
                b = boot(Q[m]); d = a - b
                out[m].update({'pTheirsBetter': round(float((d > 0).mean()), 3), 'gap': round(float(d.mean()), 4),
                               't': round(float(d.mean() / d.std()), 2), 'pairsTheirsBetter': int(sum(R.r2(Q[lead][n]) > R.r2(Q[m][n]) for n in R.TEAMPAIRS))})
            print(side, m, {k: v for k, v in out[m].items() if k != 'byPair'}, flush=True)
        res['team'][side] = out
        if side == 'net':                       # our XPM against LEBRON, the same draws
            a2, b2 = boot(Q['our XPM']), boot(Q['LEBRON']); d2 = a2 - b2
            res['xpmVsLebron'] = {'gap': round(float(d2.mean()), 4), 't': round(float(d2.mean() / d2.std()), 2),
                                  'pairsBetter': int(sum(R.r2(Q['our XPM'][n]) > R.r2(Q['LEBRON'][n]) for n in R.TEAMPAIRS))}
            print('xpm vs lebron', res['xpmVsLebron'])
    # player r against next season's BPM and DPM, players in both (each metric's own rows, same players)
    for m in ('xpmhoops XPM', 'our XPM', 'our pXPM', 'LEBRON'):
        f = M['net'][m]; rr = {}
        for tk in ('bpm', 'dpm'):
            pl = []
            for n in R.TEAMPAIRS:
                v = f(n); both = set(Hx[n]) & set(R.S[n]['p'])
                pl += [(v[pid], q[tk], q['mp']) for pid, q in R.S[n + 1]['p'].items() if q['mp'] >= 250 and pid in both and pid in v and q.get(tk) is not None]
            rr[tk] = round(wcorr(pl), 4); rr['n'] = len(pl)
        rr['avg'] = round((rr['bpm'] + rr['dpm']) / 2, 4); res['player'][m] = rr; print('player', m, rr)
    # same-season team net rating from this season's values and minutes, the same players; ARKPM and BPM are adjusted to
    # their team's rating, so both sit near 1 by construction (scripts/nba_rxpm_research.py)
    for m in M['net']:
        res['describe'][m] = round(R.r2(sum((_desc(M['net'][m](n), n) for n in R.TEAMPAIRS), [])), 4)
    res['describe']['our XPM box blend'] = round(R.r2(sum((_desc(ours(n, 'xpm'), n) for n in R.TEAMPAIRS), [])), 4)
    print('describe', res['describe'])
    res['games'] = {'all': games(), 'stamped': games(True)}; print('games', res['games'])
    fn = os.path.join(ROOT, 'data', 'xpmhoops_research.json')
    old = json.load(open(fn)) if os.path.exists(fn) else {}
    res.update({k: old[k] for k in ('vora', 'tdrapm') if k in old})   # vora.py's and tdrapm.py's blocks
    json.dump(res, open(fn, 'w'), indent=1)


def _desc(vals, n):
    fill = np.mean([v for pid, v in vals.items() if R.S[n]['p'].get(pid, {}).get('mp', 0) < 500] or [0]); rows = {}
    for r in R.P[R.P.year == n].itertuples():
        rows[r.tm] = rows.get(r.tm, 0.0) + vals.get(r.pid, fill) * 5 * r.mp / R.TMP[(n, r.tm)]
    return [(rows[t], R.NET[(n, t)]) for t in rows if (n, t) in R.NET]


ESPN = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}


def games(stamped=False):
    """2026-27 read only (lockbox): pre-game margins against the final, games both logged with a close"""
    F = pd.read_csv(f'{C}/xpm_forecasts.csv', dtype={'game_id': str}).dropna(subset=['home_score'])
    if stamped: F = F.dropna(subset=['forecast_at'])          # their first four days carry no forecast time
    L = json.load(open(os.path.join(ROOT, 'data', 'nba_games.json')))['log']
    ours = {}
    for g in L.values():
        r = g['row']; ours[(r['day'], ESPN.get(r['home'], r['home']))] = (g['m'], g.get('L'), r['tip'])
    rows = []
    for r in F.itertuples():
        k = None
        for d in (r.date, (pd.Timestamp(r.date) - pd.Timedelta(days=1)).strftime('%Y-%m-%d'), (pd.Timestamp(r.date) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')):
            if (d, r.home) in ours: k = (d, r.home); break
        if not k or ours[k][1] is None: continue
        rows.append((r.xpm_home_margin, ours[k][0], ours[k][1], r.home_score - r.away_score))
    if not rows: return {'n': 0}
    a = np.array(rows, float); y = a[:, 3]
    mae = lambda x: round(float(np.abs(x - y).mean()), 3); rmse = lambda x: round(float(np.sqrt(((x - y) ** 2).mean())), 3)
    d = np.abs(a[:, 0] - y) - np.abs(a[:, 1] - y)
    return {'n': len(a), 'mae': {'xpmhoops': mae(a[:, 0]), 'ours': mae(a[:, 1]), 'close': mae(a[:, 2])},
            'rmse': {'xpmhoops': rmse(a[:, 0]), 'ours': rmse(a[:, 1]), 'close': rmse(a[:, 2])},
            't_abs_theirs_minus_ours': round(float(d.mean() / (d.std() / np.sqrt(len(d)))), 2)}


if __name__ == '__main__':
    main()
