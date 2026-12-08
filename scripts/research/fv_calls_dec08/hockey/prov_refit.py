"""hockey_prov_refit_pwar: the provisional (off-board CHL) fit on the shown-pWAR outcome.
  python3 prov_refit.py old   the Nov 4 fit rebuilt on the OLD outcome from today's CHL pull -> prov_old_repro.json
                              (checks the pulled cache gives the fit on file back before anything is replaced)
  python3 prov_refit.py new   the fit on the new outcome -> prov_new.json (the live file is written by
                              scripts/hockey_provisional.py --fit itself, after this is read)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', '..')))
import hockey_prospects as H
import hockey_provisional as HP
mode = sys.argv[1]
if mode == 'old':
    wt = H.war_tables
    def patched():
        W = wt()
        for S in W:
            for p in W[S].values():
                p['pwar'] = p.get('pw0', p.get('pwar')) or 0.0
        return W
    H.war_tables = patched
    H.SHORT.update({2020: 69.8, 2021: 56}); H.season_games = lambda S: H.SHORT.get(S, 82)
    H.FIT = os.path.join(HERE, 'before', 'hockey_fit.json')
    HP.FIT = os.path.join(HERE, 'prov_old_repro.json')
else:
    HP.FIT = os.path.join(HERE, 'prov_new.json')
HP.fit()
