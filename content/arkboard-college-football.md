+++
title = "Football Prospects / CFB :: ARKBOARD"
url = "/arkboard/college-football/"
description = "Football Prospects (CFB) ARKBOARD: FBS + FCS players graded on the 20-80 FV scale; 2027 draft board; game projections, live scores; season odds; transfer portal, Transfer%; team builder offseason plans; recruit projections, next-season rosters; standouts; team talent; coaching staffs. auto-updated in season."
keywords = ["arkboard", "ark ranking", "college football", "nfl draft", "2027 nfl draft", "future value", "20-80 scale", "big board", "game projections", "transfer portal"]
draft = false
cover = "/og/college-football.png"
+++

{{< arknav >}}

{{< winpane title="football_prospects.exe :: CFB 2026-27" icon="football" sprite="px/hero-football" status="PFN · On3 · ESPN · CFBD · Rotoballer" class="winpane--art" />}}

{{< wintabs groups="players:board,leaders,standouts,awards,charts,ARKLIST|rosters:depth chart,returning,transactions|games:games,game table,bowls,top performers|teams:ARK Ranking,units,talent|market:portal,NIL,coaches|recruits:classes,class rankings,recruit transactions|draft:draft board,mock draft|history:all-time players,all-time,all-time FV|model:fv model,recruit model" side="true" season="cfb" label="College Football views" >}}
{{< cfbboard title="CFB 2026-27 :: 2027 draft board" tab="draft board" preset="d27" >}}
{{< cfbboard title="ARKLIST :: starred players" tab="ARKLIST" preset="star" >}}
{{< wintabs tab="awards" tabs="predictive awards,conviction awards" sub="true" label="awards views" >}}
{{< awards sport="cfb" tab="predictive awards" >}}
{{< awards sport="cfb" tab="conviction awards" view="conv" >}}
{{< /wintabs >}}
{{< arklist sport="college-football" only="prospects" title="ARKLIST :: prospects (recruits) and coaches" tab="ARKLIST" >}}
{{< wintabs tab="standouts" tabs="standouts,next up,true freshmen" sub="true" label="standouts views" >}}
{{< rookies sport="cfb" icon="football" title="true freshmen" tab="true freshmen" >}}
{{< cfbbreakout title="standouts" tab="standouts" >}}
{{< lazytab tab="next up" >}}
{{< rookies sport="cfb" src="data/next-up/cfb-tab.json" icon="football" title="next up" tab="next up" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="portal" tabs="portal,latest entries,transfer classes,transfer watch,re-signed,team builder" sub="true" label="portal views" >}}
{{< cfbbuilder title="team builder" tab="team builder" >}}
{{< lazytab tab="portal" >}}
{{< cfbportalboard view="players" tab="portal" >}}
{{< /lazytab >}}
{{< lazytab tab="latest entries" >}}
{{< cfbportalboard view="latest" tab="latest entries" >}}
{{< /lazytab >}}
{{< lazytab tab="transfer classes" >}}
{{< cfbportalboard view="classes" tab="transfer classes" >}}
{{< cfbportalboard view="past" tab="transfer classes" >}}
{{< cfbportal title="transfer portal :: 2026 moves" tab="transfer classes" moves="only" >}}
{{< /lazytab >}}
{{< lazytab tab="transfer watch" >}}
{{< xferwatch sport="cfb" view="players" tab="transfer watch" >}}
{{< /lazytab >}}
{{< lazytab tab="re-signed" >}}
{{< resigned sport="cfb" tab="re-signed" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< cfbgames title="games" tab="games" >}}
{{< lazytab tab="game table" >}}
{{< cfbgametable title="game table" tab="game table" >}}
{{< /lazytab >}}
{{< lazytab tab="bowls" >}}
{{< cfbbowls title="bowls" tab="bowls" >}}
{{< /lazytab >}}
{{< lazytab tab="top performers" >}}
{{< cfbtop title="top performers" tab="top performers" >}}
{{< /lazytab >}}
{{< lazytab tab="recruit transactions" >}}
{{< recruitnews sport="cfb" title="recruit transactions" tab="recruit transactions" >}}
{{< /lazytab >}}
{{< lazytab tab="class rankings" >}}
{{< cfbrecruits view="teams" title="class rankings" tab="class rankings" >}}
{{< /lazytab >}}
{{< lazytab tab="recruit model" >}}
{{< cfbrecruits view="model" title="recruit model" tab="recruit model" >}}
{{< /lazytab >}}
{{< desk tab="fv model" >}}
{{< deskcol >}}
{{< wintable title="fv conversions" gfx="1" icon="football" >}}
| FV | NFL outcome (measured) | Prime WAR | WAR/yr | Per class | Draft value |
| :---: | ----- | :---: | :---: | :---: | ----- |
| 80 | 5+ time All-Pro (generational) | 1.04 | 0.47 | ~1 | No. 1 pick |
| 75 | 3+ time All-Pro | 0.89 | 0.29 | ~1 | top 2 pick |
| 70 | 2-time All-Pro | 0.67 | 0.23 | ~3 | top 5 pick |
| 65 | All-Pro or 3+ Pro Bowls | 0.49 | 0.17 | ~7 | top 10 pick |
| 60 | Pro Bowler | 0.40 | 0.13 | ~16 | 1st round |
| 55 | 6+ seasons as a starter | 0.31 | 0.10 | ~25 | late 1st / 2nd round |
| 50 | 4+ seasons as a starter | 0.19 | 0.07 | ~32 | 2nd–3rd round |
| 45 | 2+ seasons as a starter | 0.09 | 0.05 | ~43 | rounds 3–4 |
| 40 | rotation, 48+ games | 0 | 0.02 | ~64 | rounds 4–6 |
| 35 | backup, 16+ games | 0 | 0.01 | ~98 | late round |
| 30 | drafted / camp roster | 0 | 0 | ~150 | late round / UDFA |
| 20 | non-NFL | — | 0 | — | — |
{{< /wintable >}}
{{< fvav title="fv to war" >}}
{{< /deskcol >}}
{{< deskcol >}}
{{< fvdist title="fv curve" >}}
{{< fvcard sport="cfb" title="fv scorecard" >}}
{{< fvnil title="fbs fv to xNIL" >}}
{{< fvnil title="fcs fv to xNIL" div="fcs" >}}
{{< cfbfcs title="fcs translation" >}}
{{< winlist title="cfb.exe" icon="football" >}}
- [How the Football ARKBOARD Works](/posts/football-arkboard-every-feature/) | method | Oct 14
- [PFN impact rankings](https://www.profootballnetwork.com/cfb-hq/impact-rankings/quarterback) | production source | live
- [On3 college rankings](https://www.on3.com/college/rankings/player/football/2026/) | talent source | live
- [CollegeFootballData](https://collegefootballdata.com) | recruiting, SP+, advanced stats | live
- [PFN industry consensus big board](https://www.profootballnetwork.com/nfl-draft-hq/industry-consensus-big-board) | scouting consensus: PFN, CBS, ESPN, James Foster, NBC, The Athletic, Yahoo | live
- [Tankathon NFL big board](https://www.tankathon.com/nfl/big_board) · [PFF big board](https://www.pff.com/draft/big-board) · [Kiper big board](https://www.espn.com/nfl/draft2027/story/_/id/50182998/2027-nfl-draft-rankings-kiper-big-board-top-prospects) | consensus boards 8, 9 and 10 | live
- [SEC, ACC, MAC and American availability reports](https://www.secsports.com/fbreports-archive) · [Rotoballer college news](https://www.rotoballer.com/player-news?sport=cfb) · [ESPN injuries](https://www.espn.com/college-football/injuries) | availability | live
{{< /winlist >}}
{{< /deskcol >}}
{{< /desk >}}
{{< lazytab tab="returning" >}}
{{< cfbreturning title="returning" tab="returning" >}}
{{< /lazytab >}}
{{< wintabs tab="all-time FV" tabs="all-time FV,draft classes" sub="true" label="all-time FV views" >}}
{{< lazytab tab="all-time FV" >}}
{{< fvalltime sport="cfb" tab="all-time FV" >}}
{{< /lazytab >}}
{{< fvclasses sport="cfb" tab="draft classes" >}}
{{< /wintabs >}}
{{< lazytab tab="transactions" >}}
{{< transactions sport="cfb" title="transactions" tab="transactions" >}}
{{< /lazytab >}}
{{< wintabs tab="board" tabs="all,all FBS,all FCS" sub="true" label="board views" >}}
{{< cfbboard title="CFB 2026-27 :: every graded player" tab="all" >}}
{{< cfbboard title="CFB 2026-27 :: every graded FBS player" tab="all FBS" preset="fbs" >}}
{{< cfbboard title="CFB 2026-27 :: every graded FCS player" tab="all FCS" preset="fcs" >}}
{{< /wintabs >}}
{{< wintabs tab="leaders" tabs="WAR leaders,QBs,QB ARKSV,skill players,specialists" sub="true" label="leaders views" >}}
{{< cfbboard title="WAR leaders" tab="WAR leaders" preset="war" >}}
{{< lazytab tab="QBs" >}}
{{< cfbqb title="QBs" tab="QBs" >}}
{{< /lazytab >}}
{{< lazytab tab="QB ARKSV" >}}
{{< cfbseason group="qbs" title="QB ARKSV" tab="QB ARKSV" >}}
{{< /lazytab >}}
{{< lazytab tab="skill players" >}}
{{< cfbseason group="skill" title="skill players" tab="skill players" >}}
{{< /lazytab >}}
{{< lazytab tab="specialists" >}}
{{< streturners sport="cfb" title="specialists" tab="specialists" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="depth chart" tabs="depth chart,backup watch" sub="true" label="depth chart views" >}}
{{< depthchart sport="cfb" title="depth chart" tab="depth chart" >}}
{{< lazytab tab="backup watch" >}}
{{< backupwatch sport="cfb" title="backup watch" tab="backup watch" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="ARK Ranking" tabs="ARK Ranking,season odds,bracket" sub="true" label="ARK Ranking views" >}}
{{< lazytab tab="ARK Ranking" >}}
{{< cfbrank title="ARK Ranking" tab="ARK Ranking" >}}
{{< /lazytab >}}
{{< lazytab tab="season odds" >}}
{{< cfbsim title="season odds :: 10,000 simulated seasons" tab="season odds" >}}
{{< /lazytab >}}
{{< lazytab tab="bracket" >}}{{< bracket k="cfb" title="projected bracket" tab="bracket" icon="football" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="units" tabs="offense,defense,formations,special teams" sub="true" label="units views" >}}
{{< lazytab tab="offense" >}}
{{< teamunits sport="cfb" view="offense" title="offense" tab="offense" >}}
{{< /lazytab >}}
{{< lazytab tab="defense" >}}
{{< teamunits sport="cfb" view="defense" title="defense" tab="defense" >}}
{{< /lazytab >}}
{{< lazytab tab="formations" >}}
{{< teamunits sport="cfb" view="formations" title="formations" tab="formations" >}}
{{< /lazytab >}}
{{< lazytab tab="special teams" >}}
{{< stteams sport="cfb" title="special teams" tab="special teams" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="talent" tabs="team talent,development" sub="true" label="talent views" >}}
{{< lazytab tab="team talent" >}}
{{< cfbteams title="team talent" tab="team talent" >}}
{{< /lazytab >}}
{{< lazytab tab="development" >}}
{{< schooldev sport="cfb" title="development" tab="development" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="NIL" tabs="NIL,team NIL,agencies,agency clients" sub="true" label="NIL views" >}}
{{< cfbboard title="NIL" tab="NIL" preset="nil" >}}
{{< lazytab tab="team NIL" >}}
{{< cfbnil title="team NIL" tab="team NIL" >}}
{{< /lazytab >}}
{{< lazytab tab="agencies" >}}
{{< agencies sport="cfb" title="NIL agencies" tab="agencies" >}}
{{< /lazytab >}}
{{< lazytab tab="agency clients" >}}
{{< agencies sport="cfb" view="clients" title="agency clients" tab="agency clients" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="coaches" tabs="staff,coaching jobs,coach pay,all-time coaches" sub="true" label="coaches views" >}}
{{< lazytab tab="staff" >}}
{{< cfbstaff title="staff" tab="staff" >}}
{{< /lazytab >}}
{{< lazytab tab="coaching jobs" >}}
{{< xferwatch sport="cfb" view="coaches" tab="coaching jobs" >}}
{{< cfbjobs title="coaching jobs" tab="coaching jobs" >}}
{{< /lazytab >}}
{{< lazytab tab="coach pay" >}}
{{< cfbcoachpay title="coach pay" tab="coach pay" >}}
{{< /lazytab >}}
{{< lazytab tab="all-time coaches" >}}
{{< coachalltime sport="cfb" title="all-time coaches" tab="all-time coaches" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="classes" tabs="2027 class,2028 class,2029 class,redshirts" sub="true" label="classes views" >}}
{{< lazytab tab="2027 class" >}}
{{< cfbrecruits view="class" title="2027 class" tab="2027 class" >}}
{{< /lazytab >}}
{{< lazytab tab="2028 class" >}}
{{< cfbrecruits view="future" year="2028" title="2028 class" tab="2028 class" >}}
{{< /lazytab >}}
{{< lazytab tab="2029 class" >}}
{{< cfbrecruits view="future" year="2029" title="2029 class" tab="2029 class" >}}
{{< /lazytab >}}
{{< lazytab tab="redshirts" >}}
{{< cfbrecruits view="redshirts" title="redshirts" tab="redshirts" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="mock draft" tabs="predictive mock,blended mock,conviction mock,udfa signings" sub="true" label="mock draft views" >}}
{{< lazytab tab="predictive mock" >}}
{{< cfbmock src="cfb_mock_pred" mode="pred" title="predictive mock" tab="predictive mock" >}}
{{< /lazytab >}}
{{< lazytab tab="blended mock" >}}
{{< cfbmock mode="blend" title="blended mock" tab="blended mock" >}}
{{< /lazytab >}}
{{< lazytab tab="conviction mock" >}}
{{< cfbmock src="cfb_mock_conv" mode="conv" title="conviction mock" tab="conviction mock" >}}
{{< /lazytab >}}
{{< lazytab tab="udfa signings" >}}
{{< cfbudfa src="cfb_mock_pred" title="udfa signings" tab="udfa signings" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="all-time players" tabs="peak seasons,careers,QB peak seasons,QB careers" sub="true" label="all-time players views" >}}
{{< lazytab tab="peak seasons" >}}
{{< alltime sport="cfb" list="peak" title="peak seasons" tab="peak seasons" >}}
{{< /lazytab >}}
{{< lazytab tab="careers" >}}
{{< alltime sport="cfb" list="career" title="careers" tab="careers" >}}
{{< /lazytab >}}
{{< lazytab tab="QB peak seasons" >}}
{{< alltime sport="cfb" list="peak" group="qbs" title="QB peak seasons" tab="QB peak seasons" >}}
{{< /lazytab >}}
{{< lazytab tab="QB careers" >}}
{{< alltime sport="cfb" list="career" group="qbs" title="QB careers" tab="QB careers" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="all-time" tabs="all-time teams,all-time offenses,all-time defenses" sub="true" label="all-time views" >}}
{{< lazytab tab="all-time teams" >}}
{{< alltime sport="cfb" list="teams" title="all-time teams" tab="all-time teams" >}}
{{< /lazytab >}}
{{< lazytab tab="all-time offenses" >}}
{{< alltime sport="cfb" list="offense" title="all-time offenses" tab="all-time offenses" >}}
{{< /lazytab >}}
{{< lazytab tab="all-time defenses" >}}
{{< alltime sport="cfb" list="defense" title="all-time defenses" tab="all-time defenses" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="charts" tabs="career chart,scatter" sub="true" label="charts views" >}}
{{< charts sport="cfb" view="career" tab="career chart" >}}
{{< charts sport="cfb" view="scatter" tab="scatter" >}}
{{< /wintabs >}}
{{< /wintabs >}}
