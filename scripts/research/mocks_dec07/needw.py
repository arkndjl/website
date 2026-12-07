# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family W (prereg.md): the NFL mock's need weight as a likelihood on real picks, 2020-25.

    python3 scripts/draft_backtest.py && python3 scripts/research/mocks_dec07/needw.py   -> needw.json
"""
import collections, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import common as K
import draft_replay7 as R7

TOPN = 60
OUT = os.path.join(HERE, 'needw.json')


def build():
    sets = []
    for Y in R7.YEARS:
        raw, rk, qs = R7.need_table(Y)
        need = {(t, g): min(1.0, (raw[(t, g)] + rk[(t, g)]) / 2) for (t, g) in raw}
        pool = sorted([r for r in R7.rows if r['year'] == Y and r['g'] != 'X' and r['grp'] not in R7.SPEC], key=lambda r: r['rank'])
        lx = {id(r): R7.lnx(r['rank']) for r in pool}
        bypick = {r['pick']: r for r in pool if r['pick']}
        taken = set()
        for pk, rd, t in R7.order[Y]:
            r = bypick.get(pk)
            left = [p for p in pool if id(p) not in taken][:TOPN]
            if r is not None and any(p is r for p in left):
                X = np.array([[-lx[id(p)], need.get((t, p['nk']), 0.5)] for p in left])
                sets.append({'y': Y, 'rd': rd, 'X': X, 'c': next(i for i, p in enumerate(left) if p is r)})
            if r is not None:
                taken.add(id(r))
                k = (t, r['nk'])
                if k in need:
                    need[k] *= 1 - max(0.15, 1 - 0.13 * math.log(pk)) / R7.STARTERS[r['nk']]
    return sets


def lodo(sets, live=0.45):
    ys = sorted({s['y'] for s in sets})
    g1, g2, grp, ws = [], [], [], []
    for Y in ys:
        tr = [s for s in sets if s['y'] != Y]; te = [s for s in sets if s['y'] == Y]
        b0 = K.clogit([(s['X'][:, :1], s['c']) for s in tr], 1)
        b1 = K.clogit([(s['X'], s['c']) for s in tr], 2)
        # the live weight: a free, w = live x a
        bl = K.clogit([((s['X'][:, :1] + live * s['X'][:, 1:2]), s['c']) for s in tr], 1)
        l0 = K.cll([(s['X'][:, :1], s['c']) for s in te], b0)
        l1 = K.cll([(s['X'], s['c']) for s in te], b1)
        ll = K.cll([((s['X'][:, :1] + live * s['X'][:, 1:2]), s['c']) for s in te], bl)
        g1 += list(l1 - l0); g2 += list(l1 - ll); grp += [Y] * len(te); ws.append((float(b1[0]), float(b1[1]), float(b1[1] / b1[0])))
    a = K.paired(g1, grp); b = K.paired(g2, grp)
    lv = K.paired(list(np.array(g1) - np.array(g2)), grp)
    return {'n': len(sets), 'need': a, 'fittedVsLive': b, 'liveVsNone': lv, 'a': round(np.mean([w[0] for w in ws]), 3), 'w': round(np.mean([w[1] for w in ws]), 3),
            'needW': round(float(np.mean([w[2] for w in ws])), 3), 'needWByFold': [round(w[2], 3) for w in ws]}


def main():
    sets = build()
    out = {'_readme': 'prereg.md family W: need weight as a conditional logit on real picks 2020-25 (60 best left on the DraftTek final board), leave one draft out.'}
    for lab, sel in [('all', lambda s: True), ('r1_3', lambda s: s['rd'] <= 3), ('r4_7', lambda s: s['rd'] >= 4), ('r1', lambda s: s['rd'] == 1)]:
        r = lodo([s for s in sets if sel(s)]); out[lab] = r
        print(lab, 'n', r['n'], '| need vs none: gain', r['need']['gain'], 'tDraft', r['need']['tDraft'], f"{r['need']['won']}/{r['need']['of']}",
              '| live .45 vs none: gain', r['liveVsNone']['gain'], 'tDraft', r['liveVsNone']['tDraft'], f"{r['liveVsNone']['won']}/{r['liveVsNone']['of']}",
              '| fitted vs live: gain', r['fittedVsLive']['gain'], 'tDraft', r['fittedVsLive']['tDraft'], '| NEED_W', r['needW'], r['needWByFold'], 'a', r['a'])
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
