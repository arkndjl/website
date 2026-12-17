# Soccer, ARKMETRICS audit of Dec 17 2026: pre-registration

Written and committed before any scoring. Seasons 2014-15 to 2025-26 only (season files 2015..2026, the Understat match
cache of /mnt/project-files/soccer/understat_cache.tgz, scripts/data/soccer_player_rows.json.gz); 2026-27 is never read
as an outcome or for a fit choice. Big five.

Where the picks stand (metric audit, Nov 24): describe SV / SVAR (same-season club goal difference, held-out R2 .894),
predict p/90 (next-season club goal difference .650, next-season SV a 90 r .718; round 2 of Nov 28 added GAR offense and
defense and age by position). Not redone here: everything on the don't-redo lists of the Nov 1, 11, 13, 24, 27, 28 and
30 studies and data/retests.json (uncovered minutes, basketball's shrink, minutes share, role lines, role shrink, ACL,
xGChain / key passes / FotMob rates in GAR, backup grade, injury term and breakout on p/90, voter models on SVAR,
same-season weight fits for SV, FotMob estimate blended into GAR while Understat is up). `soccer_gar_role` (minutes an
appearance inside GAR's own fit) is run only if its trigger has come: Understat back and the Transfermarkt dump on hand.

## Family (Holm at .05 over D1, D2, P1, P2; T1 joins it if its data can be read)

### D1. SV by side (O-SVAR / D-SVAR), descriptive
Gap: the SVAR leaders board is a season board, and its Off and Def columns are GAR's parts, which hold a three-season
plus-minus. Candidate: the same split on SV. Attack = scale x (team xG for with him on, own npxG, xGBuildup, the
one-season plus-minus on offence, at SV's weights) + finishing shrunk as in SV; defence = scale x (team xG against with
him on, the one-season plus-minus on defence) + keeper saves shrunk as in SV; the rest (on minus off, league strength)
stays apart as in GAR. Nothing refit: SV's own weights and shrinks.
Target: the club's goals for a match (attack) and goals against a match (defence) of the same season, centred by
league-season; the roster sum of each part by minutes; slope left free and fit on the other seasons (leave one season
out), squared error by club-season.
Incumbent: GAR's Off and Def (the board's columns today). Public: npxG + xA a 90 (attack), team xG against a 90 with him
on (defence).
Pass: lower held-out squared error than GAR's part on its side on both sides, paired t by season <= -2 on each, most
seasons won on each. The family p is the larger of the two sides'. Guard: attack + defence + rest = SV before
replacement (an identity). Reported with it: year-to-year r of each side a 90 (900+ minutes both seasons).

### D2. Keeper saves on shots on target, descriptive (SV's keeper term)
Gap: the keeper term of SV is goals saved against the xG of every non-penalty shot faced, missed and blocked shots
included; its split-half r is .045, so it is shrunk by 40,000 minutes and a keeper's SVAR is nearly all his side's xG
against. Candidate: read only shots on target (Understat `result` Goal or SavedShot, penalties and own goals out). Each
on-target shot's chance of a goal is a one-input logistic on logit(xG) with a situation constant, fit on the other
seasons; goals saved = sum of (chance - goal). A fixed league curve, no keeper's other season.
Target: split-half within a season (odd against even matches of each keeper-season, 90+ minutes a half): one half's
rate shrunk by min / (min + k) predicting the other half's rate on its own measure, k on the live grid; and the same
half predicting the other half's goals conceded less xG faced on target... both read against the live measure on ITS
own target. Scored as the share of the other half's variance explained at the best k (leave one season out for k), so
the two measures are compared on a unit-free footing.
Pass: split-half r above the live measure's and held-out variance explained higher, paired t by season >= 2 (11 or 12
seasons), most seasons won. Guard: SVAR's same-season club goal difference R2 not lower by more than .002 with the new
term at its own k. Ships as the `gk0` input of SV with its own k (soccer_sv.py), keepers only.

### P1. Keeper p/90 with a saves memory, predictive
Gap: p/90 shrinks a keeper to the position mean by 320 90s, so it is near a constant across keepers. Candidate: for
keepers, a Marcel of goals saved a 90 over every earlier season on file (1 / .5 / .25 / .25 ..., shrunk toward 0 by K
90s on a grid, K picked on the fit folds), as its own term beside the live p/90. The saves measure is D2's if D2
passes, else the live one; both are scored and the registered one is the one D2 leaves standing.
Target: keepers with 450+ minutes in S and S+1, next season's SV a 90 (the p/90 round 2 harness, squared error x
minutes, leave one season out), and the guard target next season's goals saved a 90 on the same measure.
Pass: paired t <= -2 on the own target, the time split (fit to 2020, test from 2021) t <= -2, most seasons won; guard
not worse.

### P2. Seasons at another club count for less, predictive
Candidate: the Marcel inside p/90 reads S, S-1 and S-2 at 1 / .5 / .25 wherever he played. On-pitch and plus-minus
value is partly the side around him, so a season at another club than his club in S may carry less. Term: the share of
his Marcel weight earned at other clubs (0 to 1) x (pg0 - his position's mean), beside the live p/90; a negative weight
means those seasons are discounted. Point in time: clubs through S only.
Target and gate: the round 2 harness as P1 on every position (450+ minutes both seasons, next season's SV a 90). Pass:
paired t <= -2 leave one season out, time split t <= -2, most seasons won. Guard: next-season club goal difference R2
(the Nov 24 team harness, leave one pair out) not lower.

### T1. ARK Ranking (clubs) against a public rating, team metric
Gap: the soccer ARK Ranking has no public comparison on file (the Dec 9 study covered NHL, NBA, NFL and CFB). Candidate
public systems with a history nobody rewrote: FiveThirtyEight's SPI match archive (2016-17 to 2022-23) and ClubElo by
date. Test as Dec 9: three-way log loss on big-five matches both sides have, ours from the walk-forward. Run only if an
archive answers; otherwise a lead with the command.

## Not tests (rule fixes, no gate)
Board and card order by context (descriptive tab: SVAR, then SV, then the rest; predictive: p/90 or OVR first), stale
hovers, and the context map.

## Amendment 1 (written after D1 and D2 were scored, before P1 and P2)
D1 failed on the defence side and D2 passed its gate, so SV's keeper term moves onto shots on target at its own k. P1's
own target is therefore next season's SV a 90 as SV stands after that change (the season files are refilled first), with
the saves measure D2 left standing (on target). P2 is scored on the same refilled files. Nothing else changes.
