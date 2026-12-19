# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family T (prereg.md): NFL draft-day trade-ups 2010-26, who moves up and which picks are moved up to.

    python3 scripts/research/mocks_dec07/trades.py      -> scripts/research/mocks_dec07/trades.json
    python3 scripts/research/mocks_dec07/trades.py --pre  -> trades_pre.json: the same tests with the trade-ups made from
        January 1 to the draft added (Dec 18 2026, scripts/nfl_trade_ups.py); such a deal is set among the holders of January 1
"""
import collections, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
sys.path.insert(0, os.path.join(K.ROOT, 'scripts')) if hasattr(K, 'ROOT') else sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')))
import nfl_trade_ups as TU
PRE = '--pre' in sys.argv

Y0, Y1 = 2010, 2026
WINDOW = [20, 20, 25, 30, 30, 35, 35]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trades_pre.json' if PRE else 'trades.json')
PREM = ('QB', 'OT', 'EDGE', 'WR', 'CB')


def load():
    R, DP = K.rows('trades.csv'), K.rows('draft_picks.csv')
    final = {}; pos = {}; rnd = {}
    for r in DP:
        y, p = int(r['season']), int(r['pick'])
        final[(y, p)] = K.tf(r['team']); pos[(y, p)] = K.NG.get(r['position']); rnd[(y, p)] = int(r['round'])
    n = collections.Counter((r['season'], r['trade_date']) for r in R
                            if r['pick_season'] == r['season'] and r['pick_number'] and r['trade_date'][5:7] in ('04', '05'))
    days = {s: set(sorted([d for (y, d) in n if y == str(s)], key=lambda d: -n[(str(s), d)])[:3]) for s in range(Y0 - 3, Y1 + 1)}
    deals = collections.defaultdict(list)
    for r in R:
        s = int(r['season'])
        if s in days and r['trade_date'] in days[s]:
            deals[r['trade_id']].append(r)
    # holders before draft day: undo the draft-day deals
    pre = dict(final)
    moved = collections.defaultdict(list)
    for rs in deals.values():
        s = int(rs[0]['season'])
        for r in rs:
            if r['pick_season'] == str(s) and r['pick_number']:
                moved[(s, int(r['pick_number']))].append((r['trade_date'], K.tf(r['gave']), K.tf(r['received'])))
    for k, L in moved.items():
        rec = {x[2] for x in L}
        first = [x[1] for x in sorted(L) if x[1] not in rec]
        pre[k] = first[0] if first else sorted(L)[0][1]
    ups = []
    for rs in deals.values():
        s = int(rs[0]['season'])
        if len({r['gave'] for r in rs} | {r['received'] for r in rs}) != 2:
            continue
        cur = [(int(r['pick_number']), K.tf(r['received']), K.tf(r['gave'])) for r in rs if r['pick_season'] == str(s) and r['pick_number']]
        if not cur:
            continue
        b, U, D = min(cur)
        sent = [p for p, rec, g in cur if g == U]
        if not sent or (s, b) not in rnd:
            continue
        ups.append({'y': s, 'b': b, 'U': U, 'D': D, 'a': min(sent), 'rd': rnd[(s, b)]})
    if PRE:
        # holders on January 1: undo every deal of the offseason; the earlier trade-ups are set among them
        jan = dict(final); mv = collections.defaultdict(list)
        for r in R:
            s = int(r['season'])
            if s in days and days[s] and r['pick_season'] == str(s) and r['pick_number'] and f'{s}-01-01' <= r['trade_date'] <= max(days[s]):
                mv[(s, int(r['pick_number']))].append((r['trade_date'], K.tf(r['gave']), K.tf(r['received'])))
        for k, L in mv.items():
            jan[k] = sorted(L)[0][1]
        for u in TU.ups(R, Y0 - 3, Y1, team=K.tf):
            if u['when'] == 'pre' and (u['s'], u['pick']) in rnd:
                ups.append({'y': u['s'], 'b': u['pick'], 'U': u['up'], 'D': u['down'], 'a': u['a'], 'rd': rnd[(u['s'], u['pick'])], 'jan': jan})
    return ups, pre, pos, rnd


def coach_new():
    first = {}
    for r in K.rows('games.csv'):
        if r['game_type'] == 'REG':
            s = int(r['season'])
            for side in ('home', 'away'):
                k = (s, K.tf(r[side + '_team']))
                if (k not in first or int(r['week']) < first[k][0]) and r[side + '_coach']:
                    first[k] = (int(r['week']), r[side + '_coach'])
    return lambda y, t: 1.0 if (y, t) in first and (y - 1, t) in first and first[(y, t)][1] != first[(y - 1, t)][1] else 0.0


WHO = ['lngap', 'div', 'npk', 'extra', 'habup', 'coachnew']
WHERE = ['qb', 'prem', 'day', 'endr1']


def who_sets(ups, pre, rnd):
    cn = coach_new()
    held = collections.defaultdict(list)
    for (y, p), t in pre.items():
        held[(y, t)].append(p)
    upc = collections.Counter((u['y'], u['U']) for u in ups)
    sets, skipped = [], 0
    for u in ups:
        y, b = u['y'], u['b']
        if not (Y0 <= y <= Y1):
            continue
        W = WINDOW[min(u['rd'], 7) - 1]
        cand = {}
        for p in range(b + 1, b + W + 1):
            t = u.get('jan', pre).get((y, p))
            if t and t != u['D'] and t not in cand:
                cand[t] = p
        # the team that moved up, at the pick it sent
        if u['U'] not in cand or not (b < u['a'] <= b + W):
            skipped += 1
            continue
        cand[u['U']] = u['a']
        T = sorted(cand)
        X = np.zeros((len(T), len(WHO)))
        for i, t in enumerate(T):
            ps = held[(y, t)]
            byr = collections.Counter(rnd.get((y, p), 8) for p in ps)
            extra = sum(max(0, byr[r] - 1) for r in (u['rd'], u['rd'] + 1, u['rd'] + 2))
            X[i] = [math.log(cand[t] - b), 1.0 if K.DIV.get(t) == K.DIV.get(u['D']) else 0.0, math.log(max(1, len(ps))), extra,
                    upc[(y - 1, t)] + upc[(y - 2, t)] + upc[(y - 3, t)], cn(y, t)]
        sets.append({'y': y, 'X': X, 'c': T.index(u['U']), 'rd': u['rd']})
    return sets, skipped


def lodo_who(sets, cols, base=('lngap', 'div')):
    ys = sorted({s['y'] for s in sets})
    gains, groups, coefs = [], [], []
    bi = [WHO.index(c) for c in base]; ci = bi + [WHO.index(c) for c in cols]
    for Y in ys:
        tr = [s for s in sets if s['y'] != Y]; te = [s for s in sets if s['y'] == Y]
        b1 = K.clogit([(s['X'][:, ci], s['c']) for s in tr], len(ci)); b0 = K.clogit([(s['X'][:, bi], s['c']) for s in tr], len(bi))
        gains += list(K.cll([(s['X'][:, ci], s['c']) for s in te], b1) - K.cll([(s['X'][:, bi], s['c']) for s in te], b0)); groups += [Y] * len(te)
        coefs.append(b1)
    r = K.paired(gains, groups); r['coef'] = [round(float(v), 4) for v in np.mean(coefs, axis=0)]
    return r


def where_rows(ups, pos, rnd):
    hit = {(u['y'], u['b']) for u in ups}
    first = collections.defaultdict(lambda: 999)
    for (y, p), r in rnd.items():
        first[(y, r)] = min(first[(y, r)], p)
    rows = []
    for (y, p), r in rnd.items():
        if not (Y0 <= y <= Y1) or p == 1:
            pass
        if not (Y0 <= y <= Y1):
            continue
        k = p - first[(y, r)] + 1
        g = pos.get((y, p))
        base = [1.0] + [1.0 if r == j else 0.0 for j in range(2, 8)] + [math.log(k)]
        rows.append({'y': y, 'yv': 1.0 if (y, p) in hit else 0.0, 'base': base,
                     'qb': 1.0 if g == 'QB' and r <= 2 else 0.0, 'prem': 1.0 if g in PREM and r <= 2 else 0.0,
                     'day': 1.0 if r in (2, 4) and k <= 4 else 0.0, 'endr1': 1.0 if r == 1 and 27 <= p <= 32 else 0.0, 'rd': r})
    return rows


def lodo_where(rows, cols):
    ys = sorted({r['y'] for r in rows})
    gains, groups, coefs = [], [], []
    for Y in ys:
        tr = [r for r in rows if r['y'] != Y]; te = [r for r in rows if r['y'] == Y]
        mk = lambda L, cs: np.array([r['base'] + [r[c] for c in cs] for r in L])
        y_tr = np.array([r['yv'] for r in tr]); y_te = np.array([r['yv'] for r in te])
        b1 = K.logit(mk(tr, cols), y_tr); b0 = K.logit(mk(tr, []), y_tr)
        gains += list(K.bll(mk(te, cols), y_te, b1) - K.bll(mk(te, []), y_te, b0)); groups += [Y] * len(te)
        coefs.append(b1[-len(cols):])
    r = K.paired(gains, groups); r['coef'] = [round(float(v), 4) for v in np.mean(coefs, axis=0)]
    return r


def main():
    ups, pre, pos, rnd = load()
    sets, skipped = who_sets(ups, pre, rnd)
    rows = where_rows(ups, pos, rnd)
    out = {'_readme': 'prereg.md family T: NFL draft-day trade-ups 2010-26. who = conditional logit over the teams in the window (base ln gap + division); '
                      'where = logit over every pick (base round + ln pick in round). Gains in held-out log-lik a row, leave one draft out.',
           'ups': len([u for u in ups if Y0 <= u['y'] <= Y1]), 'whoSets': len(sets), 'whoSkipped': skipped, 'picks': len(rows), 'tests': []}
    b = lodo_who(sets, [], base=()); print('who base vs uniform: skipped', skipped, 'sets', len(sets))
    r = lodo_who(sets, ['lngap', 'div'], base=()); out['whoBase'] = r; print('base lngap+div', r['gain'], r['tDraft'], r['coef'])
    for f in ['npk', 'extra', 'habup', 'coachnew']:
        r = lodo_who(sets, [f]); r.update(driver=f, kind='who', p=K.pnorm(r['tDraft'])); out['tests'].append(r)
    for f in WHERE:
        r = lodo_where(rows, [f]); r.update(driver=f, kind='where', p=K.pnorm(r['tDraft'])); out['tests'].append(r)
    K.holm(out['tests'])
    for r in out['tests']:
        r['pass'] = bool(r['holm'] and r['tDraft'] >= 2 and r['won'] > r['of'] / 2)
        print(r['kind'], r['driver'], r['gain'], 't', r['t'], 'tDraft', r['tDraft'], f"{r['won']}/{r['of']}", 'coef', r['coef'], 'PASS' if r['pass'] else 'fail')
    # shares the mock is sized against: rounds 1-2 trade-up destinations by what was taken there, and by where they sit
    R12 = [r for r in rows if r['rd'] <= 2]
    sh = lambda L, k: round(sum(r[k] for r in L) / max(1, len(L)), 4)
    hit = [r for r in R12 if r['yv']]
    out['shares'] = {'r12': {'picks': len(R12), 'tradeUps': len(hit), 'qbAll': sh(R12, 'qb'), 'qbUps': sh(hit, 'qb'), 'premAll': sh(R12, 'prem'), 'premUps': sh(hit, 'prem')},
                     'rate': {'qb': sh([r for r in R12 if r['qb']], 'yv'), 'notQb': sh([r for r in R12 if not r['qb']], 'yv'),
                              'day': sh([r for r in rows if r['day']], 'yv'), 'r2r4rest': sh([r for r in rows if r['rd'] in (2, 4) and not r['day']], 'yv'),
                              'endr1': sh([r for r in rows if r['endr1']], 'yv'), 'r1rest': sh([r for r in rows if r['rd'] == 1 and not r['endr1']], 'yv')}}
    print(out['shares'])
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
