#!/usr/bin/env python3
"""Dec 9 2026: the ARK Ranking against KenPom, Barttorvik and EvanMiya, each read from its ranks alone (prereg.md,
Amendment 5).   python3 scripts/research/cbb_vs_public_dec09/massey.py [path to MMasseyOrdinals.csv]

The Massey ordinals file (Kaggle, March Machine Learning Mania; never committed) holds each system's rank of every
team on about 19 days a season. A rank becomes a rating on one shared curve (the normal quantile of its place among
the teams that system ranks that day), a game's margin is a x (home rating - away rating) + b x home court, a and b
fit for each system on every season but the one scored. Ours is read the same way: the ranking's net rating at the
first solve on or after each of those days (walks.py snap), turned into ranks, then into the same curve.
"""
import csv, json, math, os, pickle, sys
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import NormalDist
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
import cbb_games as C
import test as T
CA = os.path.join(ROOT, 'scripts', '.cache', 'cbb', 'vs_public'); MD = os.path.join(CA, 'massey')
OUT = os.path.join(ROOT, 'data', 'cbb_vs_public_research.json')
SYS = {'POM': 'kenpom', 'TRK': 'barttorvik', 'EMK': 'evanmiya', 'EBP': 'espnBpi', 'HAS': 'haslametrics', 'MAS': 'massey'}
EDGE = 2.0; ND = NormalDist()


def team_map(rows):
    """Massey TeamID -> ESPN id, through the file's own spellings of ESPN's and Barttorvik's names"""
    sp = {}
    for r in csv.DictReader(open(os.path.join(MD, 'MTeamSpellings.csv'), encoding='latin-1')):
        sp[r['TeamNameSpelling'].strip().lower()] = int(r['TeamID'])
    for r in csv.DictReader(open(os.path.join(MD, 'MTeams.csv'))):
        sp.setdefault(r['TeamName'].strip().lower(), int(r['TeamID']))
    votes = defaultdict(lambda: defaultdict(int))
    for g, _, _ in rows:
        for e, names in ((g['home'], (g.get('hn'), g.get('hb'))), (g['away'], (g.get('an'), g.get('ab')))):
            for nm in names:
                if not nm:
                    continue
                k = nm.strip().lower()
                for v in (k, k.replace('.', ''), k.replace(' state', ' st'), k.replace('-', ' '), k.replace("'", '')):
                    if v in sp:
                        votes[e][sp[v]] += 1; break
    m = {}
    for e, v in votes.items():
        t = max(v, key=v.get); m.setdefault(t, []).append((v[t], e))
    return {t: max(v)[1] for t, v in m.items()}


