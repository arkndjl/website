"""T2 pull: ESPN games played (stat line) for the 2016-19 non-OL signees in their years 1-4. Cache in /tmp."""
import gzip, json, os, sys, time
from common import load, ROOT
import cfb_recruit_fit as R
R.CACHE = '/tmp/fv_audit_gp_cache'; os.makedirs(R.CACHE, exist_ok=True)
rows = [r for r in load() if 2016 <= r['year'] <= 2019 and r['g'] != 'OL' and r['id']]
jobs = [(r['id'], r['year'] + j - 1) for r in rows for j in (1, 2, 3, 4)]
print('jobs', len(jobs), flush=True); t0 = time.time(); out = {}
N = 4000
for i in range(0, len(jobs), N):
    ch = jobs[i:i + N]; gp = R.pmap(lambda x: R.games_played(x[1], x[0]), ch, n=10)
    for (a, s), g in zip(ch, gp): out[f'{a}|{s}'] = g
    print(i + len(ch), round(time.time() - t0), flush=True)
    json.dump(out, gzip.open('/tmp/fv_audit_gp.json.gz', 'wt'))
