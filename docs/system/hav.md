# Havet, isen, botten och ljuset

Flyttat ur CLAUDE.md (2026-11-18). Arbetsreglerna står kvar där; här är hur systemen
fungerar och deras siffror. Uppdatera här när systemet ändras.

Sanningen är `World.env` (`sim/environment.py`, `Environment`): ljudprofilen, bruset, sikten, strömmen och ljuset, med botten (`seabed.py`),
isen (`ice.py`), vädret (`weather.py`) och himlen (`sky.py`). Ett hav beskrivs av sin `AreaDef` (`sim/area.py`, alla i `AREAS`), som bygger det
(`AreaDef.environment`, `make_seabed`); bara jagad, sundet och övningsduellen bygger sitt själva. Besättningen har sjökortet
(`Knowledge.bathymetry`), iskartan (`icemap.py`) och almanackan.

- **Land skymmer** (`World.land_between`, prov var 0,05 nm): ljud genom land +60 dB (`land_loss` i
  `tl_to_own`, jagarens och US-ubåtens `_tl`), bryggan och periskopet ser inte fartyg bakom land.
  Djupgående i ytläge 7 m (`SURFACE_DRAFT_M`): ytläge kan gå på grund. Med bryggan bemannad föreslår
  vakthavande inget periskopsvep och sonar ingen fart 4; i ytläge föreslår maskin inget om kavitation.
- **Ljuset** (`sim/sky.py`, `Environment.light(t)` ⇒ `Light`): solens och månens höjd och azimut ur
  scenariots plats (`_place`: lat/lon, lokal medeltid, Kola UTC+3) och orderns datum (`Game` sätter
  `env.date` ur `DATUM:`). Faser dag (sol > −0,833°), skymning (borgerlig, till −6°), nautisk (till −12°),
  natt; `morning` = gryning. `level` 1 → 0,5 → 0,1, natt 0,05 + 0,3·månljus; sikt 10 → 6,25 → 2,5 nm,
  natt × (1 + månljus). `daylight` (nivå ≥ 0,5) för foto, plask, flyg, landmärken, hamnnät. `silhouette(b)`:
  dag/borgerlig överallt, nautisk inom 75° från solen, natt i månglittret (±35°, månljus ≥ 0,2); annars bara
  lanternor. Siluett utan dag: kursens σ × 1,6 (högst mastoppar). Utan plats följer ljuset sunrise/sunset
  (testerna sätter `env.lat = None`). Okt 1962: fullmåne 13, nymåne 28. Soluppgång kvadrat 7 ~06:05
  (förut 06:10). Botarna (sundet, sundet-in, konvoj-kort salva, kuba-kort, arktis-kort) gav samma utfall
  före och efter.
  Månglittret (`DestroyerAI.glitter_factor`, även patrullbåten): på natten med månljus ≥ 0,2 och oss inom
  ±35° från månens bäring sett från fartyget ser utkiken masterna × 1,5 lättare. Krisens nätter (22–28 okt)
  har för lite måne för det, så kalibreringen ändras inte.
  Himlen i bilden (`PeriscopePicture.phase`/`morning`/`sun`/`moon` via `periscope.sky_of`): klienten ritar den i `vyer/utsiktritning.ts` (`himmel`); i verkstaden
  `draw_sky` i `ui/periscope_render.py` (bryggan och okularet): skymningens sken i strimmor åt solens håll (inom 80°),
  solens och månens skiva (månen med fasen, tilltagande ljus till höger; för högt ⇒ utanför bilden)
  och glittret på vattnet under dem; stjärnor bara i nautisk skymning (glest) och natt. Rubriken `phase_text`:
  dag, gryning/skymning, nautisk …, natt med månen.
  Almanackan (`Knowledge.almanac`, `environment.Almanac`: plats, datum, klocka; samma astronomi, ingen världen).
  Vakthavande (`stations/daylight.py`, `LightWatch`, var 30:e s): `light.sunset_soon`/`sunrise_soon` (30 min),
  `light.sunset`, `light.dark` (med månen), `light.dawn`, `light.sunrise`, `light.moonrise` (≥ 30 %); i ytläge med
  hot i plottet och solnedgång inom 45 min förslag `djup 40`, eller grundare efter botten (vänta på mörkret). Navigatörens `stjärnfix`
  (`StarFix`, 4 min): solen −3 till −11° ⇒ stjärnor σ 0,05; natt med månljus ≥ 0,4 ⇒ månen σ 0,15; genom
  periskopet × 1,5 (krav som för fix), på bemannad brygga sextanten; annars nej med skäl. Föreslås i skymning
  och gryning när besticket > 0,25 nm. Vanlig `fix` i periskopet är oförändrad (σ 0,1 dygnet runt). Ja-boten
  i kuba, jagad och sundet: samma utfall före och efter D1–D4.
- **Molnen** (`Environment.clouds`, `Clouds`; Clyde N2): molntäcket 0–1 (`cover`), utom i uppklarningarna
  (`breaks`, simtid från–till, `break_cover` 0,2). `Light.cloud` släcker månljuset med 85 % vid helt täcke
  (`CLOUD_MOON_F`: mörkare natt, färre siluetter, kortare nattsikt). Från 0,6 (`CLOUD_STARS`) säger navigatören
  att molnen täcker himlen: ingen stjärn- eller månfix (`_star_method`, han ser uppåt i periskopet; almanackan
  vet inget om moln). Utan `clouds` klar himmel som förut. Clyde: täcke 0,75–0,95 med en uppklarning på
  10–25 min var 1,5–3:e timme. Bilden bär täcket och regnet eller dimman just nu (`PeriscopePicture.cloud`,
  `weather` "rain"/"fog", via `sky_of(light, env)`), det utkiken ser; webbklientens utsikt ritar dem.
