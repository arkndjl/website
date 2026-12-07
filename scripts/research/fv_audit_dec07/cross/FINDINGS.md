# FV audit, Dec 7 2026: cross-sport layer

Area: scripts/research/fv_audit_dec07/cross/. No model was changed and no driver was tested here. Everything below is a
census of today's files, an inventory of the fit files, the scorecards read side by side, and the cross-sport matrix.
Scripts: `census.py` (-> census.json), `ladder.py` (-> ladder.json), `scorecards.py` (-> scorecards.json), `inventory.py`
(prints the raw material for the stale table). Lockbox outcomes were not read.

## The findings with size, first

1. The hockey board's scorecard is gone from the live fit. `data/hockey_fit.json` (dated Nov 28) has no `scorecard` key,
   so the `fvcard sport="hockey"` window on the hockey prospects page draws nothing. A full `hockey_prospects.py --fit`
   writes the file without the key (only `--scorecard` adds it), so the Nov 28 refit most likely dropped it (the
   checkout has one commit, so the history could not be read). Rebuilt from
   the frozen rows into this folder: 2,541 picks, slope .997, mean miss 0.0. `ship.patch` makes the fit write it every time.
2. 514 of the 634 rows on NHL > rookies > first-year have no FV (81%). The Dec 6 rule is that everyone shown has one.
   186 are 2027-class CHL rookies, most of whom the provisional model already grades below its display line of 22
   (it grades 715 and shows 112), 169 are 2028 and 2029 class players no model grades, and 157 are overage and
   undrafted (2023 to 2026 classes; 54 of the rows without a grade are in the AHL). One row has a birth date that
   makes him 0.56 years old (Jackson Beggs, WHL, shown as the 2044 class).
3. `data/fv_scale.json` (Nov 26) no longer matches the tables it is fit from. Recomputed without writing
   (`fv_scale.compute()`): hockey K 54.76 to 55.49 and T 73.86 to 74.75, soccer K 64.85 to 63.65 and T 71.8 to 68.8.
   On today's boards the soccer change moves Lamine Yamal from 78 to 80, and the hockey change moves about six pipeline
   headlines down a point (McKenna 79 to 78). No workflow runs `fv_scale.py --fit`.
4. No prospect or recruit FV fit is on a schedule except CS2 (monthly in cs2.yml) and the CBB board attenuation
   (`cbb_boards`, July). `scripts/refit.py` says so in a comment. Table below.
5. One player sits on both the 2027 hockey draft board and the pipeline: Adam Nemec, Brantford (OHL), provisional 23 on
   the draft board and 33 in the pipeline as Ottawa's 2026 pick 72. The provisional pool is not checked against picks.
6. Five CFB specialists are listed twice, once as K and once as P, with different grades (Nolan Hauser, Clemson: K 47,
   P 33; Ethan Schwartz, UNLV: P 38, K 34; Ian Kelly, Charlotte; Stewart McDonald, Missouri State; Aeron Burrell, UNC).
7. The CS2 prospect FV is on a different kind of scale from every other board: `fv_of` in cs2_players.py is
   50 + 10 x (projection - tier-1 mean) / tier-1 SD, a z-score against the current tier-1 pool, not the mean of outcome
   odds on a rarity ladder. It has no scorecard, no entry in data/fv_scale.json and no outcome tiers. Today no CS2
   prospect is at 50 or above and 3 of 416 are at 40 or above.
8. The low-division CBB board carries no information in its FV column: all 5,012 rows are 20 (highest mean 20.08).

## Census (today's files, Dec 7)

`at 20` is the share with a headline of 20. `prov` is the share carrying the provisional path or tag. Missing inputs are
shares of rows. CFB recruit rows carry `xfv` (decimals by design), every other board a whole number.

