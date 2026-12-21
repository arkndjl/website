"""Test A of prereg.md: the portal status known before a CFB bowl in the opt-out term.
  python3 scripts/research/audit_dec21/football/cfb_bowl_portal.py     # needs cfb_optout.py's caches; prints and writes a.json
Reads nothing past the 2025 season's bowls."""
import collections, gzip, json, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cfb_optout as O
import names as NM
LAST = 2025
norm = lambda s: re.sub(r'[^a-z0-9 ]', '', NM.fold(s).lower()).strip()
FIX = {'app state': 'appalachian state', 'utsa': 'ut san antonio', 'ul monroe': 'ul monroe', 'southern miss': 'southern miss', 'hawaii': 'hawaii',
       'miami oh': 'miami oh', 'uconn': 'uconn', 'umass': 'massachusetts'}
P = collections.defaultdict(list)                        # (class, name key) -> [(old school, date)]
for n, pos, fr, to, d, cls in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cfb_portal_hist.json.gz'))):
    if cls <= LAST + 1: P[(cls, NM.key(n))].append((norm(fr or ''), d))
hist = {c for c, _ in P}
if LAST + 1 not in hist:
    for x in json.load(open(os.path.join(ROOT, 'data', 'cfb_portal.json')))['moves']:
        P[(LAST + 1, NM.key(x['name']))].append((norm(x['from'] or ''), x['date']))


def entered(S, name, team, day):
    """in the portal list of the next class, from this school, dated before the bowl's day"""
    tn = norm(team)
    for fr, d in P.get((S + 1, NM.key(name or '')), []):
        f = FIX.get(fr, fr)
        if d and d < day and f and (tn == f or tn.startswith(f + ' ')): return True
    return False


rows, boards = [], {}
for S in range(2016, LAST + 1):
    boards[S] = {g['id']: g for g in O.board(S)}
    R = O.season(S)
    for x in R:
        g = boards[S][x['gid']]; x['known'] = entered(S, x['n'], g['hn'] if x['t'] == g['h'] else g['an'], g['date'][:10])
    rows += R
wf = O.wf_rows()
hc = O.coaches(sorted({(S, t, g['hn'] if t == g['h'] else g['an']) for S in boards for g in boards[S].values() if g['st'] == 3 for t in (g['h'], g['a'])}))


def losses(form, S):
    """expected share of the offense lost, by (bowl, team), at the rates of the three bowl seasons before"""
    tr = [x for x in rows if S - 3 <= x['S'] < S]
    if form == 'N': tr = [dict(x, xfer=x['known']) for x in tr]
    R = O.rates(tr); obs = [x for x in tr if x['late'] and x['obs'] and not x['cfp']]
    tp = sum(bool(x['xfer']) for x in obs) / max(1, len(obs))
    out = collections.defaultdict(float)
    for x in rows:
        if x['S'] != S or not x['obs'] or not x['late']: continue
        t = O.tier(x['rk'])
        if form == 'fit': p = O.p_out(R, t, bool(x['xfer']))
        elif form == 'B0': p = tp * O.p_out(R, 0, True) + O.p_out(R, t, False) * (1 - tp)
        else: p = O.p_out(R, 0, True) if x['known'] and t == 0 else O.p_out(R, t, x['known'])
        out[(x['gid'], x['t'])] += x['share'] * max(0.0, p - R['base'])
    return out


FORMS = ('fit', 'B0', 'S', 'N'); G = []
for S in range(2017, LAST + 1):
    L = {f: losses(f, S) for f in FORMS}
    for gid in sorted({x['gid'] for x in rows if x['S'] == S}):
        w, g = wf.get(gid), boards[S][gid]
        if not w or w['L'] is None or O.is_cfp(S, g): continue
        ch, ca = (O.changed(hc.get((S, g[k]))) for k in ('h', 'a'))
        if ch is None or ca is None: continue
        G.append(dict(yr=S, id=gid, res=w['res'], m=w['m'] - w.get('opt', 0), L=w['L'], sd=w['sigma'], hc=ca - ch,
                      **{f: L[f].get((gid, g['a']), 0) - L[f].get((gid, g['h']), 0) for f in FORMS}))
# each form's two weights on the bowls before; S is served on known status with the weight of the shipped fit
W = {'B0': 'fit', 'S': 'fit', 'N': 'N'}
E = collections.defaultdict(dict); B = collections.defaultdict(dict)
for S in range(2019, LAST + 1):
    tr = [g for g in G if g['yr'] < S]
    for f, col in W.items():
        b, _ = O.lstsq([[g[col], g['hc']] for g in tr], [g['res'] - g['m'] for g in tr]); B[f][S] = [round(x, 2) for x in b]
        for g in G:
            if g['yr'] == S: E[g['id']][f] = g['m'] + b[0] * g[f] + b[1] * g['hc']


def cmp(a, b, ys):
    gs = [g for g in G if g['yr'] in ys]
    d = [abs(E[g['id']][a] - g['res']) - abs(E[g['id']][b] - g['res']) for g in gs]
    c = [abs(E[g['id']][a] - g['L']) - abs(E[g['id']][b] - g['L']) for g in gs]
    l = [O.nll(g['res'] - E[g['id']][a], g['sd']) - O.nll(g['res'] - E[g['id']][b], g['sd']) for g in gs]
    r = lambda x: [round(sum(x) / len(x), 4), round(O.ttest(x), 2)]
    return dict(n=len(gs), dRes=r(d), dClose=r(c), dLL=r(l))


held, tune = range(2021, LAST + 1), range(2019, 2021)
k = [x for x in rows if x['obs'] and x['late'] and not x['cfp']]
cell = lambda f, y: (lambda v: [len(v), round(sum(x['out'] for x in v) / max(1, len(v)), 3)])([x for x in k if x['S'] in y and f(x)])
out = {'bowls': len(G), 'pairs': {f'{a} v {b}': {'tune': cmp(a, b, tune), 'held': cmp(a, b, held)} for a, b in (('N', 'B0'), ('S', 'B0'), ('N', 'S'))}, 'b': B,
       'sat 2021-25': {'known entrant': cell(lambda x: x['known'], held), 'left later or unknown': cell(lambda x: x['xfer'] and not x['known'], held),
                       'prospect': cell(lambda x: not x['known'] and x['rk'] is not None, held), 'the rest': cell(lambda x: not x['known'] and not x['xfer'] and x['rk'] is None, held)},
       'known by season': {S: sum(x['known'] for x in k if x['S'] == S) for S in range(2017, LAST + 1)}}
json.dump(out, open(os.path.join(HERE, 'a.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