def main(path):
    rows = T.load('base')['rows']
    A = T.score(rows, T.BASE)
    D, y, S, line, d1 = A['D'], A['y'], A['S'], A['line'], A['d1']
    games = C.load_hist(); by = defaultdict(list)
    for g in games:
        by[g['season']].append(g)
    d1s = {s: C.d1_set(v) for s, v in by.items()}
    both = d1 & np.array([g['home'] in d1s[g['season']] and g['away'] in d1s[g['season']] for g, _, _ in D])
    day = np.array(A['day']); N = len(D)
    tm = team_map(rows)
    zero = {int(r['Season']): datetime.strptime(r['DayZero'], '%m/%d/%Y') for r in csv.DictReader(open(os.path.join(MD, 'MSeasons.csv')))}
    # ranks[sys][season][daynum] = {espn id: rank}
    ranks = {k: defaultdict(lambda: defaultdict(dict)) for k in SYS}
    for r in csv.reader(open(path)):
        if r[2] in SYS and r[0] != 'Season' and int(r[0]) >= 2015:
            e = tm.get(int(r[3]))
            if e:
                ranks[r[2]][int(r[0])][int(r[1])][e] = int(r[4])
    # ours on KenPom's ranking days: the first solve on or after the day (results through the day before)
    snap = pickle.load(open(os.path.join(CA, 'snap.pkl'), 'rb'))
    ranks['ARK'] = defaultdict(lambda: defaultdict(dict)); ranks['PUB'] = defaultdict(lambda: defaultdict(dict)); stale = []
    # the published ranking's own number (cbb_tourney.team_rating): efficiency at the eff + forecast weight, Elo, game
    # control and the market gap, each at the weight the seasons before gave it
    import control_ratings as CR
    F = T.BASE; X = A['X']; o = [i for i in range(len(F)) if F[i] != 'mdis']
    cuts = {s: sorted({(zero[s] + timedelta(days=dn)).strftime('%Y-%m-%d') for dn in dd}) for s, dd in ranks['POM'].items() if s in zero}
    mds = {}; C.dis_col(D, X[:, o], y, S, d1, line, -1, cuts=cuts, states=mds)
    H = json.load(__import__('gzip').open(CR.CBB_HIST, 'rt')); gcs = {}
    CR.ratings(CR.cbb_gl([g for g in games if g.get('hs') is not None]), H['control'], snap=gcs, **CR.CBB_FIT)
    gcd = defaultdict(list)
    for (s_, d_) in gcs:
        gcd[s_].append(d_)
    gcd = {s_: sorted(v) for s_, v in gcd.items()}
    wts = {}
    for s in range(C.SCORE0, C.LAST + 1):
        tr = (S < s) & d1; wts[s] = dict(zip(F, np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]))
    for s, dd in ranks['POM'].items():
        if s not in snap:
            continue
        teams = snap[s]['teams']; sn = snap[s]['snap']; d0 = datetime(s - 1, 11, 1)
        for dn, rk in dd.items():
            want = (zero[s] + timedelta(days=dn) - d0).days
            hit = next((h for h in sn if h[0] >= want), None)
            if hit is None:
                continue
            stale.append(hit[0] - want)
            net = {t: float(hit[1][i]) for i, t in enumerate(teams) if t in rk}
            for j, t in enumerate(sorted(net, key=lambda t: -net[t])):
                ranks['ARK'][s][dn][t] = j + 1
            if s in wts:
                w = wts[s]; cd = (zero[s] + timedelta(days=dn)).strftime('%Y-%m-%d')
                md = mds.get((s, cd), {}); gk = next((x for x in gcd.get(s, []) if x >= cd), None); gc = gcs.get((s, gk), {}) if gk else {}
                elo = {t: float(hit[2][i]) for i, t in enumerate(teams) if t in rk}
                pub = {t: (w['eff'] + w['bpi']) * net[t] * hit[3] / 100 + w['elo'] * elo[t] / 25 + w['gc'] * gc.get(t, gc.get('_other', 0.0)) + w['mdis'] * md.get(t, 0.0) for t in net}
                for j, t in enumerate(sorted(pub, key=lambda t: -pub[t])):
                    ranks['PUB'][s][dn][t] = j + 1
    names = {'ARK': 'arkEff', 'PUB': 'ark', **SYS}
    z = {}; age = {}
    for k in ranks:
        v = np.full(N, np.nan); ag = np.full(N, np.nan)
        days = {s: sorted(dd) for s, dd in ranks[k].items()}
        for i, (g, _, _) in enumerate(D):
            s = g['season']
            if s not in days or s not in zero:
                continue
            gd = (datetime.strptime(day[i], '%Y-%m-%d') - zero[s]).days
            ok = [d for d in days[s] if d <= gd]
            if not ok:
                continue
            rk = ranks[k][s][ok[-1]]; n = max(rk.values())
            rh, ra = rk.get(g['home']), rk.get(g['away'])
            if rh is None or ra is None:
                continue
            v[i] = ND.inv_cdf(1 - (rh - .5) / n) - ND.inv_cdf(1 - (ra - .5) / n); ag[i] = gd - ok[-1]
        z[names[k]] = v; age[names[k]] = ag
    home = np.array([0.0 if g['neutral'] else 1.0 for g, _, _ in D])
    sysm = {}; coef = {}
    for k, v in z.items():
        m = np.full(N, np.nan); okk = both & ~np.isnan(v); X = np.column_stack([v, home]); cs = {}
        for s in sorted(set(S[okk])):
            tr = okk & (S != s)
            b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]; m[S == s] = (X @ b)[S == s]; cs[int(s)] = [round(float(x), 3) for x in b]
        m[np.isnan(v)] = np.nan; sysm[k] = m; coef[k] = cs
    sysm['arkFull'] = A['pr']; sysm['model'] = A['p']; sysm['close'] = line

    def table(use, first):
        have = both & (S >= first) & (S <= C.LAST)
        for k in use:
            have = have & ~np.isnan(sysm[k])
        ae = {k: np.abs(sysm[k] - y) for k in use}; ll = {}
        for k in use:
            e = sysm[k] - y; q = np.full(N, np.nan)
            for s in range(first, C.LAST + 1):
                tr = have & (S != s); sd = float(np.std(e[tr]))
                q[S == s] = [C.phi(t) for t in sysm[k][S == s] / sd]
            q = np.clip(q, 1e-6, 1 - 1e-6); w = (y > 0).astype(float)
            ll[k] = -(w * np.log(q) + (1 - w) * np.log(1 - q))

        def block(m):
            o = {'n': int(m.sum())}
            for k in use:
                o[k] = {'mae': round(float(ae[k][m].mean()), 4), 'll': round(float(ll[k][m].mean()), 5),
                        'win': round(float(((sysm[k][m] > 0) == (y[m] > 0)).mean()), 4)}
                if k != 'ark':
                    o[k]['tMaeVsArk'] = round(T.ct((ae[k] - ae['ark'])[m], day[m]), 2)
                    o[k]['tLlVsArk'] = round(T.ct((ll[k] - ll['ark'])[m], day[m]), 2)
                if k != 'close':
                    gap = sysm[k] - line; res = y - line; a = m & (np.abs(gap) >= EDGE) & (res != 0)
                    hit = np.sign(gap[a]) == np.sign(res[a])
                    o[k]['ats'] = {'n': int(a.sum()), 'pct': round(float(hit.mean()), 4), 'z': round(float((hit.mean() - .5) / math.sqrt(.25 / a.sum())), 2)}
            return o
        mon = np.array([d[5:7] for d in day]); early = (mon == '11') | (mon == '12')
        return {'systems': use, 'all': block(have), 'novDec': block(have & early), 'janOn': block(have & ~early),
                'bySeason': {int(s): block(have & (S == s)) for s in range(first, C.LAST + 1) if (have & (S == s)).sum() > 200}}
    res = {'curve': 'normal quantile of rank / teams ranked', 'edge': EDGE, 'teamsMatched': len(tm),
           'arkStaleDays': round(float(np.mean(stale)), 2),
           'rankAgeDays': {k: round(float(np.nanmean(v[both & (S >= C.SCORE0)])), 2) for k, v in age.items()},
           'coef': {k: v.get(2026) for k, v in coef.items()},
           'from2016': table(['ark', 'kenpom', 'barttorvik', 'espnBpi', 'massey', 'arkEff', 'arkFull', 'model', 'close'], C.SCORE0),
           'from2022': table(['ark', 'kenpom', 'barttorvik', 'evanmiya', 'espnBpi', 'haslametrics', 'massey', 'arkEff', 'arkFull', 'model', 'close'], 2022)}
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R['ranks'] = res
    R = json.loads(json.dumps(R), parse_constant=lambda c: None)      # no bare NaN in a data file (build gate)
    json.dump(R, open(OUT, 'w'), indent=1, allow_nan=False)
    print('matched', len(tm), 'stale', res['arkStaleDays'], res['rankAgeDays'], res['coef'])
    for nm in ('from2016', 'from2022'):
        for bl in ('all', 'novDec', 'janOn'):
            b = res[nm][bl]; print(nm, bl, b['n'])
            for k in res[nm]['systems']:
                print('   %-12s mae %.3f ll %.4f win %.3f' % (k, b[k]['mae'], b[k]['ll'], b[k]['win']), 't', b[k].get('tMaeVsArk'), b[k].get('tLlVsArk'), 'ats', b[k].get('ats'))
        print({s: {k: v[k]['mae'] for k in res[nm]['systems'][:4]} for s, v in res[nm]['bySeason'].items()})


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/mnt/project-files/MMasseyOrdinals.csv')
