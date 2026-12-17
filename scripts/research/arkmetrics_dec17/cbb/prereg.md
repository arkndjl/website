# ARKMETRICS audit, CBB: pre-registration (Dec 17 2026)

Written and committed before any scoring. No 2026-27 outcome is read anywhere: game logs and season files stop at 2025-26.

Data: Barttorvik player game logs ({year}_all_advgames.json.gz, 2017-2026, static files) and team results
({year}_team_results.json) into scripts/.cache (not committed); the committed point-in-time history
scripts/data/cbb_xpm_hist.json.gz (BPM, rXPM and pXPM by player season, 2008-2026) and scripts/data/alltime_src.json.gz
(team by player season). Barttorvik's season csv (getadvstats.php) answers with a human check from this machine and is
not read around; nothing here needs it.

Family for Holm: S1, S2, S3, P1 (four tests).

## S1 single-game value against Game Score (top performers; descriptive, one game)

- Candidate: gVORX (working label) = (game BPM - R) x minutes / 40 x .68 x .0187, the VORX formula on one game, R the
  flat -1.4. Incumbent: Game Score (Hollinger), the tab's lead today. Also shown: points.
- Target: the team's scoring margin in that game from the sum of its players' numbers, slope and intercept fit on the
  other seasons (leave one season out, 2017-2026), D-I against D-I games with both box scores on file.
- Pass: held-out R2 above Game Score's with paired t by season >= 2 on squared error and more seasons better than
  worse, AND the same sign on the held-out log loss of the win (a logit on the team sum minus the opponent's is not
  used: one team's sum only). Game BPM is built so a team's sum tracks its adjusted margin, so the margin test favours
  it by construction; the win log loss and the reliability below are reported beside it for that reason.
- Reported, no gate: split-half reliability (r of a player's odd-game and even-game means, 15+ games each half) for
  gVORX, Game Score and game BPM.
- Ships as: a gVORX column on top performers that leads and ranks the tab, Game Score right after it.

## S2 offensive team shift by usage (O-XPM; descriptive, season rate)

- rXPM adds the team's game-BPM shift to every player's O-BPM equally. Candidate: the offensive shift x usage /
  the team's minutes-weighted usage (the team total is unchanged).
- Target: who sat out, offense. For each team game: adjusted offensive efficiency (points a 100 possessions, less the
  opponent's season adjusted defense over the D-I mean, home court taken out by a fitted constant) minus the team's
  season mean, against 5 x the sum over players of (his share of the game's minutes - his season share) x O-rating.
  One slope, leave one season out, 2017-2026.
- Pass: squared error below the flat shift's, paired t by season <= -2, more seasons better. Guard: next-season team
  offense R2 from the minutes-weighted sum (the Nov 30 harness's form) not worse at t > -2.

## S3 team shift by minutes a game, both sides (rXPM; descriptive, season rate)

- Candidate: each side's shift x his minutes a game / the team's minutes-weighted minutes a game.
- Target and pass: as S2 on the net (offense + defense who sat out); guard next-season team net R2.

## P1 top-end term on pXPM (predictive, next season)

- The NBA and NHL defensemen's OVR took a top-end term (P x |P|). Candidate: pXPM board form + b x P x |P|, b fit walking
  forward on the seasons before.
- Target: next-season rXPM of returners with 200+ minutes both seasons, weighted by next-season minutes; origins
  2012 ... 2025 scored, first fit on 2008-2011.
- Pass: RMSE below pXPM's, paired t by season <= -2, more seasons better. Guard: next-season team net R2 from returners
  not worse. A pass is NOT shipped today (pXPM is frozen before the season and five models read it): it would be
  registered for the October 2027 freeze with the downstream refits listed.

## Reported without a gate (inventory numbers that had no committed home)

- Who sat out by side for the shipped O-XPM / D-XPM split (BPM's) against the game-BPM halves' split.
- Team resume: the committee model's held-out at-large log loss on wins above bubble alone against the rating alone
  (already in data/cbb_tourney_fit.json selection.tests).

## Amendment 1 (written after S1-P1 were scored, before either test below was run)

Two more tests on the same data; Holm is then read over all six (S1, S2, S3, P1, R1, P2).

### R1 the lead column of the returning tab (team, next season)

- The returning tab opens on and ranks by Ret Min% (the share of last season's minutes still on the roster). Candidates
  are the tab's own columns and one sum: Ret VORX, Ret VORX + In VORX, and Net (Ret + In - last season's VORX). VORX here
  is the flat-line form on the committed history (XPM shrunk 100 minutes to the season mean, R -1.4); a returner is a
  player with a line at the same team in both seasons, a transfer in one with a line at another team the season before.
- Target: next season's Barttorvik adjusted net rating from the one column, slope and intercept fit on the other
  seasons (leave one season out, 2008-09 ... 2025-26 as the next season). Secondary, reported: the change in rating.
- Pass: held-out R2 above Ret Min%'s at paired t by season <= -2 on squared error, more seasons better. The best passing
  column becomes the tab's key and its sort on load (a sort and order change, no new metric); a sum with no column of
  its own gets one.

### P2 availability on pXPM (predictive, next season)

- The NBA OVR took the share of earlier-season games played. Candidate: pXPM board form + b x (1 - his games / his
  team's games that season), b fit walking forward.
- Target: next-season rXPM of returners with 200+ minutes both seasons, weighted by next-season minutes; origins
  2017 ... 2025 (the game logs' span), scored from 2019 with the fit on the origins before.
- Pass: RMSE below pXPM recalibrated the same way at paired t by season <= -2, more seasons better. As P1, a pass is
  registered for the October 2027 freeze, not shipped today.
