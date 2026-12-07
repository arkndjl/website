"""T2: a backup's year in school (prereg.md). State j = no ESPN stat line in his year-j season."""
import gzip, json, os
import numpy as np
from common import load, HERE, tstat
import sys
V2 = '--line' in sys.argv or '--roster' in sys.argv
ROS = json.load(gzip.open('/tmp/fv_audit_ros.json.gz', 'rt')) if '--roster' in sys.argv else None
gp = json.load(gzip.open('/tmp/fv_audit_line.json.gz' if V2 else '/tmp/fv_audit_gp.json.gz', 'rt'))
ALLR = [r for r in load() if 2016 <= r['year'] <= 2019 and r['g'] != 'OL' and r['id'] and r['B'] is not None]
rows = ALLR
W = -0.58; CL = [2016, 2017, 2018, 2019]
def slope(v): x = np.array([r['B'] - 20 for r in v]); y = np.array([r['rfv'] - 20 for r in v]); return float((x * y).sum() / (x * x).sum())
res = {'n_rows': len(rows), 'coverage': {}}
for j in (1, 2, 3, 4):
    res['coverage'][j] = round(float(np.mean([gp.get(f"{r['id']}|{r['year'] + j - 1}", 0) > 0 for r in rows])), 3)
for j in (1, 2, 3, 4):
    rows = [r for r in ALLR if r['id'] in ROS[str(r['year'] + j - 1)]] if ROS else ALLR
    S = [r for r in rows if gp.get(f"{r['id']}|{r['year'] + j - 1}", 0) == 0]
    P = [r for r in rows if gp.get(f"{r['id']}|{r['year'] + j - 1}", 0) > 0]
    A = lambda r: max(20.0, r['B'] + (j - 2.5) * W)
    sl = {c: slope([r for r in S if r['year'] != c]) for c in CL}
    C = lambda r: 20 + sl[r['year']] * (r['B'] - 20)
    d = np.array([(A(r) - r['rfv']) ** 2 - (C(r) - r['rfv']) ** 2 for r in S])
    byc = {c: float(np.mean([(A(r) - r['rfv']) ** 2 - (C(r) - r['rfv']) ** 2 for r in S if r['year'] == c])) for c in CL}
    top = [r for r in S if r.get('comp') and r.get('cRank') and r['cRank'] <= 143]
    dt = np.array([(A(r) - r['rfv']) ** 2 - (C(r) - r['rfv']) ** 2 for r in top])
    s0 = slope([r for r in S if r['year'] <= 2017]); te = [r for r in S if r['year'] >= 2018]
    df = np.array([(A(r) - r['rfv']) ** 2 - (20 + s0 * (r['B'] - 20) - r['rfv']) ** 2 for r in te])
    def bands(v):
        o = {}
        for nm, lo, hi in (('1-41', 1, 41), ('42-143', 42, 143), ('144-400', 144, 400), ('401+', 401, 10 ** 9)):
            w = [r for r in v if r.get('comp') and r.get('cRank') and lo <= r['cRank'] <= hi]
            if w: o[nm] = {'n': len(w), 'reached': round(float(np.mean([r['rfv'] for r in w])), 1), 'B': round(float(np.mean([r['B'] for r in w])), 1), 'A': round(float(np.mean([A(r) for r in w])), 1), 'C': round(float(np.mean([C(r) for r in w])), 1),
                           'drafted': round(float(np.mean([r['drafted'] for r in w])), 3)}
        return o
    o = {'sitters': len(S), 'players': len(P), 'sitShare': round(len(S) / len(rows), 3),
         'reached': {'sitters': round(float(np.mean([r['rfv'] for r in S])), 2), 'players': round(float(np.mean([r['rfv'] for r in P])), 2)},
         'B': {'sitters': round(float(np.mean([r['B'] for r in S])), 2), 'players': round(float(np.mean([r['B'] for r in P])), 2)},
         'drafted': {'sitters': round(float(np.mean([r['drafted'] for r in S])), 3), 'players': round(float(np.mean([r['drafted'] for r in P])), 3)},
         'slopeAll': round(slope(S), 3), 'slopeByHeldClass': {c: round(v, 3) for c, v in sl.items()}, 'slopePlayers': round(slope(P), 3),
         'mseA': round(float(np.mean([(A(r) - r['rfv']) ** 2 for r in S])), 2), 'mseC': round(float(np.mean([(C(r) - r['rfv']) ** 2 for r in S])), 2), 'mseB': round(float(np.mean([(r['B'] - r['rfv']) ** 2 for r in S])), 2),
         'mseFloor': round(float(np.mean([(20 - r['rfv']) ** 2 for r in S])), 2),
         'gain': round(float(d.mean()), 3), 't': round(tstat(d), 2), 'classWins': int(sum(v > 0 for v in byc.values())), 'byClass': {c: round(v, 3) for c, v in byc.items()},
         'top143': {'n': len(top), 'gain': round(float(dt.mean()), 2), 't': round(tstat(dt), 2)},
         'forward': {'slope1617': round(s0, 3), 'n': len(te), 'gain': round(float(df.mean()), 3), 't': round(tstat(df), 2)}, 'bandsSitters': bands(S), 'bandsPlayers': bands(P)}
    o['pass'] = bool(o['t'] >= 2 and o['classWins'] >= 3 and o['top143']['gain'] >= 0 and o['forward']['gain'] > 0)
    res[f'year{j}'] = o
if ROS and '--write' in sys.argv:
    ok = [j for j in (1, 2, 3, 4) if res[f'year{j}']['pass']]
    frag = {'slope': {str(j): res[f'year{j}']['slopeAll'] for j in ok}, 'classes': [2016, 2019], 'state': 'on an ESPN roster, no stat line that season; non-OL signees',
            'test': {str(j): {k: res[f'year{j}'][k] for k in ('sitters', 'mseA', 'mseC', 't', 'classWins', 'top143', 'forward')} for j in (1, 2, 3)}}
    json.dump(frag, open(os.path.join(HERE, 'years_fit.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))
out = os.path.join(HERE, 'results.json'); R = json.load(open(out)) if os.path.exists(out) else {}
R['T2_backup_years_roster' if ROS else 'T2_backup_years_line' if V2 else 'T2_backup_years_void_gamesPlayed'] = res; json.dump(R, open(out, 'w'), indent=1)
