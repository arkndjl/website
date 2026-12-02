# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The weight on the ARK season sim against the futures market, by sport and market, and the venue consensus against
Polymarket alone (prereg.md first).

    python3 kalshi_hist.py                  # Kalshi's daily history of the finished seasons (cached)
    python3 blend.py rows nfl|nba|nhl|cfb   # one sport's rows into rows_<sport>.json (walk-forward sims; minutes)
    python3 blend.py fit                    # rows -> data/futures_blend.json

A row: {sp, mk, S, cp, day, t, a: the sim's chance, pm: Polymarket's price, k: Kalshi's, y}. Finished seasons only."""
import collections, datetime as dt, json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'sweep_nov19', 'markets'))
sys.path.insert(0, HERE)
import kalshi_hist as KH
import poly_hist as PH

OUT = os.path.join(ROOT, 'data', 'futures_blend.json')
SLOTS = {('nfl', 'playoff'): 14, ('nba', 'playoff'): 16, ('nhl', 'playoff'): 16, ('nhl', 'title'): 1, ('cfb', 'cfp'): 12}
CL = lambda v: min(max(v, 1e-3), 1 - 1e-3)      # noqa: E731


def save(sp, rows):
    json.dump(rows, open(os.path.join(HERE, f'rows_{sp}.json'), 'w'), separators=(',', ':'))
    by = collections.Counter((r['mk'], r['S'], r['cp'], r['pm'] is not None, r['k'] is not None) for r in rows)
    for k in sorted(by): print(sp, k, by[k])


def usable(px, slots):
    """the S1 rule: the Yes prices sum to within 25% of the slots"""
    return bool(px) and abs(sum(px.values()) - slots) <= .25 * slots


def rows_nfl():
    import nfl_season_backtest as B, nfl_games as N
    import s1_nfl_odds_vs_market as S1
    F = json.load(open(N.FIT))
    G, box, qbs = N.load(2025)
    N.index_qbs(qbs, G); N.load_qb_teams(2025)
    inj = N.injury_history(G, range(N.INJ_FIRST, 2026))
    data, snaps = B.walk(G, box, qbs, F['params'], inj, B.WEEKS)
    Bc = B.coefs(data)[0]
    KD = KH.load()
    kfix = {'LAR': 'LA', 'JAC': 'JAX', 'WSH': 'WAS'}
    out = []
    for s in (2024, 2025):
        ev = PH.load('nfl', 'playoffs', s)
        kev = KD.get(f'KXNFLPLAYOFF-{s - 1999}') or {}
        sg, res_all = N.season_results(G, s)
        sched = [(g['home_team'], g['away_team']) for g in sg]
        lg = N.League(sched, 3)
        field, _ = lg.seeds(res_all, random.Random(1))
        made = {t for c in field.values() for t in c}
        b = dict(Bc[s]); b['sd'] = F['sd']
        rest = lambda x: max(-7, min(7, N.num(x, 7) - 7))      # noqa: E731
        for wk in B.WEEKS:
            snap = snaps[(s, wk)]
            R = {t: sum(b.get(f, 0.0) * v[f] for f in ('elo', 'epa', 'qb', 'mkt')) for t, v in snap.items()}
            res0 = [r if int(g['week']) < wk else None for g, r in zip(sg, res_all)]
            mus = {k: R[N.team(g['home_team'])] - R[N.team(g['away_team'])] + (b['home'] if g['location'] != 'Neutral' else 0)
                   + b['rest'] * (rest(g['home_rest']) - rest(g['away_rest'])) for k, g in enumerate(sg) if res0[k] is None}
            left = sum(1 for r in res0 if r is None) / len(sg)
            rsd = B.snap_sd(5 * math.sqrt(left))
            B.SDS = [rsd]
            _, _, o = B.sim_checkpoint((s, wk, R, b, sched, res0, mus, 'full'))
            po = o[rsd][0]
            day = min(g['gameday'] for g in sg if int(g['week']) == wk)
            px = PH.asof(ev, day) if ev else {}
            pm = {S1.abbr(k): v for k, v in px.items() if S1.abbr(k)}
            if not usable(pm, 14): pm = {}
            kx = {kfix.get(c, c): v for c, v in KH.asof(kev, day).items()} if kev else {}
            if not usable(kx, 14): kx = {}
            for i, t in enumerate(lg.T):
                tt = N.team(t)
                out.append({'sp': 'nfl', 'mk': 'playoff', 'S': s, 'cp': wk, 'day': day, 't': tt, 'a': float(po[i]),
                            'pm': pm.get(t, pm.get(tt)), 'k': kx.get(t, kx.get(tt)), 'y': int(t in made)})
            print('nfl', s, wk, day, len(pm), len(kx), flush=True)
    save('nfl', out)


