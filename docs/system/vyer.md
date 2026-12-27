# Vyerna

Flyttat ur CLAUDE.md (2026-11-18). Arbetsreglerna står kvar där; här är hur systemen
fungerar och deras siffror. Uppdatera här när systemet ändras.

**Klienten och verkstaden** (sedan bytet M8, 2026-12-20, `docs/BYTET.md`): spelarna ser vyerna i klienten
(`web/client/src/vyer/`, på startsidan och lika mot workern och servern). Textual-vyerna i `ui/` är verkstaden och
förlagan: klienten ritar samma `GameView` (`sim/protocol.py`) och provas mot fixturer ur Python, och varje vy i
klienten finns i `ui/views.py` (planens beslut 7; undantaget är världskartan). Klientens egna register är `VYER` och `PANELVYER` i `vyer/vy.ts`. Verkstaden är fryst (beslut 6): ett nytt drag i en vy byggs i
klienten, och Textual får det bara om testerna eller botarna behöver det. Punkterna nedan beskriver förlagan i `ui/`
först och klienten under "I klienten".

**Klientens utseende** (kaptenens beslut 2026-12-17): varje vy ser ut som instrumentet den föreställer (sjökortet på papper, sonaren i grön fosfor,
utsikten i periskopets okular, ubåten som varvets ritning, loggen maskinskriven). Tätt läge är standard: rader i stället för kort, text med fast minsta
storlek (ett litet fönster får färre rader, inte mindre text), ingen glöd och inga rundade skärmar. Spelaren väljer ljusa eller mörka färger, och rött ljus
ligger ovanpå båda. Färger och storlekar är värden i `stil.css` som vyerna läser, aldrig siffror i en vy.

- **Huvudskärmen** (`GameScreen` i `ui/app.py`, 2026-11-24): statusraden, översikten (`OverviewPanel` i
  `ui/widgets.py`, ritad varannan halvsekund medan den syns) och under den loggremsan med djupmätaren bredvid,
  9 rader från 100 × 30 (`BIG_MIN`, klassen `big`), annars 7. `Esc` och `översikt` går tillbaka hit
  (`SubApp._overview_word`). Översikten är ingen vy i Tab-ordningen (sedan 2026-11-25; förut var den det i små
  fönster, där loggen var huvudskärm). `ReportLog.emit` sparar raderna (`entries`) och speglar dem till
  loggboken när den är nere (`mirror`); skriv aldrig loggrader med `write`.
- **Loggboken** (i terminalen ett lager, `ui/logdrawer.py`, `LogDrawer`, 2026-11-25; förut vyn `LogScreen`; i
  webbklienten en egen vy sedan Ö6, se nedan): i terminalen fäller PageUp i vilken vy
  som helst (också huvudskärmen, inte hytten) ned hela loggen över vyns nedre 70 % ovanför orderraden
  (`overlay: screen`, `place()` efter höjden; Textuals `position: absolute` ensam tog plats i layouten). Den står
  sist; PageUp en sida bakåt, PageDown framåt och förbi slutet upp, `Esc` (tom orderrad: `OrderLine`, på
  huvudskärmen appens binding) upp. Orderraden behåller fokus, så order går att ge med loggen nere. `logg`
  växlar, `telegram` visar bara remsorna (`DrawerLog.only_telegrams`), slutrapporten fäller ned den i full höjd.
  Ingen bokstav: orderraden tar alla (`läget`, `länsa` …). Mellanslag växlar inte filter (vyerna använder det).
  I webbklienten (M4.14, `web/client/src/vyer/loggbok.ts`, `remsor.ts`, `fjarrskrivare.ts`; Ö6, kaptenens beslut
  2026-12-20) är loggboken kaptenens bok, en egen vy över hela mittfältet: samma logg som remsan under översikten i ett
  annat läge (ingen kopia), med huvudraden och orderraden kvar så att order går att ge medan kaptenen läser. `logg`
  öppnar och stänger den från vilken vy som helst, `telegram` visar bara remsorna; Esc går tillbaka till den vy kaptenen
  kom från, som står kvar dold under boken och vars tangenter vilar så länge. Den står inte i Tab-ordningen: Tab stänger
  den och förstorar nästa panel, och en vys ord stänger den. PageUp och PageDown bläddrar i boken, och i remsan när
  boken är stängd; de öppnar och stänger den aldrig. Hjulet rullar. Remsorna (`ui/strips.py`) står under radiomannens
  rad ur `Report.data`, ordern skrivs först ut på fjärrskrivaren (Enter, Esc, Tab eller en order stänger, inte när en
  sparad båt tas tillbaka; ett klick gör som Enter: det första skriver klart ordern, nästa tar befälet, men inte inom 0,5 s sedan den kom upp eller
  0,6 s sedan ordern blev klar, och inte när musen dragits för att markera text; telefonen har sin knapp med samma spärr, `Spelskarm.fjarrklick`) och slutrapporten är донесение och `ending_rows` sist i loggen, med boken öppen
  (fjärrskrivaren stängs först, så att ordern blir en remsa före). Stämplarna och staberna ur `ord.json loggbok`.
  Efter en omladdad sida är loggen i sidan tom, och båtens logg kommer tillbaka från servern (LB1, `sim/patrullogg.py`): vyn `log`, ren JSON med bara det som
  loggen visar, en gång per anslutning (`Seat.connect`, `Spel.logg`, `Logg.tidigare`), under raden "Loggen hittills under patrullen:", med datumet som egen rad när loggen har flera
  dygn, och havets namn efter det när båten varit i flera hav (`hav`): klockan kan ha backat mellan dem, så raden kommer varje gång datumet eller havet byts, och sist för havet nu om inget sagts där än. Inget läses upp eller låter. Efter ett avbrott på samma sida skrivs bara det som sades medan förbindelsen var nere (raderna efter speltiden i den senaste sändningen). Kaptenens egna
  order kommer inte tillbaka: de sparas inte. Den som nyss fått båten får ingen logg, om hon inte har den med sig från ett annat hav.
  Telegrammen som inte står i loggen (gallrade, eller från en båt sparad före den) kommer för sig: servern skickar de av de 60 senaste mottagna telegrammen en gång per anslutning (`Seat.connect`,
  `sim/telegrammen.py`, vyn `telegrams` som ren JSON), under raden "De senaste telegrammen under patrullen:", med dagen
  på det som inte är från i dag i båtens tid (`Spel.annanDag`). Aldrig våra egna rapporter, aldrig ett
  telegram radiomannen ännu inte sagt till om, och inget till den som nyss fått båten. Efter ett avbrott fylls bara det som fattas i (`Logg.gamla`,
  numret och texten). En äldre sida låter vyn vara, en äldre server skickar den inte. Terminalen (`PushGame.telegrams`) visar dem inte.
- **Slutet** i webbklienten (SF1, `web/client/src/vyer/slutet.ts`, dator och mobil): ett mörkt blad över skärmen när slutrapporten har facit. De sista
  sekunderna (bara förluster på djupt vatten; aldrig rök), beskedet, facit; Enter, mellanslag, Esc eller ett tryck går vidare (tangenterna låsta 1,5 s per blad, mellanslag bara med tom orderrad). Lugn skärm
  (`prefers-reduced-motion`): allt står på en gång och inget går av sig själv. Den som var borta får bladet i menyn, från beskedet.
  Under bladet står slutrapporten i loggboken, från sin början (`Logg.visaFran`), med knapparna Ny båt och Till menyn fast nederst (på telefonen i frågans plats). Sist i den är
  patrullen dag för dag (LB2, `vyer/dagarna.ts`, `summary["days"]`): dagen som rubrik (med havet när båten varit i flera), meningarna, de framlyfta rapporterna utan tilltal, stabens uppgifter med sin text, och "Ur dagens
  logg" under ett tryck, vars rader görs först när den öppnas. En äldre server skickar inga dagar: då står "Viktiga händelser" som förut. Den som var borta när
  båten slutade får den efter facit på slutbladet i menyn (LB4, steget `dagarna`): där bläddrar man, så bara knappen, Esc och Enter på bladet stänger; blanksteg och pilar rullar, och Tabb stannar på
  bladet. Först när det stängs är beskedet läst: laddas sidan om dessförinnan kommer det igen. Ett äldre besked slutar med facit.
