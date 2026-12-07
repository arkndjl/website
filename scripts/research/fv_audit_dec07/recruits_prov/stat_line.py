"""T2: a stat line = any nonzero stat in the cached ESPN season response (pull_gp.py's cache). Writes /tmp/fv_audit_line.json.gz."""
import gzip, hashlib, json, os
from common import load
rows = [r for r in load() if 2016 <= r['year'] <= 2019 and r['g'] != 'OL' and r['id']]
out = {}
for r in rows:
    for j in range(4):
        s = r['year'] + j
        u = f"https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/seasons/{s}/types/2/athletes/{r['id']}/statistics"
        f = '/tmp/fv_audit_gp_cache/' + hashlib.sha1(u.encode()).hexdigest() + '.json'; v = 0
        if os.path.exists(f):
            d = json.load(open(f))
            if d: v = int(any((st.get('value') or 0) != 0 for c in (d.get('splits') or {}).get('categories', []) for st in c.get('stats', [])))
        out[f"{r['id']}|{s}"] = v
json.dump(out, gzip.open('/tmp/fv_audit_line.json.gz', 'wt'))
print('rows', len(rows), 'lines', sum(out.values()))