def rows_nba():
    import futures_backtest as FB, futures_hist as FH, nba_games as N
    pre = FB.nba_preseason()
    conf = {t['t']: t['cname'] for t in json.load(open(os.path.join(ROOT, 'data', 'nba_games.json')))['power']}
    games, _ = N.load_hist()
    KD = KH.load()
    kfix = {'GSW': 'GS', 'NYK': 'NY', 'SAS': 'SA', 'NOP': 'NO', 'UTA': 'UTAH', 'WAS': 'WSH', 'PHO': 'PHX', 'BRK': 'BKN'}
    out = []
    for s in (2025, 2026):
        ev = PH.load('nba', 'playoffs', s)
        made = {FH.NBA.get(m['name']) for m in ev['markets'] if m['won']}
        teams = sorted(pre[s])
        W = np.array([pre[s][t]['W'] for t in teams]).T                     # sims x teams
        W = W + np.random.default_rng(s).random(W.shape) * 1e-3              # ties broken at random
        p = np.zeros(len(teams))
        for c in ('East', 'West'):
            ix = [i for i, t in enumerate(teams) if conf[t] == c]
            rk = np.argsort(-W[:, ix], axis=1)[:, :8]
            for j in range(8):
                np.add.at(p, np.array(ix)[rk[:, j]], 1)
        p /= W.shape[0]
        day = min(g['tip'][:10] for g in games if g['S'] == s and g['t'] == 2)
        px = PH.asof(ev, day)
        pm = {FH.NBA.get(k): v for k, v in px.items() if FH.NBA.get(k)}
        if not usable(pm, 16): pm = {}
        kev = KD.get(f'KXNBAPLAYOFF-{s - 2000}') or {}
        kx = {kfix.get(c, c): v for c, v in KH.asof(kev, day).items()}
        if not usable(kx, 16): kx = {}
        for i, t in enumerate(teams):
            out.append({'sp': 'nba', 'mk': 'playoff', 'S': s, 'cp': 0, 'day': day, 't': t, 'a': float(p[i]),
                        'pm': pm.get(t), 'k': kx.get(t), 'y': int(t in made)})
        print('nba', s, day, len(pm), len(kx), 'made', len(made), flush=True)
    save('nba', out)


def rows_nhl():
    import nhl_sim_backtest as B, nhl_games as G
    import s1_nhl_odds_vs_market as S1
    fit = json.load(open(G.FIT))
    P, feats, otc = fit['params'], fit['feats'], fit['ot']
    hist, rows, snaps = B.snapshots(P)
    coefs = B.bases(snaps, rows, feats)
    B.OTW.update(B.ot_fits(rows, coefs))
    chosen = json.load(open(B.OUT))['chosen']
    KD = KH.load()
    kfix = {'TB': 'TBL', 'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS', 'WAS': 'WSH', 'MON': 'MTL', 'CLB': 'CBJ', 'NAS': 'NSH', 'WIN': 'WPG',
            'VEG': 'VGK', 'CAL': 'CGY', 'UTAH': 'UTA', 'FLO': 'FLA'}
    out = []
    for sn in snaps:
        S = sn['S']
        if S not in (2025, 2026): continue
        a, sd = chosen[str(S)]
        c = coefs[S]
        base = {t: sum(c[k] * v for k, v in sn['comp'][t].items() if k in c) for t in sn['comp']}
        reg = [g for g in hist if g['S'] == S and not g['po']]
        left_games = [g for g in reg if g['day'] >= sn['day']]
        left = len(left_games) / len(reg)
        teams, pmk, pd_, pc, xp = B.sim(S, base, sn['pts'], left_games, c.get('home', 0.13), otc, a, sd, left,
                                        np.random.default_rng(1000 * S + sn['k']))
        pts, made, divw, cup = B.outcomes(hist, S)
        for kind, mk, pmod, yes, n in (('playoffs', 'playoff', pmk, made, 16), ('title', 'title', pc, {cup}, 1)):
            ev = PH.load('nhl', kind, S)
            px = PH.asof(ev, sn['day']) if ev else {}
            pm = {S1.abbr(k): v for k, v in px.items() if S1.abbr(k)}
            if len(pm) < 16 or not usable(pm, n): pm = {}
            kev = KD.get(f'KXNHL-{S - 2000}') if kind == 'title' else None
            kx = {kfix.get(c_, c_): v for c_, v in KH.asof(kev, sn['day']).items()} if kev else {}
            if len(kx) < 16 or not usable(kx, n): kx = {}
            if kind == 'title':
                for d in (pm, kx):
                    z = sum(d.values())
                    for t in d: d[t] /= z
            for t, p in zip(teams, pmod):
                out.append({'sp': 'nhl', 'mk': mk, 'S': S, 'cp': sn['k'], 'day': sn['day'], 't': t, 'a': float(p),
                            'pm': pm.get(t), 'k': kx.get(t), 'y': int(t in yes)})
            print('nhl', S, sn['k'], sn['day'], kind, len(pm), len(kx), sorted(set(kx) - set(teams)), flush=True)
    save('nhl', out)


