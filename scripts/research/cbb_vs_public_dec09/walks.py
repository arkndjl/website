#!/usr/bin/env python3
"""One history walk per arm, pickled for test.py (prereg.md).   python3 walks.py base|appre|appre_s|lam2|otreg"""
import os, pickle, sys, json
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cbb_games as C
import cbb_polls_hist as PH
C.bt_logs = lambda season: {}
CA = os.path.join(ROOT, 'scripts', '.cache', 'cbb', 'vs_public'); os.makedirs(CA, exist_ok=True)


def main(arm):
    games, btname, d1s, tprior, avs = C.load_all()
    assert C.bpi_cover(games) > 0.9
    P = dict(json.load(open(C.FIT))['params'])
    if arm == 'lam2':
        P['lam'] = 2.0
    if arm in ('appre', 'appre_s'):
        polls = PH.load(); f0 = {}
        orig = C.Walk.prior_feats

        def pf(self, s, t, last):
            out = orig(self, s, t, last)
            if s not in f0:
                f0[s] = PH.share_at(polls, s)[1]
            v = f0[s](t)
            out['appre'] = v ** 0.5 if arm == 'appre_s' else v
            return out
        C.Walk.prior_feats = pf
        C.PRIOR_F = C.PRIOR_F + ['appre']
    if arm == 'otreg':
        orig_add = C.Ratings.add

        def add(self, g, *a, **kw):
            if g.get('ot'):
                f = 40.0 / (40.0 + 5.0 * g['ot']); half = (g['hs'] + g['as']) / 2.0 * f
                g = dict(g, hs=half, **{'as': half})
                if g.get('poss'):
                    g['poss'] = g['poss'] * f
            return orig_add(self, g, *a, **kw)
        C.Ratings.add = add
    if arm == 'snap':
        # every solve's net rating a team (massey.py ranks them on the public systems' ranking days)
        import numpy as np
        made = []; oi, os_ = C.Ratings.__init__, C.Ratings.solve

        WS = []; ow = C.Walk.__init__

        def winit(self, *a, **kw):
            ow(self, *a, **kw); WS.append(self)
        C.Walk.__init__ = winit

        def init(self, *a, **kw):
            oi(self, *a, **kw); self.snap = []; made.append(self)

        def solve(self, day):
            r = os_(self, day)
            p0 = float(getattr(self, 'tau', self.tau0) + 2 * np.mean(self.T[:-1]))
            self.snap.append((day, (self.O + self.D).astype('float32').copy(), np.array([WS[-1].elo[t] for t in self.teams], 'float32'), p0))
            return r
        C.Ratings.__init__, C.Ratings.solve = init, solve
    W, rows = C.run_walk(P, games, tprior, btname, d1s, avs)
    if arm == 'snap':
        ss = sorted({g['season'] for g in games})
        assert len(ss) == len(made), (len(ss), len(made))
        pickle.dump({s: {'teams': R.teams, 'snap': R.snap} for s, R in zip(ss, made)}, open(os.path.join(CA, 'snap.pkl'), 'wb'))
        return
    pickle.dump({'rows': rows, 'pcoef': {s: {k: float(v) for k, v in c.items()} for s, c in W.pcoef.items()}}, open(os.path.join(CA, arm + '.pkl'), 'wb'))
    print(arm, len(rows), {s: round(c.get('appre', 0), 3) for s, c in W.pcoef.items()} if arm.startswith('appre') else '')


if __name__ == '__main__':
    main(sys.argv[1])