- **Loggen** (`ReportLog` i `ui/widgets.py`, en `RichLog`): `min_width` 20, så raderna bryts efter panelens
  bredd; `RichLog`s standard 78 klippte loggen i fönster upp till ~100 kolumner (80×24: ord saknades).
  En rapport med färdiga rader (`data["table"]`, `table_header`) får en tabell under raden; den läses upp bara
  med `data["spoken"]` (svepet). Svepet (`stations/sweep.py`, 2026-11-23): periskopet, bryggan, radarn och den
  aktiva sonarn samlar utropen i ett svep; fyra eller fler blir en rad (hur många, närmast, örlogsfartygen) och
  en tabell (kontakt, vad, bäring, avstånd, kurs och fart), färre sägs var för sig som förut. Sonars "hörs igen"
  samlas som de tappade (`sonar.regained.many`).
- **Översikten** (`översikt`, `lägesbild`; `sim/overview.py`, `ui/overview_render.py`,
  2026-11-24): allt kaptenen vet på en skärm; huvudskärmen (i alla fönster sedan 2026-11-25). Vänster spalt (55 %, från
  `TWO_COL_W` 90 kolumner, så att huvudskärmen i 100 kolumner har två): sjökortet kring vårt beräknade läge i den minsta skala som rymmer plottets lösningar
  på de hållna kontakterna (minst 3 nm åt varje håll, `chart_scale`), vattenfallet 10 min och djupprofilen, ritade av
  vyernas egna renderare. Höger spalt: kontakttabellen, lägesraderna med bäringsrepeatern bredvid (gyrot med
  plottets hållna kontakter, numret i slagets färg, flyttad från centralen) och systemtavlans paneler
  (`render_compact_panels`, oroliga först). Smalare: höger spalt och sedan sjökortet.
  `Station.overview_items()` ⇒ `Game.overview()` (`OverviewView`, byggd en gång per läge som de andra):
  plottet ger en `ContactRow` per kontakt med bäring (tappade i 30 min, sjunkna inte): klassningens första led,
  senaste bäringen och dess ålder, operatörens bäringsdrift (▸ höger/medurs, ◂ vänster, °/min, från 0,3; `drift`), och där sjökortet visar lösningen (≥ osäker, hot, handel eller eget) den
  framräknad till nu (bäring, avstånd, kurs, fart) med kvaliteten; plottet räknar inte om lösningen för vyn
  (`test_reading_the_overview_does_not_change_the_game`). Lägesrader (`Line`): vakthavande UPPDRAG (ordern ur
  `Knowledge.order_tasks`, tiden ut och kvar, varning under 30 min; "fienden har oss" fara, "fiende i närheten"
  varning), radion "Samband" under UPPDRAG (öppet nu och till när, varning; annars nästa tillfälle och om hur länge),
  periskopet PERISKOP (gradring, svep/titt/håller, förstoring; förr på centralens golv). Smal kontakttabell (under
  60 tecken, `COMPACT_W`): klassningen kortas först, lösningen kort, kvaliteten och tappad (∅) alltid med, i linje. Nytt system
  syns här genom att ge `Line` ur sin kunskap.
  I klienten (2026-12-20, `web/client/src/vyer/oversikt.ts`) samma paneler och disposition med vyernas egna ritare:
  vänster spalt (47 %) SJÖKORT (`Minikort`: `sjokort.ritaHela` i skalan `kortSkala`, den största av sjökortets som rymmer
  lösningarna på de hållna kontakterna och minst `CHART_MIN_NM` åt sidorna och halvvägs upp och ned), VATTENFALL (en
  `Sonar` med 10 min, `SONAR_WINDOW_S`, rubriken och förklaringen dolda, kontaktraderna upp till halva panelen) och
  DJUP (`Djupremsa`: `ritaProfil` med automatisk tid och djup); höger spalt KONTAKTER (tabellen), lägesraderna och
  systemtavlans paneler (`falla`/`ritaTavla` i den höjd rutan har). Rubrikerna med ryskan
  (`PANEL_RU`) och skalans konstanter exporteras ur `ui/overview_render.py` (`ord.json` `oversikt`). Den stora kompassen
  (bäringsrepeatern) och djupmätaren bredvid loggen finns bara i verkstaden sedan GR1 (nedan). Panelerna ritar om sig när fönstret ändrar storlek
  (`ResizeObserver`). De mörka färgerna är standard för en ny spelare (sparat val gäller, `färger`).
  **Översikten är centralen** (Ö1–Ö5, kaptenens beslut 2026-12-20; bara webbklienten, verkstaden i terminalen är som
  förut): kaptenen står i centralen och ser allt på en skärm. Från 1400 bildpunkter i bredd (`STOR_PX`, klassen `stor`)
  löses spalterna upp i ett rutnät: INSTRUMENTEN överst (`vyer/instrumentband.ts`: mätartavlans elva mätare i liten
  skala med samma ritning och visare med tröghet, `central.ts` `Instrument`, det beordrade som gul markering; skalornas
  tal ritas inte där eftersom de skulle bli mindre än texten, avläsningen under är exakt; julgranen som en remsa,
  periskopet, tornluckan och snabbtelefonen med "talar: <station>" som lampor), VATTENFALL över hela bredden (000–360,
  ungefär en femtedel av höjden, kontakternas namn i en rad ovanför strecken, `Sonar.namnrad`, döda sektorn akterut
  skuggad efter vår kurs, `Sonar.dodaSektorn`, ±30° som `OwnShip.baffle_deg`, en konstant i klienten eftersom den inte
  står i kontraktet), och under det tre spalter: SJÖKORT, KONTAKTER och DJUP till krossdjupet (`heltDjup`, utom över en känd
  botten som är grundare). Ett mindre fönster har två spalter och instrumenten som en rad siffror.
  **Kontakterna får bredden** (GR1, 2026-12-24): mittspalten är 58 av 100 delar och tabellen (kontakten med sonars klassning efter namnet,
  `klassning`; bäring, drift, avstånd, kurs och fart, lösning) har en rad per kontakt. Rubriken säger antalet hållna, de tappade för sig
  och "n till, rulla" när allt inte ryms. `Oversikt.anpassa` mäter raderna och `helarader.fordela` fördelar höjden när allt inte ryms: en rad var,
  tre kontakter, systemens fara, uppdragets fara och varning, tre rader av uppdraget, fem kontakter, resten av uppdraget, systemens varningar, resten av
  kontakterna. Kontakterna, uppdraget och systemen är då var sin `Rullista`: hela rader, också när kaptenen rullat (listan ställer sig vid en rad
  när rullningen vilar), "n till, rulla" i rubriken medan den rullas, och knapparna under en utfälld kontakt följer med när ytan krymper, tills
  kaptenen rullar bort dem. De täta formerna: kontakternas klassning kortas (klassen `tat`; hel när kontakten fälls ut), uppdraget får fara och varning
  överst (`trangt`), och systemens larm blir en enda lista (`platt`) med all fara först, också mellan panelerna, panelens namn på raden och antalet i rubriken. Under kontakterna står UPPDRAG (ordern, tiden, läget och sambandet, med systemtavlans nästa samband
  och mottaget i samma rad i det värsta läget, `sambandet`) och bredvid systemens varningar (`systemtavla.avvikelser`); finns inga tar de ingen
  plats, och uppdragets rubrik säger "alla system normala". I ett fönster lägre än 930 bildpunkter (`STOR_HOJD_PX`)
  står panelerna i två spalter också när det är brett. Fönstrets höjd avgör, aldrig översiktens: den krymper när ett förslag eller havets rad kommer, och
  då får inget byta plats. I de två spalterna är systemtavlan hel som förut när den ryms (avdelningarna som larmar står också där), och från 1400 i bredd
  står klassningen i kontakttabellen (klassen `bred`) så att vattenfallet behåller sin höjd; smalare står den under vattenfallet.
  Den stora kompassen och djuplistan bredvid loggen är borta. Bäringarna till kontakterna står i tabellen
  och i namnraden över vattenfallet (det mindre fönstret: vid strecken), vår kurs i huvudraden och på gyrot. Periskopdjupet, isen och
  ekolodet står i raden under djupprofilen (`djup.ts` `Djuprad`, `djupord`), med prov- och krossdjupet när de ligger under profilens skala.
  Det lilla kortet skriver bara kontaktens namn ("S-3", `kortaEtiketter`); etiketterna hålls inne i bilden och aldrig på varandra
  (`Etikett.inom`; flyttas en långt går en tunn linje till märket). De som gäller nu får plats före gamla bäringar, och ett namn som inte får plats vid
  kanten står längre in längs sin bäringslinje (`Etikett.langs`). Bara på ett mycket litet kort (ett fönster kring 900×700) kan något av sju namn saknas.
  **Rött ljus på datorn** (GR1): de svagaste texterna har höjda färger i blocket `body.rott:not(.telefon)` i `stil.css`, minst 4,5:1 mot
  sin yta (`test/tema.test.ts` räknar); mätarnas ringar, linjerna och vattenfallets spår är som förut, och telefonen också. Canvas ritas i skärmens upplösning (`dom.dpr`, om igen när den byts), kortets och profilens linjer
  är tunnare. **Förstoringen** (Ö5, `vyer/vy.ts` `PANELVYER`, `vyord.ts`): Tab förstorar panelerna i tur och ordning
  (översikten → instrumenten → sjökortet → sonar → ubåten → översikten) och aldrig till en annan vy; den förstorade
  fyller översiktens yta med allt som vyn visar (mätartavlan, sjökortet, sonarvyn, ubåtsvyn, med sina tangenter) under
  rubriken "förstorad · Tab nästa panel · Esc översikten"; Esc tillbaka. Ett klick på en panel förstorar den
  (INSTRUMENTEN, SJÖKORT, VATTENFALL, DJUP och SYSTEM; kontakterna inget), och orden `instrument` (klientens), `sjökort`,
  `sonar` och `ubåt` växlar den. `central`, `centralen` och `centralposten` är översikten. Utsikten (`utsikt`, `brygga`)
  är tornet och `hytt` avdelning 2: kaptenen går dit, och de står inte i Tab-ordningen. Loggens rad när kaptenen tar befälet och handbokens
  rader om vyerna och tangenterna står i `vyord.ts` (terminalens `befal.vyer` och `handbok` gäller verkstaden). Överst
  på skärmen står båtremsan (nedan).
