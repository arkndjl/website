#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The injury term (avz) read off FotMob's line-ups against Understat's, on the held-out seasons' big-five matches
from Nov 1 (the switch day in prereg.md): agreement and the model's log loss with each. Descriptive check of the
stand-in's minutes; the term's weight is unchanged.

    python3 scripts/research/soccer_fmb5_dec15/avz.py      # -> avz in data/soccer_fmb5_research.json
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test as T  # noqa: E402

D, G = T.D, T.G


def main():
    base = G.add_mv(G.add_market(G.drop_alias_dups(D.load(G.HIST))))
    T.attach_fm(base)
    # FotMob match ids on the rows (attach_fm joins xG only): the join again, keeping the id
    names = D.load(G.NAMES)
    from collections import defaultdict
    by = defaultdict(list)
    for r in base:
        if r['lg'] in T.B5 and r.get('hs') is not None and D.season_of(r['day'], r['lg']) in T.HOLD:
            r['hn'], r['an'] = (names.get(r['h']) or ['?'])[0], (names.get(r['a']) or ['?'])[0]
            by[(r['lg'], D.season_of(r['day'], r['lg']))].append(r)
    for (lg, S), es in by.items():
        j, _ = G.join_side(es, D.fm_xg(lg, S), 'day', lambda o: (o['hs'], o['as']), ('hn', 'an'))
        em = {e['id']: e for e in es}
        for mid, o in j.items():
            em[mid]['fid'] = o['id']
        for e in es:
            e.pop('hn', None); e.pop('an', None)
    U = G.add_inj([dict(r) for r in base])
    fm = []
    for r in base:
        q = dict(r)
        S = D.season_of(r['day'], r['lg'])
        if r['lg'] in T.B5 and S in T.HOLD and r['day'] >= T.switch(S) and q.get('fid'):
            q.pop('us', None); q['fmm'] = q['fid']
        fm.append(q)
    F = G.add_inj(fm)
    P = G.params()
    pairs, L = [], {'U': {}, 'F': {}}
    for arm, rows in (('U', U), ('F', F)):
        def score(r, S, lh, la, R, arm=arm):
            if r['lg'] in T.B5 and S in T.HOLD and r['day'] >= T.switch(S):
                pw, pd, pl = G.wdl(lh, la, P['rho'])
                L[arm][r['id']] = (-math.log(max((pl, pd, pw)[G.res90(r) + 1], 1e-9)), r['day'])
        G.run(rows, P, score)
    fu = {r['id']: r for r in F}
    for r in U:
        S = D.season_of(r['day'], r['lg'])
        if r['lg'] in T.B5 and S in T.HOLD and r['day'] >= T.switch(S) and r.get('fid') and 'avz' in r:
            pairs.append((r['avz'], fu[r['id']].get('avz', 0.0)))
    c = T.corr([a for a, _ in pairs], [b for _, b in pairs])
    out = {'n': len(pairs), 'r': round(c[0], 3), 'meanAbsU': round(sum(abs(a) for a, _ in pairs) / len(pairs), 4),
           'meanAbsF': round(sum(abs(b) for _, b in pairs) / len(pairs), 4),
           'nonzeroU': sum(1 for a, _ in pairs if a), 'nonzeroF': sum(1 for _, b in pairs if b),
           'logloss': T.compare(L, 'F', 'U')}
    p = T.OUT
    R = json.load(open(p))
    R['avz'] = out
    json.dump(R, open(p, 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
