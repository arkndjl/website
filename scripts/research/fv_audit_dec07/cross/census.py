"""Live board census (Dec 7 2026 FV audit, cross area). Reads today's files only, writes census.json beside itself.
    python3 scripts/research/fv_audit_dec07/cross/census.py
"""
import json, os, sys, collections as C
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import names
J = lambda p: json.load(open(os.path.join(ROOT, p)))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = {'boards': [], 'dups': {}}

def tab(d): return [dict(zip(d['cols'], r)) for r in d['rows']]
def miss(rows, f): return round(sum(1 for r in rows if f(r)) / max(1, len(rows)), 4)
def none(k): return lambda r: r.get(k) in (None, '', 0) if k not in ('pos',) else not r.get(k)

def census(board, path, rows, fv='fv', fvx='fvx', prov=None, inputs=None, seasons=1):
    v = [r.get(fv) for r in rows]; has = [x for x in v if isinstance(x, (int, float))]
    n = len(rows)
    sh = lambda c: round(sum(1 for x in has if x >= c) / max(1, len(has)), 4)
    cnt = lambda c: sum(1 for x in has if x >= c)
    hist = C.Counter(int(round(x)) for x in has)
    top = hist.most_common(3)
    # steps: headline not a whole number, or more than 1 away from its mean below the knot
    nonint = sum(1 for x in has if abs(x - round(x)) > 1e-9)
    off = sum(1 for r in rows if isinstance(r.get(fv), (int, float)) and isinstance(r.get(fvx), (int, float)) and abs(r[fv] - r[fvx]) > 1.0001) if fvx else None
    row = {'board': board, 'path': path, 'n': n, 'noFv': n - len(has), 'mean': round(sum(has) / max(1, len(has)), 2),
           'at20': round(sum(1 for x in has if round(x) <= 20) / max(1, len(has)), 4), 's40': sh(40), 's50': sh(50), 's60': sh(60), 's70': sh(70),
           'n40': cnt(40), 'n50': cnt(50), 'n60': cnt(60), 'n70': cnt(70), 'n80': cnt(80), 'max': max(has) if has else None,
           'mode': top, 'nonInt': nonint, 'fvOffMean': off,
           'prov': miss(rows, prov) if prov else 0.0, 'miss': {k: miss(rows, f) for k, f in (inputs or {}).items()}}
    OUT['boards'].append(row); return row

# ---------------- CFB board
cfb = tab(J('static/data/cfb-all.json'))
cin = {'age (exact)': none('age'), 'age (any)': lambda r: r.get('age') is None and r.get('ageEst') is None, 'ht': none('ht'), 'wt': none('wt'), 'pos': none('pos'),
       'snaps': lambda r: r.get('snaps') is None and r.get('snapShare') is None, 'grade (pfn)': none('pfn'), 'cls': none('cls')}
for path, f in [('all', lambda r: True), ('model (PFN line)', lambda r: r['src'] is None), ('espn backup hurdle', lambda r: r['src'] == 'espn'),
                ('FBS', lambda r: r['div'] == 'FBS'), ('FCS', lambda r: r['div'] == 'FCS'),
                ('carried (stale row)', lambda r: r['carried'] is not None), ('draft eligible', lambda r: r['draft27']),
                ('K / P', lambda r: r['pos'] in ('K', 'P'))]:
    census('CFB board', path, [r for r in cfb if f(r)], prov=lambda r: r['src'] == 'espn', inputs=cin)
for pos in ['QB', 'RB', 'WR', 'TE', 'OL', 'EDGE', 'DL', 'LB', 'CB', 'S']:
    census('CFB board', 'model ' + pos, [r for r in cfb if r['src'] is None and r['pos'] == pos], inputs=cin)

