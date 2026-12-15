#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""FotMob xG in the big five while Understat is down (prereg.md first).

    python3 scripts/soccer_data.py fmx-b5 2021 2026                # FotMob big-five match pages into the cache
    python3 scripts/research/soccer_fmb5_dec15/test.py          # -> data/soccer_fmb5_research.json
"""
import datetime as dt
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import soccer_data as D  # noqa: E402
import soccer_games as G  # noqa: E402

OUT = os.path.join(ROOT, 'data', 'soccer_fmb5_research.json')
FIRST, TUNE_S, HOLD = 2021, (2021, 2022), (2023, 2024, 2025, 2026)
B5 = set(D.BIG5)


def switch(S):
    return f'{S - 1}-11-01'


def attach_fm(rows):
    """FotMob team xG on the frozen big-five rows as fh / fa (Understat's stays in hx / ax, copied to uh / ua)"""
    names = D.load(G.NAMES)
    by = defaultdict(list)
    for r in rows:
        r['uh'], r['ua'] = r.get('hx'), r.get('ax')
        if r['lg'] in B5 and r.get('hs') is not None and D.season_of(r['day'], r['lg']) >= FIRST:
            r['hn'], r['an'] = (names.get(r['h']) or ['?'])[0], (names.get(r['a']) or ['?'])[0]
            by[(r['lg'], D.season_of(r['day'], r['lg']))].append(r)
    cover = {}
    for (lg, S), es in sorted(by.items()):
        fx = D.fm_xg(lg, S)
        j, _ = G.join_side(es, fx, 'day', lambda o: (o['hs'], o['as']), ('hn', 'an'))
        em = {e['id']: e for e in es}
        for mid, o in j.items():
            em[mid]['fh'], em[mid]['fa'] = o['hx'], o['ax']
        cover[f'{lg} {S}'] = [len(j), len(es)]
        for e in es:
            e.pop('hn', None); e.pop('an', None)
    return cover


def corr(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x); syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return sxy / math.sqrt(sxx * syy), mx, my, math.sqrt(sxx / n), math.sqrt(syy / n), sxy / sxx


def overlap(rows):
    out = {}
    both = [r for r in rows if r['lg'] in B5 and r.get('fh') is not None and r.get('uh') is not None]
    for lg in sorted(B5) + ['all']:
        rs = [r for r in both if lg in ('all', r['lg'])]
        u = [r['uh'] for r in rs] + [r['ua'] for r in rs]
        f = [r['fh'] for r in rs] + [r['fa'] for r in rs]
        c, mu, mf, su, sf, b = corr(u, f)
        # team-season xG for and against a match
        ts = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0])
        for r in rs:
            S = D.season_of(r['day'], r['lg'])
            for t, uf, ua, ff, fa in ((r['h'], r['uh'], r['ua'], r['fh'], r['fa']), (r['a'], r['ua'], r['uh'], r['fa'], r['fh'])):
                o = ts[(t, S)]
                o[0] += uf; o[1] += ua; o[2] += ff; o[3] += fa; o[4] += 1
        ts = [o for o in ts.values() if o[4] >= 10]
        cf = corr([o[0] / o[4] for o in ts], [o[2] / o[4] for o in ts])[0]
        ca = corr([o[1] / o[4] for o in ts], [o[3] / o[4] for o in ts])[0]
        out[lg] = {'n': len(rs), 'r': round(c, 3), 'meanU': round(mu, 3), 'meanF': round(mf, 3), 'sdU': round(su, 3),
                   'sdF': round(sf, 3), 'slope': round(b, 3), 'mad': round(sum(abs(a - b_) for a, b_ in zip(u, f)) / len(u), 3),
                   'seasonFor': round(cf, 3), 'seasonAgainst': round(ca, 3), 'teamSeasons': len(ts)}
    return out


def scale(rows):
    """FotMob -> Understat ratio of means by league on the tune seasons"""
    s = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r['lg'] in B5 and r.get('fh') is not None and r.get('uh') is not None and TUNE_S[0] <= D.season_of(r['day'], r['lg']) <= TUNE_S[1]:
            s[r['lg']][0] += r['uh'] + r['ua']; s[r['lg']][1] += r['fh'] + r['fa']
    return {lg: round(a / b, 4) for lg, (a, b) in s.items()}


def set_arm(rows, arm, S, k=None):
    """hx / ax for one arm (held season S: from the switch on; arm 'Fr': FotMob from 2020-21 on everywhere)"""
    sw = switch(S) if S else None
    for r in rows:
        if r['lg'] not in B5:
            continue
        r['hx'], r['ax'] = r['uh'], r['ua']
        Sr = D.season_of(r['day'], r['lg'])
        if arm == 'Fr' and Sr >= FIRST:
            r['hx'], r['ax'] = r.get('fh'), r.get('fa')
        if S is None or Sr != S or r['day'] < sw:
            continue
        if arm == 'N':
            r['hx'] = r['ax'] = None
        elif arm in ('F', 'Fr'):
            r['hx'], r['ax'] = r.get('fh'), r.get('fa')
        elif arm == 'Fs':
            f = (k or {}).get(r['lg'], 1.0)
            r['hx'], r['ax'] = (round(r['fh'] * f, 3), round(r['fa'] * f, 3)) if r.get('fh') is not None else (None, None)


