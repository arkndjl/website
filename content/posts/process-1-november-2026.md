+++
title = "PROCESS #1: Introducing ARKLOG / November Updates"
date = "2026-12-01T09:00:00-05:00"
author = "arkndjl"
authorTwitter = "ARKNDJL" #do not include @
tags = ["process", "arklog", "arkndjl.net", "monthly update", "models", "site data", "ovr", "xpm", "nhl", "nba", "nfl", "cfb", "cbb", "soccer", "cs2", "1nt", "laursen_111", "st. claire", "catalogue", "eephus.io", "playslugger.com"]
form = "process"
keywords = ["arklog", "process", "november 2026", "ovr", "xpm", "pwar", "dect", "nil", "ark stars", "team builder", "payrolls", "1nt", "laursen_111", "st. claire", "catalogue", "eephus.io", "playslugger.com", "site data"]
description = "November 2026 on arkndjl.net: ARKLOG, OVR, models and metrics that shipped and failed, team builders, new features, bug fixes, 1NT, LAURSEN_111, ST. CLAIRE and CATALOGUE, videos and articles, social data, milestones, and site data."
series = "process"
month = "2026-11"
showFullContent = false
readingTime = false
hideComments = true
draft = true
Toc = true

[gfx]
keys = [
  "ARKLOG, milestones, retests, forward logs, Philosophy, By sport, 269 tests",
  "rXPM, pXPM, VORX, ARK lean, ARK stars, NIL, Agency+, DECT",
  "OVR, 0-99, one line, shared across leagues, half and half, ties, Team OVR",
  "pWAR, 84 games, NHLe, Star%, replacement, payrolls, Surplus",
  "draft classes, projected college position, class rankings, CFP",
  "roster chain, depth chart, verdict, core, EXTEND (LT), CONTENDER",
  "sortable column, search, news ticker, calendar, your favs, iris",
  "eephus.io, playslugger.com, Baseball Articles",
  "1NT, 10-7, Kings Gambit, VOID ALUNE, ARK Rating, caster hub, ARKRANK world, LAURSEN_111",
  "CATALOGUE, curate the world, CREED, SHUFFLE, true size, cybergothic",
  "David Gabriel Georges, ARKMIX, Your Team Should Tank, video.exe, XPM",
  "page views, visitors, 75,000, followers, subscribers, 500 likes",
]
+++