- **Fyrarna** (`seabed.Lighthouse`, `Environment.lights` = de som lyser, `Scenario.light_list` ⇒
  `Knowledge.lights` = fyrlistan; Clyde N3): med fyrlista gäller fyrarna i nattfixen (`_start_light_fix`).
  En fyr syns inom sin lysvidd om inget land ligger emellan (`light_visible`, prov var 0,1 nm, strandkanten
  vid fyren räknas inte). Två eller fler i sikte: korsbäring σ 0,1 nm på 45 s; en: bäring och avstånd ur
  kimningen σ 0,2; ingen: ingen fix ("inga fyrar syns härifrån"). Dagtid landmärken som förut. Navigatören
  föreslår periskopfix på natten bara när kortet säger att någon fyr borde synas från besticket
  (`lights_expected`), annars fix mot botten om botten är brant nog. Clyde: Pladda, Holy Isle, Lady Isle,
  Little Cumbrae, Toward Point och Cloch Point.
- **Firth of Clyde** (`seabed.Firth`, `clyde_seabed`; N4): vatten bara i bassängerna (mittlinje med halv
  bredd och mittdjup per punkt, väggar som stupar som djup · (1 − u⁴)), land runt om; den första bassängens
  södra ände går ut ur kortet. Öarna är ellipser med brant strand (8 m + 400 m/nm). Kortet (40 × 40 nm,
  Pladda i (14; 4)): Arran som ellips, Arrandjupet ~150 m, västra rännan mellan Bute och Great Cumbrae
  ~3,5 nm och 60–80 m, Largs-rännan öster om ön under 1 nm och 30–45 m, sedan ~3 nm brett förbi Toward
  och Dunoon, Holy Loch en grund vik (10–28 m) västerut. Sjökortet (`chart_copy`, 0,1 nm) är det noggranna
  brittiska kortet: stränder och öar flyttade ~0,1 nm, djupen ±5 %. Fast kort sedan 7.1 (2): botten och kortet dras ur
  områdets eget frö (`AreaDef.chart_seed`, 1962), inte spelets, och är desamma i varje spel och i världen (byggda en
  gång per process); förut varierade djupen ±8 % och kortets fel med fröet.
- **Firth of Clyde som område** (`area.CLYDE`, 7.1): havet står i områdets definition, inte i scenariot: platsen och
  klockan (UTC+1), havsbruset 64 dB, ingen ström utom tidvattnet (`TideDef`: floden mot 355°, 1,0–1,4 kn), molnen
  (`CloudDef`), botten och kortet (`seabed: "clyde"`, `AREA_SEABEDS`, kortets fel 0,1 nm), fyrarna, den fasta
  bevakningen (`GuardDef`: hydrofonlinjen och två tysta patrullbåtar), trålarna (`TrawlDef`) och lederna med färjan
  som slutar 21.45 (`lane_until`). `scenario/clyde.py` har bara dramat (Polarisbåten, vår plats, målen, ordern).
- **Barents som område** (7.2): två områden. `area.KOLA`, Kolafjorden (16 × 16 nm): platsen och klockan (UTC+3),
  havsbruset 64,5 dB, strömmen 0,1 kn mot 270°, tidvattnet (`TideDef`: floden mot 190°, 0,8–1,2 kn), botten och kortet
  (`seabed: "kola"`, kortets fel 0,2 nm) och trafiken längs farleden (`FairwayDef`: ut och in längs fjordens mittlinje,
  0,2 nm till styrbord, 0,5 i timmen åt vardera hållet). `area.NORD3`, packisen i Nord-3 (20 × 20 nm): polarnatt (sikt
  1 nm), havsbruset 52 dB, strömmen 0,1 kn mot 150°, packisen (`IceDef`: driver mot 200° i 0,25 kn), isens ljudprofil
  (`profile: "arctic"`) och botten (`seabed: "arctic"`, kortets fel 0,8 nm). Övningen (`scenario/ovning.py`), Arktis
  och duellen har bara dramat; duellen har sin klocka 03.00 och isdriften 0,2 kn. Båda har ett fast kort (7.2 (2),
  `chart_seed` 1952 och 1962): samma fjord, botten och sjökort i varje spel; duellens korta hav (10 nm) är en del av
  Nord-3:s.