- **Sjökortet**: `Station.chart_items()` ger ritelement (`sim/chart.py`) ur
  kunskapen i beräknade koordinater; `Game.chart()` samlar, `ui/chart_render.py`
  rastrerar (en rad = två kolumner i höjd). Blyertsmärken (`PlotTeam.pencil`, ur `SoundHeard`, och ur `EventSighted` när bryggan eller periskopet
  såg plasket eller pelaren: då där det syntes, bäring och bedömt avstånd från vårt beräknade läge):
  ping `P`/`PP` (snabb), boj `B`/`BP`, plask `✕`, detonation `✱`, övning `○`, brytljud `↓`; en sjunken
  kontakt `×` där plottets lösning trodde att den var när den sjönk (`PlotTeam._sunk_at`, ritas `FORGET_S`); på kontaktens
  lösning om den är ≥ osäker, annars ett streck 0,6 nm längs bäringen från vårt beräknade läge. Samma
  märke och källa (beteckning eller 15°-sektor) högst var `PENCIL_GAP_S` (ping 5 min); skarpt första
  minuten, blekt efter 10, borta efter 30; klockslag bara på de 5 nyaste. Egna handlingar (`OwnSoundMade`,
  `OwnActionLogged` från radion och periskopet, inte kikaren) där vi trodde att vi var: `!` aktiv ping,
  `≋` skenmål, `▲` nödblåsning, `R` rapport, `⊙` periskop (högst var 5:e min). Egna torpeder
  (`TorpedoRoom.chart_items`): från avfyrningspunkten (beräknad) längs inställd kurs så långt de hunnit,
  `+` varje minut, huvud `•`/`✱` detonation (träff eller i förtid, `torp.run.early`)/`?`, kvar 30 min (`finished`); girad målsökare också med hörd bäring.
  Besticket får `◦` var 10:e min på klockan (`dr_ticks`), klockslag varje halvtimme. Kontakter: `»` först
  hörd (bäringen, en gång per beteckning) och `∅` tappad (lösningen ≥ osäker, annars senaste bäringen;
  inte isljud/civila), alltid med beteckningen. En tappad kontakt som återfinns har ingen lösning förrän
  plottet räknat om (högst 30 s): den gamla kastas (`Knowledge.on_detection`). Etiketter: högre lager vinner där de krockar, inom ett
  lager den som kom först (stationerna lägger det nyaste först); den som förlorar flyttas en rad upp
  eller ned (`LABEL_SHIFTS`) och försvinner bara om det är fullt där också (blyertsmärkets symbol, t.ex.
  `»`, är en del av etiketten). Teckenförklaringen har en tredje rad. Linjer (spår, djupkurvor, kust, farled streckad, bäringar,
  vektorer, osäkerhetsringar streckade) ritas i braille i prickskiktet `ui/canvas.DotLayer` (prickkoordinater
  2 per kolumn, 4 per rad); märken, etiketter, rutnät och gräns är hela tecken; högst lager vinner per ruta.
  Solfjädern (`PlotTeam._fan_items`, stil `fan`): för det markerade målet (det kaptenen senast frågat om
  med `S-1`, `plot S-1` eller `läge S-1`, `PlotTeam.marked`) plottets bäringar på nuvarande ben (sedan `tma_from_t`, men högst kunskapens timme före den senaste,
  `OBS_KEEP_S`, `PlotTeam._recent_leg`),
  högst `FAN_LINES` (10), dragna från `own_x`/`own_y` där vi trodde att vi var; med en lösning ≥ osäker så
  långa som 1,4 × avståndet då. Nästan parallella linjer visar varför avståndet är osäkert. Nytt system ritar sig självt.
  I klienten (M4.1–4.3) ritas samma element som SVG (`web/client/src/vyer/sjokort.ts`, `kortritning.ts`):
  linjer i stället för braille, land som en yta, ringarna dolda när de ryms i märket (7 bildpunkter), etiketterna efter
  samma regler (upp och ned en och två rader, aldrig över ett märke) och pilar vid kanten för kontakter och huvudstabens
  punkter. Zoom i 13 steg (8–750 bildpunkter per sjömil), pilarna flyttar, mellanslag följer båten. Stilen är en klass
  och färgen ett namn i `stil.css` (dagkort, nattkort, rött ljus); teckenförklaringen exporteras ur `ui/chart.py LEGEND`.
  I webbklienten på datorn är teckenförklaringen dold (GR1, 2026-12-24): `?` (tom orderrad) eller ett klick på raden under kortet visar och
  döljer den, och valet sparas i webbläsaren (`TECKEN_NYCKEL`, `k114.teckenforklaring`); telefonen har sin knapp Tecken. Ett vrak som
  navigatören har som punkt ("vraket ±0,1 nm") har bara det namnet: kortets eget "vrak" på samma ställe stryks (`ettVrakEttNamn`).
  Sedan 2026-11-25 också kortets vrak (Ш, "vrak") och blyertsmärkena h (reparation) och X (kollision).
  Kortets färger för sig (2026-12-20): `sjökort ljust`, `sjökort mörkt` och `sjökort färger` (växla) på orderraden,
  `*` i sjökortsvyn (tom orderrad), sparat i `localStorage` (`k114.sjokort`). Utan val följer kortet spelets färger;
  växlingen ger det andra än kortet visar, och är det spelets färger följer kortet spelet igen. Det gäller
  sjökortsvyn och översiktens kort (klassen `kortfarg`, `body[data-kort]` i `stil.css` med samma värden som spelets
  dag- och nattkort; rött ljus ligger ovanpå). Kontakterna och kvaliteten på kortet har egna namn (`--k-hot`, `--k-q1…3`).
