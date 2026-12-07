"""Not a test: the live fit rerun with the outcome on the pWAR the site shows (calibrated, Nov 28) in place of raw pw0.
Run against a /tmp copy of the tree so nothing live is written:  python3 refit_shown_pwar.py /tmp/hp_base"""
import sys, os
T = sys.argv[1]; sys.path.insert(0, os.path.join(T, 'scripts'))
import hockey_prospects as H
assert H.ROOT == T, H.ROOT
wt = H.war_tables
def patched():
    W = wt()
    for S in W:
        for p in W[S].values():
            p['pw0'] = p.get('pwar') or 0.0
    return W
H.war_tables = patched
H.fit(frozen=True)