- **Karibiens kvadrater och Norska havet som områden** (7.3): `area.KVADRAT7` (kuba, 20 × 20 nm, 24 oktober 04.30, sjö
  3 med prognosen 2–5 och tilltagande till 4 efter två timmar, regn 0,25 i timmen, `KUBA_TRAFFIC`, flyget från Key
  West), `area.KVADRAT12` (konvojen, 20 × 20 nm, 28 oktober 06.30, sjö 5, 4–6, samma trafik och flyg) och
  `area.KARIBIEN_KRIG` (kvadrat 14, 30 × 30 nm; krig-kort 20 nm av den) har sin botten ur
  Karibiens fasta kort (nedan; kortets fel 0,5 nm). Jagad bygger sin egen ur fröet (`kuba_seabed`: djuphav med en bank längs ena sidan, ett
  berg minst 4 nm från startplatsen och en ränna). `area.NORSKA_SVANSEN` (svansen,
  30 × 30 nm, 28 oktober 02.43): natt (sikt 1,5 nm), sjö 3, havsbruset 60 dB, strömmen 0,3 kn mot 30°, botten
  `seabed: "arctic"` (djuphavsslätten med en rygg, kortets fel 0,8 nm), inga fartyg och inget flyg. Kuba, konvojen,
  krigspatrullen och svansen har bara dramat.
  **Fasta kort** (7.3 (2)): Karibien har ett kort, världspatrullens (`area.KARIBIEN`, `seabed.karibien_seabed`,
  `chart_seed` 1942, 60 × 60 nm, platsen är mitten): djuphav 1 750–2 050 m i söder som djupnar 12 m per nm norrut,
  djupt längs Kuba (Gamla Bahamakanalen), västra banken (130–180 m, kanten 6,5–7,5 nm in, en ränna genom den;
  fiskeläget och ankarplatsen vid kanten), bankkanten i nordostra hörnet (x + y > ~111), mittgrundet (toppen
  150–220 m) och ett berg (250–400 m) i var och en av kvadraterna, och fyra vrak. Kvadraterna är utsnitt ur det
  (`AreaDef.window`, `Seabed.window`): kvadrat 7 i nordostra hörnet (origo 40, 40; fiskebåtarna och spaningstrålaren på
  bankkanten, dragna ur spelets frö i rutan 12–19,5 nm där kanten ligger, `kuba.FLEET_BOX_NM`), kvadrat 12 i nordväst
  (12, 36) och kvadrat 14 i östra halvan (28, 14; krig-kort är dess sydvästra 20 × 20 nm och har bara mittgrundet:
  kvadrat 14:s berg ligger vid 22, 8 i den, utanför krig-korts hav).
  Deras platser för solen och månen är utsnittens mitt i världens (förut kvadrat 7 vid 24,5° N, nu 22,8° N: gryningen
  ~2 min senare). Norska havet har ett eget fast kort (`chart_seed` 1960, svansens 30 × 30 nm); världens 60 × 60 nm (`area.NORSKA`,
  7.4) är samma kort med origo utanför det (`window` −15, −15). Bankerna är smala med avsikt: över en bank på
  150–250 m kommer båten inte under jagarnas laddningar (`kalibrering/README.md`).
- **Passen som områden** (V4): `area.BJORNO` (Björnöpassagen: `bjorno_seabed`, banken i norr och en ränna i söder, `chart_seed` 1974) och
  `area.GIUK` (Färö-Islandspassagen: `giuk_seabed`, en rygg tvärs med en bred ränna genom, `chart_seed` 1975), 24 × 24 nm, sjö 3 (2–5),
  havsbruset 60 dB, kortets fel 0,4 nm, två handelsleder och tre trålare. Bevakningen och ordern: De spelade passen i `scenarier.md`.
