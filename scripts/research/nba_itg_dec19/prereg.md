# NBA.com Inside the Game as inputs (registered Dec 19 2026, before any 2026-27 outcome is read)

Noah asked (Dec 18) whether NBA.com's new ball screen coverage numbers, and the other new Inside the Game tables, can
improve the player and team models.

## What exists

stats.nba.com resources read from NBA.com's page code: `ballscreensplayer` (handler, screener and both defenders a pair,
with the coverage played), `ballscreensteam`, `gravityleaders`, `leverageleaders`, `shotqualityleaders`, `handlescore` (a
row a play), `zonedefenseteamleaders`. The season picker runs 2025-26 to 2026-27 only, the tables are season totals, and
`DateFrom` / `DateTo` / `GameID` are ignored (the 2025-26 team table came back identical with a January window). The
leaderboards carry NBA.com's own minimums (234 players for gravity and leverage, 125 for shot difficulty in 2025-26).

## Why nothing can ship today

One finished season and no date windows means no out-of-sample read: no next season to score 2025-26 against (2026-27 is
the lockbox) and no first half to set against a second. The same-season numbers in `results.json` are descriptive only.

## Registered tests

1. `fwd_nba_itg` (forward log, within 2026-27). stats.nba.com refuses GitHub's runners, so snapshots are taken by hand
   (`scripts/nba_itg.py` from a home connection, or the same tables fetched in a desktop browser). The split is the
   Dec 19 2026 snapshot (`scripts/data/snaps/nba_itg/2026-27/2026-12-19.json.gz`, 23 to 27 team games in), registered
   here before any later number exists; a snapshot taken between Jan 20 and Feb 10 2027 replaces it as the split if
   one is taken, chosen by its date alone. Counts are differenced: the first part is the split snapshot, the rest is
   the season's end (re-pulled after the Finals; NBA.com keeps serving the season) minus it. Inputs from the first
   part, outcomes from the rest. Rates (gravity, leverage, shot quality) are served as season averages, so the first
   part takes them as they stood on the split date and the rest is backed out by minutes (leverage, gravity) or
   attempts (shot quality). The first-part base reads the board vintage of the same week (forward log).
   - Team: later defensive and offensive rating per 100. Base = the live team model's first-part rating parts
     (minutes-weighted D-ARKPM / O-ARKPM, as the ARK Ranking reads them). Candidates, one at a time then Holm: ball screen
     points a possession allowed and scored, shrunk by 300 possessions toward the league; coverage shares (drop, switch,
     show + blitz + up to touch); zone share and zone points a possession. Gate: held-out R2 gain with a leave-one-team-out
     fit, t >= 2 after Holm (30 teams, so the bar is meant to be hard).
   - Player: later on-court team rating and the later ARKPM sides. Base = first-part pARKPM by side.
     Candidates: gravity (all, on-ball perimeter, off-ball perimeter, off-ball interior), leverage (offense, defense,
     on-ball defense), FG% above expected, ball screen points a possession allowed as the handler's and the screener's
     defender (shrunk by 150 possessions). Gate: the player RMSE t <= -2 after Holm and no team R2 loss (P(better) >= .5).
2. `nba_itg_inputs` (next season, after the lockbox opens). 2025-26 values (re-pulled; NBA.com keeps serving the season)
   against 2026-27 pARKPM sides and team net beyond the live pARKPM, the same candidates and gates, then the 2026-27 to
   2027-28 pair once it exists. Anything that passes goes to OVR and the team model through their own gates the same day.

Not tested: handle score (a highlight score a play, no season rate that maps to value), screener action shares on
offense as a team input (they describe scheme; kept in the log for the coverage-matchup idea below).
Idea kept for later: coverage matchup in the game model (a team's ball screen points a possession against each
coverage, crossed with the opponent's coverage mix), only once the log holds a full season.
