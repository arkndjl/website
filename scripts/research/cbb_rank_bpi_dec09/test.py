#!/usr/bin/env python3
"""Dec 9 2026: does the CBB ARK Ranking get closer to results if it reads ESPN's team BPI where the game model reads
ESPN's per-game forecast? The ranking has no forecast for a game, so team_rating() stands in the efficiency margin
(BPI's fallback, eff + BPI_HOME at home). Arms, all on the shipped inputs and walk (data/cbb_games_fit.json params,
CBB_FEATS order), each refit walk-forward on the seasons before:
    game   the shipped game model (per-game forecast when written before the tip)
    fall   the ranking's view: the fallback on every game
    team   ESPN's team ratings rebuilt from its earlier per-game forecasts (a ridge on the 21 days of forecasts written
           before the game's day, margin = r_home - r_away + H at home), the fallback where a team has under 3 of them
Judged on 2016-20 (tune) and 2021-26 (held), D-I games, paired t on absolute error; 2026-27 never read (lockbox).
    python3 scripts/research/cbb_rank_bpi_dec09/test.py   -> data/cbb_rank_bpi_research.json
"""
import json, os, sys, math
from collections import defaultdict
from datetime import datetime, timedelta
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cbb_games as C

FEATS = json.load(open(C.FIT))['feats']
WIN, MINN, RIDGE = 21, 3, 1.0


def team_bpi(games):
    """{game id: rebuilt team-BPI margin (home minus away) from forecasts written before the game's day}"""
    g_by = {str(g['id']): g for g in games}
    fc = []
    for gid, v in C.BPI.items():
        g = g_by.get(gid)
        if not g or not v or v[1] is None or not v[0]:
            continue
        fc.append((v[0][:10], g['home'], g['away'], 0.0 if g['neutral'] else 1.0, float(v[1]), g['season']))
    by_s = defaultdict(list)
    for r in fc:
        by_s[r[5]].append(r)
    out = {}
    for s, F in by_s.items():
        F.sort()
        days = sorted({C.et_date(g['date']) for g in games if g['season'] == s})
        for d in days:
            lo = (datetime.strptime(d, '%Y-%m-%d') - timedelta(days=WIN)).strftime('%Y-%m-%d')
            W = [r for r in F if lo <= r[0] < d]
            if len(W) < 50:
                continue
            teams = sorted({t for r in W for t in (r[1], r[2])}); ix = {t: i for i, t in enumerate(teams)}
            n = defaultdict(int)
            A = np.zeros((len(W), len(teams) + 1)); b = np.zeros(len(W))
            for k, r in enumerate(W):
                A[k, ix[r[1]]] = 1; A[k, ix[r[2]]] = -1; A[k, -1] = r[3]; b[k] = r[4]
                n[r[1]] += 1; n[r[2]] += 1
            R = np.eye(A.shape[1]) * RIDGE; R[-1, -1] = 1e-6
            sol = np.linalg.solve(A.T @ A + R, A.T @ b)
            for g in games:
                if g['season'] != s or C.et_date(g['date']) != d:
                    continue
                h, a = g['home'], g['away']
                if n.get(h, 0) >= MINN and n.get(a, 0) >= MINN:
                    out[str(g['id'])] = float(sol[ix[h]] - sol[ix[a]] + (0 if g['neutral'] else sol[-1]))
    return out


def main():
    games, btname, d1s, tprior, avs = C.load_all()
    P = json.load(open(C.FIT))['params']
    W, rows = C.run_walk(P, games, tprior, btname, d1s, avs)
    tb = team_bpi(games)
    keep = {r[0]['id']: r[1]['bpi'] for r in rows}
    res, preds = {}, {}
    for arm in ('game', 'fall', 'team'):
        for g, x, tx in rows:
            fb = x['eff'] + C.BPI_HOME * x['home']
            x['bpi'] = keep[g['id']] if arm == 'game' else fb if arm == 'fall' else tb.get(str(g['id']), fb)
        D, Xm, y, TX, ty, S, line, tline, d1 = C.matrices(rows, FEATS)
        p = C.walk_pred(Xm, y, S, d1)
        preds[arm] = p
        cov = np.array([str(g['id']) in tb for g, _, _ in D])
    tune = (S >= C.SCORE0) & (S <= C.TUNE_END) & d1 & ~np.isnan(preds['fall'])
    held = (S > C.TUNE_END) & d1 & ~np.isnan(preds['fall'])
    lined = ~np.isnan(line)
    e = {k: np.abs(v - y) for k, v in preds.items()}
    for name, m in (('tune', tune), ('held', held), ('heldLined', held & lined), ('heldCovered', held & cov), ('tuneCovered', tune & cov)):
        res[name] = {'n': int(m.sum()), **{f'mae_{k}': round(float(e[k][m].mean()), 4) for k in e},
                     't_team_vs_fall': round(C.paired_t(e['team'][m], e['fall'][m]), 2),
                     't_game_vs_fall': round(C.paired_t(e['game'][m], e['fall'][m]), 2),
                     't_team_vs_game': round(C.paired_t(e['team'][m], e['game'][m]), 2)}
        if (m & lined).any():
            res[name]['mae_line'] = round(float(np.abs(line[m & lined] - y[m & lined]).mean()), 4)
    # each season held out
    res['bySeason'] = {int(s): {'n': int(((S == s) & d1).sum()), 'team_minus_fall': round(float((e['team'][(S == s) & d1] - e['fall'][(S == s) & d1]).mean()), 4)}
                       for s in sorted(set(S)) if s >= C.SCORE0}
    res['coverage'] = round(float(cov[d1].mean()), 3)
    res['feats'] = FEATS
    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(ROOT, 'data', 'cbb_rank_bpi_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
