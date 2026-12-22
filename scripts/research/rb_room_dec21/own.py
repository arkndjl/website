# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""What a team paid to keep its own man, as part of the paid-position rule (prereg.md, addendum).

    python3 scripts/research/rb_room_dec21/own.py   (after test.py) -> own.json
"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'need_invest_dec21'))
import importlib.util as IU
_s = IU.spec_from_file_location('ni', os.path.join(os.path.dirname(HERE), 'need_invest_dec21', 'test.py')); T = IU.module_from_spec(_s); _s.loader.exec_module(T)
K, FA = T.K, T.FA
OWN = collections.defaultdict(float); by = collections.defaultdict(list); WHO = {}
for r in K.contracts().itertuples(index=False):
    if r.year_signed == r.year_signed and r.year_signed: by[r.gsis_id if isinstance(r.gsis_id, str) else 'n:' + K.norm(r.player)].append(r)
for L in by.values():
    L.sort(key=lambda r: (int(r.year_signed), -(r.apy or 0))); seen = set()
    for i, r in enumerate(L):
        y, g = int(r.year_signed), FA.ROOM.get(r.position)
        prev = [p for p in L[:i] if int(p.year_signed) < y]
        if y in seen or not prev or not g or r.team not in K.NICK: continue
        seen.add(y)
        if prev[-1].team != r.team: continue
        s = min(1., (r.apy_cap_pct if r.apy_cap_pct == r.apy_cap_pct else 0) * K.CAP26 / K.TOP_PAY[g]); OWN[(y, K.NICK[r.team], g)] += s / K.STARTERS[g]
        if s >= .5: WHO[(y, K.NICK[r.team], g)] = r.player
T.TERMS = ['own', 'both']
T.feats = lambda Y, t, g, nd, pk: [min(1.5, OWN[(Y - 1, t, g)]), min(1.5, OWN[(Y - 1, t, g)] + T.INV[(Y - 1, t, g)])]
F = T.sets(T.P.pool_final, .94, 3); out = {'_readme': 'prereg.md addendum: re-signed veterans in the paid-position rule; not gated', 'nyjRB': [round(OWN[(2026, 'NYJ', 'RB')], 2), WHO.get((2026, 'NYJ', 'RB'))]}
for lab, S in (('r1-3', F), ('r1', [s for s in F if s[1] == 1])): out[lab] = [T.lodo(S, j) for j in (0, 1)]
for k, v in out.items(): print(k, v)
json.dump(out, open(os.path.join(HERE, 'own.json'), 'w'), indent=1)
