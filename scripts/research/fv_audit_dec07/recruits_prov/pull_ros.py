"""T2: ESPN season rosters 2016-22 (the calls of rosters() in scripts/cfb_recruit_fit.py, tolerant of a row with no
athlete ref), cached in /tmp."""
import gzip, json, os, re, time
from common import ROOT
import cfb_recruit_fit as R
R.CACHE = '/tmp/fv_audit_gp_cache'
out = {}; t0 = time.time()
for s in range(2016, 2023):
    ros = {}
    for g in (80, 81):
        d = R.get(f'{R.CORE}/seasons/{s}/types/2/groups/{g}/teams?limit=400') or {}
        tids = [re.search(r'/teams/(\d+)', x['$ref']).group(1) for x in d.get('items', [])]
        for tid, d2 in zip(tids, R.pmap(lambda t: R.get(f'{R.CORE}/seasons/{s}/teams/{t}/athletes?limit=400'), tids, n=10)):
            for x in (d2 or {}).get('items', []):
                m = re.search(r'/athletes/(\d+)', x.get('$ref') or '')
                if m: ros[m.group(1)] = tid
    out[s] = ros; print(s, len(ros), len(set(ros.values())), round(time.time() - t0), flush=True)
json.dump(out, gzip.open('/tmp/fv_audit_ros.json.gz', 'wt'))
