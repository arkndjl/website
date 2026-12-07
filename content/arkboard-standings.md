+++
title = "Rank / Standings :: ARKBOARD"
url = "/arkboard/standings/"
description = "Rank and standings for every sport on one page: standings, the playoff picture, polls, brackets, official stat leaders and scores beside the ARK Ranking and season odds from 10,000 simulated seasons; title odds across every competition; 18 soccer league tables, MLS and the UEFA cups; ATP, WTA and CS2 rankings."
keywords = ["arkboard", "standings", "arkranking", "ark ranking", "power rankings", "season odds", "title odds", "playoff odds", "games to watch", "best games this week", "nfl standings", "nba standings", "nhl standings", "college football standings", "college basketball standings", "playoff picture", "stat leaders", "ap poll", "coaches poll", "cfp rankings", "premier league table", "champions league table", "atp rankings", "wta rankings", "valve regional standings", "scores"]
draft = false
+++

{{< arknav >}}

{{< winpane title="rank_standings.exe" icon="standings" sprite="px/hero-standings" status="" class="winpane--art" />}}

{{< wintabs groups="all sports:games to watch,title odds|football:NFL,CFB|basketball:NBA,CBB|hockey:NHL|soccer:big five,more leagues,MLS,UEFA cups,soccer ranking,national teams|tennis:ATP,WTA|esports:CS2" side="true" season="hub" label="Rank / Standings views" >}}
{{< lazytab tab="games to watch" >}}{{< watch tab="games to watch" >}}{{< /lazytab >}}
{{< titleodds tab="title odds" >}}
{{< wintabs tab="NFL" tabs="NFL standings,NFL playoffs,NFL bracket,NFL ranking,NFL odds,NFL leaders,NFL scores" sub="true" season="nfl" label="NFL views" >}}
{{< lazytab tab="NFL standings" >}}{{< standings part="table" k="nfl" title="NFL standings" tab="NFL standings" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="NFL playoffs" >}}{{< standings part="picture" k="nfl" title="NFL playoff picture" tab="NFL playoffs" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="NFL bracket" >}}{{< bracket k="nfl" title="NFL projected bracket" tab="NFL bracket" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="NFL ranking" >}}{{< nflpower title="NFL :: ARK Ranking" tab="NFL ranking" >}}{{< /lazytab >}}
{{< lazytab tab="NFL odds" >}}{{< nflsim title="NFL season odds" tab="NFL odds" >}}{{< /lazytab >}}
{{< lazytab tab="NFL leaders" >}}{{< standings part="leaders" k="nfl" title="NFL stat leaders" tab="NFL leaders" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="NFL scores" >}}{{< standings part="scores" k="nfl" title="NFL scores and schedule" tab="NFL scores" icon="football" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="CFB" tabs="CFB standings,CFB titles,CFB polls,CFB bracket,CFB ranking,CFB odds,CFB leaders,CFB scores" sub="true" season="cfb" label="CFB views" >}}
{{< lazytab tab="CFB standings" >}}{{< standings part="table" k="cfb" title="CFB standings" tab="CFB standings" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="CFB titles" >}}{{< standings part="titles" k="cfb" title="CFB conference championships" tab="CFB titles" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="CFB polls" >}}{{< standings part="polls" k="cfb" title="CFB polls" tab="CFB polls" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="CFB bracket" >}}{{< bracket k="cfb" title="CFP projected bracket" tab="CFB bracket" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="CFB ranking" >}}{{< cfbrank title="CFB" tab="CFB ranking" >}}{{< /lazytab >}}
{{< lazytab tab="CFB odds" >}}{{< cfbsim title="CFB season odds :: 10,000 simulated seasons" tab="CFB odds" >}}{{< /lazytab >}}
{{< lazytab tab="CFB leaders" >}}{{< standings part="leaders" k="cfb" title="CFB stat leaders" tab="CFB leaders" icon="football" >}}{{< /lazytab >}}
{{< lazytab tab="CFB scores" >}}{{< standings part="scores" k="cfb" title="CFB scores and schedule" tab="CFB scores" icon="football" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="NBA" tabs="NBA standings,NBA playoffs,NBA bracket,NBA ranking,NBA odds,NBA leaders,NBA scores" sub="true" season="nba" label="NBA views" >}}
{{< lazytab tab="NBA standings" >}}{{< standings part="table" k="nba" title="NBA standings" tab="NBA standings" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="NBA playoffs" >}}{{< standings part="picture" k="nba" title="NBA playoff picture" tab="NBA playoffs" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="NBA bracket" >}}{{< bracket k="nba" title="NBA projected bracket" tab="NBA bracket" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="NBA ranking" >}}{{< nbapower title="NBA :: ARK Ranking" tab="NBA ranking" >}}{{< /lazytab >}}
{{< lazytab tab="NBA odds" >}}{{< nbasim title="NBA season odds" tab="NBA odds" >}}{{< /lazytab >}}
{{< lazytab tab="NBA leaders" >}}{{< standings part="leaders" k="nba" title="NBA stat leaders" tab="NBA leaders" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="NBA scores" >}}{{< standings part="scores" k="nba" title="NBA scores and schedule" tab="NBA scores" icon="basketball" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="CBB" tabs="CBB standings,CBB titles,CBB polls,CBB bracket,CBB ranking,CBB odds,NCAA tourney,CBB leaders,CBB scores" sub="true" season="cbb" label="CBB views" >}}
{{< lazytab tab="CBB standings" >}}{{< standings part="table" k="cbb" title="CBB standings" tab="CBB standings" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="CBB titles" >}}{{< standings part="titles" k="cbb" title="CBB conference tournaments" tab="CBB titles" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="CBB polls" >}}{{< standings part="polls" k="cbb" title="CBB polls" tab="CBB polls" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="CBB bracket" >}}{{< bracket k="cbb" title="NCAA tournament projected bracket" tab="CBB bracket" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="CBB ranking" >}}{{< cbbpower title="CBB :: ARK Ranking" tab="CBB ranking" >}}{{< /lazytab >}}
{{< lazytab tab="CBB odds" >}}{{< cbbsim title="CBB season odds" tab="CBB odds" >}}{{< /lazytab >}}
{{< lazytab tab="NCAA tourney" >}}{{< cbbtourney title="NCAA tournament odds" tab="NCAA tourney" >}}{{< /lazytab >}}
{{< lazytab tab="CBB leaders" >}}{{< standings part="leaders" k="cbb" title="CBB stat leaders" tab="CBB leaders" icon="basketball" >}}{{< /lazytab >}}
{{< lazytab tab="CBB scores" >}}{{< standings part="scores" k="cbb" title="CBB scores and schedule" tab="CBB scores" icon="basketball" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="NHL" tabs="NHL standings,NHL playoffs,NHL bracket,NHL ranking,NHL odds,NHL leaders,NHL scores" sub="true" season="nhl" label="NHL views" >}}
{{< lazytab tab="NHL standings" >}}{{< standings part="table" k="nhl" title="NHL standings" tab="NHL standings" icon="hockey" >}}{{< /lazytab >}}
{{< lazytab tab="NHL playoffs" >}}{{< standings part="picture" k="nhl" title="NHL playoff picture" tab="NHL playoffs" icon="hockey" >}}{{< /lazytab >}}
{{< lazytab tab="NHL bracket" >}}{{< bracket k="nhl" title="NHL projected bracket" tab="NHL bracket" icon="hockey" >}}{{< /lazytab >}}
{{< lazytab tab="NHL ranking" >}}{{< nhlpower title="NHL :: ARK Ranking" tab="NHL ranking" >}}{{< /lazytab >}}
{{< lazytab tab="NHL odds" >}}{{< nhlsim title="NHL season odds" tab="NHL odds" >}}{{< /lazytab >}}
{{< lazytab tab="NHL leaders" >}}{{< standings part="leaders" k="nhl" title="NHL stat leaders" tab="NHL leaders" icon="hockey" >}}{{< /lazytab >}}
{{< lazytab tab="NHL scores" >}}{{< standings part="scores" k="nhl" title="NHL scores and schedule" tab="NHL scores" icon="hockey" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< lazytab tab="soccer ranking" >}}{{< soccerpower title="soccer" tab="soccer ranking" >}}{{< /lazytab >}}
{{< wintabs tab="national teams" tabs="national teams,Nations League" sub="true" label="national teams views" >}}
{{< lazytab tab="national teams" >}}{{< soccerintl view="ranking" title="national teams" tab="national teams" >}}{{< /lazytab >}}
{{< lazytab tab="Nations League" >}}{{< soccerintl view="nl" title="Nations League" tab="Nations League" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="big five" tabs="Premier League,La Liga,Bundesliga,Serie A,Ligue 1" sub="true" label="big five views" >}}
{{< lazytab tab="Premier League" >}}{{< standings part="table" k="eng.1" title="Premier League table" tab="Premier League" icon="soccer" >}}{{< soccerleague lg="eng.1" title="Premier League" tab="Premier League" >}}{{< standings part="leaders" k="eng.1" title="Premier League" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="La Liga" >}}{{< standings part="table" k="esp.1" title="La Liga table" tab="La Liga" icon="soccer" >}}{{< soccerleague lg="esp.1" title="La Liga" tab="La Liga" >}}{{< standings part="leaders" k="esp.1" title="La Liga" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Bundesliga" >}}{{< standings part="table" k="ger.1" title="Bundesliga table" tab="Bundesliga" icon="soccer" >}}{{< soccerleague lg="ger.1" title="Bundesliga" tab="Bundesliga" >}}{{< standings part="leaders" k="ger.1" title="Bundesliga" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Serie A" >}}{{< standings part="table" k="ita.1" title="Serie A table" tab="Serie A" icon="soccer" >}}{{< soccerleague lg="ita.1" title="Serie A" tab="Serie A" >}}{{< standings part="leaders" k="ita.1" title="Serie A" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Ligue 1" >}}{{< standings part="table" k="fra.1" title="Ligue 1 table" tab="Ligue 1" icon="soccer" >}}{{< soccerleague lg="fra.1" title="Ligue 1" tab="Ligue 1" >}}{{< standings part="leaders" k="fra.1" title="Ligue 1" icon="soccer" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="more leagues" tabs="Eredivisie,Primeira Liga,Pro League,Super Lig,Czech Liga,Greek SL,Ekstraklasa,Superliga,Swiss SL,Eliteserien,Austria,Scottish Prem,Allsvenskan" sub="true" label="more leagues views" >}}
{{< lazytab tab="Eredivisie" >}}{{< standings part="table" k="ned.1" title="Eredivisie table" tab="Eredivisie" icon="soccer" >}}{{< soccerleague lg="ned.1" title="Eredivisie" tab="Eredivisie" >}}{{< standings part="leaders" k="ned.1" title="Eredivisie" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Primeira Liga" >}}{{< standings part="table" k="por.1" title="Primeira Liga table" tab="Primeira Liga" icon="soccer" >}}{{< soccerleague lg="por.1" title="Primeira Liga" tab="Primeira Liga" >}}{{< standings part="leaders" k="por.1" title="Primeira Liga" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Pro League" >}}{{< standings part="table" k="bel.1" title="Belgian Pro League table" tab="Pro League" icon="soccer" >}}{{< soccerleague lg="bel.1" title="Belgian Pro League" tab="Pro League" >}}{{< standings part="leaders" k="bel.1" title="Pro League" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Super Lig" >}}{{< standings part="table" k="tur.1" title="Super Lig table" tab="Super Lig" icon="soccer" >}}{{< soccerleague lg="tur.1" title="Süper Lig" tab="Super Lig" >}}{{< standings part="leaders" k="tur.1" title="Super Lig" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Czech Liga" >}}{{< standings part="table" k="cze.1" title="Czech Liga table" tab="Czech Liga" icon="soccer" >}}{{< soccerleague lg="cze.1" title="Czech First League" tab="Czech Liga" >}}{{< standings part="leaders" k="cze.1" title="Czech Liga" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Greek SL" >}}{{< standings part="table" k="gre.1" title="Greek SL table" tab="Greek SL" icon="soccer" >}}{{< soccerleague lg="gre.1" title="Greek Super League" tab="Greek SL" >}}{{< standings part="leaders" k="gre.1" title="Greek SL" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Ekstraklasa" >}}{{< standings part="table" k="pol.1" title="Ekstraklasa table" tab="Ekstraklasa" icon="soccer" >}}{{< soccerleague lg="pol.1" title="Ekstraklasa" tab="Ekstraklasa" >}}{{< standings part="leaders" k="pol.1" title="Ekstraklasa" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Superliga" >}}{{< standings part="table" k="den.1" title="Superliga table" tab="Superliga" icon="soccer" >}}{{< soccerleague lg="den.1" title="Danish Superliga" tab="Superliga" >}}{{< standings part="leaders" k="den.1" title="Superliga" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Swiss SL" >}}{{< standings part="table" k="sui.1" title="Swiss SL table" tab="Swiss SL" icon="soccer" >}}{{< soccerleague lg="sui.1" title="Swiss Super League" tab="Swiss SL" >}}{{< standings part="leaders" k="sui.1" title="Swiss SL" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Eliteserien" >}}{{< standings part="table" k="nor.1" title="Eliteserien table" tab="Eliteserien" icon="soccer" >}}{{< soccerleague lg="nor.1" title="Eliteserien" tab="Eliteserien" >}}{{< standings part="leaders" k="nor.1" title="Eliteserien" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Austria" >}}{{< standings part="table" k="aut.1" title="Austria table" tab="Austria" icon="soccer" >}}{{< soccerleague lg="aut.1" title="Austrian Bundesliga" tab="Austria" >}}{{< standings part="leaders" k="aut.1" title="Austria" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Scottish Prem" >}}{{< standings part="table" k="sco.1" title="Scottish Prem table" tab="Scottish Prem" icon="soccer" >}}{{< soccerleague lg="sco.1" title="Scottish Premiership" tab="Scottish Prem" >}}{{< standings part="leaders" k="sco.1" title="Scottish Prem" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="Allsvenskan" >}}{{< standings part="table" k="swe.1" title="Allsvenskan table" tab="Allsvenskan" icon="soccer" >}}{{< soccerleague lg="swe.1" title="Allsvenskan" tab="Allsvenskan" >}}{{< standings part="leaders" k="swe.1" title="Allsvenskan" icon="soccer" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="MLS" tabs="MLS,MLS bracket" sub="true" season="soccer" label="MLS views" >}}
{{< lazytab tab="MLS" >}}{{< standings part="table" k="usa.1" title="MLS table" tab="MLS" icon="soccer" >}}{{< soccermls tab="MLS" >}}{{< standings part="leaders" k="usa.1" title="MLS" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="MLS bracket" >}}{{< bracket k="soccer" title="MLS projected bracket" tab="MLS bracket" icon="soccer" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="UEFA cups" tabs="Champions League,Europa League,Conference League,UCL bracket,UEL bracket,UECL bracket" sub="true" season="soccer" label="UEFA cups views" >}}
{{< lazytab tab="Champions League" >}}{{< standings part="table" k="uefa.champions" title="Champions League table" tab="Champions League" icon="soccer" >}}{{< socceruefa lg="uefa.champions" title="Champions League" tab="Champions League" >}}{{< /lazytab >}}
{{< lazytab tab="Europa League" >}}{{< standings part="table" k="uefa.europa" title="Europa League table" tab="Europa League" icon="soccer" >}}{{< socceruefa lg="uefa.europa" title="Europa League" tab="Europa League" >}}{{< /lazytab >}}
{{< lazytab tab="Conference League" >}}{{< standings part="table" k="uefa.europa.conf" title="Conference League table" tab="Conference League" icon="soccer" >}}{{< socceruefa lg="uefa.europa.conf" title="Conference League" tab="Conference League" >}}{{< /lazytab >}}
{{< lazytab tab="UCL bracket" >}}{{< bracket k="ucl" title="Champions League projected bracket" tab="UCL bracket" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="UEL bracket" >}}{{< bracket k="uel" title="Europa League projected bracket" tab="UEL bracket" icon="soccer" >}}{{< /lazytab >}}
{{< lazytab tab="UECL bracket" >}}{{< bracket k="uecl" title="Conference League projected bracket" tab="UECL bracket" icon="soccer" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="ATP" tabs="ATP ARK Ranking,ATP ranking" sub="true" label="ATP views" >}}
{{< lazytab tab="ATP ARK Ranking" >}}{{< tennisrank tour="atp" title="ATP :: ARK Ranking" tab="ATP ARK Ranking" >}}{{< /lazytab >}}
{{< lazytab tab="ATP ranking" >}}{{< standings part="rank" k="atp" title="ATP ranking" tab="ATP ranking" icon="tennis" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="WTA" tabs="WTA ARK Ranking,WTA ranking" sub="true" label="WTA views" >}}
{{< lazytab tab="WTA ARK Ranking" >}}{{< tennisrank tour="wta" title="WTA :: ARK Ranking" tab="WTA ARK Ranking" >}}{{< /lazytab >}}
{{< lazytab tab="WTA ranking" >}}{{< standings part="rank" k="wta" title="WTA ranking" tab="WTA ranking" icon="tennis" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< wintabs tab="CS2" tabs="CS2 ARK Ranking,CS2 ranking" sub="true" label="CS2 views" >}}
{{< lazytab tab="CS2 ARK Ranking" >}}{{< cs2rank title="Counter-Strike :: ARK Ranking" tab="CS2 ARK Ranking" >}}{{< /lazytab >}}
{{< lazytab tab="CS2 ranking" >}}{{< standings part="vrs" title="Counter-Strike" tab="CS2 ranking" >}}{{< /lazytab >}}
{{< /wintabs >}}
{{< /wintabs >}}