| board | path | N | no FV | mean | at 20 | 40+ | 50+ | 60+ | 70+ | n at 50+ / 60+ / 70+ | max | prov | inputs missing |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CFB board | all | 29,214 | 0 | 22.1 | 21.5% | 1.1% | 0.2% | 0.0% | 0.0% | 73 / 12 / 2 | 78 | 58.0% | age (exact) 96.8%, age (any) 0.1%, ht 0.6%, wt 1.1%, snaps 62.2%, grade (pfn) 59.3%, cls 0.1% |
| CFB board | model (PFN line) | 12,278 | 0 | 22.6 | 34.0% | 2.6% | 0.6% | 0.1% | 0.0% | 72 / 12 / 2 | 78 | 0.0% | age (exact) 92.4%, age (any) 0.2%, ht 0.5%, wt 0.8%, snaps 10.1%, grade (pfn) 3.2%, cls 0.2% |
| CFB board | espn backup hurdle | 16,936 | 0 | 21.7 | 12.4% | 0.0% | 0.0% | 0.0% | 0.0% | 1 / 0 / 0 | 51 | 100.0% | age (exact) 100.0%, ht 0.8%, wt 1.4%, snaps 100.0%, grade (pfn) 100.0% |
| CFB board | FCS | 13,713 | 0 | 21.4 | 23.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 46 | 60.5% | age (exact) 98.6%, age (any) 0.2%, ht 0.9%, wt 2.0%, snaps 66.3%, grade (pfn) 60.6%, cls 0.2% |
| CFB board | carried (stale row) | 1,885 | 0 | 21.8 | 27.1% | 0.1% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 48 | 0.0% | age (exact) 98.4%, age (any) 0.9%, ht 1.3%, wt 1.9%, snaps 11.1%, grade (pfn) 0.9%, cls 0.9% |
| CFB board | draft eligible | 14,052 | 0 | 21.5 | 44.5% | 1.4% | 0.3% | 0.1% | 0.0% | 46 / 7 / 2 | 78 | 40.9% | age (exact) 94.4%, ht 0.2%, wt 0.5%, snaps 46.6%, grade (pfn) 42.8% |
| CFB board | K / P | 1,240 | 0 | 24.0 | 15.7% | 3.2% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 47 | 71.2% | age (exact) 100.0%, ht 0.3%, wt 1.1%, snaps 100.0%, grade (pfn) 100.0% |
| CFB recruits | class 2027 | 2,724 | 0 | 21.5 | 14.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 37.6 | 0.0% | age 89.6%, wt 0.1%, rank 89.0%, team 3.3% |
| CFB recruits | class 2027 fvOn (if on the field) | 2,724 | 0 | 23.6 | 0.0% | 0.2% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 43.3 | 0.0% | age 89.6%, wt 0.1%, rank 89.0%, team 3.3% |
| CFB recruits | class 2028 | 999 | 0 | 21.9 | 2.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 31.9 | 0.0% | age 85.1%, ht 0.1%, wt 0.1%, rank 70.0%, team 88.0% |
| CFB recruits | class 2029 | 384 | 0 | 24.1 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 29.5 | 0.0% | age 89.3%, wt 0.5%, rank 3.4%, team 98.2% |
| CFB recruits | redshirts | 9 | 0 | 20.1 | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 20.2 | 0.0% | age 100.0%, grade 11.1%, rank 100.0% |
| CFB recruits | young (true freshmen) | 182 | 0 | 22.8 | 12.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 32 | 0.0% | grade 11.0% |
| CFB backup watch | rows | 361 | 0 | 22.9 | 28.8% | 3.0% | 0.3% | 0.0% | 0.0% | 1 / 0 / 0 | 59 | 0.0% | cls 0.8% |
| CBB backup watch | rows | 350 | 0 | 21.0 | 87.4% | 0.6% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 45 | 0.0% | none |
| CFB portal tracker | all | 663 | 0 | 21.9 | 26.2% | 0.4% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 48 | 4.5% | cls 4.7%, stars 36.0%, xnil 4.5% |
| CFB portal tracker | board row | 633 | 0 | 22.0 | 24.6% | 0.5% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 48 | 0.0% | cls 0.2%, stars 34.4% |
| CFB portal tracker | provisional (shrunk hurdle) | 30 | 0 | 20.4 | 60.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 21 | 100.0% | cls 100.0%, stars 70.0%, xnil 100.0% |
| CBB board | all | 5,567 | 0 | 20.8 | 90.9% | 0.9% | 0.1% | 0.0% | 0.0% | 7 / 0 / 0 | 57 | 0.0% | age (exact) 66.3%, ht 0.1%, wt 7.3%, minutes (now) 10.2%, last season line 44.1%, recruit rank 72.5%, measured ht 0.1% |
| CBB board | newcomers | 2,412 | 0 | 20.7 | 92.2% | 1.1% | 0.2% | 0.0% | 0.0% | 5 / 0 / 0 | 57 | 0.0% | age (exact) 71.1%, ht 0.2%, wt 14.4%, minutes (now) 14.7%, last season line 100.0%, recruit rank 83.4%, measured ht 0.2% |
| CBB board | returners | 3,155 | 0 | 20.8 | 89.8% | 0.7% | 0.1% | 0.0% | 0.0% | 2 / 0 / 0 | 51 | 0.0% | age (exact) 62.7%, wt 2.0%, minutes (now) 6.9%, last season line 1.3%, recruit rank 64.2% |
| CBB board | freshmen | 1,412 | 0 | 21.1 | 87.8% | 1.8% | 0.4% | 0.0% | 0.0% | 5 / 0 / 0 | 57 | 0.0% | age (exact) 66.7%, ht 0.2%, wt 17.0%, minutes (now) 15.2%, last season line 98.9%, recruit rank 73.9%, measured ht 0.2% |
| CBB board | no minutes this season | 570 | 0 | 20.3 | 95.4% | 0.4% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 44 | 0.0% | age (exact) 80.3%, ht 0.4%, wt 8.8%, minutes (now) 100.0%, last season line 62.1%, recruit rank 83.9%, measured ht 0.4% |
| CBB internationals (draft board) | rows | 12 | 0 | 29.0 | 8.3% | 16.7% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 46 | 0.0% | age 16.7%, ht 25.0%, minutes 16.7% |
| CBB low-division | all | 5,012 | 0 | 20.0 | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 20 | 0.0% | age (exact) 100.0%, age (any) 16.4%, ht 17.9%, wt 53.8% |
| CBB recruits | class 2027 | 368 | 0 | 22.8 | 14.9% | 1.9% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 49 | 0.0% | age / DOB 70.4%, wt 14.1%, team 31.0% |
| CBB recruits | class 2028 | 281 | 0 | 23.5 | 0.7% | 1.8% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 48 | 0.0% | age / DOB 80.1%, wt 20.3%, team 100.0% |
| CBB recruits | class 2029 | 136 | 0 | 26.1 | 0.0% | 4.4% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 48 | 0.0% | age / DOB 85.3%, wt 30.9%, team 100.0% |
| CBB recruits | international recruits | 116 | 0 | 20.7 | 31.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 21 | 100.0% | age / DOB 1.7%, ht 51.7%, wt 100.0%, pos 7.8%, rank 100.0%, team 100.0% |
| NFL mock | picks | 224 | 0 | 43.9 | 0.0% | 71.0% | 20.5% | 3.1% | 0.9% | 46 / 7 / 2 | 78 | 0.0% | cons 11.2%, ageEst flag 38.4% |
| NFL mock | udfa | 32 | 0 | 31.3 | 0.0% | 3.1% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 45 | 0.0% | age 100.0%, cons 12.5% |
| NBA mock | blend | 60 | 0 | 40.6 | 0.0% | 55.0% | 11.7% | 0.0% | 0.0% | 7 / 0 / 0 | 57 | 0.0% | ageEst flag 3.3% |
| NBA mock | udfa | 30 | 0 | 27.3 | 3.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 38 | 0.0% | ageEst flag 6.7% |
| NHL mock | blend | 64 | 0 | 38.8 | 0.0% | 35.9% | 7.8% | 1.6% | 0.0% | 5 / 1 / 0 | 65 | 0.0% | none |
| Hockey draft board | all | 204 | 0 | 28.6 | 0.0% | 11.3% | 2.5% | 0.5% | 0.0% | 5 / 1 / 0 | 65 | 54.9% | DOB 64.7%, ht 1.5%, gp 1.5%, nhle 1.5%, nhle estimated 26.5%, expected slot 54.9% |
| Hockey draft board | model (slotted) | 92 | 0 | 36.4 | 0.0% | 25.0% | 5.4% | 1.1% | 0.0% | 5 / 1 / 0 | 65 | 0.0% | DOB 21.7%, gp 3.3%, nhle 3.3%, nhle estimated 28.3% |
| Hockey draft board | provisional | 112 | 0 | 22.2 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 24 | 100.0% | DOB 100.0%, ht 2.7%, nhle estimated 25.0%, expected slot 100.0% |
| Hockey pipeline | all | 300 | 0 | 39.2 | 0.0% | 38.0% | 8.0% | 2.0% | 1.0% | 24 / 6 / 3 | 79 | 0.0% | league 0.7%, gp 0.7%, nhle 6.7% |
| NHL first-year (CHL / AHL) | all | 634 | 514 | 31.4 | 0.0% | 17.5% | 3.3% | 0.0% | 0.0% | 4 / 0 / 0 | 52 | 0.0% | ht 90.1%, pre (slot or draft) 88.6% |
| Soccer prospects | all | 2,000 | 0 | 35.0 | 0.0% | 19.5% | 4.0% | 0.7% | 0.1% | 81 / 13 / 1 | 78 | 8.8% | ht 75.1%, minutes 8.8%, league 0.3%, market value 5.5% |
| Soccer prospects | model | 1,823 | 0 | 35.4 | 0.0% | 21.2% | 4.4% | 0.7% | 0.1% | 81 / 13 / 1 | 78 | 0.0% | ht 73.0%, market value 1.7% |
| Soccer prospects | provisional | 177 | 0 | 30.7 | 0.0% | 1.7% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 43 | 100.0% | ht 97.2%, minutes 100.0%, league 3.4%, market value 45.8% |
| Tennis prospects | ATP | 500 | 0 | 24.7 | 36.6% | 8.6% | 4.6% | 1.4% | 0.4% | 23 / 7 / 2 | 77 | 24.6% | matches 2.4%, elo 0.4%, rank 24.6% |
| Tennis prospects | WTA | 500 | 0 | 25.1 | 29.6% | 9.0% | 3.0% | 1.0% | 0.2% | 15 / 5 / 1 | 73 | 28.8% | matches 5.0%, elo 0.2%, rank 28.8% |
| CS2 prospects | all | 416 | 0 | 26.1 | 0.0% | 0.7% | 0.0% | 0.0% | 0.0% | 0 / 0 / 0 | 42 | 0.0% | age 40.6%, nat 2.6% |