def rows_cfb():
    import cfb_cfp as C, names as NM
    hist, polls, wf = C.load()
    games = {int(S): g for S, g in hist['games'].items()}
    by_id = {str(g['id']): g for S in games for g in games[S]}
    wfr = C.wf_rows(wf, by_id)
    info = {S: C.season_info(games[S], S) for S in games}
    fit = json.load(open(C.OUT))
    cols = [C.FEATS_ALL.index(f) for f in fit['feats']]; beta = np.array(fit['betaTune'])
    KD = KH.load()
    out = []
    for S in (2024, 2025):
        rs = sorted([r for r in polls['releases'] if r['poll'] == 'cfp' and r['S'] == S], key=lambda r: r['date'])
        fr = C.release_rows(S, rs[-1], info[S], wfr, True)
        name = {}
        for g in games[S]:
            name[str(g['homeId'])] = g.get('homeTeam'); name[str(g['awayId'])] = g.get('awayTeam')
        ev = PH.load('cfb', 'playoff', S)
        mkey = {NM.team_key(m['name']): m['name'] for m in ev['markets']} if ev else {}
        kev = KD.get(f'KXNCAAFPLAYOFF-{S - 2000}') or {}
        kkey = {NM.team_key(m['name'] or ''): c for c, m in kev.items()}
        af = C.actual_field(fr)
        rng = np.random.default_rng(7)
        for wk in (6, 9, 12):
            D = C.sim_draws(S, wk, fr, info, wfr, rng)
            teams, T, N, champ, feats = D['teams'], D['T'], D['N'], D['champ'], D['feats']
            snew = sum(beta[k] * feats[C.FEATS_ALL[c]] for k, c in enumerate(cols))
            pn = np.zeros(T); gum = rng.gumbel(size=(N, T))
            for n in range(N): pn[C.pick12(np.argsort(-(snew[n] + gum[n])), champ[n].astype(bool))] += 1
            pn /= N
            last = max(str(g['startDate'])[:10] for g in games[S] if g['seasonType'] == 'regular' and g['week'] <= wk)
            day = (dt.date.fromisoformat(last) + dt.timedelta(days=2)).isoformat()
            px = PH.asof(ev, day) if ev else {}
            if not usable(px, 12): px = {}
            kx = KH.asof(kev, day) if kev else {}
            if not usable(kx, 12): kx = {}
            for i, t in enumerate(teams):
                tk = NM.team_key(name.get(t) or '')
                q = px.get(mkey.get(tk)); k = kx.get(kkey.get(tk))
                if q is None and k is None and pn[i] < 0.001: continue          # a team nobody lists and the sim rules out
                out.append({'sp': 'cfb', 'mk': 'cfp', 'S': S, 'cp': wk, 'day': day, 't': name.get(t) or t, 'a': float(pn[i]),
                            'pm': q, 'k': k, 'y': int(i in af)})
            print('cfb', S, wk, day, len(px), len(kx), flush=True)
    save('cfb', out)


# ---------------------------------------------------------------- fit

def ll(p, y):
    return -math.log(CL(p) if y else 1 - CL(p))


def lg(p):
    p = CL(p)
    return math.log(p / (1 - p))


def blend(a, m, w):
    return 1 / (1 + math.exp(-(w * lg(a) + (1 - w) * lg(m))))


def best_w(rows, key):
    grid = [i / 100 for i in range(101)]
    return min(grid, key=lambda w: sum(ll(blend(r['a'], r[key], w), r['y']) for r in rows))


def paired(d, cl):
    """mean and t of paired differences, clustered"""
    by = collections.defaultdict(float)
    m = sum(d) / len(d)
    for x, c in zip(d, cl): by[c] += x - m
    G = len(by)
    v = sum(s * s for s in by.values()) * G / (G - 1) / len(d) ** 2 if G > 1 else 0
    return m, (m / math.sqrt(v) if v > 0 else None)


