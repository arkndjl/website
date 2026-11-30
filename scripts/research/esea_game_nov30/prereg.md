# 1NT game model, Nov 30 2026: tests registered before any held number was read

Rows: every ESEA league match in research/esea_matches.json.gz (NA, league only, no pugs), each side priced as the page
prices it (the expected five, `sharp`), every feature read before the match. Season 53 warms up. TUNE = seasons 54-57,
HELD = seasons 58-59. Only tune numbers (the slope by division and by Bo1 / Bo3) were read before this file was written.

## A. The RWA slope (the 91-9 question)

The page reads a map chance as sig(.316 x FACEIT logit + 14.2 x RWA gap) and compounds it over a Bo3. The 14.2 was fit
on 154 season 59 matches. On the tune seasons the slope of a Bo1 on the same gap is 5.4 in Main (4.5 to 8.5 by
division), and a Bo3's is about twice that, which is what compounding one map chance gives.

- Candidate: the map slope b = the logistic slope of Bo1 results on the RWA gap in the match's division, fit on every
  earlier season (walk forward by season, 54 on). A Bo3 is the chance of two maps of three at that map chance.
- Base: the shipped 14.2 as the map slope, a Bo3 compounded the same way.
- Second candidate (reported, shipped only when it beats the first on TUNE walk-forward): one slope for all divisions.
- PASS when, on HELD Main matches (1NT's division): log loss falls, paired t clustered by match day <= -2, and the
  candidate is ahead in most months. The other divisions are reported; the fix ships for the page (Main) on the Main
  result. The forward log (scripts/data/esea_league_log.jsonl, the page's own inputs with FACEIT elo, logged before each
  match) is repriced with the candidate slope beside the unchanged .316 FACEIT term and must not be worse at t >= 2.

## B. Inputs beside the RWA gap

Base = logistic on [RWA gap, FACEIT level gap] with a Bo3 column (gap x Bo3) so the series slope is free, fit on TUNE.
Each candidate adds one column (and its x Bo3 where noted), fit on TUNE, scored on HELD.
PASS = held log loss lower, t by match day <= -2, ahead in most months, and not worse in Main at t >= 1.
Holm across the columns below is reported beside the raw t.

1. `wr` world ranking: the ARKRANK world rating's chance (scripts/esea_rate.py, shipped settings, division levels fit
   on seasons 53-55), as a logit. Intermediate, Main, Advanced only (the rating has no Open).
2. `form60`, `form180` recent form of the players: the RWA gap with a 60 / 180 day half-life minus the career one.
3. `form5` recent form of the team: mean of (won - chance) over its last five matches, sum / (n + 4).
4. `tres` this season's team residual: the same over the season to date.
5. `rec` this season's record, (w + 2) / (n + 4).
6. `telo` a team Elo by FACEIT team id on round share, K picked on TUNE from 16 / 32 / 64.
7. `h2h` earlier meetings inside a year, mean (won - chance), / (n + 1).
8. `ten` roster continuity: the priced five's mean log maps for this team. `exp`: their mean log league maps.
9. `rest` log days since the team's last league match.
10. `one` a constant for side 1 (the higher seed in playoffs, FACEIT's faction 1).
11. `rwa2` the gap x |gap| (is the top of the range over- or under-confident).
12. `po` the gap x playoffs.

Maps (C) and anything that needs the page's Node pipeline is written up after A and B.

## C. Likely maps

The shipped map term (five-man lifetime FACEIT split, 1.18 on the match logit) passed on the map actually played. New:
the match-level value of the pool, each map's term weighted by how often the two teams have played it this season and
last (product of shares, the three most likely), added to the base. Same gate as B.

## Amendment after test A (written before any B or C held number was read)

A failed as registered: the slope from the tune seasons (5.4 in Main) lost to the shipped 14.2 on held Main matches
(log loss .6015 to .6127, t 1.30). The held seasons' own Bo1 slope is 10.9, and the slope climbs season by season on
tune as well (3.2, 7.3, 5.4, 8.9): the archive starts at season 53, so early seasons price players on one season of
maps and later ones on five. A fit pooled over 54-57 is therefore too flat for 58-59, and B as written would hand
every candidate a base that is known to be wrong.

B and C are therefore fit walk forward on the two seasons before each held season (58 from 56-57, 59 from 57-58), base
and candidate alike. Nothing else changes: same columns, same gate. The shipped page model (14.2, Bo3 compounded) is
scored beside them as a second base, and a candidate ships only when it also beats that one in Main (t <= -2 by day,
most months), since that is the model it would replace.