- **Sonarvyn** (`sonar`, `vattenfall`; `sim/sonar_view.py`, `ui/sonar_render.py`, `ui/sonar.py`): vattenfallet,
  bäring vågrätt (sann, eller relativt fören ur navigatörens kurslogg) och tid lodrätt, nyast överst, 10/30/60 min.
  `Station.sonar_items()` ⇒ `Game.sonar()` (`SonarView`), bara kunskap: sonarrummet ger bäringsspår ur
  `ContactTrack.observations` (källorna sonar/ping/aktiv; prickarna bredare efter `se`), hörda transienter med
  bäring (`HeardMark`; pingar bara där inget annat står; etiketterna med en ledig ruta före och efter), tappade (`∅`), egna ljud i marginalen och en rad per
  kontakt (bäring, operatörens bäringsdrift över 3 min, lösningens kvalitet, klassning); torpederna sonar hör
  (`TorpedoTrace`): fientliga ur sonarrummets bäringar (`torped 1`, starkast färg, över alla spår), våra egna ur
  torpedrummet med tubens nummer (`tub 2`, dämpade), etiketten dämpad när sonar tappat dem; plottet lösningens
  förutsagda bäringar för benet (streckade i kvalitetens färg, på från början, ↑ döljer dem; neutrala kontakter, alltså handelsfartyg, isljud och drivstationen (`NEUTRAL_KINDS`), tonas ned: spår, lösning och kontaktrad dämpade, spåren under hotens där de korsar och hotens etiketter först, men inget döljs) och sina märkta girar (`‹gir`, högst
  var 5:e min); navigatören kursloggen (var 10:e s) och våra girar ≥ 15° (`↻`/`↺` och en svag linje). Vyn räknar
  inget själv och ger inga verktyg (designprincip 1). Tab-ordningen: sjökort → sonar → ubåten.
  I klienten (M4.4–4.5, `web/client/src/vyer/sonar.ts`, `sonarritning.ts`) ritas samma `SonarView` i full
  upplösning: prickar och linjer på en canvas ur en ritlista (rena funktioner, provade utan canvas), ljusstyrka och
  bredd efter `se`, en sträcka över bildkanten delad i två; skalorna, klockslagen, marginalens girar och ljud och
  etiketterna (kortets regler, `placera`) som SVG ovanpå. Samma tangenter som terminalen, bara med tom orderrad;
  färgerna är namn (`--s-…`, grön fosfor, rött ljus) som läses vid varje ritning. Teckenförklaringen, stegen och
  `drift_words` (med provvärden) exporteras ur `ui/sonar.py`, `ui/sonar_render.py` och `sim/sonar_view.py`.
  **Bruset** (SB1, 2026-12-27; bara klienten): bakom spåren ligger havets eller isens brus och vårt eget. Sonarrummet loggar två heltal i dB var 5:e s när något
  ändrats, en timme bakåt (`SonarStation.noise_log`, `Station.sonar_noise`, `SonarView.noise`): `World.background_at_own` och `OwnShip.self_noise`, de två tal som
  tröskeln redan räknar med. **Aldrig något om fartygen**, inte heller handelsfartyg som dränker en bäring (`masking_noise`): de kan vara ohörda.
  `tests/test_sonarbrus.py` kräver samma logg med fartygen som de är, borta och tätt inpå. Fältet står utan `repr`, så fingeravtrycket ser det inte. På tråden går det i ett
  eget fält (`SonarItems`, `noise`: bort, kapa, nya), inte som en ny klass: den skulle stoppa sidor som redan är öppna. Klienten (`vyer/brus.ts`) gör kornen av loggen, kursen och
  tiden, aldrig av kontakterna: 3 × 2 bildpunkter, fasta vid sin tid, medelstyrka 0,04–0,20 mellan 52 och 90 dB. Rastret sparas tills en ny rad börjar. I döda sektorn är bruset
  svagare än runt om (`DOD_DEL`), så att skuggan läses som en slöja och inte som ett ljud. Ovanpå bruset har spåren, tecknen, rutnätet och girstrecken en kant i skärmens färg
  (`malaKant`: bara rektanglar på hela bildpunkter, för linjer och konturer kostade lika mycket som resten av vattenfallet), de svagaste och de tappade spåren, pingarna och
  plottets lösning är starkare (`MED_BRUS`) och rutnätet följer det högsta bruset i fönstret. `test/brus.test.ts` går genom hela ritlistan i alla tre färgerna, i lugn fart och i
  13 kn, mot brusets medelstyrka: minst samma kontrast som utan brus, eller minst 3:1. Det som redan ritas med full styrka (starka spår, ∅, plask, detonationer) har alltså lägre
  kontrast än utan brus, men aldrig under 3:1; pingarna, som är små och täta, har alltid minst samma. Mot de ljusaste kornen är kontrasten lägre, och det provas inte. Utan logg (en äldre server) ritas vattenfallet som förut, och före loggens början (en äldre sparfil) är det svart. En skadad sonar syns inte i bruset.
- **Takten i huvudraden** (klienten, M5.4): i ett rum eller område med flera båtar står havets takt (den lägsta önskan,
  på servern högst 10× med mer än en båt i havet) och kaptenens egen önskan efter pilen när de skiljer sig
  (`TAKT 10× ▸ 60×`). Platsraden visar båtarna och vem som för dem; i ett område inte de lediga.
  "Kaptenen borta, vi väntar" står bara medan havet väntar in den som nyss försvann (`GRACE_S`); sedan står det starpom, och genast om han var i hytten. På telefonen, som inte har
  platsraden, står samma ord i rutan över flikarna så länge (`Mobilskarm.visaVantan`, UT11).
- **Huvudraden och sjögången:** kontakterna hot först i sitt slags färg (`StatusSnapshot.contact_kinds`,
  `track_kind`), hot blinkar när vi är jagade, resten `+n`; sonarpanelen räknar (`contacts_text`).
  Sjögången `Environment.sea_state` (Beaufort; Kuba 3, konvoj 5, sundet och övningen 2, Arktis 1) syns
  i bilden (`PeriscopePicture.sea_state`: vågornas täthet och längd, skum från 5, bryggans horisont
  gungar från 5) och när bryggan bemannas (`bridge.manned`); verkan på brus, sikt, radar och
  periskopdjupet står i `docs/system/hav.md` (Sjögången).
  Periskopet visar utkikens bedömda avstånd på remsan och under vattenlinjen (`range_tag`), ingen skala.
  I ytläge (`StatusSnapshot.surfaced`) står YTLÄGE i stället för PERISKOPDJUP och ingen KAVITERAR (2026-11-26).
- **Ubåten** (`ubåt`, även `profil`/`system`; `ui/boat.py`, `ui/boat_render.py`; genomskärningen med vattnet i
  varje avdelning efter hur full den är, `Compartment.water`, och gula skott när de är stängda, `Flooding.closed`,
  2026-11-25; panelen MASKIN visar läckorna per avdelning, länspumparna, skotten och provdjupet, SKADOR vad som
  lagas, tyst, "mer går inte till sjöss" och "under vatten"; förklaringen bryts mellan posterna efter bredden,
  `pack_legend`, 2026-11-25): djupprofilen och
  systemtavlan i en vy. Genomskärningen överst (från `HULL_MIN_H` rader, annars avdelningarna som lampor
  på andra rubrikraden), profilen till vänster (60 %) och panelerna till höger; under `SIDE_MIN_W` (110)
  profilen över panelerna (högst halva höjden). Panelerna kompakta (`render_compact_panels`): fara och
  varning först och fullt, lugna paneler fälls efter `FOLD_ORDER` (torpedrören sist) till en gemensam rad
  sist, och räcker inte det visar de oroliga bara sina larm. Ryms panelerna inte i en spalt och det
  finns plats för två på minst `PANEL_COL_MIN_W` (48) tecken får profilen 45 % och panelerna två spalter,
  delade vid en panelrubrik. Tidsskalan är automatisk (`auto_time_zoom`): minsta skalan vars fönster rymmer
  hela historiken, så att spåret fyller profilen även i början; ←/→ väljer själv, mellanslag tillbaka.
  I klienten (M4.6–4.7, `web/client/src/vyer/ubat.ts`, `profilritning.ts`, `skrovritning.ts`,
  `systemtavla.ts`) är vyn varvets ritning: genomskärningen och profilen som SVG (linjer i stället för braille, en
  kolumn 6 bildpunkter och terminalens 10/30/60/120 s), tavlan som HTML med märket och ordet bredvid färgen och
  CSS-spalter. Samma val som terminalen: `auto_time_zoom`, `auto_depth_zoom` och fällningen portade och provade mot
  Python (fixturen `ubat-jagad.json`); genomskärningen bara när profilen och tavlan ändå får 220 bildpunkter (`KROPP_MIN_PX`), smalare
  än 800 bildpunkter profilen över tavlan. Skylten, skalorna, stegen, ljudens företräde, förklaringen och tavlans
  ord exporteras ur `ui/` (`ord.json ubat`); profilen går som tillägg över nätet (`ProfileItems`).
- **Djupprofilen**: `Station.profile_items()` ger element (`sim/profile.py`):
  fasta djup (`Level`), navigatörens djuplogg (var 10:e s), ekolodets bottenlodningar
  (bara efter `ekolod`), isekolodets lodningar och sonarrummets hörda ljud (alla de senaste 3 h, `PROFILE_KEEP_S`;
  sonar behåller ett ljud per sekund, det som vinner kolumnen: högst `EVENT_PRIO` i `sim/profile.py`, det senare vid
  lika, så att bilden blir densamma i terminalen och webben med ~14 % färre pingar). `Game.profile()`
  samlar, `ui/profile_render.py` ritar sidovyn (tid vågrätt, botten i eget band under
  bruten axel; vårt djup, kortets botten och tunna nivåer i braille vid exakt djup) och djupmätaren bredvid loggen. Tab växlar (hytten, när starpom har befälet) → central → sjökort → sonar →
  ubåten → utsikten → översikten. Utsikten (`ui/lookout.py`, `LookoutScreen`, 2026-11-25; förut två vyer) visar
  bryggans panorama när bryggan är bemannad (eller luckan på väg) och periskopet nere, annars periskopbilden;
  vyns tangenter (`EMPTY_KEYS`, en egenskap) följer det som visas. Vyerna, orden som öppnar dem och Tab-ordningen står i registret `ui/views.py`
  (`REGISTRY`, `ViewDef`, `tab_order`); `SubApp` slår bara upp där.
