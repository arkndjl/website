"""What became of a CFB player who entered the portal: at his old school, at another FBS school or on neither the next
season, by ESPN box scores (2021-25 seasons as outcomes; entrants of the fall and winter, classes 2021 to 2025). A rate, no gate:
the serving value for Transfer% once a player is known to be in the portal.
  python3 scripts/research/audit_dec21/football/cfb_portal_stay.py     # writes portal_stay.json"""
import collections, gzip, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cfb_optout as O, names as NM
norm = lambda s: re.sub(r'[^a-z0-9 ]', '', NM.fold(s).lower()).strip()
P = collections.defaultdict(list); H = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cfb_portal_hist.json.gz')))
for n, pos, fr, to, d, cls in H: P[(cls, NM.key(n))].append((norm(fr or ''), to, d))
play = {}                                                      # season -> {athlete: {team: [yards, games]}}, names
for S in range(2020, 2026):
    A = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); N = {}; T = {}
    for g in O.board(S):
        T[g['h']] = norm(g['hn']); T[g['a']] = norm(g['an'])
        for t, Q in ((O.box(g['id']) or {}) if g['done'] and g['st'] == 2 else {}).items():
            for a, r in Q.items(): A[a][t][0] += O.yds(r); A[a][t][1] += 1; N[a] = r.get('n')
    play[S] = (A, N, T)
out = collections.defaultdict(collections.Counter)
for S in range(2020, 2025):
    A, N, T = play[S]; B = play[S + 1][0]
    tot = collections.Counter()
    for a in A:
        for t, (y, g) in A[a].items(): tot[t] += max(0, y)
    for a, ts in A.items():
        t = max(ts, key=lambda k: ts[k][1])
        hit = [x for x in P.get((S + 1, NM.key(N[a] or '')), []) if x[0] and (T.get(t, '') + ' ').startswith(x[0] + ' ') and x[2] and x[2] < f'{S + 1}-02-15']
        if not hit: continue
        nx = B.get(a); k = 'old school' if nx and t in nx else 'another FBS school' if nx else 'no FBS box line'
        reg = ts[t][0] / max(1, tot[t]) >= .05
        for c in ('all', 'regular (5% of yards)' if reg else 'other', f'season {S}'): out[c][k] += 1
        out['landed on file' if hit[0][1] else 'no landing on file'][k] += 1
res = {c: dict(v, n=sum(v.values()), stay=round(v['old school'] / max(1, v['old school'] + v['another FBS school']), 3)) for c, v in out.items()}
L = [x for x in H if x[5] in range(2022, 2026)]; res['landing on file, every entrant'] = round(sum(bool(x[3]) for x in L) / len(L), 3)
json.dump(res, open(os.path.join(HERE, 'portal_stay.json'), 'w'), indent=1); print(json.dumps(res, indent=1))
