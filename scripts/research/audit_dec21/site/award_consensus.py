# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The award blend with Polymarket alone against the Polymarket and Kalshi consensus (prereg.md, test 1).
    python3 award_consensus.py fetch             # Kalshi's daily history -> kalshi_awards.json.gz (finished seasons only)
    python3 award_consensus.py <dir with rows_nba.json.gz, rows_nfl.json.gz, rows_cfb.json.gz> -> award_consensus.json"""
import collections, datetime as dt, gzip, json, math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, '..', '..')
for p in (os.path.join(R, '..'), os.path.join(R, 'sweep_nov19', 'markets'), os.path.join(R, 'futures_blend_dec01')):
    sys.path.insert(0, p)
import a1_award_market as A1, futures_markets as FM, kalshi_hist as KH, names as NM   # noqa: E402
OUT = os.path.join(HERE, 'kalshi_awards.json.gz')
W = .95
EV = {('nba', 'mvp', 2026): 'KXNBAMVP-26', ('nba', 'dpoy', 2026): 'KXNBADPOY-26', ('nba', 'roy', 2026): 'KXNBAROY-26',
      ('nfl', 'mvp', 2025): 'KXNFLMVP-26', ('nfl', 'oroy', 2025): 'KXNFLOROTY-26', ('cfb', 'heisman', 2025): 'KXHEISMAN-26',
      ('nhl', 'hart', 2026): 'KXNHLHART-26', ('nhl', 'norris', 2026): 'KXNHLNORRIS-26',
      ('nhl', 'vezina', 2026): 'KXNHLVEZINA-26', ('nhl', 'calder', 2026): 'KXNHLCALDER-26'}


def get(path):
    import time
    for k in range(8):
        r = subprocess.run(['curl', '-sS', '--compressed', '-m', '30', '-A', 'research-client', KH.K + path], capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
        except ValueError:
            j = {'error': 1}
        if 'error' not in j and 'code' not in j:
            return j
        time.sleep(2 + 2 * k)
    raise SystemExit('Kalshi did not answer ' + path)


def fetch():
    KH.get = get
    D = json.load(gzip.open(OUT, 'rt')) if os.path.exists(OUT) else {}
    for ev in EV.values():
        if not D.get(ev):
            D[ev] = KH.fetch(ev)
            print(ev, len(D[ev]), sum(len(m['h']) for m in D[ev].values()), flush=True)
            json.dump(D, gzip.open(OUT, 'wt'), separators=(',', ':'))


def kalshi(ev, day):
    """{name: (mid, weight)} from the last candle that ended on or before `day`"""
    out = {}
    for m in ev.values():
        last = None
        for d, bid, ask in m['h']:
            if d <= day:
                last = (bid, ask)
        q = FM.quote(*last) if last else None
        if q:
            out[m['name']] = q
    return out


def consensus(pm, kx):
    """Polymarket (sums to one) at weight 1 and Kalshi at its quote weight, in log-odds, then one shift to a sum of one"""
    lo = lambda p: math.log(min(max(p, 1e-4), 1 - 1e-4) / (1 - min(max(p, 1e-4), 1 - 1e-4)))   # noqa: E731
    keys = {NM.key(k): k for k in kx}
    z, used = {}, set()
    for n, p in pm.items():
        k = keys.get(NM.key(n)) or next((m for m in kx if NM.same(m, n)), None)
        if k and k not in used:
            used.add(k); m, w = kx[k][:2]; z[n] = (lo(p) + w * lo(m)) / (1 + w)
        else:
            z[n] = lo(p)
    for k, q in kx.items():
        if k not in used:
            z[k] = lo(q[0])
    s = lambda c: sum(1 / (1 + math.exp(-(v + c))) for v in z.values())   # noqa: E731
    a, b = -12.0, 12.0
    for _ in range(80):
        c = (a + b) / 2
        a, b = (c, b) if s(c) < 1 else (a, c)
    return {n: 1 / (1 + math.exp(-(v + c))) for n, v in z.items()}, len(used)


def main(rdir):
    KD = json.load(gzip.open(OUT, 'rt'))
    ND, HD = A1.nfl_days(), A1.nhl_days()
    race, rows = collections.defaultdict(list), []
    for sp in ('nba', 'nfl', 'cfb'):
        for r in json.load(gzip.open(os.path.join(rdir, f'rows_{sp}.json.gz'))):
            k = (sp, r['aw'], r['s'])
            if r['var'] != 'box' or k not in EV:
                continue
            day = ND[(r['s'], int(r['day'][2:]))] if sp == 'nfl' else r['day']
            mk, win = A1.market(sp, r['aw'], r['s'], day)
            kx = kalshi(KD[EV[k]], A1.plus1(day))
            if not mk or not win or not kx:
                print('no price', k, r['cp'], bool(mk), len(kx)); continue
            r['mwin'] = win
            co, both = consensus(mk, kx)
            a, b = (max(A1.blend(r, m, W), A1.FLOOR) for m in (mk, co))
            race[k].append(math.log(a) - math.log(b))             # < 0: the consensus gives the winner more
            rows.append({'sp': sp, 's': r['s'], 'aw': r['aw'], 'cp': r['cp'], 'day': day, 'win': win, 'poly': round(a, 4), 'cons': round(b, 4), 'both': both})
    guard = collections.defaultdict(list)
    for k in EV:
        if k[0] != 'nhl':
            continue
        for day in HD[2026]:
            mk, win = A1.market('nhl', k[1], 2026, day)
            kx = kalshi(KD[EV[k]], A1.plus1(day))
            if mk and win and kx:
                co, _ = consensus(mk, kx)
                guard[k[1]].append(math.log(max(mk[win], A1.FLOOR)) - math.log(max(co[win], A1.FLOOR)))
            else:
                print('no price', k, day, bool(mk), len(kx))
    for r in rows:
        print(r)
    d = {k: sum(v) / len(v) for k, v in race.items()}
    m, t = A1.tstat(list(d.values()))
    sp = collections.defaultdict(list)
    for k, v in d.items():
        sp[k[0]].append(v)
    g = {k: round(sum(v) / len(v), 4) for k, v in guard.items()}
    by = {k: round(sum(v) / len(v), 4) for k, v in sp.items()}
    if g:
        by['nhl (market only)'] = round(sum(g.values()) / len(g), 4)
    n = len(rows)
    res = {'races': len(d), 'rows': n, 'll_poly': round(-sum(math.log(r['poly']) for r in rows) / n, 4),
           'll_consensus': round(-sum(math.log(r['cons']) for r in rows) / n, 4), 'd': round(m, 4), 't': round(t, 2),
           'by_race': {' '.join(map(str, k)): round(v, 4) for k, v in d.items()}, 'by_sport': by, 'nhl': g, 'detail': rows}
    res['pass'] = bool(t <= -2 and all(v <= 0 for v in by.values()))
    print({k: v for k, v in res.items() if k != 'detail'})
    json.dump(res, open(os.path.join(HERE, 'award_consensus.json'), 'w'), indent=1)


if __name__ == '__main__':
    fetch() if sys.argv[1:] == ['fetch'] else main(sys.argv[1])