CFB model rows by position (the PFN line path only):

| position | N | at 20 | 40+ | 50+ | n at 50+ / 60+ | max | no exact age | no snaps |
|---|---|---|---|---|---|---|---|---|
| QB | 426 | 35.0% | 4.0% | 1.2% | 5 / 0 | 55 | 72.1% | 0.7% |
| RB | 808 | 25.9% | 4.6% | 1.1% | 9 / 1 | 63 | 90.0% | 0.7% |
| WR | 1,367 | 33.7% | 2.6% | 0.7% | 9 / 3 | 78 | 91.1% | 4.5% |
| TE | 775 | 37.0% | 3.0% | 0.4% | 3 / 0 | 52 | 93.5% | 0.8% |
| OL | 2,060 | 38.0% | 2.0% | 0.5% | 10 / 1 | 60 | 93.5% | 0.4% |
| EDGE | 1,302 | 34.4% | 2.8% | 1.1% | 14 / 3 | 76 | 93.1% | 0.1% |
| DL | 1,607 | 37.5% | 1.9% | 0.6% | 10 / 2 | 62 | 95.4% | 48.9% |
| LB | 1,280 | 36.6% | 1.6% | 0.5% | 6 / 1 | 60 | 92.6% | 0.4% |
| CB | 1,702 | 31.9% | 1.4% | 0.2% | 4 / 1 | 68 | 94.0% | 0.1% |
| S | 594 | 36.9% | 2.2% | 0.3% | 2 / 0 | 51 | 89.2% | 0.7% |

Hockey pipeline by seasons since the draft (k): k0 67 rows, 8 at 50+, top 79; k1 52 rows, 8 at 50+; k2 65 rows, 6;
k3 57 rows, 1; k4 59 rows, 1. NHL first-year rows with no FV by league: WHL 196 of 211, QMJHL 172 of 199, OHL 92 of
116, AHL 54 of 108.

### Reading the census

- Headline steps. Every headline on every board is a whole number. No headline below its board's knot sits more than
  half a point from its stored mean. The only decimals are CFB recruit `xfv` and `fvOn`, which are stored exact.
- Pile-ups at 20. CBB board 90.9% (5,061 of 5,567), CBB backup watch 87.4%, CBB low-division 100%, CFB model rows 34.0%,
  CFB draft-eligible rows 44.5%, tennis 30% to 37%. Hockey, soccer and CS2 have none because their boards are cut at a
  floor above 20 (hockey provisional 22+, soccer top 2,000, CS2 21+). `scripts/sanity.py` only catches a pile that is
  new (half the rows on a value that held a fifth before) and a field that went flat, so a board that has always sat on
  the floor passes. `data/sanity.json` `expect` checks that FV varies on data/cfb.json and data/hockey.json only: the
  CBB board, both recruit files, soccer, tennis and CS2 prospects have no FV rule.
- Provisional share. CFB board 58.0% (16,936 ESPN roster backups on the hurdle, none above 51, one at 50+), hockey
  draft board 54.9% (112 of 204), tennis 24.6% and 28.8% (unranked), soccer 8.8%, CFB portal tracker 4.5% (30),
  CBB international recruits 100% (116).
- Exact age. CFB has an exact birth date for 3.2% of the board, 43.8% of players at FV 40+ and 54.8% at 50+ (141 of the
  270 draft-eligible model rows at 35+ run on a class estimate). CBB has it for 33.7% of the board, 87.3% at 30+ and
  95.9% at 40+. Hockey has a birth date on 78% of slotted draft board rows and on none of the 112 provisional rows.
  CS2 has no age for 40.6% of prospects, scored as age 22 (the missing-age flag was tested Nov 18). CFB recruits
  carry an age on 10% of the 2027 class, CBB recruits on 30%.
- Other inputs. CBB: 44.1% of rows have no last-season line, 72.5% no recruit rank (the HS ARK stars file calls 3,420
  of 5,567 unlisted by any source), 10.2% no minutes this season. CFB model rows: 10.1% have no snap count (DL 48.9%).
  Hockey draft board: NHLe is an estimate on 26.5% and the expected slot is missing on every provisional row. Soccer:
  height missing on 75.1%, market value on 5.5%. CBB internationals: height missing on 3 of 12. First-year: height
  missing on 90.1%.

### One player, two boards

