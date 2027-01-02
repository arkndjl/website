"""The soccer injury term on three seasons of value (prereg.md, part 1) -> res_inj_value.json.
Needs the Understat and Transfermarkt spell caches (the shared folder's soccer/ archives) in scripts/.cache/soccer."""
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import soccer_avail_research as A
import soccer_data as D
import soccer_games as G
import soccer_tm_injuries as T

LAST = 2026
WT = (5, 4, 3)
ROWS = None


def table3(K):
    F = json.load(open(os.path.join(G.ROOT, 'data', 'soccer_war_fit.json')))
    dl = {k: F['repl'][k] - F['replFringe'][k] for k in F['repl']} if F.get('replFringe') else {}
    S_ = {}

    def season(S):
        if S not in S_:
            out = {}
            try:
                for x in json.load(open(os.path.join(T.WARD, f'{S}.json')))['players']:
                    a = out.setdefault(x['p'], [0.0, 0.0])
                    a[0] += x['gar'] + dl.get(x['pos'], 0.0) * x['min'] / 90; a[1] += x['min']
            except (OSError, KeyError, ValueError):
                pass
            S_[S] = out
        return S_[S]

    def v(S, p):
        g = m = 0.0
        for w, y in zip(WT, (S, S - 1, S - 2)):
            a = season(y).get(p)
            if a:
                g += w / WT[0] * a[0]; m += w / WT[0] * a[1]
        return 90 * (g + K * T.V0 / 90) / (m + K)
    return v


def arm(a):
    K, av = a
    if K:
        T.value_table = lambda: table3(K)
    rows = T.add_avz(ROWS)
    P = dict(G.params(), av=av)
    out = {}

    def score(r, S, lh, la, R):
        pw, pd, pl = G.wdl(lh, la, P['rho'])
        y = pw if r['hs'] > r['as'] else pd if r['hs'] == r['as'] else pl
        out[r['id']] = (S, r['day'], r['lg'], -math.log(max(y, 1e-9)), r.get('avz', 0.0))
    G.run(rows, P, score)
    return a, out


if __name__ == '__main__':
    ROWS = [r for r in G.add_mv(G.add_market(G.drop_alias_dups(D.load(G.HIST)))) if D.season_of(r['day'], r['lg']) <= LAST]
    arms = [(0, .35), (0, .5), (0, .7)] + [(K, w) for K in (450, 900, 1800) for w in (.35, .5, .7)]
    with ProcessPoolExecutor(3) as ex:
        got = dict(ex.map(arm, arms))
    base = got[(0, .35)]
    cov = lambda s, lo, hi: (sum(1 for x in s.values() if lo <= x[0] <= hi and x[4]), sum(1 for x in s.values() if lo <= x[0] <= hi))
    res = {'tune': {f'{K}|{w}': A.compare(base, got[(K, w)], *G.TUNE) for K, w in arms[1:]}, 'rowsWithTerm': {'tune': cov(base, *G.TUNE), 'held': cov(base, G.HOLD_FROM, LAST)}}
    print(json.dumps(res), flush=True)
    K, w = min(arms[3:], key=lambda a: res['tune'][f'{a[0]}|{a[1]}']['dLL'])
    res['pick'] = {'K': K, 'av': w}
    res['held'] = A.compare(base, got[(K, w)], G.HOLD_FROM, LAST)
    res['heldBig5'] = A.compare(base, got[(K, w)], G.HOLD_FROM, LAST, lambda lg, z: lg in D.BIG5)
    res['bySeason'] = {S: A.compare(base, got[(K, w)], S, S)['dLL'] for S in range(2016, LAST + 1)}
    json.dump(res, open(os.path.join(HERE, 'res_inj_value.json'), 'w'), indent=1)
    print(json.dumps(res))
