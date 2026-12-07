# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Rematch effect (prereg.md first): does the loser of a team's first meeting with an opponent beat the walk-forward
game model in the second meeting that season? Leave one season out, a ridge constant (A) or a first-margin slope (B)
on the revenge team's expected margin; NHL a logit shift on its win chance.

    python3 scripts/research/rematch_dec07/test.py          -> data/rematch_research.json
"""
import gzip
import json
import math
import os
from collections import defaultdict

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
WF = os.path.join(ROOT, 'scripts', 'data', 'games_wf')
OUT = os.path.join(ROOT, 'data', 'rematch_research.json')
LOCK = {'cfb': 2026, 'nfl': 2026, 'cbb': 2027, 'nba': 2027, 'nhl': 2027}
SD = {'nfl': 12.86, 'nba': 12.25, 'cbb': 11.5}
CAP = {'cfb': 28, 'nfl': 28, 'cbb': 25, 'nba': 25, 'nhl': 4}
SCALE = {'cfb': 14, 'nfl': 14, 'cbb': 14, 'nba': 14, 'nhl': 2}
LAM = 10.0


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def rows(sport):
    out = []
    for g in json.load(gzip.open(os.path.join(WF, sport + '.json.gz'))):
        if g['S'] >= LOCK[sport]:
            continue
        if sport == 'nhl':
            if g.get('hs') is None or g.get('p') is None or g['hs'] == g['as']:
                continue
            c = g.get('c') or {}
            out.append({'S': g['S'], 'd': g['day'], 'h': g['h'], 'a': g['a'], 'res': g['hs'] - g['as'],
                        'p': g['p'], 'pm': c.get('p'), 'po': g['po'], 'n': 0, 'id': g['id']})
            continue
        if g.get('res') is None or g.get('m') is None:
            continue
        po = g.get('po', 0)
        if sport == 'cfb':
            po = int((g.get('wk') or 0) >= 15)
        out.append({'S': g['S'], 'd': g['date'][:10], 'h': g['home'], 'a': g['away'], 'res': g['res'], 'm': g['m'],
                    'L': g.get('L'), 'po': po, 'n': int(g.get('neutral') or 0), 'sd': g.get('sigma') or SD[sport],
                    'id': g['id']})
    return out


def rematches(sport, rs):
    """each rematch seen from the revenge team: sign s (1 home, -1 away), first margin f (>0, the earlier loss)"""
    rs = sorted(rs, key=lambda r: (r['d'], str(r['id'])))
    last = {}
    out = []
    for r in rs:
        key = (r['S'], frozenset((r['h'], r['a'])))
        prev = last.get(key)
        if prev is not None and prev['res'] != 0:
            loser = prev['a'] if prev['res'] > 0 else prev['h']
            s = 1 if loser == r['h'] else -1
            q = dict(r, s=s, f=min(abs(prev['res']), CAP[sport]) / SCALE[sport], gap=(r['d'] > prev['d']),
                     prevpo=prev['po'])
            # site of the revenge team now
            q['site'] = 'neutral' if r['n'] else ('home' if s == 1 else 'away')
            out.append(q)
        if r['res'] != 0:
            last[key] = r
    return out


def fit(train, x, lam=LAM):
    """ridge slope of the revenge residual on x (no intercept beyond x)"""
    X = np.array([x(q) for q in train])
    if sport_is_nhl[0]:
        # Newton on the logit shift, ridge in rematch games
        b = 0.0
        for _ in range(30):
            z = np.array([math.log(q['p'] / (1 - q['p'])) * q['s'] for q in train]) + b * X
            p = 1 / (1 + np.exp(-z))
            y = np.array([float(q['res'] * q['s'] > 0) for q in train])
            g = np.sum((y - p) * X) - lam * b * 0.25
            h = np.sum(p * (1 - p) * X * X) + lam * 0.25
            b += g / h
        return b
    y = np.array([q['s'] * (q['res'] - q['m']) for q in train])
    return float(X @ y / (X @ X + lam))


sport_is_nhl = [False]


def score(sport, q, b, x):
    """(squared error or log loss, win log loss) for the revenge team with shift b x x(q)"""
    if sport == 'nhl':
        z = math.log(q['p'] / (1 - q['p'])) * q['s'] + b * x(q)
        p = 1 / (1 + math.exp(-z))
        y = q['res'] * q['s'] > 0
        ll = -math.log(p if y else 1 - p)
        return ll, ll
    e = q['s'] * q['m'] + b * x(q)
    a = q['s'] * q['res']
    p = min(max(Phi(e / q['sd']), 1e-6), 1 - 1e-6)
    return (a - e) ** 2, -math.log(p if a > 0 else 1 - p)


def loso(sport, R, x):
    seasons = sorted({q['S'] for q in R})
    d, dll, wins, per = [], [], 0, {}
    bs = []
    for S in seasons:
        tr = [q for q in R if q['S'] != S]
        te = [q for q in R if q['S'] == S]
        if not te or not tr:
            continue
        b = fit(tr, x)
        bs.append(b)
        ds = [score(sport, q, b, x)[0] - score(sport, q, 0.0, x)[0] for q in te]
        dl = [score(sport, q, b, x)[1] - score(sport, q, 0.0, x)[1] for q in te]
        d += ds
        dll += dl
        per[S] = round(float(np.mean(ds)), 3)
        wins += np.mean(ds) < 0
    d = np.array(d)
    t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if len(d) > 2 and d.std() > 0 else 0.0
    dl = np.array(dll)
    tl = float(dl.mean() / (dl.std(ddof=1) / math.sqrt(len(dl)))) if len(dl) > 2 and dl.std() > 0 else 0.0
    return {'b_all': round(fit(R, x), 3), 'b_folds': [round(v, 3) for v in bs], 'd_loss': round(float(d.mean()), 4),
            't': round(t, 2), 'd_ll': round(float(dl.mean()), 5), 't_ll': round(tl, 2), 'seasons_better': int(wins),
            'seasons': len(per), 'by_season': per}


def describe(sport, R):
    """raw revenge residuals: model and closing line, with t"""
    def st(v):
        v = np.array(v, float)
        if len(v) < 2:
            return {'n': len(v)}
        return {'n': len(v), 'mean': round(float(v.mean()), 3),
                't': round(float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))), 2)}
    if sport == 'nhl':
        y = [float(q['res'] * q['s'] > 0) for q in R]
        p = [q['p'] if q['s'] == 1 else 1 - q['p'] for q in R]
        pm = [(q['pm'] if q['s'] == 1 else 1 - q['pm']) for q in R if q['pm']]
        ym = [float(q['res'] * q['s'] > 0) for q in R if q['pm']]
        return {'model': {**st(np.array(y) - np.array(p)), 'win': round(float(np.mean(y)), 3),
                          'exp': round(float(np.mean(p)), 3)},
                'market': {**st(np.array(ym) - np.array(pm)), 'win': round(float(np.mean(ym)), 3) if ym else None,
                           'exp': round(float(np.mean(pm)), 3) if pm else None}}
    mod = [q['s'] * (q['res'] - q['m']) for q in R]
    mk = [q['s'] * (q['res'] - q['L']) for q in R if q['L'] is not None]
    ats = [q['s'] * (q['res'] - q['L']) for q in R if q['L'] is not None and q['res'] != q['L']]
    return {'model': st(mod), 'market': st(mk),
            'ats': round(float(np.mean([v > 0 for v in ats])), 3) if ats else None, 'ats_n': len(ats),
            'win': round(float(np.mean([q['s'] * q['res'] > 0 for q in R])), 3),
            'exp_win': round(float(np.mean([Phi(q['s'] * q['m'] / q['sd']) for q in R])), 3)}


def main():
    res = {}
    for sport in ['cfb', 'cbb', 'nfl', 'nba', 'nhl']:
        sport_is_nhl[0] = sport == 'nhl'
        allr = rematches(sport, rows(sport))
        groups = {'all': allr, 'regular': [q for q in allr if q['po'] == 0],
                  'post': [q for q in allr if q['po'] != 0]}
        if sport in ('nba', 'nhl'):
            # a playoff series is the same pair every game: games after a loss in the series apart from the rest
            groups['post'] = [q for q in allr if q['po'] != 0 and q['prevpo'] == 0]
            groups['series'] = [q for q in allr if q['po'] != 0 and q['prevpo'] != 0]
        if sport == 'cbb':
            groups['post'] = [q for q in allr if q['po'] != 0]
        out = {}
        for gname, R in groups.items():
            if len(R) < 10:
                out[gname] = {'n': len(R)}
                continue
            o = {'n': len(R), 'raw': describe(sport, R)}
            o['site'] = {s: describe(sport, [q for q in R if q['site'] == s]) for s in ('home', 'away', 'neutral')
                         if sum(q['site'] == s for q in R) >= 5}
            o['A'] = loso(sport, R, lambda q: 1.0)
            o['B'] = loso(sport, R, lambda q: q['f'])
            out[gname] = o
        res[sport] = out
        a = out['all']
        print(sport, a['n'], a['raw']['model'], a['raw']['market'], 'A', a['A']['b_all'], a['A']['t'],
              a['A']['seasons_better'], '/', a['A']['seasons'], 'B', a['B']['b_all'], a['B']['t'])
        for gname in out:
            if gname != 'all' and 'raw' in out[gname]:
                g = out[gname]
                print('   ', gname, g['n'], g['raw']['model'], g['raw']['market'], 'A', g['A']['b_all'], g['A']['t'],
                      g['A']['seasons_better'], '/', g['A']['seasons'], 'B', g['B']['t'])
    json.dump(res, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