| pair | matched | FV differs | by 2+ | by 5+ | worst |
|---|---|---|---|---|---|
| CFB recruits young vs CFB board | 182 | 0 | 0 | 0 | - |
| CFB recruits class xfv vs CFB board (early enrollees / same name and school) | 2 | 2 | 1 | 0 | Elijah Brown Kentucky 23.3 vs Kentucky 21; Theo Andall Bowling Green 20.7 vs Bowling Green 22 |
| CFB redshirts xfv vs CFB board | 2 | 2 | 0 | 0 | Michael Taylor II North Texas 20.2 vs North Texas 22; Jacob Johnson California 20 vs California 21 |
| CFB portal tracker vs CFB board (old school) | 633 | 0 | 0 | 0 | - |
| NFL mock picks vs CFB board | 224 | 1 | 0 | 0 | Colin Simmons Texas 75 vs Texas 76 |
| NFL mock udfa vs CFB board | 32 | 0 | 0 | 0 | - |
| CFB backup watch vs CFB board | 361 | 0 | 0 | 0 | - |
| NBA mock pred vs CBB board + intl | 61 | 1 | 1 | 1 | Cameron Williams Duke 46 vs Kent State 20 |
| NBA mock conv vs CBB board + intl | 61 | 1 | 1 | 1 | Cameron Williams Duke 46 vs Kent State 20 |
| NBA mock blend vs CBB board + intl | 61 | 1 | 1 | 1 | Cameron Williams Duke 46 vs Kent State 20 |
| NBA mock udfa vs CBB board | 30 | 0 | 0 | 0 | - |
| CBB backup watch vs CBB board | 350 | 0 | 0 | 0 | - |
| CBB recruits (all classes) vs CBB board (same name and school) | 0 | 0 | 0 | 0 | - |
| CBB recruits intl vs CBB intl draft board (name only) | 0 | 0 | 0 | 0 | - |
| CBB recruits intl vs CBB board (name only) | 0 | 0 | 0 | 0 | - |
| CBB low-division vs CBB board (name only) | 0 | 0 | 0 | 0 | - |
| NHL first-year vs hockey draft board (name only) | 65 | 0 | 0 | 0 | - |
| NHL first-year vs hockey pipeline (name only) | 56 | 1 | 1 | 1 | Adam Nemec Brantford Bulldogs 23 vs OTT 33 |
| NHL mock vs hockey draft board | 64 | 0 | 0 | 0 | - |
| Hockey draft board vs pipeline (name only) | 1 | 1 | 1 | 1 | Adam Nemec Brantford Bulldogs 23 vs OTT 33 |

- The portal tracker, both backup watches, the first-year table and all three mocks copy the board's grade, so they
  agree by construction. Colin Simmons (75 in the NFL mock, 76 on the board) is one board run of lag.
- Cameron Williams is two people (Duke and Kent State): the mock join here was by name only. Not a defect.
- Adam Nemec is the one real duplicate (finding 5). His age also differs (18.13 on the draft board, 18.91 in the
  pipeline), since provisional rows carry no birth date.
- No recruit is on a recruit board and a college board at once today: the recruit files hold 2027 to 2029 only, and
  this season's freshmen are graded by the boards. The two CFB matches are namesakes or early rows on the ESPN path.
- Within one board: the five K / P pairs above. No repeats on CBB, hockey, soccer, the portal tracker or CS2.

### Rarity against each sport's ladder

The ladder each board states is in data/fv_scale.json: about three players a season above the knot K, one 80 every
five seasons. History is data/fv_alltime.json (each player once at his draft-day grade).

| board | above K today (ladder: 3 a season) | at 50+ / 60+ / 70+ / 80 today | history a class at 50+ / 60+ / 70+ / 80 | read |
|---|---|---|---|---|
| CFB, draft-eligible model rows | 2 | 46 / 7 / 2 / 0 | 13.6 / 3.9 / 0.5 / 0.3 (2014-26, 60+ range 0 to 9) | 60+ in line. 50+ is 3.4 times a draft class because the board holds every eligible class, not one draft |
| CBB board | 1 | 7 / 0 / 0 / 0 | 8.2 / 2.6 / 1.0 / 0.2 (2009-26, 60+ range 1 to 5) | no 60 on a live December board against 1 to 5 a class on draft day. A December mean cannot spread like a draft-day grade (Dec 2 note), but this is the board to watch |
| CBB internationals | 0 | 0 / 0 / 0 / 0 | in the CBB numbers | top is 46 |
| Hockey 2027 draft board | 1 | 5 / 1 / 0 / 0 | 6.4 / 2.1 / 0.5 / 0.1 (2008-19, 60+ range 0 to 4) | in line |
| Hockey pipeline (5 classes) | 11 (2.2 a class) | 24 / 6 / 3 / 0 | same | 60+ is 1.2 a class against 2.1 (two 2026 picks, three 2025, one 2024) |
| Soccer (top 2,000) | 1 | 81 / 13 / 1 / 0 (9 by mean at 60+) | scorecard: 89 player-seasons with a mean of 60+ in 8 seasons, 11 a season | 60+ in line, above K light (1 against 3) |
| ATP | 5 | 23 / 7 / 2 / 0 (7 by mean) | scorecard: 94 with a mean of 60+ in 19 seasons, 4.9 a season | a little heavy at 60+ and above K |
| WTA | 4 | 15 / 5 / 1 / 0 (5 by mean) | scorecard: 59 with a mean of 60+ in 19 seasons, 3.1 a season | a little heavy |
| CS2 | no ladder | 0 / 0 / 0 / 0 | none | see finding 7 |