# ---------------- CFB recruits
cr = J('static/data/cfb-recruits.json')
rin = {'age': none('age'), 'ht': none('ht'), 'wt': none('wt'), 'pos': none('pos'), 'grade': none('grade'), 'rank': none('rank'), 'team': none('team')}
census('CFB recruits', 'class %s' % cr['next'], cr['class'], fv='xfv', fvx=None, inputs=rin)
census('CFB recruits', 'class %s fvOn (if on the field)' % cr['next'], cr['class'], fv='fvOn', fvx=None, inputs=rin)
for f in cr['future']: census('CFB recruits', 'class %s' % f['year'], f['list'], fv='xfv', fvx=None, inputs=rin)
census('CFB recruits', 'redshirts', cr['redshirts'], fv='xfv', fvx=None, inputs=rin)
census('CFB recruits', 'young (true freshmen)', cr['young'], fvx=None, inputs={'snaps': none('snaps'), 'grade': none('grade')})

# ---------------- backups
b = J('data/backup_cfb.json'); census('CFB backup watch', 'rows', b['rows'], fvx=None, inputs={'use': none('use'), 'cls': none('cls'), 'pos': none('pos')})
b = J('data/backup_cbb.json'); census('CBB backup watch', 'rows', b['rows'], fvx=None, inputs={'mpg': none('mpg'), 'cls': none('cls'), 'pos': none('pos')})

# ---------------- portal
pt = J('data/cfb_portal_track.json')['players']
pin = {'pos': none('pos'), 'cls': none('cls'), 'stars': none('stars'), 'xnil': none('xnil')}
census('CFB portal tracker', 'all', pt, fvx=None, prov=lambda r: bool(r.get('prov')), inputs=pin)
census('CFB portal tracker', 'board row', [r for r in pt if not r.get('prov')], fvx=None, inputs=pin)
census('CFB portal tracker', 'provisional (shrunk hurdle)', [r for r in pt if r.get('prov')], fvx=None, prov=lambda r: True, inputs=pin)
pp = J('data/cfb_portal.json'); 
OUT['cfb_portal_shape'] = {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in pp.items()}

# ---------------- CBB
cbb = tab(J('static/data/cbb-all.json'))
bin_ = {'age (exact)': none('age'), 'age (any)': lambda r: r.get('age') is None and r.get('ageEst') is None, 'ht': none('ht'), 'wt': none('wt'), 'pos': none('pos'),
        'minutes (now)': lambda r: not (r.get('now') or {}).get('mpg'), 'last season line': lambda r: not r.get('last'), 'recruit rank': lambda r: not r.get('rec'),
        'pxpm': lambda r: r.get('pxn') is None, 'measured ht': none('mht')}
for path, f in [('all', lambda r: True), ('src none', lambda r: r['src'] is None), ('newcomers', lambda r: r['new']), ('returners', lambda r: not r['new']),
                ('freshmen', lambda r: r['cls'] == 'Fr'), ('no minutes this season', lambda r: not (r.get('now') or {}).get('mpg'))]:
    census('CBB board', path, [r for r in cbb if f(r)], inputs=bin_)
OUT['cbb_src'] = C.Counter(str(r['src']) for r in cbb).most_common()
OUT['cbb_bdg'] = C.Counter(str(r['bdg']) for r in cbb).most_common(8)
ci = J('static/data/cbb-intl.json'); intl = tab(ci)
iin = {'age': none('age'), 'ht': none('ht'), 'pos': none('pos'), 'minutes': lambda r: not (r.get('last') or {}).get('mpg'), 'league': none('conf'), 'board rank': none('cons')}
census('CBB internationals (draft board)', 'rows', intl, inputs=iin)
ov = ci.get('overseas') or {}
OUT['cbb_intl_overseas_n'] = len(ov)
ld = tab(J('static/data/cbb-lowdiv.json'))
lin = {'age (exact)': none('age'), 'age (any)': lambda r: r.get('age') is None and r.get('ageEst') is None, 'ht': none('ht'), 'wt': none('wt'), 'pos': none('pos'),
       'minutes': lambda r: not r.get('last') or not r['last'][0].get('mpg'), 'division': none('div')}
