+++
title = "Basketball Prospects / CBB :: ARKBOARD"
url = "/arkboard/college-basketball/"
description = "Basketball Prospects (CBB) ARKBOARD: game projections (model line, win probability, projected score), ARK Ranking (power rankings), season odds and NCAA tournament odds (bids, seeds, Final Four, title) for every D-I team; every 2026-27 D-I player, the international prospects and NCAA D-II and D-III players (with D-1%, the chance of a D-I roster next season) graded on the 20-80 FV scale (peak NBA ARKPM), updated daily in season; 2027 NBA mock drafts (predictive, blended, conviction); HS recruit boards for the 2027-2029 classes on the FV value scale, with class rankings; FV drivers backtested against NBA careers (On3, 247, Barttorvik); past preseason boards with outcomes; ARKBOARD NBA 2026 final top 30."
keywords = ["arkboard", "ark ranking", "college basketball", "college basketball model", "ARK Ranking", "nba draft", "2027 nba draft", "future value", "20-80 scale", "big board", "barttorvik", "on3"]
draft = false
cover = "/og/college-basketball.png"
+++

{{< arknav >}}

{{< winpane title="basketball_prospects.exe :: CBB 2026-27" icon="basketball" sprite="px/hero-basketball" status="daily in season · Barttorvik · On3 · 247 · ESPN" class="winpane--art" />}}

