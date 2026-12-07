# Recruits and provisional paths: tests (pre-registered Dec 7 2026, before any of them is run)

Rows for every CFB test: the 2011-19 ESPN signees frozen Nov 18 (/mnt/project-files/fv/backups-nov18/rows.json.gz,
outcome `rfv` = realized FV, floor 20). No 2026-27 outcome is read. The calibration tables of calib.py were read
before this file was written (they are diagnostics); that is stated beside each test it touches.

## T1. Backup hurdle, top-end curve (lead from Nov 18: ranks 11-25 read low, 34.8 given and 38.7 reached)

Seen before registering: the hurdle by composite rank band (1-3 45.1 / 47.7, 11-25 34.8 / 38.0, 26-60 31.0 / 32.9,
61-143 27.5 / 26.7). The form below is the recruit fit's own `rank` block (ln 400 - ln rank, zero past 400) and its
square, not a knot picked from that table.

A: the shipped hurdle (scripts/cfb_backup_fit.py feats(), lambda 30), leave one class out.
C: A plus two columns in both parts: lr400 = max(0, ln 400 - ln cRank) and lr400^2 (0 when unrated).
Primary: per-class paired MSE of the headline mean against rfv, C against A, 9 folds. Ships if the per-class t >= 2,
C wins at least 6 of 9 classes, C is not worse on composite ranks 1-41, and a forward split (fit 2011-16, score
2017-19) has the same sign. Reported: the rank bands again.
Ships: feats() / NAMES in scripts/cfb_backup_fit.py and outcomeFV() in scripts/cfb_espn_backups.mjs take the two
columns, data/cfb_backup_fit.json is refit (`python3 scripts/cfb_backup_fit.py --rows <rows>`); the portal slope
(data/cfb_portal_prov.json) is refit on the new hurdle by scripts/research/provisional_dec06/test.py.

## T2. A backup's year in school (the class / age step, shipped untested)

Today the step is (years - 2.5) x w_years + (years since his class beyond his years) x w_age, with the two weights
refit every run by a ridge copy of the board grade on board rows that lack a snap count (Dec 7: 1,859 rows, 1,845 of
them WR / RB / DL / K / P with no snap count, 4 QB, no EDGE; w_years -0.58, w_age -2.50). No outcome supports it.

Rows: non-OL signees of 2016-19 (ESPN athlete ids on every row; OL have no stat lines, as the recruit fit's
transitions() leaves them out). State j (j = 1..4): no ESPN stat line (games played 0, the fetcher games_played() of
scripts/cfb_recruit_fit.py) in season class + j - 1, his year j. That is the live backup's state: on a roster in year j
with no line this season; what he did before is not read, as live. A transfer keeps his id. A player who left football
has no line and counts, as he does on live rosters until he is dropped.
B: the shipped hurdle refit leaving his class out (all positions, 2011-19 other classes).
A (shipped): max(20, B + (j - 2.5) x -0.58), the Dec 7 weights frozen.
C: 20 + s_j x (B - 20), s_j the least-squares slope through the origin of (rfv - 20) on (B - 20) over year-j
sitters of the other three classes (the portal shrink's form, which passed Dec 6 for portal entrants).
Gate, for each j on its own: player-level paired t >= 2 on squared error (C against A), C wins at least 3 of the 4
classes, C not worse on composite ranks 1-143, and the forward split (s_j from 2016-17, scored on 2018-19) has the
same sign. Primary j = 2 and 3; j = 1 and 4 are reported and ship on the same gate.
Ships: for each passing j, `target` in scripts/cfb_espn_backups.mjs becomes 20 + s_j x (full - 20) for a backup in
year j (years from ESPN's experience, unknown years unchanged), the slopes in data/cfb_backup_fit.json `years`; the
board-copy ridge step is dropped for those years. If the pull cannot finish in 30 minutes the test is deferred with a
retest entry.
Not testable here: redshirt against played-and-lost-the-job (no participation split), and a PFN snap line against
an ESPN stat line (a defender with snaps and no tackle reads as a sitter).

### T2 amendment (Dec 7, written before the corrected run; the first run is void)

The first run used games_played() as registered. ESPN leaves `gamesPlayed` empty on most 2016-22 rows (Micah Parsons
and Jaylen Waddle read 0 in every season; only 381 of 751 drafted non-OL signees had a game in four seasons; 6% to 17%
of signees read as playing), so its sitters were mostly players and its result says nothing. The state is redefined
from the same cached responses: a stat line = any nonzero stat in the season's response (38% of signees in year 1,
55% in years 2 and 3, 50% in year 4; 693 of 751 drafted signees have one, the rest are recruit ids that are not the
college athlete id, which puts some players among the sitters and works against C). Same A, C and gates. Because the
measure was changed after a first look, a pass here ships only on the lead's call.

### T2 amendment 2 (Dec 7, written before this run)

The stat-line run counts a signee who has left football (no roster) as a sitter, which the live path never grades, and
in year 4 a player drafted after year 3. The state is narrowed to the live one: on an ESPN roster that season (the
calls of rosters(), seasons 2016-22; 83% of signees in year 1, 72% in year 4) and no stat line. Same A, C and gates.
The stat-line run stays in results.json beside it. This is the run the verdict is read from.

## T3. CBB recruit FV: bigs by rank (registered after cbb_calib.py's position table, before this run)

Seen: held out 2009-16, bigs (PF / C) ranked 26-100 were given 25.2 and reached 23.6 (bias t 3.46 over classes, n 162,
0.6% reached 50+ against 4.6% of guards and 5.2% of wings in the band); bigs in the top 25 and past 100 were level.
`big` alone was tried in the shipped selection (P t 0.89). Nine cells were read, so this one could be chance.

A: the shipped hurdle (P: lrk + old; value: lrk), classes held out (8 folds, 2009-16).
C: A plus `big` and `big x lrk` in both parts.
Primary: per-class paired squared error of the expected FV against realized FV, C against A. Ships if t >= 2 over the
eight classes, C wins at least 6, C is not worse on ranks 1-10, and the forward classes 2017-18 (fit on 2009-16) have
the same sign. Ships: the two columns in CANDS / the kept lists of scripts/cbb_recruit_fit.py and a refit.