- **Is:** `ice.py` är sanning (bara isekolodet i `navigation/ice.py`, mastkontrollerna
  `masts_clear` och periskopets `ice_view` läser den); `icemap.py` är kunskap, byggd av `IceSounded` med
  beräknad position. Öppningars kvalitet = lägesosäkerhet (växer 8 m/min) mot
  halva längden. Isekolodet lodar också för och akter (50 m från tornet; `_hull_ice`,
  `hull_clear()`): ytläge (vid stationen eller genom nyis) föreslås bara när båda visar is vi kan
  bryta. Annars står tornet i kanten eller på tvären: `nav.vak.reposition` och tillbaka mot öppningens
  mitt, högst `VAK_TRIES` (2) gånger, sedan som en för smal öppning (`nav.vak.too_narrow` med `cramped`:
  "för- och akterskeppet har tjock is över sig", inte "för smal" om en råk som är lång nog). Periskopdjup
  kräver bara tornet. Nödblåsning mot is vi inte kan bryta tar slut där (`ice.bump` med `blow`: "Nödblåsningen är
  slut, vi vädrar tankarna"), och trimmen tar oss 5 m ned; förut blåste den tills ytan, som aldrig kom, och båten
  låg fast mot isen med beordrat djup 0 (2026-11-25). `nav.suggest.ice_closing` (djup 60, larm) kommer när isen ovanför blir tjock nära
  ytan, och också medan vi stiger mot en öppning (beordrat ≤ antenndjup), eller på väg mot ytläge när för-
  eller akterskeppet fått is vi inte kan bryta (isen driver medan vi stiger). Den öppningen stryks då
  (`OpeningNotFound`, `_surfacing_through`) och föreslås inte igen (2026-11-23; arktis frö 13: samma nyis tre
  gånger medan röken tätnade). `vak 2` (eller `ö2`) går till öppning 2 på kortet och aldrig till en annan (engelska: `opening 2`, `O2`). `vak` går tillbaka till en öppning vi lämnat de senaste 90 s (`JUST_PASSED_S`,
  `just_passed_opening`; "stoppa här" kom under en 30 m råk med öppet vatten och ordern när vi glidit förbi), och
  tar en öppning som dög för en minut sedan om ingen duger nu (maskins förslag om en öppning, 20 s senare
  "ingen öppning loggad"). `vak` under en råk i fart (över 1,8 kn; 2026-11-24, arktis frö 21: stopp i 5 kn, ~130 m
  glid förbi, ut 250 m och vänd, fyra försök på 16 min) stoppar inte på stället: navigatören saktar till 1,5 kn
  (`VAK_MEASURE_KN`) rakt över (`nav.vak.measure`), och när isekolodet ser slutet back 2 kn till mitten
  (`nav.vak.measured`, `_measure_opening`, `_back_to_centre`; omkastningen först under 2 kn, så den inte hörs).
  Nyis kortare än båten (`MIN_SURFACE_LEN_M`) är inte värd att backa till: `nav.vak.too_short` och nästa öppning,
  eller sök vidare i 3 kn. Öppningen isen driver in över medan vi ligger stilla stryks (`OpeningNotFound`).
  Står vi nästan stilla under en sådan bit nyis går `vak` till den bästa loggade öppningen (den maskin nämner).
  Längre än 250 m (`LONG_OPENING_M`): stopp där vi är. Slår kaptenen back under mätningen (fortare stopp, hörs)
  gäller vaken: stopp i mitten om slutet är sett, annars när farten framåt är borta (`nav.vak.back_ordered`).
  *Radion och öppningen (LA1, 2026-12-26):* medan navigatören mäter kommer varken förvarningen eller påminnelsen (`_measuring_lead`, utom de sista
  fem minuterna), och ligger vi stilla under nyis ber radion inte om masterna alls (`_young_ice`): skrovet bryter igenom i ytläge, antennen gör det inte. `radio.closing`
  säger då varför (`why: ice`, `thin`), och isen går före den dåliga lösningen. Förut tog "periskopdjup" navigatörens råd från kaptenen (råken i Barents: 60 ⇒ 17 ⇒ 60 ⇒ ytläge på sex minuter).
  Arktis ja-boten (8 frön): stationen nådd 5 ⇒ 6, arktis-kort 2 ⇒ 3. Maskin säger inte "vi har ingen öppning" de första 5 min efter att ha föreslagit en.
  Mätt (arktis-kort, ja-boten efter 1/5/20 s, 16 frön): stötar efter ytläge 7 ⇒ 3, "tjock is" efter
  ytläge 7 ⇒ 1, stationen nådd 17 ⇒ 13 av 48 (omläggningarna tar tid).
  Under isen föreslår ingen något annat medan ett förslag står obesvarat (2026-11-24, arktis-kort frö 3): maskins
  "gå till öppning N" (`eng.suggest.vent_vak`) inte medan ytläge eller periskopdjup föreslagits, navigatörens "sök
  vidare" (`nav.suggest.resume`) inte medan någon annan öppning föreslagits.
  Uppe i en råk med osäkert bestick går fixen före vägen till nästa uppgift (`ice_fix_first`, 2 min på svaret): förut trängde "djup 60 först,
  sedan går vi dit" undan den, och båten stoppade för samma fix i nästa råk, upp till fyra gånger på 45 minuter (2026-12-25).
  Är nästa sambandstid närmare än 15 min när rapporten ur råken är sänd ligger vi kvar i den tills vi tagit emot, i stället för att gå ned och upp i samma råk
  (`RadioStation.stays`; gränserna och hur den tar slut: *Väntan i råken* i `docs/system/besattning.md`).
- **Havsbotten:** `seabed.py` är sanning (`Environment.bottom_at`; bara ekolodet läser den).
  Scenariot ger också `chart_seabed`, det gamla sjökortets bild (`Seabed.chart_copy`:
  formerna flyttade, ingen ojämnhet, ibland utan berg) som blir `Knowledge.bathymetry`.
  Navigatören ritar djupkurvor ur den och loggar kortets djup längs besticket.
  Botten dras sist i scenariot så att övriga slumpdragningar inte flyttas.
  Bottenkontakt (`seabed.bottom_contact`, efter förflyttningen): ≤ 2 kn sätter sig kölen
  utan skador, annars grundstötning (skrov −0,015·fart, sonar/roder efter var, läcka > 5 kn);
  trimmen tar oss 15 m upp. Redan i kontakt får ett steg som inte gör det värre gälla (gör giren
  det värre gäller förflyttningen med förra kursen), så att båten kommer loss; trycker båten mot land
  står den still (farten genom vattnet 0, besticket glider inte) och maskin säger `bottom.pressed`
  var 2:a min; `bottom.touch` högst en gång per minut. Navigatören (`_shoal_watch`, var 20:e s) ser på kortet 6 min
  framåt (minst 1 nm) ± bestickets σ åt sidorna, och en färsk lodning; föreslår djup
  30 m över botten. `NavigationStation.depth_limit()` begränsar sonarens djupförslag. Tvingar grundet oss
  grundare än 30 m (`SHOAL_TURN_DEPTH_M`) och navigatören inte styr föreslår han hellre närmaste gir där kortet
  låter oss stanna djupare (`_deep_turn`, `keeps_depth`, `nav.suggest.shoal_turn`); bandets kursförslag i Clyde
  prövas mot samma sak (2026-11-26, clyde-in frö 11: "djup 18" för en bank på 40 m och fartygsradarn).
  Jagade säger vakthavande nej till djup på 50 m eller grundare (`HUNTED_UP_DEPTH`): då föreslår navigatören giren till en kurs
  där vi kan gå kvar på 60 m eller djupare (`_hunted_turn`), också under ett styruppdrag men inte i farleden.
  Står besticket på kortets land (kortets strand ligger fel, upp till `accuracy_nm`) föreslår
  navigatören kursen med kortaste väg till kortets vatten (`water_dist`, `nav.suggest.chart_land`,
  larm). Plottets ben prövas mot kortet (`course_safe`: inget land närmare än `LAND_SAFE_NM` 0,5 nm,
  eller på kortets land mot närmaste vatten); annars giren åt andra hållet, annars inget förslag.
  Lotsen (`pilotage.py`, sanning, efter AI:erna i varje tick): andra fartyg än vårt prövar vägen
  mot den beordrade kursen (giren åt kortaste hållet med girhastigheten, sedan rakt) 3 min framåt
  (minst 0,25 nm); leder den grundare än 10 m (ytfartyg) eller 15 m under kölen (ubåt) väljs
  närmaste kurs i steg om 10° vars väg är fri, annars den djupaste. Bara där det finns land
  (sundet, övningen); på vanlig väg girar den sällan (fingeravtrycket ändrades bara i sundet-in/1,
  patrullbåten i farleden; kontrollen oförändrad).
  `kurs mot banken` (`SteeringMixin._steer_to_bank`, i scenarier vars sjökort har en `Bank`): kurs mot
  närmaste punkt där kortet visar `BANK_MIN_M`–`BANK_MAX_M` (60–250 m, att lägga sig på), sökt var 5:e grad
  ut till `BANK_LOOK_NM`; står vi redan där säger navigatören det (`nav.steer.bank_here`). Navigatören
  föreslår botten medan hotet är hållet men inte har oss: aldrig när vi är jagade (`Knowledge.hunted`, se Besättningen under jakt), och ett sådant förslag som redan står
  eller väntar dras tillbaka när jakten börjar (`_bottom_vetoed`). Vid ett vrak gäller botten också under jakt.
  Ligga på botten (`botten`, `OwnSystems.settle`/`on_bottom`): saktar till 1 kn, går ned först
  under 1,5 kn, sätter sig vid kontakt; World flyttar oss inte. Vi lättar med `fart` > 0, `djup` eller back,
  och när ett styruppdrag (följ, väntläget, vaken, stationen) beordrar fart (`_order_ahead`). En kurs lättar inte: kvittensen
  säger att vi blir kvar på botten tills vi får fart eller ett nytt djup, om inget på samma rad ger det (`_lying`, `_line_lifts`: farten prövas
  mot maskineriet raden byter till, och nödblåsningen räknas när den verkligen går). Nedläggningen beordrar ett djup
  60 m under kortets botten (`SETTLE_EXTRA_M`); den som lättar eller avbryter den utan ett eget djup får därför ett säkert
  (`_lift`, `_depth_off_bottom`): djupet vi är på, men 30 m över den botten vi känner till, och har vi legat på den räknat från
  vår egen djupmätare. Navigatören säger det ("Vi avbryter vägen ned till botten och går på 90 meter", `nav.settle.aborted`;
  "Vi lättar från botten, upp till 90 meter", `nav.settle.lift`). Lättar vi på ett djup utan fart ber
  navigatören efter 30 s om `fart 4` (`nav.suggest.way`, `_lifted_watch`), var 5:e min tills vi går; likadant när båten blir utan fart av besättningens eget stopp (fastnade djuproder), när maskinen kan ge fart igen (`_halted_t`); kaptenens eget `fart 0` gäller, också om det gavs på botten eller före djupet på samma rad (inte ett från före nedläggningen). Ett djup eller en fart som navigatören nekar avbryter inte nedläggningen och lättar inte.
  Ger kaptenen ett eget djup på samma rad efter farten säger navigatören inte sitt (`_forget_lift_depth`). Har fienden oss, och grundet
  framåt skulle ta oss upp i skiktet eller över det, räknas djupet i stället mot botten där vi är. Navigatören föreslår
  giren undan, och svarar kaptenen inte stoppar han båten före grundet (`_shoal_guard`, `nav.settle.shoal_stop`), så länge
  djupet är hans eget. Finns inget säkert djup här gäller gränsen framåt som annars. Ljud: maskin 100 + pumpar 112 dB
  (mot 112/128 + 120). Ekoavdrag (`bottom_clutter`): 25 dB stilla på botten, 10 dB inom 20 m.
  Jagare 3 nm bort med datum 1 nm fel: hittar oss i 10 av 12 (12 av 12 svävande), första
  kontakt efter ~11 min (~6), 45 % färre ekon. Bottentyp: klippa vid berg/rygg och brantare
  än 450 m/nm, sand grundare än 400 m, annars lera; klippa ger skrov −0,03.
  Fix mot botten (`bottenfix`, `seabed.match_soundings`): 9 lodningar var 20:e s i ≥ 2 kn;
  sannolikhet över förskjutningar (±3σ, steg 0,05 nm) med lodfel 8 % + 20 m och besticket
  som förhandsantagande. Avvisas om chi²/lodning > 4 (kortet saknar något) eller om σ inte
  smalnar under 0,8·bestickets σ (flat botten). Ny σ = √(σ_match² + kortets noggrannhet²),
  `fix_sigma` i stället för 0,1. Lägeslinje om minsta axeln < halva största. Föreslås bara
  om bestickets σ ≥ 2 × kortets noggrannhet, brant botten och ingen brand, rök eller läcka. Över banken
  med 0,8 nm fel: medel 0,75 nm efter (angivet ~0,93); över berget 0,53 nm.
- **Strömmen** (`navigation/current.py`, `CurrentMixin`; sanningen är `Environment.current_set`/`current_kn`
  och tidvattnet): vid varje fix (`_apply_fix`) är restfelet i besticket sedan förra fixen, delat med tiden,
  en mätning av strömmen besticket missat; osäkerheten är två fixars σ och 2 % av den gångna vägen (logg och
  gyro). Bara med minst 20 min mellan fixarna och ingen tid på botten. Kalman per axel (start σ 0,5 kn,
  strömmen får ändra sig 0,01 kn²/h); kvalitet ur σ (0,05/0,1/0,25 kn). Från osäker räknar besticket med
  strömmen; från god växer bestickets osäkerhet hälften så fort (`CURRENT_GROWTH_FACTOR`). Navigatören säger
  `nav.current` första gången och när den ändrat sig ≥ 0,15 kn eller 30°; `ström` ger läget; panelen
  NAVIGATION har raden Ström. Mot sanningen (`tests/test_current.py`, kuba, 0,4 kn, fix var 25:e min i 3 h,
  8 frön): medianfel < 0,15 kn, besticket en timme efter sista fixen ~0,66 av felet utan strömmen. Arktis med
  ja-boten: drivstationen 4 ⇒ 6 av 8 (`kontroll.py`, ny baslinje).
- **Sjögången** (`Environment.sea_state`, Beaufort 0–7; V1–V4 2026-11-19). Grov sjö är dålig för
  båda sidor: vi hör och ser sämre, men jagarens sonar och flygets radar också. Scenarierna: arktis och
  duell 1 (under isen gäller isens brus), övning och sundet 2, kuba, jagad, svansen och Clyde 3, krig 4,
  konvoj 5 (höjd från 4). Världens hav: Karibien och Norska havet 4, Clyde och passen 3, Nord-3 1.
  - Havsbrus (`sea_noise_db`): `noise_at` = `background_noise` + 2,5 dB per Beaufortsteg från 3
    (background_noise gäller vid 3; övningen och sundet fick 64,5/66,5 dB så att de är oförändrade vid 2).
    Gäller vår sonar, jagarens passiva lyssning och bojarna; inte under isen.
  - Jagarens ping (`sea_ping_loss_db`): 3 dB förlust per steg från 5 (bubblor under kölen, rullning).
  - Radar och utkik mot masterna (`radar_clutter_f`): sjöklotter, räckvidden ×1 till och med 3, ×0,5 vid
    4, ×0,35 vid 5, ×0,25 vid 6 (flygets `RADAR_MAST_NM`, jagarens `MAST_NM`); i ytläge mindre (×0,8 vid 5).
  - Sikten (`SEA_VIS_F` i `Environment.light`): ×0,8 vid 5, ×0,6 vid 6, ×0,5 vid 7 (sjörök, regnbyar).
  - Vågtopparna (`periscope.WAVE_M`, signifikant våghöjd 0,6 m vid 3, 2 m vid 5, 3 m vid 6) skymmer lika
    mycket till av fartyg (`detectable`, `visible_part`) och händelser (`event_visible`): små båtar och
    plask försvinner tidigare, skrovet går under horisonten tidigare. Bedömningarna (`sea_sigma_f`):
    avståndets och kursens σ ×(1 + 0,1 per steg över 3), både periskopet och bryggan; kvaliteten följer σ.
  - Sjön suger (`OwnShip.heave_amplitude`, `_heave_step`): från 4 drar vågtrycket båten mot ytan i takt
    med sjön (period 5 + B s). Utslaget 2,4 m per meter våghöjd i ≤ 2 kn på periskopdjup, ×(1 − 0,12 per
    knop över 2, minst 0,3), avtar under 18 m med e-faldning 10 m. Kölen grundare än 13 m (`BROACH_DEPTH_M`)
    ⇒ tornet bryter ytan (`broach`, larm från centralen) och syns 15 s som en ubåt i ytläge för flyget och
    jagaren (`OwnShip.broached`). Vid 5 och periskopdjup (17 m) bryter det i ≤ 3 kn, inte i 6 kn; vid 6
    behövs ~6 kn, vid 7 ~7 kn (högsta fart med masten uppe). Trimmaren ser utslaget på djupmätaren
    (systemtavlan "Sjön suger"), räknar om det till det beordrade djupet på väg upp och föreslår
    `fart N` eller `djup 25` när marginalen till ytan är under 1 m (`trim.heave`, larmförslag).
  - Periskopet sköljs över (`periscope.crest_m`): vågtoppen (0,8 × våghöjden) når över ögat (1,5 m plus
    sjöns sug) en del av tiden; de sekunderna ser okularet inget. Vid 5 ~10 %, vid 6 ~30 % av tiden.
    `off.periscope.washed` en gång per hissning.
- **Vädret** (`sim/weather.py`, `Environment.weather`; V5 2026-11-19): sjögången ändras ett steg i taget,
  högst var 30–60:e minut, mot prognosen (`trend`: från vilken tid vilken sjögång) med sannolikheten 0,6,
  bort 0,1; vid prognosen ett steg åt vardera hållet 0,2. Inom `lo`–`hi`. Egen slumpström
  (`Game.rng_for("weather")`); `World.tick` sätter sjögången först. Kuba 3 → 4 efter 2 h (2–5), konvoj 5
  (4–6), krig och Karibien 4 (3–5), Norska havet 4 (3–6), passen 3 (2–5); de andra har fast sjö (`AreaDef.weather` None). Prognosen står i ordern (`VÄDER:`), sanningen kan avvika.
  Besättningen märker det med sina instrument: bryggan (`bridge.sea`), periskopet vid nästa titt
  (`off.periscope.sea`), sonaren när havsbruset ändrats ≥ 2 dB (`sonar.ambient`, läses var 60:e s, inte
  under isen) och trimmaren när djupmätaren börjar slå (Sjögången ovan).
- **Barometern** (D1 2026-12-22, `Weather.pressure_mm`, `stations/barometer.py`; bara i världen, `Station.on_world_patrol`):
  trycket följer medelsjögången de närmaste 4 h ur vädrets egen modell (`Weather.ahead` går samma steg med en kopia av
  slumpen, så att vädret inte rörs): 771 mm kvicksilver minus 4,5 per Beaufortsteg. Det faller därför några timmar före
  ett omslag, och en kort topp märks lite. Vakthavande läser av var 10:e min med en mast uppe (på djupet säger barometern
  inget), och på långvåg ur väderrapporten medan flytkabeln tar emot. Har trycket fallit ≥ 1,2 mm sedan det högsta han
  läst de senaste 5 h, till ≤ 752 mm (sjögång 5 på väg) och 1,2 mm under det som passar sjön nu (`steady_mm`; annars har
  omslaget redan kommit), säger han det en gång (`off.barometer`, spärr 6 h). I vädrets modell blir det ~1,4 varningar per
  dygn, median 2 h före omslaget (avläst var 90:e min 1,3 h). De följande 90 min
  föreslår han periskopdjup, och där den korta rapporten eller fixen (`off.suggest.before_weather`), bara om staben
  väntar en lägesrapport inom 6 h som räknas redan nu (`RadioStation.report_ahead`) eller besticket är osäkrare än
  1 nm och fixen äldre än 2 h; aldrig jagade, i anfall, med flyget nära eller ett hot inom 5 nm.
- **Språngskiktet över dygnet** (`sim/skiktet.py`, UT4 2026-12-25; bara i världens hav, `World.epoch`): skiktet ligger i medel på
  60 m, stiger till 16 på eftermiddagen och sjunker till 4 på natten efter havets egen klocka, en cosinus utan slump i hela meter:
  Karibien ±10 m, Norska havet och Färö-Islandspassagen ±6, Björnöpassagen ±5, Clyde ±4 (`SWING_M`); Nord-3 har inget skikt.
  Skådeplatsens steg sätter det (`WorldTheatre.step`, `PassTheatre.step`), ur tabellen med områdets nyckel, så att ett hav ur en äldre
  sparfil också får det. Scenarierna har sitt fasta skikt. **Kunskapen** (`stations/layer.py`, `LayerMixin`): `SonarRoom.layer_depth()` är
  det termografen mätte senast båten var i skiktet (`SEEN_M` 3 m), inte djupet nu; profilen, `under skiktet` och råden räknar på det.
  Vattnet runt båten säger alltid vilken sida vi är på: är det varmare eller kallare än mätningen lovat följer mätningen med båten tills vi
  hittar skiktet, och djupet är då bara en gräns (`_layer_bound`): sonar säger "grundare än 68 meter" och föreslår ett djup med 20 m
  till godo (`BOUND_M`). Råden ned undan något räknar bara nedåt från gränsen när skiktet ligger djupare än den (`_layer_risen`: det har stigit, och gränsen räcker). En ny båt mäter när den går in; en som vaknat har kvar sin gamla mätning. Har skiktet gått förbi oss medan vi låg på samma djup säger sonar det och
  föreslår ett nytt (`sonar.suggest.layer_moved`, *Rådens ordning* i `besattning.md`). Mätningen av svårigheten: `kalibrering/README.md`.
- **Regn och dimma** (`weather.Showers`, `Environment.showers`; 2026-11-25): episoder som kommer och går (egen
  slumpström `Game.rng_for("showers")`, `rain_per_h`/`fog_per_h`, 15–60 min). Regn höjer havsbruset 3–8 dB
  (`Environment.noise_at`) och ger klotter på jagarens radar mot master (`RAIN_RADAR_F` 0,7); sonar hör det börja och
  sluta (`sonar.rain`). Dimma sätter sikten till 0,2–0,8 nm dag som natt (`Environment.light`): periskopet säger det
  när det hissas, bryggan när dimman kommer och lättar (`bridge.fog`), och handelsfartygen blåser i mistluren varannan
  minut (`Transient("foghorn")`, 150 dB, hörs bara nära i vattnet; `sonar.foghorn`). Radarn ser genom dimman, kameran
  inte: en ankarplats bortom sikten ger inget foto (`off.photo.nothing` med `fog`) och föreslås inte. Per
  scenario: kuba regn 0,25/h, jagad 0,2, konvoj och krig regn 0,2 och dimma 0,08, Clyde 0,3 och 0,15, sundet 0,1
  och 0,2, övning och svansen 0,15 och 0,05, Arktis och duellen dimma 0,1;
  Karibien som krig, Norska havet 0,25 och 0,05, passen 0,2–0,25 och 0,05 (`AreaDef.rain_per_h`, `fog_per_h`).
- **Djurljuden** (`sim/wildlife.py`, `stations/animals.py`; UT4 2026-12-25): i gryningen och skymningen (solen mellan −12° och 6°) kan en
  flock valar, och i varmt vatten (söder om 35°) räkor som knäpper med klorna, låta 15–30 min vid en bank (bottendjup 20–300 m) 2–8 nm
  från en spelares båt: chansen är 0,5 per båt och skymning (`CHANCE`), och finns ingen bank där blir det inget. Aldrig under packisen.
  `Wildlife` är en spawner med egen ström (`Game.rng_for("wildlife")`); flocken (`Pod`) har ett läge men är inget fartyg i
  `World.contacts`, och låter med `Transient("whale")` (172 dB) och `Transient("shrimp")` (166 dB). `SonarStation._animal` samlar
  lyssningen med kontakternas trösklar (varje läte räknas som 3 s) och ger kvaliteten; bäringsbruset har strömmen `sonar:animals`.
  Sonar säger att något låter utan maskin (`sonar.animal`, osäker) och sedan vad det är (`sonar.animal.classified`, god), båda rutin.
  Tystnar flocken innan han vet säger han det efter 3 min (`sonar.animal.gone`, `SILENT_S`), efter faran om en pågår. Håller han en
  kontakt inom 10° från ljudet (`SAME_DEG`) nämns den i raden som något annat, så att "inget fartyg" inte tas för den.
  Ljudet är ingen kontakt i plottet (inget S-nummer, inget i `Knowledge.tracks`), så det kan inte ge larm, råd eller en rad till staben.
  Högst två flockar på en patrull (`PER_PATROL`, packningens `animals` över haven), 8 h emellan, tyst under jakt och fara
  (`Game.danger_now`). I vattenfallet står `≈` medan han lyssnar ("djur" i sonarvyns teckenförklaring); i klienten hörs `hydrofon/whale` och `hydrofon/shrimp`.
  Ett hav ur en äldre sparfil har inga djur förrän det byggs om.
- **Vrak** (`seabed.Wreck`, `Seabed.wrecks`, `place_wrecks`; 2026-11-25): tre vrak på Karibiens västra banken och ett
  på bankkanten i nordost (tankfartyg och fraktfartyg sänkta 1942; på Karibiens fasta kort sedan 7.3, i kvadrat 7 det i
  nordost), två på banken i jagad (`kuba_seabed`), två på kustbanken i sundet, tre i Clyde; egen slump ur scenariots värden. Kortet
  (`chart_copy`) har de flesta (`WRECK_UNCHARTED_P` 0,25 saknas), lite fel i läget, ritade som Ш och kända platser
  (`Knowledge` gör dem till `Waypoint`, "vraket"/"vrak 1" …, `kurs mot vraket`). Ekolodet rakt över ett vrak
  (`WRECK_ECHO_NM` 0,04) ser ett föremål; står ett vrak på kortet inom 0,8 nm från besticket blir det en fix
  (`nav.wreck`). En ubåt på botten inom 0,1 nm från ett vrak smälter ihop med dess eko (`WRECK_CLUTTER_DB` 8 dB
  mer i jagarens och bojarnas aktiva sonar). Jagade föreslår navigatören kurs mot ett vrak på kortet inom 2 nm på
  ett djup vi kan ligga på, och vid vraket botten (`nav.suggest.wreck`, `wreck_settle`).
  Navigatörens förslag att gå till vraket kräver att raka vägen dit är fri på kortet (`path_clear`: inget grundare än
  21 m, `LAND_CLEAR_M`, med bestickets osäkerhet åt sidorna; 2026-11-26, sundet-in frö 22 gick förslaget genom grundet).
  Grundaste botten framåt (`known_bottom`, som djupgränsen för förslagen) prövas mitt i en gir också längs den beordrade
  kursen, och djupkvitteringen säger var grundet är ("cirka 20 meter här" eller "… 0,8 sjömil framåt"; 2026-11-26).
- **Fisket** (`sim/fishing.py`; 2026-11-25): trålare (`Trawler`, kind fishing) på bankerna i kuba (tre), jagad (två)
  och sundet (två), och i kuba en sovjetisk spaningstrålare (kind spytrawler), som jagaren skuggar en halvtimme av
  varje och en halv (`DestroyerAI.shadow`, sista 30 min av 90). Trålen går 0,25 nm akterut på 60 m (bottentrål
  5 m över botten där det är grundare); vajern från aktern ned dit. Går tornet eller skrovet genom den fastnar vi
  (`trawl.caught`): framdrivningen −0,15, farten ned, fiskaren ropar på radion (jagare inom 12 nm får ett läge,
  σ 0,5 nm); 30 s fart framåt sliter vajern (`trawl.free`), och
  fiskebåten har ingen trål ute på 20 min (`TRAWL_REPLACE_S`). Sonar säger när en fiskebåt trålar (`sonar.trawling`).
  I världspatrullen (M3b 3.9) går fiskebåtarna efter kalendern till fiskelägena (`area.Ground`, `Fisherman`,
  `FishingFleet`): ut från hemmahamnen, trålar på läget (trålen ute bara där) och hem; se Världspatrullen i
  `docs/system/scenarier.md`.
  Fiskelamporna syns 6 nm på natten (inte i dimma; periskopet och bryggan). Fiskebåtar räknas inte som hot
  (`ContactTrack.benign`); spaningstrålaren är vänlig för plottet men torpedrummet varnar för den.
