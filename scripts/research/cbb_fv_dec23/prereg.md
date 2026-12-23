# CBB FV: learning from the drafts whose careers are not over (Dec 23 2026)

Written before any arm was scored. About 140 stat drivers, trees, comps, trajectories, court data and training windows have
failed on this board since October (data/retests.json, the notes in scripts/cbb_fv_drivers.py and cbb_fv_sweep*.py). What none
of them touched is the outcome itself: the model learns from the 2009-16 boards alone, where about 40 careers reached 60, and
throws away what is known of every class since, which is where each player was drafted.

## Rows
The careers kit (`scripts/cbb_careers_kit.py`), rows as `fv_audit_dec07/cbb_players/rows.py` builds them. Hard rows: boards 2009-16, players
out of college by 2020, the career outcome `y` (what the shipped fit trains on). Soft rows: boards 2017-26, players whose college
ended 2017 to 2025. 2026-27 is not read. Drivers and penalties as shipped (data/cbb_fit.json).

## Arms (one family, Holm over four)
- **S1, surrogate.** Soft rows join the training. A soft row's label is the odds of each rung (30, 40, 50, 60) given his draft
  slot, from a ladder of the outcome on -ln pick and age at the draft fit on the drafted players of the training classes, one flat
  rate a rung for undrafted players who have played in the NBA, and 20 for the rest.
- **S2, surrogate and smoothing.** S1, and each hard row's label is half what he became and half the same odds from his slot
  (one career is a noisy read of a grade).
- **P1, pooled rungs.** Each rung's weights are pulled toward one shared set of weights over the four rungs instead of toward zero
  (the form that shipped for internationals on Nov 15 pooled leagues, not rungs). The pull is picked on inner class folds.
- **S1P1.** Both.

