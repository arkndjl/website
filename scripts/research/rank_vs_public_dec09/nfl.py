#!/usr/bin/env python3
"""NFL: the ARK Ranking against ESPN's FPI, nfelo, FiveThirtyEight's Elo and the standings (prereg.md).
    python3 scripts/research/rank_vs_public_dec09/nfl.py
FPI by week: ESPN's core API powerindex, each run keyed by its own run date (pull_fpi in scripts/.cache/vs_public/nfl).
nfelo: github.com/greerreNFL/nfelo output_data/nfelo_games.csv (each team's rating before its game). 538: the archived
nfl_elo.csv on DataHub, through 2017."""
import csv, gzip, json, os, sys
from collections import defaultdict
from datetime import datetime, timedelta
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import core as K
import nfl_games as N
LAST = 2025; FIRST = 2015
NORM = {'WSH': 'WAS', 'LAR': 'LA', 'OAK': 'LV', 'SD': 'LAC', 'STL': 'LA'}
tm = lambda t: N.team(NORM.get(t.upper(), t.upper()))


def main():
    games, box, qbs = N.load(LAST); N.index_qbs(qbs, games); N.load_qb_teams(LAST)
    F = json.load(open(N.FIT)); feats = list(F['coef'])
    inj = N.injury_history(games, range(N.INJ_FIRST, LAST + 1))
    m = N.Model(**F['params'])
    qbw = {}
    for g in games:
        qbw[(g['season'], g['week'], N.team(g['home_team']))] = g['home_qb_id']; qbw[(g['season'], g['week'], N.team(g['away_team']))] = g['away_qb_id']
    teams = defaultdict(set)
    for g in games:
        teams[int(g['season'])].update((N.team(g['home_team']), N.team(g['away_team'])))
    rows = []; snaps = []; cur = None; lastq = {}
    for g in games:
        x, tx = m.feats(g); s = int(g['season'])
        if (s, g['gameday']) != cur:
            cur = (s, g['gameday'])
            if s >= 2012:
                c = {}
                for t in teams[s]:
                    q = qbw.get((g['season'], g['week'], t)) or lastq.get(t)
                    c[t] = {'elo': (m.elo[t] - 1505) / 25, 'qb': ((m.qbval(q) - m.rate(m.qbt, t, m.repl)) if q else 0.0) * 38, 'mkt': m.mkt[t], 'ret': m.retv(t)}
                snaps.append((s, g['gameday'], c))
        r = inj.get(g['game_id'])
        if r:
            x['inj'] = (r[2] + r[3]) - (r[0] + r[1]); x['ir'] = r[5] - r[4]
        if g['home_score'] not in ('', 'NA') and s >= 2012:
            rows.append((g, x))
        lastq[N.team(g['home_team'])] = g['home_qb_id']; lastq[N.team(g['away_team'])] = g['away_qb_id']
        m.update(g, box, qbs)
    X = np.array([[x[f] for f in feats] for g, x in rows]); y = np.array([N.num(g['result']) for g, x in rows]); S = np.array([int(g['season']) for g, x in rows])
    pred = np.full(len(y), np.nan); coef = {}
    for s in range(FIRST, LAST + 1):
        b = np.linalg.lstsq(X[S < s], y[S < s], rcond=None)[0]; pred[S == s] = X[S == s] @ b; coef[s] = dict(zip(feats, b))
    team = ['elo', 'qb', 'mkt', 'ret']
    # weights for the rating without the market rating: the same fit with that column out
    f2 = [f for f in feats if f != 'mkt']; X2 = X[:, [feats.index(f) for f in f2]]
    coef2 = {s: dict(zip(f2, np.linalg.lstsq(X2[S < s], y[S < s], rcond=None)[0])) for s in range(FIRST, LAST + 1)}
    ark = K.System('ARKRANK', pub=False); nomkt = K.System('ARK without the market rating', pub=False)
    for s, d, c in snaps:
        if s in coef:
            ark.add(s, d, vals={t: sum(coef[s][k] * v[k] for k in team) for t, v in c.items()})
            nomkt.add(s, d, vals={t: sum(coef2[s][k] * v[k] for k in team if k != 'mkt') for t, v in c.items()})
    G = [{'id': g['game_id'], 'S': int(g['season']), 'day': g['gameday'], 'h': N.team(g['home_team']), 'a': N.team(g['away_team']), 'y': N.num(g['result']),
          'home': x['home'], 'line': N.num(g['spread_line'], None), 'wk': int(g['week'])} for g, x in rows]
    base = K.baselines(G)
    C = os.path.join(K.CA, 'nfl')
    # ESPN FPI: a run counts for games on the days after its run date
    fpi = K.System('ESPN FPI'); E = json.load(open(os.path.join(C, 'espn_teams.json')))
    for s, t, w, key, lu, v in json.load(open(os.path.join(C, 'fpi_weeks.json'))):
        if key and FIRST <= s <= LAST:
            d = (datetime.strptime(str(key)[:8], '%Y%m%d') + timedelta(days=1)).strftime('%Y-%m-%d')
            fpi.add(s, d, vals={tm(E[k]): x for k, x in v.items() if k in E})
    # nfelo and 538: each team's rating before its game, a snapshot every game day
    def pregame(label, rws):
        sy = K.System(label); by = defaultdict(list); cur = defaultdict(dict)
        for s, d, h, a, eh, ea in rws:
            by[(s, d)].append((h, a, eh, ea))
        for (s, d) in sorted(by):
            for h, a, eh, ea in by[(s, d)]:
                cur[s][h] = eh; cur[s][a] = ea
            if len(cur[s]) >= 30:
                sy.add(s, d, vals=dict(cur[s]))
        return sy
    gd = {g['game_id']: g for g, x in rows}
    nf = []
    for r in csv.DictReader(open(os.path.join(C, 'nfelo_games.csv'))):
        g = gd.get(r['game_id'])
        if g and r['starting_nfelo_home']:
            nf.append((int(g['season']), g['gameday'], N.team(g['home_team']), N.team(g['away_team']), float(r['starting_nfelo_home']), float(r['starting_nfelo_away'])))
    e5 = []
    for r in csv.DictReader(open(os.path.join(K.CA, '538', 'nfl_elo.csv'))):
        if int(r['season']) >= FIRST and r['elo1_pre']:
            e5.append((int(r['season']), r['date'], tm(r['team1']), tm(r['team2']), float(r['elo1_pre']), float(r['elo2_pre'])))
    assert {t for x in e5 for t in x[2:4]} <= {t for s in teams for t in teams[s]}
    # ESPN's own game forecast, only where the record was last written before kickoff
    ep = json.load(gzip.open(os.path.join(N.ROOT, 'scripts', 'data', 'public_ratings', 'nfl_fpi.json.gz'), 'rt')); pre = []; late = 0
    for g, x in rows:
        r = ep.get(g['game_id']) or {}; v = np.nan
        if r.get('pd') is not None and r.get('mod'):
            ko = datetime.strptime(g['gameday'] + ' ' + (g['gametime'] or '13:00'), '%Y-%m-%d %H:%M') + timedelta(hours=4)
            if datetime.strptime(r['mod'], '%Y-%m-%dT%H:%MZ') < ko:
                v = r['pd']
            else:
                late += 1
        pre.append(v)
    wk = np.array([g['wk'] for g in G]); early = wk <= 6
    nfe = pregame('nfelo', nf)
    res = K.run('nfl', G, {'ark': ark, 'arkNoMkt': nomkt, 'fpi': fpi, 'nfelo': nfe, 'elo538': pregame('538 Elo', e5), **base}, FIRST, LAST,
          forecasts={'model': pred}, early=early,
          tables={'lined': (['ark', 'arkNoMkt', 'fpi', 'nfelo', 'srs', 'pointDiff', 'standings', 'close'], FIRST),
                  'to2017': (['ark', 'arkNoMkt', 'fpi', 'nfelo', 'elo538', 'srs', 'pointDiff', 'standings', 'close'], FIRST)},
          note={'teamParts': team, 'market': True, 'weights': {k: round(float(coef[LAST][k]), 4) for k in feats}, 'espnGame': {'beforeKickoff': int(np.sum(~np.isnan(np.array(pre, float)))), 'after': late}})
    # the cross-sport arm of the CFB result: a public rating beside ours in the ranking (tune 2017-20, held 2021-25)
    arms = {k: K.stack(G, ark.read(G), sy.read(G), 2021, 250) for k, sy in (('fpi', fpi), ('nfelo', nfe))}
    print('stack arms', json.dumps(arms))
    R = json.load(open(K.OUT)); R['nfl']['stackArms'] = arms; json.dump(R, open(K.OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
