# Are transfer portal FVs low? (pre-registered Dec 23 2026, before any outcome was joined to a portal entry)

Noah: some of the transfer portal FVs look a little low. Entering the portal is not an input, so a low grade could come
from three places: an input lost when a player leaves his roster, a source that never joined to his row, or a group the
model grades under what it becomes. The first two are data checks. This file registers the third.

Rows: scripts/data/cfb_alltime_rows.json.gz (each FBS season graded as the board stood at the end of it, mean outcome
`fvx`, no On3 grade, no consensus), QB to LB, seasons 2020-23, with the draft class (his draft, else the year after his
last season) through 2024. Outcome = the FV of his NFL AV a season on the common horizon (data/cfb_horizon.json), as in
the Dec 7 audit. An entrant = a row whose player is on CFBD's portal list for the next cycle at that school
(scripts/data/cfb_portal_hist.json.gz, scripts/names.py). No 2026-27 outcome is read.

Arms, each fit leaving one draft class out, on entrants only:

- A: one shift for every entrant
- B: 20 + k x (fvx - 20), one slope for every entrant
- C: a shift for entrants in their first or second year on campus
- D: a shift for entrant quarterbacks

Gate: paired squared error against today's grade on the rows an arm changes, t clustered by player >= 2 after Holm over
the four, at least 3 of 4 classes, and no loss on the rows graded 30+. A pass moves the grades of open entrants.
Reported either way: given and became by band, position and year for entrants and for everyone else, and the same on
draft slot through the 2026 draft (secondary, never the gate).

## Added after A to D failed, before the ratings were pulled

- E: a term on 247's transfer rating (CFBD's portal list, scripts/data/cfb_portal_ratings.json.gz), the one scouting read
  on an entrant the grade does not use: shift = a + b x z, z the rating against that cycle's rated entrants, on rated
  entrants only, fit leaving one draft class out. Same gate, Holm over the five. The rating is the list's value as it
  stands today: CFBD keeps no dated copy, so a rating 247 moved after the player landed cannot be told apart.