- **Centralen** (`central`, Tab först i stort fönster; `ui/central.py` `CentralScreen`, `ui/central_render.py` scenen,
  `ui/central_instruments.py` instrumenten): bild av центральный пост på hela skärmen (2026-11-24; förut huvudvyn och
  en liten bild bredvid loggen). Bara egna instrument (`StatusSnapshot`) och vem som talar, aldrig kunskapen om andra
  fartyg (bäringsrepeatern och periskopets gradring står i översikten; `test_no_contacts_in_the_central`). Inga
  besättningsfigurer (avslaget): den som talar syns på snabbtelefonens panel under vänstra pulpeten (`PHONE`, en
  lampa med namn per station i rollens färg i 3 s). Två storlekar: från 100 × 22 (`BIG`, `Geometry.slots`)
  är väggarna instrument i braille (`ui/canvas.py`: `Braille` 2 × 4 prickar per ruta, stil efter prioritet;
  `ui/instruments.py`: `Dial`, `draw_dial`; `central_instruments.draw_instruments`): gyro, sidroder (±35°),
  telegraf (handtag = beordrad fart, gul visare = maskinens svar, läget B längst till vänster = back),
  djup 0–500 m med prov- och krosszon, fart 0–30 kn med kavitationszonen (6 + djup/25), klocka, djuproder
  med libell; på en hög vägg (≥ `TALL_ROWS` 22 rader, `Geometry.strip_rows`, ~30 % av höjden) en rad mindre
  instrument under: LUTNING (дифферент ±10°, `pitch`), TRIM (rodrens last, lätt–tung, `plane_load`), BATTERI
  (0–100 %, rött under 20, "urladdning" utan reaktor) och LÄNS (vatten i båten 0–60 t, `flooding`); där står också
  klockan, så att fartmätaren får hela rutan (låg vägg: fart och klocka sida vid sida). Mätarnas etiketter som
  skulle krocka med en tidigare ritas inte (`draw_dial`). Avläsningen är
  exakt; visarna följer med tröghet (`Needles`, τ 0,5 s, kursen den korta vägen) och ritas tio gånger i sekunden
  (`CENTRAL_EVERY_S`). Mellanstorleken (helskärm i ett 80 × 24-fönster, bilden minst `READOUT_MIN_H` 16 rader men mindre än `BIG`,
  2026-11-25) har instrumentens namn och avläsning som rader på väggarna (`draw_readouts`, `READOUT_WALLS`: gyro,
  sidroder, telegraf, lutning, trim; djup, fart, djuproder, batteri, läns, klocka). Den lilla bilden (bredvid loggen) är bara rummet: rör med ventilrattar, tre lampor för
  snabbtelefonen, telegrafens och julgranens lampor. Ren funktion `render_central(status, speaking, t, width, height,
  shown)`, vem som rapporterat senaste 3 s ur `SubApp._spoke`. Rodren härleds ur beordrat mot verkligt
  (`rudder_angle`, `plane_angle`), periskopet hissas med `periscope_up_s` och okularet vrids efter bäringen relativt
  fören (`eyepiece`: handtagen rakt förut, pil åt sidorna, linserna akterut), stegen och luckan (himlen syns),
  maskintelegrafen (`telegraph_lamp`),
  julgranen (`openings`: lucka, periskop, radar, antenn, ventil rött när öppna, blåsning gult; liten bild
  lampor i rad, stor bild en tavla med namn under högra pulpeten), rött ljus på natten eller jagade (`night`, `hunted`), larmlampor,
  rök och vatten.
  I klienten (M4.8–4.9, `web/client/src/vyer/central.ts`, `instrument.ts`) är centralen en mätartavla med
  mässingsskylt: mätarna i SVG (matta urtavlor, zonerna som bågar, visarna som grupper som vrids varje bildruta med
  samma tröghet), periskopschaktet med luckan och okularets pil i mitten, snabbtelefonen och julgranen i HTML med ordet
  bredvid lampan (öppen, blåser). `matarna()` är `build_dials` i TypeScript med stilarna som klasser, provad mätare för
  mätare mot Python i en riktig nattlig jakt ur kuba-kort (fixturen `central-kuba.json`); gränserna, stegen, julgranen,
  telefonen och skyltarna exporteras (`ord.json central`). Rapporterna når vyn genom kroken `Vy.rapport`, också när den
  är stängd; skärmen håller rollernas senaste rapport (som `app._spoke`) och ger dem till vyn när den skapas, så att
  telefonen lyser också när centralen öppnas första gången strax efter en rapport. Zonerna har en egen färg också i
  rött ljus (terminalen behåller där sin gula). Under 760 × 430 bildpunkter (vyns yta, `STOR_PX`: urtavlorna blir minst ~150) står avläsningarna som rader (`READOUT_WALLS`), aldrig mindre text. Inga
  egna tangenter.
  **Orderna med ett klick** (2026-12-22, bara webbklienten; `vyer/instrumentorder.ts`, `knappar.ts`): överst i mätartavlan
  står de fyra mätare som tar order (gyrot, djup, fart, telegrafen; `TAR_ORDER`) med periskopet i mitten, under dem
  knapparna i fyra grupper, och sedan de sju andra mätarna. Samma fyra tar order i översiktens band; det lilla fönstrets
  siffror gör det inte. `malVid` gör vinkeln till ordern: kursen i steg om 5°, djupet i steg om 10 m till provdjupet (sänkt av
  skrovets skador; 0 är `ytläge`), farten i hela knop inom framdrivningen med skador och läckor (`StatusSnapshot.max_speed`, avrundat nedåt; 0 är `stopp`), telegrafen sina lägen med
  farterna 5, 10 och 20 knop (`TELEGRAF_FART`; talen i `ord.json` är gränserna där visaren byter läge). Där kaptenen pekar står en streckad visare och ordern i avläsningens
  ställe. Ett klick bredvid urtavlan förstorar panelen som förut; på navet och i skalans gap gör det ingenting. Pekningen
  glöms när vyn byts (`Vy.lamna`). Knapparna (`GRUPPER`): Periskopdjup, Under skiktet,
  Smygmotor/Turbin efter läget, Ligg still, Periskop, Fix, Läget, Sänd rapport; gult när ordern gäller. I översikten
  står de på rubrikens rad INSTRUMENTEN och tar ingen höjd, från 900 bildpunkter i bredd (`KNAPPAR_PX`); smalare finns de i
  den stora vyn. Där viker de för avläsningarnas rader och göms om allt inte ryms (`Central.plats`, ungefär under 550 bildpunkters fönsterhöjd). En knapp som inte går att använda är nedtonad (`aria-disabled`, så att den går att fokusera) och säger
  varför i ett kort (skärmläsaren: varje knapps `aria-description`). Skälen kommer bara ur `StatusSnapshot` och gränserna i `ord.json` (`central.order`, exporterade ur
  `sim/`); resten svarar besättningen på. Klicket går genom `Klickorder` till `Orderrad.sand`, samma väg som en skriven
  order: loggen, historiken, frågorna. Orderraden behåller fokus och text (`mousedown` hindras). Två klick inom 1 s på samma
  ställe (knappen, eller inom 3 bildpunkter på mätaren, `SAMMA_STALLE_PX`) är ett (`DUBBELKLICK_S`), och samma order igen inom 3 s räknas inte (`SAMMA_ORDER_S`), så att ett
  dubbelklick aldrig bekräftar en fråga. Inga klick ger order efter slutet, under överfarten, innan befälet eller när
  kaptenen inte är i centralen (`Spelskarm.klickhinder`). Eld, kärnladdning och nödblåsning blir aldrig knappar.
  **Tryckspärren** (`tryck.ts`, `Tryckvakt`, 2026-12-23, en för hela skärmen): en orderknapp som kommit fram, flyttat, blottats eller bytt
  order de senaste 0,5 s ger ingen order, inte heller ett tryck där en annan knapp nyss stod, eller andra klicket i ett dubbelklick. Flyttade
  kaptenens eget tryck det (en flik) spärras bara 64 px kring trycket (`NARA_PX`); knapparna under en kontaktrad som trycket fällde ut
  är spärrade var på dem han än trycker. Ett kort (2,5 s) säger att trycket inte räknades och ber honom se efter vad som står där nu;
  det täcker aldrig frågerutan eller en orderknapp (`kortplats`, flyttas om de kommer medan det står, göms om inget ställe finns).
  Knappen jämförs på det den gör (`data-order`, `data-nyckel`), inte på siffrorna den visar, och en rad med `data-nyckel` räknas inte
  som flyttad när trycket ligger där samma rad stod nyss. En knapp som stått still går direkt. På telefonen gäller den alla knappar utom flikarna.
  **Knapparna på kontakterna** (KN2, 2026-12-23; `vyer/kontaktknappar.ts`, `Oversikt.fall`): ett klick på en kontakts rad fäller ut en
  rad under den med Lösning (`S-3`), Periskop (`periskop S-3`), Följ (`följ S-3`) och Skjutläge (`anfall S-3`; navigatören tar
  båten dit, inget skjuts). Samma rad igen, ett klick någon annanstans eller en annan vy fäller ihop; högst en är utfälld, och
  klicket förstorar aldrig panelen. Kontakternas rader är samma element från läge till läge (`kontaktrader`), så att knapparna
  följer sin kontakt när listan sorteras om, behåller fokus och försvinner med kontakten. Listan rullar fram till dem.
  Skälen: periskopets gränser som i instrumenten, Följ kräver att kontakten hålls, och Skjutläge är nedtonad bara när det är
  säkert: ingen lösning och ingen annan kontakt i plottet. Med flera kan den höra till en konvoj, som navigatören anfaller på
  baskursen utan egen lösning, och det vet inte klienten: då svarar han själv.
  **Knapparna i avdelningarna** (KN3, 2026-12-23; `vyer/rumsknappar.ts`, `Avdelningar`): i den tomma ytan under rummets rader står
  det kaptenen kan göra där han är. Torpedrummet: Ladda för varje tom tub (`ladda tub 7 SET-53`) och Skenmål; radiohytten:
  Sänd rapport, Avlyssna, Radio Moskva, och Kennedys tal när bandet finns ombord; maskinrummet: Smygmotor/Turbin, Länsa, Reparera. Hytten har skrivbordets knappar (Avdelningarna, nedan). Typen i tuben är minörens eget val (`minorensVal`: en 53-62T när ingen
  tub har en, annars det mesta av SET-53 och 53-61, aldrig kärnladdningen), räknad ur systemtavlans förråd och prövad mot
  `TorpedoRoom._reload_offer` med fixturen `omladdning.json` (`web/fixturer.py` `RELOADS`). Knapparna gäller också när starpom har
  befälet, som de skrivna orderna, men aldrig efter slutet eller under en överfart. De delar minnet av de senaste klicken med
  instrumenten (`Klickorder.med`). Skälen: periskop- och antenndjupet, radion under 30 %, torr båt, inget att laga, inga skenmål
  eller torpeder kvar.
  **Signalerna och svaret till staben** (KM2 och KM3, 2026-12-24; `vyer/signalknappar.ts`, bara i världen): i radiohytten står Ja och Nej
  till uppdraget, och till omplaceringen, medan den frågan väntar (översiktens rad "Staben frågar"; också på skrivbordet), sedan våra båtar i samma hav
  (världskartans, alltså det staben sagt) att välja mellan, och för den valda de åtta signalerna. På en kontakt som är en sovjetisk ubåt i
  ytläge, eller på okända lanternor som utkiken ser i mörker, står Anropa, och signalerna när lampan gett namnet, bara medan vi själva har bemannad brygga. Samma knappar på telefonen.
  Ordern `under skiktet` (`sim/stations/sonar_room.py`, `BelowLayer`): sonar väljer djupet ur skiktet, bottnen och skrovet
  (`_layer_order`, samma djup som sonars eget förslag, `_below_layer`) och `resolve` gör den till en vanlig djuporder, så att navigatören svarar och frågar som för `djup 120` (nekar han, som under nödblåsningen, är sonar tyst). Utan skikt, med
  för grund botten eller när vi redan ligger under svarar sonar i stället.
