#!/usr/bin/env python3
"""Round 8 (prereg.md): the surrogate only in the model that reads the season in progress. -> round8.json"""
import json, os, pickle
from multiprocessing import Pool
import round4 as R4, round3 as R3, stage as G, confirm as CF
E, D = pickle.load(open('/tmp/r3.pkl', 'rb')); D0 = {k: D[k] for k in ('cal', 'fwd')}


def one(e): c = R3.chain(D, 'base', *e); return c, CF.headline(D0, c[0])


if __name__ == '__main__':
    with Pool(2) as p: (b, hb), (c, hc) = p.map(one, [E['base'], (E['base'][0], E['S1'][1])])
    o = {nm: {f'june{n}': R3.eleven(G.compare(R3.A, D0, x, y, R4.TOPS), 'june', n) for n in R4.TOPS} for nm, x, y in (('own', c, b), ('served', (c[0], hc), (b[0], hb)))}
    o['fresh'] = {k: v for k, v in CF.fresh(D, c, b).items() if k.startswith('june')}; o['top5'] = R4.top5(c, hc, D0); print(json.dumps(o, indent=1)); json.dump(o, open(os.path.join(G.HERE, 'round8.json'), 'w'), indent=1)
