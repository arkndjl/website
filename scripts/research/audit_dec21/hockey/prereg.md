# NHL and hockey prospects, Dec 21 2026 audit: tests registered before scoring

The last season any loader reads is 2025-26 (S = 2026). The 2026-27 season is a lockbox and is not opened by any script here.
One Holm family of five (alpha .05, one sided, on the held-out t). A test passes at held t <= -2 with the same sign on tune, no
guard worse, and its Holm p under .05.

## G1. Win weights fit on the closing line
The five win weights are fit on one 0 or 1 a game. The closing line of the same game carries the same quantity with far less
noise, and the model has run too confident on 2023-24 to 2025-26 (given .723, became .676). For a season s the weights are fit
on the seasons before s only, on the target (1 - L) x result + L x closing no-vig chance (logistic loss with a soft target),
lined games only when L > 0 has a line to read and the result alone otherwise.
- L in {.5, 1}, picked on 2020-21 to 2022-23. Base: L = 0, the shipped fit. Settings, inputs and rows are the shipped ones.
- Loss: log loss on the result, lined games, t clustered by day. Held: 2023-24 to 2025-26.
- Guard: all games (lined or not) and playoffs, neither worse at t >= 1.
- No line of the scored season is read, so the model stays independent of the game's own price.

## G2. Rating settings picked on the closing line
Elo K and offseason return, the xG rating's half-life, carry and ridge penalty were picked on 2016-23 results by coordinate
search, where a step moves log loss in the fifth decimal. Here the same coordinate search over the same grid minimises the
squared error of the model's logit against the closing logit on 2020-21 to 2022-23, weights as picked in G1 (L = 0 if G1
failed). Same loss, rows, clusters and guards as G1, base = the shipped settings with the same weights rule.

## P1. OVR's career term inside pWAR (retest ovr_nhl_shrink_pwar)
Rows, target, and gate of scripts/research/arkmetrics_dec17/nhl/score.py: player-seasons 2010 to 2025 with 100+ minutes in S
and S+1, target WAR a 60 in S+1 weighted by minutes, a season left out, time split fit 2010-16 and test 2017-25. Base: the
shipped columns of data/nhl_pwar_cal.json. Term: raw pWAR a 60 x R, R = (this season + career minutes) / (that + K), K the
median of the numerator on the fitted seasons. Groups F, D, G. Pass a group: LOSO t <= -2, split t <= -2, most seasons won,
slope .8 to 1.2. The family counts the test once, at its best group's p times three.

## P2. State-space rates in place of the three-season Marcel
Every pWAR input is a Marcel: fixed weights on three seasons and one shrink a component. A skater's rate is a level that
drifts, seen each season with noise that falls with his minutes, and seasons four and more back are dropped today. For each
component a local level model: level(t) = level(t-1) + e, e variance q; seen rate = level + noise, variance r / minutes;
first level drawn from N(group mean, v). q, r and v by maximum likelihood on seasons up to 2015-16 only, a group at a time.
The filtered level replaces the Marcel value in the shipped columns (F: the components, cf, ca, Marcel WAR; D: Marcel WAR,
gs). Raw pWAR, ages and the shrink share stay. Groups F and D. Gate and rows as P1, the family counts it once at its best
group's p times two. Guard: next-season team R2 (team.py's harness) not down by more than .005.

## H1. Rank to slot map of the draft board on the live arithmetic (retest hockey_rank_map_live, NHL part of live_cal_cross_sport)
Each 2008-19 class's January board: Central Scouting's midterm lists (North American and international skaters and goalies)
merged into one order by each list's own expected log slot (a line fit on the other classes), ranked 1 to N. Players with no
midterm rank are not on the board. The draft-year line is thinned to half the games at random (points without replacement,
seed 7, mean of 20 draws). Grade with the live build's arithmetic: ln slot = m + b (ln rank - m), NHLe shrunk by NHLE_K,
class strength from the board's top 32, the draft model fit without the class.
- Read: top 10, 25, 64 given against became, t across the 12 classes.
- When a band is off by 2+ FV at t >= 2: the map ln slot = c + b ln rank is refit on the outcome (grid, class held out), and
  ships if top-64 squared error is better at t <= -2 and the classes 2016-19 graded from 2008-15 agree in sign.
- The pipeline (drafted players) has no fitted display map past fv_scale.json, which is one stretch on the model grade: the
  same bands are read for stages 1 to 4 on class-out grades, descriptive.
- Known limit: the rows hold drafted players only, so a January-ranked player who went undrafted is missing. Read
  the top 64, where few go undrafted.

# Second batch, registered after G1, G2, P1, P2 and H1 were scored (none passed) and before anything below was

The family is now seven tests; Holm runs over all seven.

## P3. The projections tab's WAR prior for skaters on pWAR (retest pctl_nhl_prior_pwar)
The tab's prior for the rest-of-season WAR rate is a Marcel of WAR with one shrink for forwards, defencemen and goalies.
The board's pWAR reads next season's rate at r .591 against .541 for the Marcel. Candidate: a skater with a row last season
takes last season's pWAR a minute as his prior rate; everyone else, and every goalie, keeps the Marcel.
- pWAR is refit for every scored season without that season's outcomes (coefficients leave the scored season out).
- Frames: rebuilt from the frozen game lineups (who dressed), the games file (goalie minutes) and each skater's minutes a
  game that season, since the league's game logs are 7,000 requests. Both arms read the same frames, pools and draws.
- Loss: mean pinball loss at 20 / 50 / 80% of the full season's WAR, as the tab's fit scores it (location and width a
  third of the season, chosen on the other seasons), averaged by season. Gate: paired t <= -2 across seasons, the mean of
  2012-18 and of 2019-26 both lower, forwards and defencemen both not worse, and the tab's own coverage rule passes.
- Check of the frames: the shipped form on them must reproduce its published coverage within .03.

## B1. Backup watch grade on pWAR (retest backup_grade_nhl_pwar)
scripts/research/ctx_nov27/nhl/test.py's test B with season n's pWAR a 60 in the Marcel GAR's place, coefficients leaving
season n + 1 out as in P3 for skaters. Gate: log loss on who passes the starter in ice time a game, paired t by season <= -2,
two thirds of the seasons, the GAR gap error not worse.