census('CBB low-division', 'all', ld, inputs=lin)
for dv in sorted(set(r['div'] for r in ld if r['div'])): census('CBB low-division', dv, [r for r in ld if r['div'] == dv], inputs=lin)
rc = J('data/cbb_recruits.json')
qin = {'age / DOB': lambda r: r.get('age') is None and not r.get('dob'), 'ht': none('ht'), 'wt': none('wt'), 'pos': none('pos'), 'rank': none('rk'), 'team': none('team')}
for c in rc['classes']:
    census('CBB recruits', 'class %s' % c['year'], c['list'], prov=lambda r: bool(r.get('prov')), inputs=qin)
census('CBB recruits', 'international recruits', rc['intl'], prov=lambda r: bool(r.get('prov')), inputs=qin)

# ---------------- mocks
cm = J('data/cfb_mock.json'); min_ = {'age': none('age'), 'pos': none('pos'), 'cons': none('cons'), 'ageEst flag': lambda r: bool(r.get('ageEst'))}
census('NFL mock', 'picks', cm['picks'], inputs=min_); census('NFL mock', 'udfa', cm['udfa'], inputs=min_)
bm = J('data/cbb_mock.json')
for k in ('pred', 'conv', 'blend'):
    census('NBA mock', k, bm['mocks'][k], fvx=None, inputs=min_)
census('NBA mock', 'udfa', bm['udfa'], fvx=None, inputs=min_)
hm = J('data/hockey_mock.json'); census('NHL mock', 'blend', hm['blend'], inputs={'age': none('age'), 'pos': none('pos')})

# ---------------- hockey
hk = J('data/hockey.json')
hin = {'age': none('age'), 'DOB': none('dob'), 'ht': none('ht'), 'wt': none('wt'), 'pos': none('pos'), 'gp': none('gp'), 'league': none('league'), 'nhle': lambda r: r.get('nhle') is None,
       'nhle estimated': lambda r: bool(r.get('nhleEst')), 'expected slot': lambda r: r.get('xslot') is None}
census('Hockey draft board', 'all', hk['board'], prov=lambda r: bool(r.get('prov')), inputs=hin)
census('Hockey draft board', 'model (slotted)', [r for r in hk['board'] if not r.get('prov')], inputs=hin)
census('Hockey draft board', 'provisional', [r for r in hk['board'] if r.get('prov')], prov=lambda r: True, inputs=hin)
gin = {'age': none('age'), 'pos': none('pos'), 'league': none('league'), 'gp': none('gp'), 'nhle': lambda r: r.get('nhle') is None}
census('Hockey pipeline', 'all', hk['pipe'], inputs=gin)
for k in sorted(set(r.get('k') for r in hk['pipe'])): census('Hockey pipeline', 'stage k=%s' % k, [r for r in hk['pipe'] if r.get('k') == k], inputs=gin)
fy = J('static/data/rookies/hockey.json')['seasons'][0]['rows']
fin = {'age': none('age'), 'ht': none('hi'), 'pos': none('pos'), 'league': none('lg'), 'gp': none('gp'), 'pre (slot or draft)': lambda r: r.get('pre') is None and r.get('pfv') is None}
census('NHL first-year (CHL / AHL)', 'all', fy, fvx=None, inputs=fin)
census('NHL first-year (CHL / AHL)', 'has FV', [r for r in fy if r.get('fv') is not None], fvx=None, inputs=fin)
for lg in sorted(set(r.get('lg') for r in fy)): census('NHL first-year (CHL / AHL)', str(lg), [r for r in fy if r.get('lg') == lg], fvx=None, inputs=fin)

