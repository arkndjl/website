# Metric definitions

Names are Noah's. Don't rename a metric without his call; renamed ones keep an alias for old links.

- Our own metrics carry ARK in the name (Noah, Dec 18 2026): ARK runs into a short acronym (ARKPM, ARKV, ARKSV, ARKHPM,
  ARKPA, ARKRWA; VORA is value over replacement ARKPM) and stands apart before a word (ARK WAB, ARK OVR, whose column header stays OVR). pWAR, FV, WAR
  and GAR keep their names. Old names stay as aliases (term hovers, old tab hashes, old glossary links), a renamed
  glossary card says "(formerly X)", and published articles and ARKLOG history keep the names they ran with.

## Shared

- **FV**: future value, absolute true talent on 20-80, headline = mean outcome (see models-tests.md).
- **Stat+**: 100 + 25 per SD.
- **yNIL / xNIL / zNIL**: yNIL = what a player was likely paid going into the season (reported school budgets shared
  by the whole roster); xNIL = what he is worth on the NIL market now (position price x on-field value; never fit
  to On3 valuations); zNIL = xNIL - yNIL (development), per player, team, coach.
- **Ret%**: return-to-school odds for both drafts. **Transfer%**: transfer odds, NIL era only.
- **DECT** (Declare, Even, College, Transfer): decision metric in dollars, separate from Ret% and Transfer%. Never
  "DoR", "DTR", "DEC", "Return", "Equal" or "Toss Up". Detail in CLAUDE.md.
- **ARK stars**: ARK's own recruit stars. **5-star+** (CFB): ARK five-star with P(top-64 pick) over 50%; CBB keeps
  five a class.
- **ARK Ranking**: the team rating used as the headline rank everywhere it applies.
- **Unit badges**: top 25%, display only (they failed every game-model test).
- **ARKLIST**: Noah's hand-picked list, `data/arklist.json`.

## Basketball

