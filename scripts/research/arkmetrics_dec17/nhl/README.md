# ARKMETRICS audit, NHL and hockey prospects (Dec 17 2026)

`prereg.md` was committed before anything was scored. Outcomes end at 2025-26; the 2026-27 season file is never opened.

## Run

```
python3 scripts/research/arkmetrics_dec17/nhl/warm.py     # MoneyPuck summaries 2008-26, club-stats team split (scripts/.cache/nhl/)
python3 scripts/research/arkmetrics_dec17/nhl/score.py    # player level: rescore and the seven candidates -> player.json
python3 scripts/research/arkmetrics_dec17/nhl/team.py     # team level, guard, sides -> team.json
python3 scripts/research/arkmetrics_dec17/nhl/pack.py     # -> results.json
python3 scripts/research/arkmetrics_dec17/nhl/score.py --ship   # refit the passing forms on every row -> data/nhl_pwar_cal.json
```

After `--ship` the season files 2009-2026 were recalibrated from their stored raw pWAR (`P.calibrate`), and
`python3 scripts/nhl_public_research.py` was rerun.

## Inventory

| metric | kind | level | written by | file | held-out number |
|---|---|---|---|---|---|
| WAR (WAR/84 its pace, GAR/60 its rate) | descriptive | player | scripts/nhl_players.py | static/data/nhl-war/&lt;season&gt;.json `war` | same-season team goal differential R2 .978 (metric_audit_nov24) |
| Off / Def goals (`go`, `gd`) | descriptive | player | scripts/nhl_players.py | same files | team offense .989, team defense .985 (results.json `sides`) |
| HPM (`hpm`, `ho`, `hd`) | predictive | player | scripts/nhl_players.py | same files | next-season team R2 .402 (`team`) |
| pWAR (pWAR/84) | predictive | player | `calibrate()` in nhl_players.py, data/nhl_pwar_cal.json | same files `pwar` | skaters r .591 on next season's WAR a 60, team R2 .407; goalies r .151 |
| Marcel WAR | predictive | player | scripts/player_pctl.py (projections tab prior) | static/data/pctl-nhl.json | skaters r .542, goalies .195 |
| mWAR/1k | predictive | player | scripts/nhl_breakout.py | static/data/next-up/nhl.json | none of its own |
| GSAx, GSAx a 60 | descriptive | goalie | scripts/nhl_players.py | season files | carries r .113 to next season |
| GSAx/GP (goalies tab) | predictive | goalie | scripts/nhl_games.py | data/nhl_games.json | inside the game model only |
| 3Y, IN 3Y | predictive | player | scripts/nhl_players.py (fit data/nhl_proj_fit.json) | season files `p3` | three-season RMSE 2.455 against 2.617 (data/nhl_proj_fit.json) |
| OVR, team OVR | predictive | player, team | scripts/ovr.py | data/ovr/nhl.json | value r .558; team R2 .522 (research/ovr_research.json) |
| xAAV, xTerm, Surplus | predictive | player | scripts/xaav.py, scripts/payrolls.py | static/data/xaav-nhl.json, data/payrolls/nhl.json | forward miss .836% of the cap; surplus MAE .0686 to .0662 |
| NHLe, NHLe+ | descriptive | prospect | scripts/hockey_prospects.py | data/hockey.json | league factors in data/hockey_nhle.json |
| FV, NHL%, Reg%, Star% | predictive | prospect | scripts/hockey_prospects.py | data/hockey.json | class-out MSE 85.64 against the draft slot's 89.72 |
| ARK Ranking, season odds | predictive | team | scripts/nhl_games.py | data/nhl_games.json | log loss .6677 against SRS .6765; game model .6610 against MoneyPuck .6637 |

## Rescore (no gate)

Next-season WAR a 60, weighted by next-season minutes, calibration coefficients fit without the scored season.

| | skaters r | F | D | goalies | next-season team R2 |
|---|---|---|---|---|---|
| pWAR, Dec 17 form | .591 | .570 | .441 | .151 | .407 |
| pWAR, Nov 28 form (the board before) | .580 | .555 | .430 | .151 | .388 |
| raw HPM over replacement (`pw0`) | .498 | .445 | .363 | .157 | .402 |
| Marcel WAR | .542 | .505 | .400 | .195 | .364 |
| MoneyPuck game score a 60 | .530 | .493 | .373 | | .372 |
| points a 60 | .494 | .451 | .317 | | |
| WAR a 60 | .475 | .424 | .300 | .113 | .266 |

10,023 skater pairs, 1,076 goalie pairs, 524 team-seasons. The team lead of pWAR over raw HPM (.407 to .402) is inside the interval.

## Tests (family of seven, Holm)

Pass rule: paired t <= -2 leaving a season out, t <= -2 on the time split (fit 2010-16, test 2017-25), most seasons won, slope .8 to 1.2, Holm p < .05.

| candidate | group | t | split t | seasons won | weighted MSE | result |
|---|---|---|---|---|---|---|
| S1 game score | F | -3.92 | -0.84 | 16 of 16 | .004201 to .004157 | fail (split) |
| S1 game score | D | -3.15 | -2.69 | 13 of 16 | .002741 to .002708 | pass, shipped |
| S2 on-ice shot attempts | F | -5.96 | -5.12 | 14 of 16 | .004201 to .004100 | pass, shipped |
| S2 on-ice shot attempts | D | -2.73 | -2.34 | 13 of 16 | .002741 to .002714 | pass alone; on top of game score -2.45, split -1.47, not shipped |
| S3 own credit and team share | F | -0.38 | 3.09 | 10 of 16 | .004201 to .004199 | fail |
| S3 own credit and team share | D | -1.18 | -0.75 | 11 of 16 | .002741 to .002736 | fail |
| G1 long window | G | -1.88 | -1.93 | 11 of 16 | .003044 to .002991 | fail |
| G2 shot danger | G | -1.66 | -1.23 | 13 of 16 | .003044 to .002997 | fail |
| G3 team in net | G | -1.09 | -1.24 | 11 of 16 | .003044 to .003029 | fail |
| G4 strength state | G | -1.58 | -2.05 | 12 of 16 | .003044 to .003003 | fail |

Guard: the shipped form against the Nov 28 form on next season's teams, R2 .388 to .407, t 3.11, 12 of 17 season pairs.

## Shipped

`XCOMPS` in scripts/nhl_players.py (`cf`, `ca`, `gs`), the calibration in data/nhl_pwar_cal.json, season files 2009-2026.
The 2026-27 file takes the form on the next nhl.yml run. `_logs()` in scripts/nhl_data.py reads the stats API on the
query form it still answers.

## Not run

OVR's NHL refit, the hockey FV refit, the projections tab's prior, the award odds' rate, and the backup grade on the
calibrated pWAR: each is in handoff.json under `rerun` or `retests` with its command.