- **Båtremsan** (R1, 2026-12-22; `web/client/src/vyer/batremsa.ts`, `nav.batremsa`): båten i genomskärning överst i alla
  vyer, förut till vänster, i instrumentens linjespråk: 1 torpedrummet, 2 kaptenens hytt, 3 centralen, 4 radiohytten,
  5 maskinrummet och tornet. En pil under rummet där kaptenen är. Sken där något händer (`RoomsView.glows`): gult i
  torpedrummet vid laddning, rött där det läcker (läckan går före), en punkt i radiohytten medan ett telegram tas emot
  och 2 min efter. Ett klick går dit. I ett litet fönster (under 760 px brett eller 640 högt) en rad förkortningar.
  Namnen, numren och orderna står i `sim/rooms.py` `NAMES` och når klienten genom `ord.json` `avdelningar`. Dold mot en
  server som saknar rummen; stilla under en överfart och efter slutet.
- **Avdelningarna** (R1; förut Hytten i webbklienten, 5.3; `web/client/src/vyer/avdelningar.ts`, alias `hytt`): rummet
  kaptenen är i, som text. Inga bilder av rummen, inga figurer, inga instrument. Överst mässingsskylten, sedan rummets rader
  (`RoomsView.lines`, tonen dim/warn/alarm), en kursiv rad med det man märker och hör (`senses`: lutning över 8°, knak,
  turbinen eller smygmotorn, mörkret, sjön, tystnaden, starka pingar, sjunkbomber, propellrar, eget skott; aldrig bäringar
  eller siffror), vem som har befälet, och telefonen: vakthavandes kallelse (`call`) eller starpoms samtal. Hytten
  (`cabin`) är avdelning 2: almanackan (`StatusSnapshot.date`, "2 november"), repeatrarna och dörren som rader, ERT BESLUT som en
  lapp, Enter svarar när det ringer, och *skrivbordet* (H3, `vyer/skrivbord.ts`, `.skrivbord`): ordern, direktiven, tiden, lapparna och knapparna, som är de
  skrivna orderna. Telegrammen, loggboken, sjökortet och världskartan slås upp utan att kaptenen lämnar hytten; `Esc` går tillbaka till bordet. Under en överfart
  lappen om resan. Kärnan är `Station.room_items(at)` → `Game.rooms()` (`sim/rooms.py`; se `docs/system/besattning.md`).
  Tornets rader (R5) står överst i utsikten, ovanför okularet eller panoramat (`.tornet`, `visaTornet` i `vyer/utsikt.ts`).
  Tipset om pilarna vid orderraden står bara där de är båtens (`Orderrad.pilarna`, `Spelskarm.harPilar`).
  **Vyn följer platsen** (`Spelskarm.platsbyte`): ett rum öppnar avdelningarna, tornet utsikten, centralen översikten;
  byts bara när platsen byts, så en vy kaptenen själv öppnat står kvar. **Pilarna** (`Spelskarm.pil`) med tom orderrad, i
  den oförstorade översikten och i avdelningarna: ← → en avdelning förut eller akterut, ↑ tornet, ↓ och Esc centralen; de
  är order (`gå …`) utan rad i loggen, och en nedhållen pil är ett steg. Orderradens historik är därför ↑ ↓ bara när raden
  har text (ett mellanslag räcker), inte ctrl+↑ ↓, som är Mission Control på Mac. Förstorade paneler och utsikten har
  sina egna pilar. En panel (ordet eller Tab) ur ett rum går till centralen, där instrumenten finns; har starpom befälet
  säger en rad i stället hur man tar över. Tester: `web/client/test/batremsa.test.ts`, `avdelningar.test.ts`, e2e
  `ensam.spec.ts`. `RoomsView.cues` är rummets läge för ljudet (`docs/system/granssnitt.md`, Rumsljuden).
