# CFB FV: accolades as drivers (Jan 1 2027)

Arms in prereg.md, run with `node scripts/cfb_fv_refit.mjs --eval --stage=cand --gates --cand=<keys>` on the PFN classes 2019-23,
one class held out, pooled and at each of the seven position groups (128 tests, results.json). Sources: `python3 scripts/cfb_fv_extras.py 2017 2022`
(all-conference teams, All-America selectors) and `python3 scripts/cfb_fv_honors.py 2017 2022` (conference season articles and the national
season article on Wikipedia: 250 to 650 honored names a season, every FBS conference in 2019-22).

Nothing shipped.

| term | fold t | classes | top 32 AV (gain, t) |
|---|---|---|---|
| all-conference this season (acf) | 2.61 | 4 of 5 | -.146, -1.96 |
| all-conference blend (acfB) | 1.18 | 4 | -.132 |
| all-conference, years 1-3 (acfY) | 1.67 | 4 | +.123 |
| All-America selectors (aaB) | .10 | 3 | -.219 |
| players of the week (potw / blend) | .26 / .50 | 4 | -.058 / -.104 |
| preseason teams and watch lists (pre / blend) | .89 / .11 | 3 | -.064 |
| conference season awards (awd) | -.49 | 3 | -.006 |
| All-Americans section (aam) | 1.87 | 4 | -.128 |
| every postseason honor (hon / blend) | 1.85 / .83 | 3 / 4 | -.205 |
| honors in years 1-2 (honY) | -.76 | 2 | -.014 |
| Heisman points (heis) | 1.09 | 4 | -.081 |
| national award wins (natl) | 2.13 | 4 | -.005 |

By position, all-conference for receivers passed on these classes (acfB|WR 3.55, acf|WR 3.50, 5 of 5, Spearman .475 to .477,
top 32 draft capital +.085, t 2.94), at the edge of the weight grid. The same term read 0.4 to 1.5 over the 2014-23 classes on Oct 31
(`/mnt/project-files/fv/sweep-oct31/cfb.md`), so the earlier half of the record went the other way and it stays out until a sixth
class reads it again. The rest by position run -3.09 to 2.32 (acfB|QB).

As in October, honors lift honored older players over younger, higher-pedigree ones and lower the top 32: the boards and the scarcity
grade already carry what an honor says. PFN's own all-conference teams start this season, so they have no history to test. The FWAA
freshman All-America team is on sportswriters.net but its lists are not in the announcement pages' text; it goes with the retest.
Retest `cfb_fv_honors`.

## Draft stock (Noah, Jan 1: do honors move where a player is picked?)

`node scripts/cfb_fv_refit.mjs --honordump`, then `python3 scripts/research/fv_honors_jan01/stock.py` (stock.json): last seasons
2019-22 (drafts 2020-23, 3,211 players), outcome draft capital with the undrafted at 0, one draft held out, the gain the drop in
held-out squared error.

Honors go with draft stock: all-conference players this season were drafted 52% of the time against 7% for the rest, and 77% were on
the final DraftTek board against 22%. Once the final board is known they add nothing to where a player goes. Past the board alone,
the All-Americans section read +.41% (t 2.22, 3 of 4), Heisman points +.95% (t 1.50), all-conference +.16% (t 1.23), the All-America
selectors +.07% (t 1.80); players of the week lost (-.27%, t -2.64) and so did preseason honors (-.20%, t -1.58). With the served FV
beside the board, All-Americans fell to t 1.65 and Heisman points stayed at 1.50. None reaches the ship bar, so the board already
holds what the honors say about the pick.