Above K the headline is stretched on purpose (Noah's rule), so headline = mean outcome holds only below the knot. Rows
above it today: CFB 3, CBB 1, hockey 12, soccer 1, ATP 5, WTA 4.

## Scorecards: given against became, side by side

Held-out rows from each board's own scorecard key. A star marks a band whose given mean is outside the 90% interval of
what it became.

| FV band | CFB given / became (n) | CBB | Hockey | Soccer | ATP | WTA |
|---|---|---|---|---|---|---|
| 20-24 | 21.3 / 21.3 (4,717) | 24.5 / 24.3 (649) | 23.0 / 23.7 (804) * | 22.3 / 22.2 (30,173) * | 20.6 / 20.6 (29,793) | 20.6 / 20.6 (29,728) |
| 25-29 | 27.0 / 28.7 (423) * | 26.4 / 26.9 (1,053) | 27.3 / 26.7 (816) * | 27.1 / 27.1 (10,340) | 27.1 / 27.6 (1,154) | 27.1 / 27.3 (1,260) |
| 30-34 | 32.3 / 32.6 (165) | 32.1 / 32.3 (151) | 32.1 / 31.3 (440) | 32.2 / 32.5 (4,378) | 32.4 / 31.8 (482) | 32.3 / 33.8 (600) * |
| 35-39 | 37.3 / 36.2 (107) | 37.4 / 35.5 (150) * | 37.3 / 38.0 (221) | 37.2 / 38.1 (2,109) * | 37.3 / 37.5 (296) | 37.3 / 38.0 (424) |
| 40-44 | 42.4 / 42.3 (80) | 42.1 / 45.9 (61) * | 42.2 / 43.8 (119) | 42.2 / 41.8 (1,066) | 42.3 / 43.0 (216) | 42.3 / 41.8 (465) |
| 45-49 | 47.2 / 46.1 (167) | 47.1 / 43.3 (29) | 47.4 / 49.1 (68) | 47.3 / 47.4 (623) | 47.6 / 47.8 (116) | 47.5 / 45.0 (215) * |
| 50-54 | 51.8 / 48.5 (64) | 51.5 / 39.6 (5) * | 52.3 / 51.7 (35) | 52.1 / 51.4 (338) | 52.3 / 52.9 (122) | 52.0 / 47.2 (127) * |
| 55-59 | 57.3 / 59.5 (17) | 55.5 / 55.0 (1) | 57.3 / 59.2 (16) | 57.4 / 57.1 (131) | 57.5 / 54.9 (76) * | 57.1 / 54.3 (70) |
| 60-64 | 62.8 / 60.6 (10) | none | 62.5 / 58.1 (11) * | 62.2 / 61.6 (70) | 62.4 / 62.8 (48) | 62.3 / 59.0 (30) |
| 65+ | 71.2 / 74.9 (19) * | none | 68.4 / 66.0 (11) | 67.9 / 67.0 (19) | 69.6 / 68.1 (46) | 68.7 / 67.9 (29) |
| slope | .991 | .958 | .997 | 1.010 | 1.000 | .968 |
| mean miss | +0.11 | +0.07 | 0.00 | -0.04 | 0.00 | -0.01 |
| 40+ odds, mean gap | 1.2 pts | 2.0 pts | 0.7 pts | 0.5 pts | 0.2 pts | 0.2 pts |
| 50+ odds, mean gap | 1.0 pts | 1.9 pts | 0.5 pts | 0.9 pts | 0.2 pts | 0.2 pts |
| bands with the 50+ odds inside the interval | 80% | 62% | 100% | 40% | 90% | 70% |

What the side by side shows:

- The 50 to 54 band runs hot on four boards: CFB 51.8 given and 48.5 reached (and its 50+ odds 53.7% said, 37.5% hit),
  WTA 52.0 and 47.2 (50+ odds 64.2% and 51.2%), soccer 52.1 and 51.4 (50+ odds 68.9% and 59.2%, 60+ 23.7% and 18.3%),
  CBB 51.5 and 39.6 on five rows. Hockey and ATP are level there. The WTA board is also hot from 45 to 64.
- The 60 to 64 band runs hot on three boards: hockey 62.5 and 58.1 (outside its interval), CFB 62.8 and 60.6, WTA 62.3
  and 59.0. Hockey then stretches everything above 54.76, so a hot band is shown higher still.
- Soccer's odds are off in the middle in the other direction: at FV 30 to 39 the 50+ odds are 2 to 3.5 points low and
  the 60+ odds low, at 45 to 54 they are 5 to 10 points high. Only 40% of bands hold the 50+ odds. The mean is level,
  so this is the odds curve (one logistic at 50+ and 60+; the two-hinge form shipped for 40+ only on Oct 26).
- CFB's top band reached more than it was given (71.2 and 74.9), the only board where that holds.
- The CBB scorecard does not describe the board that is live. It scores the preseason model alone (2009-10 to 2015-16,
  top 300, 35 rows at 45+ and 6 at 50+), it is dated Nov 26, and the live path since Dec 2 runs through
  `data/cbb_live_cal.json`. The Dec 2 work has the right tables (scripts/research/cbb_fvdist_dec02); the page's
  scorecard was not rebuilt on them.
- The CFB scorecard covers seven positions (QB, RB, WR, TE, EDGE, DL, LB). OL, CB, S, K and P have no held-out row:
  4,356 of the 12,278 model rows on the board (35%), 4,713 with the 357 specialists on the model path.

Boards and paths with no scorecard at all:

| board or path | rows today | what is on file in its place |
|---|---|---|
| CFB ESPN roster backups (hurdle) | 16,936 | data/cfb_backup_fit.json: MSE 71.71 to 44.47 against the old ridge, t 18.68, 9 of 9 classes. No given against became by band |
| CFB portal entrants off the board | 30 | data/cfb_portal_prov.json: MSE 24.42 to 23.27, t 2.74, post hoc |
| CFB board, OL / CB / S / K / P | 4,713 model rows | none |
| CFB recruits (xfv, Y1 FV) | 4,107 | data/cfb_recruit_fit.json `test` (r .36, RMSE 5.57), tiers by star. No band table |
| CBB board, live path | 5,567 | scripts/research/cbb_fvdist_dec02 (not on the page) |
| CBB recruits | 785 | data/cbb_recruits.json `model.calib`, six bands: 40-45 given 42.4 and became 47.6 (n 37), 45-50 given 47.8 and became 51.2 (n 16), 35-40 given 37.3 and became 34.9 (n 56) |
| CBB international recruits | 116 | none (all provisional, top 21) |
| CBB internationals, draft board | 12 | scripts/data/cbb_intl_fit.json `calib` on 277 rows, and intl_bands.py |
| CBB low-division | 5,012 | data/cbb_lowdiv.json `test.calib` on P(moves up); no FV table, and none is possible at a constant 20 |
| Hockey draft board, slotted | 92 | the draft scorecard, once restored. It scores draft-day slots, not a December rank turned into a slot |
| Hockey provisional | 112 shown of 715 | data/hockey_prov_fit.json `calib` (four bands to 26) |
| Hockey pipeline stages 1 to 4 | 233 | stage MSE only (78.8, 68.4, 50.3, 33.3). No band table for the grades that hold the board's 73, 75 and 79 |
| NHL first-year | 634 | none. 120 rows borrow the board's or the pipeline's grade, 514 have nothing |
| Soccer provisional | 177 | provLine2 in the fit; no band table |
| Tennis provisional (unranked) | 123 ATP, 144 WTA | inside the tour scorecard, not split out (the unranked cells were checked Nov 18) |
| CS2 prospects | 416 | fit MSE of the projection only. No band table, no outcome tiers |
| NFL, NBA and NHL mock boards | 224, 60, 64 | the board's grade, copied |

## Stale fit inventory

"By hand" means no workflow reruns the fit. `scripts/refit.py` (model-refits.yml, Mondays) schedules game models,
projections and `cbb_boards`; its own comment lists hockey_provisional, hockey_prospects, soccer_prospects,
tennis_prospects and soccer_mv as yearly rebuilds by hand because the runners keep no cache for them. The season-roll
alerts carry no step for any of the fits below except the bumps named.

| fit file | written by | window inside the file | rerun | newer data on file |
|---|---|---|---|---|
| data/fv_scale.json (Nov 26) | fv_scale.py --fit | reads the boards' held-out tables | by hand | yes: the hockey fit of Nov 28 and today's soccer calib give other knots (finding 3) |
| data/fv_dist.json (Nov 26) | fv_dist_fit.py | CFB 5,769 player-seasons 2019-22, AV through 2025. CBB top 300 of the 2009-10 to 2015-16 boards | by hand (CFB rebuild about 40 min of caches) | CBB: classes 2017 to 2020 now have the six-season outcome and are used only as forward checks. CFB: none before the 2026 NFL season ends |
| data/fv_alltime.json, fv_classes.json (Nov 26) | fv_alltime.py | CFB 2014-25 with `CFB_MATURE = 2023`, CBB 2009-26, hockey 2008-19, soccer 2013-20, tennis 2000-19 | by hand (process-refresh only reads them) | boards moved since Nov 26 (CBB live maps Dec 2, internationals in past boards) |
| data/cfb_fv_refit.json (Nov 11), cfb_fv_refit_pos.json (Oct 14), cfb_fv_reweight.json (Oct 26) | cfb_fv_refit.mjs | drafts 2020-24 folds, classes 2014-23, `NFL_THROUGH = 2025` | by hand | none until February 2027 |
| data/cfb_backup_fit.json | cfb_backup_fit.py | ESPN signees 2011-19, n 22,521 | by hand | the 2020 signees have three NFL seasons on file (2023-25); whether that meets the outcome horizon is the CFB worker's call. Memory note audit-dec07: a NaN in the ESPN backup fit put 16,941 backups at 20 until Dec 7 |
| data/cfb_portal_prov.json | provisional_dec06/test.py | signees 2016-19 who entered, n 2,724 | by hand | retest registered for the 2020 class |
| data/cfb_recruit_fit.json (Nov 14) | cfb_recruit_fit.py | classes 2023-26, season 2026 | by hand (cfb-recruits.yml only applies it) | the 2026 regular season finished after Nov 14 |
| data/cfb_recruit_retarget.json | cfb_recruit_retarget.py | signees 2011-19, `NFL_THROUGH = 2025` | by hand | the 2020 class |
| data/cfb_dev_fit.json, cfb_fcs_up_fit.json (Oct 14), cfb_move_combine_fit.json (Oct 14) | their own scripts | 1,117 rows, cycles 2023-26, 1,108 rows | by hand | the 2026 to 2027 cycle is the lockbox |
| data/cfb_measure_fv_ship.json, cfb_frame_backtest.json | cfb_measure_fv.py, cfb_frame_backtest.py | 14,265 rows, 242 QBs | by hand | 2026 combine |
| data/cbb_fit.json (Nov 26) | cbb_fit.py | `TRAIN = range(2009, 2017)`, forward 2017-26, `NBA_LAST = 2026` | by hand | yes: 2017 to 2020 classes are complete on the six-season outcome and sit outside the fit (retest `cbb_pre_group_drift`, due Dec 16, is this) |
| data/cbb_live_fit.json (Nov 3) | cbb_live_backtest.py | 2009-10 to 2025-26 | by hand | fit before the pXPM swap (Nov 26) and the live map refit (Dec 2). CLAUDE.md asks for cbb_fit, cbb_draftday, cbb_live_cal after any change to it |
| data/cbb_live_cal.json (Dec 2), data/cbb_end_map.json | cbb_live_cal.py, cbb_draftday.py | simulated 2010-16 boards, 32,486 rows | by hand, in a fixed order | current. It must be redone after PR 1674 if pXPM x age ships |
| data/cbb_recruits.json `model` | cbb_recruit_fit.py --offline | train 2009-16, forward 2017-18, `NBA_LAST = 2026` | cbb-recruits.yml reruns the frozen fit | classes 2017 to 2020 have outcomes and are outside train |
| scripts/data/cbb_intl_fit.json (Nov 15) | cbb_intl.py | `TRAIN = range(2009, 2021)`, 277 rows, att n 209 | by hand (daily run applies it) | the rank map was refit Dec 5 and is in the live path |
| scripts/data/cbb_board_att.json | cbb_boards.py --fit | 2022-26 boards | refit.py, July | current |
| data/cbb_lowdiv.json (Nov 3) | cbb_lowdiv.py | 2023-24 to 2025-26, `CYCLES` hard coded | by hand (daily run applies it) | none |
| scripts/data/cbb_mock_fit.json (Oct 26) | cbb_mock.py | drafts 2009-23 | by hand | drafts 2024 to 2026 |
| data/hockey_fit.json (Nov 28) | hockey_prospects.py --fit | `LAST_FIT = 2019`, window 7, 2,541 picks | by hand | none: the 2020 class completes with 2026-27 |
| data/hockey_prov_fit.json (Nov 4) | hockey_provisional.py | classes 2008-19, n 8,608 | by hand | dated before the Nov 28 work on the draft model and on NHLe for every skater; check that it was rerun after it |
| data/hockey_nhle.json (Oct 25) | hockey_nhle.py | pairs through Oct 25 | by hand | the Nov 28 pass tested refits and kept this one |
| data/soccer_prospects_fit.json (Nov 11) | soccer_prospects.py --fit | `ROWS = (2013, 2020)`, `COHORTS = (2013, 2021)`, 49,247 rows | by hand (weekly run applies it) | none for the outcome window. Retest `soccer_lg_unrated` (due Dec 14) asks for a full refit |
| data/soccer_mv_fit.json (Nov 19) | soccer_mv.py | seasons 2015-26 | by hand | none |
| data/tennis_prospects_fit.json (Nov 11) | tennis_prospects.py --fit | `COHORTS = (1979, 1997)`, forward 1993 | by hand | the 1998 birth year turned 28 in 2026, so its window closed with the 2026 season. Most of it is before the Nov 11 lockbox line. Retest `tennis_year_end` is due today |
| data/cs2_players_fit.json | cs2_players.py --fit | tune to 2025-06-30, held to 2026-11-24, cuts to 2025-10-01 | cs2.yml, the 1st of the month | current |
| data/backup_age.json (Nov 27), start_odds_fit.json, team_years_dev.json | their own scripts | 2026 files | by hand | each reads pXPM, which moved Nov 26 to Nov 30 |

Hard-coded years that follow the calendar and are in no `bumps` list of data/seasons:

| file | constant | follows |
|---|---|---|
| scripts/hockey_prospects.py | `FIRST, LAST_FIT, WINDOW = 2008, 2019, 7` | the last class with seven seasons (2020 after 2026-27) |
| scripts/hockey_provisional.py | `live(2027, [], [])` and `season_end = year` | the draft class (hockey_prospects.py's two loops are bumped, this is not) |
| scripts/soccer_prospects.py | `COHORTS = (2013, 2021)`, `ROWS = (2013, 2020)` | the last cohort with a finished peak window (`FIRST, LAST` is bumped) |
| scripts/tennis_prospects.py | `COHORTS = (1979, 1997)`, `FWD = 1993`, `LIVE_BORN = 2003` | the last birth year past age 28, and the frozen base's cut |
| scripts/cbb_fit.py | `TEST = range(2017, 2027)`, `NBA_LAST = 2026`, `TRAIN`, `HELD` | the latest NBA season and the classes with a full horizon |
| scripts/cbb_draftday.py | `LAST = 2026` | the latest season played |
| scripts/cbb_recruit_fit.py | `NBA_LAST = 2026`, `TRAIN`, `FORWARD = [2017, 2018]` | same (`LIVE` and `NOW_CLASS` are bumped) |
| scripts/cbb_tabs.py | `SEASON, LAST = 2027, 2026` | the season (not in the CBB bumps, which list ten other files) |
| scripts/cbb_lowdiv.py | `CYCLES = [(2024, 2025), (2025, 2026), (2026, 2027)]` | the season (`LIVE` is bumped) |
| scripts/cbb_past_end.py | `range(2010, 2027)`, `<= 2026` | the latest season played |
| scripts/cfb_recruit_retarget.py | `CLASSES = range(2011, 2020)`, `NFL_THROUGH = 2025` | the last NFL season |
| scripts/cfb_fv_refit.mjs | `NFL_THROUGH = 2025`, `LASTCUT = 2023 / 2024`, `2026` for --alltime | same |
| scripts/fv_alltime.py | `CFB_MATURE = 2023` | the last draft with three NFL seasons |
| scripts/fetch_cfb.mjs | `KIPER_URL` (a 2027 draft story id) | the draft year |
| scripts/cs2_players.py | `TUNE = ("2024-07-01", "2025-06-30")` | fixed on purpose; listed so it is a choice and not an accident |

## Unsupported drivers seen in passing

Driver tests belong to the sport workers. Two things showed up while reading the fits:

- Hockey class strength (`cs`) is forced into the draft model: the fit log prints gain .043, t .42, 6 of 12 classes.
- Hockey's in-season slot: one slope (b .81) from Central Scouting's January North American skater ranks against the
  June pick, applied to Tankathon's overall rank around the board's own mean log rank from October to June. The slope
  was never scored on the board it is applied to or by date. Because the grade is linear in log slot (the squared
  term is -.0036) averaging over the June slot, as CBB internationals do, would change almost nothing at the top.

## Cross-sport matrix: ideas shipped or passed since Nov 16

Key: S shipped here first, T tried and in the model or passed, F tried and failed, R registered retest not yet run,
x no analogue, d no data, NEVER = never tried. The two earlier matrices (scripts/research/fv_port_nov16/prereg.md and
research/port_nov23/README.md) are not repeated.

| idea (origin) | CFB players | CFB recruits | CBB players | CBB recruits / intl | Hockey | Soccer | Tennis | CS2 |
|---|---|---|---|---|---|---|---|---|
| Pedigree hurdle for roster players with no playing time (CFB backups, Nov 18, t 18.7) | S | x | T (low map on 34,770 rows; roster height, Nov 18). HS ARK stars for unranked rows NEVER (rates 664 rows) | x | S for draft-eligibles (provisional, Nov 4). NEVER for overage undrafted and 2028+ classes: 326 first-year rows with no grade | S (academy line) | F (unranked cells, Nov 18) | F (missing-age flag, Nov 18), S lower tier (Nov 23) |
| Entrant shrink for adverse selection (CFB portal off-board, Dec 6, t 2.74 post hoc) | NEVER for the 633 entrants who keep their board grade | x | T (`transfer`, `tr_up`, `tr_down` in the returner candidates) | x | d (CHL to NCAA movement has one season) | F (transfer table leak, Oct 24) | x | x |
| Live maps fit on the arithmetic the live board runs (CBB, Dec 2, t -5.76) | R, NEVER run | x | S | R (`cbb_pre_map_real_boards`) | R, NEVER run | R, NEVER run | R, NEVER run | NEVER (not in the retest) |
| Board rank to June rank by date (CBB internationals, Dec 5, t -1.5, shipped on call) | NEVER (no attenuation of the consensus input found in the code) | x | R (`cbb_board_att_dec`, Jan 15) | S | one January slope all season, NEVER scored by date or on Tankathon | x (no public boards) | x | x |
| Outcome odds spread by how much of the grade is this season (CBB, Dec 2, passed, size open) | F (`lowsnap` dropped in the fv_dist selection) | x | R (Dec 16) | NEVER | NEVER (each tier is a logistic on the grade alone) | NEVER (and the 50+ / 60+ curves are off in the middle) | NEVER | no odds exist |
| Next-season projection as a returner driver (CBB pXPM, Nov 26, R2 .643 to .732) | NEVER (pSV/60 exists for QBs since Nov 23, never offered to FV) | x | S | x | T (pWAR in the stages) | T (`gar_td`) | T (Elo) | T (RWA) |
| Projection x age (CBB, Dec 7) | owned by PR 1674 | x | owned | x | owned | owned | owned | owned |
| Stack of public boards (CBB consensus of 10, CFB consensus) | S | S (industry composite) | S | S | NEVER: one public board (Tankathon). d for history | NEVER, d (market value stands in) | x | x |
| Exact birth dates (hockey records table Nov 28, CFB Wikipedia Nov 18) | 3% of the board, 55% at 50+ | 10% | 34%, 96% at 40+ | 30% / 98% | 78% slotted, 0% provisional | 100% | 100% | 59% |
| Recruit age for the class (Nov 26) | x | F (age known for 21% of the undrafted) | x | T (`old` flag); continuous age F, R 2028 | T | T | T | T |
| Projected position as an input (Nov 28) | x | F, R | x | F, R | F (centre, right-shot D) | S (position block) | x | d |
| Role change, early low minutes (Nov 23) | F | x | F | x | NEVER ("not retested" in the write-up) | NEVER (same) | x | x |
| One source for the in-season line, anchored (CBB, Nov 28) | NEVER (the Dec 7 bug audit lists FV news flip-flops as a lead) | x | S | x | NEVER (26.5% of NHLe is an estimate) | NEVER | x | x |
| Season's last board for past seasons (CBB, Dec 2) | NEVER (cfb-past.json is the preseason record) | x | S | x | x (draft day is the last board) | NEVER | NEVER | x |
| Low-division arrivals (CBB, Nov 3) | T (FCS up fit) | x | S | x | NEVER for tier-two junior (BCHL, NAHL, AJHL) | R (`soccer_lg_unrated`, Dec 14) | T (ITF line) | S (lower tier) |
| Prospects outside the usual path (Ignite, OTE) | x | x | R (Jan 15) | x | x | x | x | R (`esea_only_fv`, Dec 16) |
| Everyone shown has an FV (Dec 6) | S | S | S | S | first-year: 514 of 634 without | S | S | S |
| A scorecard for every graded path | 7 of 12 positions, no backup path | none | preseason model only | none | missing from the live fit | yes, no provisional split | yes | none |
| Rarity ladder and stretched top (fv_scale) | S | x | S | x | S, stale knots | S, stale knots | S | NEVER (z-score scale) |
| Class strength as a driver | descriptive only (fv_classes) | x | descriptive only | x | in the model at t .42, forced | x | x | x |
| Tree stack | x | x | F | x | F, R | S | F | F |

### Never-tried cells with data on hand, ranked

1. Hockey first-year and overage coverage. 514 rows shown without an FV. The provisional fit's own rows (8,608
   draft-eligible seasons 2008-19, 525 picks) can be extended to the second and third years of eligibility and to
   AHL rookies from the same HockeyTech feeds; for the 186 rows of the 2027 class the grade already exists and only
   the display line of 22 hides it. Size: 81% of a public table, all near the floor.
2. Live map check for hockey and soccer (`live_cal_cross_sport`, due Dec 16). What it takes. Hockey: the frozen rows
   hold Central Scouting midterm and final ranks for 2008-26; rebuild each class's January board the way the live
   code does (slot from rank at b .81 around the board mean, NHLe from games to date shrunk by `NHLE_K`, class
   strength from the live top), grade it with the class held out, and read given against became for the top 10, 25
   and 64. That is one script on scripts/data/hockey_rows.json.gz plus season lines cut at Jan 15, about an hour.
   A December version needs dated lines the frozen rows do not carry. Soccer: the fit already keeps five snapshot
   models (Jul 1, Sep 15, Oct 24, Jan 15, Apr 1) and the live board on Dec 7 is graded by the Jan 15 model with five
   weeks fewer minutes than that model saw; grade the Oct 24 and Jan 15 snapshot rows with each other's model and
   read the top 50 and top 250 given against became. It needs the Transfermarkt dump and feeder caches (about 45 min
   to rebuild, pandas under 3). Tennis: four snapshot models, the live board uses the Oct 26 one in December, the
   season is over, so the gap is small. CFB: the live board reads PFN grades to date through a spread fit on full
   2019-22 seasons; it needs dated PFN grades, which exist only from the Oct 2026 weekly vintages, so it is a forward
   test and cannot run by Dec 16.
3. Soccer and hockey outcome odds. Soccer's 50+ and 60+ curves are single logistics and miss in both directions in
   the middle bands on 49,247 held-out rows; the two-hinge form that fixed 40+ failed at 50+ and 60+ on Oct 26 at
   t 1.8 and .9, so the candidate here is a spread term (minutes share this season, as CBB's passed), not hinges
   again. Hockey's four tiers are logistics on the grade alone (`rungs` in data/hockey.json); a spread by games played or by stage was never offered.
4. CFB next-season projection as an FV input for quarterbacks (pSV/60, shipped as a display metric Nov 23 at
   t -11.7 on next-season value). It was never offered to the FV fit. The statplus backtest rows hold what is
   needed. The open QB thread (cfb_starter_dec07) tests starts against pedigree, not this.
5. CFB board entrants. 633 portal entrants keep their full board grade; the off-board entrants needed a shrink of
   .386 toward the floor. Whether graded entrants also realize less than their grade is one join of the 2019-22
   scorecard rows to CFBD's 2021-25 portal lists. It also feeds transfer class sums.

Lower: the hockey rank map by date and on Tankathon (needs archived public boards), a stack of public hockey lists
(no history on file; check each host's robots.txt before any fetch), HS ARK stars as CBB pedigree (664 rows, all
near 20), tier-two junior hockey, season's last past boards for CFB.

## Stale fits, scale, data gaps: the short list for the lead

- Restore the hockey scorecard (`ship.patch`, then `python3 scripts/hockey_prospects.py --scorecard`).
- Decide on `fv_scale.py --fit` and `--restate` for hockey and soccer. It is Noah's display rule, so it is a call,
  not a test: the knots moved because the tables under them moved.
- Add an FV rule to data/sanity.json `expect` for the CBB board, soccer, tennis and CS2 prospects and both recruit
  files, as CFB and hockey have.
- Drop a drafted player from the hockey provisional pool (Adam Nemec).
- One row a specialist on the CFB board, or a stated rule for which of K and P is his grade.
- Rebuild the CBB scorecard on the live path, and extend the CFB one to OL, CB and S or say on the page that it
  covers seven positions.
- The CBB fits train on 2009-16 while 2017-20 are complete. `cbb_pre_group_drift` (Dec 16) is the place to settle it.

## Tests run

None. This area is diagnostic. `prereg.md` is therefore absent.

## Ship list

- `ship.patch`: hockey fit writes its scorecard on every fit. Not a model change.

## Retests

`retests_add.json` holds four ready entries: `hockey_firstyear_fv_coverage`, `hockey_rank_map_live`,
`soccer_odds_spread`, `cfb_board_entrant_shrink`. `live_cal_cross_sport` is already registered; the paragraph above
is its plan and CFB should be split out of it as a forward test.

## Ideas not reached, by expected size

1. A band table for the hockey stage models (they hold the board's highest grades and have only an MSE).
2. A scorecard split by path on every board (model, provisional, backup), built from rows already frozen.
3. The WTA board from 45 to 64 runs 2.5 to 4.8 hot on 442 held-out rows; ATP does not. Worth a look by the tennis worker.
4. A CS2 outcome ladder (tier-1 maps reached within a year is already fit as `reach`), so CS2 FV can be a mean
   outcome like the others.
5. CBB recruit bands 40 to 50 became 3.4 to 5.2 above their grade on 53 rows (retest `cbb_recruit_top5_gap` covers
   the top five only).
