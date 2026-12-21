# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Shared pieces for the Dec 7 mock / trade / UDFA tests (prereg.md): the nflverse cache, team codes, the need rebuild
of scripts/draft_replay7.py for any draft, a conditional logit and the leave-one-draft-out score."""
import collections, csv, math, os, re, subprocess
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
C = os.path.join(ROOT, 'scripts', '.cache', 'draft')
NV = 'https://github.com/nflverse/nflverse-data/releases/download/'
SRC = {'trades.csv': 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/trades.csv',
       'games.csv': 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv',
       'draft_picks.csv': NV + 'draft_picks/draft_picks.csv',
       'contracts.parquet': NV + 'contracts/historical_contracts.parquet'}


def get(name):
    os.makedirs(C, exist_ok=True)
    p = os.path.join(C, name)
    if not os.path.exists(p):
        url = SRC.get(name) or NV + 'rosters/' + name
        subprocess.run(['curl', '-sSLf', '-o', p, url], check=True)
    return p


def rows(name):
    return list(csv.DictReader(open(get(name), encoding='utf-8')))


TF = {'OAK': 'LV', 'SD': 'LAC', 'STL': 'LA', 'LAR': 'LA', 'GNB': 'GB', 'KAN': 'KC', 'NWE': 'NE', 'NOR': 'NO', 'SFO': 'SF', 'TAM': 'TB', 'LVR': 'LV',
      'SDG': 'LAC', 'RAM': 'LA', 'RAI': 'LV', 'PHO': 'ARI', 'WSH': 'WAS'}
tf = lambda t: TF.get(t, t)
NICK = {'49ers': 'SF', 'Bears': 'CHI', 'Bengals': 'CIN', 'Bills': 'BUF', 'Broncos': 'DEN', 'Browns': 'CLE', 'Buccaneers': 'TB', 'Cardinals': 'ARI',
        'Chargers': 'LAC', 'Chiefs': 'KC', 'Colts': 'IND', 'Commanders': 'WAS', 'Cowboys': 'DAL', 'Dolphins': 'MIA', 'Eagles': 'PHI', 'Falcons': 'ATL',
        'Giants': 'NYG', 'Jaguars': 'JAX', 'Jets': 'NYJ', 'Lions': 'DET', 'Packers': 'GB', 'Panthers': 'CAR', 'Patriots': 'NE', 'Raiders': 'LV',
        'Rams': 'LA', 'Ravens': 'BAL', 'Saints': 'NO', 'Seahawks': 'SEA', 'Steelers': 'PIT', 'Texans': 'HOU', 'Titans': 'TEN', 'Vikings': 'MIN',
        'Redskins': 'WAS', 'Football Team': 'WAS'}
TEAMS = sorted(set(NICK.values()))
DIVS = ['BUF MIA NE NYJ', 'BAL CIN CLE PIT', 'HOU IND JAX TEN', 'DEN KC LV LAC', 'DAL NYG PHI WAS', 'CHI DET GB MIN', 'ATL CAR NO TB', 'ARI LA SEA SF']
DIV = {t: i for i, ts in enumerate(DIVS) for t in ts.split()}
# team homes (lat, lon), for the local test
HOME = {'ARI': (33.53, -112.26), 'ATL': (33.76, -84.40), 'BAL': (39.28, -76.62), 'BUF': (42.77, -78.79), 'CAR': (35.23, -80.85), 'CHI': (41.86, -87.62),
        'CIN': (39.10, -84.52), 'CLE': (41.51, -81.70), 'DAL': (32.75, -97.09), 'DEN': (39.74, -105.02), 'DET': (42.34, -83.05), 'GB': (44.50, -88.06),
        'HOU': (29.68, -95.41), 'IND': (39.76, -86.16), 'JAX': (30.32, -81.64), 'KC': (39.05, -94.48), 'LV': (36.09, -115.18), 'LAC': (33.95, -118.34),
        'LA': (33.95, -118.34), 'MIA': (25.96, -80.24), 'MIN': (44.97, -93.26), 'NE': (42.09, -71.26), 'NO': (29.95, -90.08), 'NYG': (40.81, -74.07),
        'NYJ': (40.81, -74.07), 'PHI': (39.90, -75.17), 'PIT': (40.45, -80.02), 'SF': (37.40, -121.97), 'SEA': (47.60, -122.33), 'TB': (27.98, -82.50),
        'TEN': (36.17, -86.77), 'WAS': (38.91, -76.86)}


def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3959 * 2 * math.asin(math.sqrt(h))


def norm(n):
    n = re.sub(r'\(.*?\)', '', n or '').lower().replace('.', '').replace("'", '').replace('’', '')
    n = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', n)
    return re.sub(r'[^a-z]', '', n)


# position -> (room, group): rooms as the live needs (OT, G, C apart), groups with the line as one
NG = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'T': 'OT', 'OT': 'OT', 'LT': 'OT', 'RT': 'OT', 'G': 'G', 'OG': 'G', 'LG': 'G', 'RG': 'G',
      'C': 'C', 'OL': 'G', 'DE': 'EDGE', 'OLB': 'EDGE', 'ED': 'EDGE', 'EDGE': 'EDGE', 'DT': 'DL', 'DL': 'DL', 'NT': 'DL', 'IDL': 'DL', 'LB': 'LB', 'ILB': 'LB',
      'MLB': 'LB', 'CB': 'CB', 'DB': 'CB', 'S': 'S', 'SAF': 'S', 'FS': 'S', 'SS': 'S'}
GRP = lambda nk: 'OL' if nk in ('OT', 'G', 'C') else nk
NK = ['QB', 'RB', 'WR', 'TE', 'OT', 'G', 'C', 'EDGE', 'DL', 'LB', 'CB', 'S']
STARTERS = {'QB': 1, 'RB': 1, 'WR': 3, 'TE': 1, 'OT': 2, 'G': 2, 'C': 1, 'EDGE': 2, 'DL': 2, 'LB': 2, 'CB': 3, 'S': 2}
TOP_PAY = {'QB': 55e6, 'RB': 14e6, 'WR': 33e6, 'TE': 18e6, 'OT': 25e6, 'G': 20e6, 'C': 18e6, 'EDGE': 32e6, 'DL': 30e6, 'LB': 20e6, 'CB': 25e6, 'S': 20e6}
CAP26 = 301.2e6
DC = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'T': 'OT', 'OT': 'OT', 'G': 'G', 'OG': 'G', 'C': 'C', 'OL': 'G', 'DE': 'EDGE', 'DT': 'DL',
      'NT': 'DL', 'DL': 'DL', 'MLB': 'LB', 'ILB': 'LB', 'LB': 'LB', 'CB': 'CB', 'DB': 'CB', 'S': 'S', 'FS': 'S', 'SS': 'S', 'SAF': 'S'}
_con = None


def contracts():
    global _con
    if _con is None:
        import pandas as pd
        _con = pd.read_parquet(get('contracts.parquet'))
    return _con


_cby = None


def rooms(Y):
    """each team's rooms as of the season before draft Y: {team: {room: [quality, ...]}} (draft_replay7.rooms)"""
    global _cby
    if _cby is None:
        _cby = collections.defaultdict(list)
        d = contracts()
        for p, ys, n, pct in zip(d.player, d.year_signed, d.years, d.apy_cap_pct):
            if ys == ys and n == n and ys > 0:
                _cby[norm(p)].append((int(ys), int(n), float(pct) if pct == pct else 0.0))
    S = Y - 1
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows(f'roster_{S}.csv'):
        if r['status'] not in ('ACT', 'RES', 'INA'):
            continue
        dcp = r['depth_chart_position'] or r['position']
        g = DC.get(dcp)
        if dcp == 'OLB' or (not g and r['position'] == 'LB'):
            g = 'EDGE' if float(r['weight'] or 0) >= 243 else 'LB'
        if not g:
            continue
        bd = r['birth_date'] or ''
        age = S - int(bd[:4]) + 0.5 if bd[:4].isdigit() else 27
        exp = int(r['years_exp'] or 0)
        dn = int(r['draft_number']) if (r['draft_number'] or '').isdigit() else None
        ry = int(r['rookie_year']) if (r['rookie_year'] or '').isdigit() else None
        rookie = exp <= 3 and ry is not None and S - ry <= 3
        dq = (max(0.15, 1 - 0.13 * math.log(dn)) if dn else 0.05) if rookie else 0
        deals = [d for d in _cby.get(norm(r['full_name']), []) if d[0] <= S < d[0] + d[1]]
        left, pay = None, 0
        if deals:
            d = max(deals)
            left = d[0] + d[1] - 1 - S
            pay = d[2] * CAP26
        q = max(dq, min(1, pay / TOP_PAY[g]))
        if age >= (35 if g == 'QB' else 30): q *= 0.7
        if age >= (38 if g == 'QB' else 32): q *= 0.6
        if left is not None and left <= 0 and exp >= 5: q *= 0.6
        if g == 'QB' and pay >= 0.7 * TOP_PAY['QB'] and (left or 0) >= 2 and age < 35: q = max(q, 0.9)
        if g == 'QB' and rookie and dn and dn <= 32 and S - ry <= 1: q = max(q, 0.85)
        out[tf(r['team'])][g].append(q)
    return out


