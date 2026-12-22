#!/usr/bin/env python3
"""S1 of prereg.md: the result as an innovation on the soccer market ratings.

    python3 scripts/research/audit_dec21/soctennis/s1_innovation.py tune     # the grid on 2013-22
    python3 scripts/research/audit_dec21/soctennis/s1_innovation.py held KR KQ   # one pass on 2023-26 with the candidate

Needs the Understat and Transfermarkt injury caches in scripts/.cache/soccer (the two tarballs in the shared soccer
folder). Rows are pickled to /tmp/soctennis/soc_rows.pkl after the first load."""
import json
import math
import os
import pickle
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import soccer_data as D  # noqa: E402
import soccer_games as G  # noqa: E402

PKL = '/tmp/soctennis/soc_rows.pkl'
OUT = os.path.join(HERE, 's1_results.json')
LAST = 2026                      # last scored season (2025-26); 2026-27 is never read


def rows():
    if os.path.exists(PKL):
        return pickle.load(open(PKL, 'rb'))
    r = G.add_inj(G.add_mv(G.add_market(G.drop_alias_dups(D.load(G.HIST)))))
    os.makedirs(os.path.dirname(PKL), exist_ok=True)
    pickle.dump(r, open(PKL, 'wb'))
    return r


class Inno(G.Ratings):
    def update(self, r):
        h, a = r['h'], r['a']
        same = self.lg.get(h, 'x') == self.lg.get(a, 'x')
        super().update(r)
        kr, kq = self.P.get('kr', 0.0), self.P.get('kq', 0.0)
        if not same or r['st'] != 'FT' or not (kr or kq):
            return
        for k in ('m', 'n'):
            oh, oa = G.SUBS[k]
            if r.get(oh) is None:
                continue
            gap = r[oh] - r[oa]
            s = (min(r['hs'], 6) - min(r['as'], 6)) - gap
            step = kr * s
            if kq and r.get('hx') is not None:
                step += kq * ((r['hx'] - r['ax']) - gap)
            e = self.sub[k]
            e['a'][h] += step / 2; e['d'][h] += step / 2
            e['a'][a] -= step / 2; e['d'][a] -= step / 2


def per_match(R_, P, lo, hi):
    """{match id: (day, lg, log loss, close log loss or None)} on seasons lo..hi"""
    out = {}
    rho = P['rho']

    def score(r, S, lh, la, R):
        if not (lo <= S <= min(hi, LAST)):
            return
        p = G.wdl(lh, la, rho)
        y = G.res90(r)
        c = G.close_probs(r) if r['lg'] in D.BIG5 and r['st'] == 'FT' else None
        out[r['id']] = (r['day'], r['lg'], -math.log(max((p[2], p[1], p[0])[y + 1], 1e-9)),
                        -math.log(max((c[2], c[1], c[0])[y + 1], 1e-9)) if c else None)
    G.Ratings = Inno
    G.run(R_, P, score, et=True)
    return out


def paired(a, b, keep=lambda v: True):
    """mean of a - b over shared matches and its t clustered by match day"""
    by = defaultdict(list)
    for k, v in a.items():
        if keep(v):
            by[v[0]].append(v[2] - b[k][2])
    n = sum(len(v) for v in by.values())
    if not n:
        return None
    m = sum(sum(v) for v in by.values()) / n
    G_ = len(by)
    var = sum((sum(v) - m * len(v)) ** 2 for v in by.values()) * G_ / (G_ - 1) / n ** 2
    return {'n': n, 'days': G_, 'diff': round(m, 6), 't': round(m / math.sqrt(var), 2) if var > 0 else None}


def summary(new, base):
    big = lambda v: v[1] in D.BIG5
    eu = lambda v: v[1] in D.EURO
    o = {'all': paired(new, base), 'big5': paired(new, base, big), 'uefa': paired(new, base, eu)}
    o['ll'] = {'new': round(sum(v[2] for v in new.values()) / len(new), 5), 'base': round(sum(v[2] for v in base.values()) / len(base), 5)}
    c = [k for k, v in new.items() if v[3] is not None]
    if c:
        o['close'] = {'n': len(c), 'new': round(sum(new[k][2] for k in c) / len(c), 5), 'base': round(sum(base[k][2] for k in c) / len(c), 5),
                      'close': round(sum(new[k][3] for k in c) / len(c), 5)}
    return o


if __name__ == '__main__':
    R_ = rows()
    P = G.params()
    try:
        res = json.load(open(OUT))
    except (OSError, ValueError):
        res = {}
    if sys.argv[1] == 'tune':
        base = per_match(R_, P, 2013, 2022)
        grid = []
        for kr in (0, .01, .02, .03, .045):
            for kq in (0, .01, .02, .04, .06):
                if not (kr or kq):
                    continue
                new = per_match(R_, dict(P, kr=kr, kq=kq), 2013, 2022)
                s = summary(new, base)
                grid.append({'kr': kr, 'kq': kq, **s})
                print(kr, kq, s['ll'], s['all'], flush=True)
        best = min(grid, key=lambda g: g['ll']['new'])
        res['tune'] = {'base': round(sum(v[2] for v in base.values()) / len(base), 5), 'grid': grid,
                       'pick': [best['kr'], best['kq']] if best['ll']['new'] < best['ll']['base'] else None}
        print('pick', res['tune']['pick'])
    else:
        kr, kq = float(sys.argv[2]), float(sys.argv[3])
        base = per_match(R_, P, 2023, LAST)
        new = per_match(R_, dict(P, kr=kr, kq=kq), 2023, LAST)
        res['held'] = {'kr': kr, 'kq': kq, **summary(new, base)}
        by = {}
        for S in (2023, 2024, 2025, 2026):
            ks = [k for k, v in new.items() if D.season_of(v[0], v[1]) == S]
            by[S] = round(sum(new[k][2] - base[k][2] for k in ks) / max(1, len(ks)), 6)
        res['held']['bySeason'] = by
        print(json.dumps(res['held'], indent=1))
    json.dump(res, open(OUT, 'w'), indent=1)
