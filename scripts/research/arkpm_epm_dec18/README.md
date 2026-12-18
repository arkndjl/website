# Result (Dec 18 2026)

`python3 scripts/research/arkpm_epm_dec18/test.py` -> `data/arkpm_epm_research.json`. Live pARKPM: held-out player RMSE
against next season's ARKPM 1.2039, next-season team net R2 .6765 (nine pairs). Nothing passed, nothing ships.

| test | pick (offense / defense) | player RMSE | t | seasons better | team R2 | P(better) |
|---|---|---|---|---|---|---|
| skills term | .25 to .5 / 0 | 1.2016 | -1.17 | 10 of 15 | .6730 | .06 |
| skills term, age in the percentages | .25 to .5 / 0 | 1.2013 | -1.32 | 11 | .6732 | .12 |
| straight blend with SPM(skills) | .1 / .2 | 1.1939 | -3.56 | 12 | .6634 | .02 |

Each stat does keep a memory of its own, which is the premise of EPM's Estimated Skills: picked on next season's value,
three-point percentage wants last season at .85 of this one and 210 attempts of padding (error .0484 to .0431 against the
1 / .35 / .1 and 200 minutes pARKPM gives everything), free throw percentage .7 and 52 attempts, steals .7 and 400
minutes, while the shot mix wants almost nothing but this season (three-point and two-point attempts .2 and 100 minutes).
Run through a plus-minus formula and added to pARKPM, the difference moved the offensive side a little toward next
season's ARKPM, never the defensive side, and the teams those players made up were rated worse in six of nine pairs. It
is the result three-point luck gave on Dec 17 and every RAPM blend has given: closer to our own target, no closer to the
team. Half of ARKPM is DARKO's DPM, which is already built on stat-by-stat projections.

Sources for the method: dunksandthrees.com/about/epm (the site's own page), Taylor Snarr's release threads of February 2020
and October 2024 on X, and the secondary explainers that repeat them. None gives
a weight, a decay, a ridge penalty or the luck adjustment's form. The decayed RAPM with a forward-looking prior and its home court and rubber band controls
was built next, on ESPN stints (`scripts/research/arkpm_rapm_dec18/`), and failed. The tracking defense SPM stays untested
as such (hustle and matchup terms failed on D-ARKPM Nov 19). Retest `arkpm_epm_skills`.