def losses(rows, P, S):
    out = {}
    sw = switch(S)

    def score(r, Sr, lh, la, R):
        if Sr != S or r['lg'] not in B5 or r['day'] < sw:
            return
        pw, pd, pl = G.wdl(lh, la, P['rho'])
        y = (pl, pd, pw)[G.res90(r) + 1]
        out[r['id']] = (-math.log(max(y, 1e-9)), r['day'])
    G.run(rows, P, score)
    return out


def tune_fm(rows, P):
    """kx, wx on FotMob in the slot from 2020-21: tune()'s steps, scored on big-five 2020-21 and 2021-22"""
    set_arm(rows, 'Fr', None)
    ev = lambda Q: G.evaluate(rows, Q, TUNE_S[0], TUNE_S[1], comps=B5)[0]
    best = ev(P)
    start = best
    for _ in range(3):
        moved = False
        for k in ('kx', 'wx'):
            for f in (0.7, 1.4):
                while True:
                    Q = dict(P); Q[k] = min(P[k] * f, 1.0) if k == 'wx' else P[k] * f
                    v = ev(Q)
                    if v < best - 1e-5:
                        best, P, moved = v, Q, True
                        print(' ', k, round(Q[k], 5), round(v, 5), flush=True)
                    else:
                        break
        if not moved:
            break
    return P, start, best


def compare(L, a, b):
    ids = sorted(set(L[a]) & set(L[b]))
    d = [L[a][i][0] - L[b][i][0] for i in ids]
    return {'n': len(ids), a: round(sum(L[a][i][0] for i in ids) / len(ids), 5), b: round(sum(L[b][i][0] for i in ids) / len(ids), 5),
            'diff': round(sum(d) / len(d), 5), 't': G.cl_t(d, [L[a][i][1] for i in ids])}


def main():
    rows = G.add_inj(G.add_mv(G.add_market(G.drop_alias_dups(D.load(G.HIST)))))
    cover = attach_fm(rows)
    ov = overlap(rows)
    print(json.dumps(ov['all']), flush=True)
    k = scale(rows)
    P = G.params()
    Pr, tune0, tune1 = tune_fm(rows, dict(P))
    print('Fr', {x: round(Pr[x], 5) for x in ('kx', 'wx')}, tune0, tune1, flush=True)
    arms = {'U': P, 'N': P, 'F': P, 'Fs': P, 'Fr': Pr}
    by = {}
    L = defaultdict(dict)
    for S in HOLD:
        LS = {}
        for arm, Q in arms.items():
            set_arm(rows, arm, S, k)
            LS[arm] = losses(rows, Q, S)
            L[arm].update(LS[arm])
        by[S] = {f'{a} vs {b}': compare(LS, a, b) for a, b in (('F', 'N'), ('Fs', 'N'), ('Fr', 'N'), ('U', 'N'), ('F', 'U'),
                                                                 ('Fs', 'F'), ('Fr', 'F'))}
        print(S, json.dumps(by[S]['F vs N']), json.dumps(by[S]['F vs U']), flush=True)
    pooled = {f'{a} vs {b}': compare(L, a, b) for a, b in (('F', 'N'), ('Fs', 'N'), ('Fr', 'N'), ('U', 'N'), ('F', 'U'),
                                                           ('Fs', 'F'), ('Fr', 'F'))}
    for key in pooled:
        pooled[key]['better'] = sum(1 for S in HOLD if by[S][key]['diff'] < 0)
    gate = {a: bool(pooled[f'{a} vs N']['t'] is not None and pooled[f'{a} vs N']['t'] <= -2 and pooled[f'{a} vs N']['better'] >= 3)
            for a in ('F', 'Fs', 'Fr')}
    out = {'asof': dt.date.today().isoformat(), 'prereg': 'scripts/research/soccer_fmb5_dec15/prereg.md',
           'switch': 'Nov 1 of each held season', 'hold': list(HOLD), 'cover': cover, 'overlap': ov, 'scale': k,
           'refit': {'kx': round(Pr['kx'], 5), 'wx': round(Pr['wx'], 5), 'tune': [round(tune0, 5), round(tune1, 5)],
                     'shipped': {'kx': P['kx'], 'wx': P['wx']}},
           'pooled': pooled, 'bySeason': {str(S): v for S, v in by.items()}, 'gate': gate}
    json.dump(out, open(OUT, 'w'), indent=1)
    print(json.dumps(pooled, indent=1))
    print('gate', gate)


if __name__ == '__main__':
    main()