{{< wintabs groups="players:board,leaders,standouts,awards,charts,ARKLIST|rosters:depth chart,lineups,returning,transactions|games:games,game table,top performers|teams:ARK Ranking,units,talent|market:portal,NIL,coaches|recruits:classes,class rankings,recruit transactions|draft:draft board,mock draft|history:all-time players,all-time,all-time FV|model:fv model,recruit model" side="true" season="cbb" label="College Basketball views" >}}
{{< wintabs tab="board" tabs="all,international" sub="true" label="board views" >}}
{{< cbbboard title="CBB 2026-27" tab="all" >}}
{{< lazytab tab="international" >}}
{{< cbbintl title="international" tab="international" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="standouts" tabs="standouts,next up,true freshmen" sub="true" label="standouts views" >}}
{{< rookies sport="cbb" icon="basketball" title="true freshmen" tab="true freshmen" >}}
{{< lazytab tab="standouts" >}}
{{< rookies sport="cbb" src="data/cbb/breakouts.json" icon="basketball" title="standouts" tab="standouts" >}}
{{< /lazytab >}}
{{< lazytab tab="next up" >}}
{{< rookies sport="cbb" src="data/next-up/cbb-tab.json" icon="basketball" title="next up" tab="next up" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< lazytab tab="draft board" >}}
{{< rookies sport="cbb" src="data/cbb/draft.json" icon="basketball" title="draft board" tab="draft board" >}}
{{< /lazytab >}}
{{< wintabs tab="awards" tabs="predictive awards,conviction awards" sub="true" label="awards views" >}}
{{< awards sport="cbb" tab="predictive awards" >}}
{{< awards sport="cbb" tab="conviction awards" view="conv" >}}
{{< /wintabs >}}
{{< arklist sport="college-basketball" draft="yes" title="ARKLIST :: draft prospects" tab="ARKLIST" >}}
{{< arklist sport="college-basketball" draft="no" title="ARKLIST :: not draft eligible" tab="ARKLIST" >}}
{{< cbbgames title="games" tab="games" >}}
{{< cbbgametable title="game table" tab="game table" >}}
{{< lazytab tab="top performers" >}}
{{< rookies sport="cbb" src="data/cbb/top.json" icon="basketball" title="top performers" tab="top performers" >}}
{{< /lazytab >}}
{{< desk tab="fv model" >}}
{{< deskcol >}}
{{< cbbfv title="fv conversions" >}}
{{< cbbfv view="calib" title="fv calibration" >}}
{{< fvcard sport="cbb" title="fv scorecard" >}}
{{< /deskcol >}}
{{< deskcol >}}
{{< cbbfv view="model" title="fv model" >}}
{{< cbbfv view="intl" title="internationals" >}}
{{< cbblive title="in season" >}}
{{< /deskcol >}}
{{< /desk >}}
{{< lazytab tab="returning" >}}
{{< teamunits sport="cbb" feed="cbb_teamtabs" view="returning" title="returning" tab="returning" >}}
{{< /lazytab >}}
{{< wintabs tab="portal" tabs="portal,team builder" sub="true" label="portal views" >}}
{{< lazytab tab="portal" >}}
{{< xferwatch sport="cbb" view="players" tab="portal" >}}
{{< rookies sport="cbb" src="data/cbb/portal.json" icon="basketball" title="transfer portal" tab="portal" unless="cbb" key="pxpm" >}}
{{< /lazytab >}}
{{< cbbbuilder title="team builder" tab="team builder" >}}
{{< /wintabs >}}
{{< lazytab tab="recruit transactions" >}}
{{< recruitnews sport="cbb" title="recruit transactions" tab="recruit transactions" >}}
{{< /lazytab >}}
{{< lazytab tab="class rankings" >}}
{{< cbbrecruits view="teams" title="class rankings" tab="class rankings" >}}
{{< /lazytab >}}
{{< lazytab tab="recruit model" >}}
{{< cbbrecruits view="model" title="recruit model" tab="recruit model" >}}
{{< /lazytab >}}
{{< wintabs tab="all-time FV" tabs="all-time FV,draft classes" sub="true" label="all-time FV views" >}}
{{< lazytab tab="all-time FV" >}}
{{< fvalltime sport="cbb" tab="all-time FV" >}}
{{< /lazytab >}}
{{< fvclasses sport="cbb" tab="draft classes" >}}
{{< /wintabs >}}
{{< lazytab tab="transactions" >}}
{{< transactions sport="cbb" title="transactions" tab="transactions" >}}
{{< /lazytab >}}
{{< wintabs tab="leaders" tabs="VORA/ARKPM leaders,pARKPM,stats" sub="true" label="leaders views" >}}
{{< lazytab tab="VORA/ARKPM leaders" >}}
{{< rookies sport="cbb" src="data/cbb/war.json" icon="basketball" title="VORA/ARKPM leaders" tab="VORA/ARKPM leaders" >}}
{{< /lazytab >}}
{{< lazytab tab="pARKPM" >}}
{{< rookies sport="cbb" src="data/cbb/pxpm.json" icon="basketball" title="pARKPM" tab="pARKPM" >}}
{{< /lazytab >}}
{{< lazytab tab="stats" >}}
{{< rookies sport="cbb" src="data/cbb/stats.json" icon="basketball" title="stats" tab="stats" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="depth chart" tabs="depth chart,backup watch" sub="true" label="depth chart views" >}}
{{< depthchart sport="cbb" title="depth chart" tab="depth chart" >}}
{{< backupwatch sport="cbb" title="backup watch" tab="backup watch" >}}
{{< /wintabs >}}
{{< wintabs tab="lineups" tabs="lineups,on/off,lineup leaders" sub="true" label="lineups views" >}}
{{< cbblineups view="units" title="lineups" tab="lineups" >}}
{{< cbblineups view="onoff" title="on/off" tab="on/off" >}}
{{< lineupleaders sport="cbb" title="lineup leaders" tab="lineup leaders" >}}
{{< /wintabs >}}
{{< wintabs tab="ARK Ranking" tabs="ARK Ranking,season odds,tournament odds,bracket" sub="true" label="ARK Ranking views" >}}
{{< cbbpower title="ARK Ranking" tab="ARK Ranking" >}}
{{< cbbsim title="season odds" tab="season odds" >}}
{{< cbbtourney title="ncaa tournament odds" tab="tournament odds" >}}
{{< lazytab tab="bracket" >}}{{< bracket k="cbb" title="projected bracket" tab="bracket" icon="basketball" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="units" tabs="offense,defense" sub="true" label="units views" >}}
{{< lazytab tab="offense" >}}
{{< teamunits sport="cbb" view="offense" title="offense" tab="offense" >}}
{{< /lazytab >}}
{{< lazytab tab="defense" >}}
{{< teamunits sport="cbb" view="defense" title="defense" tab="defense" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="talent" tabs="team talent,development" sub="true" label="talent views" >}}
{{< lazytab tab="team talent" >}}
{{< teamunits sport="cbb" feed="cbb_teamtabs" view="talent" title="team talent" tab="team talent" >}}
{{< /lazytab >}}
{{< lazytab tab="development" >}}
{{< schooldev sport="cbb" title="development" tab="development" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="NIL" tabs="NIL,team NIL,agencies,agency clients" sub="true" label="NIL views" >}}
{{< lazytab tab="NIL" >}}
{{< cbbnil title="NIL" tab="NIL" >}}
{{< /lazytab >}}
{{< lazytab tab="team NIL" >}}
{{< cbbnil view="teams" title="team NIL" tab="team NIL" >}}
{{< /lazytab >}}
{{< lazytab tab="agencies" >}}
{{< agencies sport="cbb" title="NIL agencies" tab="agencies" >}}
{{< /lazytab >}}
{{< lazytab tab="agency clients" >}}
{{< agencies sport="cbb" view="clients" title="agency clients" tab="agency clients" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="coaches" tabs="staff,coaching jobs,coach pay,all-time coaches" sub="true" label="coaches views" >}}
{{< lazytab tab="staff" >}}
{{< cbbstaff title="staff" tab="staff" >}}
{{< /lazytab >}}
{{< lazytab tab="coaching jobs" >}}
{{< xferwatch sport="cbb" view="coaches" tab="coaching jobs" >}}
{{< cbbjobs title="coaching jobs" tab="coaching jobs" >}}
{{< /lazytab >}}
{{< lazytab tab="coach pay" >}}
{{< cbbcoachpay title="coach pay" tab="coach pay" >}}
{{< /lazytab >}}
{{< lazytab tab="all-time coaches" >}}
{{< coachalltime sport="cbb" title="all-time coaches" tab="all-time coaches" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="classes" tabs="2027 class,2028 class,2029 class" sub="true" label="classes views" >}}
{{< lazytab tab="2027 class" >}}
{{< cbbrecruits view="class" year="2027" title="2027 class" tab="2027 class" >}}
{{< /lazytab >}}
{{< lazytab tab="2028 class" >}}
{{< cbbrecruits view="class" year="2028" title="2028 class" tab="2028 class" >}}
{{< /lazytab >}}
{{< lazytab tab="2029 class" >}}
{{< cbbrecruits view="class" year="2029" title="2029 class" tab="2029 class" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="mock draft" tabs="predictive mock,blended mock,conviction mock,udfa signings" sub="true" label="mock draft views" >}}
{{< cbbmock mode="pred" title="predictive mock" tab="predictive mock" >}}
{{< cbbmock mode="blend" title="blended mock" tab="blended mock" >}}
{{< cbbmock mode="conv" title="conviction mock" tab="conviction mock" >}}
{{< lazytab tab="udfa signings" >}}
{{< cbbudfa title="udfa signings" tab="udfa signings" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="all-time" tabs="all-time teams,all-time offenses,all-time defenses" sub="true" label="all-time views" >}}
{{< lazytab tab="all-time teams" >}}
{{< alltime sport="cbb" list="teams" title="all-time teams" tab="all-time teams" >}}
{{< /lazytab >}}
{{< lazytab tab="all-time offenses" >}}
{{< alltime sport="cbb" list="offense" title="all-time offenses" tab="all-time offenses" >}}
{{< /lazytab >}}
{{< lazytab tab="all-time defenses" >}}
{{< alltime sport="cbb" list="defense" title="all-time defenses" tab="all-time defenses" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="all-time players" tabs="peak seasons,careers" sub="true" label="all-time players views" >}}
{{< lazytab tab="peak seasons" >}}
{{< alltime sport="cbb" list="peak" title="peak seasons" tab="peak seasons" >}}
{{< /lazytab >}}
{{< lazytab tab="careers" >}}
{{< alltime sport="cbb" list="career" title="careers" tab="careers" >}}
{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="charts" tabs="career chart,scatter" sub="true" label="charts views" >}}
{{< charts sport="cbb" view="career" tab="career chart" >}}
{{< charts sport="cbb" view="scatter" tab="scatter" >}}
{{< /wintabs >}}
{{< /wintabs >}}
