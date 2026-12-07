"""CBB recruit FV calibration (diagnostic): the shipped hurdle (P: rank + old; value: rank), classes held out
(2009-16) and forward (2017-18 fit on 2009-16), against realized FV and against the season-end board grade of the
freshman season (scripts/data/cbb_y1fv_rows.json.gz). Nothing is written outside this folder."""
import sys, os, json, gzip, collections
sys.argv.append('--offline')
from common import ROOT, HERE, tstat
import numpy as np
import cbb_recruit_fit as C
H = C.history()
for r in H['recruits']:
    if (r.get('x') or {}).get('hs'): C.HS_BY[r['cls']][r['x']['hs']] += 1
smap = C.slug_map(H); teams = H['teams']
rows = [r for r in H['recruits'] if r['cls'] in C.TRAIN + C.FORWARD]
for r in rows: r['ts'] = float(r['rfv'] - 20)
F, ref = C.frame(rows, smap, teams)
cls = np.array([r['cls'] for r in rows]); ts = np.array([r['ts'] for r in rows]); tr = np.isin(cls, C.TRAIN)
cp, cv_ = ['lrk', 'old'], ['lrk']
Ftr = [F[i] for i in np.where(tr)[0]]
P, MU, E = C.cv(Ftr, ts[tr], cls[tr], cp, cv_, C.TRAIN)
M = C.Hurdle(cp, cv_).fit(Ftr, ts[tr])
Ef = M.ets([F[i] for i in np.where(~tr)[0]])
pred = np.zeros(len(rows)); pred[tr] = 20 + E; pred[~tr] = 20 + Ef
y1 = {(c, k): v for c, k, v in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cbb_y1fv_rows.json.gz'), 'rt'))['rows']}
for r, p, f in zip(rows, pred, F):
    r['p'] = float(p); r['y1'] = y1.get((r['cls'], r.get('key'))); r['g'] = C.pos_group(r['pos']); r['oldf'] = f['old']; r['intl'] = f['intl']; r['nsvc'] = len([v for v in (r.get('svc') or {}).values() if v])
def band(r):
    k = r['rk'] or 999
    return '001-5' if k <= 5 else '006-10' if k <= 10 else '011-25' if k <= 25 else '026-50' if k <= 50 else '051-100' if k <= 100 else '101-200' if k <= 200 else '201+'
def table(name, fn, sel):
    g = collections.defaultdict(list)
    for r in sel: g[fn(r)].append(r)
    out = {}
    print('\n##', name); print(f"{'cell':16s} {'n':>5s} {'given':>6s} {'reach':>6s} {'bias t':>7s} {'40+':>5s} {'50+':>5s} | {'nY1':>4s} {'Y1 board':>8s} {'given':>6s} {'reach':>6s}")
    for k in sorted(g):
        v = g[k]; d = [np.mean([r['p'] - r['rfv'] for r in v if r['cls'] == c]) for c in sorted({r['cls'] for r in v}) if sum(r['cls'] == c for r in v) >= 3]
        w = [r for r in v if r['y1'] is not None]
        o = {'n': len(v), 'given': round(float(np.mean([r['p'] for r in v])), 1), 'reached': round(float(np.mean([r['rfv'] for r in v])), 1), 't': round(tstat(d), 2) if len(d) >= 4 else None,
             'r40': round(float(np.mean([r['rfv'] >= 40 for r in v])), 3), 'r50': round(float(np.mean([r['rfv'] >= 50 for r in v])), 3),
             'nY1': len(w), 'y1board': round(float(np.mean([r['y1'] for r in w])), 1) if w else None, 'givenY1': round(float(np.mean([r['p'] for r in w])), 1) if w else None, 'reachedY1': round(float(np.mean([r['rfv'] for r in w])), 1) if w else None}
        out[k] = o
        print(f"{k:16s} {o['n']:5d} {o['given']:6.1f} {o['reached']:6.1f} {str(o['t']):>7s} {o['r40']:5.3f} {o['r50']:5.3f} | {o['nY1']:4d} {str(o['y1board']):>8s} {str(o['givenY1']):>6s} {str(o['reachedY1']):>6s}")
    return out
T = [r for r in rows if r['cls'] in C.TRAIN]; Fw = [r for r in rows if r['cls'] in C.FORWARD]
R = {}
R['rank band (2009-16 held out)'] = table('rank band (2009-16 held out)', band, T)
R['rank band (2017-18 forward, careers running)'] = table('rank band (2017-18 forward, careers running)', band, Fw)
R['position'] = table('position (2009-16)', lambda r: r['g'], T)
R['position x band'] = table('position x top 25 / 26-100 / 101+', lambda r: r['g'] + ' ' + ('001-25' if (r['rk'] or 999) <= 25 else '026-100' if (r['rk'] or 999) <= 100 else '101+'), T)
R['services'] = table('services ranking him', lambda r: str(min(r['nsvc'], 3)), T)
R['old'] = table('old for the class (flag; mean imputed when unknown)', lambda r: 'old' if r['oldf'] >= .99 else 'young' if r['oldf'] <= .01 else 'unknown', T)
R['intl'] = table('from abroad', lambda r: str(int(r['intl'])), T)
R['class'] = table('class', lambda r: str(r['cls']), rows)
json.dump(R, open(os.path.join(HERE, 'calib_cbb.json'), 'w'), indent=1)
