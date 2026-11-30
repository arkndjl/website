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
  "ARKLOG, milestones, retests, forward logs, Philosophy, By sport, 256 tests",
  "rXPM, pXPM, VORX, ARK lean, ARK stars, NIL, Agency+, DECT",
  "OVR, 0-99, one line, shared across leagues, half and half, ties, Team OVR",
  "pWAR, 84 games, NHLe, Star%, replacement, payrolls, Surplus",
  "draft classes, projected college position, class rankings, CFP",
  "roster chain, depth chart, verdict, core, EXTEND (LT), CONTENDER",
  "sortable column, search, news ticker, calendar, your favs, iris",
  "eephus.io, playslugger.com, Baseball Articles",
  "1NT, 8-6, Tractors, Kings Gambit, RWA, LAURSEN_111",
  "CATALOGUE, curate the world, CREED, SHUFFLE, piece stars, cybergothic",
  "David Gabriel Georges, ARKMIX, Your Team Should Tank, video.exe, XPM",
  "page views, visitors, 75,000, followers, subscribers, 500 likes",
]
+++

This is the first of the monthly Process updates, each of which will constitute a comprehensive accounting of everything that changed on the site over the preceding month, encompassing the models and metrics that shipped or failed, the new features, the bug fixes, eephus.io, playslugger.com, ST. CLAIRE, 1NT, and LAURSEN_111, the videos and articles I released, and the performance of the site and of my accounts. [PROCESS #0](/posts/process-0-design-philosophy/) articulated the philosophy underlying the site's design and the construction of its numbers, and this installment concerns itself with what actually transpired in November.

## ARKLOG and Process

ARKLOG is the dated, exhaustive record of every change made to the site, and it now resides within Process alongside the traffic, build, and data tabs that formerly comprised the old site data page.

Every row in ARKLOG corresponds to a single merged change, accompanied by its date, the section of the site to which it belongs, and its sport. A test of a model or a metric additionally discloses whether it shipped, part shipped, or failed, together with the held-out number upon which that determination rested (before and after) and its t. The failures are recorded there with precisely the same fidelity as everything else, because I maintain that people ought to know what has been tested, tried, and empirically demonstrated not to work, both because it informs their own research and because it exhibits the totality of what I have thought to attempt, irrespective of whether the attempt succeeded.

{{< image src="/img/process-1/arklog.png" alt="The ARKLOG log tab: filters by verdict, month, section, sport and area, a find box, and dated rows with shipped, part shipped and failed tags and their held-out numbers" position="center" >}}

ARKLOG is assembled from the pull requests underlying every change, and consequently nothing within it is typed in by hand. The extraction of a verdict from a write-up by pattern alone proved unreliable and misattributed a considerable number of them, so I read every test through #1304 against its own write-up and preserved the reviewed verdict, number, and t in a fix file, and henceforth every test concludes its write-up with a single line stating what occurred, and that line is taken exactly as written.

The calendar tab contains every sport's league dates, every step the site undertakes when a season turns over, and the present phase of each sport. The scoreboard tab contains the tallies and charts by week, sport, area, and section, and each individual row, the scoreboard itself, and each sport's sheet can be exported as a GFX card. The updates tab enumerates these monthly posts beside each month's tallies.

{{< image src="/img/process-1/arklog-scoreboard.png" alt="The ARKLOG scoreboard: totals of changes, tests shipped, part shipped and failed, with charts by week, sport, area, and section" position="center" >}}

Through Nov 29 there were 849 merged changes and 256 tests in November, and of those tests 95 shipped, 111 part shipped, and 50 failed, in addition to which there were 35 research studies. October, by comparison, comprised 619 changes and 220 tests, of which 99 shipped, 75 part shipped, and 46 failed.

{{< postchart "p1-months" >}}

{{< postchart "p1-weeks" >}}

{{< postchart "p1-sections" >}}

ARKLOG now possesses a milestones tab, which identifies social, site, and log thresholds within the data autonomously, such that nothing upon it is typed in, and which, on X, measures my posts by likes and reposts in preference to views. ARKLOG additionally enumerates my YouTube uploads, LAURSEN_111 streams, 1NT matches, articles, and ST. CLAIRE releases alongside the changes, although those are never counted as changes or as tests.

{{< image src="/img/process-1/milestones.png" alt="The ARKLOG milestones tab: the next milestones with the count now, what is left to go and an estimated date, and the dated list of milestones already hit" position="center" >}}

Every test that failed, or that otherwise warrants subsequent reexamination, is now entered into a retests registry with the date or the season at which it comes due, and a runner consults that registry twice weekly and opens an issue whenever a test requires that I conduct it by hand, and under no circumstances does it ship anything other than a pass. The retests tab in ARKLOG displays the entirety of them, each beside the date at which it comes due.

{{< image src="/img/process-1/retests.png" alt="The ARKLOG retests tab: each failed or deferred test with its due date and sport" position="center" >}}

I also instituted forward logs, which are dated, change-only copies of data that the site reads and subsequently overwrites, among them injuries, news, depth charts, the weekly board vintages, agency rows, CFB offers, On3 NIL, and NHL lines. None of that data possesses a history anywhere else that I am able to read, and so each log designates the specific test for which it is being preserved, to be conducted once the logs have accumulated sufficient length to be statistically meaningful.

Over the course of the month Process migrated out of ARKBOARD onto its own page at /process/, and it was reconstituted into discrete sections. Overview presents the chain extending from data sources to mocks, each sport's most descriptive and most predictive metric with its held-out R², the tests by week, the gates, and the most recent tests. Philosophy expounds, across eight tabs and in my own words, how I conceive of metrics and of design, accompanied by the ARKPHILOSOPHY card, while ARKLOG is the log, Metrics contains FV, the FV scales, player value, and player odds, and Models contains team ratings, game models, drafts and mocks, and testing, with Research and Data following thereafter.

{{< image src="/img/process-1/process-overview.png" alt="The Process overview tab: the chain of sections with counts, the describe and predict metric for each sport with held-out R², tests by week, the gates and the latest tests" position="center" >}}

Process additionally contains a By sport section, situated immediately beneath Overview, with one page apiece for CFB, NFL, CBB, NBA, hockey, soccer, tennis, and CS2. Each page elucidates how that sport's value metrics, projections, OVR, FV, market models, and game models are constructed and tested, and it links outward to the Metrics, Models, and Research entries in lieu of reiterating them, so that every fitted number upon it originates elsewhere on the page. Each page commences with the sport's most descriptive and most predictive metric and its held-out number, and beneath the text are the Philosophy figures pertaining to that sport, the charts of the metrics to which it links, its FV outcome tables, its studies, the sport sheet, and its tests from ARKLOG, enumerated by area. The research tabs are now designated football studies, basketball studies, and so forth, inasmuch as the names of the sports properly belong to the sport pages.

{{< image src="/img/process-1/by-sport.png" alt="The Process hockey page: the most descriptive and most predictive NHL metric with their held-out numbers, then the text on player value and projection with links to each glossary term" position="center" >}}

Every term possesses a window containing its formula, its held-out test, and charts rendered from the same data as its GFX card, and every term can be exported as a 16:9 card. Each sport likewise possesses a sheet containing its lead metrics, every term by tab, its studies, and its record of tests, and the entirety of the Process page is read from the live fits and refreshes following every board run.

Every acronym and metric label on the site now carries a hover that discloses what it stands for, furnishes a single line on what it is, and links to its corresponding Process entry, which encompasses 447 terms in all.

## Models and Metrics

XPM was the subject of two articles this month. In the NBA, rXPM became the descriptive formulation (the number labeled XPM on the site) and pXPM became the predictive formulation. rXPM now incorporates a team adjustment, which elevated its fit to same-season team net rating from an R² of .640 to .647, and VORX was correspondingly reconstructed upon the team-adjusted rXPM (R² .926 to .938, t = 2.33). pXPM was rebuilt as next season's XPM, shrunk toward a role mean in proportion to minutes, and aged, and its next-season RMSE is 1.187 against 1.238 for the antecedent one-dial shrink (t = -7.28).

College basketball received an XPM of its own as well. Its rXPM derives a team's total from Barttorvik's game BPM and the apportionment between teammates from BPM, and it tracked wins above bubble more faithfully than BPM in 19 of 19 seasons. pXPM in board form predicted next-season team strength more accurately than BPM in all 14 seasons that I tested, with an R² of .746 against .643, and it consequently supplanted BPM in Next, next up, Transfer%, landing, and the depth grades, while WAR became VORX on XPM.

Concurrently with the XPM work, I conducted an audit of every sport in order to identify its most descriptive metric (that which best explains a season's results) and its most predictive metric (that which best anticipates the following season), held out, and every board now leads with whichever is appropriate to its context. Descriptive tabs such as season boards, standouts, and awards lead with the descriptive selection, and predictive tabs such as projections, FV, next up, and mocks lead with the predictive selection. A second pass on Nov 27 subjected every model's inputs to the same scrutiny and transferred the predictive tabs and models onto predictive inputs (RMSE 1.301 to 1.185, t = 13).

The award races received two corresponding views. Predictive awards model the voters and the market, whereas conviction awards exhibit who leads on the present season's value alone, by way of SV and SVAR, which are season-only value metrics that never borrow from any other season.

With respect to recruiting, the commitment model (ARK lean) improved in three successive stages: hometown distance (log loss 2.076 to 2.011, t = 21.7), ARK stars on the NFL index with outcome-fit tiers (2.011 to 1.962, t = 20.4), and On3 and Rivals visits and expert picks (1.962 to 1.896, t = 19.7).

The college basketball recruit board was constructed in parallel to football's, with Y1 FV. ARK stars were rendered in platinum, and 5-star+ now denotes a recruit with better than even odds of becoming a top-64 pick. Every college player now additionally carries a high school ARK star grade, drawn from classes extending back to 2008 and graded upon the same index as the live recruit tabs. The correction for recruits absent from ESPN's signee list passed forward on 2020-21 (t = 4.94), whereas the reading of a solitary service's grade upon the industry scale failed.

Class rankings received classGFX, a 16:9 card for every school's class, and thereafter leads, visits, and four ARK star buckets. I also tested whether the top end of a class is worth more in wins than its depth, and, point for point, the two proved equivalent (CFB t = .70, CBB t = .51), and so the class score remains a plain sum.

{{< image src="/img/process-1/cfb-class-rankings.png" alt="The CFB class rankings board with ARK stars, class score, commits and ARK star buckets for each school" position="center" >}}

Within the market tabs, NIL was reconstructed upon the budgets that schools actually report, such that yNIL is now each school's reported budget apportioned across the whole of its roster. Football position pay and the basketball mid-major levels are calibrated to the College Sports Commission's pay report, and the mid-major revision reduced the error on the Commission's percentiles from an RMSE of .451 to .226. A ledger of confirmed deals moves a player's yNIL and xNIL half of the distance to the reported figure, enters the deal in the transactions tabs, and posts it to the news feed, and a headline scanner appends deals to it every three hours.

Agencies received their own tab in football and basketball, wherein every row derives from a source, and a player whom no source names is omitted altogether. The sweep searched the top 240 football players, the top 130 basketball players, and 265 recruits, and 272 rows possess a source. The board initially ranked agencies by their clients' zNIL, and by the conclusion of the month it displayed tendency scores in its place, Deal+ and Breakout+, with Agency+ as the lead column, composed of Deal+ and the first-round picks that an agency sends from 2027 onward (Spearman with 2025-26 sends .22 to .37, then .26 once I ceased scaling low scores by client count, on the reasoning that a large roster ought not to be penalized per player for a low score). Agency pipelines failed as a term in transfer landing and in the recruit leans (t = -.25).

{{< image src="/img/process-1/cfb-agencies.png" alt="The NIL agencies board led by Agency+, with Deal+, Breakout+, clients, college and recruit counts and FV sum" position="center" >}}

DECT (Declare, Even, College, Transfer) is a decision metric denominated in dollars on the CFB and CBB draft boards. It indicates which choice is worth the most to a player, and it is deliberately distinct from Ret% and Transfer%, which indicate what he will in fact do. Declaring is his rookie deal and subsequent earnings across the distribution of where he might be selected, College is what his own school would pay him next season together with the same draft value one year older, and Transfer is the equivalent upon his open market price. Each side is expressed as a certainty equivalent, because a player is afforded only a single career, and a guaranteed dollar is consequently worth more to him than the same dollar dispersed across several possible careers, and Even signifies that the two leading options lie within one standard error of each other. Measured against who actually returned, the certainty equivalent raised the AUC from .46 to .56 in football.

{{< image src="/img/process-1/cfb-draft-dect.png" alt="The CFB draft board scrolled to Draft%, Ret%, DECT, Xfer% and the NIL columns, with Declare, Transfer and Even verdicts" position="center" >}}

A larger role elsewhere failed as a transfer term (t = -.6), and DECT failed as an input to Ret%, Transfer%, and landing. The CBB Transfer% lead (t = 1.47 against a threshold of 2) will be retested following the 2026-27 cycle.

Coach loyalty passed in two places. Coach tenure in CBB Transfer% and a late coaching change in the CFB lean reduced log loss from .8862 to .8831 (t = 2.89). Players following their coach to a new school failed, and that too will be retested following the 2026-27 cycle.

Across every sport, whatever I attempt in one sport is attempted in every other sport that possesses an analogue. The port pass on Nov 23 attempted every single-sport idea everywhere and shipped four display metrics. Reselecting a rating's settings every season passed in CS2, NHL, and CBB and failed in tennis, soccer, NFL, and NBA. Every sport now presents a cumulative and a rate value metric in juxtaposition, as with VORX and XPM in the NBA or WAR and pXP/60 in the NFL. NHL WAR now apportions traded players across their teams (R² .975 to .991, t = 5.34). In CS2, lower-tier matches in the player Elo (log loss .5522 to .5459, t = -4.2) and the world rank and forfeit wins in the ARK Ranking (.6248 to .6025, t = -5.6) both shipped, and the ARK rating now retunes monthly.

50 tests failed in November, among them the soccer national team play test for prospect FV, deep completions in the soccer game model, the CS2 market tests against bookmaker closes, a gradual fade of the CFB absence charge, the CFB QB-change era weighting, expert track-record weights in the recruit leans, draft pay in dollars in Ret%, and a postseason-only title layer in every sport. Every one of them is recorded in ARKLOG with its number.

## OVR

OVR is a 0-99 grade of a professional player's overall ability, the professional counterpart to FV, in every professional sport. It reads each sport's most predictive rate, which is to say pXPM in the NBA, pWAR a 60 in the NHL extrapolated to a full season at a starter's TOI for his position, pXP/60 in the NFL, p/90 in soccer, ARK in tennis by tour, and the RWA rating in CS2. Nearly the entirety of its development occurred on Nov 28, and I intend to recount it in the sequence in which it occurred.

{{< image src="/img/process-1/ovr.png" alt="The NBA overall board: OVR leftmost, then pXPM, minutes a game and every OVR input and projection, sorted by OVR" position="center" >}}

It originated with the median starter at 75 and the best player in a typical season at 97, with a ceiling of 99, and it proceeded through three rounds of inputs, each tested by leaving one season out on next season's rate, next season's value, and team results, with an input retained only if it improved upon one of the three at a t of 2 or greater and deteriorated on none beyond 1. Nothing surpassed pXPM alone in the NBA in the first round, and soccer admitted the present season's SV, age, and position (team R² .801 to .808). The second round introduced minutes a game and age multiplied by the rate in the NBA (team R² .494 to .500, t = 3.67), and the third round introduced teammates' rate, a top-end term, games share, and age by position, which advanced NBA value r from .792 to .798 (t = 13.11) and elevated the foremost NHL defensemen by four to six points (Hutson 89 to 95, Fox 90 to 95, Bouchard 89 to 94). Best earlier season and the dispersion of earlier seasons passed nowhere, and nothing whatsoever passed for goalies.

OVR began as two slopes upon each sport's rate, and a single straight line corresponded more closely to next season's value (NBA r .689 to .795, t = 34.53), so it is now one line, and replacement falls wherever that line happens to place it.

Thereafter I broadened the scale, such that the median starter stood at 80 in place of 75, with the line bending above 90 so that nobody exceeds 99. The NBA players ranked 10th through 30th had formerly been compressed between 86 and 83, and following the revision they extended from 88 to 84. That revision sacrificed some measure of the fit to next season's value (NBA r .802 to .792, t = -8.8) while team R² rose (t = 2.88), and I retained it regardless, because the middle of the league read as insufficiently differentiated, and the steeper alternatives that I attempted were costlier still (.785 and .776).

The scale was subsequently shared across leagues. 80 now denotes the fourth-best player on an average team in every league and 86 denotes the player ranked 0.8 times the number of teams, because the NHL and soccer had been reading several points above NBA players of equivalent rank, and establishing the scale by rank and by teams cost nothing held out (NBA r .792 to .794, t = 14.0).

The NFL presented the most difficult determination. A single scale situated exclusively skill players at the summit, so I initially graded NFL OVR within each position, notwithstanding that, held out, it corresponded less closely to next season's value (r .395 against .324, t = -5.65, 0 of 9 seasons), and subsequently it reverted in the opposite direction, after a fashion. Grading within position forfeited too much, a single scale situated thirty skill players in the top thirty, and every blend that I attempted between the two purchased linemen and defenders at the summit at the expense of correlation, so I settled upon half and half, which yielded r .387 against .395 on a single scale (t = -1.46) with 22 skill players in the top thirty and Will Anderson entering at 14. I further tested whether each NFL position group's projected XP carries equivalent worth in team margin, and a single slope for all of them held (t = -0.25), although the running back slope emerged at -1.68, which intimates that backs are credited with some portion of what properly belongs to the line.

I had also suspected that offensive linemen were deflated, and what I discovered is that their rates are simply clustered closely together (a spread of .19 against .65 for receivers), and when I afforded the line its own slope on next season's team margin it emerged at .83 times that of everyone else and performed worse held out, so the credit is approximately correct, and elevating them constitutes a choice as opposed to a correction. I made that choice regardless, and deliberately lifted offensive linemen to .7 within their position in full knowledge that it costs a little held out (r .387 to .382), because twelve linemen in the top hundred did not resemble football.

Ties are now resolved by minutes. I had presumed that current XPM would resolve them, and it proved inferior to the unrounded grade (t = -6.70), whereas the present season's minutes identified the player with greater value next season more frequently in the NBA (t = 3.61), the NHL (forwards t = 6.88, defence t = 4.17), and soccer (t = 6.75), and NFL snaps fell short (t = 1.88), so NFL ties are resolved by the unrounded grade.

Team OVR is the roster's OVR weighted by minutes, and minutes outperformed last season's minutes, depth slots, and equal weights (NBA R² .699 against .579, t = 5.17). OVR as an input to the team models performed no better than the rate from which it reads (NHL R² .517 to .522, t = .92), and as an FV anchor the pre-draft rank ordered NBA rookies more accurately than FV did (Spearman .42 against .23), so both of those failed. OVR as an input to the pro team builder verdicts failed likewise, inasmuch as beside the present season's value it reduced correct calls from 67.9% to 67.2% in the NBA (t = -1.09) and from 62.2% to 61.8% in the NHL (t = -0.58), and the NFL possesses no history of sufficient age to test as yet.

Once OVR had begun to surpass the plain projections in several places, I returned and subjected it anew to everything in which it had previously failed, namely the team models, the FV anchor, the pro team builder verdicts, and payroll surplus. Nothing new shipped, the team inputs drew nearer (NBA t 1.17, NHL t 1.18) without crossing the threshold, the builder and the FV anchor did not move at all, since the new terms reorder players only marginally, and surplus priced upon OVR registered at t -1.27 in the NBA and -1.36 in the NHL against the surplus that the site already displays. The single substantive lead was that an NHL roster read through OVR anticipated next season's record more accurately than the identical roster read through WAR in all eleven seasons (t -3.03).

I then attempted to furnish OVR with context for hockey players, drawn from MoneyPuck, which consisted of where a forward commences his shifts, what proportion of his ice time occurs on the power play and the penalty kill, and how his team performs while he is on the bench. Defensive-zone starts and the off-ice share passed jointly for forwards (team R² .310 to .326, t 3.92, fifteen of eighteen seasons), the off-ice share passed for defencemen (t 3.42), and the power play and penalty kill shares both diminished team results, so they were excluded. Thereafter the NHL roster read through OVR at last surpassed the plain pWAR as a team input (t 2.19), although substituting it into the game model's lineup value continued to lose to HPM on log loss.

When the new pWAR arrived (discussed below) I repeated every round of OVR upon it, and some of what had previously passed ceased to pass, which I regard as precisely the right kind of result. Forwards no longer require the career-minutes slope, because pWAR now shrinks each component independently, so the grade instead admits the present season's WAR weighted by his minutes (team R² t 4.15), last season's trend now passes where formerly it did not, and teammates' rate and zone starts fell away.

The first-year tab migrated from hockey prospects into NHL rookies, with OVR on both. Among first-year NHL skaters OVR ordered defencemen more accurately than pWAR did (r .260 to .290, t = 2.07) and equalled it for forwards, and draft FV superimposed upon it passed for forwards (t = 2.45), and after withholding it for an hour, on account of the fading FV prior having failed that same day, I shipped it for forwards, where it moved 39 first-year forwards by approximately a point apiece.

{{< image src="/img/process-1/nhl-first-year.png" alt="The NHL first-year tab: CHL and AHL first-year players with NHLe, position, age and size" position="center" >}}

On the site OVR constitutes the overall board beneath leaders in every professional sport, a column on the principal boards, a tile on the player cards wherever the context is predictive, team OVR on each ARK Ranking, and an explainer card on Process.

## Hockey, Replacement, and Payrolls

NHL pWAR had never resided on the scale of WAR, because it was fit to goal differential and only afterward converted into wins. Goalies exhibited the most egregious discrepancy, at .012 a 60 against a next-season WAR of .048, such that every starter displayed 0.1 to 0.3. It is now fit upon next season's WAR a 60, and the error declined for forwards (.00498 to .00429, t = -13.9), defencemen, and goalies, in 16 of 16 seasons apiece.

pWAR underwent a second pass that same night, and what proved efficacious for hockey forwards was permitting each constituent of HPM to carry its own weight into next season's WAR in place of a single blended number, the 5 on 5 xG, the assists, the shooting, the special teams, the penalties, which reduced the error once more (t = -5.30, 14 of 16 seasons), and defencemen fared marginally better with their prior WAR shrunk more severely, 3,200 minutes in place of 1,600 (t = -2.14). The preponderance of what I attempted did not hold, minutes a game, centres aging differently than wingers, the separation of even strength from special teams, and every goalie idea, one of which fell short by two hundredths of a t, so those are deferred until next season. pWAR/84 now appears on the board, his projected WAR extended across the games in which he actually appeared, which outperformed extending it across his team's games. Soccer's p/90 adopted the same principle, and it proved more efficacious there than anywhere, with offensive and defensive GAR as discrete terms and an age line by position (t = -9.56, 10 of 10 seasons), whereas basketball and football had nothing pass, and in the course of that work I discovered that the NFL market prior had quietly ceased to load because nflverse had relocated the contracts file, which has been rectified.

The 2026-27 schedule comprises 84 games, and portions of the code continued to presume a season of 82, so the pace and season-share code now reads 84, and the WAR board carries a WAR/84 column. While so engaged I examined the WAR scale, and a replacement team registers at 44.7, 44.6, and 46.3 points across 82 games from 2023-24 through 2025-26, with points = 1.75 x WAR + 52 (R² .92) last season.

Every hockey prospect skater now carries an NHLe column. The NHL API redesignated Swedish and Finnish junior in 2025-26 (J20 Nationell to U20 Nationell, Fin-Jr. to U20 SM-sarja), in consequence of which those players had been receiving a fallback factor one quarter to one half too low, and four prospects rose by a point once that was rectified. Three refits of the league factors all failed (class-out MSE 87.31 to 87.96, 87.68, and 87.60), so the live factors remain.

The hockey prospect board now carries Star%, the probability of a 60+ outcome, which amounts to approximately five players a class, and a column for the industry's rank less our own. I endeavored to improve Star% with a second input for upside, ranging from age and NHLe to goal share, size, league, NHLe growth, professional games, and World Juniors, and none of it passed held out, principally because there exist only 61 stars across the twelve classes upon which it is fit and the grade already apprehends what those inputs apprehend. Goalies approached nearest at t = 1.24, and the question will be revisited once the 2020 class matures.

Replacement levels are now refit on a schedule and by position. CBB VORX possesses a replacement line for each position (G -1.95, F -1.22, C -.74 for 2026-27), which passed on same-season win% (t = 5.8, 14 of 15 seasons) and on next season's (t = 4.3). The equivalent partition failed in the NBA, so the NBA retains a single line at -1.4.

Payrolls appear on the NFL, NBA, and NHL pages, and soccer has wages. Surplus, a roster's value at the league's price of a win less pay above the minimum, passed against next season's win% in the NBA (t = -3.21) and NHL (t = -2.68) and failed in the NFL and MLS, so it is displayed solely in the two leagues in which it passed, and plain wins over payroll failed universally.

{{< image src="/img/process-1/payrolls.png" alt="The NBA payrolls board: every team's Eff+, surplus, payroll, cap share, space, tax and aprons" position="center" >}}

## College

Draft classes are ranked by strength in all-time FV in CFB, CBB, and hockey, on top, depth, and overall. Draft-day strength corresponds to how the class ultimately turned out at r = .77 in CFB, and at -.59 in CBB and -.07 in hockey, which I had not anticipated.

Recruits now display a projected college position (log loss .645 to .567, t = 16.2), although it failed as an FV input in both sports. Class rankings now rank every school and every commit, and the points for commits whom only On3 lists failed held out (t = -2.05), so they are counted at their stars and contribute no points, and the 5-star+ class weight failed likewise (CFB t .75, CBB -.37). The CFB and CBB draft boards received a column for the consensus rank less our own.

CBB live grades read a single season line source on every run (RMSE .301 to .242), and substituting XPM for BPM there accomplished nothing (t = -0.33). The U17 World Cup statistics are registered as a soccer prospect test to be scored after 2029-30, because none of those players possess outcomes as yet.

The CFP bracket now operates upon the actual 2026 rules, under which the four Power Four champions are admitted irrespective of their rank, the best-ranked Group of Six team receives the fifth bid whether or not it wins its conference, and Notre Dame is admitted if it is top 12. The simulation had additionally been playing each scheduled title game twice, once as a regular game and once as its own title game selected from the standings, so a listed title game is now played once, as listed. Standings contains conference championships for CFB (every title game and its champion) and CBB (every tournament final and its champion, the automatic bids), and the CFB regular season is marked as concluded across the site.

I also conducted two football studies at the conclusion of the month, one of which examined whether a team trailing by 14 that scores a touchdown ought to attempt the two-point conversion immediately or kick, and it ought to attempt the conversion, since given two touchdowns and a stop it wins 56% of the time against 48% for kicking, which is worth 1.7 points of win probability overall.

## Team Builders

The college team builder was reconstructed so as to read as next season's team. Each plan opens with strength (projected Elo in football and ARK rating in basketball, with rank and xW), value, and NIL budget, succeeded by the field and the depth, portal, leaving, class, keep, moves, and targets tabs. Targets are the uncommitted recruits whom a school is pursuing, each with the probability that he signs there.

{{< image src="/img/process-1/cfb-team-builder.png" alt="The CFB team builder for LSU: 2027 strength rank and xW from now to the plan, value, NIL budget and spend, and next season's starters and backups by position" position="center" >}}

The college team builders now project the subsequent three seasons upon a roster chain, wherein each player returns next season at his probability of returning, thereafter remains at his class's rate, and the committed class joins. It surpassed present strength alone at every horizon in both sports, with basketball R² advancing from .659 to .683 one season out and football from .336 to .492 three seasons out. The full depth chart enumerates every player with a 15% probability of being present, ordered by the probability that he starts, which is the product of his probability of being on the roster and his probability of winning the position (football class t 18.2, incumbent t 5.2, transfer-in t 3.9), and it opens with the position battles. Only guaranteed players now appear on the roster, and transfer and recruit targets occupy tabs of their own.

The NFL, NBA, and NHL received a pro team builder, with every contract and a verdict (extend, let walk, keep, or trade), five seasons against the cap, development, depth, and picks. The verdict adjudicates each player against the replacement that his money purchases at his position, which surpassed carrying the season forward in the NFL (.555 to .591, t = 3.18) and NHL (.599 to .622), while the NBA employs every new deal (.648 to .679). Core players are never traded or released, and I tested whether that is correct and it is not (a mere 29% to 34% of core players reading below the line went on to exceed it), so the lean remains visible beside the verdict. A future score for every team failed against last season's record, so the page instead displays value under contract by season, with each team designated now, window, or rebuild.

{{< image src="/img/process-1/pro-builder.png" alt="The NBA team builder for Atlanta: money, committed salary by season, the plan, and the timeline of cap room, contracts, value, value rank, core and picks through 2030-31" position="center" >}}

On Nov 29 the extend verdict bifurcated into EXTEND (LT) and EXTEND (ST), wherein long signifies that he exceeds his replacement across three seasons and short signifies that only the one-season read does, and that bifurcation is my own determination, inasmuch as the one-season read merely equalled carrying the season forward when I tested it (t .4 to .5). Verdicts for players 34 and over failed (NFL t 1.73), and age curves by position failed in the NFL (t -3.76). Every team builder card, collegiate and professional alike, additionally carries a team verdict, CONTENDER, LAST CALL, ASCENDING, HOLDING, or REBUILD, read from the projected rank across three seasons against the league's top seed group and its bottom third. It is a label affixed to projections that had already been tested, and it possesses no gate of its own.

The team builder GFX cards name their season and carry a strength band and OVR, and the professional cards consist of a plan, a window, and a depth chart.

## The Site

Beyond the models, a considerable portion of the site itself was transformed in November. Every sport page was reorganized into the same side strip (players, rosters, games, teams, market, recruits, draft, and model), with subtabs for views of a single thing and a two-row menu on phones, and site search was introduced into the header bar of every page, encompassing players, teams, tabs, Process terms, and articles. There is now a news ticker on every page, a /news/ page, and a daily news GFX, together with award races (predictive and conviction) on every sport page, next up (the young players likeliest to break out) on six sport pages, led by EDGE wherever it tests better, and standings comprising official standings, playoff pictures, polls, leaders, scores, and games to watch for every sport. Every sport additionally received projected brackets, with the CFP committee's memory in the CFB bracket, era-adjusted all-time players and teams, and transactions with player values on every move. The GFX cards were overhauled with percentile colors, pixel bars, and boxed column groups, and they received weekly moves, recruit photos, and a recruit card with predictions, moves, and visits. The site also received a tip page with Ko-fi, and the donate page displays the top donors and donations.

Bug sweeps were conducted on Nov 1, 2, 5, 9, 11, 27, and 28. The Nov 27 audit alone encompassed data fixes (duplicates, lost names, and spurious FV moves), GFX cards, the CFB, CBB, NFL, NBA, and NHL pages, phone tables, filters, workflows, and the live site's shared code. The Nov 28 sweeps established that NBA payrolls had counted waived contracts as roster spots (Klay Thompson was counted for both Dallas and Miami), that NHL players with accented names had no WAR, and that the team builder had forfeited next-season strength on every run because the runners lacked numpy, and every team dropdown is now ordered A to Z. Deploys now execute after each data workflow, and a deploy check restarts the Cloudflare hook whenever a push stalls.

Every sport now advances from one season to the next autonomously. Each sport possesses a calendar with its league dates and phases (preseason, regular season, postseason, and offseason), together with the season, draft year, recruit class, and weekly post day from which every board reads. A workflow executes twice daily and performs each step upon its date: it archives the completed season, advances the hard-coded years, verifies that everything continues to build and to pass its tests, and restores everything should anything fail. Whatever requires manual intervention, such as a refit, a freeze, or new source ids, opens an issue in advance instead.

Playoffs now adhere to the actual results. The NFL fixes every playoff game that has been played and displays the score, the NHL continues each series from its actual game count, and the UEFA knockouts employ the actual ties and the legs already played. ESEA advances to the following season of its own accord, and the CS2 Majors are a list (Singapore, Buenos Aires, Shanghai).

The CFB post moves to Monday from Dec 7 through the bowls and reverts to Wednesday at the 2027 opener. Recruit classes roll over to 2028-2030, on Jan 1 for CFB and on Apr 7 for CBB.

{{< image src="/img/process-1/calendar.png" alt="ARKLOG calendar tab: every sport's league dates, the site's season steps and each sport's current phase" position="center" >}}

Every board now presents every stat as its own sortable column, without stat buttons, and filters serve exclusively to determine which rows are visible. On phones the tables scroll laterally with the name pinned.

video.exe possesses a pixel YouTube player and the site possesses themed scrollbars, and every GFX title bar carries the sport's ball and a larger title. Articles display their views and a favorite star from PROCESS #0 onward, the article lists carry a strip for search, type, tag, sort, and favorites, and your favs retains the articles, songs, videos, teams, and players that you have starred. Every article has an articleGFX card.

{{< image src="/img/process-1/home-video.png" alt="The video.exe player on the home page" position="center" >}}

On Nov 29 the site's accent color changed from plum to iris (#5b46c2), on every page, every GFX title bar, and every piece of pixel art, all of which was redrawn. I conducted a visual pass across the entirety of the site and every GFX at the conclusion of the month, desktop and phone, section by section. The title bar buttons on every GFX now carry the min, max, and close glyphs, the 404 is a 404.exe window, team logos sit upon the name's line in the ranking tables, the 1NT match log rows are half as tall, status bars stack whole on phones, and a card picker defect that rendered no player card on projections and contract value has been rectified. Charts, bars, menus, and windows open in pixel steps, and none of it moves under reduced motion.

## eephus.io and playslugger.com

eephus.io was relocated beneath ARKBOARD > baseball on the site this month, and the baseball page is now Baseball Articles, inasmuch as the baseball boards themselves reside on eephus.io.

[eephus.io: placeholder. PROCESS #0 said the webmaster is porting the local build over to the live site. Noah confirms where that stands before publishing.]

[playslugger.com: placeholder. Noah adds the details of the build and the voicelines for Agentiq Sports closer to the publishing date.]

## Counter-Strike

1NT went 8-6 in ESEA Main for Season 59, finished 29th of 83, and qualified for the playoffs, wherein we defeated Tractors 2-1 in our first playoff series. We remain in the Season 59 playoffs, and so the season has not yet concluded. Our next match is against Kings Gambit on Sunday, Nov 29 at 9 PM ET.

[Kings Gambit result and whatever comes after it: fill from data/esea.json before publishing.]

{{< image src="/img/process-1/1nt.png" alt="The 1NT page" position="center" >}}

On the site, 1NT received RWA (round win added) as the headline player statistic, a season summary window and GFX, a milestones tab with every finish, playoff series, and division rank, the ESEA playoff bracket in double elimination, Bo3 series pricing and box scores, and a Road to Pro tab with live playoff odds. On Nov 23 1NT attained its best world rank, 272nd of 315 ranked teams.

LAURSEN_111 received its own hub this month, distinct from 1NT. It comprises PUG box scores from FACEIT and Premier with RWA, a form window, Elo and rating trends, a daily report, the laursen111.log journal, which stands at entry #14, and a social data tab with goals, projections, and a milestone log. LAURSEN_111 also received a provisional FV of 20 on the CS2 prospects board.

{{< image src="/img/process-1/laursen.png" alt="The LAURSEN_111 page" position="center" >}}

## ST. CLAIRE and CATALOGUE

The ARKNDJL section was rechristened ST. CLAIRE, with a new monogram, a shards logo, a stone texture, and a lilac, pearl, grey, and black palette, and Music now discloses each song's public play count.

CATALOGUE is the most substantial thing that I made for ST. CLAIRE this month, and I built it now because I want to curate the world. It comprises every piece that I own or desire, 294 of them at present, each excised whole from its photograph and set upon a dark tile, with its own search and filter bar, and it possesses five tabs, PIECES, SHUFFLE, *OUTFITS, RATINGS, and CREED.

{{< image src="/img/process-1/catalogue.png" alt="The ST. CLAIRE CATALOGUE landing image: pixel cutouts of a jacket, a hoodie, a jersey, jeans, a bag and a sneaker beside the ST. CLAIRE mark" position="center" >}}

CREED is the philosophy underlying it, set down as a list. It is silver, platinum, and copper hardware, favored over gold, and heavy jewelry, layered within itself, with rings, necklaces, and bracelets stacked. It is an inverted silhouette, with voluminous, oversized tops and outerwear over fitted, close-cut lowerwear, wherein track pants and sweatpants are exempt and shorts are kept fitted with a short inseam. It is deliberate asymmetry, or "mismatch," across the body in tattoos, jewelry, and garments alike, a bracelet on the left wrist opposite an anklet on the right ankle, a tattoo on the left arm opposite one on the right thigh. It is elite mid-tier labels, selected on the ratio of quality to cost, in combination with key statement luxury pieces, with no cap and no limit of one statement piece per outfit, which I hold to be a more realistic construction of a designer wardrobe. It is retro and vintage sports apparel, from the 1990s and Y2K back through the prewar era, and anything that predates Fanatics and its inferior quality, valued for how it wears and how it is designed, and no franchises from different cities within a single outfit, though one city across several sports is permissible. It is retro, vintage, and analog technology, and it is nocturne, gothic, cybergothic, and neogothic, which is to say dark, gothic architecture translated into clothing. The inspirations are Jean-Michel Basquiat, Antoni Gaudí, Hilma af Klint, Timothée Chalamet, Kanye West, New York, the Bronx, Brooklyn, Copenhagen, Freetown Christiania, Catalonia, and France.

{{< image src="/img/process-1/creed.png" alt="The CATALOGUE CREED tab: the philosophy as an all-caps list" position="center" >}}

It is the same philosophy that governs the remainder of the site, organized maximalism and friction and things that visibly bear the mark of a person having chosen them, only worn in place of read, and the CREED tab additionally contains the keywords, a palette read from the cutouts themselves, and the brands and anti-brands.

SHUFFLE composes outfits out of the catalogue. The browser reads each cutout's colors and scores an outfit upon color rules (hue harmony, palette size, a neutral anchor, value contrast, near misses such as black on navy, saturation balance, and echo), and it displays only those outfits that score 82 or higher. Every outfit is arranged at true size, with each piece aligned upon the garment itself and not upon the edges of its photograph, such that the waistband sits immediately beneath the top's hem, there is a shoe beneath each leg, necklaces hang layered from the collar, and nothing obscures anything else save a worn bag or a necklace. I should state plainly that the color score is a set of rules and not a fitted model, since no labels existed against which to test it when I wrote it.

{{< image src="/img/process-1/shuffle.png" alt="The CATALOGUE SHUFFLE tab: a jacket, a Knicks sweater, red shorts, a cap and sneakers laid out as an outfit, with its color score and the list of pieces" position="center" >}}

I consequently began producing the labels. Every outfit carries a check and an X, for me and for everyone else, and through Nov 29 I had rated 347 outfits and checked 304 of them. The weights refit upon my votes did not surpass the hand weights held out (log loss .3823 to .3843, t = 1.84), so the hand weights remain, and that test is entered on the retest list. The piece types did pass, which is to say that classifying every piece by what it is (street, fan, heritage, band, luxury, or basic, its team, and its formality) and permitting pairs of types to enter atop the color score surpassed color alone, so those shipped. The outfits that I star proceed to *OUTFITS, and any outfit can be exported as a 4:5 card.

RATINGS ranks every wearable piece by its piece stars, 1 to 5 in half steps, wherein every piece commences at 2.5 and moves with every vote. It is an adjusted plus-minus, the same principle as the player metrics on the remainder of the site, in which a single logistic model of every vote assigns each piece its own term after the color score and every other piece in the outfit have been accounted for, so that a piece receives no credit for strong partners, and each piece is shrunk toward zero until it has accumulated sufficient votes.

{{< image src="/img/process-1/ratings.png" alt="The CATALOGUE RATINGS tab: every wearable piece ranked by its piece stars, with slot, stars, term and vote counts" position="center" >}}

## Videos and Articles

The most viewed video of the month was DAVID GABRIEL GEORGES 5*+ RB HS Highlights (ARKMIX) on Nov 23, which stands at 19,003 views and 140 likes at present, and which is the first video on the ARKNDJL channel to surpass 1,000, 2,500, 5,000, and 10,000 views, all within four days. Travis Burgess (QB, North Carolina), Keisean Henderson (QB, Houston), and Luke Wafle (EDGE, USC) are on the CFB ARKLIST, and their ARKMIXes are listed under upcoming on video.exe.

I also released the 1NT full VODs from ESEA Main Season 59 against THE GUILD (Nov 18) and Kaos (Nov 20), and nine LAURSEN_111 shorts since Nov 16, the most viewed of which was "insane spraydown ez reads" with 2,407 views.

Your Team Should Tank is now on video.exe, numbered by episode, alongside LAURSEN_111 and ARKNDJL.

I published [How the ARKBOARD Works](/posts/arkboard-every-feature/) on Nov 2, [27 Strategy Questions, Answered](/posts/arkboard-research-27-questions/) on Nov 2, [Introducing XPM: Predictiveness, Stability, & Formulation Process](/posts/introducing-xpm/) on Nov 24, [Introducing XPM for College Basketball](/posts/introducing-cbb-xpm/) on Nov 26, and [PROCESS #0: My Design Philosophy, Anti-Minimalism, and the Beauty of Friction](/posts/process-0-design-philosophy/) on Nov 27, which stands at 82 views and 4 favorites at present.

## Social and Site Data

The site averaged 786 page views and 1,082 visitors a day in November through the 29th, against 368 page views and 453 visitors a day in October, so traffic somewhat more than doubled. The best day was Nov 28, with 1,696 page views and 1,777 visitors, and Nov 23 was the first day to exceed 1,500 visitors (1,718). The site surpassed 75,000 total visitors on Nov 21 and 75,000 total page views on Nov 28, and at its present rate it attains 100,000 visitors around Dec 9.

{{< postchart "p1-traffic" >}}

{{< postchart "p1-days" >}}

{{< image src="/img/process-1/traffic.png" alt="The ARKLOG traffic tab: views by day for 90 days, the weekly growth trend, traffic by weekday and by country" position="center" >}}

Tracking commenced on Nov 17 for LAURSEN_111 and Nov 18 for ARKNDJL. Since then @ARKNDJL on X rose from 2,420 followers to 2,477, and the ARKNDJL YouTube channel rose from 17 subscribers to 25, principally on account of the David Gabriel Georges video. My post about Drew Mestemaker on Nov 29 was my first to exceed 500 likes, and it stands at 958 likes and approximately 90,000 views.

{{< postchart "p1-x" >}}

LAURSEN_111 rose from 274 to 278 followers on Twitch, 100 to 111 on TikTok, and 38 to 45 on X, and remained at 42 on YouTube. TikTok surpassed 100 followers on Nov 17, and the best stream, on Nov 25, ran 3 hours and 10 minutes and peaked at 16 viewers.

{{< postchart "p1-laursen" >}}

ARKLOG itself surpassed 250 tests logged on Nov 2 and 1,000 changes logged on Nov 17, and it stands at 1,469 changes and 476 tests, of which 194 shipped, 186 part shipped, and 96 failed.