def cons(r):
    if r['pm'] is None or r['k'] is None: return None
    return 1 / (1 + math.exp(-(lg(r['pm']) + lg(r['k'])) / 2))


def fit():
    rows = []
    for sp in ('nfl', 'nba', 'nhl', 'cfb'):
        fn = os.path.join(HERE, f'rows_{sp}.json')
        if os.path.exists(fn): rows += json.load(open(fn))
    for r in rows: r['c'] = cons(r)
    out = {'asof': dt.date.today().isoformat(), 'form': 'p = sigmoid(w x logit(ARK) + (1 - w) x logit(market))', 'markets': {}, 'consensus': {}}
    for (sp, mk) in sorted({(r['sp'], r['mk']) for r in rows}):
        res = {}
        for key, label in (('pm', 'polymarket'), ('k', 'kalshi'), ('c', 'consensus')):
            R = [r for r in rows if r['sp'] == sp and r['mk'] == mk and r[key] is not None]
            if not R: continue
            seasons = sorted({r['S'] for r in R})
            o = {'n': len(R), 'teams': len({(r['S'], r['t']) for r in R}), 'seasons': seasons, 'checkpoints': len({(r['S'], r['cp']) for r in R}),
                 'wAll': best_w(R, key), 'llSim': round(sum(ll(r['a'], r['y']) for r in R) / len(R), 4),
                 'llMarket': round(sum(ll(r[key], r['y']) for r in R) / len(R), 4)}
            o['llBlendAll'] = round(sum(ll(blend(r['a'], r[key], o['wAll']), r['y']) for r in R) / len(R), 4)
            if len(seasons) >= 2:
                tune = [r for r in R if r['S'] < seasons[-1]]; held = [r for r in R if r['S'] == seasons[-1]]
                w = best_w(tune, key)
                d = [ll(blend(r['a'], r[key], w), r['y']) - ll(r[key], r['y']) for r in held]
                m, t = paired(d, [r['t'] for r in held])
                o.update({'wTune': w, 'tune': seasons[:-1], 'held': seasons[-1], 'heldN': len(held),
                          'heldLlMarket': round(sum(ll(r[key], r['y']) for r in held) / len(held), 4),
                          'heldLlBlend': round(sum(ll(blend(r['a'], r[key], w), r['y']) for r in held) / len(held), 4),
                          'heldT': round(t, 2) if t is not None else None,
                          'status': 'tested' if t is not None and t <= -2 else 'not proven'})
            else:
                o['status'] = 'one season'
            res[label] = o
        out['markets'][f'{sp}_{mk}'] = res
    # consensus against Polymarket alone, rows with both venues
    both = [r for r in rows if r['c'] is not None]
    allc = []
    for sp in sorted({r['sp'] for r in both}) + ['all']:
        R = [r for r in both if sp == 'all' or r['sp'] == sp]
        d = [ll(r['c'], r['y']) - ll(r['pm'], r['y']) for r in R]
        dk = [ll(r['k'], r['y']) - ll(r['pm'], r['y']) for r in R]
        cl = [(r['sp'], r['S'], r['t']) for r in R]
        m, t = paired(d, cl); mk_, tk = paired(dk, cl)
        out['consensus'][sp] = {'n': len(R), 'teams': len(set(cl)), 'llPolymarket': round(sum(ll(r['pm'], r['y']) for r in R) / len(R), 4),
                                'llKalshi': round(sum(ll(r['k'], r['y']) for r in R) / len(R), 4),
                                'llConsensus': round(sum(ll(r['c'], r['y']) for r in R) / len(R), 4),
                                't': round(t, 2) if t is not None else None, 'tKalshi': round(tk, 2) if tk is not None else None}
    c = out['consensus'].get('all') or {}
    worse = [sp for sp, v in out['consensus'].items() if sp != 'all' and v['t'] is not None and v['t'] >= 2]
    out['consensus']['verdict'] = 'tested' if c.get('t') is not None and c['t'] <= -2 and not worse else 'not proven'
    json.dump(out, open(OUT, 'w'), indent=1)
    for k, v in out['markets'].items():
        for lab, o in v.items():
            print(k, lab, {x: o[x] for x in ('n', 'teams', 'seasons', 'wAll', 'wTune', 'llSim', 'llMarket', 'llBlendAll', 'heldLlMarket', 'heldLlBlend', 'heldT', 'status') if x in o})
    print(json.dumps(out['consensus']))


if __name__ == '__main__':
    if sys.argv[1] == 'rows':
        {'nfl': rows_nfl, 'nba': rows_nba, 'nhl': rows_nhl, 'cfb': rows_cfb}[sys.argv[2]]()
    else:
        fit()
