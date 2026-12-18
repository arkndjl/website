# Result (Dec 18 2026)

`python3 scripts/research/arkpm_ideas_dec18/test.py` -> `data/arkpm_ideas_research.json`. Live pARKPM: held-out player RMSE
against next season's ARKPM 1.2115, next-season team net R2 .6742 (nine pairs). Nothing passed, nothing ships.

| test | pick (o / d or coefficients) | player RMSE | t | seasons better | team R2 | P(better) |
|---|---|---|---|---|---|---|
| LEBRON blend | .1-.2 / .2 | 1.2018 | -4.72 | 14 of 15 | .6745 | .58 |
| xpmhoops blend | .1 / .1 or 0 | 1.2085 | -2.32 | 12 of 15 | .6712 | .09 |
| draft slot + experience | -.15 per -ln pick, +.43 per ln(1 + seasons) | 1.2085 | -1.93 | 12 | .6602 | 0 |
| aging past 34 | -.12 a year past 33 | 1.2103 | -1.49 | 11 | .6745 | .58 |
| role mean by position | guard -.07 / center +.60 / forward +1.80 x K factor | 1.2076 | -2.45 | 10 | .6673 | 0 |

LEBRON moves pARKPM toward next season's ARKPM by more than anything tried here, and the teams those players make up
next season are rated no better. The draft and position terms chase our own target and cost the team test outright.
Live pARKPM's miss by age (next ARKPM minus pARKPM): under 27 +.07, 27-30 -.06, 31-33 -.16, 34 and over -.32, so the
aging curve is soft on older players, as xpmhoops says of theirs, though the term that fixes it barely moves either test.
Not tried: shooting luck taken out of on-court results and lineup redundancy, both of which need possession-level
play-by-play the site does not parse. Retest `arkpm_lebron_xpmhoops_blend` with 2026-27.
