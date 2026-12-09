#!/usr/bin/env python3
"""NBA: the ARK Ranking against the standings and FiveThirtyEight's Elo and CARM-Elo (prereg.md).
    python3 scripts/research/rank_vs_public_dec09/nba.py
538's file is the archived copy on DataHub (nba_elo.csv, through 2017-18), kept in scripts/.cache/vs_public/538/."""
import csv, json, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import core as K
import nba_games as N
import nba_games_fit as NF
LAST = 2026
T538 = {'BRK': 'BKN', 'CHO': 'CHA', 'PHO': 'PHX', 'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}


def main():
    games, names = N.load_hist(); games = [g for g in games if g['S'] <= LAST]
    inj = NF.load_inj(); F = json.load(open(N.FIT)); feats = F['feats']; params = F['params']
    P, Pn, PT = NF.measure_P(games, names, inj, params)
    m = N.Model(names, PT, inj=inj, **params)
    rows = []; snaps = []; cur = None; teams = defaultdict(set)
    for g in games:
        teams[g['S']].update((g['h'], g['a']))
    for g in games:
        x, tx = m.feats(g)
        d = N.gday(N.tipdt(g))
        if (g['S'], d) != cur:
            cur = (g['S'], d)
            if g['S'] >= N.FIRST + 1:
                pace = m.lgp[0] / m.lgp[1]; net = lambda t: m.rate(m.off, t) - m.rate(m.dfn, t)
                snaps.append((g['S'], str(d), {t: {'elo': (m.elo[t] - 1505) / 28, 'eff': net(t) * (pace + m.rate(m.pace, t)) / 100, 'mkt': m.mkt[t],
                                                   'lin': m.lineup(t) - m.rate(m.base, t, 1.0), 'roster': m.lineup(t)} for t in teams[g['S']]}))
            m.feats(g)             # the snapshot's lineup calls reset tonight's state: read the game again before the update
        if g.get('fin') and g['S'] >= N.FIRST + 1:
            rows.append((g, x, str(d)))
        m.update(g)
    X = np.array([[x[f] for f in feats] for g, x, d in rows]); y = np.array([g['hs'] - g['as'] for g, x, d in rows], float)
    S = np.array([g['S'] for g, x, d in rows]); pred = NF.wf(X, y, S)
    coef = {s: dict(zip(feats, np.linalg.lstsq(X[S < s], y[S < s], rcond=None)[0])) for s in range(N.SCORE_FROM, LAST + 1)}
    team = [k for k in feats if k in ('elo', 'eff', 'mkt', 'lin', 'roster')]
    # the same rating with the market rating left out of the fit, so the other parts carry what they can of it
    f2 = [k for k in feats if k != 'mkt']; X2 = X[:, [feats.index(k) for k in f2]]
    coef2 = {s: dict(zip(f2, np.linalg.lstsq(X2[S < s], y[S < s], rcond=None)[0])) for s in range(N.SCORE_FROM, LAST + 1)}
    ark = K.System('ARKRANK', pub=False); nomkt = K.System('ARK without the market rating', pub=False)
    for s, d, c in snaps:
        if s in coef:
            ark.add(s, d, vals={t: sum(coef[s][k] * v[k] for k in team) for t, v in c.items()})
            nomkt.add(s, d, vals={t: sum(coef2[s][k] * v[k] for k in team if k != 'mkt') for t, v in c.items()})
    G = [{'id': g['id'], 'S': g['S'], 'day': d, 'h': g['h'], 'a': g['a'], 'y': g['hs'] - g['as'], 'home': 0.0 if g['n'] else 1.0, 'line': g.get('L')} for g, x, d in rows]
    base = K.baselines(G)
    # 538: each team's rating before its game, as the file has it (a snapshot the morning of every game day)
    elo, car = K.System('538 Elo'), K.System('538 CARM-Elo')
    f = os.path.join(K.CA, '538', 'nba_elo.csv'); cur = {}; byd = defaultdict(list)
    for r in csv.DictReader(open(f)):
        if int(r['season']) >= 2015:
            byd[(int(r['season']), r['date'])].append(r)
    ce, cc = defaultdict(dict), defaultdict(dict)
    for (s, d) in sorted(byd):
        for r in byd[(s, d)]:
            for t, e, c in ((r['team1'], r['elo1_pre'], r['carmelo1_pre']), (r['team2'], r['elo2_pre'], r['carmelo2_pre'])):
                t = T538.get(t.upper(), t.upper())
                if e:
                    ce[s][t] = float(e)
                if c:
                    cc[s][t] = float(c)
        if len(ce[s]) >= 28:
            elo.add(s, d, vals=dict(ce[s]))
        if len(cc[s]) >= 28:
            car.add(s, d, vals=dict(cc[s]))
    miss = {t for s in ce for t in ce[s]} - {t for s in teams for t in teams[s]}
    assert not miss, miss
    mon = np.array([g['day'][5:7] for g in G]); early = np.isin(mon, ['10', '11'])
    K.run('nba', G, {'ark': ark, 'arkNoMkt': nomkt, **base, 'elo538': elo, 'carmelo538': car}, N.SCORE_FROM, LAST, forecasts={'model': pred}, early=early,
          tables={'lined': (['ark', 'arkNoMkt', 'srs', 'pointDiff', 'standings', 'close'], N.SCORE_FROM),
                  'to2018': (['ark', 'arkNoMkt', 'carmelo538', 'elo538', 'srs', 'pointDiff', 'standings', 'close'], N.SCORE_FROM)},
          note={'teamParts': team, 'market': 'mkt' in team, 'weights': {k: round(float(coef[LAST][k]), 4) for k in feats}})


if __name__ == '__main__':
    main()
