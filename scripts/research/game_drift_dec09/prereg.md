# Game input drift, NFL and NBA (Dec 9 2026; retest game_input_drift_gate)

Written before any held-out number below was looked at.

1. Drift check (no outcomes): `nba.py` and `nfl.py` walk the committed history and this season with the fit's params and
   print each input's mean and sd by season (NBA also Oct 15 to Dec 9 only). A finding is an input whose live mean sits
   half an sd or more off the history seasons, or one served through a stand-in the fit never saw. `served.py` reads the
   NFL page's own projections from the data file's git history (the last commit before each kickoff) and sets them beside
   the same games rebuilt the way the fit builds them.
2. NBA home court (asked because the model's mean margin ran .3 to .5 above the close in 2025, 2026 and this season):
   one test, `home.py`. The margin weights are fit as now (least squares, walk forward on every season before), with
   seasons weighted 0.5 ^ (age / h), h in {1, 2, 3, 5} seasons, h picked on 2015-21 margin MAE; then 2022-26 margin MAE
   against the shipped pooled fit, paired t by game. Ships only at t <= -2 held out and better on 2015-21. 2026-27 is
   not fit on or scored.