def need_scores(Y):
    """{(team, room): need 0-1}: 1 - the starters' mean quality, averaged with its rank among the teams (the live score)"""
    R = rooms(Y)
    raw = {}
    for t, rm in R.items():
        for g in NK:
            n = STARTERS[g]
            top = sorted(rm.get(g, []), reverse=True)[:n]
            top += [0.0] * (n - len(top))
            raw[(t, g)] = sum(1 - q for q in top) / n
    out = {}
    for g in NK:
        L = sorted(R, key=lambda t: raw[(t, g)])
        for i, t in enumerate(L):
            out[(t, g)] = min(1.0, (raw[(t, g)] + i / (len(L) - 1)) / 2)
    return out


def fill(score, pick, room):
    """a pick joins the room: his draft capital fills part of the need (mockDraftOnce)"""
    return score * (1 - max(0.15, 1 - 0.13 * math.log(pick)) / STARTERS[room])


# ---- conditional logit ---------------------------------------------------------------------------------------------
def clogit(sets, k, ridge=1e-3, iters=60):
    """sets: [(X (n_alt x k), chosen index)], Newton; returns beta"""
    b = np.zeros(k)
    if k == 0:
        return b
    for _ in range(iters):
        g = -ridge * b
        H = ridge * np.eye(k)
        for X, c in sets:
            u = X @ b
            p = np.exp(u - u.max()); p /= p.sum()
            m = p @ X
            g += X[c] - m
            H += (X * p[:, None]).T @ X - np.outer(m, m)
        step = np.linalg.solve(H, g)
        # halve a step that overshoots (a rare flag can throw Newton off for good); a fit that converged before is unchanged
        obj = lambda v: cll(sets, v).sum() - ridge / 2 * float(v @ v)
        o0, h = obj(b), 0
        while h < 20 and not obj(b + step) >= o0 - 1e-9:
            step = step / 2; h += 1
        b = b + step
        if np.abs(step).max() < 1e-8:
            break
    return b


