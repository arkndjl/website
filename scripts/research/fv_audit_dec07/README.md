# FV audit, Dec 7 2026

Every prospect and recruit model was read for calibration by band, position, age and path, for stale fits, for drivers
with no held-out test on file, for data gaps, for scale problems and for ideas that passed in one sport and were never
tried in another. Six areas, one folder each (`prereg.md` written before any test, the scripts, `results.json`, the
calibration tables as JSON, `retests_add.json`). Sixteen registered tests ran. Rows are the frozen held-out rows in the
repo. No 2026-27 outcome was read.

## Shipped

| what | held-out result |
|---|---|
| Hockey draft model: birth month, January -1 to December +1 (`bm`, 2.4 FV across the year) | MSE 87.25 to 86.75, t 3.19, 10 of 12 classes; first 64 picks and the forward split both better |
| Hockey stages 2 and 4: a season in a league under the pro cut outside the CHL and NCAA (`low`) | stage 2 MSE 68.38 to 67.93, t 2.94; stage 4 33.31 to 33.05, t 4.10 |
| CFB roster backups: a first or second year with no ESPN stat line is graded 20 + .51 (.255 in year 2) of the pedigree grade above the floor | against the class and age step, MSE 25.37 to 21.95, t 7.04, and 12.95 to 9.04, t 6.37, 4 of 4 classes each |
| Tennis: ATP tree blend (registered retest `tennis_year_end`) | births 1998 graded forward, MSE 30.34 to 28.51, t 3.09, p .0011, inside Holm |
| CS2: prospect, reach and aging lines refit on the 32-pass rating | not a test: the lines had been fit on the 6-pass rating and read prospects 4.5 FV low |

Fixes with no gate: the hockey fit writes its scorecard on every fit (the Nov 28 refit had dropped it), the headline
knots in `data/fv_scale.json` were refit (hockey K 54.76 to 56.39, soccer T 71.8 to 68.8, ATP T 76.56 to 75.03), and the
CFB consensus board is read again (the page renamed two fields on Nov 16 and every run since had fallen back to that
day's pull without saying so, on a source that carries half of a ranked prospect's grade).

On the backups: the test's state is a season with no stat line, so the grader reads ESPN's season line for each first
and second year backup before it calls him a sitter (`refreshLines` in scripts/cfb_espn_backups.mjs, kept in
scripts/data/cfb_backup_lines.json). A backup who played under the snap bar keeps the old step. The measure was amended
twice before its outcome was read (ESPN leaves `gamesPlayed` empty before 2023, and a signee who left football is not
a sitter); both amendments are in recruits_prov/prereg.md. Year 3 missed (t 1.55) and linemen have no stat lines.

## Failed (in the registry with a later look where one is worth it)

- Hockey: a hinge at the top (60+ runs about 4 high, t .97 to 1.91 on thin rows), goalie odds, league offsets (QMJHL
  3.0 under in the first 64, t 1.56 as a shrunk term), a European pro season flag, slot NHLe for skaters with no line.
- CFB players: the `early` flag on past seasons (t 9.28 overall, worse above 40), position terms in the grade to
  outcome map (t .96).
- CFB backups: a rank curve in the hurdle (t 1.43), the sitter slope in year 3 (t 1.55).
- CBB: the registered `cbb_pre_group_drift` refit on 2009-20 (t -1.14), dropping the five ledger "drop" drivers (worse,
  t 1.85), a draft-day map for freshman exits (t .60), bigs by rank among recruits (t .55).
- Tennis: gapmx (passed its own gate on both tours, missed Holm at p .0183 against .0167), recency, gluck, the WTA
  age by rank slope.
- CS2: a prospect line centred on the S-tier pool passed on one split (squared error 30.98 to 24.64, t -6.76) with a
  bias t of 1.79 by player and 2.16 by row. Held for a second pair of cutoffs (`cs2_prospect_centred_gap`).

## Open, and Noah's to call

1. Hockey outcome ladder. It is cut on raw pWAR, and the site has shown the calibrated pWAR since Nov 28. On the shown
   column 152 of 538 picks at 40+ change rung and defencemen at 60+ go from 13 to 5 (Hughes 78 to 61, Matthews 65 to
   80). `hockey_outcome_shown_pwar`.
2. CBB bottom rung. NBA players a college class went from 59.7 (2009-15) to 88.3 (2017-20), all of it undrafted
   players with short careers (the two-way contract). FV 30 is "reached the NBA", so ranks 26 to 300 on the 2017-20
   boards became 3 to 4 over their grade. Either a two-way stint is a 30 and the rung is refit, or the rung takes a
   games floor. `cbb_nba_rung_two_way`.
3. CFB recruit headline. xFV counts a recruit who is not on the board in year 1 at 20, so the top six a class are given
   33.0 and became 47.1. The index the stars are cut on is the mean outcome (squared error 44.55 against 50.05, t 13.29).
   `cfb_recruit_headline_index`.

## Largest things found and not fixed here

- CFB outcome odds are served far below the rows they were fit on: summed over the board they promise 1,331 players at
  30+ and 257 at 60+ where four classes send about 448 and 103; FCS rows carry 444 expected 30+ outcomes against about
  21. Basketball has a `low` block for this and football has none (`cfb_fcs_floor_odds`).
- CFB grade against outcome inside a band by position, both eras: QB 30-40 became 9.5 less, DL 40-50 8.2 less, LB 40-50
  10.2 less, RB 50+ 10.7 more (`cfb_pos_grade_outcome`). `FV_QB_MID` 1.6 has no test and points the way of the QB miss.
- The .40 talent slot of the CFB composite is an in-board rank for the 86% of FBS rows On3 does not grade.
- NHL first-year tab: 514 of 634 rows have no FV (`hockey_firstyear_fv_coverage`).
- CBB internationals of 2015-20 graded 30+ became 4.7 less than a line fit on 2009-14 said (6 of 6 classes), which
  leans against the Dec 5 raise (`cbb_intl_era_drift`).
- CBB birth dates exact to the day fell from 86% of players (2011-12) to 29% (2025-26); 49 of the live top 300 show an
  estimated age, worth about 1.4 FV a row (`cbb_dob_exact_top300`).
- Hockey class strength is forced in at t .42 and reads 4.55 and 4.36 for 2023 and 2024 against a fitted range of -3.49
  to 2.45; NHLe has no season norm and classes 2016-19 came in .76 under (`hockey_nhle_scoring_level`).
- Tennis: ATP births 1994-98 graded 40+ became 3 to 8 less; WTA 50-55 became 5.2 less.
- No prospect or recruit fit is on a schedule except CS2; the CBB fits train on 2009-16 with 2017-20 complete.
- Duplicates: Adam Nemec sits on the hockey draft board (23) and in the pipeline (33); five CFB specialists are listed
  as both K and P.
- Soccer: a failed Transfermarkt call reads as zero minutes and the run stays green; no out-of-fold rows are saved, so
  position, age and league cuts cannot be made.

The cross-sport matrix, the census of every board and the stale fit inventory are in cross/FINDINGS.md.
