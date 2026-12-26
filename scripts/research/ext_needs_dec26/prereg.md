# Published team needs, expert mocks and the room code: preregistration (Dec 26 2026, Noah's question)

Written before any test below was run. The question: can the mock read team needs from other sites, and what else is left to
improve. A second model (Fable 5.2) read the mock on its own first; tests 2 to 5 are its ideas, chosen before any result.

Not redone: need weight and forms, free agent money, positions already paid for, awards, age, conference, movement, who trades.

## Sources

Read: WalterFootball (robots.txt allows every reader; a goals page a year, 2013-26, each dated 5 to 8 days before its draft, with the
position it wants for each team at each of its picks in rounds 1-4, and a final seven-round mock dated the day of the draft) and
DraftTek (allows every reader; a need grade a team and position: 2024 dated April 25, 2025 April 16, 2022 undated, 2023 broken; the
2027 page is live). Left out: Tankathon, ESPN, Yahoo, USA Today, Bleacher Report (robots.txt bars AI readers), PFF and NFL.com
(terms bar pulling their lists), Draft Labs (terms bar bots).

## Pick step

Real picks of rounds 1-3, DraftTek finals 2020-25, conditional logit over the 60 best left, on the live utility with the reach
term 1.45 in it. Leave one draft out, gain in log likelihood a pick, t clustered by draft.

1. `wf` WalterFootball's need: 1 for the first position on the team's list, .85 for the second, .7 for the third, and so on to
   .25; 0 for a position it does not list. A position the team already took in this draft counts 0.
2. `needreach` need x max(0, ln xPick - ln pick): the reach forgiven in proportion to the need
3. `mock` the site's final mock has the player going to this team, at any pick
4. `cut` the need score with draft capital dropped for a player who has signed a later contract
5. `exp` the need score with the .6 cut for an expiring deal given to a rookie deal too (first-round picks, who have an option, apart)

4 and 5 swap the need score, one fitted scale each, and compare the held log likelihood. Holm over the five. A term ships when t >= 2
after Holm and at least 4 of 6 drafts are better. 4 is also a plain bug (a cut player is not worth his draft slot): it is fixed live
when it is not worse at t <= -1.

Second read, `wf` only, no gate: 2013-26, the choice among twelve positions given that round's position mix and the need score. The
list knows who is likely to be there at the slot, so this read is on the generous side.

`dt` DraftTek's grade (three drafts, one undated) is described, not gated: too few drafts. If `wf` passes, the two are compared on
2024 and 2025.

## Where each could be used

`wf` and `mock` exist only in April and are dated the last week, so a pass there says nothing about a December mock. They would be
switched on inside the last 10 days. DraftTek's grade is the only one of the three live now.

## Addendum, same day, written after the run above and before the one below

`wf` passed far past the gate (t 11, 6 of 6) and so did DraftTek's grade on its own dated drafts, `mock` and `cut` passed, `needreach`
and `exp` failed. Three things are left to settle before anything is switched on (ship.py), none of them a gate on whether published
needs work in April:

- Weight. `pub` = the mean of the published scores on file for the draft (WalterFootball, DraftTek). Its weight and the in-house need's
  are fit together, leave one draft out.
- December. No dated winter list is open to us, so the weight from now to April is bounded with a list known to be too old: the
  WalterFootball list of the April before, less what the team then drafted in rounds 1-3. The winter weight is set halfway between
  that one and the April one if the old list is worth anything at t >= 2 on 2014-26 (position read) or 2020-25 (pick read), and
  published needs stay out until March if it is not.
- The one run. The real order replayed with the terms: players named in round 1, players at their team, team by position over rounds
  1-3. Nothing ships if one of the three is worse at t <= -2.

## Family N: the same thing in the NBA (written before nba.py ran)

The NHL has no such list on a site we may read. WalterFootball posts a final NBA mock the day of the draft (2013-19 and 2021-26; its 2020
page is a redraft). Round 1, real picks and the club on the clock from Wikipedia: a conditional logit over the players of that mock still on the
board, ln(his mock slot) and |ln(slot / pick)| as the base, `named` = the mock gives him to the club that is picking. Leave one draft out, t by
draft. Gate: |t| at the bar in data/gate_bar_research.json (2.45) or more, more than half the drafts, positive sign.
