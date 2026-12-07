# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family N (prereg.md): positional need in NBA and NHL first-round picks, the NFL need term carried across.

    python3 scripts/research/mocks_dec07/need.py      -> scripts/research/mocks_dec07/need.json

A row is a first-round pick; the choice is the position group taken (NBA G / F / C, NHL F / D / G). Base: the league
rate of each group in the pick's range (1-10, 11-20, 21+) from the other drafts. Term: the share of the team's minutes
at the group that players under 30 played the season before, z by season and group (high = a young, set room). A
team with need should lean away from a set room, so the expected sign is negative.
Needs scripts/.cache/nba_trades (python3 scripts/nba_draft_trades.py fetches) and scripts/.cache/nhl_trades.
"""
import collections, json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'nba_trades_nov26'))
import common as K
import nhl_draft_trades as HT
import parse as PA

OUT = os.path.join(HERE, 'need.json')
YEARS = range(2011, 2027)
NBA_CODE = {'BRK': 'BKN', 'NJN': 'BKN', 'GSW': 'GS', 'NOP': 'NO', 'NOH': 'NO', 'NOK': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH', 'CHO': 'CHA', 'CHA': 'CHA',
            'PHO': 'PHX', 'SEA': 'OKC'}
NHL_SHORT = {'Anaheim': 'ANA', 'Arizona': 'ARI', 'Phoenix': 'ARI', 'Boston': 'BOS', 'Buffalo': 'BUF', 'Calgary': 'CGY', 'Carolina': 'CAR', 'Chicago': 'CHI', 'Colorado': 'COL',
             'Columbus': 'CBJ', 'Dallas': 'DAL', 'Detroit': 'DET', 'Edmonton': 'EDM', 'Florida': 'FLA', 'Los Angeles': 'LAK', 'Minnesota': 'MIN', 'Montreal': 'MTL',
             'Nashville': 'NSH', 'New Jersey': 'NJD', 'NY Islanders': 'NYI', 'NY Rangers': 'NYR', 'Ottawa': 'OTT', 'Philadelphia': 'PHI', 'Pittsburgh': 'PIT',
             'San Jose': 'SJS', 'Seattle': 'SEA', 'St. Louis': 'STL', 'Tampa Bay': 'TBL', 'Toronto': 'TOR', 'Utah': 'UTA', 'Vancouver': 'VAN', 'Vegas': 'VGK',
             'Washington': 'WSH', 'Winnipeg': 'WPG', 'Atlanta': 'WPG'}
NHL_ALT = {'ARI': 'UTA', 'UTA': 'ARI', 'ATL': 'WPG', 'PHX': 'ARI'}


def set_room(path, grp_of, min_key, code=lambda t: t):
    """{(team, group): z of the under-30 minutes share}"""
    try:
        d = json.load(open(path))
    except OSError:
        return {}
    tot = collections.Counter(); yng = collections.Counter()
    for p in d['players']:
        g = grp_of(p)
        t = code(str(p['tm']).split('/')[-1])
        m = p.get(min_key) or 0
        if not g or not m:
            continue
        tot[(t, g)] += m
        if (p.get('age') or 27) < 30:
            yng[(t, g)] += m
    out = {}
    for g in {k[1] for k in tot}:
        ks = [k for k in tot if k[1] == g]
        v = np.array([yng[k] / tot[k] for k in ks]); sd = v.std() or 1
        for k, x in zip(ks, v):
            out[k] = (x - v.mean()) / sd
    return out


def nba_rows():
    G = {'PG': 'G', 'SG': 'G', 'G': 'G', 'SF': 'F', 'PF': 'F', 'F': 'F', 'C': 'C'}
    rows = []
    for y in YEARS:
        try:
            picks = PA.parse(y)
            txt = open(os.path.join(PA.C, f'w{y}.txt'), encoding='utf-8').read()
        except OSError:
            continue
        pos = re.findall(r'\n\|\s*((?:PG|SG|SF|PF|C|G|F)(?:/(?:PG|SG|SF|PF|C|G|F))?)\s*(?=\n)', txt)
        room = set_room(os.path.join(K.ROOT, 'static', 'data', 'nba-xpm', f'{y}.json'), lambda p: G.get(p.get('pos')), 'mp', lambda t: NBA_CODE.get(t, t))
        if len(pos) < len(picks) or not room:
            continue
        for pk, ps in zip(picks, pos):
            t = pk.get('acq') or pk['holder']
            g = G.get(ps.split('/')[0])
            if pk['rd'] != 1 or not g or (t, 'G') not in room:
                continue
            rows.append({'y': y, 'pick': pk['pick'], 'c': 'GFC'.index(g), 'x': [room.get((t, k), 0.0) for k in 'GFC']})
    return rows, 'GFC'


def nhl_rows():
    rows = []
    for y in YEARS:
        txt = open(os.path.join(HT.C, f'w{y}.txt'), encoding='utf-8').read()
        body = re.split(r'\n===\s*Round two\s*===\n', re.split(r'\n===\s*Round one\s*===\n', txt)[1])[0]
        room = set_room(os.path.join(K.ROOT, 'static', 'data', 'nhl-war', f'{y}.json'), lambda p: p.get('grp'), 'toi')
        picks = {p['pick']: p for p in HT.parse(y) if p['round'] == 1}
        for row in re.split(r'\n\|-', body):
            m = re.search(r'\n[!|]\s*(?:scope="row"\s*\|\s*)?(\d+)\s*\n', row + '\n')
            pm = re.search(r'\((?:\[\[[^\]|]*\|)?(C|LW|RW|W|F|D|G)(?:\]\])?\)', row)
            if not m or not pm or int(m.group(1)) not in picks:
                continue
            t = NHL_SHORT.get(picks[int(m.group(1))]['team'])
            if (t, 'F') not in room:
                t = NHL_ALT.get(t, t)
            if (t, 'F') not in room:
                continue
            g = 'D' if pm.group(1) == 'D' else 'G' if pm.group(1) == 'G' else 'F'
            rows.append({'y': y, 'pick': int(m.group(1)), 'c': 'FDG'.index(g), 'x': [room.get((t, k), 0.0) for k in 'FDG']})
    return rows, 'FDG'


def band(p): return 0 if p <= 10 else 1 if p <= 20 else 2


def test(rows, groups):
    ys = sorted({r['y'] for r in rows})
    gains, grp, coefs = [], [], []
    for Y in ys:
        tr = [r for r in rows if r['y'] != Y]; te = [r for r in rows if r['y'] == Y]
        base = np.ones((3, len(groups)))
        for r in tr:
            base[band(r['pick'])][r['c']] += 1
        lb = np.log(base / base.sum(axis=1, keepdims=True))
        # one coefficient on the set-room z, the base rates as an offset: Newton on a scalar
        b = 0.0
        for _ in range(50):
            g = h = 0.0
            for r in tr:
                x = np.array(r['x']); u = lb[band(r['pick'])] + b * x; p = np.exp(u - u.max()); p /= p.sum()
                g += x[r['c']] - p @ x; h += p @ (x * x) - (p @ x) ** 2
            step = g / (h + 1e-3); b += step
            if abs(step) < 1e-9:
                break
        for r in te:
            x = np.array(r['x']); u0 = lb[band(r['pick'])]; u1 = u0 + b * x
            l0 = u0[r['c']] - math.log(np.exp(u0).sum()); l1 = u1[r['c']] - u1.max() - math.log(np.exp(u1 - u1.max()).sum())
            gains.append(l1 - l0); grp.append(Y)
        coefs.append(b)
    r = K.paired(gains, grp); r['coef'] = round(float(np.mean(coefs)), 4)
    r['mix'] = {g: round(sum(1 for x in rows if x['c'] == i) / len(rows), 3) for i, g in enumerate(groups)}
    return r


def main():
    out = {'_readme': 'prereg.md family N: position group taken in round 1 against how set the team\'s room is (under-30 minutes share, z). '
                      'Gain in held-out log-lik a pick over the league rate by pick range, leave one draft out.', 'tests': []}
    for lg, fn in [('nba', nba_rows), ('nhl', nhl_rows)]:
        rows, groups = fn()
        r = test(rows, groups); r.update(league=lg, driver='set room', p=K.pnorm(r['tDraft']))
        out['tests'].append(r)
    K.holm(out['tests'])
    for r in out['tests']:
        r['pass'] = bool(r['holm'] and r['tDraft'] >= 2 and r['won'] > r['of'] / 2 and r['coef'] < 0)
        print(r['league'], 'n', r['n'], 'gain', r['gain'], 't', r['t'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", 'coef', r['coef'], r['mix'], 'PASS' if r['pass'] else 'fail')
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
