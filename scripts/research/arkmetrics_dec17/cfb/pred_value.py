#!/usr/bin/env python3
"""A1 (prereg.md): reliability weights by position in the predictive player value, on the Nov 24 harness as it stands.

    node scripts/research/metric_audit_nov24/cfb/export.mjs      # rows (PFN impact pages, ESPN results; no CFBD, no 2026)
    python3 scripts/research/arkmetrics_dec17/cfb/pred_value.py  -> res_pred_value.json
A2 and A3 (recruiting pedigree) were registered and not run: see README.md."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'metric_audit_nov24', 'cfb'))
import harness as H   # noqa: E402

val = H.M['cwar']
base, sqB = H.predict(val, 7, H.PAIRS)


def rho(train):
    """slope of next season's z on this season's z by position (exposure .4+ next season), on the training pairs"""
    xy = {}
    for n in train:
        for pid, r in H.R[n].items():
            if r['pos'] in H.P7 and pid in H.R[n + 1] and H.R[n + 1][pid]['sh'] >= .4:
                xy.setdefault(r['pos'], []).append((r['z'], H.R[n + 1][pid]['z']))
    out = {}
    for g, v in xy.items():
        x = np.array([a for a, _ in v]); y = np.array([b for _, b in v])
        out[g] = float(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())
    return out


RH = {n: rho([m for m in H.PAIRS if m != n]) for n in H.PAIRS}
pv = lambda n0: (lambda n, pid: H.CWAR_V[H.g_(pid)] + H.SAV_W[H.g_(pid)] * RH[n0].get(H.g_(pid), 1.0) * H.R[n][pid]['z'])  # noqa: E731
o, sq = H.predict(val, 7, H.PAIRS, pval_for=pv)
t = H.paired(sqB, sq)
ok = bool(t['p'] < .05 and int(t['seasonsBetter'][0]) >= 5 and o['playerRwithinPos'] >= base['playerRwithinPos'] - .01)
out = {'base': {'teamOOS': base['teamOOS'], 'ci': base['teamOOSCI'], 'playerR': base['playerR'], 'playerRwithinPos': base['playerRwithinPos'], 'n': base['n'], 'nPlayers': base['nPlayers'], 'bySeason': base['bySeason']},
       'A1': {'teamOOS': o['teamOOS'], 'ci': o['teamOOSCI'], 'playerR': o['playerR'], 'playerRwithinPos': o['playerRwithinPos'], 'bySeason': o['bySeason'],
              'rho': {str(k): {g: round(x, 3) for g, x in v.items()} for k, v in RH.items()}, **t, 'pass': ok}}
json.dump(out, open(os.path.join(HERE, 'res_pred_value.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
