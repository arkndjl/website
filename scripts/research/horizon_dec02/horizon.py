#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Does a game months away deserve the same price as tonight's? (prereg.md first)

The team files (static/data/teams/<sport>.json, scripts/team_detail.py) price every game left with today's rating gap
at one game's error. This reads each model's rating back from its own walk-forward margins (scripts/data/games_wf),
prices every later game of the season from that day, and measures how the price holds up by days ahead.

  python3 scripts/research/horizon_dec02/horizon.py --curves     tune seasons only: slope and miss by days ahead
  python3 scripts/research/horizon_dec02/horizon.py              fit on tune, score held out -> data/horizon_research.json
"""
import gzip
import json
import math
import os
import sys
from collections import defaultdict
from datetime import date

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, 'data', 'horizon_research.json')
# window = days of the model's own margins a rating is read back from; step = days between checkpoints;
# tune / held = seasons (S as in the walk-forward file); the season in play (2026-27) is the lockbox and is left out
SPORTS = {
    'nba': dict(window=21, step=14, tune=range(2015, 2022), held=range(2022, 2027)),
    'nhl': dict(window=21, step=14, tune=range(2017, 2022), held=range(2022, 2027)),
    'cbb': dict(window=28, step=14, tune=range(2016, 2022), held=range(2022, 2027)),
    'nfl': dict(window=35, step=7, tune=range(2015, 2021), held=range(2021, 2026)),
    'cfb': dict(window=35, step=7, tune=range(2017, 2022), held=range(2022, 2026)),
}
BINS = [(1, 7), (8, 14), (15, 28), (29, 56), (57, 98), (99, 400)]
RIDGE = 0.05


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def load(sp):
    out = []
    for g in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'games_wf', f'{sp}.json.gz'))):
        d = (g.get('date') or g.get('day'))[:10]
        res = g['res'] if 'res' in g else g['hs'] - g['as']
        if g.get('m') is None or res is None:
            continue
        out.append({'S': g['S'], 'd': date.fromisoformat(d).toordinal(), 'h': g.get('home', g.get('h')), 'a': g.get('away', g.get('a')),
                    'n': int(bool(g.get('neutral', 0))), 'm': float(g['m']), 'res': float(res), 'po': int(g.get('po') or 0)})
    return out


def ratings(win):
    """ridge read-back of the model's rating from its margins in the window: m = r_home - r_away + c (1 - neutral)"""
    teams = sorted({t for g in win for t in (g['h'], g['a'])})
    ix = {t: i for i, t in enumerate(teams)}
    X = np.zeros((len(win), len(teams) + 1)); y = np.zeros(len(win))
    for k, g in enumerate(win):
        X[k, ix[g['h']]] = 1; X[k, ix[g['a']]] = -1; X[k, -1] = 1 - g['n']; y[k] = g['m']
    pen = np.eye(len(teams) + 1) * RIDGE; pen[-1, -1] = 0
    b = np.linalg.solve(X.T @ X + pen, X.T @ y)
    cnt = defaultdict(int)
    for g in win:
        cnt[g['h']] += 1; cnt[g['a']] += 1
    return {t: b[ix[t]] for t in teams if cnt[t] >= 2}, b[-1]


def rows(sp, seasons):
    """every (checkpoint, later game): season, checkpoint, days ahead, today's price m0, the model's own same-day margin, result"""
    cfg, out = SPORTS[sp], []
    by = defaultdict(list)
    for g in load(sp):
        if g['S'] in seasons:
            by[g['S']].append(g)
    for S, gs in by.items():
        gs.sort(key=lambda g: g['d'])
        d0, d1 = gs[0]['d'], gs[-1]['d']
        T = d0 + cfg['window']
        while T < d1:
            win = [g for g in gs if T - cfg['window'] <= g['d'] < T]
            if len(win) >= 8:
                r, c = ratings(win)
                for g in gs:
                    if g['d'] >= T and g['h'] in r and g['a'] in r:
                        out.append((S, T, g['d'] - T + 1, r[g['h']] - r[g['a']] + c * (1 - g['n']), g['m'], g['res']))
            T += cfg['step']
    return np.array(out, dtype=float)


def curve(h, tau, floor):
    """share of today's gap a game h days ahead keeps: 1 today, floor far out, half way there at tau days"""
    return floor + (1 - floor) * np.exp(-np.log(2) * h / tau)


def fit(R, sd0):
    """tune: (tau, floor) of the margin slope by least squares, then the win-chance shrink the same way on log loss"""
    h, m0, res = R[:, 2], R[:, 3], R[:, 5]
    best = None
    for tau in (10, 15, 20, 30, 45, 60, 90, 120, 180):
        for fl in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
            e = float(np.mean((res - curve(h, tau, fl) * m0) ** 2))
            if best is None or e < best[0]:
                best = (e, tau, fl)
    _, tau, fl = best
    b = curve(h, tau, fl)
    win = (res > 0).astype(float); keep = res != 0
    bestk = None
    for k in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0):   # sd(h)^2 = sd0^2 (1 + k (1 - b^2)): wider as the gap fades
        sd = sd0 * np.sqrt(1 + k * (1 - b ** 2))
        p = np.clip(0.5 * (1 + np.vectorize(math.erf)(b * m0 / sd / math.sqrt(2))), 1e-4, 1 - 1e-4)
        ll = float(-np.mean((win * np.log(p) + (1 - win) * np.log(1 - p))[keep]))
        if bestk is None or ll < bestk[0]:
            bestk = (ll, k)
    return {'tau': tau, 'floor': fl, 'k': bestk[1]}


