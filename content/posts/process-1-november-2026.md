+++
title = "PROCESS #1: Introducing ARKLOG / November Updates"
date = "2026-12-01T09:00:00-05:00"
author = "arkndjl"
authorTwitter = "ARKNDJL" #do not include @
tags = ["process", "arklog", "arkndjl.net", "monthly update", "models", "site data", "ovr", "xpm", "nhl", "nba", "nfl", "cfb", "cbb", "soccer", "cs2", "1nt", "laursen_111", "st. claire", "catalogue", "ytst"]
form = "process"
keywords = ["arklog", "process", "november 2026", "ovr", "xpm", "pwar", "dect", "nil", "ark stars", "team builder", "payrolls", "1nt", "laursen_111", "st. claire", "catalogue", "your team should tank", "site data"]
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
  "friends, Economics degree, playslugger.com, eephus.io, Geese, Ethel Cain",
  "ARKLOG, milestones, retests, forward logs, Philosophy, By sport, 256 tests",
  "rXPM, pXPM, VORX, ARK lean, ARK stars, NIL, Agency+, DECT",
  "OVR, 0-99, one line, shared across leagues, half and half, ties, Team OVR",
  "pWAR, 84 games, NHLe, Star%, replacement, payrolls, Surplus",
  "draft classes, projected college position, class rankings, CFP",
  "roster chain, depth chart, verdict, core, EXTEND (LT), CONTENDER",
  "sortable column, search, news ticker, calendar, your favs, iris",
  "1NT, 8-6, Tractors, Kings Gambit, RWA, LAURSEN_111",
  "CATALOGUE, curate the world, CREED, SHUFFLE, piece stars, cybergothic",
  "David Gabriel Georges, ARKMIX, Your Team Should Tank, State of the NBA, XPM",
  "page views, visitors, 75,000, followers, subscribers, 500 likes",
]
+++