# ---------------- soccer, tennis, cs2
sc = J('data/soccer_prospects.json')['board']
sin = {'age': none('age'), 'ht': none('ht'), 'pos': none('pos'), 'minutes': lambda r: not r.get('min') and not r.get('min1'), 'league': none('lg'), 'market value': none('mv'), 'GAR': lambda r: r.get('gar') is None}
census('Soccer prospects', 'all', sc, prov=lambda r: bool(r.get('prov')), inputs=sin)
census('Soccer prospects', 'model', [r for r in sc if not r.get('prov')], inputs=sin)
census('Soccer prospects', 'provisional', [r for r in sc if r.get('prov')], prov=lambda r: True, inputs=sin)
tn = J('data/tennis_prospects.json')
tin = {'age': none('age'), 'matches': none('n'), 'elo': none('elo'), 'rank': none('rank')}
for t in ('atp', 'wta'):
    census('Tennis prospects', t.upper(), tn[t]['board'], prov=lambda r: bool(r.get('prov')), inputs=tin)
cs = J('data/cs2_players.json')['prospects']
census('CS2 prospects', 'all', cs, fvx=None, prov=lambda r: bool(r.get('prov')), inputs={'age': none('age'), 'maps': none('maps'), 'tier': none('tier'), 'team': none('tm'), 'nat': none('nat')})

# ---------------- duplicates across boards
def idx(rows, name, team, fv, extra=None):
    d = C.defaultdict(list)
    for r in rows:
        if r.get(name) and isinstance(r.get(fv), (int, float)): d[names.key(r[name])].append((r[name], r.get(team), r[fv], extra(r) if extra else None))
    return d
def pairs(label, A, B, need_team=True, note=None):
    out = []; nmatch = 0
    for k, la in A.items():
        for a in la:
            for bb in B.get(k, []):
                if need_team and not (a[1] and bb[1] and names.same_team(a[1], bb[1])): continue
                nmatch += 1
                if round(a[2]) != round(bb[2]): out.append([a[0], a[1], a[2], bb[1], bb[2], a[3], bb[3]])
    out.sort(key=lambda x: -abs(x[2] - x[4]))
    d = [abs(x[2] - x[4]) for x in out]
    OUT['dups'][label] = {'matched': nmatch, 'differ': len(out), 'differBy2+': sum(1 for x in d if x >= 2), 'differBy5+': sum(1 for x in d if x >= 5),
                          'meanAbs': round(sum(d) / max(1, len(d)), 2), 'meanSigned(A-B)': round(sum(x[2] - x[4] for x in out) / max(1, len(out)), 2), 'worst': out[:12], 'note': note}
CB = idx(cfb, 'name', 'team', 'fv', lambda r: r['src'] or 'model')
pairs('CFB recruits young vs CFB board', idx(cr['young'], 'name', 'team', 'fv'), CB)
pairs('CFB recruits class xfv vs CFB board (early enrollees / same name and school)', idx(cr['class'], 'name', 'team', 'xfv'), CB, note='different quantity: xfv is the expected FV after year 1')
pairs('CFB redshirts xfv vs CFB board', idx(cr['redshirts'], 'name', 'team', 'xfv'), CB, note='xfv is a projection, the board row is the live grade')
pairs('CFB portal tracker vs CFB board (old school)', idx(pt, 'name', 'from', 'fv', lambda r: 'prov' if r.get('prov') else 'board'), CB)
pairs('NFL mock picks vs CFB board', idx(cm['picks'], 'name', 'school', 'fv'), CB)
pairs('NFL mock udfa vs CFB board', idx(cm['udfa'], 'name', 'school', 'fv'), CB)
pairs('CFB backup watch vs CFB board', idx(J('data/backup_cfb.json')['rows'], 'name', 'team', 'fv'), CB)
BB = idx(cbb, 'name', 'team', 'fv'); 
for r in intl: BB[names.key(r['name'])].append((r['name'], r['team'], r['fv'], 'intl'))
LD = idx(ld, 'name', 'team', 'fv')
for k in ('pred', 'conv', 'blend'):
    rows = [dict(r, school=r.get('school') or r.get('team')) for r in bm['mocks'][k]]
    pairs('NBA mock %s vs CBB board + intl' % k, idx(rows, 'name', 'school', 'fv'), BB, need_team=False)
