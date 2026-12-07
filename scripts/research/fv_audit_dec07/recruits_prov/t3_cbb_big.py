"""T3: CBB recruit FV, big x rank (prereg.md)."""
import sys, os, json
sys.argv.append('--offline')
from common import HERE, tstat
import numpy as np
import cbb_recruit_fit as C
H = C.history(); smap = C.slug_map(H); teams = H['teams']
for r in H['recruits']:
    if (r.get('x') or {}).get('hs'): C.HS_BY[r['cls']][r['x']['hs']] += 1
rows = [r for r in H['recruits'] if r['cls'] in C.TRAIN + C.FORWARD]
for r in rows: r['ts'] = float(r['rfv'] - 20)
F, ref = C.frame(rows, smap, teams)
for f in F: f['big_lrk'] = f['big'] * f['lrk']
cls = np.array([r['cls'] for r in rows]); ts = np.array([r['ts'] for r in rows]); tr = np.isin(cls, C.TRAIN)
Ftr = [F[i] for i in np.where(tr)[0]]; Ffw = [F[i] for i in np.where(~tr)[0]]
A = (['lrk', 'old'], ['lrk']); Cc = (['lrk', 'old', 'big', 'big_lrk'], ['lrk', 'big', 'big_lrk'])
EA = C.cv(Ftr, ts[tr], cls[tr], *A, C.TRAIN)[2]; EC = C.cv(Ftr, ts[tr], cls[tr], *Cc, C.TRAIN)[2]
y = ts[tr]; c = cls[tr]; d = (EA - y) ** 2 - (EC - y) ** 2
g = [float(d[c == k].mean()) for k in C.TRAIN]
rk = np.array([r['rk'] or 999 for r in rows])[tr]; big = np.array([f['big'] for f in Ftr]) == 1
top = rk <= 10; gt = [float(d[(c == k) & top].mean()) for k in C.TRAIN]
fa = C.Hurdle(*A).fit(Ftr, y).ets(Ffw); fc = C.Hurdle(*Cc).fit(Ftr, y).ets(Ffw); yf = ts[~tr]; df = (fa - yf) ** 2 - (fc - yf) ** 2
res = {'n': int(tr.sum()), 'mseA': round(float(((EA - y) ** 2).mean()), 3), 'mseC': round(float(((EC - y) ** 2).mean()), 3), 'perClassGain': [round(x, 3) for x in g], 't': round(tstat(g), 2), 'won': f"{sum(x > 0 for x in g)}/8",
       'top10': {'n': int(top.sum()), 'gain': round(float(np.mean(gt)), 2), 't': round(tstat(gt), 2)},
       'forward': {'n': int((~tr).sum()), 'mseA': round(float(((fa - yf) ** 2).mean()), 3), 'mseC': round(float(((fc - yf) ** 2).mean()), 3), 'gain': round(float(df.mean()), 3), 't_player': round(tstat(df), 2)},
       'bigs26_100': {'n': int((big & (rk > 25) & (rk <= 100)).sum()), 'reached': round(float(20 + y[big & (rk > 25) & (rk <= 100)].mean()), 1), 'A': round(float(20 + EA[big & (rk > 25) & (rk <= 100)].mean()), 1), 'C': round(float(20 + EC[big & (rk > 25) & (rk <= 100)].mean()), 1)}}
rkf = np.array([r['rk'] or 999 for r in rows])[~tr]; bf = np.array([f['big'] for f in Ffw]) == 1; m = bf & (rkf > 25) & (rkf <= 100)
res['forward']['bigs26_100'] = {'n': int(m.sum()), 'reached': round(float(20 + yf[m].mean()), 1), 'A': round(float(20 + fa[m].mean()), 1), 'C': round(float(20 + fc[m].mean()), 1)}
res['pass'] = bool(res['t'] >= 2 and sum(x > 0 for x in g) >= 6 and res['top10']['gain'] >= 0 and res['forward']['gain'] > 0)
print(json.dumps(res, indent=1))
out = os.path.join(HERE, 'results.json'); R = json.load(open(out)); R['T3_cbb_big_rank'] = res; json.dump(R, open(out, 'w'), indent=1)
