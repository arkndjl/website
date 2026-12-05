# International live grade: the rank attenuation (Dec 5 2026, written before any run)

Question (Noah): is Stefan Joksimovic's FV (44, consensus No. 3-4 on the 2027 boards) too low, and can international
grades be improved?

Diagnosis before testing: his E[FV] at a June rank of 4 is 42.5 (headline 48); the live grade averages over the June
rank his board rank predicts (`attenuation()` in scripts/cbb_intl.py: a -0.98, b .916, sd 1.04 in log rank), which
takes him to a median June rank of 9.5 and a headline of 44. That map is fit on No Ceilings' first board of 2022-26
against ESPN's final with `D.norm` names, and a player missing from ESPN's final board sits at 1.5 x its depth, so a
player who went back to school (Scotty Middleton, Riley Kugel, Braylon Mullins) or one spelled two ways
(Alexandre / Alex Sarr) counts as a faller to No. 150.

H1 (one test): refit the map on the No Ceilings board nearest the live date (Dec 5 of the year before the draft),
names joined with the shared matcher (scripts/names.py), players who are on the next class's boards (they went back)
dropped; a real faller still sits at 1.5 x depth.

Held-out test: leave one class out (2022-26, five folds). For each player on the held-out class's December board
(top 30) who was in that draft, P = E[FV] of the international model averaged over the June rank the map predicts,
T = E[FV] at the June rank he got (same non-rank features: Joksimovic's line, and the training means; both scored).
This is the iterated-expectation target: today's grade should be the mean of the draft-day grade it becomes.
The evaluation set and its June ranks (shared matcher, returners out) are the same for both maps.

Pass: squared error of P against T lower for H1 at paired t <= -2 (players clustered by class) on both feature
vectors, and |mean P - T| smaller. Also reported: held-out log likelihood of the June log rank.
A fail goes to data/retests.json; a pass ships into cbb_intl.attenuation() and the live grade only.
Cross-sport: hockey and soccer prospect boards have no board-rank attenuation of this kind (checked in the write-up).