This is the first monthly Process update. Every month I will write one of these going through everything that changed on the site, including the models and metrics that shipped or failed, new features, bug fixes, 1NT, LAURSEN_111, ST. CLAIRE, the videos and articles I put out, and how the site and my accounts did, and I will also write about whatever else was going on with me that month, since the site does not get built by somebody with nothing else going on. [PROCESS #0](/posts/process-0-design-philosophy/) goes through why the site looks the way it does and why the numbers are built the way they are, and this one goes through what happened in November.

## November

The most important thing to me this month has been continuing to spend time with my friends, plugging away at my jobs and my hobbies, making a deep playoff run with 1NT, and making CATALOGUE for my ST. CLAIRE project, and everything further down this page got done around those things.

I'm still plugging away on my Economics degree, and I'm excited about the Spring semester.

[playslugger.com: placeholder. Noah adds the details of the build and the voicelines for Agentiq Sports closer to the publishing date.]

[eephus.io: placeholder. PROCESS #0 said the webmaster is porting the local build over to the live site. Noah confirms where that stands before publishing.]

I've been listening to a lot of Geese and Ethel Cain, and the post I made on Nov 19 saying that Geese is the best band of my generation, and that it's not even close, was the first post of mine to pass 100 and then 250 likes.

## ARKLOG and Process

ARKLOG is the dated record of every change on the site, and it now lives inside Process along with the traffic, build, and data tabs from the old site data page.

Every row in ARKLOG is one merged change, with its date, the section of the site it belongs to, and its sport. A model or metric test also shows whether it shipped, part shipped, or failed, along with the held-out number that decided it (before and after) and its t. The failures are in there with everything else, because people should know what has been tested, tried, and proven to not work, and it helps them with their own research, and it shows everything I've thought of trying even when it didn't work.

{{< image src="/img/process-1/arklog.png" alt="The ARKLOG log tab: filters by verdict, month, section, sport and area, a find box, and dated rows with shipped, part shipped and failed tags and their held-out numbers" position="center" >}}

ARKLOG is built from the pull requests behind every change, so nothing in it is typed in by hand. Reading a verdict out of a write-up by pattern got a lot of them wrong, so I read every test through #1304 against its write-up and kept the reviewed verdict, number, and t in a fix file, and from now on every test ends its write-up with one line that says what happened, and that line is taken as written.

The calendar tab has every sport's league dates, every step the site takes when a season turns, and where each sport is right now. The scoreboard tab has the tallies and charts by week, sport, area, and section, and each row, the scoreboard, and each sport's sheet can be pulled as a GFX card. The updates tab lists these monthly posts next to each month's tallies.

{{< image src="/img/process-1/arklog-scoreboard.png" alt="The ARKLOG scoreboard: totals of changes, tests shipped, part shipped and failed, with charts by week, sport, area, and section" position="center" >}}

Through Nov 29 there were 849 merged changes and 256 tests in November, and of those tests 95 shipped, 111 part shipped, and 50 failed, and there were also 35 research studies. In October there were 619 changes and 220 tests, with 99 shipped, 75 part shipped, and 46 failed.

{{< postchart "p1-months" >}}

{{< postchart "p1-weeks" >}}

{{< postchart "p1-sections" >}}

ARKLOG has a milestones tab now, which finds social, site, and log thresholds in the data by itself, so nothing on it is typed in, and on X it counts my posts by likes and reposts and not by views. ARKLOG also lists my YouTube uploads, LAURSEN_111 streams, 1NT matches, articles, and ST. CLAIRE releases next to the changes, but those never count as changes or tests.

{{< image src="/img/process-1/milestones.png" alt="The ARKLOG milestones tab: the next milestones with the count now, what is left to go and an estimated date, and the dated list of milestones already hit" position="center" >}}

Every test that failed or that needs a later look is in a retests registry now, with the date or the season it is due, and a runner checks it twice a week and opens an issue when a test needs me to run it by hand, and it only ever ships a pass. The retests tab in ARKLOG shows all of them, each with the date it comes due.

{{< image src="/img/process-1/retests.png" alt="The ARKLOG retests tab: each failed or deferred test with its due date and sport" position="center" >}}

I also started forward logs, which are dated, change-only copies of data the site reads and then writes over, like injuries, news, depth charts, the weekly board vintages, agency rows, CFB offers, On3 NIL, and NHL lines. None of that has a history anywhere else I can read, so each log names the test it is being kept for, and the tests will get run once the logs are long enough to mean something.

This month Process moved out of ARKBOARD to its own page at /process/, and it was rebuilt into its own sections. Overview has the chain from data sources to mocks, each sport's most descriptive and most predictive metric with its held-out R², the tests by week, the gates, and the latest tests. Philosophy goes through how I think about metrics and design in eight tabs, in my own words, with the ARKPHILOSOPHY card, ARKLOG is the log, Metrics has FV, the FV scales, player value, and player odds, and Models has team ratings, game models, drafts and mocks, and testing, and Research and Data come after those.

{{< image src="/img/process-1/process-overview.png" alt="The Process overview tab: the chain of sections with counts, the describe and predict metric for each sport with held-out R², tests by week, the gates and the latest tests" position="center" >}}

Process also has a By sport section now, right under Overview, with one page each for CFB, NFL, CBB, NBA, hockey, soccer, tennis, and CS2. Each page goes through how that sport's value metrics, projections, OVR, FV, market models, and game models are built and tested, and it links to the Metrics, Models, and Research entries instead of repeating them, so every fitted number on it comes from somewhere else on the page. Each page starts with the sport's most descriptive and most predictive metric and its held-out number, and under the text are the Philosophy figures for that sport, the charts of the metrics it links to, its FV outcome tables, its studies, the sport sheet, and its tests from ARKLOG, counted by area. The research tabs are called football studies, basketball studies, and so on now, since the sport names belong to the sport pages.

{{< image src="/img/process-1/by-sport.png" alt="The Process hockey page: the most descriptive and most predictive NHL metric with their held-out numbers, then the text on player value and projection with links to each glossary term" position="center" >}}

Every term has a window with its formula, its held-out test, and charts drawn from the same data as its GFX card, and every term can be pulled as a 16:9 card. Each sport also has a sheet with its lead metrics, every term by tab, its studies, and its test record, and everything on the Process page is read from the live fits and refreshes after every board run.

Every acronym and metric label on the site now has a hover that tells you what it stands for, gives one line on what it is, and links to its Process entry, which covers 447 terms.

## Models and Metrics

XPM got two articles this month. In the NBA, rXPM became the descriptive version (the number labeled XPM on the site) and pXPM became the predictive version. rXPM now carries a team adjustment, which took its fit to same-season team net rating from an R² of .640 to .647, and VORX moved onto the team-adjusted rXPM (R² .926 to .938, t = 2.33). pXPM was rebuilt as next season's XPM, shrunk toward a role mean by minutes, and aged, and its next-season RMSE is 1.187 against 1.238 for the old one-dial shrink (t = -7.28).

College basketball got its own XPM as well. Its rXPM takes Barttorvik's game BPM for a team's total and BPM for the split between teammates, and it tracked wins above bubble better than BPM in 19 of 19 seasons. pXPM in board form predicted next-season team strength better than BPM in all 14 seasons I tested, with an R² of .746 against .643, so it replaced BPM in Next, next up, Transfer%, landing, and the depth grades, and WAR became VORX on XPM.

Alongside the XPM work, I ran an audit of every sport to find its most descriptive metric (the one that best explains a season's results) and its most predictive metric (the one that best predicts the next season), held out, and every board now leads with the right one for its context. Descriptive tabs like season boards, standouts, and awards lead with the descriptive pick, and predictive tabs like projections, FV, next up, and mocks lead with the predictive pick. A second pass on Nov 27 checked every model's inputs the same way and moved the predictive tabs and models onto predictive inputs (RMSE 1.301 to 1.185, t = 13).

Award races got two views to match. Predictive awards model the voters and the market, and conviction awards show who leads on this season's value alone, using SV and SVAR, which are season-only value metrics that never borrow from another season.

On the recruiting side, the commitment model (ARK lean) improved in three steps: hometown distance (log loss 2.076 to 2.011, t = 21.7), ARK stars on the NFL index with outcome-fit tiers (2.011 to 1.962, t = 20.4), and On3 and Rivals visits and expert picks (1.962 to 1.896, t = 19.7).

The college basketball recruit board was built to match football, with Y1 FV. ARK stars went platinum, and 5-star+ now means a recruit with better than even odds of being a top-64 pick. Every college player now also has a high school ARK star grade, from classes back to 2008 graded with the same index as the live recruit tabs. The correction for recruits off ESPN's signee list passed forward on 2020-21 (t = 4.94), and reading a lone service's grade on the industry scale failed.

Class rankings got classGFX, a 16:9 card for every school's class, and then leads, visits, and four ARK star buckets. I also tested whether the top end of a class wins more than its depth, and point for point they are worth the same (CFB t = .70, CBB t = .51), so the class score stays a plain sum.

{{< image src="/img/process-1/cfb-class-rankings.png" alt="The CFB class rankings board with ARK stars, class score, top end, depth and ARK star buckets for each school" position="center" >}}

In the market tabs, NIL was rebuilt on the budgets schools actually report, so yNIL is now each school's reported budget shared by its whole roster. Football position pay and the basketball mid-major levels are set on the College Sports Commission's pay report, and the mid-major change took the error on the Commission's percentiles from an RMSE of .451 to .226. A ledger of confirmed deals moves a player's yNIL and xNIL half way to the reported number, lists the deal in the transactions tabs, and posts it to the news feed, and a headline scanner adds deals to it every three hours.

Agencies got their own tab in football and basketball, where every row comes from a source, and a player no source names stays out. The sweep searched the top 240 football players, the top 130 basketball players, and 265 recruits, and 272 rows have a source. The board started out ranking agencies by their clients' zNIL, and by the end of the month it showed tendency scores instead, Deal+ and Breakout+, with Agency+ as the lead column, built from Deal+ and the first-round picks an agency sends from 2027 on (Spearman with 2025-26 sends .22 to .37, then .26 after I stopped scaling low scores by client count, since a big roster should not be charged per player for a low score). Agency pipelines failed as a term in transfer landing and the recruit leans (t = -.25).

{{< image src="/img/process-1/cfb-agencies.png" alt="The NIL agencies board led by Agency+, with Deal+, Breakout+, clients, college and recruit counts and FV sum" position="center" >}}

DECT (Declare, Even, College, Transfer) is a decision metric in dollars on the CFB and CBB draft boards. It shows which choice is worth the most to a player, separate from Ret% and Transfer%, which show what he will actually do. Declaring is his rookie deal and later earnings over the spread of where he could be picked, College is what his own school would pay him next season plus the same draft value a year older, and Transfer is the same on his open market price. Each side is a certainty equivalent, because a player only gets one career and a sure dollar counts for more than the same dollar spread over a few possible careers, and Even means the top two are within one standard error. Against who actually went back, the certainty equivalent raised the AUC from .46 to .56 in football.

{{< image src="/img/process-1/cfb-draft-dect.png" alt="The CFB draft board scrolled to Draft%, Ret%, DECT, Xfer% and the NIL columns, with Declare, Transfer and Even verdicts" position="center" >}}

A bigger role elsewhere failed as a transfer term (t = -.6), and DECT failed as an input to Ret%, Transfer%, and landing. The CBB Transfer% lead (t = 1.47 against a bar of 2) will be retested after the 2026-27 cycle.

Coach loyalty passed in two places. Coach tenure in CBB Transfer% and a late coach change in the CFB lean took log loss from .8862 to .8831 (t = 2.89). Players following their coach to a new school failed, and that will be retested after the 2026-27 cycle.

Across every sport, anything I try in one sport gets tried in every sport that has an analogue. The port pass on Nov 23 tried every single-sport idea everywhere and shipped four display metrics. Re-picking a rating's settings every season passed in CS2, NHL, and CBB and failed in tennis, soccer, NFL, and NBA. Every sport now has a cumulative and a rate value metric side by side, like VORX and XPM in the NBA or WAR and pXP/60 in the NFL. NHL WAR now splits traded players across their teams (R² .975 to .991, t = 5.34). In CS2, lower-tier matches in the player Elo (log loss .5522 to .5459, t = -4.2) and the world rank and forfeit wins in the ARK Ranking (.6248 to .6025, t = -5.6) both shipped, and the ARK rating now retunes every month.

50 tests failed in November, including the soccer national team play test for prospect FV, deep completions in the soccer game model, the CS2 market tests against bookmaker closes, a gradual fade of the CFB absence charge, the CFB QB-change era weighting, expert track-record weights in the recruit leans, draft pay in dollars in Ret%, and a postseason-only title layer in every sport. Every one of them is in ARKLOG with its number.

## OVR

OVR is a 0-99 grade of a pro player's overall skill, the pro counterpart to FV, in every pro sport. It reads each sport's most predictive rate, which is pXPM in the NBA, pWAR a 60 in the NHL put on a full season at a starter's TOI for his position, pXP/60 in the NFL, p/90 in soccer, ARK in tennis by tour, and the RWA rating in CS2. Almost all of it happened on Nov 28, and I am going to go through it in the order it happened.

{{< image src="/img/process-1/ovr.png" alt="The NBA overall board: OVR leftmost, then pXPM, minutes a game and every OVR input and projection, sorted by OVR" position="center" >}}

It started with the median starter at 75 and the best player in a typical season at 97, with a cap of 99, and it went through three rounds of inputs, each tested leaving one season out on next season's rate, next season's value, and team results, and an input was kept only if it was better on one of the three at t of 2 or more and worse on none past 1. Nothing beat pXPM alone in the NBA in round one, and soccer took this season's SV, age, and position (team R² .801 to .808). Round two added minutes a game and age times the rate in the NBA (team R² .494 to .500, t = 3.67), and round three added teammates' rate, a top-end term, games share, and age by position, which moved NBA value r from .792 to .798 (t = 13.11) and moved the top NHL defensemen up four to six points (Hutson 89 to 95, Fox 90 to 95, Bouchard 89 to 94). Best earlier season and the spread of earlier seasons passed nowhere, and nothing passed for goalies.

OVR started as two slopes on each sport's rate, and one straight line followed next season's value more closely (NBA r .689 to .795, t = 34.53), so it is one line now, and replacement lands wherever the line puts it.

After that I spread the scale out, so that the median starter was 80 instead of 75, with the line bending above 90 so nobody passes 99. The NBA players ranked 10th to 30th used to sit between 86 and 83, and after the change they ran from 88 to 84. That cost some of the fit to next season's value (NBA r .802 to .792, t = -8.8) while team R² went up (t = 2.88), and I kept it anyway because the middle of the league read too close together, and the steeper versions I tried cost more (.785 and .776).

Then the scale went shared across leagues. 80 is now the fourth-best player on an average team in every league and 86 is the player ranked 0.8 times the number of teams, because the NHL and soccer were reading a few points above NBA players of the same rank, and setting it by rank and teams cost nothing held out (NBA r .792 to .794, t = 14.0).

The NFL was the hard call. One scale put only skill players at the top, so I first graded NFL OVR within each position, even though held out it followed next season's value less closely (r .395 against .324, t = -5.65, 0 of 9 seasons), and then it went back the other way, sort of. Within position lost too much, one scale put thirty skill players in the top thirty, and every blend I tried between them paid for linemen and defenders at the top in correlation, so I took half and half, which came out at r .387 against .395 on one scale (t = -1.46) with 22 skill players in the top thirty and Will Anderson in at 14. I also tested whether each NFL position group's projected XP is worth the same in team margin, and one slope for all of them held (t = -0.25), although the running back slope came out at -1.68, which suggests backs get some of the line's credit.

I also thought offensive linemen were deflated, and what I found is that their rates are just close together (a spread of .19 against .65 for receivers), and when I gave the line its own slope on next season's team margin it came out at .83 times everyone else and did worse held out, so the credit is about right, and lifting them is a choice and not a fix. I made the choice anyway, and lifted offensive linemen to .7 within their position on purpose, knowing it costs a little held out (r .387 to .382), because twelve linemen in the top hundred did not look like football.

Ties go by minutes now. I thought current XPM would break them, and it was worse than the unrounded grade (t = -6.70), but this season's minutes picked the player with more value next season more often in the NBA (t = 3.61), the NHL (forwards t = 6.88, defence t = 4.17), and soccer (t = 6.75), and NFL snaps fell short (t = 1.88), so NFL ties go by the unrounded grade.

Team OVR is the roster's OVR weighted by minutes, and minutes beat last season's minutes, depth slots, and equal weights (NBA R² .699 against .579, t = 5.17). OVR as a team model input did no better than the rate it reads (NHL R² .517 to .522, t = .92), and as an FV anchor the pre-draft rank ranked NBA rookies better than FV did (Spearman .42 against .23), so both of those failed. OVR as an input to the pro team builder verdicts failed too, since beside this season's value it took right calls from 67.9% to 67.2% in the NBA (t = -1.09) and from 62.2% to 61.8% in the NHL (t = -0.58), and the NFL has no history old enough to test yet.

Once OVR started beating the plain projections in a few places I went back and ran it through everything it had failed in before, the team models, the FV anchor, the pro team builder verdicts, and payroll surplus. Nothing new shipped, the team inputs moved closer (NBA t 1.17, NHL t 1.18) but not over the line, the builder and the FV anchor did not move at all since the new terms only reorder players a little, and surplus priced on OVR came in at t -1.27 in the NBA and -1.36 in the NHL against the surplus the site already shows. The one real lead was that an NHL roster read through OVR called next season's record better than the same roster read through WAR in all eleven seasons (t -3.03).

Then I tried giving OVR some context for hockey players, pulled from MoneyPuck, which was where a forward starts his shifts, how much of his ice time comes on the power play and the penalty kill, and how his team does with him on the bench. Defensive-zone starts and the off-ice share passed together for forwards (team R² .310 to .326, t 3.92, fifteen of eighteen seasons), the off-ice share passed for defencemen (t 3.42), and the power play and penalty kill shares both cost team results, so they stayed out. After that the NHL roster read through OVR finally beat the plain pWAR as a team input (t 2.19), although swapping it into the game model's lineup value still lost to HPM on log loss.

When the new pWAR landed (more on that below) I reran every round of OVR on it, and some of what had passed stopped passing, which I think is the right kind of result. Forwards no longer need the career-minutes slope because pWAR now shrinks each part on its own, so the grade takes this season's WAR weighted by his minutes instead (team R² t 4.15), last season's trend passes now when it did not before, and teammates' rate and zone starts fell out.

The first-year tab moved from hockey prospects into NHL rookies, with OVR on both. Among first-year NHL skaters OVR ranked defencemen better than pWAR did (r .260 to .290, t = 2.07) and tied for forwards, and draft FV on top passed for forwards (t = 2.45), and after holding it for an hour because the fading FV prior had failed the same day, I shipped it for forwards, where it moved 39 first-year forwards about a point each.

{{< image src="/img/process-1/nhl-first-year.png" alt="The NHL first-year tab: CHL and AHL first-year players with NHLe, position, age and size" position="center" >}}

On the site OVR is the overall board under leaders in every pro sport, a column on the main boards, a tile on the player cards whenever the context is predictive, team OVR on each ARK Ranking, and an explainer card on Process.

## Hockey, Replacement, and Payrolls

NHL pWAR was never on the scale of WAR, because it was fit to goal differential and then put into wins. Goalies were the worst of it, at .012 a 60 against a next-season WAR of .048, so every starter showed 0.1 to 0.3. It is fit on next season's WAR a 60 now, and the error fell for forwards (.00498 to .00429, t = -13.9), defencemen, and goalies, in 16 of 16 seasons each.

pWAR got a second pass the same night, and the thing that worked for hockey forwards was letting each piece of HPM carry its own weight into next season's WAR instead of one blended number, the 5 on 5 xG, the assists, the shooting, the special teams, the penalties, which cut the error again (t = -5.30, 14 of 16 seasons), and defencemen did a little better with their old WAR shrunk harder, 3,200 minutes instead of 1,600 (t = -2.14). Most of what I tried did not hold, minutes a game, centres aging differently than wingers, splitting even strength from special teams, and every goalie idea, one of them missing by two hundredths of a t, so those wait for next season. pWAR/84 is on the board now, his projected WAR stretched over the games he actually played, which beat stretching it over his team's games. Soccer's p/90 took the same idea and it worked better there than anywhere, offense and defense GAR as their own terms and an age line by position (t = -9.56, 10 of 10 seasons), while basketball and football had nothing pass, and along the way I found the NFL market prior had quietly stopped loading because nflverse moved the contracts file, which is fixed.

The 2026-27 schedule is 84 games, and some of the code still took a season as 82, so the pace and season-share code reads 84 now, and the WAR board has a WAR/84 column. While I was in there I checked the WAR scale, and a replacement team comes out at 44.7, 44.6, and 46.3 points over 82 games from 2023-24 to 2025-26, with points = 1.75 x WAR + 52 (R² .92) last season.

Every hockey prospect skater has an NHLe column now. The NHL API renamed Swedish and Finnish junior in 2025-26 (J20 Nationell to U20 Nationell, Fin-Jr. to U20 SM-sarja), so those players were getting a fallback factor a quarter to a half too low, and four prospects moved up a point once that was fixed. Three refits of the league factors all failed (class-out MSE 87.31 to 87.96, 87.68, and 87.60), so the live factors stay.

The hockey prospect board has Star% now, the chance of a 60+ outcome, which is about five players a class, and a column for the industry's rank minus ours. I tried to make Star% better with a second input for upside, everything from age and NHLe to goal share, size, league, NHLe growth, pro games, and World Juniors, and none of it passed held out, mostly because there are only 61 stars in the twelve classes it fits on and the grade already knows what those inputs know. Goalies came closest at t = 1.24, and it gets another look once the 2020 class matures.

Replacement levels are refit on a schedule and by position now. CBB VORX has a replacement line for each position (G -1.95, F -1.22, C -.74 for 2026-27), which passed on same-season win% (t = 5.8, 14 of 15 seasons) and next season's (t = 4.3). The same split failed in the NBA, so the NBA keeps one line at -1.4.

Payrolls are on the NFL, NBA, and NHL pages, and soccer has wages. Surplus, a roster's value at the league's price of a win minus pay above the minimum, passed against next season's win% in the NBA (t = -3.21) and NHL (t = -2.68) and failed in the NFL and MLS, so it only shows in the two leagues where it passed, and plain wins over payroll failed everywhere.

{{< image src="/img/process-1/payrolls.png" alt="The NBA payrolls board: every team's Eff+, surplus, payroll, cap share, space, tax and aprons" position="center" >}}

## College

Draft classes are ranked by strength in all-time FV in CFB, CBB, and hockey, on top, depth, and overall. Draft-day strength lines up with how the class turned out at r = .77 in CFB, and at -.59 in CBB and -.07 in hockey, which I did not expect.

Recruits show a projected college position now (log loss .645 to .567, t = 16.2), but it failed as an FV input in both sports. Class rankings rank every school and every commit, and the points for commits only On3 lists failed held out (t = -2.05), so they count at their stars and add no points, and the 5-star+ class weight failed too (CFB t .75, CBB -.37). The CFB and CBB draft boards got a column for the consensus rank minus ours.

CBB live grades read one season line source every run (RMSE .301 to .242), and swapping XPM in for BPM there did nothing (t = -0.33). The U17 World Cup stats are registered as a soccer prospect test to score after 2029-30, because none of those players have outcomes yet.

The CFP bracket runs on the actual 2026 rules now, where the four Power Four champions get in whatever their rank, the best-ranked Group of Six team gets the fifth bid whether or not it wins its conference, and Notre Dame is in if it is top 12. The sim had also been playing each scheduled title game twice, once as a regular game and once as its own title game picked from the standings, so now a listed title game is played once, as listed. Standings has conference championships for CFB (every title game and its champion) and CBB (every tournament final and its champion, the automatic bids), and the CFB regular season is marked over across the site.

I also ran two football studies at the end of the month, one of which was whether a team down 14 that scores a touchdown should go for two right away or kick, and it should go for two, since given two touchdowns and a stop it wins 56% of the time against 48% for kicking, which is worth 1.7 points of win chance overall.

## Team Builders

The college team builder was rebuilt to read as next season's team. Each plan opens with strength (projected Elo in football and ARK rating in basketball, with rank and xW), value, and NIL budget, followed by the field and the depth, portal, leaving, class, keep, moves, and targets tabs. Targets are the uncommitted recruits a school is in on, with the chance that each one signs there.

{{< image src="/img/process-1/cfb-team-builder.png" alt="The CFB team builder for LSU: 2027 strength rank and xW from now to the plan, value, NIL budget and spend, and next season's starters and backups by position" position="center" >}}

The college team builders project the next three seasons on a roster chain now, where each player is back next season at his chance to be back, then stays at his class's rate, and the committed class joins. It beat strength now alone at every horizon in both sports, with basketball R² going from .659 to .683 one season out and football from .336 to .492 three seasons out. The full depth chart lists every player with a 15% chance to be there, ordered by the chance he starts, which is his chance to be on the roster times his chance to win the job (football class t 18.2, incumbent t 5.2, transfer-in t 3.9), and it opens with the position battles. Only guaranteed players are on the roster now, and transfer and recruit targets have their own tabs.

The NFL, NBA, and NHL got a pro team builder, with every contract and a verdict (extend, let walk, keep, or trade), five seasons against the cap, development, depth, and picks. The verdict judges each player against the replacement his money buys at his position, which beat carrying the season forward in the NFL (.555 to .591, t = 3.18) and NHL (.599 to .622), and the NBA uses every new deal (.648 to .679). Core players are never traded or let go, and I tested whether that is right and it is not (only 29% to 34% of core players read below the line beat it), so the lean stays in view next to the verdict. A future score for every team failed against last season's record, so the page shows value under contract by season instead, with each team marked now, window, or rebuild.

{{< image src="/img/process-1/pro-builder.png" alt="The NBA team builder for Atlanta: money, committed salary by season, the plan, and the timeline of cap room, contracts, value, value rank, core and picks through 2030-31" position="center" >}}

On Nov 29 the extend verdict split into EXTEND (LT) and EXTEND (ST), where long means he is ahead of his replacement over three seasons and short means only the one-season read is ahead, and that split is my call, since the one-season read only tied carrying the season forward when I tested it (t .4 to .5). Verdicts for players 34 and over failed (NFL t 1.73), and age curves by position failed in the NFL (t -3.76). Every team builder card, college and pro, also carries a team verdict now, CONTENDER, LAST CALL, ASCENDING, HOLDING, or REBUILD, read from the projected rank over three seasons against the league's top seed group and its bottom third. It is a label on projections that were already tested and it has no gate of its own.

The team builder GFX cards name their season and carry a strength band and OVR, and the pro cards are a plan, a window, and a depth chart.

## The Site

Beyond the models, a lot of the site itself changed in November. Every sport page was regrouped into the same side strip (players, rosters, games, teams, market, recruits, draft, and model), with subtabs for views of one thing and a two-row menu on phones, and site search was added to the header bar of every page, covering players, teams, tabs, Process terms, and articles. There is now a news ticker on every page, a /news/ page, and a daily news GFX, along with award races (predictive and conviction) on every sport page, next up (the young players most likely to break out) on six sport pages, led by EDGE where it tests better, and standings with official standings, playoff pictures, polls, leaders, scores, and games to watch for every sport. Every sport also got projected brackets, with the CFP committee's memory in the CFB bracket, era-adjusted all-time players and teams, and transactions with player values on every move. The GFX cards were overhauled with percentile colors, pixel bars, and boxed column groups, and they got weekly moves, recruit photos, and a recruit card with predictions, moves, and visits. The site also got a tip page with Ko-fi.

There were bug sweeps on Nov 1, 2, 5, 9, 11, and 27. The Nov 27 audit alone covered data fixes (duplicates, lost names, and bogus FV moves), GFX cards, the CFB, CBB, NFL, NBA, and NHL pages, phone tables, filters, workflows, and the live site's shared code. Deploys now run after each data workflow, and a deploy check restarts the Cloudflare hook when a push stalls.

Every sport now moves from one season to the next on its own. Each sport has a calendar with its league dates and phases (preseason, regular season, postseason, and offseason), along with the season, draft year, recruit class, and weekly post day that every board reads. A workflow runs twice a day and does each step on its date: it archives the finished season, moves the hard-coded years, checks that everything still builds and passes its tests, and puts everything back if anything fails. Anything that needs a hand step, like a refit, a freeze or new source ids, opens an issue ahead of time instead.

Playoffs follow the real results now. The NFL fixes every playoff game that has been played and shows the score, the NHL plays each series on from its real game count, and the UEFA knockouts use the real ties and the legs already played. ESEA moves to the next season by itself, and the CS2 Majors are a list (Singapore, Buenos Aires, Shanghai).

The CFB post moves to Monday from Dec 7 through the bowls and goes back to Wednesday at the 2027 opener. Recruit classes roll to 2028-2030, on Jan 1 for CFB and on Apr 7 for CBB.

{{< image src="/img/process-1/calendar.png" alt="ARKLOG calendar tab: every sport's league dates, the site's season steps and each sport's current phase" position="center" >}}

Every board shows every stat as its own sortable column now, with no stat buttons, and filters are only for which rows you see. On phones the tables scroll sideways with the name pinned.

video.exe has a pixel YouTube player and the site has themed scrollbars, and every GFX title bar has the sport's ball and a bigger title. Articles show their views and a favorite star from PROCESS #0 on, the article lists have a strip for search, type, tag, sort, and favorites, and your favs keeps the articles, songs, videos, teams, and players you starred. The donate page shows the top donors and donations from Ko-fi. eephus.io moved under ARKBOARD > baseball, and the baseball page is Baseball Articles now since the boards live on eephus.io. Every article has an articleGFX card.

{{< image src="/img/process-1/home-video.png" alt="The video.exe player on the home page" position="center" >}}

The bug sweeps on Nov 28 found that NBA payrolls had counted waived contracts as roster spots (Klay Thompson counted for Dallas and Miami), that NHL players with accents had no WAR, and that the team builder had lost next-season strength on every run because the runners had no numpy, and every team dropdown is A to Z now.

On Nov 29 the site's accent color changed from plum to iris (#5b46c2), on every page, every GFX title bar, and every piece of pixel art, which got redrawn. I did a visual pass over the whole site and every GFX at the end of the month, desktop and phone, section by section. The title bar buttons on every GFX carry the min, max, and close glyphs now, the 404 is a 404.exe window, team logos sit on the name's line in the ranking tables, the 1NT match log rows are half as tall, status bars stack whole on phones, and a card picker bug that drew no player card on projections and contract value is fixed. Charts, bars, menus, and windows open in pixel steps, and none of it moves under reduced motion.

## Counter-Strike

1NT went 8-6 in ESEA Main for Season 59, finished 29th of 83, and made the playoffs, where we beat Tractors 2-1 in our first playoff series. We are still in the Season 59 playoffs, so the season is not done yet, and making a deep run with this team has been one of the things I cared about most this month. Our next match is against Kings Gambit on Sunday, Nov 29 at 9 PM ET.

[Kings Gambit result and whatever comes after it: fill from data/esea.json before publishing.]

{{< image src="/img/process-1/1nt.png" alt="The 1NT page" position="center" >}}

On the site, 1NT got RWA (round win added) as the headline player stat, a season summary window and GFX, a milestones tab with every finish, playoff series, and division rank, the ESEA playoff bracket in double elimination, Bo3 series pricing and box scores, and a Road to Pro tab with live playoff odds. On Nov 23 1NT reached its best world rank, 272nd of 315 ranked teams.

LAURSEN_111 got its own hub this month, separate from 1NT. It has PUG box scores from FACEIT and Premier with RWA, a form window, Elo and rating trends, a daily report, the laursen111.log journal, which is at entry #14, and a social data tab with goals, projections, and a milestone log. LAURSEN_111 also got a provisional FV of 20 on the CS2 prospects board.

{{< image src="/img/process-1/laursen.png" alt="The LAURSEN_111 page" position="center" >}}

## ST. CLAIRE and CATALOGUE

The ARKNDJL section was renamed ST. CLAIRE, with a new monogram, a shards logo, a stone texture, and a lilac, pearl, grey, and black palette, and Music now shows each song's public play count.

CATALOGUE is the biggest thing I made for ST. CLAIRE this month, and I built it now because I want to curate the world. It is every piece I own or want, 294 of them so far, each one cut out whole from its photo and set on a dark tile, with its own search and filter bar, and it has five tabs, PIECES, SHUFFLE, *OUTFITS, RATINGS, and CREED.

{{< image src="/img/process-1/catalogue.png" alt="The ST. CLAIRE CATALOGUE landing image: pixel cutouts of a jacket, a hoodie, a jersey, jeans, a bag and a sneaker beside the ST. CLAIRE mark" position="center" >}}

CREED is the philosophy underneath it, written out as a list. It is silver, platinum, and copper hardware, favored over gold, and heavy jewelry, layered within itself, with rings, necklaces, and bracelets stacked. It is an inverted silhouette, with voluminous, oversized tops and outerwear over fitted, close-cut lowerwear, where track pants and sweatpants are exempt and shorts are kept fitted with a short inseam. It is deliberate asymmetry, or "mismatch," across the body in tattoos, jewelry, and garments alike, a bracelet on the left wrist opposite an anklet on the right ankle, a tattoo on the left arm opposite one on the right thigh. It is elite mid-tier labels, selected on the ratio of quality to cost, in combination with key statement luxury pieces, with no cap and no limit of one statement piece per outfit, which I think is a more realistic construction of a designer wardrobe. It is retro and vintage sports apparel, from the 1990s and Y2K back through the prewar era, and anything that predates Fanatics and its inferior quality, valued for how it wears and how it is designed, and no franchises from different cities within a single outfit, though one city across several sports is permissible. It is retro, vintage, and analog technology, and it is nocturne, gothic, cybergothic, and neogothic, which is to say dark, gothic architecture translated into clothing. The inspirations are Jean-Michel Basquiat, Antoni Gaudí, Hilma af Klint, Timothée Chalamet, Kanye West, New York, the Bronx, Brooklyn, Copenhagen, Freetown Christiania, Catalonia, and France.

{{< image src="/img/process-1/creed.png" alt="The CATALOGUE CREED tab: the philosophy as an all-caps list" position="center" >}}

It is the same philosophy as the rest of the site, organized maximalism and friction and things that look like a person chose them, only worn instead of read, and the CREED tab also has the keywords, a palette read from the cutouts themselves, and the brands and anti-brands.

SHUFFLE builds outfits out of the catalogue. The browser reads each cutout's colors and scores an outfit on color rules (hue harmony, palette size, a neutral anchor, value contrast, near misses like black on navy, saturation balance, and echo), and it only shows outfits that score 82 or higher. Every outfit is laid out at true size, with each piece lined up on the garment and not the edges of its photo, so the waistband sits right under the top's hem, there is a shoe under each leg, necklaces hang layered from the collar, and nothing covers anything else except a worn bag or a necklace. I should be clear that the color score is a rule set and not a fitted model, since there were no labels to test it on when I wrote it.

{{< image src="/img/process-1/shuffle.png" alt="The CATALOGUE SHUFFLE tab: a jacket, a Knicks sweater, red shorts, a cap and sneakers laid out as an outfit, with its color score and the list of pieces" position="center" >}}

So I started making the labels. Every outfit has a check and an X, for me and for everyone else, and through Nov 29 I had rated 347 outfits and checked 304 of them. The weights refit on my votes did not beat the hand weights held out (log loss .3823 to .3843, t = 1.84), so the hand weights stay, and that test is on the retest list. The piece types did pass, which is to say that tagging every piece by what it is (street, fan, heritage, band, luxury, or basic, its team, and how formal it is) and letting pairs of types enter on top of the color score beat color alone, so those shipped. The outfits I star go to *OUTFITS, and any outfit can be pulled as a 4:5 card.

RATINGS ranks every wearable piece by its piece stars, 1 to 5 in half steps, where every piece starts at 2.5 and moves on every vote. It is an adjusted plus-minus, the same idea as the player metrics on the rest of the site, where one logistic model of every vote gives each piece its own term after the color score and all of the other pieces in the outfit are accounted for, so a piece gets no credit for strong partners, and each piece is shrunk toward zero until it has enough votes.

{{< image src="/img/process-1/ratings.png" alt="The CATALOGUE RATINGS tab: every wearable piece ranked by its piece stars, with slot, stars, term and vote counts" position="center" >}}

## Videos, Articles, and Your Team Should Tank

The biggest video of the month was DAVID GABRIEL GEORGES 5*+ RB HS Highlights (ARKMIX) on Nov 23, which has 19,003 views and 140 likes so far, and which is the first video on the ARKNDJL channel to pass 1,000, 2,500, 5,000, and 10,000 views, all inside of four days. Travis Burgess (QB, North Carolina), Keisean Henderson (QB, Houston), and Luke Wafle (EDGE, USC) are on the CFB ARKLIST, and their ARKMIXes are under upcoming on video.exe.

I also put out the 1NT full VODs from ESEA Main Season 59 against THE GUILD (Nov 18) and Kaos (Nov 20), and nine LAURSEN_111 shorts since Nov 16, the most watched of which was "insane spraydown ez reads" with 2,407 views.

Your Team Should Tank is back. Episode #4 will be a State of the NBA episode with @EmbiidAmputee, and it will probably be released by the time this article comes out. YTST is on video.exe now, numbered by episode, next to LAURSEN_111 and ARKNDJL.

I published [How the ARKBOARD Works](/posts/arkboard-every-feature/) on Nov 2, [27 Strategy Questions, Answered](/posts/arkboard-research-27-questions/) on Nov 2, [Introducing XPM: Predictiveness, Stability, & Formulation Process](/posts/introducing-xpm/) on Nov 24, [Introducing XPM for College Basketball](/posts/introducing-cbb-xpm/) on Nov 26, and [PROCESS #0: My Design Philosophy, Anti-Minimalism, and the Beauty of Friction](/posts/process-0-design-philosophy/) on Nov 27, which has 82 views and 4 favorites so far.

## Social and Site Data

The site averaged 786 page views and 1,082 visitors a day in November through the 29th, against 368 page views and 453 visitors a day in October, so traffic a little more than doubled. The best day was Nov 28, with 1,696 page views and 1,777 visitors, and Nov 23 was the first day with more than 1,500 visitors (1,718). The site passed 75,000 total visitors on Nov 21 and 75,000 total page views on Nov 28, and at this pace it reaches 100,000 visitors around Dec 9.

{{< postchart "p1-traffic" >}}

{{< postchart "p1-days" >}}

{{< image src="/img/process-1/traffic.png" alt="The ARKLOG traffic tab: views by day for 90 days, the weekly growth trend, traffic by weekday and by country" position="center" >}}

Tracking started on Nov 17 for LAURSEN_111 and Nov 18 for ARKNDJL. Since then @ARKNDJL on X went from 2,420 followers to 2,477, and the ARKNDJL YouTube channel went from 17 subscribers to 25, mostly from the David Gabriel Georges video. My post about Drew Mestemaker on Nov 29 was my first to pass 500 likes, and it is at 958 likes and about 90,000 views.

{{< postchart "p1-x" >}}

LAURSEN_111 went from 274 to 278 followers on Twitch, 100 to 111 on TikTok, and 38 to 45 on X, and stayed at 42 on YouTube. TikTok passed 100 followers on Nov 17, and the best stream, on Nov 25, ran 3 hours and 10 minutes and peaked at 16 viewers.

{{< postchart "p1-laursen" >}}

ARKLOG itself passed 250 tests logged on Nov 2 and 1,000 changes logged on Nov 17, and it is at 1,469 changes and 476 tests, of which 194 shipped, 186 part shipped, and 96 failed.
