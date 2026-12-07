# Portal entrants with no FV (pre-registered Dec 6 2026, before any outcome is read)

Question: 30 of the 619 CFB portal entrants of the 2027 cycle have no FV, because no ESPN roster and no PFN list
carries them (a player who enters the portal leaves his school's roster), so the board never graded them. The shipped
backup grade (scripts/cfb_backup_fit.py, the hurdle on 2011-19 signees: position, size, 247 composite and rank, level)
grades every other unlisted roster player. Does it grade portal entrants better than the flat 20 provisional floor?

Data: the 2011-19 signee rows of scripts/research/backups_nov18 (rows.json.gz, outcome `rfv` = realized FV, floor 20),
joined to CFBD's portal lists 2021-25 (scripts/data/cfb_portal_hist.json.gz) by the shared name key and either the
school he signed with or a name unique in that class. No 2026-27 data is read.

A (baseline): 20 for every entrant (the provisional floor).
B (candidate): the shipped hurdle, refit leaving the entrant's signing class out, on the drivers a portal row has:
position, 247 composite and rank, the level of the school he left. No size (CFBD's portal list has none).
B2 (secondary): B plus the mean residual of portal entrants in the other classes (an entrant shift).

Primary test: paired squared error of the headline mean against rfv, B against A, over entrants; ships if the
player-level paired t >= 2 and B wins at least 3 of the 4 signing classes (2016-19, the only classes with portal
entries and finished outcomes). B2 ships over B only if it beats B at t >= 2 the same way.
Specialists (K, P, LS) are out of both fits and stay at the floor, as on the board.
Not testable: whether he had a PFN line (the off-board entrants are the ones without one), so the test set is every
matched entrant; the bias by composite band is reported.

## Added after B and B2 failed (Dec 7, post hoc, labelled as such)

B3: 20 + s x (B - 20), s the least-squares slope of (rfv - 20) on (B - 20) over entrants of the other classes
(a shrink toward the floor, since B ran hot by rank band). Same gate against A.