This is the first monthly Process update. Each one catalogues everything that changed on the site that month: the models and metrics that shipped or failed, new features, bug fixes, eephus.io, playslugger.com, ST. CLAIRE, 1NT, LAURSEN_111, the videos and articles I released, and how the site and my accounts performed. [PROCESS #0](/posts/process-0-design-philosophy/) laid out the philosophy behind the design and the numbers. This one covers November.

## ARKLOG and Process

ARKLOG is the dated record of every change on the site. It now lives inside Process, alongside the traffic, build, and data tabs from the old site data page.

Every row is one merged change, with its date, section, and sport. A model or metric test also shows its verdict (shipped, part shipped, or failed), the held-out number that decided it, before and after, and its t. The failures sit beside the successes in the same detail, because people should know what has been tested, tried, and empirically shown not to work. It helps their research, and it documents everything I thought to try.

{{< image src="/img/process-1/arklog.png" alt="The ARKLOG log tab: filters by verdict, month, section, sport and area, a find box, and dated rows with shipped, part shipped and failed tags and their held-out numbers" position="center" >}}

ARKLOG is generated from the pull requests behind each change, so nothing in it is typed by hand. Inferring verdicts from write-ups by pattern proved unreliable, so I audited every test through #1304 against its own write-up and stored the corrected verdict, number, and t in a fix file. Every test now ends its write-up with one line stating the outcome, and that line is taken verbatim.

The calendar tab holds every sport's league dates, every step the site takes when a season turns, and each sport's current phase. The scoreboard tab tallies and charts the log by week, sport, area, and section, and any row, the scoreboard, or a sport's sheet exports as a GFX card. The updates tab lists these monthly posts beside each month's tallies.

{{< image src="/img/process-1/arklog-scoreboard.png" alt="The ARKLOG scoreboard: totals of changes, tests shipped, part shipped and failed, with charts by week, sport, area, and section" position="center" >}}

November had 912 merged changes and 269 tests, of which 103 shipped, 114 part shipped, and 52 failed, plus 35 research studies. October had 619 changes and 220 tests, with 99 shipped, 75 part shipped, and 46 failed.

{{< postchart "p1-months" >}}

{{< postchart "p1-weeks" >}}

{{< postchart "p1-sections" >}}

ARKLOG has a milestones tab now. It detects social, site, and log thresholds from the data itself, and on X it ranks my posts by likes and reposts instead of views. ARKLOG also lists my YouTube uploads, LAURSEN_111 streams, 1NT matches, articles, and ST. CLAIRE releases beside the changes, though none of those count as changes or tests.

{{< image src="/img/process-1/milestones.png" alt="The ARKLOG milestones tab: the next milestones with the count now, what is left to go and an estimated date, and the dated list of milestones already hit" position="center" >}}

Every test that failed or merits a later look now enters a retests registry with the date or season it comes due. A runner checks the registry twice a week, opens an issue when a test needs me to run it by hand, and only ever ships a pass. The retests tab shows all of them.

{{< image src="/img/process-1/retests.png" alt="The ARKLOG retests tab: each failed or deferred test with its due date and sport" position="center" >}}

I also started forward logs: dated, change-only copies of data the site reads and then overwrites, like injuries, news, depth charts, the weekly board vintages, agency rows, CFB offers, On3 NIL, and NHL lines. None of it is archived anywhere else I can read. Each log names the test it is being kept for.

Process moved out of ARKBOARD to its own page at /process/ and was reorganized. Overview traces the chain from data sources to mocks, with each sport's most descriptive and most predictive metric and its held-out R², the tests by week, the gates, and the latest tests. Philosophy sets out how I think about metrics and design across eight tabs, in my own words, with the ARKPHILOSOPHY card. ARKLOG is the log, Metrics covers FV, the FV scales, player value, and player odds, and Models covers team ratings, game models, drafts and mocks, and testing. Research and Data follow.

{{< image src="/img/process-1/process-overview.png" alt="The Process overview tab: the chain of sections with counts, the describe and predict metric for each sport with held-out R², tests by week, the gates and the latest tests" position="center" >}}

There is also a By sport section under Overview, with a page each for CFB, NFL, CBB, NBA, hockey, soccer, tennis, and CS2. Each page explains how that sport's value metrics, projections, OVR, FV, market models, and game models are built and tested. It links to the Metrics, Models, and Research entries instead of repeating them, so every fitted number on it originates elsewhere on the page. Each opens with the sport's most descriptive and most predictive metric, and below the text sit that sport's Philosophy figures, the charts of its linked metrics, its FV outcome tables, its studies, the sport sheet, and its ARKLOG tests by area. The research tabs are now football studies, basketball studies, and so on, since the sport names belong to the sport pages.

{{< image src="/img/process-1/by-sport.png" alt="The Process hockey page: the most descriptive and most predictive NHL metric with their held-out numbers, then the text on player value and projection with links to each glossary term" position="center" >}}

Every metric and term now has a glossary entry, with a window holding its formula, its held-out test, and charts drawn from the same data as its GFX card, and every one exports as a 16:9 card. Everything on the Process page is read from the live fits and refreshes after each board run.

Every acronym and metric label on the site now has a hover giving what it stands for, one line on what it is, and a link to its Process entry. That covers 524 labels.

## Models and Metrics

XPM got two articles this month. In the NBA, rXPM became the descriptive version (the number labeled XPM on the site) and pXPM the predictive one. rXPM now carries a team adjustment, which raised its fit to same-season team net rating from an R² of .640 to .647, and VORX moved onto the adjusted rXPM (R² .926 to .938, t = 2.33). pXPM was rebuilt as next season's XPM, shrunk toward a role mean by minutes and then aged. Its next-season RMSE is 1.187 against 1.238 for the old one-dial shrink (t = -7.28).

College basketball got its own XPM. Its rXPM takes a team's total from Barttorvik's game BPM and the split between teammates from BPM, and it tracked wins above bubble better than BPM in 19 of 19 seasons. pXPM in board form predicted next-season team strength better than BPM in all 14 seasons I tested (R² .746 against .643), so it replaced BPM in Next, next up, Transfer%, landing, and the depth grades, and WAR became VORX on XPM.

At the end of the month every value metric's card started showing it against the public metrics of its kind on the same held-out test, reported as it comes out, including where ours trails. That comparison drove another round of work on XPM. NBA XPM was tested side by side against D-BPM and D-DPM, with a shrink for rows that have no DPM line (R² .640 to .663), D-XPM gained a minutes-a-game term (R² .411 to .448), the defensive side of pXPM now reads the board's D-XPM (R² .657 to .674), and CBB O-XPM and D-XPM got a minutes shrink on every row (R² .629 to .659). The NBA DPOY voter model refit on the new D-XPM failed, and so did the comparisons of soccer GAR, NHL WAR, and college WAR against their public counterparts.

Alongside that, I audited every sport for its most descriptive metric (the one that best explains a season's results) and its most predictive (the one that best forecasts the next), held out. Every board now leads with whichever suits its context. Season boards, standouts, and awards lead with the descriptive pick. Projections, FV, next up, and mocks lead with the predictive one. A second pass on Nov 27 audited every model's inputs the same way and moved the predictive tabs and models onto predictive inputs (RMSE 1.301 to 1.185, t = 13).

Award races got two matching views. Predictive awards model the voters and the market. Conviction awards show who leads on this season's value alone, using SV and SVAR, which never borrow from another season.

The commitment model (ARK lean) improved in three steps: hometown distance (log loss 2.076 to 2.011, t = 21.7), ARK stars on the NFL index with outcome-fit tiers (2.011 to 1.962, t = 20.4), and On3 and Rivals visits and expert picks (1.962 to 1.896, t = 19.7).

The college basketball recruit board was built to mirror football's, with Y1 FV. ARK stars went platinum, and 5-star+ now means a recruit with better than even odds of being a top-64 pick. Every college player also carries a high school ARK star grade, from classes back to 2008 graded on the same index as the live recruit tabs. The correction for recruits missing from ESPN's signee list passed forward on 2020-21 (t = 4.94). Reading a lone service's grade on the industry scale failed.

Class rankings got classGFX, a 16:9 card for every school's class, then leads, visits, and four ARK star buckets. I also tested whether a class's top end wins more than its depth. Point for point they are equivalent (CFB t = .70, CBB t = .51), so the class score stays a plain sum.

{{< image src="/img/process-1/cfb-class-rankings.png" alt="The CFB class rankings board with ARK stars, class score, commits and ARK star buckets for each school" position="center" >}}

NIL was rebuilt on the budgets schools actually report, so yNIL is now each school's reported budget shared across its whole roster. Football position pay and the basketball mid-major levels are calibrated to the College Sports Commission's pay report, which cut the error on the Commission's percentiles from an RMSE of .451 to .226. A ledger of confirmed deals moves a player's yNIL and xNIL half way to the reported figure, lists the deal in the transactions tabs, and posts it to the news feed. A headline scanner adds to it every three hours.

Agencies got their own tab in football and basketball. Every row is sourced, and a player no source names stays out. The sweep covered the top 240 football players, the top 130 basketball players, and 265 recruits, and 272 rows have a source. The board began by ranking agencies on their clients' zNIL and ended the month on tendency scores, Deal+ and Breakout+, led by Agency+, a composite of Deal+ and the first-round picks an agency sends from 2027 on (Spearman with 2025-26 sends .22 to .37, then .26 once I stopped scaling low scores by client count, since a big roster should not be penalized per player). Agency pipelines failed as a term in transfer landing and the recruit leans (t = -.25).

{{< image src="/img/process-1/cfb-agencies.png" alt="The NIL agencies board led by Agency+, with Deal+, Breakout+, clients, college and recruit counts and FV sum" position="center" >}}

DECT (Declare, Even, College, Transfer) is a decision metric in dollars on the CFB and CBB draft boards. It shows which choice is worth most to a player, distinct from Ret% and Transfer%, which show what he will actually do. Declaring is his rookie deal and later earnings over the range of where he could be picked. College is what his own school would pay him next season plus the same draft value a year older, and Transfer is the same at his open market price. Each side is a certainty equivalent, because a player gets one career, and a sure dollar is worth more to him than the same dollar spread across several possible ones. Even means the top two sit within one standard error. Against who actually returned, the certainty equivalent raised the AUC from .46 to .56 in football.

{{< image src="/img/process-1/cfb-draft-dect.png" alt="The CFB draft board scrolled to Draft%, Ret%, DECT, Xfer% and the NIL columns, with Declare, Transfer and Even verdicts" position="center" >}}

A bigger role elsewhere failed as a transfer term (t = -.6), and DECT failed as an input to Ret%, Transfer%, and landing. The CBB Transfer% lead (t = 1.47 against a bar of 2) gets retested after the 2026-27 cycle.

Coach loyalty passed in two places: coach tenure in CBB Transfer% and a late coaching change in the CFB lean (log loss .8862 to .8831, t = 2.89). Players following their coach to a new school failed, and that also waits for 2026-27.

Anything I try in one sport gets tried in every sport with an analogue. The port pass on Nov 23 did that for every single-sport idea and shipped four display metrics. Re-picking a rating's settings each season passed in CS2, NHL, and CBB and failed in tennis, soccer, NFL, and NBA. Every sport now pairs a cumulative value metric with a rate, like VORX and XPM in the NBA or WAR and pXP/60 in the NFL. NHL WAR now splits traded players across their teams (R² .975 to .991, t = 5.34). In CS2, lower-tier matches in the player Elo (log loss .5522 to .5459, t = -4.2) and world rank and forfeit wins in the ARK Ranking (.6248 to .6025, t = -5.6) both shipped, and the ARK rating retunes monthly.

52 tests failed in November, among them national team play for soccer prospect FV, deep completions in the soccer game model, the CS2 market tests against bookmaker closes, a gradual fade of the CFB absence charge, the CFB QB-change era weighting, expert track-record weights in the recruit leans, draft pay in dollars in Ret%, and a postseason-only title layer in every sport. Each is in ARKLOG with its number.

## OVR

OVR is a 0-99 grade of a pro player's overall ability, the pro counterpart to FV. It reads each sport's most predictive rate: pXPM in the NBA, pWAR a 60 in the NHL scaled to a full season at a starter's TOI for his position, pXP/60 in the NFL, p/90 in soccer, ARK in tennis by tour, and the RWA rating in CS2. Nearly all of it happened on Nov 28, and I'll recount it in order.

{{< image src="/img/process-1/ovr.png" alt="The NBA overall board: OVR leftmost, then pXPM, minutes a game and every OVR input and projection, sorted by OVR" position="center" >}}

It began with the median starter at 75, the best player in a typical season at 97, and a cap of 99. Inputs went through three rounds, each tested leaving one season out on next season's rate, next season's value, and team results. An input survived only if it improved one of the three at t of 2 or more and worsened none past 1. In round one nothing beat pXPM alone in the NBA, and soccer took this season's SV, age, and position (team R² .801 to .808). Round two added minutes a game and age times the rate in the NBA (team R² .494 to .500, t = 3.67). Round three added teammates' rate, a top-end term, games share, and age by position, which moved NBA value r from .792 to .798 (t = 13.11) and lifted the top NHL defensemen four to six points (Hutson 89 to 95, Fox 90 to 95, Bouchard 89 to 94). Best earlier season and the spread of earlier seasons passed nowhere. Nothing passed for goalies.

OVR started as two slopes on each sport's rate. One straight line tracked next season's value more closely (NBA r .689 to .795, t = 34.53), so it is one line now, and replacement lands wherever the line puts it.

Then I widened the scale. The median starter became 80 instead of 75, with the line bending above 90 so nobody passes 99. NBA players ranked 10th to 30th had been compressed between 86 and 83, and afterward they ran from 88 to 84. That cost some fit to next season's value (NBA r .802 to .792, t = -8.8) while team R² rose (t = 2.88). I kept it anyway, because the middle of the league read too close together, and the steeper versions cost more (.785 and .776).

Next the scale was shared across leagues. 80 is now the fourth-best player on an average team in every league and 86 is the player ranked 0.8 times the number of teams. The NHL and soccer had been reading a few points above NBA players of the same rank, and setting the scale by rank and teams cost nothing held out (NBA r .792 to .794, t = 14.0).

The NFL was the hard call. One scale put only skill players at the top, so I first graded within position, even though held out it tracked next season's value worse (r .395 against .324, t = -5.65, 0 of 9 seasons). Then it went back the other way, sort of. Within position lost too much, one scale put thirty skill players in the top thirty, and every blend between them bought linemen and defenders at the top with correlation. I took half and half, which came out at r .387 against .395 on one scale (t = -1.46), with 22 skill players in the top thirty and Will Anderson at 14. I also tested whether each position group's projected XP is worth the same in team margin. One slope for all held (t = -0.25), though the running back slope came out at -1.68, which suggests backs absorb some of the line's credit.

I suspected offensive linemen were deflated. Their rates are simply clustered (a spread of .19 against .65 for receivers), and giving the line its own slope on next season's team margin returned .83 times everyone else's and did worse held out. So the credit is about right, which makes lifting them purely my choice. I made it anyway and set linemen to .7 within their position, knowing it costs a little held out (r .387 to .382), because twelve linemen in the top hundred did not look like football.

Ties go by minutes. I expected current XPM to break them, and it did worse than the unrounded grade (t = -6.70). This season's minutes picked the player with more value next season more often in the NBA (t = 3.61), the NHL (forwards t = 6.88, defence t = 4.17), and soccer (t = 6.75). NFL snaps fell short (t = 1.88), so NFL ties go by the unrounded grade.

Team OVR is the roster's OVR weighted by minutes, which beat last season's minutes, depth slots, and equal weights (NBA R² .699 against .579, t = 5.17). As a team model input OVR did no better than the rate it reads (NHL R² .517 to .522, t = .92), and as an FV anchor the pre-draft rank ordered NBA rookies better than FV did (Spearman .42 against .23). Both failed. So did OVR as an input to the pro team builder verdicts: beside this season's value it took correct calls from 67.9% to 67.2% in the NBA (t = -1.09) and from 62.2% to 61.8% in the NHL (t = -0.58), and the NFL has no history old enough to test.

Once OVR began beating the plain projections in places, I reran it through everything it had failed: the team models, the FV anchor, the builder verdicts, and payroll surplus. Nothing new shipped. The team inputs drew closer (NBA t 1.17, NHL t 1.18) without clearing the bar, the builder and FV anchor did not move, since the new terms only reorder players slightly, and surplus priced on OVR came in at t -1.27 in the NBA and -1.36 in the NHL against the surplus the site already shows. The one real lead: an NHL roster read through OVR called next season's record better than the same roster read through WAR in all eleven seasons (t -3.03).

Then I gave OVR some hockey context from MoneyPuck: where a forward starts his shifts, how much of his ice time is on the power play and penalty kill, and how his team fares with him on the bench. Defensive-zone starts and the off-ice share passed together for forwards (team R² .310 to .326, t 3.92, fifteen of eighteen seasons), and the off-ice share passed for defencemen (t 3.42). The power play and penalty kill shares both hurt team results and stayed out. After that the NHL roster read through OVR finally beat plain pWAR as a team input (t 2.19), though in the game model's lineup value it still lost to HPM on log loss.

When the new pWAR landed (below), I reran every round of OVR on it, and some of what had passed stopped passing, which is exactly the right kind of result. Forwards no longer need the career-minutes slope, because pWAR now shrinks each component separately. The grade takes this season's WAR weighted by his minutes instead (team R² t 4.15), last season's trend now passes, and teammates' rate and zone starts dropped out.

The first-year tab moved from hockey prospects into NHL rookies, with OVR on both. Among first-year NHL skaters OVR ordered defencemen better than pWAR (r .260 to .290, t = 2.07) and tied for forwards. Draft FV on top passed for forwards (t = 2.45). I held it for an hour, because the fading FV prior had failed that same day, then shipped it for forwards, where it moved 39 of them about a point each.

{{< image src="/img/process-1/nhl-first-year.png" alt="The NHL first-year tab: CHL and AHL first-year players with NHLe, position, age and size" position="center" >}}

On the site, OVR is the overall board under leaders in every pro sport, a column on the main boards, a tile on player cards in predictive contexts, team OVR on each ARK Ranking, and an explainer card on Process.

## Hockey, Replacement, and Payrolls

NHL pWAR was never on the scale of WAR, because it was fit to goal differential and only then converted to wins. Goalies were the worst case, at .012 a 60 against a next-season WAR of .048, so every starter showed 0.1 to 0.3. It is now fit on next season's WAR a 60, and the error fell for forwards (.00498 to .00429, t = -13.9), defencemen, and goalies, in 16 of 16 seasons each.

pWAR got a second pass the same night. What worked for forwards was letting each component of HPM (5 on 5 xG, assists, shooting, special teams, penalties) carry its own weight into next season's WAR instead of one blended number, which cut the error again (t = -5.30, 14 of 16 seasons). Defencemen did slightly better with their old WAR shrunk harder, at 3,200 minutes instead of 1,600 (t = -2.14). Most of the rest failed: minutes a game, centres aging differently than wingers, splitting even strength from special teams, and every goalie idea, one of which missed by two hundredths of a t. Those wait for next season. pWAR/84 is on the board now, his projected WAR over the games he actually played, which beat stretching it over his team's games. Soccer's p/90 borrowed the idea and it worked better there than anywhere, with offensive and defensive GAR as separate terms and an age line by position (t = -9.56, 10 of 10 seasons). Basketball and football had nothing pass. Along the way I found the NFL market prior had silently stopped loading because nflverse moved the contracts file, which is fixed.

The 2026-27 schedule is 84 games, and some code still assumed 82. The pace and season-share code reads 84 now, and the WAR board has a WAR/84 column. While there I checked the WAR scale: a replacement team comes out at 44.7, 44.6, and 46.3 points over 82 games from 2023-24 to 2025-26, with points = 1.75 x WAR + 52 (R² .92) last season.

Every hockey prospect skater has an NHLe column. The NHL API renamed Swedish and Finnish junior in 2025-26 (J20 Nationell to U20 Nationell, Fin-Jr. to U20 SM-sarja), so those players had been getting a fallback factor a quarter to a half too low. Four prospects rose a point once that was fixed. Three refits of the league factors failed (class-out MSE 87.31 to 87.96, 87.68, and 87.60), so the live factors stay.

The hockey prospect board has Star%, the chance of a 60+ outcome, about five players a class, and a column for the industry's rank minus ours. I tried to sharpen Star% with a second input for upside: age, NHLe, goal share, size, league, NHLe growth, pro games, and World Juniors. None passed held out, mostly because only 61 stars exist in the twelve classes it fits on, and the grade already knows what those inputs know. Goalies came closest at t = 1.24. It gets another look once the 2020 class matures.

Replacement levels are now refit on a schedule and by position. CBB VORX has a replacement line for each position (G -1.95, F -1.22, C -.74 for 2026-27), which passed on same-season win% (t = 5.8, 14 of 15 seasons) and next season's (t = 4.3). The same split failed in the NBA, which keeps one line at -1.4.

Payrolls are on the NFL, NBA, and NHL pages, and soccer has wages. Surplus, a roster's value at the league's price of a win minus pay above the minimum, passed against next season's win% in the NBA (t = -3.21) and NHL (t = -2.68) and failed in the NFL and MLS, so it shows only where it passed. Plain wins over payroll failed everywhere.

{{< image src="/img/process-1/payrolls.png" alt="The NBA payrolls board: every team's Eff+, surplus, payroll, cap share, space, tax and aprons" position="center" >}}

## College

Draft classes are ranked by strength in all-time FV in CFB, CBB, and hockey, on top, depth, and overall. Draft-day strength correlates with how the class turned out at r = .77 in CFB, and at -.59 in CBB and -.07 in hockey, which I did not expect.

Recruits now show a projected college position (log loss .645 to .567, t = 16.2), though it failed as an FV input in both sports. Class rankings cover every school and every commit. Points for commits only On3 lists failed held out (t = -2.05), so they count at their stars and add no points, and the 5-star+ class weight failed too (CFB t .75, CBB -.37). The CFB and CBB draft boards got a column for the consensus rank minus ours.

CBB live grades read one season line source every run (RMSE .301 to .242), and swapping XPM in for BPM there did nothing (t = -0.33). The U17 World Cup stats are registered as a soccer prospect test to score after 2029-30, since none of those players have outcomes yet.

The CFP bracket runs on the actual 2026 rules: the four Power Four champions get in whatever their rank, the best-ranked Group of Six team gets the fifth bid whether or not it wins its conference, and Notre Dame is in if it is top 12. The sim had also been playing each scheduled title game twice, once as a regular game and once as a title game picked from the standings. A listed title game is now played once, as listed. Standings has conference championships for CFB (every title game and its champion) and CBB (every tournament final and its champion, the automatic bids), and the CFB regular season is marked over across the site.

I ran two football studies at the end of the month. One asked whether a team down 14 that scores a touchdown should go for two immediately or kick. It should go for two: given two touchdowns and a stop it wins 56% of the time against 48% for kicking, worth 1.7 points of win probability overall.

## Team Builders

The college team builder was rebuilt to read as next season's team. Each plan opens with strength (projected Elo in football and ARK rating in basketball, with rank and xW), value, and NIL budget, followed by the field and the depth, portal, leaving, class, keep, moves, and targets tabs. Targets are the uncommitted recruits a school is in on, each with his chance of signing there.

{{< image src="/img/process-1/cfb-team-builder.png" alt="The CFB team builder for LSU: 2027 strength rank and xW from now to the plan, value, NIL budget and spend, and next season's starters and backups by position" position="center" >}}

The college builders now project three seasons ahead on a roster chain: each player returns next season at his chance to return, then stays at his class's rate, and the committed class joins. It beat current strength alone at every horizon in both sports, with basketball R² going from .659 to .683 one season out and football from .336 to .492 three seasons out. The full depth chart lists every player with a 15% chance to be there, ordered by his chance to start, which is his chance to be on the roster times his chance to win the job (football class t 18.2, incumbent t 5.2, transfer-in t 3.9). It opens with the position battles. Only guaranteed players are on the roster now, and transfer and recruit targets have their own tabs.

The NFL, NBA, and NHL got a pro team builder, with every contract and a verdict (extend, let walk, keep, or trade), five seasons against the cap, development, depth, and picks. The verdict judges each player against the replacement his money buys at his position, which beat carrying the season forward in the NFL (.555 to .591, t = 3.18) and NHL (.599 to .622). The NBA uses every new deal (.648 to .679). Core players are never traded or let go. I tested whether that is right and it is not (only 29% to 34% of core players read below the line went on to beat it), so the lean stays visible beside the verdict. A future score for every team failed against last season's record, so the page shows value under contract by season instead, with each team marked now, window, or rebuild.

{{< image src="/img/process-1/pro-builder.png" alt="The NBA team builder for Atlanta: money, committed salary by season, the plan, and the timeline of cap room, contracts, value, value rank, core and picks through 2030-31" position="center" >}}

On Nov 29 the extend verdict split into EXTEND (LT) and EXTEND (ST). Long means he is ahead of his replacement over three seasons, and short means only the one-season read is. That split is my call, since the one-season read only tied carrying the season forward (t .4 to .5). Verdicts for players 34 and over failed (NFL t 1.73), as did age curves by position in the NFL (t -3.76). Every team builder card, college and pro, also carries a team verdict: CONTENDER, LAST CALL, ASCENDING, HOLDING, or REBUILD, read from the projected rank over three seasons against the league's top seed group and its bottom third. It labels projections that were already tested and has no gate of its own.

The team builder GFX cards name their season and carry a strength band and OVR, and the pro cards are a plan, a window, and a depth chart.

## The Site

Much of the site itself changed too. Every sport page was regrouped into the same side strip (players, rosters, games, teams, market, recruits, draft, and model), with subtabs for views of one thing and a two-row menu on phones. Site search went into the header of every page, indexing players, teams, tabs, Process terms, and articles. There is a news ticker on every page, a /news/ page, and a daily news GFX. Every sport page has award races (predictive and conviction), and six have next up, the young players likeliest to break out, led by EDGE where it tests better. Standings carries official standings, playoff pictures, polls, leaders, scores, and games to watch for every sport. Every sport also got projected brackets, with the CFP committee's memory in the CFB bracket, era-adjusted all-time players and teams, and transactions with player values on every move. The GFX cards were overhauled with percentile colors, pixel bars, and boxed column groups, and gained weekly moves, recruit photos, and a recruit card with predictions, moves, and visits. The site also got a tip page with Ko-fi, and the donate page shows the top donors and donations.

Bug sweeps ran on Nov 1, 2, 5, 9, 11, 27, and 28. The Nov 27 audit alone covered data fixes (duplicates, lost names, and bogus FV moves), GFX cards, the CFB, CBB, NFL, NBA, and NHL pages, phone tables, filters, workflows, and the live site's shared code. The Nov 28 sweeps found that NBA payrolls had counted waived contracts as roster spots (Klay Thompson counted for both Dallas and Miami), that NHL players with accents had no WAR, and that the team builder had lost next-season strength on every run because the runners had no numpy. Every team dropdown is A to Z now. Deploys run after each data workflow, and a deploy check restarts the Cloudflare hook when a push stalls.

Every sport now rolls from one season to the next by itself. Each has a calendar with its league dates and phases (preseason, regular season, postseason, and offseason), plus the season, draft year, recruit class, and weekly post day every board reads. A workflow runs twice a day and performs each step on its date: it archives the finished season, advances the hard-coded years, confirms everything still builds and passes its tests, and reverts if anything fails. Whatever needs a manual step, like a refit, a freeze, or new source ids, opens an issue ahead of time.

Playoffs follow the real results. The NFL fixes every playoff game already played and shows the score, the NHL plays each series on from its real game count, and the UEFA knockouts use the real ties and the legs already played. ESEA advances to the next season by itself, and the CS2 Majors are a list (Singapore, Buenos Aires, Shanghai).

The CFB post moves to Monday from Dec 7 through the bowls and returns to Wednesday at the 2027 opener. Recruit classes roll to 2028-2030, on Jan 1 for CFB and Apr 7 for CBB.

{{< image src="/img/process-1/calendar.png" alt="ARKLOG calendar tab: every sport's league dates, the site's season steps and each sport's current phase" position="center" >}}

Every board now shows every stat as its own sortable column. There are no stat buttons, and filters only choose which rows you see. On phones the tables scroll sideways with the name pinned.

video.exe has a pixel YouTube player, the site has themed scrollbars, and every GFX title bar carries the sport's ball and a bigger title. Articles show their views and a favorite star from PROCESS #0 on. The article lists have a strip for search, type, tag, sort, and favorites, and your favs keeps the articles, songs, videos, teams, and players you starred. Every article has an articleGFX card. Video plays in the site players, song plays, and catalogue views are counted now and charted on the traffic tab beside the article views.

{{< image src="/img/process-1/home-video.png" alt="The video.exe player on the home page" position="center" >}}

On Nov 29 the site's accent changed from plum to iris (#5b46c2) on every page, every GFX title bar, and every piece of pixel art, all redrawn. I closed the month with a visual pass over the whole site and every GFX, desktop and phone, section by section. GFX title bars carry the min, max, and close glyphs, the 404 is a 404.exe window, team logos sit on the name's line in the ranking tables, the 1NT match log rows are half as tall, status bars stack whole on phones, and a card picker bug that drew no player card on projections and contract value is fixed. Charts, bars, menus, and windows open in pixel steps, and none of it moves under reduced motion.

## eephus.io and playslugger.com

eephus.io moved under ARKBOARD > baseball this month, and the baseball page is now Baseball Articles, since the baseball boards themselves live on eephus.io.

[eephus.io: placeholder. PROCESS #0 said the webmaster is porting the local build over to the live site. Noah confirms where that stands before publishing.]

[playslugger.com: placeholder. Noah adds the details of the build and the voicelines for Agentiq Sports closer to the publishing date.]

## Counter-Strike

1NT went 8-6 in ESEA Main for Season 59, finished 26th of 83, and made the playoffs. We beat Tractors 2-1 in our first series, and on Nov 29 we beat Kings Gambit 2-1 in the second, losing Cache 10-13 before taking Nuke 13-10 and Dust2 13-5. On Nov 30 we lost to VOID ALUNE 1-2 in the third round of the upper bracket. We won Anubis 13-7, lost Cache 4-13, and lost Inferno 14-16 in overtime. That puts us at 10-7 on the season and 11-10 in maps, and it drops us to the lower bracket, where we are still alive.

[Lower bracket result: fill from data/esea.json before publishing if it has been played.]

{{< image src="/img/process-1/1nt.png" alt="The 1NT page" position="center" >}}

On the site, 1NT got a season summary window and GFX, a milestones tab with every finish, playoff series, and division rank, the ESEA playoff bracket in double elimination, and Bo3 series pricing and box scores. Once the bracket was drawn, a stakes window started showing the odds of advancing, of the Season Finals, and of the title, along with the series wins each takes through the upper and the lower bracket, and stakesGFX puts that path on one card.

On Nov 30 I asked which of RWA (round win added) and ARK Rating should lead, and tested it. ARK Rating describes what happened better (one map R² .91 against .51), so it leads the box scores, the recap, the MVP tracker, and the season tables. RWA forecasts better (next match log loss .6021 against .6564, next season r .679 against .630), so it leads the previews, scouting, and the pricer. Every number on the 1NT page now comes from official maps only.

1NT also got an accolades tab, with a trophy case, player honors, league finishes, cups, and an MVP tracker of every map and series MVP. There is a caster hub now for Mikey, our caster, with twelve on-air windows, OBS scenes, and live rounds read from the caster's own CS2 client, which was his idea. Teams carry nationality flags, drawn as pixel flags for every country.

1NT's world rank is rebuilt too. ARKRANK world rates every region's ESEA results with division levels fit on the results, then bridges each region onto the pro scale through players whose pro lineup matches their ESEA five (held out, log loss .687 to .652, t = -4.94). It is one ladder of ARK-rated pro teams and this season's ESEA fives, and 1NT sits 719th of 936 in the world and 91st of 300 in North America. The CS2 ARK Ranking shows the whole world ladder with a region filter, and every team on it has a teamGFX card.

LAURSEN_111 got its own hub, separate from 1NT. It has PUG box scores from FACEIT and Premier, a form window, Elo and rating trends, the laursen111.log journal, now at entry #15, and a social data tab with goals, projections, and a milestone log. The daily recap was rebuilt on Nov 30: each day's six numbers against his 20 games before it, league matches and pugs apart, with charts and a 4:5 card. LAURSEN_111 also got a provisional FV of 20 on the CS2 prospects board.

{{< image src="/img/process-1/laursen.png" alt="The LAURSEN_111 page" position="center" >}}

## ST. CLAIRE and CATALOGUE

The ARKNDJL section was renamed ST. CLAIRE, with a new monogram, a shards logo, a stone texture, and a lilac, pearl, grey, and black palette. Music now shows each song's public play count.

CATALOGUE is the biggest thing I made for ST. CLAIRE this month. I built it now because I want to curate the world. It holds every piece I own or want, 294 so far, each cut out whole from its photo and set on a dark tile, with its own search and filter bar. Its tabs are PIECES, SHUFFLE, *OUTFITS, and CREED.

{{< image src="/img/process-1/catalogue.png" alt="The ST. CLAIRE CATALOGUE landing image: pixel cutouts of a jacket, a hoodie, a jersey, jeans, a bag and a sneaker beside the ST. CLAIRE mark" position="center" >}}

CREED is the philosophy underneath it, written as a list. It is silver, platinum, and copper hardware, favored over gold, and heavy jewelry, layered within itself, with rings, necklaces, and bracelets stacked. It is an inverted silhouette: voluminous, oversized tops and outerwear over fitted, close-cut lowerwear, with track pants and sweatpants exempt and shorts kept fitted with a short inseam. It is deliberate asymmetry, or "mismatch," across the body in tattoos, jewelry, and garments alike, a bracelet on the left wrist opposite an anklet on the right ankle, a tattoo on the left arm opposite one on the right thigh. It is elite mid-tier labels, selected on the ratio of quality to cost, combined with key statement luxury pieces, with no cap and no limit of one statement piece per outfit, which I think is a more realistic construction of a designer wardrobe. It is retro and vintage sports apparel, from the 1990s and Y2K back through the prewar era, and anything that predates Fanatics and its inferior quality, valued for how it wears and how it is designed. No franchises from different cities share an outfit, though one city across several sports is permissible. It is retro, vintage, and analog technology, and it is nocturne, gothic, cybergothic, and neogothic: dark, gothic architecture translated into clothing. The inspirations are Jean-Michel Basquiat, Antoni Gaudí, Hilma af Klint, Timothée Chalamet, Kanye West, New York, the Bronx, Brooklyn, Copenhagen, Freetown Christiania, Catalonia, and France.

{{< image src="/img/process-1/creed.png" alt="The CATALOGUE CREED tab: the philosophy as an all-caps list" position="center" >}}

It is the same philosophy as the rest of the site, organized maximalism and friction and things that look like a person chose them, applied to clothes. The CREED tab also has the keywords, a palette read from the cutouts themselves, and the brands and anti-brands.

SHUFFLE composes outfits from the catalogue. The browser reads each cutout's colors and scores an outfit on color rules (hue harmony, palette size, a neutral anchor, value contrast, near misses like black on navy, saturation balance, and echo), and it shows only outfits scoring 82 or higher. Every outfit is laid out at true size, each piece aligned on the garment itself, ignoring the edges of its photo: the waistband sits right under the top's hem, a shoe sits under each leg, necklaces hang layered from the collar, and nothing covers anything else except a worn bag or a necklace. The color score is a rule set and has not been fit to anything.

{{< image src="/img/process-1/shuffle.png" alt="The CATALOGUE SHUFFLE tab: a Mets tee, black track pants, boots and glasses laid out as an outfit, with its color score and the list of pieces" position="center" >}}

The outfits I star go to *OUTFITS, and any outfit exports as a 4:5 card. Piece and page view counts are public, on the traffic tab.

## Videos and Articles

The biggest video of the month was DAVID GABRIEL GEORGES 5*+ RB HS Highlights (ARKMIX) on Nov 23, at 22,161 views and 155 likes so far. It is the first video on the ARKNDJL channel to pass 1,000, 2,500, 5,000, and 10,000 views, all within four days. Travis Burgess (QB, North Carolina), Keisean Henderson (QB, Houston), and Luke Wafle (EDGE, USC) are on the CFB ARKLIST, with their ARKMIXes under upcoming on video.exe.

I also released the 1NT full VODs from ESEA Main Season 59 against THE GUILD (Nov 18) and Kaos (Nov 20), and nine LAURSEN_111 shorts since Nov 16, the most watched being "insane spraydown ez reads" at 2,407 views.

Your Team Should Tank is on video.exe now, numbered by episode, beside LAURSEN_111 and ARKNDJL.

I published [How the ARKBOARD Works](/posts/arkboard-every-feature/) on Nov 2, [27 Strategy Questions, Answered](/posts/arkboard-research-27-questions/) on Nov 2, [Introducing XPM: Predictiveness, Stability, & Formulation Process](/posts/introducing-xpm/) on Nov 24, [Introducing XPM for College Basketball](/posts/introducing-cbb-xpm/) on Nov 26, and [PROCESS #0: My Design Philosophy, Anti-Minimalism, and the Beauty of Friction](/posts/process-0-design-philosophy/) on Nov 27, which has 88 views and 5 favorites so far.

## Social and Site Data

The site averaged 805 page views and 1,120 visitors a day in November, against 368 and 453 in October, so traffic more than doubled. The month totalled 24,153 page views and 33,594 visitors. The best day for page views was Nov 29 (1,783), the best for visitors was Nov 30 (1,920), and Nov 23 was the first day over 1,500 visitors (1,718). The site passed 75,000 total visitors on Nov 21 and 75,000 total page views on Nov 28. At this pace it reaches 100,000 visitors around Dec 10.

{{< postchart "p1-traffic" >}}

{{< postchart "p1-days" >}}

{{< image src="/img/process-1/traffic.png" alt="The ARKLOG traffic tab: views by day for 90 days, the weekly growth trend, traffic by weekday and by country" position="center" >}}

Tracking began on Nov 17 for LAURSEN_111 and Nov 18 for ARKNDJL. Since then @ARKNDJL on X went from 2,420 followers to 2,476, and the ARKNDJL YouTube channel from 17 subscribers to 25, mostly off the David Gabriel Georges video. My post about Drew Mestemaker on Nov 29 was my first past 500 likes, and it sits at 975 likes and about 93,000 views.

{{< postchart "p1-x" >}}

LAURSEN_111 went from 274 to 279 followers on Twitch, 100 to 111 on TikTok, and 38 to 45 on X, and held at 42 on YouTube. TikTok passed 100 followers on Nov 17. The best stream was the VOID ALUNE series on Nov 30, which ran about three and a half hours and peaked at 44 viewers, against a previous high of 16.

{{< postchart "p1-laursen" >}}

ARKLOG itself passed 250 tests logged on Nov 2, 1,000 changes logged on Nov 17, and 1,500 changes logged on Nov 30. It ended the month at 1,532 changes and 489 tests, of which 202 shipped, 189 part shipped, and 98 failed. PROCESS #0 became the first article with 5 favorites on Nov 30.
