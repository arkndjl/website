# CFB sweep, Jan 2 2027: registered before any result was read

Question: a player known to be in the portal is given one flat chance of playing for his old school next season
(`stay` .049 in data/cfb_portal_stay.json). Does a chance of his own beat it?

- Rows: `scripts/research/audit_dec21/football/cfb_portal_stay.py`'s own rows. Entrants dated before Feb 15, portal classes 2021
  to 2025, who recorded a stat for the school they left in the season before. 2026-27 is never read.
- Outcome: 1 when he records a stat for the school he left the next season.
- Inputs, all known when he enters: position group, level of the school he left (P4 / G5 / FCS), share of his team's yards,
  games with a stat, days from Dec 1 to his entry, 247 transfer rating where one is on file (and whether one is), number of
  his teammates entering the same winter.
- Form: one ridge logistic (penalty 5 on standardised inputs, no search). Nothing else is tried.
- Test: each season is forecast by a fit on the other seasons; log loss a player against the flat rate of the same other
  seasons. Standard error clustered by school and season. Pass: t <= -2.45 on all five seasons, and a better log loss in at
  least four of the five. A forward read (seasons before only) is printed and decides nothing.
- Pass: `stay` is read from the fit by `knownOdds`. Fail: the flat rate stays and the test goes in data/retests.json.

## Result

Passed as registered (t -4.46, 4 of 5 seasons) and not shipped. The gain is the 247 rating alone: unrated entrants came back 11.0% of
the time and rated ones 1.6%, and without the rating the read is t -0.66. The ratings were pulled after each cycle had ended, so an
entrant who went back may never have been rated, which nobody could have known the day he entered. `portal_back.json` holds both reads.
Retest `cfb_portal_back_player`: the 2027 class with each player's rating as it stood on file while he was in the portal.