- **Systemtavlan**: `Station.system_items()` ger element (`sim/systems.py`):
  `Gauge` (panel, etikett, text, tillstånd ok/info/av/varning/fara, ev. stapel), `Compartment`
  (nio avdelningar, maskin), `TubeRack` (torpedrum), `Flooding`. Ur egna instrument
  (`own.sys`), aldrig om fienden. `Game.systems()` samlar, `ui/systems_render.py` ritar
  genomskärningen (skrov, torn, skott och vatten i braille, `HULL_ROWS` rader; avdelningarna som text) och panelerna (okända paneler hamnar sist, så nytt system ritar sig självt).
  Ryska skyltar (`ui/placards.py`): panelerna efter stridsavdelning (`PANEL_RU`: БЧ-5, БЧ-1 …, utelämnas när
  de inte får plats), vyernas rubriker (`view_title`, `VIEW_RU`: svenskan först) och mässingsskylten
  ЦЕНТРАЛЬНЫЙ ПОСТ i centralens tak när det finns plats före stegen. Ny panel eller vy: lägg till där.
  Sjögången på tavlan: TRIM "Sjön suger" (trimmaren, se `docs/system/besattning.md`).
  Kärnvapenrådet på tavlan: VAPEN "Kärnladdning" (säkrad / rådet samlas / nycklar 3/3, skarp N min), bara när
  T-5 finns ombord (`stations/council.py`, se `docs/system/besattning.md`). Sonaren säger om sjunkbomberna
  "troligen signalsjunkbomber, eller skarpa långt bort" när den inte kan avgöra (kvaliteten i loggen).
- **Mobilvyn** (MV1, 2026-12-23; `web/client/src/mobil/`, bara webbklienten på en telefon): `Mobilskarm` ärver `Spelskarm` (loggen,
  orderraden, rösten, larmen, fjärrskrivaren, resan) men lägger ut allt i sex flikar: Läget (loggen, lägesraden och
  orderfältet), Centralen (`centralen.ts`, stationerna, MV2), Styr (`styr.ts`), Karta (`karta.ts`, samma `Sjokort` med drag och nyp), Kontakter (`kontakter.ts`, med
  KN2:s knappar) och Hytten (`hytt.ts`: lämna och ta befälet, svara, och skrivbordet). I alla flikar: kurs, fart, djup och befäl överst (`topp`), loggens
  senaste rad och besättningens fråga med Ja och Nej (`fraga.ts`).
  - *Tryck på det som flyttat sig* (`tryck.ts`, `Tryckvakt`, också på datorn): se Knapparna på kontakterna.
  - *Kontaktraden* har fast höjd: namnet, en rad klassning (kvaliteten först; en lång kortas och står hel när raden är utfälld) och två
    rader mått, så att siffrorna inte flyttar raderna i hög takt.
  - *Draget* (`Instrument` med `dragen`): gyrot och djupmätaren visar ordern medan fingret drar, och den går först med Ge order. Bara en väntar; en annan
    flik släpper den. En nedtonad knapp säger varför under 4 s när den trycks.
  - *Trångt*: med tangentbordet uppe och liggande ryms Ja och Nej alltid; frågan står före den dragna ordern och en lång text rullar.
  - *Ytan* (`yta.ts`): höjden följer `visualViewport`, så att tangentbordet aldrig täcker orderfältet; flikarna viker undan medan kaptenen
    skriver. Liggande står frågan och senaste raden i en egen spalt till höger.
  - *Vyerna under Centralen* (`UNDER`, MV2) har ingen egen flik; fliken går tillbaka till stationerna. Knapparna står överst
    (liggande: till vänster), så att en fråga aldrig flyttar dem, och liggande tar bilden hela bredden när ingen frågar.
  - *Utsikten* (`utsikt.ts`, ärver `Utsikt`): draget sätter `malVrid` efter bildens synfält, och bilden följer fingret (`sikte`) tills
    besättningen svarat, högst 3 s. Vridningen är kaptenens hand (ingen Ge order), ihopslagen till 4/s. Med masten nere byter draget föremål.
  - *Sonarn* (`sonar.ts`, ärver `Sonar`): bäringen är vyns egen. Den som hörs där är kontaktraden inom 6°, en hållen före en tappad.
    Kontaktens knappar har fast plats, så att vattenfallet inte flyttar sig.
  - *Centralen* (MV3) är vägen till alla vyer: utsikten, Styr, sonarn, kartan, ubåten, avdelningarna, telegrammen och i världen världskartan.
    Datorns vyord fungerar som skrivna order (`VYFLIK`): `hytt` öppnar fliken Hytten, `telegram` visar Läget med bara telegrammen
    och en knapp till hela loggen, `logg` hela loggen. Loggboken har ingen egen vy här, för Läget är redan loggen över hela ytan.
  - *Avdelningarna* (`rummen.ts`, ärver `Avdelningar`): en knapp per rum är den skrivna ordern (`gå maskinrummet`). Går kaptenen mellan rummen
    står vyn kvar; tillbaka i centralen öppnas Centralen.
  - *Ubåten* (`ubat.ts`, ärver `Ubat`): djupprofilen eller hela systemtavlan, en i taget, och knappar för djupskalan och tiden.
  - *Världskartan* (`varlden.ts`): den smala kartan också liggande (datorns text blir för liten), öppen också under en överfart.
  - Stilen står sist i `stil.css` under `.mobilspel`.
- **Utsikten** (`utsikt`, `brygga`, `periskopbild`; `ui/lookout.py`, bryggan och periskopet i `docs/system/utkik.md`).
  I klienten (M4.10–4.13, `web/client/src/vyer/utsikt.ts`, `utsiktritning.ts`, `siluett.ts`, `utkik.ts`) är
  utsikten SVG: okularet (periskopet låg 32°/hög 8°, kikaren 7°) som en rund lins med sikte, gradering och
  stadimeterns streck, bryggans 120°-panorama med fördäcket eller kölvattnet, räcket och bäringsskalan, och 360°-remsan
  under. Fartygen är ytor (konturer ur Blender, `siluetter.json`, med måtten ur `PROFILES`: se `utkik.md`; bortskurna av horisonten och
  vågtopparna med en klippyta), på natten bara lanternorna där de sitter; himlen efter ljusfasen med skymningens sken,
  solen, månen med fasen, stjärnorna och molnen efter `PeriscopePicture.cloud`; sjön med kammar fasta i världen, vita
  gäss från 5, glittret, horisonten som gungar på bryggan och vågtoppen som sköljer över periskopet; dis vid horisonten
  efter sikten, dimma och regn efter `weather`. Osäkerheten syns: oskärpa efter avståndets och vinkelns kvalitet och
  avståndet mot sikten, dis (opacitet) mot siktens gräns, bleka föremål från ett tidigare svep, en gammal bild
  (≥ 60 s) grå (i rött ljus bara blek), och utanför en kort titt nedtonat. Rubriken, dataraden (kvaliteten i ord i sin färg), valet och
  terminalens ord är desamma (prövade mot Python i `utsikt.json`). Periskopets tangenter är kaptenens hand (order utan
  rad i loggen, vridningen ihopslagen till högst 4/s, en nedhållen tangent en order; mellanslaget och ↓ tar över en
  väntande vridning); blicken, kikaren och valet är vyns egna.
- **Världskartan** (En värld V3, bara i webbklienten; `web/client/src/varldskarta.ts` ritningen, `vyer/varldskarta.ts` ombord,
  `menykarta.ts` i menyn): de fyra haven, vägarna och passen över en egen grov kustlinje, "ej i skala", med datum och läge överst. Den
  egna båten är fylld och flyttas med restiden under en överfart; kamraternas båtar står vid namn i det hav staben skickat dem till,
  eller på vägen. Det valda havet står också som text, med allt kartan visar där.
  - *Orden* `världskarta`, `världskartan`, `världen`, raden på skrivbordet i hytten (också på väg) och raden under "Gå in i världen" i
    menyn. Inte i Tab-ordningen. `Esc` eller samma ord: vyn kaptenen kom från; `Tab`: översikten
    (på väg, eller i ett rum medan starpom har befälet: tillbaka dit kaptenen är). ← → visar ett hav, som foten på datorn säger; i
    menyn är den bara till att titta på (UT9), och Enter och Esc går tillbaka till raden. Kaptenen byter inte plats, och servern får inte veta att kartan är öppen.
  - *Två källor som aldrig blandas.* Ombord: det båten hört. Läget och båtarna står i ordern när kaptenen går in (VÅRA ANDRA BÅTAR),
    och ändringarna kommer samlade i högst ett telegram per sambandstillfälle; en båt som är borta sägs vara det först när den varit
    det i 30 min. `Knowledge.fleet` (`sim/world_map.py`) minns det med tiden, och kartan skriver "enligt staben den 26, kl. 14.00": en
    båt som ligger djupt har en gammal karta. I menyn: `batar` och `pa_vag` i `/k114/omraden`, ur det lobbyn redan vet
    (`WorldState.map_boats`), utan att öppna något hav. En båt vars kapten är borta är dämpad i ett dygn och sedan inte med.
  - *Aldrig:* fiendens lägen, beredskapen, jakter, lägen i havet, id:n, ägare, eller att en båt omplacerats (den syns som en överfart).
  - *Sändningen:* vyn `world_map` skickas bara när den ändrats (~1 kB med elva andra båtar) och bara i världen, som ren JSON utan
    klassnamn, så att en sida från före kartan läser vidare. `PROTOCOL` är oförändrad.
  - *Passen* är egna element (`g[data-pass=bjorno|giuk]`, platsen i `PASS`), där en båt i ett pass (V4) ritas,
    den egna och kamraterna. En halv väg (hav till pass) ritas på den halvan av vägen (`passvag`). Haven på båda sidor nämner båten i
    text. I menyn kommer de ur `i_pass` i `/k114/omraden`, som bara finns när någon är i ett pass.
