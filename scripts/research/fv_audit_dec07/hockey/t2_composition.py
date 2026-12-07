"""T2 follow-up (after the run; description only, no gate): which leagues the tested `ojr` column holds. is_pro() is
the .38 tier cut, so the column as run is every league under the pro cut outside the CHL and NCAA: junior A, the USHL,
European junior, and also second-tier pro (ECHL, HockeyAllsvenskan, Mestis). Split shown; the gate result stands for
the column as run."""
import json, os, sys
from collections import Counter
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
W, rows, sc, tr, y, cls = load()
F, p0 = draft_oof(tr, y, cls)
LOWPRO = {'ECHL', 'HockeyAllsvenskan', 'Mestis', 'Czechia2', 'Slovakia', 'DEL2', 'Austria', 'ICEHL', 'Norway', 'Denmark', 'HockeyEttan', 'Sweden-2', 'Finland-2', 'CzRep-2', 'EBEL', 'Allsvenskan'}
out = {}
for k in (2, 3, 4):
    sub, Fk, yk, ck, pk = stage_oof(tr, y, cls, p0, sc, k)
    lab = []
    for r in sub:
        q = r['post'].get(k); l = H.canon(q['lg']) if q else None
        o = bool(l) and l not in ('NHL', 'AHL') and not H.is_pro(l) and l not in H.CHL and H.group_of(l) != 'ncaa'
        lab.append(None if not o else 'second-tier pro' if (l in LOWPRO or q['lg'] in LOWPRO) else 'junior')
    c = Counter(H.canon(r['post'][k]['lg']) for r, a in zip(sub, lab) if a)
    print('k', k, c.most_common(14))
    table(f'k{k} ojr split', lab, pk, yk, ck, out, order=['junior', 'second-tier pro'], minn=5)
    out[f'k{k} leagues'] = c.most_common(20)
json.dump(out, open(os.path.join(HERE, 't2_composition.json'), 'w'), indent=1)