## Scoring
Every grade holds out the player's college class (five class folds of `last`), and so does the slot-to-odds ladder. Two readings of
each arm, both through a cross-fitted non-decreasing map to the outcome so that no arm wins on level:
- **pre**: the preseason score alone.
- **june**: the preseason score with the June boards (the board stage's two inputs, refit by fold for each arm).
Squared error of the mapped grade against the outcome on each board's top 300 by the shipped score, union the arm's own top 300;
boards 2010-16 on `y`, boards 2017-20 on the six-season outcome `yh`. Paired by board season.

## Gate
Over the eleven boards 2010-20, `pre` t <= -2 after Holm and 8 of 11; `june` not worse (t < 1); the 2017-20 boards agree in sign on
`pre`; the top 25 of each board not worse (t < 1) on both readings. A pass is then read through the live board's own chain
(scripts/cbb_live_cal.py's arithmetic, preseason and draft week), where the top 300 must be better at t <= -2 and the top 25 not worse.
A leak check beside it: 2017-20 boards graded by a fit that has seen no draft after the board's own spring.
A pass is tried on the other boards with drafts whose careers are open (CFB, hockey).

## Round 1 result (written after it ran)
All four fail. S1 `pre` 118.36 to 117.98 (t -1.18, 6 of 11), S2 118.44 to 117.67 (t -1.41, 9 of 11; the 2017-20 boards alone t -2.83, 4 of 4,
and worse with the June boards); the pooled rungs order the top 25 worse at every pull. No live chain was run.

What round 1 turned up is not in the drivers: with the June boards in, the score's own top 300 realizes 26.0 against 28.7 for the
preseason score alone, and changing nothing but the spread of the score going into the board stage moved its error by 12 to 20 points.
The board stage (cbb_fit.board_stage) reads two inputs, the raw score and -ln consensus rank with a player on no board counted at
rank 150, on a straight line in log odds. The score sits at 20 to 21 for nine players in ten and runs to 45, so a line in it is
saturated at the top and flat where most returning players are, and "on no board" is a state of its own (usually he is coming back).

## Round 2, the form of the board stage (written before any arm was scored; Holm over eight with round 1)
- **B1** ln(score - 20 + .25) in place of the score.
- **B2** the score, the rank, and whether a board lists him.
- **B3** B1 and B2 together.
- **B4** B3 and the log score's own slope for listed players.
Fit as the shipped stage: preseason scores with the class held out, the June boards, 2009-16, penalties picked by the same grid on the
class folds. Scored through the live arithmetic (`cbb_fvdist_dec02/common.py` and `sim.py`: five simulated preseason draft boards a
season, and the real June boards with the season-end score blended by minutes), each reading with its own non-decreasing map to the
outcome fit without the season scored. The season-end line is Barttorvik's official one from the kit (the game logs are not here).
Rows: top 300 by the shipped score union the arm's; 2010-16 on the career, 2017-20 on six seasons with every weight and map from 2010-16.
Gate: 2010-16 t <= -2.7 (Holm's first step over eight, one-sided, about .006) and 6 of 7 on **both** readings, the 2017-20 boards better
on both, the top 25 not worse (t < 1) on either in either era. The pass with the lowest preseason error goes on to the shipped maps
(`emap_cal`, the outcome odds, the headline) and must hold there at t <= -2.

## Round 2 result (written after it ran)
B1 is better on preseason (2010-16 109.64 to 108.29, t -2.48, 5 of 7; 2017-20 123.59 to 120.62, t -5.40, 4 of 4) and level with the
June boards in (t .27, -.57), so it misses the gate twice (-2.7, and both readings). B2 is better in June and worse in preseason; B3 and
B4 sit between. None ships from this round. The two live maps rebuild from the kit alone within about 1 FV, so a pass can be served.

## Round 3, the two near misses together (written before any of it was scored; family of eleven with rounds 1 and 2)
S2 and B1 work in different places (what the score learns from, and how the stage reads it), and each was near on preseason alone.
- **C1** S2's score through B1's stage. **C2** S1's score through B1's stage.
- **C3** C1 with the newcomer's youth (years under 19 on Nov 1, `young_new`) in the newcomer model: it won every fold in October
  (t 2.9) and failed at the top of the board on 250 stars; the drafts since 2017 double the rows it can learn from.
Every player's class is held out of the score, the slot odds, the stage and nothing else (also the players still in college in 2020).
Scored as round 2, one paired difference a board over the eleven boards 2010-20 (each era on its own outcome).
Gate: preseason t <= -3.0 over the eleven and 9 of 11, June t <= 0 with neither era worse at t >= 1, top 25 not worse (t < 1) on both.
The lowest preseason error among the passes is the candidate. Because the 2010-20 boards have now been read three times, it must also
hold on boards no round has read: 2021 to 2023 on the six-season outcome's short form (`yh`, players out by 2023, three seasons or
more) and the 2021 to 2025 boards' own drafts (first-round AUC and lottery AUC on the preseason headline), better in sign on the first
and not worse on the second (t > -1). Then the shipped maps and headline, t <= -2.

## Round 3 and its confirm: what came out (Dec 23)

Preseason top 300 over the eleven boards: C1 t -2.68 (fails), C2 t -3.13, 9 of 11 (118.36 squared error lowered by 2.17), C3 t -2.96 (fails by .04).
C2 on June t -1.99, 8 of 11. Shipped maps and headline: preseason t -3.47, June t -2.04. The boards nobody had read, 2021-23: top 300 t -3.83, 3 of
3; lottery AUC .9405 to .9537 (t 3.14); but the top 25 there is worse, 164.7 to 168.6 (t 3.92), June 114.7 to 122.1 (t 2.12). No gate had been written
for that. C2 with no draft after 2020 in it holds.

**C2 did not ship.** Put through the live code (weights equal to the test's to 1e-11) it flattened the very top of the season-end boards: Flagg 79 to 61,
Williamson 74 to 60, Boozer 73 to 54. ln(E - 20) puts a season of E 50 and one of E 36 almost side by side, and the top 300 average never sees it.

## Round 4, written before scoring (Dec 23)

The log is there for the 37,000 rows on the floor, so the question is whether it can be kept without closing the top. All on S1's training:

- D1: [E, ln, -ln rank] on every rung.
- D2: sqrt(E - 20) in the log's place.
- D3: the log on the first two rungs (30+, 40+), E itself on the upper two (50+, 60+).
- D4: E below its knee read as the log, above it as a straight line at the knee's slope; the knee at E 30 (no search).

Gate, all of it: round 3's (preseason top 300 t <= -3.0 and 9 of 11; June t <= 0), and the top 25, top 10 and top 5 on both readings no worse at t >= 1 over the
eleven boards, and the top 25 on 2021-23 no worse at t >= 1 on both readings (those three boards have now been read once, for C2, so they are a check
and no longer fresh). Then the shipped maps at t <= -2, and the top five's mean headline within 3 of what they became. Among passes the lowest preseason
top 300 error. If none passes, the parts already past a gate are looked at one at a time and nothing with a flattened top ships.

## Round 4 result

None passes. On the test's own maps every arm with S1 in it is worse at the preseason top five (D1 t 2.28, S1 on the shipped stage t 2.38): the draft
slot of an open career cannot tell a franchise player from a second overall pick, and the players who are both hold the top of the board. So S1 is out.

## Round 5, the stage's form alone (written before scoring)

As the last line of round 4 says: B1, D1, D2, D3 and D4 on the shipped scores, one change and nothing else, the same gate as round 4 with the
preseason bar at t <= -3.3 (Holm over what is now seventeen looks at these boards).

## Round 5 result, and round 6 (written after round 5, before the in-season numbers were scored)

Strictly, none passes: the preseason gain is there on every form (top 300 t -4.2 to -10.3, 9 to 11 of 11) and with the June boards in there is none
(t -.06 to 1.29), and on the test's own maps a top ten or top five reads past t 1 somewhere on each. The finding is the split: in preseason the score is a
forecast and the log helps, by June it carries the season and the straight line is right.

Round 6 uses the split instead of a new form. The live board already holds two maps and moves from one to the other by a player's minutes; the stage goes
with its map: the new form under `pre`, the shipped stage under `end`. June boards then barely move, by construction.
This is chosen after seeing the preseason numbers and is read as that: the preseason side has to clear Holm over all 22 looks (t <= -3.7 on the served
headline), and the form is the one with the lowest served preseason error among those whose top 100, 25, 10 and 5 are no worse at t >= 1 served and whose
2021-23 top 25 is no worse. That leaves D1 (-2.11), D3 (-2.04) and D4 (-1.85); D2 is out on 2021-23.
New, unscored: the blend itself on Dec 1, Jan 1 and Feb 1, with the season-to-date scores of `role_change_nov23` (an older model's, the only dated ones in reach
without the game logs, the same for both arms) and draft boards of that date, 2010-20. Gate: top 300 t <= 0 on Dec 1 and no date's top 300, 25 or 10 worse
at t >= 1; June the same. D1 first, then D3, then D4. Also the stage must rise with E at every rank a board can hold.

## Round 6 result

D1 is better on Dec 1 (top 300 t -9.41, 11 of 11) and Jan 1 (t -5.91) with nothing at the top worse, and on Feb 1 its top 25 and top 10 are worse (t 2.75, 3.28, about
one point in 170); its stage also dips by .01 somewhere in E. D3 and D4 rise with E and fail at the top on Jan 1 and Feb 1. None ships. What is there is worth
two points of squared error in 115 before a season starts and one after, so it can wait for the 2027-28 preseason board, with a class more behind it
(retest `cbb_stage_log_preseason`).

## Round 7, the board map by date (written before scoring; the registered retest `cbb_board_att_dec`)

Until 120 days before the draft the live board turns a draft board rank into the June rank it tends to become with a map fit on No Ceilings' first
board of each class (early November and before). By December the boards know more. The map refit the same way (`preseason_att`, same matcher, a player who fell off
counted at 1.5 times the depth) on each class's version nearest Dec 1, Jan 1 and Feb 1, read by date, the stage and both player models as shipped.
Scored on the served headline as round 6, boards of the date, dated season scores. Gate: top 300 t <= -2 pooled over the three dates (one number a season, the mean of
its three) and no date worse, no date's top 100, 25, 10 or 5 worse at t >= 1; and the June rank's log score with the class held out better in 4 of 5 classes on every date.
If it passes, the live maps need no refit: `pre` is fit at Nov 5 and `end` in draft week, both unchanged.

## Round 7 result

Fails: top 300 pooled t -1.21, 8 of 11, and with the class held out the date's own map says the June rank better in only 3 of 5 classes on Dec 1 and none on Feb 1
(the 2022 class has no board before February, so there are four to five boards a date). The top ten is better on Dec 1 (t -2.18, 9 of 11) and Jan 1 (-1.53).
Retest `cbb_board_att_dec` stays, after the 2027 draft adds a class.

## Round 8, the last (written before scoring)

Round 4 had one more split in it: S1 through the shipped stage is better with the June boards in (served t -3.52, 10 of 11) and worse in preseason at the top. So S1 trains only the
returner model that reads the season in progress, and the preseason models stay as shipped. Gate: June served top 300 t <= -3.7 (Holm over 30 looks), its top 100, 25,
10 and 5 no worse at t >= 1 on the served maps and on the test's own, 2021-23 June no worse. The dates between can't be scored without the game logs, so a pass would
still wait for them. After this no more arms on these boards: they have been read thirty times.

## Round 8 result, and where it ends

Fails: June served t -3.47 against the -3.7 asked, the top five worse (t 1.35 served, 1.30 on the test's own maps). Nothing from this folder ships, and the live files are as they were.
`live_c2.patch` is C2 in the live code (applied, checked against the test to 1e-11, taken out again for what it did to the top of the board); it holds the open-career rows,
the log stage and the held-out folds they need, for the retests `cbb_stage_log_preseason` and `cbb_open_career_surrogate`.

The live maps were read once more on the way (rounds' rows, no change made): the shipped pair gives Dec 1 top tens 50.4 and they became 51.3, top fives 52.5 and
53.8, and runs about two over at ranks 11 to 25 (47.5 given to the top 25, 45.2 became). A refit from the kit's rows fixes the middle and lowers the top ten to
49.4, so it stays out as well.

Order to run: `cbb_careers_kit.py`, `fv_audit_dec07/cbb_players/rows.py`, `build_kit.py`, `core.py`, `stage.py`, `round3.py`, `confirm.py`, `round4.py`, `round4.py --alone`, `round6.py`
(needs role-change-nov23/rows.pkl.gz as /tmp/rc.pkl.gz), `round7.py`, `round8.py`. About three minutes in all.