- **Stabens lägesbild på sjökortet** (RA3, 2026-12-24; stilarna `situation`, `situation_2`, `situation_3`): en streckad, svagt fylld ring med ◎ och
  "jagare, kl. 14.20" (den senaste rapporten; högst de två viktigaste slagen, sedan "m.m.", så att klockslaget får plats på telefonen), i stabens färg, som bleknar i tre steg och är borta efter fyra timmar. Dator och telefon; översiktens
  lilla kort har bara ringen. Bara steget ändras med tiden, så att kortets delar inte skickas om.
- **Sjökortet i webbklienten** (SK1–SK4, `web/client/src/vyer/sjokort.ts`, telefonen `mobil/karta.ts` som ärver den): runt havets kvadrat finns ett
  blad på 600 × 600 sjömil med kust, grova djup, namn, handelsleder och vägarna till grannhaven, blekare; kvadraten har en tydlig ram och är som förut
  hela det spelbara havet. Längst ut ryms bladet, och ett steg till (`-`, "Längre ut" eller nypet förbi kanten) visar världskartan i samma ruta, bara i
  världen och ur samma källa som vyn (`kartlage`). I havet: djupsiffror, toner, bottens slag och namn efter zoomen (`NAMNSKALA`). Runt om: latitud och
  longitud nere och till höger (sjömilen i kvadraten står kvar uppe och till vänster, det är dem besättningen säger), skalstock, kompassros med
  missvisningen 1962 och noter.
  - **Aldrig sanningen:** allt är tryckt på kortet i förväg (`web/sjokortsfiler.py`). Djupen kommer ur sjökortet (`chartfile.fixed_chart(key).chart`), inte ur
    botten: ett berg som saknas på kortet saknas också i siffrorna. Inget om fartyg, minor, hydrofonlinjer eller patruller finns i filerna (testet vaktar).
    Ett sparat hav med ett äldre kort får inga siffror (`kortgrund.ts` `sammaKort`).
  - **Ej sjömätt** (`omatt`, Clyde och Kolafjorden): riktigt vatten som är land i spelet ritas som streckat land (`.k-omatt`), aldrig som vatten, för båten går på
    grund där. Bara det som är stort nog att kännas igen (`unsurveyed` i `web/omgivning.py`).
  - **Djupen utanför ramen** (`lod`) är grova: räknade mellan de två närmaste kurvorna i samma källa, i hundratal meter, "över 5000" bortom den djupaste. Inget
    på grundare vatten än 200 m, vid land eller tätt intill ramen: där vet källan för lite. I Karibien möter havets 2 600 m över 5 000 m; botten i spelet ändras inte.
  - **Namn och gradtal** (`namnen`, `ledigt`): ett namn skrivs helt eller inte alls, aldrig över ramen, bladets kant eller bilden; en ort vänds till vänster om det
    behövs. Gradtalen viker för namnen, kontakterna och rosen. Rosen och skalstocken ligger under det rörliga, helt på bladet eller helt utanför.
    Namnet på det som ligger utanför bilden (pilen i kanten, `Etikett.kant`) hålls inom bilden och viker för rosen, skalstocken och rutnätets tal, med en
    tunn linje till pilen när det flyttats.
  - **Engelskan** (`sim/en/ord_sjokortet.py`): filerna är svenska, klienten översätter innan bredden räknas (`Etikett.klar`: slås inte upp igen). Ett nytt namn i
    `web/kortnamn.json` läggs där, annars faller `tests/test_sjokortsfiler.py`.
  - **Uppdragens kvadrater** (en ruta ur ett större hav, `sjokortsdata.ts`) får kust och djup men inte världens vägar och banker.
  - **Går hämtningen inte** ritas kortet utan omgivning och frågar igen efter 30 s, sedan allt glesare (`IGEN_MS`), med ett nytt register.
  - **Lagren:** `kortgrund.ts` (omgivningen, tonerna, namnen, siffrorna), `fastlager.ts` (land, kust och kurvor, görs en gång och flyttas sedan bara), `kortkant.ts`
    (graderna, rosen, skalstocken, noterna), `kortritning.ts` (det som rör sig, som förut). Projektionen (`projektion.ts`) är avståndstrogen från
    havets mitt och samma som i `web/omgivning.py`. Stilen: `kortgrund.css`, bara ur de färger som finns.
  - Clydes och Kolafjordens kust i spelet är förenklad: utanför ramen går den över i den riktiga på 8 sjömil. Översiktens lilla kort har inget av det nya.

## Reglerna för vyerna (flyttade ur CLAUDE.md 2026-12-24)

- **Order i alla vyer** (`ui/viewbase.py`): vyerna ärver `ViewScreen` (rapportraden, `Esc`, orderrad
  `OrderLine` som visar väntande förslag). Vyns tangenter står i `EMPTY_KEYS` och gäller bara när
  orderraden är tom (Input tar annars alla utskrivbara tecken); bokstäver är aldrig vytangenter.
  Översikten är huvudskärmen (`GameScreen`, loggremsan under) i alla fönster. Loggboken är ingen vy utan ett
  lager över den vy som är öppen (`ui/logdrawer.py`: PageUp ned och bakåt, PageDown framåt och upp förbi
  slutet, `Esc` upp; `logg`, `telegram`). Utsikten (`ui/lookout.py`) är bryggans panorama eller
  periskopbilden efter läget (`BridgePane`, `PeriscopePane`; `EMPTY_KEYS` är där en egenskap).
- **Vyregistret** (`ui/views.py`): varje helskärmsvy är en `ViewDef` (skärmen, orden, namnet i handboken,
  när den står i Tab-ordningen; `screen` None: bara ett ord med `word_action`, som `översikt` och `logg`).
  Registrets ordning är Tab-ordningen (hytten när starpom har befälet → central → sjökort → sonar → ubåten → utsikten); `SubApp` och handboken
  läser därifrån.
- **Tangenter:** `Tab` växlar vy, `Esc` tillbaka, `PageUp`/`PageDown` loggboken, `ctrl+t` ljud (också `ctrl+l`, som webben visar: `ui/keys.py`). Undvik F-tangenter
  (medietangenter på Mac) och ctrl-tangenter som orderraden (`Input`) redan använder.
- **Världskartan** (En värld V3, `docs/system/vyer.md`, bara webbklienten): ett blad (`web/client/src/varldskarta.ts`) med två källor som
  aldrig blandas: ombord det staben sagt båten (`sim/world_map.py`, `Knowledge.fleet`, `Game.world_map`), i menyn lobbyns läge
  (`batar`, `pa_vag` i `/k114/omraden`; kriget först när spelarens båt hört om det, `utanKriget`). Bara namn, hav och väg; aldrig läge, ägare, omplacering eller fienden. Passen har sin plats (`data-pass`).
- **Sjökortets omgivning och detaljer** (SK1–SK4, `docs/system/vyer.md`, bara webbklienten): statiska filer (`web/sjokortsfiler.py` ⇒ `sjokort/`) ur Natural Earth,
  `web/kortnamn.json` och sjökortet (kunskapen), aldrig ur den sanna botten eller `World`. Servern och kortfilernas nummer är orörda. Ändras ett områdes kust:
  kör om `web/omgivning.py`. Det fasta på kortet ritas en gång (`fastlager.ts`): lägg inget som rör sig där.
- **Mobilvyn** (MV1–MV3, `web/client/src/mobil/`): på en telefon gör `main.ts` `Mobilskarm` (ärver `Spelskarm`) med flikar i stället för
  datorns vyer; samma rum, order och kunskap. En ändring i `Spelskarm` eller en vy gäller båda: kör också
  `e2e/mobil.spec.ts`. Datorns utseende ändras aldrig av mobilvyn. Fliken Centralen öppnar
  vyerna (`UNDER`); alla datorns vyer finns, och en ny vy behöver sin mobila form där (`VYFLIK`).
