# CFB FV: the age term on birthdates or on years on campus (Dec 31 2026)

The age term in the CFB FV was fit on the board's own estimate, 17.9 + years on campus (`grade()` in
scripts/cfb_fv_refit.mjs), while the live board read a real birthdate wherever one was on file (Wikidata, Wikipedia,
ESPN), which was 195 of the top 400 and 142 of the 325 FBS players graded 40 and up. On top of that, young for the class
by birthdate counted a second time (`FV_CLASS.youngForClass` .1), a term no test had read. Among the 195 with a date the
real age ran .32 years older than the estimate on average (sd .60), so the half of the board with a date sat about a point
lower than the half without one for no reason the fit knew about.

## Test
`node scripts/cfb_fv_refit.mjs --eval --agecheck` (rows: `node scripts/cfb_statplus_backtest.mjs && node
scripts/cfb_source_backtest.mjs`, and nflverse `players.csv` in scripts/.cache/statplus). Only drafted players have
birthdates in the history (nflverse, 99.7% of draftees), so the read is on the 522 drafted final seasons of 2019-22: each
form of age added to a line of NFL AV a season on the grade (and on the grade and the slot), position effects in, one class
held out at a time, squared error gain and its t over the four classes. The four forms were set before the run: age, age
less the estimate, its young side (min 0) and its old side (max 0).

| control | age | age - estimate | young side | old side |
|---|---|---|---|---|
| grade | +.026, t 3.06, 4/4 | -.033, t -1.56, 0/4 | -.003, t -.24, 2/4 | -.036, t -2.21, 0/4 |
| grade + slot | -.004, t -.87, 2/4 | -.018, t -1.85, 1/4 | -.007, t -1.65, 0/4 | -.013, t -1.16, 1/4 |
| slot | +.002, t 1.38, 3/4 | -.012, t -1.46, 1/4 | -.009, t -1.92, 0/4 | -.003, t -.30, 2/4 |

What a birthdate adds past the class estimate makes the held-out error worse in every form and control. Age itself past
the grade gains (t 3.06) only because it carries years on campus, which the grade already has: it is the estimate's part,
and on drafted rows alone it says nothing about the undrafted, so the age weights are not touched (the Oct 14 refit set
`oldScale` on every row).

## Change
The FV age term reads 17.9 + years on campus for every player (`ageFit` in scripts/fetch_cfb.mjs), the way it was fit, and
young for the class is 0. The birthdate stays for the age shown on the board and cards. Frame by age is a hand rule measured
on players with birthdates and is left as it was. Retest `cfb_young_for_class` reads it again once undrafted players have
birthdates in the history.
