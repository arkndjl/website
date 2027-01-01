+++
title = "Hockey Prospects :: ARKBOARD"
url = "/arkboard/hockey-prospects/"
description = "Hockey Prospects ARKBOARD: the 2027 NHL draft class and every drafted player still short of the NHL, graded on the 20-80 FV scale (the mean outcome, peak NHL WAR). The draft model is backtested on the 2008-19 classes: draft slot, draft-year production translated to NHL points (NHLe) and league; refit each season after the draft. Past classes with what every pick became. 2027 NHL mock drafts: predictive, blended, conviction."
keywords = ["arkboard", "hockey prospects", "nhl draft", "2027 nhl draft", "nhl draft rankings", "nhl prospects", "future value", "20-80 scale", "big board", "nhle", "nhl mock draft", "2027 nhl mock draft"]
draft = false
cover = "/og/hockey-prospects.png"
+++

{{< arknav >}}

{{< winpane title="hockey_prospects.exe :: 2027 draft" icon="hockey" sprite="px/hero-hockey" status="NHL API · Tankathon · Central Scouting · HockeyTech · MoneyPuck" class="winpane--art" />}}

{{< wintabs groups="players:draft board,drafted prospects,peak seasons,ARKLIST|draft:mock draft|model:fv model,past boards,all-time FV" side="true" season="hockeyp" label="Hockey prospects views" >}}
{{< hockeyboard view="board" tab="draft board" >}}
{{< hockeyboard view="pipe" tab="drafted prospects" >}}
{{< arklist sport="hockey-prospects" draft="yes" title="ARKLIST :: draft prospects" tab="ARKLIST" >}}
{{< arklist sport="hockey-prospects" draft="no" title="ARKLIST :: not draft eligible" tab="ARKLIST" >}}
{{< lazytab tab="peak seasons" >}}
{{< alltime sport="hkp" list="peak" title="peak seasons" tab="peak seasons" >}}
{{< /lazytab >}}
{{< hockeyboard view="past" tab="past boards" >}}
{{< desk tab="fv model" >}}
{{< deskcol >}}
{{< hockeyboard view="model" title="fv model" >}}
{{< /deskcol >}}
{{< deskcol >}}
{{< fvcard sport="hockey" title="fv scorecard" >}}
{{< /deskcol >}}
{{< /desk >}}
{{< wintabs tab="all-time FV" tabs="all-time FV,draft classes" sub="true" label="all-time FV views" >}}
{{< lazytab tab="all-time FV" >}}
{{< fvalltime sport="hockey" tab="all-time FV" >}}
{{< /lazytab >}}
{{< fvclasses sport="hockey" tab="draft classes" >}}
{{< /wintabs >}}
{{< wintabs tab="mock draft" tabs="predictive mock,blended mock,conviction mock,lottery" sub="true" label="mock draft views" >}}
{{< hockeymock mode="pred" tab="predictive mock" >}}
{{< hockeymock mode="blend" tab="blended mock" >}}
{{< hockeymock mode="conv" tab="conviction mock" >}}
{{< hockeymock mode="lottery" tab="lottery" >}}
{{< /wintabs >}}
{{< /wintabs >}}