def cll(sets, b):
    out = []
    for X, c in sets:
        u = X @ b if len(b) else np.zeros(len(X))
        out.append(u[c] - u.max() - math.log(np.exp(u - u.max()).sum()))
    return np.array(out)


def logit(X, y, ridge=1e-3, iters=60):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ b)))
        g = X.T @ (y - p) - ridge * b
        H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b))
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return b


def bll(X, y, b):
    p = np.clip(1 / (1 + np.exp(-(X @ b))), 1e-9, 1 - 1e-9)
    return y * np.log(p) + (1 - y) * np.log(1 - p)


def paired(gains, groups):
    """row gains by draft -> mean gain, row t, draft-clustered t, drafts won"""
    gains = np.asarray(gains, float); groups = np.asarray(groups)
    ys = sorted(set(groups.tolist()))
    per = np.array([gains[groups == y].mean() for y in ys])
    n = len(gains)
    t_row = gains.mean() / (gains.std(ddof=1) / math.sqrt(n)) if gains.std() > 0 else 0.0
    # cluster-robust: sum of gains by draft
    s = np.array([gains[groups == y].sum() for y in ys])
    se = math.sqrt(len(ys) / (len(ys) - 1) * ((s - s.mean() * 0) ** 2).sum() - 0) / n if len(ys) > 1 else float('nan')
    # the line above is the sandwich for a mean with zero-centred scores; centre on the estimate instead
    e = np.array([(gains[groups == y] - gains.mean()).sum() for y in ys])
    se = math.sqrt(len(ys) / (len(ys) - 1) * (e ** 2).sum()) / n
    return {'gain': round(float(gains.mean()), 5), 't': round(float(t_row), 2), 'tDraft': round(float(gains.mean() / se), 2) if se > 0 else None,
            'won': int((per > 0).sum()), 'of': len(ys), 'n': n, 'perDraft': {str(y): round(float(v), 5) for y, v in zip(ys, per)}}


def holm(tests, key='p'):
    """adds pAdj / holm (alpha .05) in place over a list of dicts with a one-sided p"""
    order = sorted(range(len(tests)), key=lambda i: tests[i][key])
    m, run = len(tests), 0.0
    for j, i in enumerate(order):
        run = max(run, min(1.0, (m - j) * tests[i][key]))
        tests[i]['pAdj'] = round(run, 5)
        tests[i]['holm'] = run < 0.05
    return tests


def pnorm(t):
    return 0.5 * math.erfc(t / math.sqrt(2))