- **NBA ARKPM** = rARKPM (same thing): team-adjusted, the #1 descriptive metric, with a lineup layer from that season's stints since Dec 23
  (Noah's call: `scripts/nba_credit.py`, penalty 5,000, x .5, `tw` on a row, `t0` = before it). **pARKPM** = 3-season weighted, 200-minute
  shrink to role mean plus aging plus the lineup layer (predictive; Noah, Dec 21: `scripts/nba_within.py`, a stint ridge's
  split inside each team, x2, `sw` on a row; OVR reads pARKPM before the layer). **VORA** = value over replacement on team-adjusted rARKPM.
  **ARC** (.25) is a game-model input only.
- **CBB ARKPM** = rARKPM: BPM + team mean (GBPM - BPM), per side. **CBB pARKPM**: predictive; the box form stays in FV
  and the game prior. **xARKPM**: next-season projection. **CBB VORA** (was WAR) =
  (shrunk ARKPM - R) x min/40 x .68 x .0187, R by position (G, F, C): -1.4 + the position's offset among the 9th-12th men,
  last three finished seasons (Nov 28 2026).
- Qualified NBA and CBB boards sort by ARKPM, all-player and value boards by VORA; ARKPM sits before VORA (Noah, Nov 28).

## Replacement levels (Noah, Nov 28 2026)

- Every stat with a replacement level is recalibrated on a schedule and is position-aware: the level is a fitted, dated
  parameter from the current qualified or freely available pool, by position. `scripts/repl_levels.py` writes
  `data/repl_levels.json` (every sport's lines and a change-only history), weekly inside process-refresh.yml; never a
  new workflow.
- A position split or a refit level ships only after it passes held out (models-tests.md); a failed one is registered in
  `data/retests.json`. Nov 28: CBB VORA by position passed; NBA VORA by position and a refit level failed (NBA keeps
  -1.4, tracked); NHL, NFL and soccer WAR were already by position and refit in their own runs; NHL's lines pooled over every season beat the last three seasons on next season's line (F RMSE .051 vs .060, D .085 vs .082, G .173 vs .178), so they stay pooled.

## Football

- **NFL WAR**: two-way, including K, P, KR, PR. **ARKV**: Noah's own AV for CFB (WAR on stat-line parts that track
  winning). CFB RB/WR FV carry a return term; CFB punters use net yards.

## Hockey and soccer

- **NHL WAR** descriptive, **pWAR** projection.
- **Soccer ids and ties (Jan 2 2027)**: a player Understat has not posted this season takes the Understat id he already has (`known_ids()` in
  soccer_fm_gar.py: Transfermarkt page, full name, then the name rules at his club), never a new one. Simulated tables break ties the way the
  league does (`first_tie()` in soccer_games.py: head to head in La Liga, Serie A, Portugal and Turkey, wins in MLS). MLS 2027 is a 14-match
  sprint season with 8 playoff seats (`SPRINT`). `soccer_selftest.py` is in the build gate.
- **Soccer ARKSV / ARKSVAR**: goals over replacement; the Ballon d'Or model runs on ARKSVAR.

## All-time lists

- Era-adjusted, and every list passes the era gate. Tennis all-time lists on season ARKSV.

## OVR

- Noah, Nov 28: a 0-99 overall grade for pro players, the pro counterpart of FV, predictive first. It reads each sport's most
  predictive rate and takes descriptive inputs only at the weight they earn held out. Scale (Noah Nov 28): one scale for every league by rank and teams, the 4th-best player on an average team 80, rank 0.8 x teams (NBA 24) 86, soft cap above 90 (passed: NBA value r .792 to .794). Inputs pass the OVR gate (next-season rate, next-season value, team results). See CLAUDE.md. Round 3 inputs (Nov 28): teammates' rate (NBA, NHL forwards, soccer), a top-end term (NBA, NHL defensemen), earlier games share and age by position (NBA). Round 4 context (Nov 28): NHL defensive-zone starts (forwards) and the team's off-ice xG share (skaters); PP and PK share failed.
- NFL and college football OVR are graded within position (Noah, Jan 1 2027, over the held-out cost: r .395 to .324; a half blend from Nov 28, r .387). Equal OVR is ordered by this season's minutes (passed held out; NFL by the unrounded grade). An OVR column sits on every pro board after the lead metrics; the card tile shows only in a predictive context.
- College OVR (CFB; Noah, Jan 1 2027): FV is the 20-80 NFL grade, OVR the 0-99 grade of next season's expected college production, and FV is never an input to it. `scripts/cfb_ovr.py` reads the fit in data/cfb_ovr_fit.json (scripts/research/college_ovr_jan01, prereg.md first): the college WAR rate at a full share from the last three PFN seasons, years in college and HS index; players with no graded season from HS index and years. Pro scale (80 at rank 4 x FBS teams), graded within position like NFL OVR. Held out: next-season rate error 1.238 to 1.002, t -8.02. CBB (`scripts/cbb_ovr.py`) reads the board's pxn (pARKPM, a newcomer's preseason xARKPM) on the same scale pooled like NBA OVR, 80 at rank 4 x D-I teams; board pARKPM beat core pARKPM on next-season ARKPM, 5.17 to 5.04, t -10.37.
- Team OVR: the roster's player rates weighted by minutes (NFL snaps, CS2 the five with the most maps), on the same points
  (replacement roster 60, median team 75, best team in a typical season 97). Minutes beat last season's minutes, depth slots and
  equal weights held out (NBA R2 .699, NHL .522). `scripts/research/ovr_nov28/team.py`.
- ESEA (1NT, LAURSEN_111): ARK Rating is the descriptive number and leads box scores, the daily recap, form charts, season tables and
  their cards; ARKRWA is the predictive number and leads the preview, scouting, team ARKRWA and the league pricer (Noah's question, Nov 30:
  one map R2 .91 against .51, season round share r .959 against .809; next match log loss .6021 against .6564). The Nov 30 ARKRWA
  form (stat by stat shrink, 32 passes, low-sample gap shrink) passed held out and failed its confirm on later matches (forward log
  t 2.47), so it came down Dec 1. `scripts/research/rwa_ark_nov30/`.
  Noah's call (Nov 30): ARK Rating is the headline on every table and card and picks the MVPs, ARKRWA sits beside it as support and
  feeds the forecasts.

## Which metric leads where (Applying ARKMETRICS; Noah, Dec 17 2026)

- Noah asked on Dec 17 for every sport's metrics to be stated by context, descriptive and predictive, on a page of its own. The registry is
  `research/arkmetrics.json`, drawn on Process > Applying ARKMETRICS with each pick's held-out number read from its file. A pick changes
  only through a held-out test, and a new board takes the pick of its context.
- **NBA**: season value VORA, season rate ARKPM (O-ARKPM / D-ARKPM by side), next season pARKPM with its 80% range, three seasons 3Y, overall OVR,
  dollars Surplus / xAAV, teams the ARK Ranking; record and the adjusted unit ratings for a team so far.
- **CBB**: ARKPM (rate) and VORA (count), Game Score for one game, ARK WAB for a team's resume (beside the ARK rating, never ahead of it on a
  predictive table); predictive pARKPM (xARKPM with newcomers), FV for prospects, the ARK Ranking and the roster prior for teams; the
  returning tab by Ret+In VORA.
- **NFL**: ARKV (count) and **ARKV/60** (rate: ARKV over an average regular at the sub-position a 60 snaps, working label) describe; pXP/60
  within a position predicts and rXP/60 stays its target; teams read the ARK Ranking.
- **CFB**: ARKV and ARKSV describe, **ARK WAB** is the descriptive team number (wins above a bubble team on this season's results alone); College
  WAR predicts a team's next season, **pARKSV/60** a QB's and a RB's (per 60 carries on runs alone; shown after the season numbers, never the sort).
- **NHL**: WAR describes; pWAR predicts for skaters and for teams since Dec 17; Marcel WAR stays the goalie read and neither carries much.
- **Soccer**: ARKSV / ARKSVAR describes, p/90 predicts a player; GAR a 90 stays the game model's squad term and the backup grade (level with p/90
  on next season's club goal difference until Dec 23). p/90 and 1Y / 3Y read his market value (ln against the season's mean), so
  `rate_attach` and `proj_attach` run after `soccer_mv.attach`. Keepers' ARKSV counts goals saved on shots on target only.
- **Tennis**: rARKPA (rate, the last 52 weeks; ARKPA carries every earlier match and sits with the forecast pair, Noah left the lead to the
  context, Dec 18), ARKSV (count), rSPW+ / rRPW+ (sides) describe; ARK, the surface's own ARK column, SPW+ / RPW+,
  OVR (ATP: ARK + rARKPA + age), 1Y and FV predict. No single-match number and no doubles yet.
- **CS2 pro**: season ARKRWA (sARKRWA) and RAR describe, the ARKRWA rating predicts, teams read the ARK Ranking; the ARK Rating's form is the pick
  only where one team is described on its own (the ESEA pages).

