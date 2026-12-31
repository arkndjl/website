# CFB FV: On3's transfer ratings for portal entrants (Dec 31 2026)

The Dec 23 entrant study (scripts/research/portal_fv_dec23) tried 247's transfer rating as arm E and it failed (t -.33). On3's
portal list (api.on3.com/public/rdb/v2/transfers/best-available, paged 50 at a time) carries On3's own transfer rating and an
industry consensus that blends several services, a different number. The list pages were read for the 2022 to 2024 cycles
(162, 1,890 and 2,987 entrants; 2021 is empty), and each entrant's school before the move is the latest one in his On3 history
before the cycle. Files: `on3_consensus.json.gz`, `on3_rating.json.gz`, the same shape as scripts/data/cfb_portal_ratings.json.gz.

The test is arm E as registered on Dec 23, nothing changed but the ratings file: the rating as a z inside its cycle's rated
entrants, a line of outcome FV less grade on it fit with the draft class held out, squared error gain clustered by player.

| rating | n | gain a row | t | classes better | rows graded 30+ |
|---|---|---|---|---|---|
| On3 consensus | 209 | -3.98 | -1.24 | 0 of 3 | -39.6 (n 15) |
| On3 rating | 209 | -4.14 | -1.17 | 0 of 3 | -44.4 (n 15) |

Both made the grade worse in every class. Arms A to D are the Dec 23 rows and read as they did. Retest
`cfb_portal_on3_consensus` reads it again when the 2024-26 cycles have outcomes.