def price(R, sd0, par=None):
    h, m0 = R[:, 2], R[:, 3]
    b = curve(h, par['tau'], par['floor']) if par else np.ones(len(R))
    sd = sd0 * np.sqrt(1 + par['k'] * (1 - b ** 2)) if par else sd0
    p = np.clip(0.5 * (1 + np.vectorize(math.erf)(b * m0 / sd / math.sqrt(2))), 1e-4, 1 - 1e-4)
    return b * m0, p


def clustered(d, key):
    """mean and t of a per-row difference with one cluster a (season, checkpoint): a game priced from ten checkpoints is
    not ten games"""
    c = defaultdict(list)
    for x, k in zip(d, key):
        c[k].append(x)
    m = np.array([np.mean(v) for v in c.values()]); w = np.array([len(v) for v in c.values()], dtype=float)
    mu = float(np.sum(m * w) / np.sum(w))
    # weighted cluster mean; se from the spread of cluster totals around it
    tot = (m - mu) * w
    se = float(np.sqrt(np.sum(tot ** 2) * len(m) / (len(m) - 1)) / np.sum(w))
    return mu, mu / se if se else 0.0, len(m)


def score(R, sd0, par, lo=15):
    """held out, games lo+ days ahead: log loss and margin MSE of today's price against the horizon price"""
    R = R[R[:, 2] >= lo]
    win = (R[:, 5] > 0).astype(float); keep = R[:, 5] != 0
    key = [(a, b) for a, b in zip(R[:, 0], R[:, 1])]
    out = {}
    m_f, p_f = price(R, sd0); m_h, p_h = price(R, sd0, par)
    ll = lambda p: -(win * np.log(p) + (1 - win) * np.log(1 - p))
    d = (ll(p_h) - ll(p_f))[keep]
    mu, t, n = clustered(d, [k for k, x in zip(key, keep) if x])
    out['ll'] = [round(float(np.mean(ll(p_f)[keep])), 4), round(float(np.mean(ll(p_h)[keep])), 4)]
    out['t'] = round(t, 2); out['clusters'] = n; out['n'] = int(keep.sum())
    d2 = (R[:, 5] - m_h) ** 2 - (R[:, 5] - m_f) ** 2
    mu2, t2, _ = clustered(d2, key)
    out['rmse'] = [round(float(np.sqrt(np.mean((R[:, 5] - m_f) ** 2))), 3), round(float(np.sqrt(np.mean((R[:, 5] - m_h) ** 2))), 3)]
    out['t_mse'] = round(t2, 2)
    return out


def table(R, sd0, par=None):
    out = []
    for lo, hi in BINS:
        x = R[(R[:, 2] >= lo) & (R[:, 2] <= hi)]
        if len(x) < 200:
            continue
        m0, res = x[:, 3], x[:, 5]
        slope = float(np.sum(m0 * res) / np.sum(m0 * m0))
        row = {'days': [lo, hi], 'n': len(x), 'slope': round(slope, 3), 'miss': round(float(np.sqrt(np.mean((res - slope * m0) ** 2))), 2)}
        if par:
            row['curve'] = round(float(np.mean(curve(x[:, 2], par['tau'], par['floor']))), 3)
        out.append(row)
    return out


def main():
    res = {'asof': date.today().isoformat(), 'sports': {}}
    for sp, cfg in SPORTS.items():
        tune = rows(sp, set(cfg['tune']))
        near = tune[tune[:, 2] <= 3]
        sd0 = float(np.sqrt(np.mean((near[:, 5] - near[:, 4]) ** 2)))     # the model's own same-day miss
        wk = tune[tune[:, 2] <= 7]
        lvl = float(np.sum(wk[:, 3] * wk[:, 5]) / np.sum(wk[:, 3] ** 2))    # the read-back's level: its slope on results inside a week
        tune[:, 3] *= lvl
        if '--curves' in sys.argv:
            print(sp, 'sd0 %.2f' % sd0, 'read-back vs same-day margin r %.3f' % np.corrcoef(near[:, 3], near[:, 4])[0, 1])
            for r in table(tune, sd0):
                print('   ', r)
            continue
        par = fit(tune, sd0)
        held = rows(sp, set(cfg['held']))
        # the held-out seasons take their own level and same-day miss from their games inside a week (prereg amendment):
        # scoring spread changed between eras, and a stale sd0 would let any shrink pass as a horizon effect
        hw = held[held[:, 2] <= 7]
        lvl_h = float(np.sum(hw[:, 3] * hw[:, 5]) / np.sum(hw[:, 3] ** 2))
        held[:, 3] *= lvl_h
        hn = held[held[:, 2] <= 3]
        sd0_h = float(np.sqrt(np.mean((hn[:, 5] - hn[:, 4]) ** 2)))
        s = score(held, sd0_h, par)
        s_t = score(tune, sd0, par)
        ok = s['t'] <= -2 and s['ll'][1] < s['ll'][0]
        res['sports'][sp] = {'window': cfg['window'], 'tune': [min(cfg['tune']), max(cfg['tune'])], 'held': [min(cfg['held']), max(cfg['held'])],
                             'sd0': round(sd0, 2), 'level': round(lvl, 3), 'sd0Held': round(sd0_h, 2), 'levelHeld': round(lvl_h, 3), **par, 'tuneScore': s_t, 'heldScore': s, 'ship': bool(ok),
                             'byDays': table(held, sd0_h, par)}
        print(sp, par, 'tune', s_t['ll'], s_t['t'], '| held', s['ll'], 't', s['t'], 'rmse', s['rmse'], s['t_mse'], 'SHIP' if ok else 'fail')
    if '--curves' not in sys.argv:
        with open(OUT, 'w') as f:
            json.dump(res, f, indent=1)
            f.write('\n')


if __name__ == '__main__':
    main()
