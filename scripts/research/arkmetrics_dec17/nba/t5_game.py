#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, NBA (Dec 17 2026): T5 of prereg.md, a descriptive number for one game.

Four rates a 48 for every player-game with 10+ minutes, regular seasons 2018-19 to 2025-26:
  gs    Game Score a 48                        pm    raw plus-minus a 48
  gxpm  Game Score a 48 centred on the game, one shift a team so 5 x the minutes-weighted mean = the margin a 48
  gxpmb the same anchor on a ridge of season rARKPM on a-48 box rates, fit on the seasons before (walk forward)
Primary: by season, the minutes-weighted r between a player's mean single-game value and his season rARKPM (500+ MP).
Beside it: odd / even game reliability at 20 games a half.
Box lines: the full ESPN lines with plus-minus (project files team-models/nba_box_hist.json.gz; the repo's
scripts/nba_pbox_hist.json.gz named in the prereg carries no plus-minus, so it gives only the id -> name map here).
  python3 scripts/research/arkmetrics_dec17/nba/t5_game.py [/mnt/project-files] -> t5.json"""
import gzip, json, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names as NM
PF = sys.argv[1] if len(sys.argv) > 1 else '/mnt/project-files'
SEAS = list(range(2019, 2027)); FIT0 = 2014
GH = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'nba_games_hist.json.gz')))['games']
BOX = json.load(gzip.open(f'{PF}/team-models/nba_box_hist.json.gz'))
NAME = {}
for g in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'nba_pbox_hist.json.gz'))).values():
    for rows in g.values():
        for r in rows: NAME[str(r[0])] = r[1]
XS = {S: {NM.key(p['n']): p for p in json.load(open(os.path.join(ROOT, 'static', 'data', 'nba-xpm', f'{S}.json')))['players']
          if not p.get('pr') and p.get('txpm') is not None} for S in range(FIT0, 2027)}
# a line: id, min, pts, fgm, fga, 3pm, 3pa, ftm, fta, oreb, dreb, ast, stl, blk, tov, pf, +/-
RATE = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]


def gs(r):
    _, mn, pts, fgm, fga, f3, f3a, ftm, fta, orb, drb, ast, stl, blk, tov, pf, pm = r
    return pts + .4 * fgm - .7 * fga - .4 * (fta - ftm) + .7 * orb + .3 * drb + stl + .7 * ast + .7 * blk - .4 * pf - tov


def season_lines(S):
    """pid -> summed box line of the season (regular season games)"""
    acc = defaultdict(lambda: np.zeros(17))
    for g in GH:
        if g['S'] != S or g['t'] != 2 or not g.get('fin') or g['id'] not in BOX: continue
        for rows in BOX[g['id']].values():
            for r in rows:
                if r[1] > 0: acc[str(r[0])] += np.array([0] + [float(x) for x in r[1:]])
    return acc


def ridge(S):
    """weights of season rARKPM on a-48 box rates over the league, seasons FIT0..S-1 (minutes-weighted ridge)"""
    X, y, w = [], [], []
    for Y in range(FIT0, S):
        L = season_lines(Y); tot = sum(L.values()); lg = tot[RATE] / tot[1] * 48
        for pid, a in L.items():
            p = XS[Y].get(NM.key(NAME.get(pid, '')))
            if not p or a[1] < 250: continue
            X.append(a[RATE] / a[1] * 48 - lg); y.append(p['txpm']); w.append(a[1])
    X, y, w = np.array(X), np.array(y), np.array(w)
    Xw = X * w[:, None]; b = np.linalg.solve(X.T @ Xw + 5.0 * w.mean() * np.eye(X.shape[1]), Xw.T @ y)
    return b, len(y)


def run():
    res = {'seasons': SEAS, 'by_season': {}}
    V = {k: {S: defaultdict(list) for S in SEAS} for k in ('gs', 'pm', 'gxpm', 'gxpmb')}; sums = {'c': [], 'cb': []}
    for S in SEAS:
        b, nfit = ridge(S); L = season_lines(S); tot = sum(L.values()); lg = tot[RATE] / tot[1] * 48
        for g in GH:
            if g['S'] != S or g['t'] != 2 or not g.get('fin') or g['id'] not in BOX: continue
            bx = BOX[g['id']]
            if g['h'] not in bx or g['a'] not in bx: continue
            rows = {t: [r for r in bx[t] if r[1] > 0] for t in (g['h'], g['a'])}
            tmin = {t: sum(r[1] for r in rows[t]) for t in rows}
            if min(tmin.values()) < 200: continue
            gm = tmin[g['h']] / 5; marg = {g['h']: g['hs'] - g['as'], g['a']: g['as'] - g['hs']}
            for key, f in (('gxpm', lambda r: gs(r) / r[1] * 48), ('gxpmb', lambda r: float((np.array(r, float)[RATE] / r[1] * 48 - lg) @ b))):
                allr = [(t, r, f(r)) for t in rows for r in rows[t]]
                mu = sum(x * r[1] for t, r, x in allr) / sum(r[1] for t, r, x in allr)
                for t in rows:
                    rr = [(r, x - mu) for tt, r, x in allr if tt == t]
                    d = (marg[t] * 48 / gm - 5 * sum(x * r[1] for r, x in rr) / tmin[t]) / 5
                    for r, x in rr:
                        if r[1] >= 10: V[key][S][str(r[0])].append(x + d)
            for t in rows:
                for r in rows[t]:
                    if r[1] >= 10:
                        V['gs'][S][str(r[0])].append(gs(r) / r[1] * 48); V['pm'][S][str(r[0])].append(r[16] / r[1] * 48)
        row = {'ridge_n': nfit}
        for key in V:
            a = [(float(np.mean(l)), p['txpm'], p['mp']) for pid, l in V[key][S].items()
                 for p in [XS[S].get(NM.key(NAME.get(pid, '')))] if p and p['mp'] >= 500]
            x, y, w = (np.array(c, float) for c in zip(*a))
            xm, ym = x - np.average(x, weights=w), y - np.average(y, weights=w)
            row[key] = round(float((w * xm * ym).sum() / ((w * xm * xm).sum() * (w * ym * ym).sum()) ** .5), 4); row['n'] = len(a)
            h = [(np.mean(l[0:40:2]), np.mean(l[1:40:2])) for l in V[key][S].values() if len(l) >= 40]
            row[key + '_split'] = round(float(np.corrcoef(*zip(*h))[0, 1]), 4)
        res['by_season'][S] = row; print(S, row, flush=True)
    t = lambda a, b: float(np.mean(d := [res['by_season'][S][a] - res['by_season'][S][b] for S in SEAS]) / (np.std(d, ddof=1) / len(d) ** .5))
    mean = lambda k: round(float(np.mean([res['by_season'][S][k] for S in SEAS])), 4)
    res['mean_r'] = {k: mean(k) for k in V}; res['split20'] = {k: mean(k + '_split') for k in V}
    res['t'] = {f'{c}_vs_{b}': round(t(c, b), 2) for c in ('gxpm', 'gxpmb') for b in ('gs', 'pm')}
    res['t']['gxpmb_vs_gxpm'] = round(t('gxpmb', 'gxpm'), 2)
    res['k_n'] = {f'{c}_vs_{b}': f"{sum(res['by_season'][S][c] > res['by_season'][S][b] for S in SEAS)}/{len(SEAS)}" for c in ('gxpm', 'gxpmb') for b in ('gs', 'pm')}
    res['pass'] = {c: bool(res['t'][f'{c}_vs_gs'] >= 2 and res['t'][f'{c}_vs_pm'] >= 2) for c in ('gxpm', 'gxpmb')}
    json.dump(res, open(os.path.join(HERE, 't5.json'), 'w'), indent=1)
    print({k: v for k, v in res.items() if k != 'by_season'})


if __name__ == '__main__':
    run()