pairs('NBA mock udfa vs CBB board', idx(bm['udfa'], 'name', 'school', 'fv'), BB)
pairs('CBB backup watch vs CBB board', idx(J('data/backup_cbb.json')['rows'], 'name', 'team', 'fv'), BB)
allrec = [dict(r, cls_=c['year']) for c in rc['classes'] for r in c['list']]
pairs('CBB recruits (all classes) vs CBB board (same name and school)', idx(allrec, 'name', 'team', 'fv'), BB)
pairs('CBB recruits intl vs CBB intl draft board (name only)', idx(rc['intl'], 'name', 'team', 'fv'), idx(intl, 'name', 'team', 'fv'), need_team=False)
pairs('CBB recruits intl vs CBB board (name only)', idx(rc['intl'], 'name', 'team', 'fv'), idx(cbb, 'name', 'team', 'fv'), need_team=False)
pairs('CBB low-division vs CBB board (name only)', LD, idx(cbb, 'name', 'team', 'fv'), need_team=False, note='name only: includes namesakes')
HB = idx(hk['board'], 'name', 'club', 'fv', lambda r: 'prov' if r.get('prov') else 'model'); HP = idx(hk['pipe'], 'name', 'team', 'fv')
FY = idx([r for r in fy if r.get('fv') is not None], 'n', 'tm', 'fv', lambda r: r.get('sub'))
pairs('NHL first-year vs hockey draft board (name only)', FY, HB, need_team=False)
pairs('NHL first-year vs hockey pipeline (name only)', FY, HP, need_team=False)
pairs('NHL mock vs hockey draft board', idx(hm['blend'], 'name', 'club', 'fv'), HB, need_team=False)
pairs('Hockey draft board vs pipeline (name only)', HB, HP, need_team=False, note='should be empty: a player is in one or the other')
# within-board duplicate names at one team
def within(label, rows, name, team):
    c = C.Counter((names.key(r[name]), names.team_key(r.get(team) or '')) for r in rows if r.get(name)); d = [k for k, v in c.items() if v > 1]
    OUT['dups'][label + ' within-board repeats'] = {'n': len(d), 'eg': d[:8]}
within('CFB board', cfb, 'name', 'team'); within('CBB board', cbb, 'name', 'team'); within('CBB lowdiv', ld, 'name', 'team'); within('Hockey board', hk['board'], 'name', 'club')
within('Soccer', sc, 'name', 'club'); within('Hockey pipe', hk['pipe'], 'name', 'team'); within('CFB portal', pt, 'name', 'from'); within('CS2', cs, 'n', 'tm')
json.dump(OUT, open(os.path.join(HERE, 'census.json'), 'w'), indent=1, default=str)

# ---------------- print
print('| board | path | N | no FV | mean | at 20 | 40+ | 50+ | 60+ | 70+ | n 50+ / 60+ / 70+ / 80 | max | prov | not whole | off mean >1 | missing inputs |')
print('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
pc = lambda x: '%.1f%%' % (100 * x)
for r in OUT['boards']:
    ms = ', '.join('%s %s' % (k, pc(v)) for k, v in r['miss'].items() if v > 0.0005)
    print('| %s | %s | %d | %d | %.1f | %s | %s | %s | %s | %s | %d / %d / %d / %d | %s | %s | %d | %s | %s |' % (r['board'], r['path'], r['n'], r['noFv'], r['mean'], pc(r['at20']), pc(r['s40']), pc(r['s50']),
          pc(r['s60']), pc(r['s70']), r['n50'], r['n60'], r['n70'], r['n80'], r['max'], pc(r['prov']), r['nonInt'], r['fvOffMean'], ms or 'none'))
print()
for k, v in OUT['dups'].items(): print(k, {a: b for a, b in v.items() if a != 'worst'}); [print('    ', w) for w in v.get('worst', [])[:6]]
print(OUT['cbb_src'], OUT['cbb_bdg'], OUT['cfb_portal_shape'], OUT['cbb_intl_overseas_n'])
