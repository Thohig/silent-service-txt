# K-114 – ändringslogg

Vad som ändrats, nyast först: vad det betyder i spel, var det bor i koden och vad kalibreringen
visade. Systemen i detalj står i `docs/system/`, siffrorna i `kalibrering/README.md`.

<!-- posterna ur docs/andringar/, byggda av docs/andringar/bygg.py: ändra i filerna, inte här -->

<!-- 2026-12-31-schemalagda-korningar-stoppade.md -->
## 2026-12-31 – De schemalagda körningarna i Actions är stoppade, och vad de kommit fram till

- **I spelet:** inget ändras.
- **Stoppat tills vidare, på kaptenens ord:** `provkorare` (varje natt 01.20 UTC) och `kalibrering` (söndagar 03.17 UTC) är avstängda i GitHub, med allt de startas av. Nattschemat i `tester.yml`
  (03.00 UTC) är bortkommenterat; flödet självt är på, för utläggningen väntar på det (`pages.yml`). Testerna går som förut vid push till main, på pull requests och ur `tests/ci.py`. Hur man slår på: `docs/TODO.md`, Köra om.
- **Provköraren, sju nätter, röd alla sju** (den är röd så fort något nytt larmar). Larmen har minskat, från 0,38 till 0,03 per 20 speltimmar:

  | Natt | Commit | Spel | Speltimmar | Nya larm | Flest |
  |---|---|---|---|---|---|
  | 25 dec | `5cd728a0` | 492 | 3 138 | 60 | `råd_vänds` 24, `råd_mot_varandra` 13, `fara_utan_råd` 10 |
  | 26 dec | `b7704a48` | 766 | 3 558 | 36 | `råd_vänds` 13, `fara_utan_råd` 8 |
  | 27 dec | `30173ae6` | 772 | 3 577 | 16 | `råd_vänds` 6 |
  | 28 dec | `e2f73192` | 769 | 3 574 | 17 | `råd_vänds` 8, varav 4 smygmotorn mot väntläget |
  | 29 dec | `e2f73192` | 778 | 3 586 | 30 | `råd_vänds` 19, varav 13 smygmotorn mot väntläget |
  | 30 dec | `f837fe85` | 778 | 3 579 | 5 | fem olika, ett av varje |
  | 31 dec | `f837fe85` | 769 | 3 575 | 5 | `råd_vänds` 3 |

  Övergångarna får ett nytt frö varje natt, så talen svänger också utan att koden ändrats: 28 och 29 december är samma commit. Första natten hade färre spel än de andra.
- **Kvar de två sista nätterna:** linjen karibien krig sänder 2, löst ombord men inte hos staben, kom alla fyra nätterna 28–31 december och är redan känd. Det som inte stod i `docs/TODO.md` är infört där:
  sonars fart 4 som vänds efter två till tre minuter (båda nätterna), vraket fyra gånger på en timme (båda), radions upp efter dykningen undan radarn, och en jagare utan råd i en minut.
- **Uppdragen gör inte båten mer utsatt** (24 par per uppdrag, ja-boten i krig, natten 31 december; förlorade med uppdraget mot utan): fyrarna 1 mot 2, inspelningen 0 mot 2, Svansen 1 mot 0, duellen, jagad,
  linjen och råken 0 mot 0. Ingen skillnad är större än slumpen, någon av de sju nätterna. Frakten i kris gick inte att ge i något av de 24 paren, så den är inte mätt.
- **Det besättningen sade mot facit** (samma natt, 264 spel i haven): avståndet grovt fel i 62,6 % av de dåliga lösningarna, 28,7 % av de osäkra, 5,2 % av de goda och 1,6 % av de säkra. Kvaliteten betyder alltså något.
  I de 168 uppdragsspelen är goda och säkra sämre: 13,0 % och 9,6 % grovt fel. Skillnaden mellan säker och god kan vara slump i båda. Inget hot som gick att höra missades (986 och 672 möten).
- **Kalibreringen, två söndagar (20 och 27 december): som baslinjen.** Inget utfall hade flyttat sig oavsiktligt. Utfallen per scenario står i `kalibrering/baslinje.json`.
- **Testerna, tio nätter (22–31 december): åtta gröna.** 25 december föll `e2e/flytt.spec.ts:23` i WebKit, 30 december `npm run check` på en timer som `test/kamrat.test.ts` lämnat efter sig. Båda var gröna natten efter,
  den senare på samma commit, och står i `docs/TODO.md`.
- **GitHub startade körningarna sent:** omkring sex till sju och en halv timme efter schemat.
- **Var:** `.github/workflows/tester.yml`, `tests/test_urval.py`, `docs/TODO.md`, `docs/ARBETSSATT.md`. Loggarna är källan; GitHub tar bort dem efter en tid, och nätternas spel (`del-*`) efter fjorton dygn.

<!-- 2026-12-29-anfallet-nar-malet-ar-tvars.md -->
## 2026-12-29 – En anfallsorder när målet just är tvärs är skjutläget, inte en jakt ikapp

- **I spelet:** ligger vi i skjutläget med konvojen tvärs och kaptenen beordrar `anfall S-x` igen, svarar navigatören "Kapten, vi är i skjutläge.
  Konvojen är tvärs nu, vi ligger 1,8 sjömil om babord om …". Förut räknade han fram ett nytt skjutläge framför konvojen: "I 3 knop hinner vi inte.
  I 14 knop är vi i skjutläge om 57 minuter, kurs 062" och "Föreslår fart 14 för att hinna till skjutläget", en minut efter att kaptenen följt
  hans "fart 3, tyst medan de kommer", och en och en halv minut senare "konvojen har redan passerat oss".
- **Orsaken:** `_attack_step` (`sim/stations/navigation/steering.py`) hade en lucka mellan "i skjutläge" (målet tvärs om 0–8 min) och "passerat"
  (vi mer än 0,3 sjömil bakom, `ATTACK_PASSED_NM`). I luckan, en dryg minut för en konvoj i 16 knop, gick en ny order vidare till `approach`, som
  la skjutläget framför ett mål som redan var förbi tvärs. Rådet om farten är ett följdråd på kaptenens egen order (`Level.ORDER`), så regeln om
  att stå fast (`sim/advice.py`, c) prövade det inte.
- **Regeln:** vid ordern (också ett ja till navigatörens `anfall S-x`) räknas målet som tvärs nu när det är förbi tvärs med mindre än
  `ATTACK_PASSED_NM` och vi ligger inom 2,5 sjömil från dess väg: `nav.attack.arrived` med `abeam`, styruppdraget slutar och anfallet räknas som
  pågående (`attack_pending`), men kortare än de fem minuter som följer på ett vanligt skjutläge: tiden räknas från när målet var tvärs, så i
  16 knop är det upp till 67 s kortare, och mot ett mål under cirka 3,6 knop kan det vara över redan när rapporten sägs (motgranskningen). Då föreslås inte fart 3 ("tyst medan de kommer"), men skjutdjupet om vi
  ligger djupare än torpederna går ut. Stegen var 30:e sekund på väg mot skjutläget är orörda. Ingen ny fras: "tvärs nu" i den som fanns (svenska,
  engelska "abeam now", ryska).
- **Var:** `sim/stations/navigation/steering.py` (`_attack_step`), `sim/stations/navigation/phrases.py`, `sim/en/fras_navigation.py`,
  `tests/test_zigzag.py` (två nya test, fyra fall, alla faller utan rättningen), `docs/system/scenarier.md` (Anfall).
- **Fyndet:** provköraren på grenen `larm-362` (frö 363 i övergångarna), larmet `råd_vänds` i "anfall norska krig framme ut 363", OWN37 20:20:03:
  `nav.suggest.attack_slow` (fart 13 ⇒ 3) och en minut senare `nav.suggest.attack_speed` "fart 14". Verktygsboten beordrar anfallet igen varannan
  minut när navigatören inte styr mot skjutläget, och 20:20:00 föll ordern i luckan.
- **Felet är äldre än grenen:** spelat om i en molnsession (Linux) gav spelet samma rapporter rad för rad och samma larm tre gånger på
  `origin/larm-362` och tre gånger på den utlagda `e2f73192`; ingen av grenens commits rör det. Att den utlagda versionen inte larmade i nattens
  körning (på en Mac) säger alltså inget om grenen. Varför den inte larmade är inte belagt: förklaringen som stod här, att spelet går en annan väg
  på en Mac, stämde inte i motgranskningen, där samma spel på den här Macen gav samma larm på samma sekund som i molnsessionen (övergångarna ut och
  vila går annars inte alltid att spela om lika, `docs/TODO.md`).
- **Mätt** (molnsession, Linux, före är `origin/larm-362`, efter med rättningen, samma frön): spelet där felet hittades ger samma rapporter fram
  till ordern 20:20:00 och sedan "vi är i skjutläge. Konvojen är tvärs nu", inget råd om farten, och larmet är borta (inget nytt). Verktygsboten i
  krig, 9 h, Karibien och Norska havet frö 1–8 (16 spel, 144 h, med `HavsOrakel`): sänkta 0 ⇒ 0, avgjorda anfall 4 missade ⇒ 4 missade, förlorade
  båtar 0 ⇒ 0, jagad 3 544 ⇒ 3 544 min, larm 4 ⇒ samma 4 (`säker_men_fel`); raderna är lika, för ordern föll aldrig i luckan där (ett spel av 16
  nådde ett skjutläge). Anfallets övergångar i Norska havet i krig, frö 1–4 (framme och svar med hytten och ut: 4 stammar, 16 övergångar, 3 skott):
  samma rapporter rad för rad och samma två larm (båda kända). Fingeravtrycket är oförändrat. Rättningen bärs av proven, inte av mätningen:
  läget är sällsynt, och inget av de 36 jämförda spelen utom det hittade kom dit.
- **Kvar:** en order i samma lucka när vi ligger mer än 2,5 sjömil från målets väg räknar fortfarande fram ett skjutläge framför målet (inte sett
  i något spel). Träffar gick inte att mäta: ingen bot sänkte något på någon sida.
- **Motgranskat (samma dag, på Mac; rättningen höll, inget rättat):** fyndets spel spelat om före (41ded1c7) och efter: larmet `råd_vänds`
  20:20:03 finns före och är borta efter, inga nya. Åtta nya frön (364–371, framme och svar med ut och hytten, 32 övergångar per sida): sju lika i
  navigatörens anfallsrapporter, utfall och larm; frö 370 föll i luckan en gång till (före "I 9 knop är vi i skjutläge om 46 minuter, kurs 054.
  Det kräver turbinen" två minuter efter "tvärs om ungefär 2 minuter" och sedan 25 minuter tyst efter konvojen; efter "Konvojen är tvärs nu, vi
  ligger 2,1 sjömil om styrbord"). Tvingad order i 51 lägen: före och efter skiljer bara i luckan. De fyra nya testfallen faller utan rättningen.
  Inte prövat: konvojscenariot, Karibien, skjutboten, ett ensamt mål på TMA-lösning, och om ett skott från "tvärs nu" träffar. Fyra anteckningar
  står i `docs/TODO.md` (Utreda): anfallet pågår kortare i luckan, "tvärs nu" nästan i kölvattnet, den korta framryckningen som föll bort när vi
  är snabbare än målet, och jakten ikapp långt efter passagen när baskursen inte är känd.

<!-- 2026-12-29-fler-skador-hogst-tre-ganger-i-minuten.md -->
## 2026-12-29 – "Fler skador" ropas högst tre gånger i minuten

- **I spelet:** under ett sjunkbombsanfall säger maskin skadorna efter haverilarmet som "Fler skador!", en läcka eller en svår skada redan 10 sekunder
  efter raden före. Efter tre sådana rader väntar den fjärde tills en dryg minut gått sedan den första av dem (65 s), också när den bär en läcka, och
  säger då allt som kommit under tiden på en rad. Ingen skada blir osagd, de två första läckorna i ett anfall sägs lika fort som förut, och ingen ny
  fras.
- **Felet:** sedan haverilarmet ropas en gång per anfall och läckan fick den korta väntan (2026-12-28) kunde raden komma var 10:e sekund så länge
  bomberna föll. I Clyde i krig (två båtar, frö 1) ropades "Fler skador!" 21:49:08, 21:49:17, 21:49:49 och 21:49:59: fyra larm på 51 sekunder, det
  sista 10 sekunder efter det tredje. Varje rad bar nya skador, men det fjärde ropet på en minut är tjat medan kaptenen undviker, och det han behöver
  av det (vatten kommer in, skotten är stängda) har han då redan hört två gånger.
- **Valet:** raderna glesas i stället för att oraklets `upprepar` lärs att rader med olika innehåll inte är upprepning. Larmet mäter rop per minut,
  och raden är ett larm med ljud (`alarm=True`): ett undantag hade gömt just det handprovet 2026-12-20 klagade på (12 skadelarm på en minut). Kostnaden
  är att en läcka efter den tredje raden kan vänta längre än de ~12 s granskningen krävde (se Mätt).
- **Var:** `EngineeringStation.update` och `_say_damage_batch` (`sim/stations/engineering.py`): `damage_more_ts` minns de tre senaste raderna,
  `DAMAGE_MORE_N` 3 och `DAMAGE_MORE_PER_S` 65 (65 och inte 60 för att raderna sägs 0–2 s olika fort, `CrewMember.report_delay`). Klassvärde, så
  äldre sparfiler läses utan migrering. `tests/test_damage.py` (ett nytt test, som faller utan rättningen). Regeln står i `docs/system/besattning.md`
  och siffrorna i `kalibrering/README.md`. `Game`, `World` och oraklet är orörda.
- **Fyndet:** provköraren 2026-12-28 på grenen (`skytt.py haven läge=fullt`, "clyde krig borta 1"): `upprepar` (damage.more 4 gånger på 51 s).
- **Mätt** (molnsession, Linux, samma frön före och efter, sanningens skador antecknade ur `OwnShip.alert`): fyndets spel (6 h): larmet borta och
  inget nytt, 3 haverilarm och 5 "Fler skador" före och efter, 10 av 10 skador sagda, den fjärde raden sagd 21:50:10 i stället för 21:49:55 (läckan på den
  väntade 15 s mot 0, en lätt skada 21 s mot 6), ingen båt förlorad. Clyde krig frö 18–31 (två båtar, ja-boten, 3 h): alla 14 spelen lika i allt
  (utfall, oraklets tre larm, och alla 54 skaderaderna på samma sekund): haverilarm 29, "Fler skador" 25, 57 sagda av 62 sanna, tre båtar förlorade,
  längsta väntan för en läcka 10 s, tätast 3 rader på 60 s. Jagad med nej-boten frö 40–55 (`skytt.run_pair`, 4 h, 16 spel): också lika i allt, alla 154 skaderaderna på samma sekund: haverilarm 105, "Fler skador" 49, 175 sagda av 176 sanna, sex båtar förlorade, längsta väntan för en läcka 10 s, tätast 2 rader på 60 s, ett larm av oraklet (samma).
- **Inte mätt:** inget av de 30 andra spelen hade ett anfall med fyra rader inom 65 s, så väntan för en läcka efter den tredje raden är bara sedd i
  fyndets spel (15 s); i värsta fall är den 47 s till dess raden sägs (tre rader på 20 s och en läcka strax efter den tredje: regeln räknar från
  när raderna sägs, 45 s, och besättningens 0–2 s kommer ovanpå).
- **Motgranskat (samma dag, på Mac; rättningen höll, inget rättat):** i konstruerade mönster på den riktiga stationen sägs aldrig fler än tre rader
  på 60 s (150 slumpade mönster, 1 214 läckor och svåra skador: tätast 3, förut 6), ingen skada blir osagd medan båten lever, och sparning mitt i en
  serie ger samma rader på samma sekund. Värsta väntan för en läcka eller svår skada är 47 s (förut 13–14 s; 995 av de 1 214 väntade under 10 s, 7 mer
  än 40 s). I 88 nya spel (Clyde krig frö 100–131 och 200–213, Karibien krig frö 200–205, jagad med nej-boten frö 100–135) höll regeln aldrig en
  rad: längsta väntan för en läcka 10 s, tätast 3 rader på 60 s, så hur ofta en läcka får vänta i ett verkligt spel är fortfarande inte mätt.
  Priset som inte stod här förut: sänks båten medan raden väntar sägs den aldrig, och det fönstret är nu upp till 47 s mot cirka 13 (läcka 31 s
  efter haverilarmet, sänkt 39 s senare: osagd nu, sagd förut). Under ihållande beskjutning blir rytmen tre rader med 10 s mellan och sedan cirka
  44 s tystnad, om och om. Båda står i `docs/TODO.md`.

<!-- 2026-12-29-sonar-soker-inte-upp-en-som-haft-oss.md -->
## 2026-12-29 – Sonar söker inte upp en kontakt som haft oss

- **I spelet:** har sonar sagt "Pingtakten från S-5 har ökat kraftigt. De har troligen kontakt med oss!" ber den inte senare om en gir för att höra
  S-5 igen ("S-5 ligger akterut nu … Föreslår kurs 056, så hör vi den igen"), vad S-5 än hunnit klassas som. Förut gick det bara på klassningen
  (jagare, eskort, patrullbåt, ubåt), och en pingande jagare som bara hunnit bli "ytfartyg" söktes upp fem minuter efter att vi skakat av oss den.
  Kaptenens beslut 2026-12-29: rätta smalt, på det besättningen redan sagt. Ingen ny rapport, order eller fras.
- **Regeln:** en rad i slingan i `baffles._astern_lost_watch`, efter `_dangerous`: `if tr.designation in self.hunting_pingers(since=0): continue`.
  `SonarRoom.hunting_pingers` är sonarrummets eget minne av vilka den sagt har oss (`_pings[…]["hunt_t"]`, satt raden före rapporten), byggt bara av
  det sonar hört; förut frågade bara radion. Den räknar också en pingare som sonar släppt beteckningen på (`was`). Utan tidsfönster: `hunt_t` är
  jaktens början och flyttas inte per ping, så ett fönster hade missat den längsta jakten, och "nyss" ges redan av rådets egna 30 minuter
  (`ASTERN_LOST_S`). Klassningen, `_dangerous`, `Knowledge`, `Game` och `World` är orörda; inget nytt sparat fält, ingen migrering.
- **Motgranskat (samma dag):** först frågades minnet bara från det att vi fick kontakten (`since=tr.first_t`). Det släppte igenom pingaren som hade oss
  *innan* vi hörde maskinerna: sonar säger "Pingtakten har ökat kraftigt. De har troligen kontakt med oss!" utan namn, och när maskinerna hörs byter
  `_on_sound` nyckel på samma post ("samma pingare, nu identifierad"), så att `hunt_t` ligger före spårets `first_t`. När takten gått ned sade sonar
  "Pingtakten från S-9 har minskat igen" och bad sedan om giren mot S-9. Det är enda sättet att få den ordningen (en ping bär beteckning bara medan
  spåret hålls, och beteckningar återanvänds inte), så minnet frågas nu utan nedre gräns (`since=0`). Granskaren visade det i kod genom den riktiga
  `_on_sound`; i spel är det inte sett (0 av 96 råd i granskarens 121 spel gällde en sådan post). Testet som låste det gamla beteendet är vänt
  (`test_a_hunt_before_we_got_the_contact_was_the_same_pinger`), kedjan genom `_on_sound` har fått ordningen ping före maskiner, och oraklet räknar
  också `sonar.ping.slow` med beteckning som "sagt har oss" (den sägs bara om en jakt på oss).
  Granskarens spel spelade om före och efter (Mac, två åt gången): övergången frakt karibien kris råd vila frö 363–365 ger samma utfall, minuter
  och larm (363: fortfarande ingen gir mot S-5), och frakt karibien kris med två ja-botar frö 500–503 (fyra timmar) samma rapporter sekund för
  sekund (samma kontrollsumma, 11 girar, ingen mot en som haft oss). Ändringen syns alltså bara i testerna; vad den är värd i spel är inte mätt.
- **Motgranskat en gång till (samma dag, på Mac; inget rättat, förs in som luckor):** "utan tidsfönster" gäller bara så länge sonar minns vem
  pingaren var. Har sonar släppt beteckningen (`_forget_names`, 900 s utan maskiner) och pingarna sedan tiger i över 900 s stryker `_on_sound`
  `was` vid nästa ping (grenen `fresh`), och detsamma händer om en namnlös ping knyts till posten medan den gamla kontakten hålls: då ges giren
  igen. Visat i kod genom den riktiga `_on_sound` (S-9 med `hunt_t` blir `okänd1` med `was`, tusen sekunders paus, ny ping, och 30 s senare "S-9
  ligger akterut nu … Föreslår kurs 270"), inte sett i spel: kontakten måste höras igen och tappas akterut utan att pinga med namn däremellan.
  Docstringen i `sim/stations/baffles.py` säger fortfarande "hur länge sedan det än var". Oraklets `söker_upp_jägaren` ser inte den luckan (där
  sägs "har oss" utan namn). Det som höll: 96 scenariospel och 16 Karibien-spel i trädet före och 9 övergångar på HEAD (frö 364–372) utan ett
  spel där giren uteblir för en kontakt boten behövde eller där ett annat råd vänder ett följt, och utan larm; övningens bevakningsfartyg och
  uppdragens stora fartyg pingar aldrig (bara `sim/enemy.py` sänder "ping") och kan inte tystas; en ping som gällde kamraten tystar bara giren mot
  pingaren själv; sparning och laddning håller (0 råd efter laddning); en sjunken kontakt stoppas redan av `tr.sunk`.
- **Oraklet:** nytt larm `söker_upp_jägaren` i `Orakel` (alla scenarier och haven): `sonar.suggest.astern_lost` om en kontakt som tidigare fått
  `sonar.ping.fast` med samma beteckning. Fyndet lästes i ett spel utan larm; nu larmar det. Bara på rapporterna, så det ser samma lucka som sonar.
- **Var:** `sim/stations/baffles.py` (villkoret, docstringen), `sim/stations/sonar_room.py` (bara docstringen), `kalibrering/orakel.py`.
  `tests/test_baffles_everywhere.py` (åtta nya test; fem faller utan rättningen, bland dem hela kedjan genom `_on_sound` med namn, utan namn och med
  namnet först efter larmet, och tre vaktar att rådet står kvar: "ytfartyg" utan ping, en pingare som aldrig haft oss, en annan kontakt och en
  namnlös pingare som haft oss), `tests/test_orakel.py` (tre nya, fem fall). `docs/system/scenarier.md` (Tappad akterut), `docs/system/besattning.md`, `kalibrering/README.md`,
  `docs/TODO.md` (fyndets rad struken, luckorna inskrivna).
- **Fyndet:** övergången frakt karibien kris råd vila 363, båt 2 (`docs/TODO.md`, "pingar starkt"). Spelat om först: rapporten 07:35:39 lyder
  "Pingtakten från S-5 har ökat kraftigt. De har troligen kontakt med oss! Maskinerna på S-5 hör vi inte, bara pingarna.", pingaren står i sonars
  minne under nyckeln "S-5" med `hunt_t` 4775 (kontakten från 4429), och `hunting_pingers` ger S-5 och S-6 när rådet ges 07:42:04. Det smala
  villkoret räcker alltså för fyndet.
- **Mätt** (Mac, högst två spel åt gången, samma frön före och efter; före = 34284d8f):
  - *Fyndets spel, båt 2.* Före: giren mot S-5 07:42:04 (kurs 056), "S-5 hörs igen" 07:50:25, kursen mot fraktfartyget 07:50:34 (3,9 sjömil bort),
    de har oss igen 07:55:32. Efter: ingen gir mot S-5 i hela spelet (1 ⇒ 0), men 07:46:03 kommer sonars vanliga lyssning akterut ("Vi har gått
    rakt i 12 minuter … Föreslår kurs 296 och fart 4"), "S-6 (156) och S-5 (157) hörs igen" 07:48:08, kursen mot fraktfartyget 07:49:34
    (4,5 sjömil bort), de har oss igen 07:59:37, fyra minuter senare än förut. Samma utfall (pågår, 175 min), inget larm, ingen båt förlorad på
    någon sida. Resten av spelet går olika: "De har troligen kontakt med oss" 5 gånger på båda sidor för båt 2, vakthavandes råd undan 2 ⇒ 6
    (efter rättningen doppar en helikopter 08:19–08:52). Ett spel: det säger inte om båten klarar sig bättre eller sämre.
  - *Övningen, ja-boten, frö 0–7.* ovning 8 av 8 klara ⇒ 8 av 8, ovning-kort 7 av 8 ⇒ 7 av 8 (frö 6 `patrol_end` på båda sidor), samma minuter, och
    giren mot bevakningsfartyget ges lika ofta (13 ⇒ 13 i vardera). Övningens fartyg får aldrig "De har troligen kontakt med oss" (0 i 16 spel),
    så rådet som giren kom till för rörs inte.
  - *Spel med pingare, ja-boten, frö 0–7:* jagad, konvoj, krig-kort och kuba (32 spel), med övningen 48 spel: alla lika rapport för rapport före och
    efter (samma rapporttyper i samma sekund, samma utfall och minuter). Giren 43 ⇒ 43, "De har troligen kontakt med oss" 51 ⇒ 51.
  - *Hur ofta villkoret slår till,* räknat i trädet före (rådet givet om en kontakt som sonar då sagt haft oss): 0 av 73 råd i 116 spel med ja-boten
    (de 48 ovan och konvoj och kuba frö 8–15, konvoj-kort, konvoj-mot, kuba-kort, jagad-kort och sundet-in frö 0–7, clyde, sundet och krig frö 0–3;
    143 "De har troligen kontakt med oss", 119 med beteckning), och 0 av 15 råd i 8 spel frakt karibien kris med två ja-botar (frö 440–447, fyra
    timmar; 54 sådana rapporter, 22 med beteckning). I två konvojspel (frö 4 och 10) gavs giren om en kontakt som *senare* fick oss: den giren
    står kvar. Där villkoret aldrig slår till är spelet oförändrat (det drar ingen slump och sätter inget).
  - `kontroll.py` (hela, passiva boten och ja-boten, 22 scenarier, två processer, 76 min på Mac): "som baslinjen", inget flyttat. Baslinjen är
    inte sparad om. (ovning ja 8 av 8 klara, ovning-kort ja 7 av 8: inom gränsen mot baslinjens 8, och lika före och efter den här ändringen.)
  - *Oraklets larm på fyndet:* det nya oraklet på koden före rättningen ger i fyndets spel "söker_upp_jägaren 07:42:04 OWN2: sonar ber om
    'kurs 056' för att höra S-5 igen, som den 07:35:39 sade har oss". Efter rättningen ges ingen sådan gir i spelet, så det har inget att larma på.
- **Inte visat:** rättningen är sällsynt. Av 125 spel nådde bara fyndets eget villkoret, så mätningen visar att inget annat flyttade, inte vad den
  uteblivna giren är värd. Mätt på Mac; siffrorna jämförs inte med Actions. Provköraren (`matning_ci.py haven`) är inte körd (lastgränsen på
  datorn): kör den i Actions. Fingeravtrycket flyttade inte, vilket är väntat och bara visar att inget annat rördes.
- **Luckor som står kvar** (`docs/TODO.md`): en pingare som aldrig fick namn (i Karibien bar 22 av 54 sådana rapporter beteckningen), doppsonar
  och bojar, "nyss gått undan för" utan ping, ingen tidsgräns (en som en gång haft oss söks aldrig upp av det rådet, också om pingen gällde
  kamraten eller om den är uppdragets mål), och sonars vanliga lyssning akterut, som i fyndets spel lade samma jagare ur sektorn fyra minuter
  senare.

<!-- 2026-12-29-still-under-isen-efter-lost-uppgift.md -->
## 2026-12-29 – Still under isen efter löst uppgift: navigatören föreslår farten utan den lösta platsen

- **I spelet:** ligger båten still under isen efter att uppgiften är löst säger navigatören "Vi ligger still under isen. Föreslår fart 5" (fart 3
  grundare än 45 m). På grenen sa han ingenting: båten blev liggande på 60 m i över en timme fast kaptenen sa ja till allt. På den utlagda versionen
  kom rådet, men med vägen till den lösta platsen ("kurs mot råkplatsen 1, 4,5 sjömil i 222, fart 5"), som var larmet `råd_om_slut`.
- **Orsaken, bekräftad i omspelningen:** `_still_watch` (`sim/stations/navigation/ice.py`) byggde ordern "kurs mot råkplatsen 1, fart 5" så länge
  `Knowledge.task_place` stod kvar, och den står kvar på kortet efter "Uppgiften är löst". Sedan 2026-12-28 får varje råd som börjar med kursen mot
  en löst uppgifts plats navigatörens eget veto (`_task_course_vetoed`). Rådet gjordes om i varje tick och fick vetot varje gång (nord3 fred ja 2:
  från 22.45.28 och så länge omspelningen följdes, till 23.54; `_task_order` ("råkplatsen 1", 90), `order_tasks_t` 3920). Samma sekund i samma spel på den utlagda koden: rådet
  sades 22.45.31 med platsen.
- **Rättningen:** `_still_watch` frågar `_task_over` innan platsen tas med. Är uppgiften löst, bruten eller ersatt av en utan plats ges rådet som när
  ingen uppgift finns: bara farten. Vetot är orört, så vägen mot en löst plats kommer inte tillbaka. Ingen ny fras (`nav.suggest.still` hade redan
  formen utan plats), `Game` och `World` orörda.
- **En följd att känna till:** nära en plats (inom `STILL_NEAR_NM`) föreslogs förut "fart 3" utan kurs också efter att uppgiften var löst, eftersom
  platsen räknades som uppgiftens. Nu räknas den inte, och rådet är "fart 5" på djupet som utan uppgift (nord3 kris ja 1, krig ja 1, råken krig ja 8).
- **Var:** `sim/stations/navigation/ice.py` (`_still_watch`). `tests/test_barents_uppdrag.py`
  (`test_a_boat_lying_still_under_the_ice_after_a_solved_task_is_offered_the_speed_alone`, faller utan rättningen: inget råd alls).
  `docs/system/scenarier.md` (Vidare ur råken), `docs/system/besattning.md` (*Vägen hör till sin order*).
- **Fyndet:** provköraren på grenen larm-362 (`.matning/larm-362-fullt/rapport.txt`), larmet `stilla` i "nord3 fred ja 2" och "råken krig ja 9":
  "still på 60 m i 10 min, beordrad fart 0, uppdrag patrull".
- **Mätt** (på en Mac, `skytt._job` med ja-boten, ett spel i taget per sida, samma frön före och efter; före är grenen utan rättningen):
  - De två spelen: före larmet `stilla` i båda (22.51.50 och 22.00.30); efter inget larm, rådet "fart 5" 22.45.31 respektive 21.47.04, ja-boten
    svarar och båten går vidare. Råken krig ja 9 på den utlagda koden: "kurs mot råkplatsen 1, fart 5" 21.47.04.
  - 28 andra spel under isen, 4 timmar var: nord3 i fred, kris och krig frö 1 och 3–9 (fred), 1–3 och 6–9 (kris, krig), och uppdraget råken i krig
    frö 1–4, 8 och 10 (med och utan uppdraget). 22 är lika rapport för rapport (kontrollsumma), 6 skiljer: i tre kommer rådet där inget sades förut ("fart 5" i
    nord3 fred 4 och 5, "fart 3" i råken 10), i ett är "fart 3" nu "fart 5" (råken 8), och i två sägs still-rådet färre gånger (kris ja 1:
    två blev ett, krig ja 1: tre blev två). Ingen båt förlorad och inget larm från oraklet på någon sida i de 28, och 28 klara uppgifter på båda.
    Rapporterna är 6537 före och 6516 efter.

<!-- 2026-12-29-tappad-akterut-och-fraktfartyget.md -->
## 2026-12-29 – Kursen mot fraktfartyget väntar på giren mot en kontakt som tappats akterut

- **I spelet:** har kaptenen sagt ja till sonars "S-5 ligger akterut nu … Föreslår kurs 056, så hör vi den igen" ger vakthavande inte kursen mot
  fraktfartyget förrän sonar hört kontakten igen, och högst tio minuter efter jaet. Förut kom "Vi avbryter lyssnandet akterut … Föreslår kurs 344,
  fart 5" tre minuter och fyrtio sekunder efter jaet, två och en halv minut in på den nya kursen, innan giren gett något. När kontakten hörs igen
  kommer kursen dit utan orden om att lyssnandet avbryts: det är gjort. Sonars råd, orderna och fraserna är desamma.
- **Regeln:** `freighter._sonar_listens` gäller nu också giren mot en tappad kontakt (`ASTERN_LOST`): den pågår så länge rådet står bland de följda
  (`Game.followed`, kursen), är yngre än `advice.HOLD_S` och kontakten inte är hållen eller har fått en bäring sedan jaet (`_heard_since`; en kontakt
  plottet strukit väntar ingen på). Rådet om kursen anger giren som steget före (`follows`), så det bryter inget när det väl ges. `Game`, `World`,
  `sim/advice.py` och `baffles.py` är orörda.
- **Oraklet:** larmet `råd_vänds` var sant, en vändning mitt under lyssningen, och står kvar för den. Det som är nytt i spelet, kursen mot
  fraktfartyget strax efter "S-5 hörs igen", är nästa steg: `HavsOrakel` minns sonars senaste gir mot en tappad kontakt (`lost_astern`) och när
  varje kontakt senast sades höras igen (`heard_again`), och paret är planerat bara när just den kontakten hörts igen sedan just den giren följdes
  (`HEARD_AGAIN`, prövat i `_elsewhere`; för två givna råd också att giren följdes, `given`). En annan kontakt, eller ett besked från före giren,
  räknas inte.
- **Var:** `sim/stations/freighter.py`, `kalibrering/orakel.py`. `tests/test_utl18_raden.py` (två nya test, som faller utan rättningen),
  `tests/test_orakel.py` (två nya, fem fall). `docs/system/besattning.md` (Rådens ordning d), `docs/system/scenarier.md`, `kalibrering/README.md`.
- **Fyndet:** den fulla provkörningen på grenen `larm-362` (frö 363 i övergångarna), larm `råd_vänds`: "OWN2: sonar.suggest.astern_lost (kurs 356 ⇒
  56), 3 min senare off.suggest.freight_course 'kurs 344, fart 5'". Spelet är övergången frakt karibien kris råd vila 363, kamratens båt (båt 2,
  ja-boten), kl. 07:42:04–07:46:04; inte "karibien fred borta 2", som spelat om här går utan larm. Sonar hade inte sagt något mellan giren och
  kursen: S-5 hördes igen först 07:53:26.
- **Mätt** (i en molnsession, Linux, två spel åt gången, samma frön före och efter): larmspelet 1 larm ⇒ 0: giren följs 07:42:24, "S-5 hörs igen,
  bäring 172" 07:50:25, och 07:50:34 "Fraktfartyget bör vara cirka 3,9 sjömil bort i bäring 012. Föreslår kurs 299, fart 5", utan "Vi avbryter".
  18 spel i Karibien på sex timmar (fred och kris, ja-boten, stavfel och två båtar, frö 1–3): alla lika spel för spel, 0 larm ⇒ 0, ingen båt
  förlorad (0 ⇒ 0), 3 klara uppgifter ⇒ 3, 105 490 s som jagad och 811 råd på båda sidor (måtten finns för de 12 spelen med en båt). 65
  övergångar med fraktuppdraget i kris (frö 361, 362, 364, 365, alla skeden och sätt): samma utfall, samma minuter och samma två äldre larm på
  båda sidor (`samma_råd` på `trim.heave` frö 362, `råd_vänds` `off.suggest.down` och `radio.suggest.air_clear` frö 365; inte det här stegets).
- **Inte visat:** följden är sällsynt. Bara larmspelet nådde den; i de 83 andra spelen ändrades ingenting, så de visar att inget annat flyttade,
  inte vad väntan kostar uppdraget. I larmspelet gick fraktfartyget från 5,2 till 3,9 sjömil under väntan, och jagarna hade båten igen 07:55:33 i
  båda fallen. Fraktuppdraget efter staben (`skytt.py haven uppdrag=frakt`, frö 1–8) gick inte att ge, som förut (`docs/TODO.md`). Fallet där
  kontakten aldrig hörs igen (kursen efter tio minuter) är bara prövat i test.
- **Sett på vägen:** kontakten sonar ville höra igen var en pingande jagare som bara var klassad "ytfartyg", fem minuter efter att vi skakat av
  oss den. Det är `baffles._dangerous`, och står i `docs/TODO.md` (Utreda); inte rättat här.
- **Motgranskat och rättat (samma dag, tre fynd, alla tre stämde):**
  - *Väntan kostade uppdraget.* Frakt karibien kris frö 443 (två ja-botar, fem timmar): giren mot S-10 följs 08:22:55, fraktfartyget S-1 hörs igen
    08:24:40, 2,3 sjömil bort och på väg ifrån oss, och kursen dit hölls i 545 s. Den kom aldrig, och fraktfartyget missades; före steget
    fotograferades det 08:44:42. Nu väntar kursen inte när vägen dit är en upphinnare (fortare än tyst fart, `way[1] > APPROACH_KN[0]`): uppdraget
    går före att veta mer. Giren är då inte steget före utan bryts, och rådet säger varför med sitt eget skäl (`data["news"]`, `freighter.AWAY`,
    `phrases.WHY["away"]`): "Kapten, vakthavande. Fraktfartyget går ifrån oss. Fraktfartyget är S-1 cirka 2,3 sjömil bort i bäring 124. Föreslår
    kurs 059, fart 12, så hinner vi ikapp det." Mötet i tyst fart väntar som i steget, och blir det under väntan en upphinnare kommer kursen då.
    Oraklet larmar inte på ett råd som säger sitt skäl (`change.why`).
  - *Kursen kom före "S-5 hörs igen".* `_heard_since` slog om vid detektionen, men sonar samlar raden i tjugo sekunder (`LOST_BATCH_S`). Nu väntar
    kursen tills raden är sagd (`SonarRoom.regain_unsaid`, en ny liten metod som läser `_regained_batch`).
  - *Oraklets undantag var för snävt.* `HEARD_AGAIN` räknar nu också den samlade raden (`sonar.regained.many`, `data["contacts"]`) och "Konvojen
    hörs igen" (`sonar.convoy.regained`: dem av konvojens fartyg som hörs just då, ur plottets konvoj; `HavsOrakel._heard`).
  - **Var:** `sim/stations/freighter.py`, `sim/stations/sonar_room.py` (metoden), `sim/phrases.py` och `sim/en/fras_allmant.py` (skälet, på
    svenska, ryska och engelska), `kalibrering/orakel.py`. `tests/test_utl18_raden.py` (två nya test), `tests/test_orakel.py` (fyra nya fall);
    alla faller utan rättningen. `Game`, `World` och `sim/advice.py` är orörda.
  - **Spelat om** (Mac, ett spel i taget): frö 443 är nu lika med spelet före steget rad för rad, utom orden i rådet 08:26:32 ("Fraktfartyget
    går ifrån oss" i stället för "Vi avbryter lyssnandet akterut"), och fraktfartyget fotograferas 08:44:42. Larmspelet (övergången frakt
    karibien kris råd vila 363) som i steget: "S-5 hörs igen" 07:50:25, kursen 07:50:34, inget larm. Tvingat genom spelet med oraklet
    (granskarens `tvinga.py`): kontakten hörd 14, 20 och 26 s in i vakthavandes halvminut ger "hörs igen" först och kursen sedan, 0 larm (förut
    kursen nio sekunder före och larm `råd_vänds`); den samlade raden 0 larm (förut 1); en upphinnare under giren ger kursen efter två minuter
    (`advice.APART_S`) med skälet, 0 larm.
  - **Inte visat:** hur ofta en upphinnare möter giren är inte mätt (ett spel av 47 hos granskaren). Konvojens rad är bara prövad i test, inte
    spelad. Två kanter står i `docs/TODO.md`: en kontakt som hörs och tappas igen innan sonar hunnit säga det, och "Vi hör N av M" om konvojen.

<!-- 2026-12-28-efter-lyssningen-akterut.md -->
## 2026-12-28 – Efter lyssningen akterut är kursen mot fraktfartyget nästa steg

- **I spelet:** när sonar lyssnat klart akterut och sagt "Akterut är tomt, ingenting i kölvattnet" ger vakthavande kursen mot fraktfartyget utan
  att säga "Vi avbryter lyssnandet akterut". Förut kom de orden nio sekunder efter sonars besked, fast lyssningen just var gjord. Bryter rådet
  något annat som kaptenen följt (smygmotorn: "Vi avbryter smygandet") sägs det som förut. Inget annat ändras: samma råd, samma order, samma tid.
- **Regeln:** giren står kvar bland de följda råden i tio minuter (`Game.followed`, `advice.HOLD_S`) också när lyssningen är klar. Vakthavandes
  råd anger nu sonars gir som steget före (`follows`, `freighter.ASTERN`), och ett råd som är nästa steg bryter inget (rådens ordning d). Det är
  rätt i alla lägen där rådet ges, för medan sonar lyssnar på kaptenens ja ges det inte alls (`_sonar_listens`). `Game`, `World` och
  `sim/advice.py` är orörda, ingen ny fras.
- **Oraklet:** provköraren larmade `råd_vänds` på följden sonars gir, "Akterut är tomt" och kursen mot fraktfartyget. Den är den avsedda sedan
  2026-12-27 (`baffles._freight_next`: sonar ber inte om den gamla kursen och farten när vakthavandes råd står på tur). `HavsOrakel` minns nu när
  sonar senast sade att det är tomt (`astern_clear_t`), och paret är planerat bara när det beskedet kommit efter att giren följdes
  (`LISTENED_ASTERN`, prövat i `_elsewhere`, för kursen och farten). Kursen mot fraktfartyget mitt under lyssningen larmar som förut, och ett
  "tomt" från en tidigare lyssning räknas inte.
- **Var:** `kalibrering/orakel.py`, `sim/stations/freighter.py`. `tests/test_orakel.py` (två nya test, tre fall), `tests/test_utl18_raden.py`
  (ett nytt, två fall). `docs/system/besattning.md` (Rådens ordning d), `docs/system/scenarier.md`, `kalibrering/README.md`.
- **Fyndet:** provköraren natten till 2026-12-28, två larm `råd_vänds`: "karibien fred stavfel 2" (14:44:32, kurs 0 ⇒ 60 och tre minuter senare
  "kurs 317, fart 5") och "karibien fred borta 2" (kurs 97 ⇒ 37 och "kurs 105, fart 8").
- **Mätt** (på en Mac, två spel åt gången, sex timmar per spel): de två spelen igen, utan larm och med orden rätta, och 22 andra spel i Karibien
  på samma frön före och efter: ja-boten och stavfel i fred och kris på frö 1–5 (frö 2 i fred med stavfel är larmspelet), och två båtar
  (`borta`) i fred frö 1 och kris frö 1–2. Alla 24 har samma utfall före och efter, ingen båt förlorad (0 ⇒ 0), och de 20 spelen med en båt har samma
  mått spel för spel: 185 430 s som jagad på båda sidor, 1 335 råd, 729 uppdragsråd, 4 klara uppgifter (spelen med två båtar ger bara utfall
  och larm). Larm 2 ⇒ 0, inget nytt.
- **Efter granskningen (2026-12-29):** undantaget i oraklet var för brett för `råd_mot_varandra`, där det första rådet i paret är det senast givna
  och inte det följda: en gammal följd gir och dess "tomt" (de står kvar tills något annat följs på axeln) ursäktade en ny gir som ingen svarat på
  och kursen mot fraktfartyget inom minuten, det som spelets spärrar (`_course_asked`, `freight_course_due`) ska hindra. Nu krävs att det följda
  rådet är giren, och för två givna råd att just den giren följdes (`given` i `_elsewhere`). Sett bara i oraklet, inte i spel; ett nytt test, två
  fall. Mätningen ovan visar mest att inget annat flyttade: följden själv är sällsynt (ett spel av granskarens 62 på nya frön nådde den, karibien
  fred stavfel frö 21) och vilar på de två larmspelen, testen och det spelet; i kris är den inte prövad efter staben (`docs/TODO.md`, Utreda).
  Spelat om med det snävare oraklet, två spel åt gången: karibien fred stavfel frö 2 (larmspelet) och frö 21 går följden utan larm och utan "Vi
  avbryter lyssnandet akterut", frö 10 och 23 utan larm. Ett annat, äldre fel sågs: "Vi avbryter smygandet" utan skäl (frö 8, i `docs/TODO.md`).

<!-- 2026-12-28-farten-efter-flytkabeln.md -->
## 2026-12-28 – Farten efter lyssningen akterut kommer tillbaka också när flytkabeln var ute

- **I spelet:** lyssnar sonar akterut i 4 knop medan båten går upp till flytkabelns djup för ett sambandstillfälle, ber sonar inte om den gamla
  farten förrän radion är klar. Den påminnelsen kom aldrig i två lägen, och båten blev liggande i 3–4 knop utan att någon sade något. Nu säger
  sonar "Vi lyssnar inte akterut längre. Föreslår fart 7 igen" några sekunder efter att radiogrammen tagits emot (den gamla farten, eller den
  högsta utan kavitation på djupet). Ingen ny fras, ingen ny order, och bara i världen ändras något (se granskningens rättelse nedan: den första versionen ändrade också scenarierna).
- **Felet, två vägar** (`sim/stations/baffles.py`):
  1. *Svansen frö 6:* med kabeln ute säger sonar "Akterut är tomt. Föreslår kurs 306 och fart 4 igen" (kursen tillbaka, farten som den är).
     Kaptenens ja till det rådet stod sedan bland de följda råden som ett råd om farten, och `_back_speed` tog det för "ett annat råd om farten
     har följts" (maskins eller vakthavandes): när radion var klar ströks påminnelsen. Nu räknas sonars egna råd (`OWN_SPEED`: giren och vägen
     tillbaka) inte som ett annat råd.
  2. *Jagad frö 17:* långvågen kom in stympad och radion bad om "fart 3" för kabeln. Påminnelsen ströks för att den beordrade farten inte längre
     var lyssningsfarten 4, och båten gick i 3 knop i en timme och tre kvart, till spelets slut. Nu är radions lägre fart för kabeln
     (`CABLE_SPEED`: `radio.garbled`, `radio.cable.fast`), följd sedan sonar bad om giren, också lyssningsfarten (`_still_slow`), och sonar minns
     det (`_back_low`) också när det följda rådet glömts efter tio minuter. Kaptenens egen lägre fart, en högre fart och andra råd om farten
     (maskins för kavitationen) stryker påminnelsen som förut, och ett nej likaså.
- **Granskningens tre vägar:** väg 2 (påminnelsen stryks i `_back_speed` och `_back_again`) gällde i båda spelen, efter väg 3 (kabeln ute: ingen
  fart, bara påminnelsen). Väg 1 (något nytt hört under lyssningen) gällde inte här. Båda larmen var äkta, oraklet är orört.
- **Var:** `sim/stations/baffles.py` (`_back_speed`, `_back_again`, `_still_slow`; `Game` och `World` orörda). `tests/test_farten_efter_lyssningen.py`
  (tre test, sex fall; tre faller utan rättningen). `docs/system/scenarier.md` (Lyssna akterut).
- **Fyndet:** provköraren natten till 2026-12-28, larmet `låg_fart_kvar` i "jagad krig ja 17" (fart 3) och "svansen krig ja 6" (fart 4).
- **Mätt** (på en Mac, två spel åt gången, samma frön före och efter): de två larmspelen igen, utan larm. Jagad frö 17: "Föreslår fart 7 igen"
  16:26:05, två sekunder efter radiogrammen (förut 3 knop till slutet 18:06); svansen frö 6: samma råd 22:43:05. Tiden i högst 4 knop utan jakt
  och på turbin: 103 ⇒ 99 min och 44 ⇒ 32 min (sonar ber senare om fart 4 för att höra, "Vi hör dåligt i 7 knop", och den farten är menad att stå
  kvar). Och 91 andra spel med ja-boten i krig: uppdragen jagad (frö 1–16, 18–36), svansen (frö 1–5, 7–36) och linjen (frö 1–12) från provkörarens
  sparade läge, fyra timmar med uppdraget, och haven Karibien, Norska havet och nord3 (frö 1–3, tre timmar). Alla 91 har samma rapporter före och
  efter, sekund för sekund. Med larmspelen, 93 spel: förlorade båtar 1 ⇒ 1, tid som jagad 292 260 s ⇒ 292 260 s, klara uppgifter 8 ⇒ 8, råd
  3 482 ⇒ 3 487, larm 4 ⇒ 2 (kvar på båda sidor: `samma_råd` om `trim.heave` och `säker_men_fel`, båda kända i `skytt.KNOWN`).
- **Vad mätningen inte visar:** läget är sällsynt (två av nattens 769 spel, inget av de 91 andra nådde det), så siffrorna säger mest att inget
  annat flyttade. Att farten tillbaka är rätt i själva läget vilar på de två spelen och testen.
- **Rättat efter granskningen (2026-12-29):** undantaget för radions fart i `_back_speed` gällde först överallt, men sonar väntar på radion bara i
  världen (`_cable_out`). I ett scenario bad sonar därför om den gamla farten medan kabeln var ute och radions "fart 3" just följts: "kurs 270 och
  fart 7 igen", kabeln drogs under, radion sade inget mer under fönstret och radiogrammen kom först på periskopdjup. Nu gäller undantaget bara i
  världen; i scenarierna säger sonar "kurs 270 och fart 3 igen" som före steget. Spelat om: karibien frö 2 med riktiga stationer och ja efter 20 s
  (kaptenen på djup 40 i 7 knop tio minuter före sambandstillfället, sonars gir ställd 30 s före fönstret): med felet "fart 7" 07:32:48 och
  radiogram 1–2 först 07:44:43 på periskopdjup; nu "fart 3" 07:32:48 och radiogrammen på långvåg 07:35:31, som före steget. Ett spel, och läget
  är framtvingat: testet (`test_in_a_scenario_the_radios_speed_stands_when_astern_is_clear`, två fall, faller utan rättningen) bär resten. I
  världen är koden densamma som i den första versionen, så de 93 spelen ovan är inte spelade om.
- **Kvar, antecknat i `docs/TODO.md`:** ett ja inom fem sekunder när radions "fart 3" följts före "Akterut är tomt" stryker påminnelsen, och den
  övergivna giren (kaptenen tog en annan kurs) frågar fortfarande bara efter fart 4.

<!-- 2026-12-28-haverilarmet-en-gang-per-anfall.md -->
## 2026-12-28 – Haverilarmet ropas inte om för varje skada i samma anfall

- **I spelet:** under ett sjunkbombsanfall ropar maskin "Avarijnaja trevoga!" en gång, vid den första skadan. Skadorna som följer medan anfallet
  pågår sägs som "Fler skador!" (avdelningarna, komponenterna, läckan, den svåraste graden): första gången 10 sekunder efter haverilarmet, sedan högst
  var 30:e sekund, en svår skada eller en läcka redan 10 sekunder efter raden före (sedan 2026-12-29 högst tre rader i minuten: den fjärde väntar). Först när en minut gått utan en ny skada är nästa skada ett nytt haverilarm.
  Ingen skada blir osagd medan båten lever (sänks den hinner de sista inte sägas, som förut), och ingen ny fras: det är raden som redan fanns.
- **Felet:** fönstret för "samma serie" (10 s) var förankrat i seriens första skada och gled inte. En skada 13 sekunder efter den första började
  därför en ny serie med nytt haverilarm, och i ett anfall som varade en minut kom larmet fyra gånger (21:48:58, 21:49:11, 21:49:46, 21:49:58) med två
  "Fler skador" emellan.
- **Var:** `EngineeringStation.update` (`sim/stations/engineering.py`): serien räknas från den senaste skadan (`damage_last_t`, `DAMAGE_SERIES_S` 60),
  raden sägs `DAMAGE_MERGE_S` (10) efter larmet och sedan var `DAMAGE_MORE_S` (30; svåra skador och läckor 10), `damage_more_t`. `tests/test_damage.py` (tre nya
  tester). Regeln står i `docs/system/besattning.md`. `Game` och `World` är orörda; inspektionen av avdelningarna, provdjupet och det maskin känner av
  laddningen följer varje skada som förut.
- **Fyndet:** provköraren 2026-12-28, Clyde i krig, två båtar, frö 1: `upprepar` (damage 4 gånger på 60 s).
- **Mätt** (`varldsorakel.run`, två båtar, ja-boten, 3 h, två spel åt gången, samma frön före och efter): samma spel utan larmet, inga nya; haverilarmen
  5 ⇒ 2 och "Fler skador" 2 ⇒ 4 (21:49:08, 21:49:17 den svåra skadan i fjärde, 21:49:49, 21:50:17), alla åtta skadorna sagda. Tjugo andra spel
  (Clyde krig frö 2–17, Karibien krig frö 1–4): utfallen, oraklets larm (fyra, samma som före), svaren på förslag (1 027) och antalet rapporter av
  varje annan typ är lika i alla; tre båtar förlorade före och efter (Clyde frö 4, 5 och 14). I fem av dem (Clyde 3–7) blev ett haverilarm 12–43 s
  efter det förra ett "Fler skador". Över alla 21 spelen: haverilarm 49 ⇒ 41, "Fler skador" 18 ⇒ 25, skador sagda 74 ⇒ 74, provdjupet 44 ⇒ 44,
  inspektionerna 70 ⇒ 70. I Karibien kom ingen skada i de fyra spelen.
- **Granskningen** (samma dag): en lätt skada med läcka ("Vatteninträngning, skotten stängda") väntade på den långsamma raden, upp till 32 s; före
  rättningen sades den inom 12. Varannan lätt skada har en läcka (`OwnShip.apply_explosion`), så undantaget för svåra skador gäller nu också läckan.
  Omspelat med sanningens skador antecknade (`OwnSystems.alerts`), samma frön före och efter, två spel åt gången: Clyde krig frö 18–31 (två båtar,
  ja-boten, 3 h) längsta väntan för en läcka 26 ⇒ 12 s, haverilarm 29 ⇒ 29, "Fler skador" 25 ⇒ 25, sagda 57 ⇒ 57 av 62 sanna, utfall, svar, larm och
  övriga rapporter lika i alla 14; jagad med nej-boten frö 40–63: 32 ⇒ 13 s, haverilarm 123 ⇒ 123, "Fler skador" 81 ⇒ 83, sagda 231 ⇒ 231 av 270 sanna,
  alla 24 båtarna förlorade före och efter (frö 52: en stöt mer sagd, 20 ⇒ 21). Tätast tre "Fler skador" på 60 s (förut två). De osagda skadorna är
  de som samlats när båten sänks: talen "74 ⇒ 74" ovan jämför sagda med sagda, inte med de sanna. Kvar i `docs/TODO.md`: raden säger inte i vilken
  avdelning läckan är, och skadorna vid förlusten.

<!-- 2026-12-28-kursradet-hor-till-sin-order.md -->
## 2026-12-28 – Kursrådet mot uppgiftens plats släpps när uppgiften är löst

- **I spelet:** när radion sagt "Uppgiften är löst" föreslår navigatören inte längre "Staben har gett en ny uppgift … kurs mot fyrplatsen 1". Förut
  kunde rådet komma tjugo sekunder efter beskedet, med ordern ombord tillbaka på patrull. Ett kursråd som redan står obesvarat när uppgiften blir löst
  dras tillbaka som andra råd som inte gäller längre ("Förslaget gäller inte längre"). Platsen står kvar på kortet, och kaptenen kan själv styra dit.
- **Regeln:** vägen hör till sin order. Navigatören minns vilken order platsen kom med (`_task_order`: platsens namn och `Knowledge.order_tasks_t`
  när staben gav den). Har ordern bytts sedan dess utan en ny plats är uppgiften löst, bruten eller ersatt (`_task_over`), och då
  (1) släpps det uppskjutna kursrådet (`_task_course_again`, som förut bara frågade om platsen fanns kvar bland lägena), (2) görs inget nytt
  (`_suggest_task_course`), och (3) får ett råd som redan gjorts navigatörens veto (`_task_course_vetoed` i `vetoes`): det sägs inte, och står det
  redan dras det tillbaka. En ny uppgift med plats kommer med sin egen order och får sitt råd som förut. Bara kunskapen frågas (ordern ombord), inte sanningen.
- **Orsaken var inte bara den uppskjutna prövningen:** i spelet från provköraren gjordes rådet fyra sekunder *före* beskedet, medan uppgiften ännu
  stod (sekund 10520, ur `_task_course_again`), och väntade sedan bakom radions och navigatörens andra råd tills ja-boten svarat (10545). Därför
  räckte det inte att pröva ordern när rådet görs: vetot tar det som redan ligger i kön.
- **Var:** `sim/stations/navigation/station.py` (`_task_order`, `_task_over`, `_task_course_vetoed`). `tests/test_advice.py` (tre nya test).
  `docs/system/besattning.md` (Rådens ordning, *Vägen hör till sin order*). `Game`, `World` och `sim/advice.py` är orörda, ingen ny fras.
- **Fyndet:** provköraren natten till 2026-12-28, larmet `råd_om_slut` i övergången "fyrar clyde fred råd vila 362" (`kalibrering/overgangar.py`).
- **Mätt** (på en Mac, `overgangar.run`, ja-boten, två spel åt gången): samma spel igen utan larmet, 88 rapporter blev 85, inget nytt larm. Sexton andra
  uppdrag med en plats, före och efter på samma frön, skedena råd och svar med övergångarna vila och ut: fyrar i Clyde i fred frö 1–8, bevakning i Clyde
  i fred frö 1–4, foto i Karibien i fred frö 1–4, 16 stammar och 63 övergångar (en nåddes inte, foto frö 1 svar). Alla 79 är lika rad för rad före och
  efter: samma rapporter (kontrollsumma), samma utfall, samma fem larm (tre `råd_vänds`, ett `råd_mot_varandra`, ett `samma_råd`, som fanns förut),
  58 klara uppgifter och ingen båt förlorad på någon sida. Regeln slår alltså bara till i det spel där felet fanns.
- **Efter granskningen (2026-12-29):** vetot tog också frågan "Menade ni kurs mot fyrplatsen 1?" när kaptenen själv skrev fel ("kusr mot fyrplatsen 1")
  efter att uppgiften var löst: han fick inget svar alls, varken frågan eller "okänd order", och `ja` gav "Det finns inget förslag att verkställa".
  Nu minns navigatören när kaptenen senast gav en order ingen förstod (`_unknown_t`, ur `OrderIssued`; bara tiden, inga av kaptenens ord sparas), och
  säger i 300 s efter den (`GUESS_ASKED_S`, så länge frågan kan stå) inte nej till kursen ensam, "kurs mot fyrplatsen 1", som är vad frågan gäller.
  Hans eget äldre råd med fart ("…, turbin, fart 8") får vetot som förut; ett eget råd utan fart som ännu låg i kön just då skulle släppas.
  Nytt test i `tests/test_advice.py`, och testet av äldre sparfiler tar nu också bort `_task_order` och `_unknown_t`. Botarna skriver aldrig fel, så inget spel ändras (fingeravtrycket oförändrat).
  Två gränser för regeln är antecknade i `docs/TODO.md` och står i `docs/system/besattning.md`: den minns bara den senaste platsen, och den
  räknar varje ny order utan plats som att uppgiften är över.
- **Vetot tog också rådet att röra sig igen under isen (rättat 2026-12-29):** mätningen ovan hade inget spel under isen. Där bygger navigatörens
  "Vi ligger still under isen. Föreslår kurs mot råkplatsen 1, fart 5" (`_still_watch`) sin order med platsen först, så efter löst uppgift fick det
  vetot i varje tick och båten blev liggande utan råd (larmet `stilla` i nord3 fred ja 2 och råken krig ja 9). Nu ger det rådet bara farten när
  uppgiften är löst: `docs/andringar/2026-12-29-still-under-isen-efter-lost-uppgift.md`.

<!-- 2026-12-28-skiktet-vantar-pa-fotograferingen.md -->
## 2026-12-28 – Skiktrådet för det som inte är ett hot väntar medan fotograferingen pågår

- **I spelet:** uppe vid masterna för titten och bilderna föreslår sonar inte längre "S-1 är ny … Föreslår djup 110" om ett handelsfartyg, ett fartyg
  under sovjetisk flagg eller någon som pingar långt bort. Rådet väntar tills steget är klart, som det gjorde förut, men nu också när periskopet ser
  ett örlogsfartyg inom fem sjömil. Då är det vakthavande som säger varför vi går ned och hur djupt: "S-5 är nära. Föreslår djup 60". Den som jagar
  oss, någon som pingar nära och en kontakt som är ett hot ger rådet om skiktet genast, som förut.
- **Orsaken** (spelat om, Karibien i fred, frö 362, övergången "foto framme vila"): regel (f) höll rådet två gånger (17.07.01 och 17.07.10,
  `Wait("step", "fotograferingen")`). Under svepet såg periskopet patrullbåten S-5 på 4,4 sjömil. Ett örlogsfartyg inom 5 nm tar masterna ur steget
  (`StepMixin.step_now`: "rådet ned får komma"), och strax efter (17.07.24) kom sonars väntande råd på nivå 4, med skälet det hade när det gjordes: S-1,
  som periskopet åtta sekunder tidigare sett föra sovjetisk flagg. Ja-boten gick till 110 meter. Åtta minuter senare, 3,5 sjömil från ankarplatsen där
  gränsen för patrullbåten är 3 sjömil (`PHOTO_SAFE_NM`), bad vakthavande om periskopdjup igen: "Vi lämnar djupet vi höll". Granskningens gissning
  (`follows=""` under ett mastärende) var inte orsaken: inget mastärende gällde (`mast_errand()` var tomt).
- **Regeln:** `SonarRoom._layer_waits` (`sim/stations/sonar_room.py`): är det nya som rådet gäller inget hot (`_layer_threat`, samma prövning som
  nivån redan gjorde), och behöver uppdraget masterna (`Game.mission_step().up`, steget som det är utan örlogsfartyget) medan vi är uppe, ges rådet
  inte nu utan prövas igen (`later`). Inte när vi är jagade, har torpedlarm eller någon pingar nära. Ingen ny fras, `Game`, `World` och `sim/advice.py` orörda.
- **Var:** `sim/stations/sonar_room.py` (`_layer_threat`, `_layer_waits`, `_suggest_layer`), `tests/test_uppdragssteg.py` (tre nya test, ett faller
  utan rättningen), `docs/system/besattning.md` (Rådens ordning, *Skiktet för det som inte är ett hot väntar ändå*).
- **Fyndet:** provköraren natten till 2026-12-28 (`e2f73192`), larmet `råd_vänds` i "foto karibien fred framme vila 362".
- **Mätt** (på en Mac, `overgangar.run`, ja-boten, två spel åt gången, före och efter på samma frön): samma spel igen utan larmet. Nu säger vakthavande
  "S-5 är nära. Föreslår djup 60" elva sekunder efter svepet, och vägen upp kommer tio minuter senare med navigatörens fix. Därtill foto i Karibien i
  fred frö 1–16 (skedena framme och svar med hytten, ut och vila), fyrar i Clyde i fred frö 1–4 och frakt i Karibien i kris frö 1–4 (framme med ut och
  vila): 25 stammar, 103 prövade övergångar, 5 som inte nåddes. 125 av 133 rader är lika rad för rad. Larmen 11 ⇒ 10 (bara det rättade borta, inget
  nytt), klara uppgifter 10 ⇒ 10, bilder 7 ⇒ 7, ingen båt förlorad på någon sida, jagade sekunder 46 917 ⇒ 46 899, stridslarm 45 ⇒ 45, råd om skiktet
  25 ⇒ 23, vakthavandes råd ned 84 ⇒ 85. Två av skillnaderna är samma fel utan larm, borta nu: foto frö 14 (stammen: "Någon pingar långt bort … djup
  110" och 2,5 minuter senare "Vi lämnar djupet vi höll … periskopdjup") och frakt frö 3 (stammen: djup 130 för en avlägsen pingare med fraktfartyget
  0,9 sjömil bort, och periskopdjup igen efter 2,5 minuter); övergångarna efter de två stammarna följer med. Foto frö 8 framme vila (ett stridslarm
  till, 322 ⇒ 343 jagade sekunder) och fyrar frö 1 framme ut skiljer sig också, men de två spelen ger inte samma rapporter två gånger med samma kod
  (båda spelade om en gång till efter rättningen, med en tredje följd av rapporter), så de skillnaderna säger inget om rättningen.
- **Kvar** (i `docs/TODO.md`): vakthavandes egna gränser pendlar på samma sätt, 5 sjömil för patrullbåten utanför 3,5 sjömil från ankarplatsen och
  3 innanför. I frö 362 kom vägen upp nu efter tio minuter i stället för åtta, så oraklet larmar inte, men båten går fortfarande ned och upp.
  Och övergångarna vila och ut som inte går att spela om lika.

<!-- 2026-12-28-stympat-under-fara.md -->
## 2026-12-28 – Radions råd om det stympade telegrammet prövas som andra råd

- **I spelet:** kommer långvågen in stympad och rådet om djup 40 och fart 3 skulle gå emot det som gäller då (jakten, ett råd kaptenen nyss följt,
  ett råd åt ett annat håll minuten innan), säger radion bara beskedet: "Långvågen kom in stympad, farten över 3 knop och djupare än 40 meter. Vi lyssnar
  vidare på omsändningen." Inget förslag och inget att svara ja på. Förut kom "Föreslår djup 40 och fart 3" tolv sekunder efter att kaptenen följt
  vakthavandes "djup 130" mot pingarna.
- **Också utan en fara just då** (granskningen): det första steget prövade rådet bara medan en fara var registrerad (`Game.danger_now`). I ungefär vart
  tionde följt jaktråd är ingen det tolv sekunder senare (15 av 113 i Karibien, kris, frö 121–130), och då kom rådet som förut: "djup 40 och fart 3" elva
  sekunder efter ett följt "djup 200" mot jagarna (frö 108), med ja-boten på väg upp bland signalsjunkbomberna. Nu avgör rådens vanliga prövning ensam.
  Det gäller också radions eget "lämna platsen, djup 100" efter en sänd rapport, och i världen "vi har lyssnat, djup 280" och sonars skikt minuten innan (g).
- **Oförändrat:** utan ett råd som står fast kommer rådet som förut, också efter radions egna steg mot kabeln (`ANY` när det väl getts) **och också medan en
  fara pågår som inget spärrar** (ekot, radarn, ett nära fartyg): då föreslår radion fortfarande djup 40 och fart 3 mitt under pingarna (Karibien, kris,
  frö 106; krig frö 102). Det följer Rådens ordning och är antecknat som en fråga i `docs/TODO.md`. Kaptenens egen order stryker det följda rådet på den
  axeln, så efter hans eget "djup 45" kommer rådet. Remsan med de oläsbara grupperna, omsändningen och en gång per fönster är som förut. Ingen ny fras:
  det är den som redan sades när djupet och farten var beordrade.
- **Varför så:** rådet kan inte vänta som andra råd (det sägs en gång per fönster, och omsändningen kommer ändå), och bara råden väntar, aldrig rapporterna
  (Rådens ordning). Under jakt sades förut ingenting alls när rådet gällde djupet: vakthavandes veto (`HUNTED_UP_DEPTH`) tog hela förslaget med beskedet. Nu sägs beskedet.
- **Var:** `ReceptionMixin._garbled_yields` (`sim/stations/radio/reception.py`): rådets vanliga prövning utan `ANY` (`Game.advice_wait`, reglerna a, c
  och g). `tests/test_radio_vlf.py`. `Game` och `sim/advice.py` är orörda.
- **Fyndet:** provköraren 2026-12-28, Karibien i kris, två båtar, frö 1: `råd_vänds` och `råd_mot_varandra`. Faran var ekot (`echo`), som inget spärrar,
  så det var de följda rådens regler (c, g) som `ANY` gick förbi, inte (a).
- **Mätt, första steget** (`varldsorakel.run`, två båtar, ja-boten, 6 h, två spel åt gången): samma spel utan de två larmen, inga nya, båda båtarna kvar; 78 svar på
  förslag blev 75 och vakthavandes jaktråd 20 blev 19. Tjugo andra spel (Karibien kris frö 2–13, Karibien krig frö 1–4, Norska havet kris frö 1–4) är
  oförändrade: utfall, larm, antal rapporter och svar lika. Inga båtar förlorade före eller efter. Ett stympat telegram kom i ett av de tjugo (krig frö 3),
  utan fara, med rådet som förut. Fingeravtrycket (scenarierna) är oförändrat.
- **Mätt, rättningen efter granskningen** (en båt, ja-boten, `HavsOrakel`, två spel åt gången; granskarens riktade spel, där båten sätts på 42 m och
  mottagningen blir klar 8–15 s efter ett följt djupråd utan registrerad fara): Karibien kris frö 101–120, stympat i 13 spel. Före (granskarens körning; frö 108 spelat om
  med samma utfall): förslaget i 13 av 13 och larm (`råd_vänds`, `råd_mot_varandra`) i 8. Efter: beskedet utan förslag i 13 av 13 och inga larm. Kontrollerna är lika före och efter: i lugn utan
  följt råd (kris frö 101, 103, 105, 106) kommer förslaget, och med ekot, radarn eller ett nära fartyg utan följt råd likaså (kris 101, 103, 106, krig 102).
  Omanipulerat: tolv av första stegets spel spelade om (Karibien kris 1–6, krig 1–4, Norska havet kris 1–2) är lika rad för rad (utfall, larm, svar,
  antal rapporter), och ingen båt förlorad. Luckan är alltså bara sedd stängas i de riktade spelen, inte i ett omanipulerat.

<!-- 2026-12-27-facitmataren.md -->
## 2026-12-27 – Det besättningen sade mot facit, i botarnas spel

Provköraren för haven räknar nu i varje spel hur ofta besättningen har rätt: plottets lösningar per kvalitet, klassningen, fientliga fartyg nära som ingen sade något om, och rapporter om
fartyg som inte finns kvar. Bara botarnas spel mäts, aldrig spelarnas, och spelet är oförändrat.

- **Första mätningen** (288 spel, sex hav i fred, kris och krig, åtta frön): grovt fel är 63 % av de dåliga lösningarna, 32 % av de osäkra, 13 % av de goda och ingen av de 117 säkra. Orden betyder alltså något.
  Sämst är Norska havet, där var tredje god lösning är grovt fel (18 av 54), oftast för nära. Inget fientligt fartyg nära missades när det gick att höra.
- **Rapporten säger till** bara när en högre kvalitet inte är bättre än en lägre och underlaget räcker. Det blir aldrig rött. Samma hav och frö räknas som ett farvatten, hur många lägen och botar som än spelat det.
- **Ett fel i spelet hittat, inte rättat:** en ny pingare långt bort kan få beteckningen av en jagare som lämnat havet (Karibien, frö 3).
- **Var:** `kalibrering/facitmatt.py`, `kalibrering/skytt.py` (`facit` i raden), `tests/test_facitmatt.py`. Siffrorna och hur de räknas: `kalibrering/README.md`, Det besättningen sade mot facit.

<!-- 2026-12-27-forsta-tio-granskningen.md -->
## 2026-12-27 – Första uppdraget efter granskningen: inget lovas som plottet inte vet, och ingen rundtur mitt i

- **I spelet:** starpom säger "nära nog" bara när plottet vet det. Är lösningen dålig säger han att plottet inte vet avståndet säkert, och att vi går upp och tittar i stället; är
  fartyget en bit bort säger han det. Går vi mot det på en dålig lösning kallar han avståndet en gissning.
- **Rundturen** frågas inte medan uppdraget är ogjort, inte heller när kaptenen varit i hytten eller utloggad, sagt nej till ett steg, eller väntar på svar från staben (högst 20 minuter från
  ordern om ingen rapport är sänd). Den som skrivit `första uppdraget slut` får den ändå. Den väntar också medan sonar hör ett klassat örlogsfartyg: den erbjuds bara en gång, och ett larm avbryter den.
- **Kameran** tar fartyget starpom talar om, om den når det, inte det närmaste. Ber han om en bild till upprepar han inte avståndet från första titten.
- **Ett `ja` eller `nej`** mellan starpoms första mening och det första rådet räknas. Minuten innan staben ger uppdraget oombett går på kaptenens klocka, också i `tid 5`;
  i `tid 10` och fortare blir det en vanlig uppgift.
- **Var:** `FirstMissionOfficer.under_way`, `_unsure`, `opening` och `declined` (på klassen: äldre hav läses som förut), `HarborOfficer._warship_heard`, `_late_answer` och `_no_answer`,
  `FreighterMixin._first_photo`, frasen `first.go`.
- **Mätt** (serverns egen väg in, ja efter 8 s, frön 5001–5008, tre skeden, 24 spel per hav, före och efter rättningen): "nära nog" med dålig lösning eller över 3,3 sjömil i 42 av 72 spel, nu
  i inget. Alla 72 lösta, ingen förlorad. Rapporten inom 800 s i 24 av 24 i Karibien (förut 23, ett tog 920 s). I Clyde blev rundturen klar i 10 av 24 (förut 7) och avbruten i 7 (förut 15);
  i 7 frågades den aldrig på 75 minuter, och då kommer den nästa gång kaptenen loggar in. Borta i fem minuter mitt i uppdraget: 12 av 12 klarar det (förut 8).
- **Känt:** med svar efter 20 s är mediantiden till rapporten 611–691 s i Karibien på frön 5001–5008 (målet var högst 680), och i `tid 5` hinner ingen inom tio minuter speltid.

<!-- 2026-12-27-forsta-uppdragets-smafel.md -->
## 2026-12-27 – Första uppdraget: starpom tiger inte efteråt, och frågan kommer igen (FT5)

- **Nej på påminnelsen** ("Det första uppdraget gäller ännu") är nu ett nej till uppdraget: rundturen frågas några minuter senare, förut först när ordern var 20 minuter gammal.
- **När genomgången gett upp** ("Den här gången kom vi inte ända fram") frågar starpom om rundturen efter omkring en minut. Förut teg han i upp till 13.
- **Manöverprovet** försvinner inte längre med rundturen medan sonar hör ett örlogsfartyg: har rundturen väntat i en kvart frågas provet först, och rundturen när jagaren inte hörs.
  Medan ett örlogsfartyg hörs hoppar provet över periskopdjupet och fixen: däruppe syns masterna.
- **Rundturen** frågas aldrig medan rapporten sänds, inte heller efter ett nej till genomgången.
- **Den som tiger i `tid 5`** får frågan om det första uppdraget en gång till om ett annat råd tog dess plats.
- **Slutordet** säger inte att två sjömil eller närmare ger en bättre bild när staben godtagit rapporten: avståndet valde starpom, inte kaptenen. Rådet om mörkret är kvar.
- **Var:** `FirstMissionOfficer.intercept`, `_stop` och `_better`, `_reported_s`, `HarborOfficer._at_sea` (`TOUR_WAITS_S`), `_answered` och `_again`, `ManeuverTrialOfficer.warship_heard`, `RadioStation.sending`. Nytt fält: `tour_waits_t`, med standardvärde på klassen.
- **Mätt** (serverns egen väg in, ja efter 8 s, frön 5101–5108, tre skeden, 24 spel per hav, före och efter): lösta 23, 24 och 22 i Karibien, Norska havet och Clyde, i båda fallen, och
  rapporten i samma sekund i alla 72. Mediantid 537, 559 och 536 s. Bildrådet sades i 14 av 72, nu i inget. Efter nej på påminnelsen (Karibien i fred, frön 5122 och 5123) kom rundturen efter
  413 och 407 s, förut 1301 och 1536. Efter att genomgången gett upp (Norska havet i kris, frön 5104–5107) dröjde den 57–60 s, förut 315–761. `tid 5` i krig, frö 5125: ordern efter 769 s, förut 1314.
- **Clyde på 75 minuter** (24 spel): varken rundturen eller provet i 5 (förut 8), där larmen aldrig höll upp i fem minuter; provet frågat i 14 (förut 11), rundturen i 15 (förut 16) och klar i 9 (förut 11).
- **Granskningen** (149 spel i Clyde, Karibien och Norska havet, sju slags kaptener): frågades provet genast före rundturen blev det aldrig klart, och i de 30 spel där det hände blev rundturen klar i 4
  mot 10 före ändringen. Med kvarten: 9 av 30, och över alla spel 74 mot 77. Rundturen frågades mitt i sändningen i 1 spel före, 3 utan rättningen och 0 nu. Medan en jagare hörs blir provet nästan
  aldrig klart (1 av 26): larm, eller ett annat råd som kaptenen följer, avbryter det.
- **Känt:** efter ett nej på påminnelsen frågas rundturen strax, medan radion ännu vill ha rapporten om fartyget. Då avbryts den oftare (13 av 30 mot 9 av 29 när den kom efter 20 minuter).

<!-- 2026-12-27-goda-losningar.md -->
## 2026-12-27 – "God lösning" sägs senare, och är mer sällan fel

- **I spelet:** plottet säger "god" först efter tio minuters bäringar, om inget avstånd mätts med periskop, radar eller aktiv sonar. Till dess är lösningen högst osäker. Förut kunde en jagare på 4,2 sjömil sägas ligga
  på 0,6 (god) några minuter efter vår gir, och torpedrummet sa "vi har skjutlösning" direkt efteråt. Det beskedet kommer nu
  mer sällan: ungefär 30 procent färre gånger för en bot som skjuter på det, 40 för ja-boten. Till en del kontakter kommer det aldrig.
- **Svårare eller lättare** (utan det osäkra beskedet nedan): svårare i krig för den som väntar på "vi har skjutlösning". En bot som bara skjuter då sänkte 54 fartyg i stället för 72 (194 par spel, tre omgångar frön), en fjärdedel färre. Ungefär hälften av
  beskeden som försvann i en granskad omgång var rätta, och också skott på fel avstånd träffade ofta. Förlorade båtar 9 ⇒ 10: ingen skillnad att tala om. Två av spelen före ändringen slutade med ett sänkt neutralt fartyg, inget efter; för få för en slutsats.
- **Hur ofta beskedet är fel:** "vi har skjutlösning" var grovt fel 26 procent av gångerna förut och 13 procent nu (24 av 93 ⇒ 8 av 62). Det är oftare än för goda lösningar i allmänhet. Mät avståndet om du vill vara säkrare.
- **Den mildare varianten, byggd och mätt:** i krig säger torpedrummet till också när lösningen är osäker, om ett klassat örlogsfartyg som plottet har inom 3 sjömil: "Plottet tror att S-1 är ungefär 2 sjömil bort, men lösningen är
  osäker och avståndet kan vara helt fel. Skjuter vi nu blir det tub 7 med 53-62T. Ett mätt avstånd eller ett ben till kan göra lösningen säkrare." Det sägs en gång per kontakt, utan ja-order, inte medan de jagar oss eller någon annan
  fara pågår, och inte med ett känt handelsfartyg eller en fiskebåt åt samma håll. Ligger båten djupare än 100 meter säger det i stället att vi är för djupt för att skjuta.
- **Vad den ger och kostar** (240 spel i krig per version, en bot som skjuter på varje besked): sänkta 98 före ändringen, 67 med bara tiominutersregeln, 117 med det osäkra beskedet. Förlorade båtar 9, 7 och 12, för få för en
  slutsats. Spel som slutade med ett sänkt neutralt fartyg: 3, 3 och 2. Den första versionen, utan villkoren om fara och neutrala fartyg, fick fyra fler sådana slut än de andra på 180 spel. Hälften av de osäkra beskeden var
  grovt fel (66 av 128). En varsammare bot, som inte skjuter på en dålig lösning eller efter en varning, sänkte lika många som före ändringen (22 mot 21, 60 spel).
- **Första uppdraget:** benet är för kort för en god lösning. Starpom berömmer det nu också när plottet vet mer än före giren; det blev så i 15 av 60 provspelade uppdrag.
- **Orsaken:** girade målet strax efter att vi själva girat tog plottet dess rörelse för vår parallax, och avståndet blev för kort. På så kort tid kan plottet inte pröva om målet girat. Dessutom räknades osäkerheten på
  korta fönster ur ett annat, längre avstånd än det plottet sa, och blev för liten.
- **Mätt** (ja-boten, sex hav, 121 spel på nya frön): goda lösningar grovt fel 22 ⇒ 7 procent, för nära 42 ⇒ 5 stycken, i Norska havet 30 av 57 ⇒ 3 av 30. I samma spel blev de rätta goda lösningarna 10 procent färre (225 ⇒ 202).
  440 anfall: genomförda 48 ⇒ 46, förlorade båtar 3 ⇒ 2, en skillnad som kan vara slump. Scenarierna: samma utfall.
- **Var:** det osäkra beskedet är `torp.ready_unsure` (`_say_unsure`, `_neutral_at_risk` i `sim/stations/torpedo_room/`). `GOOD_MIN_SPAN_S` i `sim/knowledge.py` (`_settled`), kovariansen i `sim/tma.py` (`_fit`). Siffrorna: `kalibrering/README.md` (Goda lösningar som var för nära). `EPOCH` är oförändrad, ingen migrering.

<!-- 2026-12-27-hogst-40-minuter.md -->
## 2026-12-27 – Högst 40 minuter på en kamrat som dröjer

Var man klar med sin del av ett av stabens gemensamma uppdrag och den andra kaptenen dröjde med sin gav staben ingen ny order så länge uppdraget pågick, i vakten upp till fyra timmar.
Nu säger staben genast att er del är avslutad och att den andra har sin kvar, och efter 40 minuter kommer ett eget, lugnt uppdrag på långvåg. Den andra behåller
sin del, märker inget av det och får den räknad när den är löst, också i konvojen och avledningen. Gränsen och orden är desamma som för två som valt att segla ihop.

De 40 minuterna gäller också när den andra blir klar eller försvinner medan man väntar: förr kom ordern då först vid nästa sambandstillfälle, ibland över en timme senare.
Seglar man under tiden ihop med en tredje kapten håller det gamla uppdraget en i högst 40 minuter, sedan kan staben ge de två ett gemensamt. Seglar man ihop med den man väntar på
börjar tiden inte om, och beskedet kommer inte två gånger. Har man bekräftat ett mål på stabens fråga är det målet som blir den nya ordern, i krig också ett anfall.

Får spanaren ett nytt uppdrag medan anfallaren är kvar på konvojen flyttar det han sedan rapporterar inte längre konvojens läge i anfallarens order. Det gäller också två som valt att segla ihop.
Sparade hav följer med: är man redan klar räknas de 40 minuterna från inläsningen.
`sim/paret.py` (`_coop_waited`), `sim/samarbete.py` (`Pair.part_t`), `sim/campaign.py`, `sim/medbatar.py`, `tests/test_samarbete.py`. Inte mätt med botarna.

<!-- 2026-12-27-larmen-i-atton.md -->
## 2026-12-27 – Larmen som fanns kvar i utläggning 18 (utläggning 19)

- **I spel:**
  - Det första uppdraget: ligger båten redan strax över språngskiktet ber starpom inte om "djup 60" och två till fyra minuter senare om vägen upp igen. Han går aldrig ned genom skiktet för att lyssna
    efter ett handelsfartyg.
  - Starpom tar inte en kontakt som pingar för fartyget staben frågat om (fyra tittar på fyra minuter mot en jagare), och släpper den om den börjar pinga efteråt.
  - Maskin säger till när propellern kaviterar på det beordrade djupet, hur lite det än är. Förut teg han upp till 0,2 knop över gränsen: 9 knop på 70 m gav tolv minuters smatter under bomberna utan ett ord.
  - Svansen: giren går helst inte mot en kontakt som sonar hör men inte vet vad det är.
  - Under isen väntar navigatörens "djup 60, sök råk" medan radion lyssnar på antenndjup på sitt eget råd. Förut avbröts lyssningen, och radion bad om samma sak en gång till.
- **Mätt**, samma frön före och efter: första uppdraget 19 larm ⇒ 1 på 40 övergångar, genomgången klar 31 ⇒ 33 och bilden tagen i 20 ⇒ 24; isen 60 spel, avbruten lyssning 1 ⇒ 0, lika många lösta uppdrag.
  Ingen båt förlorad före eller efter. Kavitationen (Clyde i krig, nio frön grenade i 44 spel): 518 ⇒ 29 s per spel, jagad 62 ⇒ 53 min, lika många förlorade (11 och 11). Siffrorna i `kalibrering/README.md`, Larmen i utläggning 18.
- **Oraklet** larmar inte längre för: tittar mot fraktfartyget som ger nytt avstånd, kursen undan skuggaren efter giren som hämtade fram den (hördes den redan när giren föreslogs larmar det),
  anfallsråd i krig efter ett indraget uppdrag (rådet gäller varje stort fartyg vi ligger framför, också det uppdragets), och starpom som just kallat kaptenen till centralen. Varje undantag har ett test åt båda hållen.
- **Inte ändrat**, i `docs/TODO.md` med belägg: jagaren inom tre sjömil som plottet inte har avståndet till, råden nära grund i följningen, väntläget efter radions "vi lämnar platsen" (prövat på 24 spel utan vinst), "djup 25" i grov sjö (`skytt.KNOWN`), och båten som ligger
  kvar på 28 m när kaptenen inte svarar på "ytläge".
- **Var:** `sim/stations/first_mission.py` (`_listen_deeper`, `_find`, `_drop_pinger`), `sim/stations/engineering.py` (`_cavitates_steadily`), `tail.py` (`_tail_heard`), `sim/stations/radio/listen.py` (`listening`), `sim/stations/navigation/ice_task.py`, `kalibrering/orakel.py`, `overgangar.py`.
  Tester: `tests/test_utl19_larmen.py`, `test_orakel.py`, `test_overgangar.py`.

<!-- 2026-12-27-matdatabasen.md -->
## 2026-12-27 – Mätdatabasen: botarnas spel sparade över versionerna (MD1)

- **I spelet:** ingenting. Det är ett verktyg för felsökningen, och bara botarnas spel sparas, aldrig något om spelare.
- **Vad det ger:** när ett larm först syntes och i vilka spel, förlusterna per hav och version med osäkerhet, och vad som skiljer samma spel i två versioner. En ny version
  kan jämföras med en som redan är mätt utan att den gamla mäts om. Mac och Linux, och olika långa spel, blandas aldrig.
- **Fylls** av havsmätningarna själva, och av `databas.py natt` med provkörarens nätter (GitHub sparar dem fjorton dygn, förut tre). Ett spel som går olika två gånger med samma version märks.
- **Var:** `kalibrering/databas.py`, en SQLite-fil i huvudmappens `.matning/`, utanför git. Krokarna i `matning_ci.py` och `skytt.py haven`, som nu också skriver platsen i
  sina filer: `ihop` vägrar blanda Mac och Linux.
- **Prov:** `tests/test_databas.py`, och tre nätter och tre utläggningsmätningar inlästa.

<!-- 2026-12-27-patrullen-dag-for-dag-borta.md -->
## 2026-12-27 – Patrullen dag för dag också för den som var borta (LB4)

- **I spelet:** slutade båten medan du var utloggad, eller laddade du om sidan innan du läst klart slutet, visar menyn nu patrullen dag för dag efter beskedet och facit: samma dagar, samma
  framlyfta rapporter och samma "Ur dagens logg" som i slutrapporten. På svenska eller engelska efter vad du valt när du kommer tillbaka, på dator och telefon. Den ligger kvar tills du stängt den.
- **Slutar hela havet eller världen på en gång** (kriget är slut, avtalet) kommer inget besked om båten, som förut: menyn och den nya båtens logg säger varför världen började om.
- **Två flikar:** stänger du ett gammalt slut i en annan flik ligger ett nytt besked som väntar kvar. Förut ströks det oläst, med facit. Klienten säger nu vilket slut du läst
  (`sett` med beskedets nummer, `Area._end_nr`, `app.read_end`), och en sida från före utläggningen fungerar som förut.
- **Ett besked från före utläggningen** har ingen berättelse och slutar med facit, som förut.
- **Var:** `server/berattelser.py` (ny), `Area._end_post`, `overgivna.py`, `Server._told_days`, `net.days_of`, klientens `vyer/slutet.ts` (steget `dagarna`). Havets process bygger den på båda
  språken ur båtens logg, och den ligger i en egen fil per besked hos lobbyn, lika länge som beskedet. Inget kaptenen skrivit följer med (`docs/SERVER.md` § 3, menyns sida Det servern sparar).
  `EPOCH` är oförändrad, och ingen migrering behövs.
- **Mätt:** 14–16 kB per besked på disken med full logg. Med 500 väntande besked 7–8 MB på disken, inget i lobbyns minne, och `overgivna.json` är 0,48 MB som förut.
- **Prov:** `tests/test_berattelser.py`, `web/client/test/slutet.test.ts`, `e2e/slutet*.spec.ts` (båda språken, och det riktiga slutet över servern).

<!-- 2026-12-27-pingens-namn.md -->
## 2026-12-27 – En jagare får inte en annans beteckning (utläggning 20)

- **I spel:** sonar säger inte längre att det pingar "från S-4" när S-4 är borta och en annan pingar i samma bäring. En tappad kontakt behåller sin beteckning på pingarna i 15 minuter efter
  att maskinerna senast hördes ihop med en ping. Sedan säger sonar bara bäringen: "Aktiv sonar i bäring 004. Någon söker." Hör vi maskinerna på S-4 är en ping som inte är dess heller aldrig "från S-4".
- **Som förut:** pingaren är densamma för sonar när beteckningen släpps, så takten, jakten och råden går vidare och ingen "Någon söker" kommer för det. Hörs maskinerna igen är beteckningen tillbaka.
  Radion, som efteråt säger om de troligen kom för att vi sänt, vet ännu att en jagare som var känd före sändningen inte är ny, fast sonar inte längre säger vem det är. Det gäller hela jakten, också
  när pingarna saktat in, och en jagare som kommer långt in i jakten räknas inte som den som började den.
- **Orsaken:** varje ping i bäringen, vems den än var, förnyade de 15 minuterna. I Karibien i fred (frö 3) hade S-4 lämnat havet 25 minuter tidigare; i krig (frö 6) var S-3 samma fel.
- **Mätt** på samma frön före och efter: pingrapporter med fel beteckning 143 ⇒ 15 (120 spel, fem hav, kris och krig, ja-boten) och 339 ⇒ 59 (48 spel med en kapten som sänder ofta, krig). Förlorade båtar 0 ⇒ 0
  och 14 ⇒ 12 (slump: grenade spel skiljer inte). Alla 189 anfall larmade på samma sekund med båda reglerna. Priset är att sonar oftare inte säger vem det är, också när det förut blev rätt:
  ungefär var tredje pingrapport med beteckning (882 ⇒ 584 på 49 nya spel) har den inte längre. Fel kan den ännu bli inom de 15 minuterna (99 ⇒ 11 i samma spel).
- **Var:** `sim/stations/sonar_room.py` (`_forget_names`, `_on_sound`, `hunting_pingers`), `sim/sonar.py` (`holds`). Tester: `tests/test_utl20_pingens_namn.py`, `tests/test_pejlplatsen.py`. Siffrorna: `kalibrering/README.md`, Pingarens beteckning.

<!-- 2026-12-27-raden-som-sade-emot.md -->
## 2026-12-27 – Råden som sade emot varandra

Fem fall där besättningen bad om en sak och strax efter om motsatsen är borta, alla bara i världens hav:

- **Under isen** bad radion om periskopdjup när båten gick förbi en öppning, och tjugo sekunder senare kom masterna inte upp. Nu räknas en öppning man bara passerar som is: radion ber om
  vägen till en råk eller väntar, och går båten just då under en öppning föreslår den att stoppa där. Den som ligger stilla under öppningen får rådet som förut.
- **I råken** bad navigatören om ytläge, och i nästa sekund radion om djup 40 för flytkabeln. Radion väntar nu två minuter på kaptenens svar: där uppe hörs staben också. Detsamma gäller
  radions råd om att gå upp och lyssna efter en missad sambandstid: det tog navigatörens råd från kaptenen, och båten gick ned igen och tappade råken.
- **Fraktfartyget:** när sonar lyssnat klart akterut bad den om den gamla farten, och två minuter senare gav vakthavande kursen till fartyget i fem knop. Nu säger sonar bara att det är tomt.
  Hinner vi inte ikapp fartyget ber sonar om fem knop, inte om den gamla farten.
- **Plottets ben** får fem minuter innan kursen till fraktfartyget kommer.
- **Svansen:** "35 minuter, och ingen ubåt hörd" kunde komma fem minuter efter att den hörts, med en gir tillbaka mot den. Minuterna räknas nu från när den senast hördes, och det är det
  vakthavande säger. Giren går inte åt det hållet.

Mätt på 230 spel före och efter: lika många förlorade båtar (2), och lika många lösta uppdrag så när som på slumpen (`kalibrering/README.md`, Råd som säger emot varandra). Provkörarens regler skiljer nu
en ny öppning, och vägen vidare när masterna varit uppe, från ett råd som vänds. De äldre fynd som är rättade eller inte gick att återskapa är strukna i `docs/TODO.md`; de som bara
finns på ett frö står kvar orörda.
`sim/stations/navigation/ice.py` (`ice_passing`, `up_asked`), `radio/sending.py` (`_masts_shut`), `radio/listen.py`, `radio/station.py`, `baffles.py`, `freighter.py`, `tail.py`, `kalibrering/orakel.py`, `tests/test_utl18_raden.py`.

<!-- 2026-12-27-sonarens-brus.md -->
## 2026-12-27 – Sonarens brus syns i vattenfallet

- **I spel:** bakom spåren i vattenfallet ligger nu bruset i lurarna: havets, eller isens, och vårt eget (SB1). I 5 knop är det mörkt, i 13 knop ljusnar hela fallet, och när vi saktar in
  mörknar det igen. Det gäller sonarvyn, instrumentens vattenfall och telefonen, i ljust, mörkt och rött. Ingen ny vy, order eller knapp.
- **Bruset avslöjar inget:** det kommer ur två tal som sonar redan räknar med, och aldrig ur fartygen. En kontakt som sonar inte hör syns inte, inte ens som en aning.
- **Svaga och tappade spår, pingarna och plottets lösning** är starkare än förut och har en mörk kant, annars drunknade de. Det som redan hade full styrka (starka spår, ∅, plask) har
  något lägre kontrast än utan brus, men minst 3:1 mot brusets medelstyrka. Isljud och drivstationen är fortfarande svagast, särskilt i rött ljus.
- **Rutnätet och strecken för våra girar** är ljusare när det brusar. **Döda sektorn** har svagare brus än runt om: där lyssnar vi inte, och en ljusare yta lästes som ett ljud.
- **Spelet är detsamma:** samma fingeravtryck i alla 24 scenarier på 3 frön. Sparfiler läses som förut; i en äldre fil är fallet svart bakåt tills timmen fyllts.
- **Kostar:** omkring 19 byte per sändning av 11–21 kB, 0,2–1,7 kB i sparfilen (högst cirka 9), 1,4 µs var femte spelsekund på servern. Sonarvyn ritas på 1,4 ms mot 1,2 (2,1 när en ny
  rad börjar), på en Mac. I en webbläsare utan fönster, strypt 4 gånger, tar konvojens vattenfall på telefonytan omkring 26 ms med rastreringen, mot 19 utan brus; kanten kostade
  först 18 av dem och kostar nu 2, sedan den blev rektanglar. Ingen riktig telefon är mätt.
- **Var:** `SonarStation._log_noise` i `sim/sonar.py`, `SonarView.noise`, `SonarItems` i `sim/remote.py`, `web/client/src/vyer/brus.ts` och `malaKant` i `sonarritning.ts`; `docs/system/vyer.md`
  (Sonarvyn). **Tester:** `tests/test_sonarbrus.py`, `web/client/test/brus.test.ts`.

<!-- 2026-12-27-takten-ar-inget-svar.md -->
## 2026-12-27 – Första uppdraget: en ändrad takt är inget svar (TK1)

- **I spel:** en ny kapten som inte svarar på frågan om det första uppdraget får det av staben efter en minut, också när han ändrat klockans takt (`tid 5`). Förut räknades det som ett ord:
  då kom inget, och en vanlig uppgift först efter en kvart eller mer. Alla andra ord stoppar det som förut.
- **Minuten** är en verklig minut också när takten ändras medan frågan står, upp och ned och flera gånger. I `tid 10` står frågan kvar hela minuten (andra förslag går ut efter en halv), så att ett `ja` eller `nej` alltid gäller den.
- **En omladdad sida** är inget svar: minuten går vidare, också för den som är ensam i havet. Förut räknades rummets eget `jag har befälet` som kaptenens ord, och det blev en vanlig uppgift efter en kvart.
  Drogs frågan tillbaka medan starpom hade båten kommer den en gång till.
- **Oförändrat:** under isen, med starpom i befälet och för den som seglar ihop med någon. Ingen rundtur mitt i uppdraget, och den väntar medan sonar hör en jagare.
- **Var:** `Game.last_word_t` (senaste inmatning som inte bara ändrar takten), `HarborOfficer._silence`, `_no_answer`, `_answered` och `welcome`, `Seat.connect`. Två nya fält med standardvärde på klassen; en äldre sparfil räknar den senaste inmatningen som ett ord.
- **Mätt** (`kalibrering/tyst_kapten.py`, serverns väg in, Karibien, 24 spel per rad): `tid 5` strax efter eller sent efter frågan gav uppdraget i 0 av 24, nu i 24 av 24, efter 60 verkliga sekunder i median. Clyde och
  Norska havet 0 ⇒ 6 av 6 per hav och rad, Barents 0 före och efter. Den som tiger helt, svarar ja eller nej eller ger en annan order får samma rapporter i samma sekund (132 spel).
- **Känt:** håller en annan kapten eller världens tak havet långsammare än takten han valt tar det längre än en minut (`tid 5` i ett hav som går i tid 1: 277 s).
  Den som tigit i `tid 1` i över fem minuter innan frågan kommer, medan en annan kör `tid 10`, får uppdraget efter omkring 6 s: han räknas inte när havets takt bestäms.

<!-- 2026-12-27-varldens-slut-borta.md -->
## 2026-12-27 – Facit och dagarna också när hela världen slutar (VS1)

- **I spelet:** var du utloggad när hela världen slutade (kriget, avtalet) säger menyn nästa gång varför, och visar facit för din egen patrull och patrullen dag för dag, som när bara din båt slutar. En gång,
  på svenska eller engelska. "B-59 kallades hem från Norska havet medan ni var borta: krisen löstes, och världen har börjat om." Förut stod bara varför, i den nya båtens logg.
- **Gäller alla hav**, också båtar som vilade och dem i ett pass. Spelar andra klart i havet lever din båt tills de är färdiga, och du kan gå ombord. En båt på väg mellan haven följer med till den nya världen, som förut.
- **Oförändrat:** den som är inne ser slutet som förut. En ändring som gör att det gamla havet inte går att läsa ger bara varför.
- **Rättat på vägen:** i det hav som självt nådde världens slut fick den som var utloggad inte ens veta varför. Lobbyn läste havets ägare när de redan var strukna (`slut_med_varlden`).
- **Också när något går sönder:** dör servern medan du läser slutet ombord väntar beskedet i menyn; förut fick en ensam kapten en ny båt utan ett ord. Ett gammalt hav som hänger eller fäller processen
  när det läses in hindrar inte den nya världen: det prövas en gång (två om processen dog), och sedan börjar havet om. Går en båts slutrapport inte att bygga får de andra sina ändå.
- **Var:** `Area._world_ends`, `_lost_away`, `_restart` och `Areas.unread` (`server/omrade.py`), `Game.end_with_world`, `Server._taken` och `LostPlace` (`server/app.py`), `varld` i `overgivna.json`. LB4:s väg i övrigt.
  Beskeden för ett stängt hav görs när det öppnas första gången i den nya världen, så slutet kostar inget. `EPOCH` är oförändrad, och ingen migrering behövs.
- **Mätt:** fyra fulla hav, 32 båtar, fulla loggar, öppnade samtidigt: 1,1–2,1 s mot 0,3–1,0 förut, högst 8 MB mer minne som mest, 24 kB per besked. I ett öppet hav 0,8–1,0 s. Lobbyn svarade inom 43 ms.
  Med åtta ombord i ett fullt hav står det still 0,14 s när världen slutar, och 0,1 s per kapten som läst klart (Mac).
- **Prov:** `tests/test_varldens_slut.py`, och en riktig server med 32 båtar som dödades mellan slutet och inloggningen, i två flikar.

<!-- 2026-12-26-anfall-som-gar-att-na.md -->
## 2026-12-26 – Inga anfall på en konvoj som redan är borta (UT6)

- **I spel:** staben gav ibland order att anfalla en konvoj ur kalendern efter ett läge på båten som var timmar gammalt. Konvojen var då redan förbi, och uppgiften ströks
  som missad nästan samtidigt som ordern hördes. Nu ger staben inget anfall ur kalendern när den inte vet var båten är på 5 sjömil när. Den lägger i stället upp en konvoj
  runt båten, som när kalendern är tom, eller ger ett annat uppdrag. Det gäller också när kaptenen själv begär ett anfall, och medbåtarna och de gemensamma uppdragen.
- **Vår egen rapport:** ett mål som redan gått ifrån oss blir inte längre en order att anfalla det. Båten ska kunna komma inom 2 sjömil, tidigast 10 minuter efter rapporten.
- **En order som blivit gammal i kön** prövas igen när båten hör den. Når båten inte målet från det läge staben har, byts ordern mot en ny i samma sändning, eller mot att
  fortsätta patrullera. En konvoj som lagts ut runt båten den senaste halvtimmen prövas inte: den är där. Ordern i ett pågående gemensamt uppdrag byts aldrig för den ena.
- **Två båtar** (efter granskningen): ett gemensamt uppdrag på en konvoj ger aldrig anfallet till den båt som staben inte vet var den är; hon blir spanare. Och en annan båts
  rapport blir inte en anfallsorder åt en båt, eller en medbåt, vars läge är äldre än drygt en timme. Hör hon en sådan order för sent dras den tillbaka, och den som
  rapporterade får veta att hon inte söker längre. En ledig båt hålls inte längre undan för ett eget mål som staben ändå inte ger henne.
- **Radion** säger som förut till när ett tillfälle missas eller långvågen är dålig, också när en gammal order är det enda i kön. I klartext står då bara uppgiftens nummer.
- **Oförändrat:** aldrig ett anfall i fred och kris, aldrig samma mål åt två, högst ett nytt upplägg per båt var tredje timme och ett i taget,
  och scenarierna utanför världen. Inga nya fält i sparfilerna; hav sparade med utläggning 12 och med grenen går att läsa och spela vidare, också med en gammal order i kön. Staben räknar bara med lägen som båten rapporterat.
- **Mätt** (verktygsboten, 9 h i krig, frön 1–12 i Karibien och Norska havet, 24 spel var, före ⇒ efter): anfall som ströks inom 10 minuter från att ordern hördes 3 av 15 ⇒ 0 av 13.
  Före kom 3 av de 15 ur kalendern (alla tre ströks, efter 0, 0 och 4 minuter), ett ur vår egen rapport (missat efter tre timmar) och 11 var utlagda runt båten; efter var alla 13 utlagda.
  Andelen anfall 15 av 74 ⇒ 13 av 73 uppdrag (20 ⇒ 18 %), förlorade båtar 0 ⇒ 0, tiden som jagad 45 ⇒ 45 %, luckor över 30 min 13 ⇒ 13 %.
- **Oberoende frön** (31–40, 20 spel var, granskningen): strukna 0 av 14 ⇒ 0 av 12, så vinsten i strukna order är liten och osäker. Det som försvann är de långa avstånden:
  anfall som hördes på över 20 sjömil 3 av 14 ⇒ 0 av 12. Andelen anfall 24 ⇒ 20 %.
- **Säger inget om svårigheten:** verktygsboten löste inget anfall, varken före eller efter. Sju av de 13 pågick ännu när passet på 9 timmar tog slut.
- **Var:** `sim/campaign.py` (`_choose`, `_astray`, `_stale`, `_order_due`, `_renewed`, `FRESH_S`), `sim/samarbete.py` (`_convoy_pair`), `sim/svaret.py` (`_free_boat`, `_own_find`, `_meet_own`, `SHOT_NM`, `SHOT_AFTER_S`), mätningen `kalibrering/anfall_i_krig.py`
  (varje anfall för sig, `ut=`). **Tester:** `tests/test_uppdrag.py`, `tests/test_svaret.py`, `tests/test_samarbete.py`.

<!-- 2026-12-26-bjud-in-en-kamrat.md -->
## 2026-12-26 – Bjud in en kamrat med en kod (BK1)

- **I spelet:** den som har en båt ute kan bjuda in en kamrat, i menyn eller ombord (på telefonen i Hytten). Han får en kod på sex tecken och en länk att
  kopiera. Koden gäller en person i 30 minuter och går att dra tillbaka. Kamraten öppnar länken eller väljer "Jag har en kod", ser båtens namn och havet, och säger
  ja eller nej. Han får en båt i samma hav, och staben ger de två uppdrag ihop (BK2) så snart båda är klara. Inbjudan säger att tiden i havet är gemensam.
- **Den som redan har en båt** behåller den. Är den i samma hav, eller på väg dit, blir de ett par när båda är inne. Är den i ett annat hav får han order dit av staben
  om han säger ja, med den vanliga överfarten. Säger han nej skickas inget.
- **Platsen** hålls i tio minuter från ja och räknas i havets och världens tak, som inte är höjda. Är det fullt får kaptenen veta det innan koden ges, och kan ge en ändå
  åt någon som redan har en båt.
- **Var kamraten går in:** 8–15 sjömil från den som bjöd in, med kursen mot honom. Kraven mot fienden, jaktubåtarna, djupet och de andra båtarna går före, så i Norska
  havet blir det ibland upp till 20. Mätt med åtta frön per hav, i fred och i krig: 60 av 64 inträden blev
  8–15 sjömil, och de fyra andra, alla i Norska havet, 16,7–19,8.
- **Det servern minns:** koden och vilka två som ska mötas, bara i minnet och aldrig i en logg. En omstart glömmer dem; båtarna är kvar, och kaptenen ger en ny
  kod. Tio fel koder i timmen från samma nät, sedan nej. Texterna: `docs/SERVER.md` § 3, "Det servern sparar" och README, skrivna före koden.
- **Gammalt och nytt:** en äldre klient märker inget. En ny klient mot en äldre server visar inga rader i menyn, och ombord säger den att servern inte kan än.
- **Är den andra inte där** får båda veta det. Är kaptenen inte ombord står det på inbjudan, och staben säger till kamraten att han kan börja själv. Kaptenens sida säger när
  kamraten är inne och väntar, med knappen Gå ombord. Kommer kaptenen aldrig (båten förlorad, i ett annat hav, inbjudan tillbakadragen) säger staben det till kamraten, utan skäl. Ska
  kamraten till ett annat hav säger inbjudan att det tar flera timmar och vilken väg, och staben genast att ordern kommer.
- **Efter granskningen:** den som löst in en egen kod kunde gissa andras utan att det räknades; platsen hölls kvar i tio minuter efter en tillbakadragen inbjudan; samma sista plats
  i ett stängt hav kunde lovas två; en kod som drogs tillbaka medan den löstes in gällde ändå; ett fel i ett möte stoppade de andra.
- **Rättat på vägen:** stabens skäl till havet i den hemliga ordern ("VARFÖR HIT") stod på svenska också för den som spelar på engelska.
- **Var:** `server/inbjudan.py`, `server/omrade.py` (`hold`, `_all_held`, `pair`), `sim/entry.py` (`place_beside`), `sim/net.py` (`beside`, `pair`, `ask_area`),
  `web/client/src/kamrat.ts`. **Tester:** `tests/test_inbjudan.py`, `web/client/test/kamrat.test.ts`, `e2e/inbjudan.spec.ts` (två webbläsare mot en riktig server,
  från koden till den gemensamma ordern) och `e2e/inbjudan.mobil.spec.ts`.

<!-- 2026-12-26-det-staben-inte-vet.md -->
## 2026-12-26 – Staben vet inte genast att en kamrat gått förlorad

Sänktes den andra båten i ett av stabens gemensamma uppdrag sade staben i samma sekund att den inte var med längre. Nu har den för staben bara tystnat: efter en kvart kommer
samma ord som när en kapten loggat ut. Förloras den medan staben väntar på svaren om uppdraget kommer beskedet som när någon inte svarar,
också om den hunnit säga ja. Skadas den illa under väntan gäller samma sak tills den själv hört att den ska hem; förut fick den andra veta det inom en halv minut.

Spanaren i konvojuppdraget letar inte längre vidare i upp till fyra timmar när anfallet är avgjort. Staben ställer in hans del när anfallaren rapporterat efter det och säger hur det
gick. Hörs anfallaren inte av på 20 minuter säger den bara att rapporten inte behövs. Så var det redan för två som valt att segla ihop.
Anfallaren i ett av stabens par väntar inte på det: han får en ny order vid nästa sambandstillfälle, vare sig han rapporterat eller inte.
`sim/samarbete.py` (`_coop_gone`, `_coop_answered`, `_coop_secret`, `_coop_watch`), `tests/test_samarbete.py`. Andelarna i `kalibrering/README.md`, *Gemensamma uppdrag*, är mätta före ändringen.

<!-- 2026-12-26-dokumentationen-stadad.md -->
## 2026-12-26 – Avslutade planer och uppdrag ligger i docs/historik (DO1)

- **I spel:** inget ändrat.
- **Flyttat:** sju planer och utredningar (`FLERSPEL`, `FLERA_UBATAR`, `VARLDEN`, `GRAFIK_WEBB`, `GRAFIK_VAG_D`, `PLAN_VARLDEN_D3`, `PLAN_EN_VARLD`), skisserna och alla uppdrag
  till och med utläggning 14 ligger i `docs/historik/`. `docs/historik/README.md` säger vad som är vad. Inget är raderat, och hänvisningarna i kod, tester och dokument följer med.
  De äldre posterna i den här loggen har kvar de gamla sökvägarna.
- **Räddat ur planerna:** besluten som fortfarande gäller om världen (`docs/system/varlden.md`), klientens utseende (`docs/system/vyer.md`), botkaptenens villkor
  (`docs/system/scenarier.md`) och det som sköts på framtiden (`docs/IDEER.md`).
- **Kön:** `docs/KO.md` har bara det som återstår.
- **Kalibreringen delad:** `kalibrering/README.md` har det som gäller (hur verktygen körs, värdena, varför, de senaste siffrorna) och `kalibrering/HISTORIK.md`
  de äldre mätningarna, i samma ordning med samma rubriker. Texten är flyttad ordagrant, och varje rad finns i exakt en av dem. Hänvisar en äldre post här till ett
  avsnitt som inte finns i den första står det i den andra. En tabell under Siffrorna säger vilka gällande värden som har sin mätning i historiken.

<!-- 2026-12-26-elva-beslut.md -->
## 2026-12-26 – Elva äldre frågor avgjorda: allt förblir som det är

Kaptenen följde rekommendationen i alla elva. Inget ändras i spelet, och frågorna tas inte upp igen utan nytt skäl.

- **Inloggning:** ingen, så länge ingen faktiskt tar alla platser i ett hav (den kräver personuppgifter, `docs/SERVER.md` § 3).
- **Helikopterns torped:** av (`HeloDef.torpedo`). Med den på förlorade ja-boten 6 av 8 spel i krig.
- **Snorkel på K-114:** byggs inte.
- **Rapporten efter en jakt:** fortfarande efter tre lugna minuter, inte tio (3 av 84 spel skilde, UT10).
- **Omplaceringen:** den som begär omröstningen räknas som ett ja.
- **En spärrad spelare** ser hur länge spärren gäller, och skälet bara när servern själv spärrat.
- **`k114-admin sparka`** håller inte spelaren ute; det gör `sparra`.
- **En ensam kapten får ändra världens läge**, med samma villkor som förut. Den som skjuter utan att vara angripen kallas hem och får vänta på en ny båt.
- **En kapten får gå in när världen snart är slut**, med en kortare patrull.
- **En ny båt får ta namnet** efter en förlorad, om det är ledigt.
- **Säkerhetskopiorna räcker:** tolv per hav, högst en i timmen, och de tre senaste avslutade världarna, på samma server.

<!-- 2026-12-26-forsta-tio-tystnad.md -->
## 2026-12-26 – Den som inte svarar får det lugna uppdraget ändå (FT3)

- **I spelet:** har starpoms fråga om det första uppdraget stått i en minut (på kaptenens klocka, också i `tid 5`) och kaptenen inte skrivit något alls, ger staben det lugna uppdraget i stället för den vanliga första uppgiften.
  Frågan försvinner utan ett ord, telegrammet kommer, och starpom säger att staben gett oss det, att vi håller kurs och fart tills kaptenen svarar, och att `första uppdraget slut`
  ger lugn och ro. Kurs, fart och djup ändras aldrig utan ett ja.
- **När det inte gäller:** under isen, när kaptenen skrivit något efter frågan (då väntar vi på honom som förut, högst fem minuter), med starpom i befälet, och för den som seglar ihop med
  en annan kapten. Ett larm drar tillbaka frågan, och när den kommer igen börjar minuten om. Ett `ja` eller `nej` som kommer just när frågan försvinner räknas ändå.
- **Var:** `HarborOfficer._no_answer` och `_late_answer` (`UNANSWERED_S`), `FirstMissionOfficer.give_unasked`, `accept`, `decline` och fältet `unasked` (på klassen: äldre hav läses som förut), frasen
  `first.declined`. Boten `stum` i `kalibrering/forsta_uppdraget.py`.
- **Mätt** (Karibien genom serverns egen väg in, `tid 1`, 16 frön i fred, kris och krig, en kapten som inte säger något): uppdraget i alla 48, första kontakten inom tio minuter i 46
  (median 268–347 s). Den som svarar får exakt samma spel som utan steget, i 48 av 48.
- **Känt:** den som bara läser länge får uppdraget, och fartyget går förbi medan han läser. I Clyde går navigatörens grundråd före frågan: där kan uppdraget dröja 5–15 minuter, eller utebli.

<!-- 2026-12-26-forsta-tio.md -->
## 2026-12-26 – De första tio minuterna: det första uppdraget kommer först och tar tio minuter (FT1–FT2)

- **I spelet:** starpom frågar om det lugna första uppdraget ungefär 25 sekunder efter inträdet, före rundturen och manöverprovet. Säger kaptenen ja kommer
  stabens order inom tio sekunder, och uppgiften är det första telegrammet. Det om stabens egna ubåtar kommer i ett nyöppnat hav först med svaret på rapporten: de går in en minut efter kaptenen. Båten visas efteråt, aldrig mitt i uppdraget.
  Ett nej ger rundturen strax, och nej till allt ett vanligt uppdrag, som förut. Under isen är ordningen som den var, för där tar uppdraget en timme eller mer.
- **Kortare:** fartyget börjar 4–5 sjömil bort i stället för 6–8, och benen är kortare. Såg periskopet inget, oftast i mörker, men plottet har en lösning går vi till
  rapporten efter en titt i stället för tre. Kvaliteten kommer ur datan som förut. Starpom säger "tio till femton minuter".
- **Var:** `HarborOfficer.OFFERS`, `OFFERS_ICE` och `_at_sea`, `PassageStation.update` (`FIRST_ORDERS_S`) och `_shown_around`, `FirstTaskMixin.first_orders`,
  `ERBJUDANDEN` i `minbat.ts`. Tiderna: `FIRST_NM` och
  `FIRST_WIDE_NM` i `sim/forsta.py`, `FIRST_LEG_S`, `LEG_S`, `LEG_MOST_S` och `UNSEEN_S` i `stations/first_mission.py`. Inga nya sparade fält.
- **Mätt** (Karibien genom serverns egen väg in, `tid 1`, ja efter 8 s, 16 frön i fred, kris och krig): första kontakten inom 127 s i alla 48 och rapporten sänd efter 529 s
  i median, inom tio minuter i 42 och senast efter 707 s; förut sändes ingen inom tio minuter och 9 av 48 inom en halvtimme. Alla 48 löstes med slutord och ingen båt gick förlorad.
  Svarar kaptenen först efter 20 s är medianen 625 s. Clyde och Norska havet löstes i 48 av 48 (förut 47), tiden till rapporten gick från 17–21 till 8–9 minuter, och i Clyde i krig
  gick tre av åtta båtar förlorade förut och ingen nu. På sexton nya frön var det ingen förut och en nu: förlusterna är alltså inte visat färre, och jakten är i stort sett lika lång. Barents hav är oförändrat, spel för spel.
- **Känt:** tippar världen till krig under den första minuten avbryter telegrammet genomgången efter ungefär två minuter; uppdraget gäller, och `första uppdraget` tar upp den igen.
  Hör sonar en ny kontakt just före ett nej kommer rundturen först när det varit lugnt i fem minuter, som förut. Den som svarar långsamt hinner oftast inte rapportera på tio minuter.

<!-- 2026-12-26-inbjudan-efter-provet.md -->
## 2026-12-26 – Bjud in en kamrat, efter provet: ordern gäller, loggen följer med och orden stämmer (BK3)

Provet med två riktiga klienter, 136 spel med botar och en granskning av koden och integriteten. Siffrorna: `kalibrering/README.md`, *Två som valt att segla ihop*.

- **Den gemensamma ordern skrevs över.** Kom den samtidigt som stabens svar på det förra uppdraget ("fortsätt patrullera") läste besättningen svaret sist och glömde posten. Det
  hände i 5 av 8 spel där det första uppdraget togs. Svaret läses nu först (`paret._order_first`).
- **Seglar ni ihop med en kamrat erbjuds ni inte det första uppdraget:** det sköt upp den gemensamma ordern, som längst till 109 min. Nu 16–20 på samma frön.
- **Telefonens logg stod still efter ja till rundturen**, så att varken ordern eller frågan efteråt syntes. Rutan över flikarna byttes i samma ögonblick som svaret skrevs, och loggen
  trodde att kaptenen läste bakåt (`vyer/logg.ts`).
- **Är kamraten i ett annat hav** får han ordern att gå dit genast på långvåg, inte vid nästa sambandstid (under isen tog det en kvart vid skärmen), och inbjudan säger att
  resan tar en timme eller mer vid skärmen också i högsta takten.
- **Inbjudan i menyn** säger "har en båt i … men är inte ombord just nu" när kamraten varit inne och loggat ut, i stället för "är på väg".
- **Det servern sparar**, README och `docs/SERVER.md` § 3 säger nu vad den som har koden ser: båtens namn, havet och om kaptenen är ombord, och hur länge. Vad servern gör är detsamma.
- **Den sista platsen** i ett hav kunde lovas två när en inbjudan drogs tillbaka medan samma kamrat löste in en annan kod dit. Och mötet glöms sex timmar efter att koden använts; det kunde bli tio minuter till.
- **Småsaker:** mellanrum efter "Staben frågar" i översikten, och medbåtens "UNDER STABENS BEFÄL" på engelska i radistens fraser.
- **Tester:** `tests/test_paret.py`, `tests/test_inbjudan.py`, `web/client/test/logg-slutet.test.ts`, `e2e/mobil.spec.ts`.

<!-- 2026-12-26-inbjudan-slutgranskningen.md -->
## 2026-12-26 – Bjud in en kamrat, efter slutgranskningen: ordern vidare kommer genast, och loggen följer med igen

- **Telefonens logg** slutade följa med när kaptenen läst bakåt, bytt flik och gått tillbaka till Läget: nya rader hamnade under kanten, också stabens order. Nu följer den
  med igen därifrån (`vyer/logg.ts`, `tillSlutet`).
- **En resa genom två hav** (från Barents hav till Firth of Clyde, till exempel): i havet på vägen kom ordern vidare först efter en till tre timmar, och aldrig till den som inte gick upp
  till periskopdjup. Nu kommer den genast på långvåg, efter den hemliga ordern, och säger att resan fortsätter i stället för att patrullen är slut. Det gäller varje resa
  som kaptenen själv begärt; när staben skickar båten vidare är det som förut.
- **En kamrat som är hemkallad eller på väg åt ett annat håll** fick först höra att den andra väntar på honom och sedan nej. Nu får båda veta att det inte blir av, och kaptenen kan ge en ny
  kod genast. Har båten redan order till havet sägs bara att den andra väntar, och ordern
  kommer genast om den inte är sänd än (förut först vid nästa sambandstid).
- **En kamrat som bara passerar kaptenens hav** på väg längre bort fick höra att de seglar ihop, och sedan hände inget. Nu säger servern att båten är på väg till ett annat hav, och koden
  gäller än. Har en av de två order bort från havet där båda är tar mötet slut, och båda får veta det.
- **Startar servern om under resan** är mötet glömt. Det står nu i inbjudan, och en ny kod går att lösa in också medan båten är på väg till havet före kaptenens.
- **Stabens svar läses före den nya gemensamma ordern**, också avslagen ("tidigare order gäller") och svaren på en rapport.
- **Sparprovet** bygger två par i varje hav, så att nästa utläggning inte kan tappa dem utan att det märks, och en push av utläggning 13:s kod stoppas (`docs/SERVER.md` § 5).
- **Tester:** `tests/test_overfart.py`, `tests/test_inbjudan.py`, `tests/test_paret.py`, `tests/test_sparprov.py`, `web/client/test/logg-slutet.test.ts`, `e2e/mobil.spec.ts`.

<!-- 2026-12-26-installationen-av-kopian.md -->
## 2026-12-26 – Kopian av världen före varje byte är installerad på servern (ST4)

- **Vad det betyder:** inget ändras för spelaren. Skripten som tar en kopia av världen före varje byte ligger på servern sedan 2026-12-26, och nästa byte tar den första. En kort checklista säger hur de läggs dit, kontrolleras och tas tillbaka
  (`docs/SERVER.md` § 5, Bytet och backningen).
- **`deploy/prova.sh`** (ny) provar bytet, kopian, en version som inte svarar och backningen med datorns egna verktyg i en tillfällig mapp. `installera.sh` kör den först, och avbryter innan något ändrats om den faller: servern har
  Ubuntu 26.04 med andra grundverktyg än behållaren som skripten provades i.
- **`installera.sh`** byter varje fil i ett steg (ett byte som redan kör läser klart sin gamla), säger nej till mer än en nyckel (den andra raden hade blivit en nyckel utan spärrar), och säger att tjänsten inte är omstartad.
- **Checklistan** går att köra om: kopian av de gamla skripten skrivs aldrig över, och återgången stannar om den inte går att läsa (förut togs `k114-gemensamt` bort ändå, och varje byte därefter föll).
- **Bytet** (`k114-byt`): en server som inte hinner svara på 3 s räknas inte som nere förrän femte gången i rad, för någon kan vara inne; den gamla versionen startar också när disken inte tar emot en ny länk; och en kopia
  som väntar på att läggas tillbaka tas inte bort för sin ålder.
- **Gränserna:** `MemoryMax` 1,5 GB och `CPUQuota` 150 % är oförändrade i filen. De gäller genast vid installationen, så checklistan jämför dem med serverns först.
- **Python 3.15.3 till 3.12:** sparfilerna går att läsa och spela vidare åt båda hållen (tre frön, alla hav och pass, och lobbyn), och hela kedjan från de gamla skripten till de nya och tillbaka är provad med riktig server på en Mac.
  `kalibrering/sparprov.py --python-gammal` bygger de gamla filerna med den Python servern går på.
- **Tester:** `tests/test_deploy.py` (installationen mot en låtsad server som går, och checklistans egna kommandon, körda två gånger, avbrutna och tillbaka), `tests/test_sparprov.py`.

<!-- 2026-12-26-klar-med-sin-del.md -->
## 2026-12-26 – Klar med sin del av ett gemensamt uppdrag: en ny order också när kamraten loggat ut

Hade man gjort sin del av ett av stabens gemensamma uppdrag, och den andra kaptenen loggade ut med sin kvar, stod uppdraget som pågående och staben gav ingen ny order så
länge han vilade. Nu avslutas det när han varit borta i en kvart, och nästa order kommer vid nästa sambandstillfälle, som efter vilket uppdrag som helst. Kommer han tillbaka
inom kvarten fortsätter uppdraget. Så var det redan för två som valt att segla ihop. Sparade hav följer med: kvarten räknas från inläsningen om den inte räknats förut.
`sim/samarbete.py` (`_coop_watch`), `tests/test_samarbete.py`.

<!-- 2026-12-26-knapparna-i-litet-fonster.md -->
## 2026-12-26 – Knapparna i instrumentvyn viker också när innehållet växer, och två prov som berodde på annat

- **Instrumentvyn i ett litet fönster:** om orderknapparna ryms mättes bara när fönstret bytte storlek. Bröts lamporna eller skylten på en rad till efteråt (luckan öppen,
  starpom har befälet) låg allt kvar och klipptes nederst. Nu mäts det om i nästa bildruta när innehållet ändrat höjd, aldrig annars, och utan att pendla.
- **Provet av knapparna** föll i Actions fast skärmen var rätt: i 760x500 ryms allt på Linux med 2 px över, men inte på Macen, och provet blev grönt bara när det hann läsa läget
  från förra storleken. Storlekarna är nu entydiga och går varannan gång framme och gömda, och provet låter innehållet växa i samma fönster.
- **Provet av ett riktigt slut** delade Karibien med inbjudans prov, vars kaptener gick sin väg: havet väntar då två minuter på var och en, och klockan stod still. Det skjuter nu i Barents hav, där inget annat prov
  är på den servern. Spelet gör som det ska.
- **Var:** `plats` och `matOm` i `web/client/src/vyer/central.ts`. **Prov:** `e2e/instrument.spec.ts`, `e2e/slutet.spec.ts`.

<!-- 2026-12-26-larmens-rattningar.md -->
## 2026-12-26 – Felen bakom nattens larm är rättade (LA1)

- **I spel:**
  - Radion ber inte längre om periskopdjup medan navigatören mäter öppningen i isen, och inte om masterna när båten ligger stilla under nyis: antennen kommer inte igenom.
    Stänger sambandstiden säger hon varför ("Det är nyis ovanför …", ny fras på svenska, engelska och ryska).
  - Duellen och avledningen får sina tre timmar från det att telegrammet hörs, inte från det att staben skrev det.
  - Det första uppdragets påminnelse vänder inte ett råd från en annan station som kaptenen just följt.
  - Gamla kvitton ("smygmotor") sägs inte när kaptenen kommer tillbaka efter en vila.
  - Medan djuproden sitter fast står kaptenens beordrade djup kvar, och båten går tillbaka dit när de är loss.
  - Är båten redan uppe för fraktfartyget stannar den uppe till sju sjömil (förut fem): plottets läge hoppar när fartyget byter beteckning.
- **Mätt och inte infört:** samma villkor upp som ned nära en trolig jagare, och en längre titt i grov sjö (siffrorna i `kalibrering/README.md`, Larmens rättningar).
- **Oraklet:** starpoms "Verkställ" till olika råd, råd med olika order, den tillfälliga farten, den trånga råken, kursen från grundet och båten som väntar på kaptenens svar larmar inte längre
  i onödan. Varje undantag har ett test åt båda hållen.
- **Var:** `sim/stations/radio/station.py`, `sim/campaign.py` (`deliver`), `sim/stations/first_mission.py` (`_turns_followed`), `sim/sea.py` (`_drop_stale`), `sim/ownship.py` (`_trim_step`),
  `sim/stations/steps.py` (`FREIGHT_STAY_NM`), `kalibrering/orakel.py`, `varldsorakel.py`. Tester: `tests/test_larmens_rattningar.py`.

<!-- 2026-12-26-loggen-kommer-tillbaka.md -->
## 2026-12-26 – Loggen finns kvar när kaptenen kommer tillbaka (LB1, LB3)

- **I spelet:** laddas sidan om, loggar kaptenen in igen eller startar servern om står det besättningen sagt kvar i loggen, på spelarens språk, med datumet när den har flera dygn. Den följer
  med båten till ett annat hav, genom passen och när staben byggt om havet, och börjar om med en ny båt. Förut kom bara ordern och de senaste telegrammen tillbaka. Kaptenens egna order
  sparas inte och kommer inte tillbaka; kvittenserna säger vad som gjordes. Efter ett avbrott skrivs bara det som missades. Efter en överfart
  står klockslagen som de var när det sades, också när det nya havets klocka går efter; då backar klockan i loggen vid överfarten, ibland
  över midnatt. Har båten varit i flera hav står därför havets namn efter datumet ("21 oktober, Karibien"), och raderna i den ordning de sades.
- **Tak:** 400 rader per båt: de 150 senaste, och av de äldre telegrammen och de viktiga händelserna längst.
- **Var:** `sim/patrullogg.py`, `Logbook.log`, `Seat.connect` och `Seat.push`, `scenario/inpassering.py` (`bring_log`), klientens `Logg.tidigare`. `docs/SERVER.md` § 3 och menyns sida Det servern sparar
  säger det. Äldre sparfiler läses utan logg, och `EPOCH` är oförändrad.
- **Mätt** (Karibien i krig, 8 båtar, 3 h): sparandet 384 ⇒ 393 ms, filen 1,80 ⇒ 1,91 MB packad, 0,9 MB mer minne per hav. Fingeravtrycket är oförändrat (24 scenarier, två frön, 60 min).
- **Prov:** `tests/test_patrullogg.py`, `web/client/test/loggbok.test.ts`.

<!-- 2026-12-26-patrullen-dag-for-dag.md -->
## 2026-12-26 – Patrullen dag för dag i slutrapporten (LB2, LB3)

- **I spelet:** när patrullen är slut, också när båten förlorats, går den att läsa dag för dag sist i slutrapporten: dagen som rubrik, vad vi hörde, vad vi gjorde och vad som kom
  i några meningar, och de rapporter som betydde mest (högst åtta om dagen, fem på en patrull som är längre än fyra dagar), med stabens uppgifter i klartext. "Ur dagens logg" fäller ut
  resten. Allt är ur det besättningen rapporterat; facit står för sig, som förut. Berättelsen ersätter listan "Viktiga händelser".
- **Flera hav:** varje hav har sina egna dagar med havets namn i rubriken ("Den 22 oktober, Firth of Clyde", sedan "Den 21 oktober, Karibien"), i den ordning de var. Haven har var sin klocka,
  så samma datum kan komma två gånger. Slutet står alltid sist, under dagen då patrullen slutade.
- **Slutrapporten öppnas från början** i stället för vid slutet, och knapparna Ny båt och Till menyn står fast nederst medan ni läser.
- **Loggens tak** gallrar nu efter vikt: en lång jakt tränger inte längre ut patrullens första dag.
- **Rättat:** vår egen rapport om ett namngivet sovjetiskt fartyg blev delvis svensk på engelska, och likaså raden i facit om ett sovjetiskt fraktfartyg som uppgift.
- **Var:** `sim/berattelse.py`, `patrullogg.WEIGHT` och `marks`, `Seat._with_story`, klientens `vyer/dagarna.ts`. Byggs när slutet sänds och sparas inte. `EPOCH` är oförändrad.
- **Mätt:** 102–105 kB i slutets sändning vid 400 rader (10–11 kB packat). Fingeravtrycket är oförändrat (24 scenarier, två frön, 60 min).
- **Prov:** `tests/test_berattelse.py`, `test_patrullogg.py`, `test_inbjudan.py` (kamraten läser bara sin egen båts logg), `web/client/test/slutet.test.ts`, `e2e/slutet*.spec.ts`,
  `e2e/mobil.spec.ts` (loggen efter en omladdad sida på telefonen, båda språken).
- **Kvar:** den som var borta när båten slutade får beskedet och facit i menyn, men inte berättelsen (`docs/TODO.md`).

<!-- 2026-12-26-pingtakten.md -->
## 2026-12-26 – Pingtakten gäller en och samma jagare, och marginalen under skiktet är mätt

- **I spel:** sonar ropar "Pingtakten har ökat kraftigt" när en och samma jagare pingar tätare, inte när två eskorter i nästan samma bäring pingar om vartannat (AN2). De falska
  larmen blev en tredjedel till hälften så många. Den som verkligen anfaller larmas som förut: nästan alltid på samma ping, någon gång på nästa, och i enstaka fall 15–70 s senare när han är långt borta. En patrullbåt som
  ligger några hundra meter bort när anfallet börjar larmas också i tid (rättat efter slutgranskningen).
- **Det sonar hör:** styrkan skiljer dem åt. Hörs två eskorter lika starkt i samma bäring går det inte, och då kan larmet fortfarande vara falskt.
- **Bieffekt:** ett falskt larm fick båten att gå undan innan någon hittat henne. Utan det har jagarna oss 3,5 ± 0,8 procentenheter längre i Norska havet och Karibien i krig. Förlusterna
  skiljer sig inte säkert (2 ⇒ 4 på 256 par spel).
- **Marginalen under språngskiktet** i råden ned undan radarn och flyget är som förut (AN3): 15 och 20 meter gav ingen vinst i Norska havet och Karibien. I Clyde i krig är det inte avgjort (44 ⇒ 25 förlorade på 144 par, mäts om på nya frön). Hinner skiktet förbi säger sonar till.
- **Scenarierna** har samma utfall som baslinjen. Sparfiler läses som förut.
- **Mätt:** `kalibrering/README.md` (Pingtakten och en och samma sändare; Marginalen under skiktet i djupråden).
- **Var:** `_pace_up` i `sim/stations/sonar_room.py`; mätningarna `kalibrering/pingtakt.py` och `skiktmarginal.py`, också i Actions (`matning_ci.py pingtakt`, `skiktet`). **Tester:** `tests/test_pingtakt.py`.

<!-- 2026-12-26-raden-fram-till-skottet.md -->
## 2026-12-26 – Råden fram till skottet, och fara utan råd

**I spel.** Har du order att anfalla, eller har du i krig själv valt målet, och är skottet nära, säger vakthavande "skjut först, vik undan sedan" i stället för att ta båten till 220 meter när
eskorten börjar pinga. Han säger vad som fattas för skottet: djupet, farten, kursen eller en ping för avståndet. Båten går ändå före: laddningar, en torped, öppnade luckor eller en jagare inom
0,8 sjömil ger undanmanövern direkt, och svarar du nej på det viker han undan resten av jakten. Bara ett stort fartyg räknas som mål. När torpederna är ute kommer rådet undan.

Bombas båten på botten på grunt vatten föreslår maskin nu att lätta också där, och navigatören föreslår varken botten eller vraket så länge laddningar fallit de senaste fem minuterna.

**Siffrorna** (`kalibrering/README.md`, Anfallet före undanmanövern och Fara utan råd). 180 anfall med samma frön: 27 ⇒ 55 skott, 7 ⇒ 18 sänkta, 0 ⇒ 2 förlorade båtar (för få för en slutsats),
och båten jagad 25 ⇒ 36 minuter. Den som skjuter blir jagad. Av åtta larm om fara utan råd var fyra falska, och oraklet är rättat; de andra fyra är borta. En gir ur bombmönstret är
prövad på 240 förlopp och gav ingen vinst.

**Inte infört.** Att rapporten väntar medan en helikopter letar nära (HE1): i 600 spel kom lika många rapporter fram, i median tio minuter senare, och båten jagades lika länge
(`kalibrering/README.md`, Sändningarna och jagarna).

**Var det bor.** `sim/stations/attack_hold.py`, `evasion.py`, `officer.py`, `engineering.py` (`_shallow_lift`), `navigation/bottom.py` (`CHARGED_LATELY_S`), `kalibrering/orakel.py`,
`kalibrering/anfallsrad.py` (parat mot en commit, `matning_ci.py anfall`).

<!-- 2026-12-26-raden-och-skiktet.md -->
## 2026-12-26 – Råden och skiktet, anfallet som inte tog slut, och annat mellan delarna i utläggning 13

- **Ned undan radarn och flyget:** på natten ligger språngskiktet djupare än 60 meter, och rådet "djup 60" lade båten ovanför det, där hon hörs. I världen går råden nu
  under skiktet som sonar mätt det, och 20 meter under det när 60 inte räcker, om botten tillåter: oftast 90 meter på natten och 60 på dagen. Starpoms väg ned efter en obesvarad rapport också, när båten inte
  har något djup att gå tillbaka till. Mätt i Norska havet i krig, natt, 36 frön à 4 timmar: 10 förlorade på 60 meter, 1 på 90 (3 i versionen som ligger ute, på 60).
  Tiden som jagad är inte tillbaka: 31 procent ute, 43 på 60 meter och 41 på 90. Den som själv håller 60 meter mot sonars råd hörs på natten, som tänkt.
- **Anfallet tar slut:** en konvoj som bara setts i periskopet räknades fram för alltid. Navigatören styrde mot den i timmar, radion väntade på skottet, och vakthavande bad om samma
  titt tio gånger. Nu slutar navigatören efter 30 minuter utan att någon sett eller hört den (60 när plottet har baskursen och periskopet håller konvojen; en som sonar tappat stryker plottet efter 30) och säger det, och tre tomma titter i rad räcker.
- **Utanför havets kant** ber sonar och plottet bara om kurser nära vägen in, och navigatören säger inte "på väg ut" när vi redan går inåt.
- **Botten** föreslås inte medan ordern är att följa ett fartyg, söka upp ubåten eller hitta jagarna vid linjen, under ett anfall eller strax efter rådet om kursen mot ett uppdrag, om ingen jagar oss.
- **Under isen** säger radion att vi behöver öppet vatten i stället för "sänd rapport, så går den", och navigatören föreslår ingen fix när periskopet inte kommer upp. Fixen gäller också scenarierna.
- **Kursen mot ett mål som går ifrån oss** föreslår navigatören inte när den för oss ut ur havet: han bad oss vända in strax före och strax efter.
- **Anfall efter en missad sambandstid:** en båt som inte hört staben får ingen konvoj ur kalendern när staben inte vet var hon är, men väl en som läggs ut runt henne. En spärr mot
  alla anfall prövades och togs bort: 3 hörda anfall med den och 6 utan (32 spel à 5 timmar i krig, Karibien och Norska havet), inga strukna inom tio minuter och inga förluster i någondera.
- **Skiktet som stigit förbi oss** ger inte längre ett onödigt djupt råd (100 meter där 80 räcker).
- **Krigsutbrottet på långvåg** räknas som att båten hört staben: den som missat en order i krisen kan få ett anfall som första uppdrag i kriget.
- **Ny båt efter slutet, och Lämna båten:** klienten hämtar kortet för havet staben lär välja, så att servern slipper skicka det.
- **Provköraren:** upp för att lyssna och ned igen är inget vänt råd, och titter som inget visar räknas som tjat.
- **Scenarierna** är som förut (fingeravtrycket, alla lika). Sparfiler påverkas inte.
- **Var:** `hiding_depth` i `sim/stations/base.py`, `below` i `layer.py`, `_attack_target` i `navigation/steering.py`, `_looked_in_vain` i `officer.py`, `inside` och `_settle_proposal` i
  `navigation/bottom.py`, `_suggest_task_course` i `navigation/station.py`, `urgent` i `sim/campaign.py`, `nyFranStaben` i `web/client/src/main.ts`. **Tester:** `tests/test_utl13_helheten.py`, `test_orakel.py`, `kortfil.test.ts`.

<!-- 2026-12-26-radio-moskva-kriget.md -->
## 2026-12-26 – Radio Moskva hörs också när kriget bryter ut

De tio sändningarna om det som kan utlösa kriget (det sänkta lastfartyget, beskjutningen av tankfartyget, luftstriden över Kuba, varningarna och regeringens förklaring) var bara text. Nu
läses de upp på ryska av samma röst som de andra, genom samma brus, och texten står bredvid. Klienten hämtar en sändning i taget, när den hörs. `web/spela_in_radio.py` spelar nu bara in
det som saknas (`--alla` gör om allt), så att de äldre inspelningarna inte ändras.

<!-- 2026-12-26-referensbilderna.md -->
## 2026-12-26 – Klientens referensbilder kommer bara från GitHub (RB1)

- **I spel:** inget ändrat.
- **Förut** fanns två uppsättningar av de 72 referensbilderna, en från Macen och en från Linux, och båda skulle göras om vid varje ändring av utseendet. Nu finns bara de från
  Linux, `web/client/bilder/referens/linux/`. Varje bild som togs bort har sin motsvarighet där.
- **Jämförelsen går bara i GitHub Actions** (`uv run python tests/ci.py bilder=1`). `npm run bilder` och `npm run bilder:uppdatera` på en egen dator säger det och hur nya bilder
  hämtas; de gör inga bilder och faller inte. `tests/valj.py` påminner i stället för att köra den.
- **Nya bilder:** artefakten `bilder` har nu också bilderna som flyttat, inte bara de som saknades. `tests/ci.py` lägger båda slagen i `web/client/bilder-ci/nya/` med referensens
  namn, färdiga att se igenom och kopiera.
- **En bild utan referens fäller jobbet.** Förut skrevs den och jobbet blev grönt, fast vyn inte jämförts med något. `tests/valj.py` säger på sista raden när bilderna inte är
  jämförda, och slutprovet för en utläggning körs med `alla=1 bilder=1` (`docs/ARBETSSATT.md`).
- **Var:** `web/client/bilder.mjs` (ny), `playwright.bilder.config.ts`, `tests/ci.py` (`fetch_images`), `tests/valj.py`, `.github/workflows/tester.yml`; beskrivet i `web/README.md`
  (Bildjämförelsen). Tester: `web/client/test/bilder.test.ts`, `tests/test_ci_rapport.py`, `tests/test_valj.py`.

<!-- 2026-12-26-skiktmarginalen-clyde.md -->
## 2026-12-26 – Djupråden under skiktet i Clyde mätta om: ingen ändring

Vakthavandes råd ned undan radarn och flyget står kvar som de var, också i Clyde. Första mätningen antydde att båten klarade sig bättre med större marginal under språngskiktet (44 mot 25
förlorade i krig), men flera av de spelen var i praktiken samma spel. På 224 nya par förlorades 55 båtar med dagens marginal och 41 med 15 meter (p 0,07). En liten vinst är trolig men
inte visad, och en kapten som bara följer råden märker ingen skillnad (17 mot 16). Mätningen står i `kalibrering/README.md`, *Marginalen under skiktet i djupråden*.

<!-- 2026-12-26-suliko-borttagen.md -->
## 2026-12-26 – Suliko är borttagen ur spelet (SU2)

- **I spelet:** Radio Moskva läser bara nyheter, i startmenyn och i radiohytten (kaptenens önskan). Startmenyns egen musik är kvar.
- **Var:** `web/suliko.py` och raden `radio.music` är borta; `web/client/src/ljud/` (`moskva.ts`, `ljudbord.ts`, `menyljud.ts`), `sim/stations/radio/cabin.py`.
- **Rättat på vägen:** föll hämtningen av en nyhet i radiohytten försöker klienten igen nästa gång den läses.

<!-- 2026-12-26-vagen-in-med-musen.md -->
## 2026-12-26 – Vägen in: ett klick räcker, och orden en ny kapten möter (FT4)

- **Menyn på datorn:** ett klick på raden som redan är vald går vidare, som Enter. "Gå in i världen" är vald från början, så en ny kapten går ombord med ett klick; förut hände
  ingenting utan dubbelklick. Ett klick på en annan rad väljer den. Ett dubbelklick går vidare en gång, och dess andra klick gör ingenting med det som hann komma under pekaren
  (en sida, "Tillbaka till menyn"). Raden längst ned och beskrivningen säger det. På telefonen är det som förut: raden väljer, knappen startar, och ett dubbeltryck startar en gång.
- **Slutbladet över menyn** (båten slutade medan kaptenen var borta): ett dubbelklick på det stängde bladet och gick ombord i en ny båt, om raden "Gå in i världen" låg under
  pekaren. Felet är äldre än FT4. Nu räknas inget dubbelklick som började före menyn; ett eget klick på raden går in som vanligt.
- **Ordern på fjärrskrivaren:** ett klick skriver klart ordern, nästa tar befälet, och foten säger det. Klick den första halvsekunden räknas inte (de hör till menyn), inte heller ett
  dubbelklick eller ett klick just när ordern blev klar, och den som drar för att markera text klickar inte. Telefonens knapp har samma spärr.
- **"Flera båtar i samma hav …"** står i loggen i världen bara när en annan kapten är inne när ni tar befälet. Förut fick alla raden, också den som var ensam: klienten räknade havets
  platser. I ett rum för två (utvecklingsläget) står den alltid, för där väntar tiden på den andra. Uppgiften fanns redan i platsraden, så kontraktet är orört.
- **På engelska** stod tre saker på svenska: "INGEN KAPTEN ÄR DÄR NU" sist i ordern, steget "lyssna" i uppdragsrutan och "avd" över telefonens ubåt. De är nu "NO CAPTAIN IS THERE NOW",
  "listen" och "compts". Provet av ordboken hoppar över ord utan stor bokstav (de ser ut som nycklar) och ser inte versalerna i skälet; de prövas nu för sig.
- **Var:** `meny.ts` (`klicketGick`), `skarm.ts` (`fjarrklick`, `befalet`), `mobil/skarm.ts`, `main.ts` (`vanta`), `sim/en/ord_klient.py`, `ord_overfart.py`, `ord_sidorna.py`.
  **Prov:** `test/klicken.test.ts`, `e2e/klicken.spec.ts`, `e2e/klicken.mobil.spec.ts`, `e2e/slutet.spec.ts`, `test_a_new_captains_first_minutes_are_english`.
- **Bilderna:** `meny-morka` och `meny-ljusa` ändras (raden längst ned och beskrivningen) och görs om i Actions.

<!-- 2026-12-25-arbetslistan.md -->
## 2026-12-25 – Arbetslistan genomgången (UT5)

- **I spel:** ingenting.
- **Listan:** hela `docs/TODO.md` är prövad mot koden och loggen. Det som var gjort eller besvarat är struket. Jobben som låg bland besluten står nu under Köra om, Prova för hand och Utreda,
  och det som är prövat utan att införas står för sig.
- **Beslut som väntar på kaptenen:** tretton frågor, var och en med en rekommendation. Inget av dem hindrar något: allt fungerar som det är.

<!-- 2026-12-25-djurljuden.md -->
## 2026-12-25 – Djuren vid bankerna

- **I spel:** i gryningen och skymningen kan sonar höra ett svagt ljud utan propellrar och maskin nära en bank: valar, eller i Karibien räkor som
  knäpper med klorna. Han säger att han lyssnar, och en stund senare vad det är: "Inget fartyg, jag släpper det." Tystnar
  det innan han vet säger han det, och ligger en kontakt åt samma håll säger han att den är något annat. Högst två gånger på en patrull,
  med minst åtta timmar emellan, och aldrig medan de jagar oss eller en fara pågår. Ljudet blir ingen kontakt i plottet och ger aldrig stridslarm,
  råd eller en rad till staben. I vattenfallet står `≈` (djur, i teckenförklaringen) medan han lyssnar, och det hörs i hydrofonen: två nya ljud, syntetiserade som de andra.
- **Gamla frön:** djuren drar ur egna slumpströmmar. Alla 24 scenarier i 30 minuter (ett frö) och sex av dem i tre timmar (två frön) ger samma
  rapporter, lägen och vyer som före, utom djurens egna rader, som kom i ett av de tolv längre spelen.
- **Sparfiler** från före går att läsa. Ett hav som redan pågår får inga djur förrän det byggs om.
- **Struken idé:** stjärnfix i skymningen, som redan finns (`navigation/fixes.py`).
- **Var:** `sim/wildlife.py`, `SonarStation._animal`, `sim/stations/animals.py`, `synth_whale` och `synth_shrimp` i `ui/audio.py`, `web/ljud.py`,
  klientens `klang.ts` och `transienter.ts`. Beskrivet i `docs/system/hav.md`, Djurljuden. Tester: `test_wildlife.py`.

<!-- 2026-12-25-dokumentationen-mot-koden.md -->
## 2026-12-25 – Dokumentationen beskriver spelet som det är byggt nu

- **I spel:** inget ändrat. Bara dokumenten, lästa mot koden; beteenden i löptext och äldre mätsiffror är inte prövade en för en.
- **Helheten:** `docs/system/arkitektur.md` börjar med delarna, vägen från sanningen till skärmen och tillbaka, ett tick, processerna på servern
  och var nytt läggs. `docs/SERVER.md` har en skiss, en filkarta och datamappens filer, `web/README.md` klientens delar fil för fil, och
  `docs/ARBETSSATT.md` flödena i Actions.
- **Rättat:** världens hav, uppläggen, passen, vädret, takten, menyn och klientens vyer i `docs/system/`; README på båda språken.
- **Planer och utredningar** (`VARLDEN`, `FLERSPEL`, `FLERA_UBATAR`, `PLAN_*`, `BYTET`, `GRAFIK_*`) säger överst vad som blev byggt och var det bor;
  texten under är historik.

<!-- 2026-12-25-fler-anfall-i-krig.md -->
## 2026-12-25 – Fler anfallsuppdrag i krig

- **I spel:** i krig ger staben oftare ordern att anfalla en konvoj i Karibien och Norska havet. Den som går in får som förut något annat först, sedan är ett
  anfall på tur, och därefter vart fjärde uppdrag. Når båten ingen av kalenderns konvojer läggs en ut runt henne, som mest ett upplägg var tredje timme.
  Aldrig två anfall i rad om något annat går att ge, och aldrig till en båt vars torpeder eller skrov tar henne hem. En kapten som var i havet när kriget bröt ut kan
  få anfallet som nästa uppdrag.
- **Inget anfall som inte går att hinna:** har båten missat sambandstillfället och staben inte längre vet var den är (mer än 5 nm osäkert) dras ett
  ohört anfall tillbaka, för konvojen kan redan vara förbi. Något nytt anfall kommer inte förrän båten hört staben igen. De sista två
  timmarna före hemkallelsen får ingen ett anfall på tur. Begär kaptenen själv ett anfall prövas det som förut.
- **Oförändrat:** i fred och kris inget anfall. Clyde och Barents har ingen konvoj och får inget anfallsuppdrag, som förut. Medbåtarna får bara det som
  blir över ur kalendern. Vapnen är fortfarande kaptenens sak. Äldre sparfiler går att läsa (ett nytt fält med standardvärde).
- **Mätt** (hela pass på 9 h i krig, frön 1–6 i de två haven, före ⇒ efter, 36 spel var): anfall 8 av 96 uppdrag ⇒ 20 av 96 (8 ⇒ 21 %). Ja-boten 0 av 29 ⇒ 4 av 30,
  verktygsboten 4 av 35 ⇒ 7 av 32, starpom i befälet 4 av 32 ⇒ 9 av 34. Två anfall i rad 1 ⇒ 0. Tiden som jagad: ja 32 ⇒ 29 %,
  verktyg 45 ⇒ 43 %, starpom 17 ⇒ 18 %. Tiden i luckor över 30 min: ja 27 ⇒ 29 %, verktyg 13 ⇒ 14 %, starpom 39 ⇒ 42 %.
- **Valda men inte hörda:** staben valde 33 anfall, och 20 nådde båten. Resten missades vid sambandstillfället eller valdes sist i passet. Konvojen
  som lagts ut går då kvar i havet.
- **Förlusterna är inte mätta för en kapten som skjuter:** botarna här förlorade 1 ⇒ 0 båtar, men de genomförde inget anfall, så talet säger inget om
  risken och är inget skäl för hur stark eskorten är. Granskningens grova bot som går in för att skjuta (24 försök, 16 sköt) förlorade 2 båtar, båda i Karibien. Eskorten
  och andelen ska inte ändras förrän en skjutande bot mätts i Actions, minst 50 anfall per hav.
- **Var:** `sim/uppdrag.py` (`_attack_turn`, `_attack_task`, `ATTACK_FIRST`, `ATTACK_EVERY`, `ATTACK_LEFT_S`), `sim/campaign.py` (`_staff`, `Assignment.unheard`), mätningen `kalibrering/anfall_i_krig.py`. **Tester:** `tests/test_uppdrag.py`.

<!-- 2026-12-25-forkontrollen.md -->
## 2026-12-25 – Det billiga prövas före en svit i Actions

- **I spel:** ingenting. Ett slutprov i utläggning 11 föll efter 25 minuter på att ändringsloggen inte var i takt, ett annat på ett odefinierat
  namn. Båda går att se på ett par sekunder.
- **Var:** `tests/forkontroll.py`. `tests/ci.py` kör ruff (F821, F823) och ändringsloggens test innan något pushas och stannar om något faller, med
  allt som är fel på en gång. Med `alla=1` stannar den också om en post väntar på att byggas in, och alltid om en inbyggd posts fil är
  ospårad (den följer inte med pushen). `tests/valj.py` kör samma ruff före testerna när Python ändrats.
- **Ruffs version** står bara i `tester.yml`: kommandot läses därifrån, och ett test vaktar det. Går ruff inte att hämta blir det en varning;
  finns versionen inte stannar den.
- **Ospårat som inte följer med pushen** stannar inget: ett utkast till en post blir en varning.
- **Provat:** kontrollerna tar ett par sekunder; planterade fel stannar före pushen (`tests/test_forkontroll.py`). Reglerna i `urval.far_valja` är orörda.

<!-- 2026-12-25-haven-posten-isen.md -->
## 2026-12-25 – Sparandet fyra gånger snabbare, posten, beredskapen för ubåten och fixen i råken

- **Havet står still kortare när det sparas** (S10): 2,2 ⇒ 0,6 s för ett hav med åtta båtar efter fyra timmars krig. Sonarrummets ljud packas som kolumner i
  filen (`sim/ljudminnet.py`). Ingenting gallras, och vyerna är oförändrade. Äldre filer läses som förut. En äldre version läser de nya men saknar då de gamla ljuden i profilen.
- **Staben och besättningen är ense om posten** (`bevakning`) och avledningen: de är klara när besättningen säger det. Staben räknade på båtens sanna läge, som ingen
  ombord vet, och kunde ge nästa order medan båten ännu bevakade.
- **Starpom säger när han inte hinner:** når han inte målet med `direktiv posten` i farten han har ligger det en lapp om hur nära vi kommer, och när.
- **Beredskapen för ubåten i krig** kommer också när sonar säger "trolig ubåt" och har hållit henne i tre minuter på en dålig lösning. I den korta duellen
  kommer den före 19 av 24 torpeder (17 förut), på fröna där regeln ställdes in 30 av 32 (18). Inget falsklarm på de nya fröna, och lika många stridslarm.
- **Under packisen** tas fixen i råken innan vi går ned mot nästa post. Förut trängdes den undan, och båten gick upp för samma fix upp till fyra gånger på 45 minuter.
- **Rapporterna om fartygen efter rådens ordning:** 256 nya spel per version visar inget tapp i Karibien (34 av 128 båda) och ett som inte är säkert i duellen
  (87 mot 77). Inget ändrat. Siffrorna i `kalibrering/README.md`.
- **Prövat och förkastat:** att radion väntar tio minuter innan den vill upp igen i råken (missade sambandstider 38 ⇒ 54). Kvar som fråga, liksom avståndet till
  patrullbåtarna vid inträdet i Clyde i krig (`docs/TODO.md`).

<!-- 2026-12-25-helheten-utlaggning-12.md -->
## 2026-12-25 – Slutgranskningen av utläggning 12 som helhet

- **Posten vid uppdateringen:** hade besättningen redan sagt att bevakningen är klar när servern uppdaterades, och staben inte hunnit avgöra den, blev
  uppdraget missat. Radion antecknar det nu för staben när en äldre båt läses in, och säger inget nytt till kaptenen.
- **Högtalaren i hytten:** hade telefonen redan satt tiden till 1 utan att kaptenen svarat, och högtalaren sedan ropade, gällde en annan kaptens tid 10 medan
  båten var i fara. Nu går havet i tid 1 som utlovat.
- **Starpoms två lappar** med `direktiv posten` säger inte längre emot varandra: när områdets kant hindrar oss lade han först "vi kommer inte närmare
  posten" och fem minuter senare "som närmast 4 sjömil" i samma fart. Nu gäller det han sagt tills farten ändras eller målet har gått förbi.
- **Sparfilens ljud** (`sim/ljudminnet.py`) kommer tillbaka precis som de var, också None, tider med decimaler och `True` för sig från `1`. Filerna är desamma för
  det spelet skriver i dag.
- **Namnen i sjökortets kant** letar bara efter en plats längre in när den intill är upptagen. Förut byggdes alla platser på kortet vid varje ritning: på en
  5K-skärm kastade ritningen fel, och på en stor skärm tog den tiotals millisekunder.
- **Klart till strid för en okänd ubåt** i krig gäller också när det är en kamrat som sonar inte hunnit känna igen (2,5–4 sjömil isär: 10 av 20 frön, förut
  1 av 20). Bara beredskap, aldrig vapenråd. Kaptenens beslut: det behålls.
- **Var:** `RadioStation._note_old_post`, `DirectiveMixin._no_closer` och `_way_said`, `ljudminnet._column`, `Room._judge`, `inat` i
  `vyer/kortritning.ts`. **Tester:** `test_uppdrag.py`, `test_hytten.py`, `test_i_hytten.py`,
  `test_sonar_view.py`, `sjokortsgrund.test.ts`.

<!-- 2026-12-25-intradet-i-clyde.md -->
## 2026-12-25 – I Clyde går avståndet till fienden först när en båt går in

- **I spel:** den som går in i Clyde i krig har minst 5 sjömil till närmaste fientliga fartyg, också när havet gått några timmar och är fullt.
  Undantaget är när jagare täcker hela mynningen: då finns ingen sådan plats, och båten tar den som ligger längst bort (4,6 sjömil i ett uppställt läge).
  Förut vägdes gränsen mot avståndet till de andra båtarna, och i ett trångt hav blev det en patrullbåt eller en jagare på 3,5 till 5 sjömil.
- **Så går det till:** gränsen går före avståndet till de andra båtarna. Räcker inte försöken på måfå prövas hela det djupa vattnet kring
  inträdesplatserna, och båten tar platsen längst från de andra. Finns ingen plats alls går patrullbåten i vägen hem i hamn, som när beredskapen
  sjunker, men bara om den varken söker eller har någon, inte är med i ett uppdrag och ingen spelare kan se den, höra den eller ha dess radar på
  radarvarnaren. I krig pingar patrullbåtarna ofta när jagare är ute, och då går de sällan hem. Inget av detta hände i mätningen.
- **Efter en förlust:** två kaptener som förlorat var sin båt i Clyde kunde få exakt samma plats och kollidera, för bara avståndet till den förra
  båtens slut räknades. Nu räknas de andra båtarna också: 26 inträden, under 1 sjömil 14 ⇒ 0 (närmast 0,0 ⇒ 4,5). Slutade båten så långt upp i
  firthen att 30 sjömil går att nå gäller det fortfarande först (24 av 26), men aldrig inom 1,5 sjömil från en annan båt.
- **Mätt**, åtta krigshav med fyra botar, 47 lägen efter 1 till 4 timmar, fyra båtar in efter varandra i varje läge, samma lägen före och efter:
  inträden under 5 sjömil 70 av 188 ⇒ 0 av 188 (närmast 3,5 ⇒ 5,0). Den första in i varje läge: 2 av 47 ⇒ 0.
- **Priset:** i det trängsta kan två båtar börja närmare varandra. Under 3 sjömil 1 ⇒ 13 av 188, närmast 2,9 ⇒ 1,6; medianen 4,8 ⇒ 4,7. Bara när
  minst fyra båtar redan är ute och jaktgrupper ligger i mynningen; för den första in i varje läge är det som minst 4,1 ⇒ 4,6.
- **Oförändrat:** de andra haven och passen (samma platser i 40 hav med fienden utspridd, `entry.FIRM` är bara Clyde) och scenarierna (fingeravtrycket). Hav som
  sparats före ändringen har regeln direkt.
- **Var:** `sim/entry.py` (`place` med `firm`, `_sweep`, `enemy_nm`), `sim/undan.py` (`make_way`, `unnoticed`), `AreaDef.clear_firm`,
  `WorldTheatre.entry_place`. `entry.FLOOR_NM`. Tester: `test_entry.py`.

<!-- 2026-12-25-jagaren-under-svansen.md -->
## 2026-12-25 – Vakthavande säger till när en jagare närmar sig medan Svansen håller oss över skiktet (UT10 punkt 4)

- **I spel:** i uppdraget att skaka av ubåten akterut smyger vi på 50 meter, över språngskiktet, och då föreslår ingen att vi går under det när en jagare kommer. Det är med
  avsikt, men ingen sa det. Nu säger vakthavande till: "Jagaren S-4 pingar starkt, den är troligen inom 5 sjömil. Vi ligger kvar över språngskiktet för uppgiftens
  skull", och vad det kostar att gå ned: där når jagaren oss sämre, men ubåten hör oss bättre och kan bli svårare att bli av med.
- **En gång per jagare**, och inget förslag: valet är kaptenens. Har de oss gäller jaktens råd som förut. Finns inget djup under skiktet där vi är sägs inget.
  Tappar plottet jagaren och finner den igen under en ny beteckning, inom en kvart och åt samma håll, sägs den inte en gång till, inte heller efter en lång jakt. Orden om att ubåten akterut hör oss sämst
  sägs bara när vi smyger på 50 meter: på 28 meter, eller på turbinen, stämmer de inte.
- **När:** plottet räknar jagaren som på väg mot oss (samma regel som beredskapen, med lösningens kvalitet i ordet), eller dess pingar är så starka att den troligen är inom fem sjömil.
  Bara i världens hav.
- **Var:** `TailMixin._tail_destroyer` i `sim/stations/tail.py`, `SonarRoom.pingers_within`, frasen `off.tail_destroyer`. Ingen migrering.
- **Mätningen** (uppdraget i Norska havet, krig och kris, frön 1–12, ja-kapten, tre timmar, bestämt i förväg): det sades i 3 av 24 spel, fyra gånger, för fyra olika
  jagare. I krig frö 7 kom det 11 och 3 minuter före stridslarmet, med jagarna 2,8 och 4,1 sjömil bort. I frö 12 (krig och kris) trodde plottet på en
  osäker lösning att jagaren var 0,6 och 1,3 sjömil bort, när den var 11: därför står lösningens kvalitet i orden, som i stridslarmet strax före. Utfallet var detsamma med och utan i alla
  24 spelen: 23 klarade uppdraget, 1 förlorades. Boten följer bara förslag, så vad en kapten vinner på att veta det säger mätningen inget om.
- **Tester:** `tests/test_norska_uppdrag.py`.

<!-- 2026-12-25-kanten-fore-benet.md -->
## 2026-12-25 – Plottet väntar när navigatören vänder oss från havets kant

- **I spel:** navigatören sade "vi är på väg ut ur Norska havet, kurs 200" och plottet bad 30 sekunder senare om 078. Nu väntar plottets ben i fem
  minuter, som det redan gjorde när navigatören varnat för land och grund.
- **Var:** `sim/stations/navigation/bottom.py` (`turn_asked_t`). Funnet av provköraren (Norska havet, krig, `stavfel`, frö 1).

<!-- 2026-12-25-kanten-och-faran.md -->
## 2026-12-25 – Vägen bort från havets kant går inte före det som räddar båten (UT5)

- **Vad det betyder:** två råd åt var sitt håll kommer inte inom två minuter. Med en fara nära fick navigatörens väg bort från kanten ändå komma genast, vad det förra rådet än var:
  också sekunderna efter en gir undan ett grund eller en undanmanöver. Nu går kanten bara före råden om uppdraget, att veta mer och rutinen (nivå 3–5).
- **Var:** `apart` i `sim/advice.py` (regel g). **Tester:** `tests/test_utl12_raden.py`.

<!-- 2026-12-25-kaptenen-i-hytten.md -->
## 2026-12-25 – Kaptenen i hytten är inte borta

- **Kvar i hytten:** har ni lämnat över till starpom och gått till hytten tas ni inte längre till menyn efter 20 minuter utan order, så telefonen kan
  ringa er. Efter en timme utan en tangent gäller det också er: i tid 10 är det tio timmar i havet, mer än det längsta mellan två lägesrapporter.
  Är havet eller världen full av kaptener är det 20 minuter som förut. Starpom har befälet hela tiden, och båten är er.
- **När högtalaren ropar** får ni befälet, och har minst två minuter på er innan starpom tar det tillbaka och ni kommer till menyn.
  Är havet eller världen full gäller 20 minuter utan påslag.
- **Takten:** den som sovit i hytten i 20 minuter håller inte havet nere för de andra, och räknas inte heller som någon som vill gå fortare. Ropar
  högtalaren på honom är båten i fara, och havet går i tid 1 tills han svarat eller tagits till menyn, i högst omkring två minuter om han tiger.
- **Övergivna båtar och omplaceringen:** en båt vars kapten är i hytten är aldrig övergiven; dygnet räknas från när han gått. Han kan omplaceras och
  frågas som de andra, och svarar han inte räknas han inte. Efter 20 minuter är han inte heller en av de tre kaptener som krävs för en begäran, så att den som
  begär inte förbrukar sin timme på en fråga som ingen kan svara på.
- **Var:** `Seat.gone_idle`, `Seat.dozing` och `Room._live` i `sim/net.py`, `Area._idle` och ordern `fullt` i `server/omrade.py`. Inget nytt sparas.
  **Tester:** `tests/test_i_hytten.py`.

<!-- 2026-12-25-kontrollen-i-delar.md -->
## 2026-12-25 – Kalibreringskontrollen på sex jobb i stället för ett

- **I spel:** ingenting. Kontrollen före en utläggning tog en timme i Actions, och testsviten bredvid 20 minuter, så utläggningen väntade på den.
- **Var:** `kalibrering/kontroll.py` (`parts` delar spelen efter väntad längd ur baslinjen, `merge` slår ihop dem), `matning_ci.py kontroll [delar=6]`
  och `matning.yml` (samma jobb som de andra mätningarna, eget jobb borta). Saknas ett spel, eller finns ett två gånger, ger `ihop` inget omdöme
  (felkod 2). Söndagarnas `kalibrering.yml` är som förut, ett jobb.
- **Provat:** samma siffror i tre delar som i en körning (`tests/test_kontroll_delar.py` och tre korta scenarier).

<!-- 2026-12-25-kopian-fore-bytet.md -->
## 2026-12-25 – Bytet på servern tar en kopia av världen, och backningen är ett skript (ST4)

- **Vad det betyder:** måste en utläggning backas får kaptenerna tillbaka sina båtar som de var före den. Förut skulle kopian tas för hand, fast bytet sker av sig
  självt när ingen spelar. **Inte installerat på servern:** det gör kaptenen med kommandona i `docs/SERVER.md` § 5, Bytet och backningen.
- **Bytet** (`deploy/k114-byt`) stoppar tjänsten, packar haven, båtarna på väg och världens läge till `/opt/k114/kopior` (bara root läser), byter och startar. Går något fel på
  vägen startas den förra versionen och skälet står i läget: full disk, en trasig kopia, en packning som hänger, en tjänst som inte startar, ett skript som dödas mitt i.
- **Kopiorna** är högst tre, en per version, och högst 15 dygn gamla: med ordernas 15 dygn i filerna blir det de 30 som gäller för spelarnas text (§ 3). Sidan
  **Det servern sparar** och README säger det.
- **`k114-backa`** visar vad som försvinner och gör inget; med `--ja` packar det först det som går nu, lägger tillbaka den förra versionen med dess värld, och ångrar allt om något går fel.
- **Efter granskningen:** skripten går som root i en mapp som tjänsten skriver i. De följer inga länkar där, tar bara världens egna filer, och packar upp i `/opt/k114/backning`. En
  backning som dödas i sista stund förblir gjord; går världen inte att lägga tillbaka står tjänsten still i stället för att gå på en halv, också om datorn startar om (`/opt/k114/flyttar`);
  svarar en ny version inte får den förra sin värld från före bytet; en för stor värld eller en nästan full disk packas inte; och `k114-backa` säger om en ännu nyare version stoppas.
- **Var:** `deploy/k114-gemensamt` och `deploy/k114-backa` (nya), `k114-byt`, `k114.service` (startar inte på en halv värld), `k114-byt.service` (fem minuters gräns, får skriva i datamappen), `installera.sh`. **Tester:**
  `tests/test_deploy.py`. Prövat också med ett hav sparat av version 6: samma båtar och ägare efter bytet, den nya koden och backningen.
- **Prövat på Linux under systemd** (en behållare; vad som inte gick att pröva står i `docs/SERVER.md` § 5): bytet, full disk, 120 slumpade avbrott, strömavbrott mitt i flytten, backningen och
  installationen en gång till. **Två fel rättade:** ett hav som öppnats först efter kopian kom tillbaka ur sina egna säkerhetskopior efter en backning, så att en båt kunde finnas på två ställen;
  och `installera.sh` lägger enheterna före skripten, så att timern aldrig kör det nya bytet utan rätten att skriva i datamappen.
- **Efter granskningen på Linux:** en halv värld byts aldrig ut, packas aldrig och startas aldrig (förut kunde en förlorad anteckning ge det); den nytagna kopian är aldrig den som gallras, också om
  klockan gått bakåt; en ångrad backning lägger tillbaka havens egna kopior; bytet frågar efter rum en gång till precis före stoppet; och en enda missad fråga ångrar inte en lyckad backning.
- **Pythons version** (kaptenens beslut 2026-12-25): `k114-deploy` lägger ut med den som står i `.python-version`, 3.12, och nekar en annan. Förut tog uv den nyaste som fanns: 3.15 i Linuxprovet.

<!-- 2026-12-25-kriget-utan-spelarna.md -->
## 2026-12-25 – Kriget kan bryta ut av händelser som ingen spelare styr

- **Oftare krig:** i ungefär sex världar av tio bryter kriget ut av sig självt under krisen: den 24 i 15 %, den 25 i 10 %, den 26 i 10 % och den 27 i 25 %.
  Resten löses den 28 som förut. Händelserna är spelets påhitt: ett lastfartyg som sänks vid karantänlinjen, eld mot ett tankfartyg, strid på
  Atlanten, ett anfall mot luftvärnet eller en luftstrid över Kuba. Spelarnas skott kan fortfarande tippa läget tidigare, med samma regel.
- **Bestämt från början:** utfallet dras ur världens nummer och ett hemligt tal på servern (det går inte att räkna ut i förväg), är detsamma i alla hav och efter en omstart, och påverkas inte av spelare eller medbåtar. Världen som
  går på servern fortsätter; bara det i dess öde som ligger framför den kommer. Andelarna står på ett ställe (`WAR_ODDS`).
- **Radion varnar:** två till fem timmar före hårdnar läget i stabens telegram och på Radio Moskva, men lika ofta de dagar det inte blir krig: hälften av varningarna stämmer.
  Varningen och dagens telegram tar inte bort varandra ur kön.
- **Den som ligger djupt vet inget:** telegrammet om kriget, med orsaken och att fiendens fartyg får angripas, når den som har antennen uppe eller flytkabeln vid ytan genast,
  och den som ligger djupare vid nästa sambandstid eller så fort den kommer upp. Det gäller också ett krig som spelarna tippat; förut nådde det alla på en gång på alla djup.
  Översiktens "Tiden ut" avslöjar det inte heller. I passen, som inte har några sambandstider, kommer det genast. Moskva tiger i en timme och säger sedan varför.
- **Slutrapporten** säger vad som utlöste kriget, och att krisen i verkligheten löstes den 28 oktober.
- **Mätt:** 1 000 världar utan spel gav krig i 60,2 %. Siffrorna och genomspelningarna: `kalibrering/README.md`, Kriget som ingen spelare styr.
- **Rösten saknas:** de tio nya sändningarna är text tills de spelats in på Macen (`web/spela_in_radio.py`, `docs/TODO.md`).
- **Var:** `sim/utbrottet.py` (ny), `epok.py`, `krisdagar.py`, `server/varldslaget.py`, `WorldTheatre.urgent`, `RadioStation.hears_staff`. **Tester:** `tests/test_utbrottet.py`.
  **Mätning:** `kalibrering/utbrottet.py`.

<!-- 2026-12-25-lokal-tid-och-takten.md -->
## 2026-12-25 – Tiden i er egen klocka, och varför havet går fortare

- **Egen klocka:** är ni spärrad eller hemkallad står tiden då ni får komma tillbaka i webbläsarens tid, på svenska och engelska, inte i UTC. Den som är
  omplacerad, eller vars hav är stängt en stund efter slutet, såg redan sin egen tid.
- **Takten:** går ett delat hav fortare än ni valt står skälet på raden om takten, på datorn och på telefonen (fliken Läget): ni har ensamma hållit tiden
  under 5× i tio minuter, eller inte gett någon order på fem. Raden står så länge det gäller, säger hur ni ändrar det och nämner ingen annan. Förut
  stod bara varför havet gick långsammare.
- **Äldre sidor och servrar:** svaret har `kod`, `till` och `mall` bredvid texten. En äldre sida visar texten i UTC som förut, och den nya sidan gör det mot en
  äldre server. Texten i UTC visas också i timmen som upprepas när sommartiden slutar, där klockslaget annars kunde betyda två tider.
- **`staben ja` och `staben nej`** fanns redan i omplaceringen och de gemensamma uppdragen: frågan är struken ur `docs/TODO.md`.
- **Var:** `server/app.py` (`Until`), `web/client/src/besked.ts` (ny), `sim/taktfragan.py` (`Tempo.faster`), `vyer/takt.ts`. **Tester:**
  `tests/test_nej_med_tid.py`, `tests/test_taktfragan.py`, klientens `test/besked.test.ts` och `test/takt.test.ts`.

<!-- 2026-12-25-lyssna-innanfor-kanten.md -->
## 2026-12-25 – Sonars lyssningsgir och plottets ben för oss inte ut ur havet (UT5)

- **Vad det betyder:** nära kanten kunde sonar be om en gir utåt för att lyssna akterut, eller plottet om ett ben åt det hållet, och strax efter sade navigatören att vi var på väg ut. Nu
  väljer de sidan som har minst 1,5 sjömil kvar till linjen där navigatören ber oss vända, också på vägen tillbaka efter lyssningen. Går ingen sida blir det inget råd. Hemkallade, eller på väg
  till nästa hav, gäller ingen kant. Bara i världen.
- **Var:** `leg_ok` och `inside` i `sim/stations/navigation/bottom.py`, `baffles.py`, `plot.py`. **Tester:** `tests/test_utl12_raden.py`.

<!-- 2026-12-25-menyn-och-kriget.md -->
## 2026-12-25 – Menyn röjer inte kriget för den som har en båt ute

- **I spel:** kriget når en båt på djupet först vid nästa sambandstid, men menyn sade det genast. Har du en båt ute visar menyn nu kris tills båten själv hört om
  kriget: stridsberedskapen, fjärrskrivaren, raderna om havet och världskartan, på dator och telefon och på båda språken. Inget säger att något fattas. Det gäller också när
  du vilar eller har lämnat befälet till starpom, och när båten är på väg mellan två hav.
- **Den som inte har en båt ute,** eller vars båt har slutat, ser kriget genast.
- **Också slutet:** menyn säger inte heller att världen snart är slut, för det räknas från utbrottet, och spelar båten klart en gammal värld säger den inte att den slutade i krig.
  Raden om havet säger "dygn 7", inte längre "dygn 7 av 14": havets längd ändras när kriget bryter ut.
- **Gränsen:** servern vet inte vem som frågar efter läget, så klienten avgör på det den sett ombord. Hör båten om kriget medan du är borta säger menyn det
  först när du varit ombord igen. I en annan webbläsare, där spelet inte känner till båten, syns kriget. En båt från före ändringen räknas som ovetande tills du går ombord.
  Efter den 28 oktober, när krisen annars är löst, går det att räkna ut: "kris, den 30 oktober" finns bara i krig.
- **Rättat på vägen:** havens beskrivning sade att bara kaptenerna kan skjuta krisen till krig. Sedan UT7 kan kriget komma av sig självt.
- **Var:** `utanKriget` i `web/client/src/meny.ts` (allt i menyn läser läget efter den), `k114.hort` i `minbat.ts`, `Klient.minnsKriget` i `main.ts`. Servern är orörd.
  **Tester:** `web/client/test/kriget_i_menyn.test.ts`.

<!-- 2026-12-25-minnet-i-clyde.md -->
## 2026-12-25 – Mindre minne på servern: båtarna i samma hav delar sjökortet

- **För spelaren** ändras ingenting: vyerna, orderna och sparfilerna är desamma. Servern får mer luft när Clyde är fullt.
- **Mätt först** (åtta båtar, ~3 h speltid, en körning per hav på Macen): Clyde 384 MB, Karibien 154, Norska havet 185, Nord-3 139, passen 76 och 81.
  Clyde var alltså fortfarande mer än dubbelt så tungt. **Efter:** Clyde 136 MB, Karibien 144.
  Toppen i Clyde, som avgör mot serverns gräns, sjunker mindre: 402 ⇒ 204 MB i drift och 332 ⇒ 258 MB vid en omstart ur filen.
  Bara Clyde och Karibien är mätta efteråt, och inget på servern.
- **Vad det var:** varje båt hade en egen tabell med numren på kortets ~32 000 fasta delar, och det som fallit ur vyn glömdes först när det var fler än dem.
  Nu delar båtarna kortets delar och nummer, och varje båts gamla delar glöms efter vad den själv har. Klienten får beskedet att glömma (`pruned`)
  oftare i Clyde, som den redan fick i de andra haven. Bottnens rutnät i Clyde delas också mellan lika kort.
- **Var:** `remote.ChartItems`, `chartfile.FixedChart.by_object`, `seabed._firth_grid`; mätningen `kalibrering/havsminne.py`, siffrorna i `docs/SERVER.md` § 6.
  **Tester:** `tests/test_chartfile.py`.

<!-- 2026-12-25-mot-den-utlagda.md -->
## 2026-12-25 – Provköraren jämför kandidaten med den utlagda versionen (ST6)

- **Vad:** inför en utläggning spelas samma spel på kandidaten och på `origin/main`, och bara det som blivit sämre är rött: ett slags larm som aldrig kommer av
  slumpen, ett nytt slag i fem lägen (en fara utan råd i tre), tydligt fler än förut, fler förlorade båtar (också den ena av
  två i samma rum), spel som slutar i förtid eller oftare med ett annat utfall, och övergångar som inte
  längre prövas. De kända larmen skrivs ut men ger aldrig rött. Förut var provet rött för minsta nya larm, och utläggningen gick vidare ändå.
- **Gränserna** kommer ur samma version mot sig själv med olika frön. Med två frön eller fler per sida blir en version röd mot sig själv i högst 5 % av fallen, och
  i 0–1 % med fyra botar och tre skeden. Tabellen står i `kalibrering/README.md`.
- **Provat:** utläggning 13:s bas mot utläggning 11, och den här grenen mot utläggning 12: grönt (184 spel mot 184, frön 1–4). Ett planterat råd som kommer för
  tidigt ger rött, sex slag över gränsen. En planterad klocka som
  stannar efter vilan och en stab som inte kan ge uppdraget gör provet av övergångarna rött.
- **Kraschar ett uppdrag** innan övergångarna är det ett rött undantag, och har kandidaten rättat kraschen är det grönt. `läge=fullt mot=…` kräver `frön=`.
- **Ser inte:** ett fel som kommer en gång på hundra timmar. Det som inte är rött skrivs ut och ska läsas.
- **Var:** `kalibrering/jamforelse.py`, `skytt.py haven ihop ny.json ute=ute.json`, `docs/ARBETSSATT.md`. Görs för hand och är inte kopplat till `pages.yml`.

<!-- 2026-12-25-moteskursen.md -->
## 2026-12-25 – Navigatören räknar möteskursen

- **I spel:** `kurs mot <plats>` mot ett mål som går (stabens konvoj, styrka eller fartyg) ger kursen till mötet, inte till där målet är nu, som bara
  förde oss in i kölvattnet av allt som går fortare än vi. Svaret säger till exempel "I 8 knop möts vi om 29 minuter", "I 5 knop hinner vi inte fram,
  men kommer som närmast 4,1 sjömil om 95 minuter", eller "målet går ifrån oss".
  Är mötet utanför området eller efter patrulltiden får ni kursen som för oss närmast innan dess, och han säger det. Farten på samma rad räknas ("kurs mot konvoj 1, turbin, fart 8"),
  och ligger vi stilla räknar han på 5 knop och säger det. Ändrar ni farten säger han den nya kursen, om den flyttat minst tre grader eller svaret
  blivit ett annat; finns inget möte i den nya farten säger han det och kursen ligger. Aldrig när vi är framme eller mötet har varit, efter en annan kursorder, under jakt eller med en torped i vattnet. Ingen ny order, och en fast plats är som förut.
- **Inget sökben** på väg till mötet: efter en halvtimmes tystnad föreslog han en gir på 90 grader från kursen han just gett.
- **Förslaget** om stabens uppgift säger bäringen till målet och hur det går i farten vi har.
- **Rättat:** `direktiv posten` jämförde kursen med bäringen, och hade beordrat samma kurs om och om igen mot ett mål vi inte hinner. Går målet ut ur
  området eller ifrån oss följer starpom det inte: han håller kursen och lägger en lapp. Förut gick han ut över kanten och tillbaka om och om igen.
- **Medbåten** räknar inte själv längre: hennes navigatör gör det. Hon håller 8 knop mot ett mål som går och lyssnar i 4 när det är inom 6 sjömil.
  Hon skickas bara mot det hon hinner till inom 2 sjömil från på dess väg.
- **Mätt:** kursen är rätt, men medbåten finner inte fler mål (0 av 16 spel mot 3 innan, 3 av 7 mot 0 med nya frön), och i `krig` med ja-boten
  sändes rapporten om styrkan i 6 av 40 spel mot 4 innan. Skillnaderna kan vara slump. Målen håller inte stabens kurs, och eskorten har oss ofta när vi kommer. Se `kalibrering/README.md`.
- **Var:** `sim/moteskurs.py` (`rendezvous`, `within`; `meeting` och `passing` flyttade dit från `freighter.py`), `navigation/steering.py` (`_steer_to`,
  `course_to`, `_meet_again`, `_room_h`, `_to_meeting`), `Game.rest_of_line`, `directives.py`, `botkapten/uppdrag.py`. Tester: `test_moteskurs.py`, `test_hytten.py`, `test_svaret.py`.

<!-- 2026-12-25-orden-efter-vilan.md -->
## 2026-12-25 – Efter vilan säger besättningen inget som är timmar gammalt

- **I spel:** var kaptenen borta så länge att båten lades i vila, kunde det sista besättningen just skulle säga komma när han kom tillbaka: "S-2, bäring 066"
  två timmar efteråt, eller "Jest, djup 17 meter". Nu släpps det. Rapporterna om vad som fanns utanför båten (allt från sonar, plottet, bryggan,
  periskopet och radarvarnaren), kvittona och råden sägs inte om de legat i kön mer än en minut när båten väcks.
- **Kvar i kön:** det som är sant också efteråt. Telegrammen, det som bara sägs en gång ("det kan vara en av våra", bandet är klart, ett
  fartyg hörs brytas sönder) och det som gäller båten
  själv, som stått still i tiden ("tub 7 laddad", "djup 40 meter"). Ett råd som släpps nådde aldrig kaptenen, så besättningen får ge det igen direkt.
- **Släpps med flit:** detonationer, och träffar sedda från bryggan eller i periskopet. De är larm om läget just nu, med en bäring och ett avstånd som inte gäller
  längre. Den egna torpedens träff säger torpedrummet, och den ligger kvar.
- **Var:** `Sea._drop_stale`, `STALE_WORDS` och `STILL_TRUE` i `sim/sea.py`. Orden om sambandet efter vilan rättades redan tidigare. Sparfilerna och
  scenarierna berörs inte.
- **Hittat av** provet av övergångarna (ST7): karibien i fred, det första uppdraget, framme, vila, frö 1 kl. 16.48.50.

<!-- 2026-12-25-overgangarna-i-uppdragen.md -->
## 2026-12-25 – Provköraren prövar hytten, utloggningen, vilan och sparandet mitt i varje uppdrag (ST7)

- **Vad:** ett uppdrag spelas till ett bestämt skede (ordern kommen, första rådet, framme, väntar på svar). Där går kaptenen till hytten, loggar ut, låter båten
  vila eller får havet sparat och inläst, var och en på sin egen kopia av havet. Förut skedde övergångarna när fröet sade det, och sällan mitt i ett uppdrag.
- **Larmen:** en rad som är för gammal när den sägs, ett ord om en sambandstid som är förbi, ett råd om ett uppdrag som är slut, staben och besättningen oense om
  uppdraget, fel befäl, samma telegram igen, en klocka som står, och ett inläst hav som går en annan väg än det som aldrig sparades. Ett uppdrag där ingen övergång
  gick att pröva är rött. Ett nytt slag av uppdrag måste stå i listan (`tests/test_overgangar.py`).
- **Provat bakåt:** på koden före `861e4a21` hittar provet de gamla sambandsraderna efter vilan (7 larm i 5 spel), som rättades där.
- **Provat på utläggning 13:** alla 17 uppdragen, frön 1–6, 397 övergångar på 779 speltimmar, och på frö 1 alla fyra sätten i varje skede (259 övergångar).
  Sparat och inläst gick alltid samma väg. Vilan släppte igenom gamla rader (rättat, se posten om orden efter vilan). Resten är råd som krockar och faror utan råd,
  och de flesta kommer lika vilket sätt kaptenen än är borta på: `docs/TODO.md`.
- **Var:** `kalibrering/overgangar.py`, `skytt.py haven övergång=alla`, `kalibrering/README.md`. Natten kör det med ett nytt frö varje dygn. Spelet är orört.
- **Prövas inte:** serverns egen omstart (`server/omrade.py`), och uppdrag som följer av en annan båts rapport för sig.

<!-- 2026-12-25-posten-vi-inte-hann-till.md -->
## 2026-12-25 – Besättningen säger när tiden för en post har gått ut (UT5)

- **Vad det betyder:** staben räknade en post som missad när klockslaget i ordern passerat, men ombord gällde den tills nästa telegram, och navigatören fortsatte föreslå vägen dit. Nu
  säger vakthavande att tiden är ute, att vi inte hann bevaka posten i en timme och att vi patrullerar till nästa sambandstillfälle. Han vet det ur ordern, inte från staben.
- **Efter en vila** gäller den nya fristen också ombord. Klockslaget i ordern, starpoms besked och stabens avgörande är nu samma tid, också för en post ur en rapport.
- **En post som redan var given** när versionen byttes säger inget (ordern ombord har ingen sluttid), som förut.
- **Var:** `_task_time_watch` i `sim/stations/duel.py`, `task_until` i postens telegram (`sim/uppdrag.py`, `sim/svaret.py`), `DeadlineMoved`, `_due` i `sim/vilan.py`.
  **Tester:** `tests/test_uppdrag.py`, `tests/test_vilouppdrag.py`.

<!-- 2026-12-25-prenumerationerna-i-aldre-batar.md -->
## 2026-12-25 – Äldre båtar hör det som kommit till, och sparfilens fält vaktas (ST1)

- **I spel:** en båt som sparats före utläggning 10 får nu stabens lägesbild på kortet, och en från före utläggning 9 hör också starpoms ord efter
  vändpunkten. Bussens prenumerationer sparades och lästes som de var, så det som kommit till senare hördes aldrig ombord, utan att något fel syntes.
  Nya spel är oförändrade (fingeravtrycket detsamma).
- **Inläsningen** kopplar kunskapen, stationerna och en medbåts botkapten på en tom buss, och lägger det som saknas sist på den riktiga. Loggboken
  lämnas utanför: den kopplas på när kaptenen tar befälet. Har en klass fått en egen version av en metod sedan filen skrevs gäller dagens, inte båda.
  Sparformatet är detsamma.
- **Vakthavandes tystnadsfilter** låg i `attach` och hade lagts till en gång till vid varje inläsning. Det läggs nu när stationen skapas.
- **Fälten:** ett nytt fält i en klass som redan sparas, utan värde i klassen, standardvärde eller migrering, faller nu i testet med sitt namn.
- **Prövat** med hav sparade av den gamla koden (sparformat 5, 7 och 8, med starpom i befälet och en medbåt): de två prenumerationerna kom till, ingen
  dubblerades, och en ny sparning ger samma ordning.
- **Var:** `Game._couple` och `_recouple`, `EventBus.add_missing`, `Botkapten.attach`; `tests/sparfalt.py` med listan `sparfalt.json`. Tester:
  `test_state.py`, `test_sparfalt.py`.

<!-- 2026-12-25-radens-krockar.md -->
## 2026-12-25 – Råden: faror utan råd, råd åt var sitt håll och samma råd igen

- **Pingare nära över skiktet:** har båten gått upp igen och jagare pingar inom tre sjömil föreslår sonar skiktet på nytt. Förut kom rådet bara för en ny pingare,
  och båten låg kvar på 25–40 meter mitt bland dem utan att någon sade något. Ligger vi uppe för flytkabeln avbryts den. Ett ärende vid masterna får gå klart.
  Också sjunkbomber som faller nära utan att sonar hört plaskat ger vakthavandes råd.
- **Två minuter mellan råd åt var sitt håll** (regel *g* i Rådens ordning): ett nytt råd på nivå 3–5 som vänder djupet, farten eller kursen i ett råd som gavs för
  mindre än två minuter sedan väntar, också när det rådet inte är besvarat. Faror och frister väntar inte, inte heller navigatörens "stanna här" under en öppning
  i isen, och inte hans väg bort från havets kant när en fara är nära.
- **Samma mätben tjatas inte:** säger kaptenen nej till plottets kurs, eller gör något annat, kommer samma kurs inte tillbaka för nästa kontakt på en halvtimme, och
  aldrig mer än tre gånger på en timme.
- **Efter lyssningen akterut:** hörde sonar något nytt, eller fick de oss, påminner sonar om den gamla farten när det är lugnt. Förut blev båten kvar i 4 knop.
  Har navigatören just vänt båten undan kanten eller land ber sonar inte om den gamla kursen.
- **Farten till duellens ruta** är aldrig högre än den som är tyst på djupet: maskin bad annars om lägre fart 20 sekunder senare, om och om igen.
- **Ankarplatsen, fraktfartyget, ryggen och fixen:** ingen ny titt när den förra visade att det är för långt; kursen till fraktfartyget väntar medan sonar lyssnar;
  navigatören går inte ned igen strax efter en rygg; och vägen till nästa plats väntar tills fixen är tagen.
- **På väg ned ur råken:** har kaptenen sagt ja till radions 100 meter ber navigatören inte om 60 på vägen, utan ger kursen till nästa plats när båten är under kölarna.
- **Flytkabeln och sonars fart:** medan kabeln är ute ber sonar inte om marschfarten igen; den kommer när radion är klar, också när
  navigatören under tiden bett om en gir.
- **Skadad båt:** föreslår besättningen en fart båten inte längre orkar går hon så fort hon kan. Förut blev det nej, och samma råd igen.
- **Stilla båt:** plottet ber inte om ett mätben när båten ligger stilla (det ger inget, och trängde undan navigatörens råd om fart); turbinen till duellens ruta
  föreslås inte strax efter smygmotorn; och samma titt mot ankarplatsen kommer inte igen förrän båten flyttat sig en halv sjömil eller tjugo minuter gått.
- **Duellen och öppningen som drivit iväg:** har kaptenen just gått mot den tappade ubåten väntar nästa sökben tio minuter; och är flytkabeln ute när en öppning saknas
  söker navigatören vidare på kabelns djup i stället för att ta båten ned till 60 meter: sakta, i 3 knop, för de djupaste kölarna når dit. När radion är klar
  föreslår han 5 knop på 60 meter.
- **Starpoms uppgång för en rapport:** två rapporter samtidigt håller nu var sin räkning, frågan kan inte hålla båten uppe hur länge som helst, och kaptenens nej gäller
  den rapport som han svarade på. Tar starpom befälet medan en fråga står obesvarad räknas gränsen från överlämnandet, också för nästa fartyg.
- **B-36 som hålls nere:** staben säger det högst en gång på sex timmar per båt.
- Allt utom starpoms uppgång gäller bara i världen (`Station.in_world`); scenarierna är som förut.
- **Provköraren** räknar nu också jagad tid, råd per timme, råd som jakten drar undan och klara uppgifter, så att samma frön går att jämföra före och efter.
  Oraklet skiljer på besättningens råd och kaptenens egna order efter "Menade ni …?", räknar skälet också mellan rådet och kaptenens ja, och larmar inte om bomber när båten
  varken kan gå djupare eller fortare, eller gör det besättningen nyss föreslog (inte i smygfart, och högst tio minuter; mätningen nedan gjordes med ett vidare undantag).
- **Mätningen** (provköraren i fullt läge i Actions, samma frön före och efter, 3 138 speltimmar): 60 nya larm före, 6 efter; `fara_utan_råd` 10 ⇒ 1. Fler frön (384 spel per
  arm, frön 21–28): förlorade båtar 21 ⇒ 18, klara uppgifter 289 ⇒ 295, tiden som jagad oförändrad (30,0 ⇒ 29,5 %), råd per spel 58 ⇒ 57.
  Sju av de gamla farorna larmar än på den gamla koden med det nya oraklet, så rättelserna i oraklet döljer dem inte.
- **Prövat och lämnat:** att låta jakten hålla uppdragsråden åtta minuter till (fler undandragna råd, inte färre), att ta bort rådet om vraket under jakt (ingen skillnad i
  förluster), och två sätt att få starpom utloggad att gira mindre (närmare eskorten). Siffrorna står i `docs/TODO.md`.
- **Var:** `sim/advice.py` (`apart`), `Game.lately`, `stations/sonar_room.py` (`_near_pinger_watch`), `baffles.py`, `plot.py` (`_leg_worn`), `duel.py`, `officer.py`,
  `freighter.py`, `passage.py`, `navigation/` (`station.py`, `exit_route.py`, `ice.py`), `report_ascent.py`, `sim/subpatrol.py`, `kalibrering/orakel.py`, `skytt.py`. **Tester:** `tests/test_utl12_raden.py`, `test_starpom_rapport.py`,
  `test_orakel.py`.

<!-- 2026-12-25-radion-efter-klockan.md -->
## 2026-12-25 – Radion väntar i råken på sambandstiden

Två förslag ur UT8 (del 1 och 3) byggdes och mättes. Inget av dem klarade sitt krav. Kaptenen beslutade att ta med det första ändå; det andra är inte infört.
Siffrorna i `kalibrering/README.md` ("Radion efter klockan").

- **Radion i råken** (packisen, införd): radion sade "djup 100" efter rapporten ur råken, och fem minuter senare ville den stoppa i samma råk för sambandet. Är nästa sambandstid
  närmare än 15 minuter säger den nu att vi ligger kvar i öppningen tills vi tagit emot, och föreslår djupet därefter. Vill kaptenen ned genast ger han djupet själv, och
  beskedet säger vilket. En fara går före: jakt, flyg, radar, torped, eller ett örlogsfartyg eller en okänd ubåt nära eller nyss tappad. Då är väntan slut, och rådet att gå
  ned kommer ändå, också om kaptenen sagt nej till vakthavandes eller om radion går sönder. Väntan är inget skäl att vända på ett råd han följt, eller att fråga igen efter ett nej.
  - På 192 spel föll vändorna från 39 till 7. Missade sambandstider 108 ⇒ 111 av 576, och ingen båt förlorad. **Kravet föll:** på dess 72 spel blev de missade 44, och gränsen var 38
    (36 utan ändringen). På de 120 andra spelen gick de åt andra hållet, 72 ⇒ 67. Ingen sambandstid som båten låg kvar för missades (0 av 62).
  - Båtarna blev aldrig jagade i de spelen, så det som händer vid en fara är prövat i testerna, inte i mätningen.
  - Koden: `RadioStation._stay_window`, `_stay_danger`, `_stay_watch`, `_leave_after_radio`; `Concern.waits` i `sim/advice.py`.
- **Sambandet i duellen** (inte infört): arbetade plottet på en kontakt som kunde vara ubåten i ordern fick sambandet vänta, högst 15 minuter. Ubåten rapporterades då i 62 av
  128 spel mot 63. Väntan kom bara i 20 av 128 spel: oftast finns ingen kontakt när sambandstiden förvarnas.

<!-- 2026-12-25-rapporten-efter-jakten.md -->
## 2026-12-25 – Prövat och inte infört: tio lugna minuter före rapporten efter en jakt (UT10 punkt 3)

- **I spel:** ingen ändring. Radion föreslår rapporten om ett fartyg tidigast tre minuter efter jakt, stark radar eller flyg nära (efter en jakt i praktiken fem), som förut.
- **Försöket:** tio minuter i världens hav. Kravet var inte fler förlorade och mindre tid som jagad. Ja-kapten, 4 h, samma frön före och efter:

  | | spel | som skilde sig | förlorade | tid som jagad |
  |---|---|---|---|---|
  | frön 201–212 (Karibien och Norska havet i krig och kris, Clyde i krig) | 60 | 2 | 0 ⇒ 0 | 276 950 ⇒ 276 773 s |
  | granskarens frön 221–228 (de tre haven i krig) | 24 | 1 | 1 ⇒ 1 | 68 s mer i det spel som skilde sig |

  Den första omgången klarade kravet med tre minuter i ett enda spel. På nya frön höll det inte, så ändringen togs bort. Sända rapporter var lika många (17 ⇒ 17 i den första omgången).
- **Granskningen fann också** att väntan kunde få rapporten att missa stabens klockslag i duellen och övningen, och att den höll tillbaka vakthavandes titt mot styrkan i spaningen.
- **Kvar för kaptenen:** `docs/TODO.md` (Provkörarens fynd). Siffrorna: `kalibrering/README.md` (Rapporten efter jakten).

<!-- 2026-12-25-segla-tillsammans.md -->
## 2026-12-25 – Två som seglar ihop: staben ger paret gemensamma uppdrag (BK2)

- **Syns inte än.** Det här är uppdraget för två kaptener som valt varandra. Koden, menyn och platsen (BK1) byggs för sig, och tills dess når bara
  tester och mätningar det. Den som inte är i ett par får samma uppdrag som förut, med ett undantag: stabens egna par får inte
  konvojen när en av de två är spärrad från anfall (missade sin förra order, eller ska snart hem); förr prövades det inte. Och äldre sparfiler läses.
- **I spelet, när BK1 är inne:** båda får genast veta att de opererar tillsammans, med kamratens namn. Uppdraget kommer när båda är klara; den som väntar på en
  ny kamrats rundtur får veta när den senast är över. Vakten är alltid det första, sedan växlar vakten och avledningen, och i krig konvojen för två som inte var nya.
  Går inget att lägga ut får båda vanliga uppdrag, och staben försöker igen. Den som blir klar först väntar högst 40 min på den andra, sedan frågar staben båda om de vill fortsätta. Nästa post
  är alltid en annan än den förra. En kamrat som inget gör och inget svarar håller aldrig den andra. Den som blir ensam får veta det och har ett uppdrag.
- **Granskningen** (två granskare, samma dag) hittade 18 fel, och de i koden är rättade med prov som faller på det gamla: havet föll när en förlorad båts plats fick en ny båt, ordern lästes före
  kriget, konvojen gick förbi anfallens spärrar, kamraten fick veta om en skada inom en halv minut, staben frågade om man ville fortsätta med en sänkt båt, väntan kunde bli tre timmar, och posten låg
  ofta där båten redan var. Provkörarens två larm fanns på main sedan tidigare och är inte rörda.
- **Mätt** (96 spel, `kalibrering/README.md`): ordern inom 30 min i 92, ingen väntan över 45 min, vakten löst 104 av 104. **Avledningen löstes 0 av 10 gånger av ja-boten, men 8 av 16 av verktygsboten**, som oftare går upp och tittar,
  så den går att klara. **Konvojen är aldrig löst** (0 av 27 med verktygsboten): om två kaptener klarar den är inte visat. I 57 av de 104 vakterna hann den ena inte klart med sin del innan väntan var slut.
- **Omgranskningen** (2026-12-26) hittade sju saker till. Rättat: havet kunde ännu falla om en plats förnyades sekunderna efter att posten hållits; spanaren fick veta hur anfallet gick innan anfallaren
  rapporterat (nu väntar staben på rapporten i högst 20 min, och säger annars inget om utfallet); nästa post kunde ligga där en båt vars del avbrutits redan var (3 av 12 inom 3,5 sjömil, nu 0 av 10 på
  samma frön); radion påminner en gång om stabens fråga också under jakt, när tystnad skiljer dem åt; och den vars del ställdes in får veta det också om han aldrig läste frågan.
- **Det som sparas** om paret står i `docs/SERVER.md` § 3, på menyns sida *Det servern sparar* och i README.
- **Var:** `sim/paret.py` (ny: paret, gränssnittet för servern och reglerna), `sim/samarbete.py`, frågan ombord i `sim/stations/radio/coop.py`. Reglerna i
  `docs/system/scenarier.md`, gränssnittet i `docs/system/varlden.md`. **Tester:** `tests/test_paret.py`.

<!-- 2026-12-25-siffror-per-hav.md -->
## 2026-12-25 – Lasten syns per hav på servern (ST5)

- **Vad det betyder:** `k114-admin last` visar för varje hav processorn, eftersläpningen, minnet, hur länge sparandet tog och hur stor filen är, det senaste och dygnets
  högsta. Förut gick bara tjänstens summa att läsa. Inget i spelet ändras, inget om spelarna är med och inget syns på nätet.
- **I händelseloggen:** raden `last` en gång i timmen per öppet hav och när det stänger, och `sparning_lang` när ett sparande höll havet stilla över en sekund (högst en i timmen medan havet är öppet).
- **Kostnaden, mätt:** pulsen var femte sekund tar 14 µs mot 4 förut, ett sparande 1 µs mer av 60–110 ms och timraden 30 µs. Talen stämmer med `ps` och processens egen tid, också
  under systemd. På Mac är minnet tomt: det går inte att läsa på samma sätt.
- **Gränserna är orörda** (minne, processor, platser).
- **Var:** `server/last.py` (ny), pulsen och `Area.save` i `server/omrade.py`, `server/admin.py`, och ett svar på adminsocketen i `server/app.py`. **Tester:** `tests/test_last.py`.

<!-- 2026-12-25-skarmen-och-sambandet.md -->
## 2026-12-25 – Småfelen på skärmen och i sambandet (utläggning 12, SM1, SM2 och SM5 punkt 1)

- **Lutningen** ryms i instrumentbandet från 1440 punkter och uppåt, på båda språken ("13,2° akterlig", "13.2° stern down"). Telegrafens
  "smygmotor" får också plats, med hela namnet.
- **Namnen i sjökortets kant** hålls inom kortet och skrivs aldrig över skalstrecket, rosen eller rutnätets tal. Två namn i samma hörn får båda plats, också på
  en liggande telefon där kortet är lägre än rosen.
- **"Kaptenen borta, vi väntar"** står på platsraden medan havet väntar in den som nyss försvann. Sedan står det starpom, som förut.
- **Telegrammen efter en omladdad sida:** de 60 senaste mottagna kommer tillbaka i loggen (staben, Radio Moskva, Washington), på spelarens språk. Aldrig
  våra egna rapporter. Det som inte är från i dag har
  dagen ("telegram från staben, 27 oktober"). Inget nytt sparas på servern, och en äldre sida mot en ny server, och tvärtom, går som förut.
- **Sambandet efter vilan:** kaptenen som kommer tillbaka får inga gamla sambandsrader ("Sambandstillfälle kl 20:08", "inga nya meddelanden till oss",
  "vi missade …"), och staben anmärker inte på en lägesrapport från en tid då båten vilade. En tid som ännu är öppen när båten väcks går att använda.
  Prövat i alla fyra haven, i fred och krig: 24 av 55 fall var fel före, inget efter.
- **Kursen på botten:** navigatören säger att vi blir kvar på botten tills vi får fart eller ett nytt djup, också när farten eller djupet på samma rad nekas.
  Nödblåsningen räknas som en väg upp när den verkligen går, och farten prövas mot maskineriet som raden byter till ("smygmotor, fart 12" nekas). Möteskursen räknas
  likadant: "kurs mot konvoj 1, stäng reaktorn, fart 12" gav mötet i 12 knop, fast farten nekades, och vid skadad framdrivning räknades smygmotorn som hel.
- **Radions råd att lämna platsen** gäller bara farten om kaptenen hunnit beordra ett större djup innan rådet sades. Förut tog ett ja båten upp igen.
- **Flytkabeln:** radion ber inte om fart 3 när båten bara passerar kabelns djup, på väg till masten eller ned.
- **Övningsduellen:** stabens startplats för den andra båten stämmer med ordern (avståndet på en sjömil när, och väderstrecket).
- **"Fören ligger an, föreslår back 2"** efter botten var redan rättat i utläggning 8: 18 lättningar i Karibien gav inget sådant råd, utan spärren alla 18.
- **Ordern som inte kom på tre minuter i Safari** (nattens körning på utläggning 10) gick inte att återskapa: 32 starter av 32 i WebKit i Actions, 16 genom
  `flerspel/` och 16 direkt, på cirka 4 s var. Inget är ändrat i spelet. Kommer det igen säger provet vad som stod på sidan och vilka hämtningar som hängde.
- **Mätt på samma frön, före och efter:** provköraren (492 spel, 3139 h) 60 nya larm mot 59 och 8 förlorade båtar mot 8. I sambandet för sig (96 spel, 378 h):
  4 förlorade mot 4, 85 missade sambandstider mot 85, 3455 förslag mot 3456, och bönen om fart 3 för kabeln 7 gånger mot 2.
- **Var:** `sim/telegrammen.py` (ny), `Seat` i `sim/net.py`, `web/client/src/vyer/logg.ts` och `kortritning.ts`, `RadioStation._after_rest` och
  `_deeper_ordered`, `ReceptionMixin._receive`, `NavigationStation._lying`, `sim/scenario/duell_ovning.py`. **Tester:** `tests/test_telegrammen.py`,
  `tests/test_samband_botten.py`, `tests/test_smafelen.py`, `loggbok.test.ts`, `sjokortsgrund.test.ts`, `oversikt.spec.ts`.

<!-- 2026-12-25-skiktet-over-dygnet.md -->
## 2026-12-25 – Språngskiktet går upp och ned över dygnet

- **I spel:** i världens hav stiger språngskiktet på eftermiddagen och sjunker på natten, långsamt och olika i varje hav: tio meter åt vardera hållet i
  Karibien, fyra i Clyde, inget under packisen. Den som ligger på 60 meter är gömd på dagen men inte på natten. Scenarierna är som förut.
- **Sonar vet bara det han mätt:** djupet i profilen och svaret på `under skiktet` är från när båten senast var i skiktet. Går det förbi oss medan
  vi ligger på samma djup säger han det och föreslår ett nytt: under det igen, eller strax över det när inget hot är i plottet. Med ett hot i
  plottet är vi gömda där vi ligger, och då är han tyst. Har vi inte varit i skiktet säger han bara att det ligger grundare eller djupare än ett visst
  djup, och föreslår ett djup med marginal. Han ger ett råd om skiktet i taget, och den som ligger kvar får det inte varje halvtimme. Ingen ny order, och samma i telefonen.
- **Mätt** (`kalibrering/README.md`, Språngskiktet över dygnet): ingen stor skillnad för ja-boten i förluster och tid som jagad
  (Norska havet, 28 dygn: 4 förlorade före, 1 efter; jagad 28 mot 30 procent). Rådet om det flyttade skiktet kommer två gånger om dygnet för den
  som ligger på 60 meter och nästan aldrig annars. Den som håller 60 meter: mätt 2026-12-26 (Råden och skiktet). Osäkert: den som sänder ofta i Norska havet var jagad något mer, på bara åtta frön.
- **Var:** `sim/skiktet.py` (sanningen), `sim/stations/layer.py` (mätningen och rådet), stegen i `campaign.py` och `passteatern.py`. En sparfil från före
  ändringen läses som förut, och havet i den får sitt dygn. Tester: `test_skiktet.py`.

<!-- 2026-12-25-slutgranskningen-utlaggning-10.md -->
## 2026-12-25 – Slutgranskningen av utläggning 10: sjutton små fynd

- **Första uppdraget:** ett fartyg som är tappat sedan över en halvtimme är inget att rapportera. Gick kaptenen till hytten mitt i genomgången sade radion i
  timmar att plottet hade en lösning på det, och starpom låg kvar på periskopdjup för en rapport han inte får sända. Starpom säger "Vi såg den. En titt
  till …" när periskopet såg fartyget, förut "Vi såg den inte". Rådet om en bättre bild ges bara när en bild tagits. Raden i översikten heter
  "Genomgång" och ryms på en rad.
- **Stabens följdfråga:** besvaras den med samma fartyg under en annan beteckning får radion ombord veta det med stabens svar. Förut sade radion efter en timme
  "Staben räknar inte med den längre" om ett svar staben tagit emot.
- **Isen:** hinner nyisen bli för tjock medan båten trycker på säger maskin att den inte gav vika. Förut avbröts uppstigningen utan ett ord.
- **Plottet** föreslår inga nya ben när båten ligger på botten eller är på väg dit.
- **Kennedys tal:** i ett hav där krisen kom klockan 19.00 UTC (före den här utläggningen) sägs inget klockslag, i stället för ett som är fyra timmar för tidigt.
- **Navigatören:** "som nu ligger i bäring 068" (förut "som går i bäring", som lät som målets kurs), och när vi inte hinner fram säger förslaget att
  kursen är till för att inte komma längre ifrån än vi måste.
- **Lägesbilden:** telegrammet säger "en jagare", "en konvoj" och "ett tankfartyg", så att engelskan får sin artikel.
- **Översikten i låga fönster:** sonars klassning låg ovanpå vattenfallets spår. Den kortas till en rad, och i de lägsta fönstren utgår den (den står
  hos kontakten).
- **Inte ändrat**, i `docs/TODO.md`: starpom som går upp för en rapport han inte får sända (kaptenens beslut), sambandsraderna efter vilan, kursen på
  botten, lutningen i instrumentbandet och namnen i sjökortets kant.
- **Var:** `first_mission.py`, `svaret.py`, `ice.py`, `plot.py`, `epok.py` (`Epoch.speech_t`), `radio/president.py`, `navigation/phrases.py`,
  `lagesbilden.py`, `stil.css`. Varje rättelse har ett prov som föll på den gamla koden, i samma delars testfiler och `e2e/oversikt.spec.ts`.

<!-- 2026-12-25-staben-valjer-havet.md -->
## 2026-12-25 – Staben väljer havet, inte spelaren (UT9)

- **I menyn:** "Välj hav själv" och de fyra havsraderna är borta, på dator och telefon. Kvar är "Fortsätt i …" för den som har en båt ute, annars "Gå in i
  världen" med havet och skälet. Världskartan har en egen rad och är bara till att titta på. Texterna som bad spelaren välja hav säger nu att staben ger er en ny
  båt, på båda språken. "Ny båt" efter slutrapporten går också genom staben.
- **Servern avgör:** ber klienten om ett hav (en äldre sida, en egen websocket) kommer spelaren in ändå, dit staben vill, och får veta varför. Den som har en båt
  ute kommer alltid till den, också i ett pass eller på väg mellan två hav. Det klienten säger om sig själv (ny, senaste havet) väger inte mer än det servern vet.
- **Ett undantag, för båten som väntar:** är havet fullt när båten kommer fram kan spelaren lämna den i menyn ("Lämna B-59"), och staben ger en ny i ett
  annat hav. Förut gjorde han det genom att välja ett annat hav, och hytten lovar det.
  En klient från före ändringen får frågan om den väntande båten när den ber om ett annat hav, som förut.
- **Granskat:** en fristående granskare fann att den som lämnade en väntande båt fick två, när havet staben valde först sa nej i sista stund. Rättat,
  och servern minns nu också havet dit spelaren själv tog båten, så att nästa båt inte hamnar där igen.
- **Turordning mellan lika bra hav:** staben hade alltid flest uppdrag i samma två hav, så Clyde och Barents kom nästan aldrig. Nu får haven båtar i tur och
  ordning, i samma mån som staben har uppdrag där. Med tjugo inträden såg en ensam spelare förut aldrig alla fyra haven, nu alltid; med tolv spelare
  73 %. Sällskap går fortfarande först, Barents aldrig första gången, och aldrig samma hav igen när ett annat är lika bra. Tabellen: `kalibrering/README.md`
  (Vart staben skickar båtarna).
- **Proven och verktygen** får välja hav med `python -m server --valj-hav`, som inte går att starta på den riktiga servern. Provet efter utläggningen går in som
  en spelare, dit staben skickar det.
- **Det servern sparar:** en ny fil, `turordning.json`, med ett tal per hav. Inget nytt om spelaren på disk; havet han sist skickades till står bara i minnet.
- **Var:** `server/intradet.py` (`Turns`), `Server._staff_sends`, `_his_sea`, `web/client/src/meny.ts`, `kalibrering/intradet_fordelning.py`. **Tester:**
  `tests/test_staben_valjer.py`, `web/client/test/intradet.test.ts`.

<!-- 2026-12-25-stampeln-pa-ordern.md -->
## 2026-12-25 – Stämpeln på ordern säger det ordern säger (UT5)

- **Vad det betyder:** i Norska havet, Barents hav, Clyde och passen stod "СЕКРЕТНО, hemligt" bredvid en order som börjar "STRÄNGT HEMLIGT", och i Karibien "av särskild vikt". Nu är
  stämpeln "СОВЕРШЕННО СЕКРЕТНО, strängt hemligt" i alla hav och pass ("top secret" på engelska): på fjärrskrivaren, i loggbokens remsa och på slutrapporten, på datorn och
  telefonen. Högtalaren i Karibien säger därmed "order från staben har mottagits" i stället för "stridsorder" och "stridslarm": havet börjar i fred.
- **De gamla uppdragen:** Kuba, Arktis och Clyde hade samma fel. Övningarna och provturen, vars order inte säger strängt hemligt, är som förut.
- **Var:** `stamp_for` och `SEAS` i `ui/menutext.py`, `web/exportera.py`. **Tester:** `tests/test_menu.py`, `web/client/test/engelska.test.ts`.

<!-- 2026-12-25-starpom-ringer-forst.md -->
## 2026-12-25 – Starpom ringer innan han går upp för en rapport

- **Ring först:** är en rapport det enda skälet att gå upp till periskopdjup ringer starpom kaptenen före uppgången, och båten stannar på djupet tills
  kaptenen sagt ja. Förut gick han upp på eget beslut och frågade där om sändningen, som bara kaptenen får besluta om. Säger kaptenen nej eller svarar han
  inte händer ingenting, och samma fråga kommer högst var tionde minut. Är kaptenen utloggad stannar båten nere, och det står i lägesrapporten när han
  är tillbaka. Bilden, titten och fixen är som förut, och sambandstiderna när de kräver masterna; räcker flytkabeln på 40 m ringer han.
  Kaptenens ja eller nej gäller i en timme, fast förslaget annars går ut efter fem minuter.
- **Ned igen:** har frågan om sändningen stått obesvarad i tio minuter med båten uppe går starpom ned igen och säger det. Upp för samma rapport går han
  bara när kaptenen sagt ja. Han stannar uppe om något annat kräver det, eller om kaptenen själv beordrat djupet per telefon,
  och när fraktfartyget eller ankarplatsen är nära tar han bilden först. Loggar kaptenen ut med frågan obesvarad räknas de tio minuterna från dess.
  Varje rapport får egna tio minuter: öppnar en sambandstid medan en äldre fråga står obesvarad ligger båten kvar för lägesrapporten, och säger kaptenen
  ja till vägen upp ringer telefonen alltid om själva sändningen där uppe. Säger kaptenen nej ringer han inte om samma
  rapport vid varje påminnelse från radion.
- **Avståndet till eskorten:** är kaptenen utloggad i ett anfall går starpom inte rakt in mot konvojen. Han håller cirka 5 sjömil till eskorten, så långt plottet
  och stabens läge räcker, annars så nära vägen till målet det går, och säger nej till att gå till skjutläget. Uppdraget ger han inte upp. Lägesrapporten
  säger det när kaptenen är tillbaka. Lyssningen akterut och plottets mätben får löpa klart, och han vänder inte fram och tillbaka: sin egen gir ändrar han inom fem minuter bara om det ger minst en halv sjömil. I hytten är det som förut.
- **Var:** `sim/stations/report_ascent.py` (ny) och `FirstOfficer.on_suggestion` i `starpom.py`, `masts_for_task` i
  `steps.py`, `sim/stations/keep_off.py` (ny). **Tester:** `tests/test_starpom_rapport.py`, `tests/test_starpom_avstand.py`.

<!-- 2026-12-25-suliko.md -->
## 2026-12-25 – Suliko på Radio Moskva

- **Musik mellan nyheterna:** Radio Moskva spelar Suliko i startmenyn, efter första, tredje och femte sändningen, och i radiohytten i andra halvan av varje
  inslag. Remsan i menyn och raden i radiohytten säger vad det är, på svenska och engelska.
- **Spelets egen version:** dragspel, stråkar, knäppta strängar och en ordlös manskör, långsamt, 75 sekunder. Det ska låta som musiker i ett rum: dragspelets tungor svävar
  och bälgen formar fraserna, fiolerna är sex spelare med eget vibrato, strängarna klingar ut som strängar, och allt hörs i stereo. Egen syntes: ingen
  inspelning, inga samplingar och ingen verklig röst. Melodin är Varinka Tseretelis och fri; källan står i `web/README.md`.
- **Kören:** andra basar, basar, barytoner och tenorer, 23 räknade sångare, var och en med sin egen röst, som andas mellan fraserna. De nynnar lågt under dragspelet och stråkarna i verserna;
  i omkvädena tar tenorerna över melodin med de andra stämmorna under, och instrumenten drar sig tillbaka. Alla slutar tillsammans. Satsen är spelets egen.
- **Inget brus om musiken:** kortvågsbruset tystnar medan Suliko går, i menyn och i radiohytten, och kommer tillbaka när den är slut eller bryts.
- **När det är allvar är det tyst:** ingen musik när ni är jagade, vid larm, i krig, medan Kennedy talar eller från den 27 oktober, utom efter överenskommelsen.
  Sambandstillfället går före. Bryts musiken av jakten börjar nyheten inte tala i stället, och kommer kriget medan den går i menyn tystnar den.
- Klippet är 0,63 MB och hämtas först när det ska spelas. Inget i spelet ändras av det: ingen ny order, och nyheterna är desamma.
- **Var:** `web/suliko.py`, `sim/stations/radio/cabin.py`, klientens `ljud/moskva.ts`, `ljud/ljudbord.ts`, `ljud/menyljud.ts` och `menytext.ts`. **Tester:** `tests/test_suliko.py`,
  `tests/test_radiohytten.py`, klientens `test/moskva.test.ts`, `test/ljud.test.ts` och `test/menytext.test.ts`.

<!-- 2026-12-25-tre-sma-andringar.md -->
## 2026-12-25 – Menyn säger bara datumet, havet väntar inte på hytten, och telefonen säger vem vi väntar på

- **Menyn när kriget döljs:** har ni en båt ute som inte hört om något krig säger menyn bara världens datum, "Världen (epok 3): den 27 oktober.", och
  inget om läget. Så är det i fred, kris, krig och avtal, så det tomma säger inget heller. Förut stod det "kris", och efter den 28 oktober gick det att räkna ut
  att det var krig. Fjärrskrivaren, beredskapen och världskartan följer samma regel. Har båten hört om kriget, eller har ni ingen båt ute, står läget som förut.
- **Det datumet säger:** en värld utan krig slutar ett dygn efter överenskommelsen den 28. Står det den 30 oktober är det alltså krig, också när bara datumet syns.
- **Tappat nät i hytten:** har starpom redan befälet när en kapten i hytten tappar nätet går havet vidare för de andra. Förut stod det stilla i upp till två
  minuter. Han kommer tillbaka till sin båt, kvar i hytten om det gick på två minuter. Ropar högtalaren medan han är borta behåller starpom båten, utan att de andra läser att vi väntar, och
  kaptenen är i centralen när han är tillbaka. Den som hade befälet själv väntas in som förut.
- **På telefonen:** medan havet väntar in en kapten som försvann står det "B-59: kaptenen borta, vi väntar" över flikarna, i alla flikar. Förut stod det bara
  på datorn, och på telefonen såg det ut som att spelet hängt sig.
- **Var:** `utanKriget` och `varldsrad` i `web/client/src/meny.ts`, `menykarta.ts`. `Seat.covered`, `Room.manned` och `Room.tend` i `sim/net.py`; inget nytt sparas. `visaVantan` i
  `web/client/src/mobil/skarm.ts`.
  **Tester:** `web/client/test/kriget_i_menyn.test.ts`, `tests/test_i_hytten.py`,
  `web/client/test/mobil.test.ts`, `web/client/e2e/signaler.mobil.spec.ts`.

<!-- 2026-12-25-upp-for-att-lyssna.md -->
## 2026-12-25 – Radion föreslår att gå upp och lyssna när vi kan ha missat att det blivit krig (UT10 punkt 2)

- **I spel:** kriget sägs genast för den som har antennen eller flytkabeln uppe. Den som jagats ned hör det först vid en sambandstid han hinner med. Nu föreslår radion
  antenndjup när faran är över, och säger varför: "De har skjutit skarpt på oss, och staben har inte sagt att det är krig: läget kan ha ändrats utan att vi hört det", eller
  "Vi missade sambandstiden kl 12:20, och läget i krisen kan ha ändrats sedan dess". Har staben inte sagt något nytt än säger han det och föreslår det gamla djupet igen, om rådet följdes, och aldrig mitt i Kennedys tal.
- **Vad han vet:** bara det båten själv märkt. Orden är desamma vare sig kriget kommit eller inte.
- **Inget tjat, ingen fara:** en gång per skäl, inte igen efter ett nej, och samma skott är ett skäl bara en gång. Aldrig under jakt eller med ett örlogsfartyg eller flyg nära, och först efter fem lugna minuter. Inte strax
  före en sambandstid, inte i passen. I ett hav med is bara i öppet vatten som varat en halvtimme, eller när vi ligger stilla under det. Gäller bara i världens hav.
- **Var:** `sim/stations/radio/listen.py` (`ListenMixin`), fraserna `radio.suggest.listen` och `radio.listened`. Nya fält har klassvärden: ingen migrering.
- **Mätningen** (tre ja-kaptener per hav, 2,5 h före utbrottet och 3 h efter, samma frön före och efter, bestämda i förväg; omräknad på slutkoden efter granskningen, med granskarens
  nya frön till):

  | | okunniga 3 h efter | hörde det efter mer än 90 min | median | förlorade | jagade efter utbrottet | råd |
  |---|---|---|---|---|---|---|
  | kravets 12 båtar, före | 0 | 4 | 22 min | 0 | 499 min | |
  | kravets 12 båtar, efter | 0 | 2 | 22 min | 0 | 507 min | 3 |
  | 48 båtar till (alla fyra haven, frön 11–14), före | 3 | 6 | 8 min | 1 | 2 279 min | |
  | 48 båtar till, efter | 2 | 6 | 10 min | 1 | 2 253 min | 10 |
  | 27 båtar till (Karibien, Norska havet, Barents, frön 21–23), före | 4 | 6 | 9 min | 0 | 1 378 min | |
  | 27 båtar till, efter | 4 | 5 | 9 min | 0 | 1 393 min | 6 |

  Kravet (färre än 4 av 12 okunniga, inte fler förlorade) är uppfyllt, men **det var det redan före ändringen**: UT7 mätte 4 av 12, och ändringarna sedan dess hade tagit det till 0.
  Rådet gör en liten skillnad för helheten: femton båtar hörde kriget tidigare och fyra senare, eller inte alls inom tre timmar (den som gått upp på rådet kan ligga djupt när
  kriget kommer). De som ändå inget hört var oftast jagade eller hade ett örlogsfartyg nära, och då ska ingen gå upp.
- **Isen:** i den första versionen bröt isen vägen upp i 10 av 12 råd i Barents, för rådet kom under en råk som båten gled förbi. Nu gavs 3 råd på samma frön, och alla tre hann lyssna.
- **Efter slutgranskningen:** kamratens övningstorped i övningsduellen gav "De har skjutit skarpt på oss" i fred, både efter en träff och efter en miss; nu räknas den inte. Laddningar räknas bara
  när sonar med minst god säkerhet bedömt dem som skarpa. Från ungefär 60 meter kom aldrig rådet ned igen efter lyssnandet, och båten blev kvar på antenndjup, också med starpom i befälet: nu väntar
  radion de två minuterna och föreslår det gamla djupet. Är nästa sambandstid inom en kvart säger han att vi ligger kvar till den, i stället för ned och genast upp igen, och föreslår djupet efteråt.
  Mätningen ovan är gjord före de här rättelserna.
- **Tester:** `tests/test_lyssna.py`.

<!-- 2026-12-25-var-i-koden.md -->
## 2026-12-25 – Servern skriver var i koden ett fel uppstod (ST2)

- **Vad det betyder:** faller klockan i ett hav stängs det för alla ombord, och loggen sade bara felets sort och text. Nu står filen, raden och de sista sex
  anropen där, så att felet går att rätta efter första gången. Inget i spelet ändras.
- **Fallet är en händelse:** raden `fallen` i händelseloggen (havet, havets tid, felets sort och platsen), och `k114-admin statistik` räknar dem per hav.
- **Aldrig spelarnas text:** felets egen text skrivs inte längre alls. Den kunde bära något ur en order (`invalid literal for int(): '…'`). Kvar är systemets ord om en fil
  och sparandets ord om en klass, ett fält eller en version. Pythons egen spårning när en process dör, och asyncios och websockets varningar, går samma väg: de
  hade annars skrivit texten.
- **Inte med:** fel i spelarnas webbläsare. Det kräver ett eget beslut (`docs/SERVER.md` § 3).
- **Var:** `server/felplats.py` (ny), där klockan faller, en order kastar, sparandet misslyckas och i lobbyn (`_oops`, `_close_broken`). **Tester:** `tests/test_felplats.py`,
  med planterade fel i klockan, i en order, i sparandet och vid starten av havets process.
- **Efter granskningen:** en trasig byte i händelseloggen fäller inte längre havets klocka, och fallet minns innan det skrivs i loggen. Också fel i `__del__`, avbrott med ett fel bakom sig,
  Pythons varningar och en skadad `varldslaget.json` skrivs utan sin text.

<!-- 2026-12-24-avbrotten.md -->
## 2026-12-24 – Avbrotten där något hänt under tiden: resan mellan haven, och världen som börjat om

- **Förbindelsen dog tyst under en överfart** (S7 i helhetsgranskningen): släcktes telefonen eller byttes nätet under resan ringde starpom
  aldrig. Nu går klienten in igen av sig själv, inom några sekunder när sidan vaknar, annars efter 20–25 s, och resan fortsätter där den är.
  Servern ger livstecken också under resan (`server/forbindelse.py` `VOYAGE_LIFE`), så en resa som går som den ska rörs inte. Dröjer
  framkomsten mer än en minut går klienten också in igen. Båten är alltid en: hann den döda förbindelsen ta in den väntar kaptenen tills
  servern märkt det (upp till ungefär en minut), och får sedan ordern för det nya havet utskriven.
- **Världen började om medan förbindelsen var bruten** (S8): skärmen sa bara "Förbindelsen är tillbaka." med den gamla ordern och loggen kvar.
  Nu står det vad som hänt över den nya ordern på fjärrskrivaren och först i en ny logg, på datorn och telefonen
  (`spel.ts` `nyBatEfterAvbrott`, `main.ts`). Tiden vald i hytten, frågor och förslag från den gamla båten följer inte med. Vid ett vanligt
  avbrott är allt som förut, och en slutrapport står kvar.
- Prov: `web/client/test/overfart.test.ts`, `nyvarld.test.ts`, `e2e/avbrott*.spec.ts` (Chromium, Firefox, WebKit och telefonerna),
  `tests/test_overfarter.py`, `tests/test_forbindelse.py`.

<!-- 2026-12-24-botten-fara-oupptackt-sjalvforsvar.md -->
## 2026-12-24 – Fyra fel ur granskningen: botten efter vilan, kriget i hytten, "oupptäckta" och självförsvaret

- **På botten efter vilan (S5):** lade ni er på botten och loggade ut låg båten inte kvar när ni kom tillbaka: den flyttades en sjömil "undan
  från andra fartyg" som var långt borta, svävade på det gamla djupet och räknades ändå som på botten. Nu ligger den kvar, också på ett vrak.
  Måste den undan för ett fartyg närmare än 4 nm har den lättat, går fri från botten på den nya platsen (grundare där vattnet är det) och
  under isen, och navigatören ber om fart. Starpom säger det: "Jag har lättat från botten och flyttat båten …". Flyttas en svävande båt för
  att det är för grunt säger han "till djupare vatten".
- **Kriget ringer i hytten (S6):** med `direktiv ring fara` blev krigsutbrottet en lampa och tiden gick vidare i 60×. Nu ringer telefonen, och
  tiden går i 1×, när kriget bryter ut, när krisen är löst och när staben kallar hem er, också i passen. Hemkallelsen avslutar `tid till målet`
  och direktiven `posten` och `patrullera`: förut avslog starpom kursen hem gång på gång, eller förde båten tillbaka till posten.
- **"Oupptäckta" (L4):** slutrapporten säger inte längre det; facit säger "Fienden fann er aldrig" när det är sant.
- **Självförsvar (L7):** ett skott strax före fiendens angrepp räknades som självförsvar. Nu gäller det från det första angreppet till en timme
  efter det senaste.
- **Var:** `Sea._alone`, `_depth` och `wake`, `Relocated.why` och `lifted`; `ALWAYS_RINGS`, `FirstOfficer._telegram_watch` och `_recall_watch`;
  `varld._outcomes`; `Epoch._defending` och `attacked_from`. Tester: `test_vila_botten.py`, `test_hytten.py`, `test_krisdagar.py`,
  `test_epoken.py`, `test_facit.py`.

<!-- 2026-12-24-de-fem-felen.md -->
## 2026-12-24 – Fem fel som kunde kosta båten, och starpom som håller undan

- **I spel:**
  - **Nyss uppe från botten** ber navigatören inte om back 2 ("fören ligger an") medan båten stiger, och aldrig under jakt.
  - **Utan fart mitt i uppgiften:** kursen mot fyrplatsen, posten eller väntläget har en fart när båten ligger still. Har maskin stoppat för
    fastnade djuproder ber navigatören om fart när rodren går på handstyrning igen, och vakthavande gör det om de jagar oss.
  - **Bombade i smygfart eller stilla:** vakthavande säger genast "turbin och fart", också där det är för grunt att gå djupare.
  - **Utloggad kapten:** starpom behåller befälet, svarar själv eller skriver en lapp, och lägesrapporten väntar på kaptenen.
  - **Spaningens rapport** gäller fartyget där staben sagt att styrkan är. En annan jagares läge löser inte uppgiften, och radion säger inte att den gör det.
  - **`direktiv håll undan`:** starpom säger nej till rådet om väntläget, och varför.
- **Var:** `navigation/bottom.py` (`_unstick_watch`, `_lifted_watch`), `navigation/station.py` (`_suggest_task_course`), `evasion.py` (`_bombed_slow`),
  `engineering.py` (`slip_away`), `starpom.py` (`logged_out`, `_objection`), `radio/sending.py` (`_of_the_force`).
- **Prov:** `tests/test_spaning.py`, `tests/test_vila.py`, `tests/test_hytten.py`. Siffrorna: `kalibrering/README.md`, Felen till utläggning 8.

<!-- 2026-12-24-engelskan-paslagen.md -->
## 2026-12-24 – Engelskan påslagen för alla

- **För spelaren:** spelet är på engelska, utom i webbläsare med svenska, norska eller danska bland språken: där är det svenska som förut.
  Raden "Språk / Language" i menyn och inställningarna byter, och valet minns.
- **Var:** `ENGELSKAN_FOR_ALLA` i `web/client/src/sprak.ts`. Proven av båda vägarna: `web/client/e2e/engelska.spec.ts`. En egen commit: `git revert` stänger av den igen.

<!-- 2026-12-24-engelskan-utan-ordbok.md -->
## 2026-12-24 – Går engelskan inte att hämta säger menyn det

- **För spelaren:** kom ordboken inte fram fick en engelsk spelare hela spelet på svenska utan ett ord. Nu försöker sidan tre gånger, och går
  det inte (eller tar det mer än 12 s) kommer menyn på svenska med raden "English could not be loaded. Reload the page.". Raden Språk
  väljer då engelskan igen; förut valde den svenska.
- **Var:** `hamtaOrdboken` i `web/client/src/main.ts`, `UTAN_ENGELSKA` i `meny.ts`. Test: `web/client/e2e/engelska.spec.ts`.

<!-- 2026-12-24-engelskan-utlaggning-8.md -->
## 2026-12-24 – Engelskan, E1–E5 (avstängd för spelarna)

- **I spel:** med `?sprak=en` i adressen är hela spelet på engelska: rapporterna, orderna (`course 090`, `depth 60`), menyn,
  handboken, scenarierna, telegrammen, slutrapporten, vyerna och serverns besked. Ryskan är kvar i texten och talet; det som
  lästes på svenska läses av webbläsarens engelska röst. Utan `?sprak=en` märks ingenting (`ENGELSKAN_FOR_ALLA` i `sprak.ts`).
- Två kaptener i samma hav kan ha var sitt språk, och orderraden förstår båda språken.
- **Var:** `sim/en/` (fraser och ordbok), `net.Seat`, `web/client/src/ordbok.ts` och `sprak.ts`. Allt om bygget i `docs/ENGELSKA.md`.
- **Mätt:** fingeravtrycket oförändrat; 23 hela spel med engelsk plats (alla scenarier och haven i världen) utan svensk text.
- **Tester:** `tests/test_engelska.py` faller på varje ny text för spelaren som saknar engelska.
- **Rättat efter granskningen (två varv):** "Menade ni …?" gissar på engelska bara för den som valt engelska (den svenske kaptenen fick
  förslag på "land", "tanken" och "isen"); stympade telegram saknar samma ord på båda språken; starpom ser att `course 090` är hans
  `kurs 090`, och känner nu också igen svenska skrivsätt av samma order (`f 5`, `djup 100 m`, `stopp` mot `fart 0`); text satt ihop av flera värden, versaler och skärmläsarens ord har engelska. Klienten provas på engelska genom alla
  vyer (`web/client/test/engelska.test.ts`).
- **På den nya versionen (utläggning 8, 2026-12-24):** allt som kommit sedan E5 har engelska: hytten, direktiven och tiden till en händelse,
  telefonen och högtalaren, rådens ordning, passen, världskartan, kamraterna, krisen dag för dag, uppdragen i Barents och Norska havet,
  menyn där staben väljer havet, och slutrapportens facit. Orderna för sömnen, mässen och korten svarar att de är borta, också på engelska.
- **Tester:** `tests/test_engelska_text.py` (hela rader som de skrivs) och `tests/engelsk_patrull.py` (en bot spelar patruller på engelska och
  läser allt spelaren ser; `tests/test_engelsk_patrull.py`), `tests/test_engelska_medbatar.py` (medbåtarnas syn är alltid svensk) och
  `web/client/e2e/engelska.spec.ts` (långsam förbindelse, byte av språk mitt i spelet, ingen klippt text).
- **Spela på engelska:** `docs/PLAYING.md`, länkad från README.md; orderna i den prövas.
- **De gemensamma uppdragen och signalerna (KM2, KM3):** stabens fråga och order, avledningen, signalerna med radio och lampa, övningstorpederna och
  knapparna har engelska. Orderraden förstår `signal B-59 hunted`, `signal S-3 thanks`, `signal B-59 off`; orden står i `sim/en/order.py` (`SIGNAL`).

<!-- 2026-12-24-fel-som-hanger-havet.md -->
## 2026-12-24 – Ett fel som hänger havet ger också en äldre kopia

- **I spel:** ett fel i havets fil som fick klockan att stanna, i stället för att falla, gjorde havet ospelbart: det öppnades ur samma fil och
  hängde igen, varje gång. Nu öppnas det efter andra gången ur kopian från före felet, som när klockan faller. Kaptenerna förlorar
  högst tiden sedan kopian (en i timmen).
- **Var:** `server/omrade.py`: `AreaProcess._note_hang`, `next_fall`, `Area._go_back` (en fil som hänger vid inläsningen läses inte igen). En långsam
  dator eller ett viloläge räknas inte (`_slow`), och en enda långsam inläsning läggs aldrig ihop med ett fall i klockan (`hangt` räknas för sig). `docs/SERVER.md` § 3. Test: `tests/test_fel_som_bestar.py`, `tests/test_hangt_hav.py`.
- **Mätt** (planterad slinga i en riktig server, nord3): förut hängde havet vid samma sekund varje gång; nu två gånger, och sedan går det ur
  kopian.

<!-- 2026-12-24-felstavad-order-i-hytten.md -->
## 2026-12-24 – En felstavad order i hytten stoppar inte längre havet

- **För spelarna:** skrev kaptenen till exempel `lägesraport` medan starpom hade befälet föll spelets klocka, och på servern kopplades alla
  kaptener i havet ned (de kom tillbaka när de anslöt igen). Nu står navigatörens "Menade ni …?" i loggen som vanligt, och ingen ringer om det.
- **Var:** `FirstOfficer.on_suggestion` och `suggestion_why` i `sim/stations/starpom.py`. Hittat när kaptenens hytt granskades; felet är äldre.

<!-- 2026-12-24-forsta-uppdraget.md -->
## 2026-12-24 – Det första uppdraget

- **I spelet:** efter rundturen och manöverprovet (eller ett nej) frågar starpom en gång om ett lugnt första uppdrag: ett ensamt, okänt fartyg sex till
  åtta sjömil bort som staben vill veta mer om. Han går igenom det ett steg i taget (lyssna, första kontakten, ett ben till, närma oss,
  bilden, rapporten), säger varför och föreslår ordern. Under packisen är uppdraget råken. Till slut svarar staben, och starpom säger en sak
  som gick bra och en att göra bättre. `nej` ger ett vanligt uppdrag, och `första uppdraget` startar det när som helst.
- **På riktigt:** fartyget hörs, ses och går vidare som andra, och jagarna finns. Ett larm, jakten, en torped, vapen eller ett örlogsfartyg nära avslutar
  genomgången genast; uppdraget gäller, och ordet tar upp den igen. Kommer faran efter rapporten väntar slutet på lugnet. Aldrig vapen.
- **Också den som spelat förut** får frågan en gång: klienten minns vad som erbjudits.
- **Var:** `sim/forsta.py` (fartyget, stabens svar), `stations/first_mission.py` (starpom), `PassageStation._first_mission`, `HarborOfficer.OFFERS`,
  `ERBJUDANDEN` i `minbat.ts`, engelskan i `sim/en/fras_forsta.py`. Sparformat 8 (en ny station läggs till i äldre världar).
- **Mätt** (`kalibrering/forsta_uppdraget.py`, fyra hav, fred, kris och krig, 8 frön): uppdraget gavs varje gång och löstes i 185 av 192 spel, på
  17–37 min i `tid 1` i fred (median 22–29), råken på 42–95. Botar kan inte visa om en människa förstår starpom: det återstår att se.
- **Efter granskningen:** navigatören föreslår inte botten under uppdraget (i Clyde tappades kontakten så i en tredjedel av spelen). Den som läser
  långsamt har frågan kvar i fem minuter, och stabens vanliga order väntar så länge; starpom hör med staben innan han frågar, och drar tillbaka frågan när
  ett larm kommer. Nej till råken avslutar genomgången. Går fartyget rakt över oss går vi ned under det och fortsätter. Jagas vi efter rapporten får
  kaptenen veta att uppdraget är löst (`first.solved`), och den som varit borta får frågan om att fortsätta (`first.still`).
- **Känt:** i Clyde pejlar jagarna ofta sändaren när rapporten går, så där kan jakten efteråt bli lång. Kravet på 8 sjömil till patrullbåtarna i stället för
  6 hade tagit bort uppdraget i 3 av 24 spel där, och är inte gjort. Scenarierna är oförändrade (fingeravtrycket).

<!-- 2026-12-24-full-fart-genom-passen.md -->
## 2026-12-24 – Full fart genom passen är farligt i krig (kaptenens beslut)

<!-- 2026-12-24-full-fart-nivan.md -->
## 2026-12-24 – Full fart genom passen: nivån tillbaka på 17 %, och granskningens sex fynd

- **I spel:** 28 knop hela vägen genom ett pass i krig kostar båten i ungefär vart sjätte pass. Med rättelserna i utläggning 8 hade det sjunkit till vart
  elfte. Mattan mot en snabb båt är nu fyra gånger så lång (`CARPET_F`). Den som saktar när jakten märks, följer råden eller smyger klarar sig som förut.
- **Rättelserna som redan är ute (utläggning 8):** besättningens råd i ett pass är aldrig fortare än 10 knop, så den som följer dem tas inte för en snabb
  båt; en uppmätt fart gäller i fem minuter från att den mättes; två täta ekon ger ingen fart; regeln gäller bara i krig; linjens fel växer med
  avståndet och krymper medan båten hörs; och starpom säger en gång att det troligen var farten de hörde.
- **Var:** `sim/passteatern.py`, `sim/stations/passage.py` (`PASS_RUN_KN`, `_speed_heard`). **Tester:** `tests/test_passet.py`.
- **Mätt:** 65 av 384 förlorade på frön som inte valt nivån; `kalibrering/README.md`, "Full fart".
- **Mätverktyget:** `matning_ci.py passet` tar också botarna `rusa` och `ångra`.

<!-- 2026-12-24-gemensamma-uppdrag.md -->
## 2026-12-24 – KM2: gemensamma uppdrag för två kaptener

- **I spel:** när två båtar i samma hav är utan uppdrag kan staben fråga om de tar ett tillsammans. Konvojen (i krig): den ena spanar, den andra
  ligger i dess väg och får spanarens rapporter genast på långvåg. Avledningen: den ena sänder en full rapport från en plats en bit bort så att
  fienden söker där, medan den andra närmar sig målet. Vakten: två poster som två delar av en spärr. Svaret är `staben ja` eller `staben nej`
  inom tio minuter; ett nej ger var och en ett vanligt uppdrag. Saknas spelare tar en medbåt den andra rollen. Går den ena bort får den andra
  veta det genast och kan göra klart sin del ensam.
- **Var:** `sim/samarbete.py` (staben), `sim/stations/radio/coop.py` (frågan, svaret, avledarens rapport), `Avledning` i `sim/botkapten/uppdrag.py`,
  `medbatar.give_way` (undantaget). Testerna i `tests/test_samarbete.py`.
- **Mätt:** `kalibrering/samarbete.py`, siffrorna i `kalibrering/README.md` (Gemensamma uppdrag).

<!-- 2026-12-24-github-sidan.md -->
## 2026-12-24 – Första sidan på GitHub: engelska skärmbilder och order

- **För den som hittar repot:** översikten, sonarn och det nya sjökortet på engelska, med båtremsan och knapparna; orderna i texten är engelska; README.sv.md säger att
  telefonen fungerar. Repots korta beskrivning nämner den delade världen och båda språken.
- **Var:** `README.md`, `README.sv.md`, `docs/bilder/` (`konvoj-kort` frö 4 och `clyde` frö 4, `?sprak=en&stilla`, 1600 × 1000).

<!-- 2026-12-24-granskningen-av-rattelserna.md -->
## 2026-12-24 – Granskningen av de fyra rättelserna: läckvatten på botten, kamraternas telegram och bomberna som sjunker

- **På botten med läckvatten:** en båt som låg på botten med vatten ombord och måste undan för ett fartyg kunde läggas över djupt vatten, tung och
  utan fart, och sjönk förbi krossdjupet på fyra minuter. Nu ligger den kvar på botten, också med en jagare nära. En båt som en tidigare
  väckning lämnade svävande men räknad som på botten har lättat nästa gång den väcks (inte om den har läckvatten).
- **Telefonen i hytten:** i krig och efter överenskommelsen ringde varje telegram om en kamrat i ett annat hav, också med `direktiv ring fara`.
  Nu ringer bara vändpunkten själv och hemkallelsen.
- **Självförsvar:** angreppet börjar när de skarpa sjunkbomberna fälls nära båten. Förut räknades det från detonationen, och den som svarade medan
  de sjönk hade skjutit mot ordern och kallades hem.
- **Hemkallelsen** som avslutar ett direktiv säger det: "Staben har kallat hem oss. Direktivet är avslutat, vi håller kursen." Ett direktiv som
  gavs efter hemkallelsen stryks inte när en äldre sparfil läses in.
- **Var:** `Sea._waterlogged`, `_really_lying` och `safe_place`; `FleetWord.about_phase`; `weapons.drop_charges`; `FirstOfficer._recall_watch`.
  Tester: `test_vila_botten.py`, `test_hytten.py`, `test_epoken.py`.

<!-- 2026-12-24-hall-undan-och-att-backa.md -->
## 2026-12-24 – Håll undan ger fart, och att backa en utläggning

- **För spelarna:** `direktiv håll undan` gav en kurs bort från fienden men ingen fart, så en båt som låg nästan stilla blev kvar. Nu går den undan i
  8 kn (5 på smygmotorn) eller den fart `tyst`, `normal` och `snabb` säger, aldrig så fort att propellern kaviterar, och bara när plottet har någon
  att hålla undan från. Har ni själv beordrat `fart 0` eller `ligg still` ligger båten kvar, och en lapp på skrivbordet säger det. I väntläget och på
  botten ligger den också kvar, och det som räddar båten går före.
- **Var:** `_away`, `_away_speed` och `stopped_t` i `sim/stations/directives.py`. **Tester:** `tests/test_hytten.py`, ett per regel.
- **Mätt:** Clyde och Norska havet, kris och krig, 16 nya frön var (`kalibrering/README.md`, Direktiven). Båten går i 5 kn när direktivet får styra, men
  avståndet till fienden och tiden under jakt ändras inte säkert: det mesta av stillaliggandet i Clyde är väntläget och botten.
- **Att backa en utläggning** (`docs/SERVER.md`): prövat vad version 6 gör med havsfiler i format 7. Servern startar, tar en äldre kopia om det finns en och
  börjar annars om havet. Därför: stoppa, lägg tillbaka hela mappen från kopian före utläggningen, byt version, starta. `tests/test_deploy.py` vaktar
  att bytet inte går fram igen av sig självt.
- **Jobbloggarna:** nya `gh` vägrar skriva ut en logg med styrkoder. `ci_rapport.gh_log` ber om den med flaggan, utan den när `gh` är äldre, och tar bort
  koderna. `tests/ci.py` skriver de fallna jobbens logg genom den; `matning_ci.py` hämtar ingen jobblogg själv.

<!-- 2026-12-24-hav-som-hanger-laddningen.md -->
## 2026-12-24 – Ett hav som hänger: medan det läses in, och när den siste går

- **I spel:** en kapten med sin båt i ett hav som fastnar medan det läses in kan inte längre byta hav och få en båt till; han får "servern
  hann inte svara" och kan försöka igen. Fastnar ett hav som aldrig öppnats kommer de andra ändå in i de andra haven. Ett hav som bara är
  långsamt dödas inte för att dess ende kapten tröttnat och gått: det får spara klart, och inget går förlorat.
- **Var:** `server/omrade.py`: `Areas.unheard`, `boat_of`, `_silent`, `AreaProcess.wind_down` och `gone` (`close` dödar efter 20 s bara när lobbyn
  stänger eller havet startas om från en kopia), `START_TIMEOUT_S` 60 ⇒ 20 s. `server/app.py`: spärren i `Server._new_sea`, prövad igen när
  ordern går. `docs/SERVER.md` § 3. Test: `tests/test_hangt_hav.py`.
- **Mätt** (granskningens skript, en körning var, lokal server): byte av hav medan det gamla hänger i inläsningen två båtar ⇒ nej och en båt.
  Första öppningen av nord3 hänger: Clyde, staben och Norska havet nej efter 60 s ⇒ inne efter 22–24 s. nord3 hänger när den siste går:
  de andra haven inne efter 20–22 s ⇒ 8–9 s. Tyst i 35 s med en ensam kapten: dödad och tillbaka vid havets tid 1 i stället för 14 ⇒ lever,
  och havets tid 51.
- **Kvar:** startas ett hav om från en kopia (`k114-admin starta-om`) och nästa process hänger redan medan den läser in sig, går det inte att
  veta vems båtarna är, och de andra haven väntar tills den dödats (180 s).

<!-- 2026-12-24-hav-som-hanger.md -->
## 2026-12-24 – Ett hav som hänger stänger inte de andra

- **I spel:** slutar ett havs process svara går det att gå in i de andra haven och att ladda om sidan där, som vanligt. Förut kom ingen in
  någonstans, och det gick inte över av sig självt. Den som har sin båt i det hängda havet känns igen och får aldrig en andra. Efter en minut
  byts processen, och kaptenerna är tillbaka i sina båtar, högst fem spelminuter tidigare (den senaste sparningen).
- **Var:** `server/omrade.py`: ett lås per hav (`Areas._locks`), svaret ur läget bredvid filen (`_silent`), `AreaProcess._watch` (`HUNG_S`,
  `LOAD_HUNG_S`). `server/app.py`: staben prövar nästa hav, och en båt på väg väntar. `docs/SERVER.md` § 3. Test: `tests/test_hangt_hav.py`.
- **Mätt** (`hangt_hav.py`, frö 6, nord3 stoppad): ny kapten till Norska havet nej efter 60 s ⇒ inne efter 7 s, till Clyde inget svar på
  83 s ⇒ inne efter 7 s, Norska havets egen kapten tillbaka nej efter 60 s ⇒ inne efter 8 s; nord3 öppnas igen efter 60 s.

<!-- 2026-12-24-havet-stannar-inte.md -->
## 2026-12-24 – Havet stannar inte för en enda, och går att öppna efter ett fel

- **I spel:** en telefon på dåligt nät stannar inte längre havet för de andra (förut 2–11 sekunder åt gången), och en långsam telefon kastas
  inte ut så lätt. Ett hav som stängs av ett fel gång på gång öppnas ur kopian före: kaptenerna har kvar sina båtar och förlorar högst tiden
  sedan kopian, vanligen under en timme.
- **Var:** `server/utskick.py` (en sändkö per anslutning), `server/app.py`; `Area.fell`, `_go_back` och `_reconcile` i `server/omrade.py`,
  `server/sparande.py` (`fall.json`, arkivets `fallen`). `docs/SERVER.md`.
- **Mätt** (granskarens skript, lokal server, Clyde): fyra klienter som inte läser stannade havet 10,8 s, nu 1,1 s, som utan dem. Ett planterat
  fel stängde havet vid varje försök; nu går det vidare vid det tredje.
- **Prov:** `tests/test_utskick.py`, `tests/test_fel_som_bestar.py`.
- Kursförslaget i passen ber om en fart motorn gör (på smygmotorn nekades `fart 8` och båten låg kvar), och radion ber inte om en rapport med is på masterna.

<!-- 2026-12-24-isoppningarna-pa-engelska.md -->
## 2026-12-24 – Isens öppningar heter O1 och O2 på det engelska kortet

- **För spelaren:** det engelska kortet och teckenförklaringen visade "Ö2" medan navigatören sade "opening 2". Nu står det O2, och
  `opening 2`, `O2` och `go to O2` är order. Finns numret inte på kortet säger navigatören det. Kortet på svenska är som förut (Ö2), och
  `vak 2` (eller `ö2`) går till öppning 2, också när den är för liten; `vak` utan nummer väljer navigatören som förut.
- **Var:** `sim/en/ord_navigation.py`, `sim/en/order.py`, `GoToOpening.no`, `IceMixin._go_to_opening`. Test: `tests/test_icemap.py`,
  `tests/test_engelska.py`.

<!-- 2026-12-24-kennedys-tal.md -->
## 2026-12-24 – Kennedys tal till nationen

- **Krisen börjar när Kennedy talar**, 22 oktober 23.00 UTC (förut 19.00). En värld som redan är i kris fortsätter där den är, och telegrammet om karantänen
  kommer en gång.
- **Med antennen uppe hörs han själv**, genom kortvågsbruset, och översättningen står i loggen. På engelska är det hans egna ord. Radiomannen väntar
  när fienden är nära, och vid larm tystnar högtalaren. Den som låg djupt får en kort sammanfattning när antennen kommer upp.
  Är kaptenen i hytten, utloggad eller vilar båten får han höra det när han är tillbaka.
- **`kennedys tal`** spelar bandet igen, också på djupet; knappen finns i radiohytten. Talet hörs inte på `tal av`, och på `tal larm` bara när kaptenen begär det.
- **Moskva svarar dagen därpå.** Radiohyttens tavla visar karantänen först när staben eller talet har sagt den.
- `sim/kennedy.py`, `sim/stations/radio/president.py`, `web/client/src/ljud/moskva.ts`; källan i `web/README.md`. Scenarierna är oförändrade.

<!-- 2026-12-24-korta-arbetsreglerna.md -->
## 2026-12-24 – Arbetsreglerna kortade

- **`CLAUDE.md` är 20 kB i stället för 63.** Kvar: språket, kommandona, designprinciperna, en karta över var systemen bor med det som lätt bryts,
  de avslagna förslagen, arbetssättet och fallgroparna. Inget i spelet är ändrat.
- **Var resten tog vägen:** kalibreringen till `kalibrering/README.md` (Kalibreringen), kodens uppdelning till `docs/system/arkitektur.md`, världens delar till
  `docs/system/varlden.md`, vyerna, talet, råden och hytten till sina filer i `docs/system/`, och testkörningen och mätningarna till `docs/ARBETSSATT.md`.
  Texterna är flyttade ordagrant, utom där koden sa något annat.
- **Rättat mot koden:** engelskan är påslagen, en push till main lägger också ut servern, uppdragsmålen, stationspaketens filer och Tab-ordningen är
  kompletta, världens hav öppnas med `world_patrol_room`, provturen har ingen kort variant, och `PING_MIN_GAP_S` är 6 s.

<!-- 2026-12-24-lagesbilden-och-bevisen.md -->
## 2026-12-24 – Lägesbilden och bevisen: rapporterna betyder något

- **Lägesbilden (RA3):** har minst två båtar rapporterat ur samma område inom fyra timmar får alla i havet en sammanfattning från staben vid nästa
  sambandstillfälle, och området ritas på sjökortet: en ring med vad och när, som bleknar i tre steg och är borta efter fyra timmar. Den ersätter de
  enskilda rapporterna. Telegrammet säger hur många båtar, aldrig vilka eller var de är; kortet
  märker de rapporter vars båt kaptenen redan hört om med dess namn. Dator och telefon.
- **Bilder och bevis (RA4):** ett foto av en ankarplats eller ett fraktfartyg lugnar krisen lite, ett band med en Polarisbåt skärper den. Det följer med nästa
  rapport, och staben svarar. Pekar flera åt samma håll samma dag hörs det på Radio Moskva, med inslag som redan fanns. Kriget tippas bara av
  skotten: bilderna kan skjuta upp det, högst ett skott per dygn, aldrig orsaka det.
- **Högst en följd per rapport:** `sim/foljder.py`, gemensam för alla delar.
- **Var:** `sim/lagesbilden.py`, `sim/lagesomrade.py`, `sim/bevis.py`, `Readiness.ease`, `Epoch.counting`, `krisdagar.moscow`, `WorldState._evidence`,
  `kortritning.ts`. Tester: `test_lagesbilden.py`, `test_bevis.py`, `test_foljder.py`.
- **Granskat och rättat innan det kom ut:** staben upprepar inte samma område för varje rapport, och bilden kommer inte ihop med rapporterna den bygger på. En
  konvoj som går vidare är samma område. En medbåts bild tar inte fraktfartyget från spelarna. Radio Moskva växlar inte fram och tillbaka. Lugnande bilder i
  fred kunde ge ett tidigare krig: nu stryker de skott bara i krisen, aldrig ett som pågår, och växer ett struket räknas det igen. Kortet har högst tre områden,
  och klockslaget får plats på telefonen.
- **Mätt:** `kalibrering/krislaget.py`. Kriget kommer inte oftare eller tidigare i någon av raderna (200 världar var, också frö mot frö), och förlusterna är
  oförändrade inom slumpen. Lägesbilden är sällsynt med botar: 15 på 1 152 timmar hav med sex kaptener och 10 på 768 med en kapten och tre medbåtar,
  ingen i Barents och Clyde. Det beror mest på att få rapporter har en fiende med. Scenarierna är oförändrade (fingeravtrycket).

<!-- 2026-12-24-lugnare-tal.md -->
## 2026-12-24 – Besättningen talar mindre: `tal lugnt` är standard

- **I spel:** bara larm, förslag och svaren på det kaptenen beordrar eller frågar läses upp. Nya kontakter, plottets lösningar och annat som
  besättningen rapporterar av sig själv står i loggen. `tal viktigt` ger tillbaka den gamla standarden, `tal allt`, `tal larm` och `tal av` finns kvar.
- **Den som spelat förut** får också den nya standarden, om han inte valt `allt`, `larm` eller `av` i inställningarna.
- **Var:** `web/client/src/tal.ts` (`order`, `SVAR_S`, `SVAR_MAX`), `installning.ts`, `web/exportera.py` (`speech_levels`). Verkstaden är oförändrad.

<!-- 2026-12-24-medbatarnas-platser.md -->
## 2026-12-24 – Medbåtarna: egna platser, ert mål är ert och den levande båten glöms aldrig

- **Ett hav fullt av frånvarande är inte tomt:** båtarna under stabens befäl har egna platser i havet och tar inte av kaptenernas åtta. Är ni ensam inne har ni
  tre omkring er (en i Clyde) hur många kaptener som än är borta; förut försvann de när sex platser var tagna. Högst tre per hav, och vid fyra kaptener
  ingen: de som är kvar tas ur havet så snart ingen märker det. Sparade hav läses som förut och börjar inte om.
- **Ert mål är ert:** får ni ett mål medan en av stabens båtar anfaller det skjuter hon inte. Det prövas vid varje skott, också för ett skott som väntar på att
  båten blir rak, och hon skjuter inte med ert anfallsmål inom 5 sjömil.
- **Den levande båten går före:** ersätts en sänkt eller hemkallad båt av en med samma namn står den nya kvar i torpedrummets varningar och på kortet. Det
  mesta var redan rätt; nu stryks de gamla först i telegrammet, och hela vägen är provad.
- **Flyget:** ett plan som hittar en av stabens båtar höjer inte längre beredskapen i havet för er.
- **Telegrammen:** "B-130 UNDER STABENS BEFÄL RAPPORTERAR KL …" när staben för vidare det en av dem sett.
- **Var:** `Botkapten.far_skjuta`, `medbatar.weapons_free`, `AircraftAI.found_boats`, `Sea.extend`, `Room.extend`, `omrade.staff_place`, `Area.captains_seats`,
  `server/medbatar.py` (`Crew.put_in`), journalraden `medbat_plats`.
- **Mätt:** torpeder mot en spelares mål i 4 av 8 nya frön före och 0 av 8 efter. Med åtta platser tagna i alla fyra haven och tio medbåtar 0,54 kärna och
  omkring 815 MB som högst vid en omstart (Macen, `kalibrering/README.md`). Scenarierna är oförändrade (fingeravtrycket), och sparfilerna från version 6
  går att läsa (`sparprov.py`).

<!-- 2026-12-24-medbaten-hinner-dit.md -->
## 2026-12-24 – Medbåten skickas bara mot det hon hinner, och två råd som krockade

- **I spel:** rapporterar ni en jagare eller en patrullbåt i fart skickar staben ingen medbåt efter den längre: hon går i 8 knop. Hon skickas mot konvojer,
  tankfartyg och transportfartyg, till posten på en ubåts väg, och mot annat som går i högst 8 knop. En annan kapten skickas som förut, och är ni lediga kan
  ni få målet själva. Går ingen säger staben det: "INGEN ANNAN BÅT I NÄRHETEN KAN GÅ DIT". Högst en gång i timmen och en gång om samma mål, och bara om
  rapporten inte lett till något annat (ett bevis räknas före, liksom stabens svar i duellen och det första uppdraget) och ingen annan har order om målet.
- **Mätt** (`kalibrering/rapportens_vag.py`, Karibien och Norska havet, fred och krig, frön 1–4): medbåten fann målet i 1 av 16 spel, både före och
  efter. Jagarna är borta ur uppdragen, men transportfartygen går i 10–16 knop, också fortare än hon. Siffrorna i `kalibrering/README.md`.
- **Råden:** plottet ber inte om ett nytt ben medan sonars gir för att lyssna akterut väntar på svar, högst 2 min (Norska havet: "kurs 065, fart 4", och 17 s
  senare "kurs 185").
- **Provköraren:** `låg_fart_kvar` räknar bara den låga fart besättningen föreslagit och kaptenen följt. Larmet i Karibien kom av att boten själv
  beordrat fart 3, en halv minut före sonars råd om fart 4.
- **Slutrapporten:** `KeyError: 'own_err_nm'` kom av rapporter som ett prov skrev för hand, aldrig av radion. Ett test vaktar varje slags rapport.
- **Var:** `sim/svaret.py` (`_staff_can`, `_nobody`, `_say_nobody`, `_place_has`), `stations/plot.py` (`_sonar_turns`), `stations/baffles.py` (`turn_pending`),
  `kalibrering/orakel.py` (`_slowed_by_advice`). Tester: `test_svaret.py`, `test_rad_krockar.py`, `test_orakel.py`.

<!-- 2026-12-24-ny-bat-sparas.md -->
## 2026-12-24 – En ny båt sparas genast

- **En helt ny båt** sparades först vid havets nästa sparning, upp till fem spelminuter efter inträdet. Dog havets process dessförinnan fick kaptenen en
  annan båt, och två nya kaptener kunde få samma båtnamn. Nu sparas havet strax efter inträdet, som förut högst var 30:e sekund.
- **Provat:** havets process dödad (SIGKILL) strax efter inträdet: samma kapten får samma båt, och nästa får en annan. `Area.save_due` i `server/omrade.py`,
  `tests/test_omraden.py`.

<!-- 2026-12-24-nycklar-med-bindestreck.md -->
## 2026-12-24 – k114-admin tar emot nycklar som börjar med "-"

- **Felet:** var 64:e spelarnyckel börjar med "-", och då läste `k114-admin` den som en flagga ("the following arguments are required: tid").
- **Nu:** `sparra`, `hav`, `sparka` och `logg --vem` tar emot dem som de är. Nyckeln görs om till sin hash före argparse.
- **Var:** `dash_keys` i `server/admin.py`. En ny flagga måste vara kortare än 16 tecken; `tests/test_admin.py` vaktar det.

<!-- 2026-12-24-orden-siffrorna-minnet.md -->
## 2026-12-24 – Kaptenens egna ord, siffror ur andra alfabet och en webbläsare utan minne

- **Era egna ord sparas inte i havet (S9):** ett felskrivet `kurs mott <ord>`, och platsen i `kurs mot <ord>` per telefon till starpom, låg kvar i havets fil,
  i kopiorna och i arkivet. Nu minns besättningen bara platsens namn som kortet har det. Känner den inte platsen frågar navigatören
  "Menade ni "kurs mot …"?", och svarar ni ja: "vi har ingen position för den platsen", med platserna han känner till. Ett citat i ett svar som inte hunnit sägas sparas
  inte heller. Orderna i journalen är som förut.
- **De gamla filerna:** ett hav rensas när det öppnas, och arkiven och de äldre kopiorna när texten stryks, också frågan som just ställts
  när filen sparades, frågan som väntar bakom ett larm och starpoms lapp om telefonordern. **Efter utläggningen:** kör
  `k114-admin rensa-arkiv --ja` en gång till, så rensas också arkiven som redan finns.
- **Siffror ur andra alfabet (L2):** `eld s-٣` kopplade bort kaptenen. Nu svarar besättningen "Kapten?", som på allt annat den inte förstår, i alla order med tal.
  Det gäller också det som råkade fungera förut (`kurs ０９０` med breda siffror).
- **Webbläsaren nekar sidan sitt minne (L9, den delen):** sidan stod kvar på "K-114 laddar …". Nu går det att spela, och menyn säger att
  webbläsaren inte minns båten eller valen när sidan stängs. Detsamma när minnet är fullt.
- **Var:** `CommandRegistry.own_words`, `Game.own_words`, `Station.place`, `reports.without_quote`, `sim/own_words.py`, `CommandSpec` (`re.ASCII`),
  `web/client/src/forvaring.ts`. Prov: `tests/test_spelarnas_text.py`, `tests/test_orders.py`, `test/forvaring.test.ts`, `e2e/varlden.spec.ts`.

<!-- 2026-12-24-oversikten-kontakterna.md -->
## 2026-12-24 – Översikten: kontakterna får bredden, och natten går att läsa

- **I spel** (webbklienten på datorn): mitten har tre spalter, sjökortet, kontakterna och djupprofilen. Kontakterna är ungefär dubbelt så
  breda och har en rad var; med sju kontakter i `konvoj-kort` syns alla i 1600×1000, förut tre. Antalet står i rubriken. Ryms inte alla
  klipps listan mellan två rader, också när den rullas, och rubriken säger hur många som är kvar. Under kontakterna står uppdraget med tiden och sambandet, och
  bredvid systemens varningar, som inte tar någon plats när allt är normalt. Vid många skador står all fara först i en lista, före
  kontakt fyra och fem, med antalet som inte syns i rubriken. Ett fönster lägre än 930 bildpunkter har två spalter; ett förslag från
  besättningen byter aldrig layouten.
- **Borta:** den stora kompassen och djuplistan bredvid loggen. Bäringarna till kontakterna står i tabellen och över vattenfallet,
  periskopdjupet, isen och ekolodet i en rad under djupprofilen, prov- och krossdjupet i profilen eller i raden.
- **Sjökorten:** det lilla skriver bara kontaktens namn, och namnen ligger inte på varandra. I det stora har ett vrak ett namn, och
  teckenförklaringen är dold tills kaptenen trycker `?` eller klickar på raden under kortet; valet minns webbläsaren.
- **Natten:** de svagaste texterna i rött ljus var 2,6–4,3:1 mot sin bakgrund och är nu minst 4,5:1, fortfarande röda. Telefonen är som förut.
- **Var:** `web/client/src/vyer/oversikt.ts` (`anpassa`, `sambandet`), `helarader.ts` (`fordela`, `Rullista`), `systemtavla.ts`, `djup.ts` (`Djuprad`), `kortritning.ts`, `sjokort.ts`,
  `stil.css`. Prövat i 900–1920 × 700–1200 på båda språken: ingen vågrät rullning och ingen rad klippt.

<!-- 2026-12-24-ovningstorpeder.md -->
## 2026-12-24 – ÖT: övningstorpeder i övningsduellen i Norska havet

- **I spel:** när staben ger två kaptener en övningsduell sätter torpedrummet övningsspetsar på fyra raka torpeder, två i tuber och två i reserv. En
  övningstorped som går under den andras skrov avgör övningen, utan skada; att först rapportera den andra räknas fortfarande. Beskedet kommer genast på
  långvåg till båda. Mot övningens mål väljer torpedrummet bara övningstorpeder, och en skarp torped frågar det om en gång. De andra tuberna är
  skarpa hela tiden: dyker en fiende upp går det att skjuta på den. När övningen är slut eller ställs in kommer stridsspetsarna på igen.
- **Var:** `sim/stations/torpedo_room/drill.py`, `sim/norska.py` (`_drill_hit`), `TaskReply.urgent` i `sim/uppdrag.py`, `inpassering.LIVE`.
  Testerna i `tests/test_ovningstorpeder.py`.
- **Mätt:** fingeravtrycket är oförändrat: scenarierna har ingen sådan övning.

<!-- 2026-12-24-pejlplatsen.md -->
## 2026-12-24 – Sänder vi igen från samma plats söker de där (RA5)

- **I spel** (bara i världens hav):
  - **Långa eller täta sändningar från samma plats** visar fienden att någon håller till där. Pejlingarna läggs ihop till en skarpare,
    och jagarna söker i en tätare ring kring platsen, och längre. Vid tre sändningar på två timmar, eller två minuter i luften,
    kommer en andra grupp, i kris och krig, tidigast 20 minuter efter den första. Under isen gör ubåtarna likadant. En annan båts jakt
    blir inte längre av era sändningar, och i passen räknas ingen plats.
  - **En kort rapport och sedan bort** är som förut. Den som gått åtta sjömil är på en ny plats.
  - **Radiomannen varnar före:** i sitt eget förslag, och med en fråga en gång per plats när kaptenen själv beordrar sändningen.
    `ja` sänder ändå.
  - **Efteråt säger han varför de kom:** "troligen" när de har oss, "kanske" när en ny jagare hörs nära platsen. Om de pejlat oss
    vet han aldrig, och en enda kort sändning får inte skulden. Har ni skjutit eller pingat strax före, eller var jagaren där redan, säger
    han inget eller bara "kanske".
  - **Uppgiftens rapport hålls kort:** blir hela rapporten 60 s eller mer föreslår radion bara kontakten staben frågat om (34 s),
    och spaningens rapport om styrkan får högst tre kontakter (58 s).
- **Var:** `sim/pejlplatsen.py` (regeln, delad), `campaign.py` (`_spot`, `_search`, `_second`), `stations/radio/spot.py` (varningen,
  frågan, förklaringen).
- **Kalibrering:** 1 152 spel, alla fyra hav, kris och krig. Den som sänder normalt märker inget (förluster 3 ⇒ 3 av 192). Den som sänder tätt
  från samma plats får fler grupper efter sig (1,6 ⇒ 2,1 per spel, förluster 27 ⇒ 25 av 192). Under isen kommer då en andra ubåt (ubåtsminuterna nära båten +36 %); i de
  öppna haven gör de extra grupperna ingen mätbar skillnad i hur länge jagarna är nära. `kalibrering/README.md`, Sändningarna och jagarna.
- **Prov:** `tests/test_pejlplatsen.py`; `kalibrering/sandningar.py` (i Actions: `matning_ci.py sändningar`); boten `sänder` i provköraren för haven
  (`skytt.py haven bot=sänder`), som också sänder i passen.

<!-- 2026-12-24-rad-som-krockade.md -->
## 2026-12-24 – Råd som drog åt var sitt håll, och en bot som stavar fel

- **I spel:** besättningen ber inte längre om två saker som tar ut varandra:
  - ingen fix på periskopdjup strax före Polarisbåten, och för radarn går vi till 40 meter när sonar har den som ska spelas in
  - inga sökben och inget ben åt plottet strax före kursen mot fraktfartyget, och ingen titt när periskopet nyss såg att sikten är för kort
  - en gir i taget för döda sektorn, och farten tillbaka efteråt kaviterar inte
  - plottet väntar fem minuter med sitt ben när navigatören nyss bett om en gir undan land eller grund
  - svarar kaptenen inte på "farten tillbaka" efter lyssnandet akterut påminner sonar en gång: båten blev kvar i 4 knop
  - två varningar om samma grund ger samma gir
  - radion ber inte om periskopdjup under is utan öppning, eller medan navigatören mäter en
  - `kurs mot vrak` upprepas inte när vi går dit, och samma undanmanöver först efter tio minuter till den som sagt nej (faller laddningar genast)
- **Mindre fel:** `eld mot S-4` utan en S-4 nekas genast också när båten lutar; `direktiv normal` höjer farten en gång under en dykning; en förlorad
  båts namn står en gång i båtraden; telegrafen och mottagna telegram klipps inte i 1440×900.
- **Provköraren** har boten `stavfel`: varannan order har ett skrivfel, också i hytten med starpom i befälet. Ett undantag i klockan är ett larm.
- **Var:** `baffles.py`, `plot.py` (`_land_ahead`), `freighter.py`, `evasion.py`, `officer.py` (`_radar_depth`), `navigation/`, `radio/`, `kalibrering/skytt.py` (`Typist`, `KNOWN`).
- **Prov:** `tests/test_rad_krockar.py`, `tests/test_orakel.py`. Siffrorna: `kalibrering/README.md`, Felen till utläggning 8.

<!-- 2026-12-24-raden-i-passen-och-hem.md -->
## 2026-12-24 – Råd som inte tar ut varandra: passen, vägen hem, bombad i 6 knop och övningsduellen

- **I spel:**
  - **I passen i krig** sade starpom "sakta, det var troligen farten de hörde", och vakthavande strax därefter "turbin, fart 10", också till den som redan
    saktat. Nu säger starpom "håll farten nere" till den som saktat, och vakthavandes råd gäller bara djupet i en kvart från att vi senast gick fort.
    Det gäller också rådet som redan låg i kön när kaptenen saktade. Är vi redan djupt nog föreslår han en kurs bort från den som pingar, i stället för ingenting.
    Faller laddningarna nära gäller farten bort från platsen ändå, i ett pass högst 10 knop också där det är för grunt att gå djupare.
  - **Vägen hem:** sonar fick ja till att lyssna akterut, och navigatören avbröt efter några sekunder med turbin och 8 knop. Nu väntar han tills det är tomt
    och kaptenen haft en minut på sig att svara på vägen tillbaka. Hemkallade ber sonar inte heller om 4 knop eller en gir mot en tappad kontakt, och vägen
    ut går aldrig så fort att propellern kaviterar på djupet (28 meter: 7 knop, 18 meter: 6). Kom rådet om vägen ut och sonars gir samma sekund ville sonar efteråt
    tillbaka till den gamla kursen, bort från vägen ut: nu väntar sonar medan ett råd om kursen står. Vakthavande vill inte upp för en titt på fartyg.
  - **Sjunkbomber nära i 6 knop** gav inget råd om det förra var färskt: gränsen var 5 knop, och språnget räknas först över 6.
  - **Övningsduellen** ges inte åt en båt som har stabens fråga om ett gemensamt uppdrag. Den andra kaptenen hade sagt ja och blev utan.
  - **Efter svåra skador** låg båten kvar i 1,5 knop i timmar fast reaktorn och framdrivningen var lagade, för farten som skadan sänkte höjdes aldrig igen och
    ingen sade något. Nu föreslår maskin den gamla farten när den går, om kaptenen inte själv valt en annan.
- **Var:** `EvasionMixin._slowed_down`, `_slow_holds`, `_away_course`, `EngineeringStation._note_cut` och `_speed_back`, `SLOW_KN`, `PassageStation.was_loud`, `EngineeringStation.slip_away`, `BafflesMixin.listening_astern` och `_course_asked`,
  `ExitMixin._listening_astern`, `NorskaMixin._may_exercise`.
- **Mätverktyget:** `skytt.py haven skede=hem` löser krisen efter en kvart och kallar hem, så att vägen ut provkörs; med i snabbt och fullt läge. Oraklet räknar inte
  samma kurs sagd igen som ett råd åt andra hållet, och inte radions kabel på väg hem (sambandstiden).
- **Mätt:** `skede=hem`, alla hav, ja, nej och slump, frön 2–4 (36 spel): 15 nya larm på main, 0 nu.
- **Tester:** `tests/test_passet.py`, `tests/test_baffles_everywhere.py`, `tests/test_damage.py`, `tests/test_spaning.py`, `tests/test_norska_uppdrag.py`, `tests/test_orakel.py`,
  `tests/test_convoy_look_after_aircraft.py`.

<!-- 2026-12-24-radio-moskva-i-krisen.md -->
## 2026-12-24 – Radio Moskva inspelad i radiohytten, också i krisen

- Alla sändningar som hallåmannen läser i radiohytten är inspelade med samma röst som i menyn: scenariernas tolv och krisens dagar med
  överenskommelsen (`krisdagar.SPOKEN`, 19 inspelningar). Förut läste webbläsarens röst dem, eller ingen alls utan rysk röst.
- `web/spela_in_radio.py` spelar in dem på en Mac, och ett prov säger till när en ny sändning saknar inspelning.

<!-- 2026-12-24-radiogrammen-vantar.md -->
## 2026-12-24 – Stabens första radiogram väntar tills ordern är läst

- Kaptenen såg radiogrammen komma samtidigt som, eller före, den hemliga ordern när man går in i världen. De kom 7–8 s efter
  inträdet i alla fyra haven, och ordern tar längre tid än så att skriva ut. Nu kommer de efter 90 s (`passage.ORDERS_S`), och
  starpoms rundtur kan skjuta på dem längre, som förut. Kriget och överenskommelsen väntar också medan ordern läses.
- Också ett sambandstillfälle som är öppet medan kaptenen läser väntar (`PassageStation.reading`, `radio/reception.py`), och stänger det
  under tiden säger ingen att vi missade det. En omplacering kommer som förut genast: den är en order till båten som är ute.
- Sonar samlar de avlägsna pingarna tills ordern kommit (110 s, förut 60): styrkan ordern gäller läggs ut då, och hennes eskort gav annars en rad
  till direkt efteråt (36 av 115 spel, nu 0).
- Klienten: ordern står först i loggen också när kaptenen läser den så länge att radiogrammen hinner före (`Logg.skrivEfter`), med
  klockan från när den kom.
- Prov: `tests/test_intradet.py` (de fyra haven, vändpunkten och ett öppet sambandstillfälle, sparat mitt i), `web/client/test/skarm.test.ts`.

<!-- 2026-12-24-radiohytten-i-haven.md -->
## 2026-12-24 – Slutgranskningen inför utläggning 7: radiohytten i haven, och kaptenens felstavade order

- **Radiohytten på antenndjup** fällde havets klocka i de hav som har krisen dag för dag (`moscow` var inte importerad i
  `sim/stations/radio/cabin.py`; aldrig utlagt). Prov i alla fyra haven, och `tester.yml` letar nu efter odefinierade namn (ruff F821).
- **"Menade ni …?"** på en felstavad order verkställs aldrig av starpom, inte heller inom hans mandat: bara kaptenens ja gör det.
- **"Förbindelsen är tillbaka."** står i loggen med tiden nu och inte havets startklocka.

<!-- 2026-12-24-samarbetet-granskat.md -->
## 2026-12-24 – De gemensamma uppdragen och lampan efter granskningen
- **I spel:** i mörker säger vakthavande bara det utkiken ser. Ligger stabens läge för en av våra vid lanternorna säger han att det kan vara hon
  och föreslår anropet; annars inget råd, men `signalera S-3` går ändå, och svarar hon får båda namnet. Frågar staben om ett gemensamt uppdrag
  och en omplacering på en gång gäller ett `ja` till radion alltid uppdraget. Skrivet: `staben ja om uppdraget`, `staben ja om omplaceringen`; bara
  `staben ja` går när en fråga väntar, och väntar två frågar radion vilken. Knapparna säger vilken fråga de svarar på.
  Två ja till avledningen ger nu alltid ett uppdrag: avledaren får gå upp till 15 nm till sin plats, och går avledningen (eller konvojen) ändå inte
  ger staben vakten och säger varför. Förut blev svaret "DET BLIR INGET GEMENSAMT UPPDRAG" i 23 av 24 fall i Norska havet.
  Resten av granskningen: svarstiden till staben räknas för var och en från när den hörde frågan (den som hörde den nio minuter senare fick
  bara en). Avslutar staben frågan för att den andra sagt nej får vi veta det och förslaget försvinner; förut lovade radion en order som aldrig
  kom. Blir avledningen vakten ligger ingen styrka kvar i havet. `signalera` mot en amerikansk ubåt säger att hon är amerikansk. Vid
  signalknapparna på kontakten står vem signalen går till. Torpedrummets varning säger inte längre "ligger nära None" när skottet går på en kurs.
- **Var:** `CoopMixin._coop_begin`, `DECOY_REACH_NM`, `Pair.instead_of` (`sim/samarbete.py`); `LampMixin._lamp_sighted`, `_near_ours` (`sim/stations/lamp.py`); `CoopAnswer`, `MoveAnswer` och `MovesMixin.resolve` (`sim/stations/radio/`);
  `web/client/src/vyer/signalknappar.ts`.
- **Prövat:** granskarens skript (`natten.py`, `omrostning.py`, `blir_det.py`: 0 avslag i alla haven, sex frön) och ett test per fynd. För fynd 4–10: `kvar.py` (0 av 128 med fartyg kvar), `fraga.py`, `polaris.py`.
- **Kvar:** en signal eller ett uppdrag röjer genast att kamraten är sänkt (fynd 7). Det är avsiktligt tills vidare.

<!-- 2026-12-24-signalerna.md -->
## 2026-12-24 – KM3: färdiga signaler och signallampan

- **I spel:** en annan kapten i samma hav nås med åtta färdiga signaler, aldrig fri text. Med radio (`signal B-59 jagad`) är det en vanlig
  sändning med pejlrisk, framme vid mottagarens nästa sambandstid med läget då, högst en var tionde minut till samma båt. Mottagaren kan
  stänga av en båt (`signal B-59 av`). Möts två båtar i ytläge föreslår vakthavande signallampan (`signalera S-3`): båda får varandras
  namn, plottet heter sedan "S-3, B-59", och signalerna är framme på fem sekunder utan radio. På natten kan en jagare se blinket. Ligger
  stabens läge för en av våra båtar nära en ubåt i plottet säger plottet det en gång, och torpedrummet frågar före skottet.
- **Var:** `sim/signaler.py`, `sim/stations/radio/signals.py`, `sim/stations/lamp.py`, `Knowledge.maybe_comrade`, `DestroyerAI._emissions`.
  Testerna i `tests/test_signaler.py`.
- **Mätt:** utan andra båtar är spelet oförändrat (fingeravtrycket).

<!-- 2026-12-24-signalknapparna.md -->
## 2026-12-24 – Signalerna: knappar för signalerna och svaret till staben

- **I spel:** i radiohytten står Ja och Nej till staben medan frågan om ett gemensamt uppdrag väntar, våra båtar i havet att välja
  mellan, och signalerna till den valda. På en av våra båtar i ytläge står Anropa och sedan signalerna. Samma knappar på telefonen.
- **Var:** `web/client/src/vyer/signalknappar.ts`, använd i `rumsknappar.ts`, `kontaktknappar.ts` och `skrivbord.ts`. En grupp utan
  synliga knappar tar ingen plats (`knappar.ts`). Testerna i `test/signalknappar.test.ts`, `e2e/signaler.spec.ts` och `e2e/signaler.mobil.spec.ts`.

<!-- 2026-12-24-sk1-omgivningen.md -->
## 2026-12-24 – Sjökortet: kusterna runt havet (SK1)

- **I spelet:** utanför havets ram visar sjökortet kuster, öar, grova djup, namn, handelsleder och vägarna till grannhaven, 300 sjömil åt varje håll och
  blekare än havet. Längst ut övergår kortet i världskartan. Havet man får gå i är lika stort som förut, och det är det ramen visar.
- **Var:** `web/omgivning.py` (Natural Earth, allmän egendom), `web/omgivning/`, `web/kortnamn.json`, `web/sjokortsfiler.py`; klienten `sjokortsdata.ts`,
  `vyer/kortgrund.ts`, `fastlager.ts`, `projektion.ts`. Servern och kortfilerna är orörda. `tests/test_sjokortsfiler.py`.

<!-- 2026-12-24-sk2-detaljerna.md -->
## 2026-12-24 – Sjökortet: djupsiffror, namn och kanter (SK2)

- **I spelet:** djupsiffror mellan kurvorna, svaga toner efter djup, bottens slag, namn på bankar, öar och orter, latitud och longitud i kanten, skalstock,
  kompassros med missvisningen 1962 och korta noter. Mer syns ju närmare man går.
- **Var djupen kommer ifrån:** sjökortet, aldrig den riktiga botten. Saknas ett berg på kortet saknas det i siffrorna också.
- **Var:** `details` i `web/sjokortsfiler.py`, `vyer/kortgrund.ts` (`siffror`, `botten`), `vyer/kortkant.ts`.

<!-- 2026-12-24-sk3-telefonen-och-farten.md -->
## 2026-12-24 – Sjökortet: telefonen och farten (SK3)

- **I spelet:** samma kort på telefonen, med nyp och drag hela vägen ut till världskartan. Kortet ritas fortare än förut.
- **Mätt** (`web/client/mat_kortet.mjs`, en ritning, medianen av åtta): Clyde på datorn i 12 px per sjömil 42 ⇒ 4 ms, på en telefon med fyra gånger långsammare
  processor 118 ⇒ 15 ms, och längst ut 165 ⇒ 17 ms. Karibien på telefonen längst ut 78 ⇒ 7 ms.
- **Var:** land, kust och kurvor görs en gång (`vyer/fastlager.ts`) och flyttas sedan bara; `mobil/karta.ts` (nypet).

<!-- 2026-12-24-sk4-granskningen.md -->
## 2026-12-24 – Sjökortet granskat och putsat: ej sjömätt vatten, hela namn, djup utanför ramen (SK4)

- **I spelet:**
  - **Clyde:** sunden runt Arran och Bute, Loch Fyne och Kilbrannan Sound syns nu som streckat land, "ej sjömätt", med noten "Båten går på grund där".
    Spelets kust är orörd, och kortet visar aldrig vatten där båten går på grund. Kolafjorden har samma streck.
  - **Namnen är hela:** inget namn går över ramen, bladets kant eller bilden, och gradtalen viker för namn, kontakter och kompassros.
  - **Grova djupsiffror utanför ramen**, i hundratal meter, "över 5000" där källan inte vet mer. Inget på grundare vatten än 200 meter.
  - **Kompassrosen och skalstocken ligger under kontakterna**, så att de aldrig gömmer en.
  - **Ett nätfel släcker inte omgivningen för hela passet:** kortet frågar igen efter 30 s, sedan allt glesare, högst var tionde minut.
  - **Uppdragens kvadrater** har inte längre världens banker och vägar på fel ställe.
  - **På engelska** är hela kortet översatt: namnen, lederna, noterna och graderna.
- **Var:** `web/omgivning.py` (`unsurveyed`, `soundings`, `--tillagg`), `web/kortnamn.json`, klientens `sjokortsdata.ts`, `vyer/kortgrund.ts` (`namnen`,
  `lodningar`), `vyer/kortkant.ts` (`plats`, `ledigt`), `vyer/sjokort.ts`. Engelskan: `sim/en/ord_sjokortet.py`.
  Resten av `sim/`, `server/` och `ui/` är orörda.
- **Mätt** (`mat_kortet.mjs`, en ritning, medianen av nio): datorn 2–4 ms och telefonen 7–19 ms, som förut. Med 5 000 punkters historia är Clyde på nära håll
  en tiondel långsammare: 6 ⇒ 7 ms på datorn, 24 ⇒ 26 på telefonen (medel av två omgångar om 15). Havets fil är 17–27 kB packad (förut 12–24).
- **Tester:** `tests/test_sjokortsfiler.py`, `web/client/test/sjokortsgrund.test.ts`. Fynden: `docs/uppdrag/granska-sjokortet-fynd.md`.

<!-- 2026-12-24-smafelen.md -->
## 2026-12-24 – Småfelen till utläggning 9 (SF2)

- **Servern tål mer:** ett fel i ett privat rum stänger bara det rummet, och kaptenerna får veta det; förut stannade klockan för alla rum. En full disk
  hindrar inte världen från att börja om.
- **Inget sant tal når kaptenen:** bäringen på ett nytt eko, avståndet i rådet om fotot och fraktfartygets bild är det besättningen mätt.
  Slutrapportens data bär inte längre båtens id.
- **Rätt i slutrapporten:** ett mål som en annan båt sänkte ger ingen sänkning och inget löst uppdrag ("målet sänkt av en annan båt"). Kollision med ett
  handelsfartyg heter kollision, inte rammad. En patrulltid som gått ut heter "Patrulltiden är ute för K-114".
- **Kriget eller krisen vänder under rundturen eller manöverprovet:** starpom avbryter det genast.
- **En förlorad kamrat** visas som borta tills staben saknar båten, också bland platserna i havet.
- **Klienten:** Ja, Nej och "Be om fortare tid" går att trycka på igen efter ett avbrott. Talet tiger inte i en ny värld. Vända till menyn och tillbaka
  läcker inget minne (15 vändor: 21 750 ⇒ 2 895 noder). Är båten tagen i en annan flik skrivs en rad i loggen, inte en per försök, och försöken
  glesas ut till ett i minuten. Kan sidan inte läsa det servern skickar ber den kaptenen ladda om efter fyra försök.
- **En lång orimlig order** söks inte längre igenom efter "Menade ni …?" (över 9 ord, 80 tecken eller 8 delar).
- **Provkörarens fem larm på frö 2:** navigatören vänder inte sin egen gir undan land mitt i svängen; sonar ber inte om mer fart än motorn ger;
  radion säger att sambandstiden är öppen när den vill ha ned farten; "djup 60" för radarn och för flyget glesas ut som ett råd. Det femte var
  provkörarens: starpoms order enligt direktivet räknades som ett råd kaptenen följt.
- **Havet står still kortare tid när det sparas** (S10): tappade spår behöll sin sista timme av bäringar för alltid, så sparfilen växte för varje
  dygn. Nu gallras de när de varit tappade i en timme. Efter 1,5 dygn, två kaptener och en medbåt: karibien 19 848 ⇒ 4 610 bäringar och 0,99 ⇒ 0,57 s att spara, clyde 23 766 ⇒ 996 och 0,84 ⇒ 0,21 s. Inget scenario ändras (fingeravtrycket, 30 och 300 min). Att dela upp själva
  sparandet står i `docs/TODO.md`.
- **Städat:** död kod och tre namn i dokumentationen som inte fanns. Uppdragets tidsgräns under vilan (L8) är oförändrad, med ett förslag i `docs/TODO.md`.
- **Var:** `Clock`, `Lobby.guarded`, `Seat.looks`, `Area._restart`, `WorldTheatre._ours`, `facit.lost_cause`, `Taktrad.omigen`, `Tal.nyHalsning`,
  `Vy.slut`, `Anslutning`, `CommandRegistry.guess`, `OfficerStation._down_said`, `Knowledge.prune_lost`. Tester: `tests/test_smafelen.py`, `web/client/test/smafelen.test.ts`.

<!-- 2026-12-24-snabbare-testkorning.md -->
## 2026-12-24 – Snabbare testkörning i Actions (TK1–TK3)

- **I spel:** ingenting. Det är verktygen som provar spelet.
- **Jämnare delar (TK1):** testernas tider tas av sig själva ur de senaste körningarnas bevis (en artefakt, nattens på main alltid med), utan
  någon push; `tests/tider.json` är reserven och är förnyad (470 ⇒ 959 tester). De tre längsta testerna saknades i den och räknades som 10 s.
  `test_only_yes_…` (överfarterna) är delat per väg och frö, och krisens frön 1 och 2 är skilda åt: samma frön och samma krav.
- **Gemensam testkö (TK2):** `tests/ko.py <gren> …` slår ihop grenarna som väntar och kör en svit för alla. Faller den delas gruppen och bara
  det som föll körs om, tills den skyldiga grenen är funnen. Krockar sägs, och samma gren igen avbryter den gamla. Dör sessionen som leder tar en annan över.
- **Bara det som behövs (TK3):** `tests/ci.py` hoppar över tester vars kod, data och beroenden är oförändrade sedan de var gröna, och skriver vilka
  och mot vilken commit. `fallna=<körning>` kör bara det som föll. Push till main, pull requests, natten och slutprovet (`alla=1`) kör alltid
  allt: regeln står på ett ställe (`urval.far_valja`), och jobbet `bevis` prövar den en gång till och blir rött om något saknas.
- **Var:** `tests/urval.py`, `tests/beroenden.py`, `tests/ko.py`, `tests/ci.py`, `tests/tider.py`, `tests/conftest.py`, `tester.yml`.
- **Tester:** `tests/test_urval.py`, `tests/test_ko.py`, `tests/test_tider.py`.
- **Mätt i Actions:** längsta pytest-jobbet låg i snitt 57 % över medel före (sex körningar, 714–1037 s) och 34 % efter (fem körningar, 624–746 s).
  Målet, 15 %, nås inte: löparna är 0,7–2 gånger olika snabba, och ett enda test (ett hav i 24 h) tar 5–11 min och går inte att dela utan att
  kravet blir svagare. En hel svit tar 14–17 min (förut omkring 26, men då var kön längre). Oförändrad kod: 235 av 4 464 tester, 6 min. En
  ändring i `sim/` kör i stort sett allt. Det som föll: 2 min.
- **Provat med planterade fel:** ett test, en gren av fyra i kön, och ett fel i `kalibrering/orakel.py`: rött och rätt utpekat varje gång.
- **Rättat efter granskningen:** tester som faller genast kan inte längre stoppa planen (tider räknas bara ur gröna tester, och går de inte att räkna
  på används reserven); beviset kräver alla delar och jobb där allt ska köras, också om planen tappat dem tyst; avbryts kön medan den söker den
  skyldiga stoppas körningarna; `ko` och `ko-…` går inte att använda som namn; en svit viker först när utläggningens jobb står kvar i kö i två
  varv; och två arbetsträd på samma gren avbryter inte varandra.

<!-- 2026-12-24-spaningen-loses.md -->
## 2026-12-24 – Spaningen löses igen, och båten blir inte liggande efter botten

- **I spel:**
  - **Titten mot styrkan** väntar inte på att eskorten slutar pinga (det gör den aldrig). Vakthavande föreslår den när plottet inte har ett
    örlogsfartyg inom 5 sjömil, och säger att staben väntar på kurs och fart.
  - **Rapporten om styrkan** går med eskorten ned till 3 sjömil, och radion säger risken: "Obs, S-2 på 4,0 sjömil: de kan höra och pejla oss."
    Transporterna själva håller oss inte längre på djupet. Stark radar, flyg och jakt stänger som förut.
  - **Lösningen antecknas:** blir vi jagade innan rapporten är sänd kan den gå upp till en timme senare, med åldern utsagd.
  - **Har de drivit ned oss** väntar nästa titt och rapport tio till trettio minuter, inte tre.
  - **Anfall föreslås först när rapporten är sänd**, som stabens order säger.
  - **Lättar vi från botten utan fart** ber navigatören om fart 4 efter en halv minut. Förut kunde båten bli liggande i över en timme.
- **Varför det gick sämre:** titten hölls inne av väntan efter en nära ping, och varje ny ping började om den. Förut kom båten ofta upp av en
  annan orsak och låg redan uppe när lösningen kom.
- **Var:** `radio/sending.py` (`scouting`, `warship_near`, `_threat_to_report`, `_keep_force`), `OfficerStation._convoy_watch`, `Game.driven_lately`,
  `SteeringMixin._report_first`, `BottomMixin._lifted_watch`.
- **Mätt** (ja-boten, 480 h på frön som inte använts vid inställningen): rapporterade 7 av 73 ⇒ 22 av 75 (före rådens ordning 14 av 72).
  **Priset:** upp-och-strax-ned-igen 144 ⇒ 182 (före rådens ordning 422), en fjärdedel till en tredjedel fler. `kalibrering/README.md`, Spaningen.
- **Tester:** `tests/test_spaning.py`. Mätningen: `kalibrering/spaning.py`.

<!-- 2026-12-24-spaningens-risk.md -->
## 2026-12-24 – Spaningens risk sägs som den är: rättelser efter granskningen

- **I spel:**
  - **En jagare som nyss var nära är nära**, också när plottet börjar om lösningen (1,9 sjömil blev 7,0 ± 6,5 och rådet sade "7,0 sjömil")
    eller sonar tappat honom. Vakthavandes titt och radions rapport väntar fem minuter på det, eller på en ny lösning som duger.
  - **Mycket starka pingar** räknas som en jagare nära, vad plottet än säger: 5 sjömil för titten, 3 för rapporten.
  - **Rådet säger hur säkert avståndet är:** "Obs, S-2 på kanske 5,1 sjömil, lösningen är dålig och den kan vara närmare", eller "plottet
    tappade S-2 för 8 minuter sedan, och vi vet inte var den är". Titten säger inte längre "ett örlogsfartyg nära" när villkoret är att inget är det.
  - **Telegrammet säger åldern** på ett läge som är äldre än tre minuter: "FÖR 55 MINUTER SEDAN".
  - **Kaptenens fart 0 gäller** också när det ges på botten eller före djupet på samma rad.
- **Var:** `RadioStation.warship_near`, `_keep_ranges`, `escort_word`, `SonarRoom.ping_within`, `stations/escort_words.py`, `dispatch.report_text`,
  `BottomMixin._settle_watch`.
- **Mätt** (ja-boten, orörda frön 1000–1039, 480 h): följda råd upp med en jagare inom 3 sjömil 21 ⇒ 4, upp-och-strax-ned 191 ⇒ 174, rapporterade
  15 ⇒ 18 av 73. På granskningens frön 900–939: 20 ⇒ 3, 153 ⇒ 141 och 23 ⇒ 19 av 72. `kalibrering/README.md`, Spaningen.
- **Tester:** `tests/test_spaning.py`.

<!-- 2026-12-24-sparprovets-intrade.md -->
## 2026-12-24 – Jagaren vid inträdet i Norska havet var provets fel, inte havets

- **Sparprovet varnade** för en jagare på 1,9–4,1 sjömil 0 min efter inträdet. Det var åtta larm om fyra båtar (två jagare var) som redan hade spelat en
  halvtimme i den gamla versionen: världsoraklet räknade inträdet från när det självt började lyssna. Den enda som gick in då, en ny spelare,
  fick 12,7 sjömil. `entry.place` är oförändrad.
- **Mätt i Norska havet**, fred, kris och krig: 480 inträden när åtta kaptener går in på en gång, närmaste fartyg minst 9,3 sjömil; 107 inträden i ett hav
  som gått i sex timmar, minst 10,0. Inget under 6.
- **Oraklet** (`kalibrering/varldsorakel.py`) prövar nu bara den som går in: från `Boarded`, också en båt vars kapten kommer sent. `sparprov.py` säger till om
  den nya spelaren.

<!-- 2026-12-24-starpom-och-uppdraget.md -->
## 2026-12-24 – Starpom håller fast vid uppdraget

- **Kaptenens fall:** starpom sade ja till titten mot fraktfartyget och samma minut till djup 120, under skiktet, för en jagare på nio sjömil som inte
  hade oss. Felet låg i rådet, inte i starpom: att ett följt råd står fast gällde i tio minuter, och varje hot i plottet gjorde försiktigheten till en fara.
- **Uppdragets pågående steg skyddar det som det behöver**, så länge det pågår: masterna för titten, fotot, fyrarna och rapporten, kursen och farten
  på vägen dit, väntläget och posten. Plottets ben om andra fartyg, sökbenen, skiktet, smygmotorn och botten väntar, också för en kapten som har befälet själv.
- **Platsen hålls tills uppgiften där är gjord**, också de sista sjömilen och mot en styrka som går: inga sökben, inga ben om fartygen till ankars, inget vrak,
  och går vi ändå bort tar navigatören oss tillbaka. Har kaptenen själv styrt bort är det hans sak.
- **En verklig fara går före som förut** (jakt, flyg, stark radar, skador, ett örlogsfartyg inom 5 sjömil). Starpom säger då varför: "Vi lämnar
  fraktfartyget så länge, de jagar oss.", och när det varit lugnt: "Faran är över. Vi söker upp fraktfartyget igen. Upp till masterna går vi tidigast
  om 19 minuter." Tar kaptenen befälet, eller är uppgiften gjord, sägs det inte.
- **Medan rapporten sänds** avbryter inte skiktet den, och efter att ha lyssnat akterut går vi upp i fart igen också när den gamla kursen leder bort.
- **En patrullbåt är ett örlogsfartyg**, också när bara periskopet sett henne och plottet saknar avstånd. Vet besättningen om ett inom 3 sjömil är vi inte
  uppe för fotot. Hon glöms inte när sonar tappar henne utan räknas i 20 minuter, men sedan inte längre: förut låste en patrullbåt som bara setts i
  periskopet uppdraget i timmar.
- **En mycket stark radar är ett örlogsfartyg nära** i en halvtimme, en timme när det händer igen. Starpom sade "Faran är över" och gick upp intill bevakaren.
- **Fraktfartyget som gått ifrån oss:** på turbinen ikapp det om det går inom en timme. Annars säger vakthavande "Vi hinner inte ikapp det." och
  slår av på farten, i stället för att starpom sade att vi tog upp det.
- **Vakthavande säger varför titten väntar:** "Fraktfartyget är nära, men någon pingar. Vi väntar på djupet." I grov sjö håller trimmaren periskopdjupet
  för en kort titt på fyra minuter, om ingen fara är nära.
- **Botten mitt i uppdraget** kräver en fara som gäller oss: mot ett fartyg som bara är nära räcker djupet. Navigatörens väg runt ett grund stoppas aldrig av uppdraget.
- **Till botten utan en fara** är att ge upp uppdraget: då ringer han. Är kaptenen utloggad blir det en lapp, och uppdraget går vidare.
- **Var:** `sim/advice.py` (regel f, `Step`), `sim/stations/steps.py`, `Station.precaution`, `Game.danger_now`, `sim/stations/starpom.py`, `docs/system/besattning.md`.
- **Mätt** (`kalibrering/starpom_uppdrag.py`, alla slags uppdrag i de fyra haven, siffrorna i `kalibrering/README.md`): beslut som bröt uppdraget utan fara
  90 ⇒ 33 på 75 patruller och minuter på väg bort 659 ⇒ 503 (422 av dem är första uppdraget, som inte har något steg); i krig 53 ⇒ 24 och 255 ⇒ 34 på 24.
  Minuter på mastdjup nära örlogsfartyg 132 ⇒ 53, i krig 49 ⇒ 20. Inga förluster. Kvar är mest plottets ben och att lyssna akterut. Scenariernas
  fingeravtryck är detsamma.
- **Efter granskningen** (foto, 12 patruller var, före ⇒ efter): minuter på mastdjup inom 3 sjömil från ett örlogsfartyg 35 ⇒ 4 i kris, 21 ⇒ 4 i krig, 12 ⇒ 8 i fred;
  "Faran är över" med ett inom 3 sjömil 18 ⇒ 5, 5 ⇒ 3 och 18 ⇒ 6; på botten 171 ⇒ 0 min; fotograferade 3 ⇒ 7 av 36. Inga förluster.
- **Priset i anfall i krig:** att hålla vägen mot konvojen ger mer jakt, och det är inte slump: 926 ⇒ 1396 jagade minuter på 28 patruller (+17 min var, 95 % 5–29),
  sjunkbomber 0 ⇒ 28, en träff, ingen förlust och inget sänkt, för starpom skjuter inte utan kaptenen. Om han då ska hålla större avstånd är kaptenens beslut.
- **Starpom fotograferar när ordern kräver det** (kaptenens beslut; `ORDER_MANDATE`): också med kaptenen i hytten eller utloggad. Att sända
  röjer båten och är fortfarande kaptenens.

<!-- 2026-12-24-stridslarmet-intradet-krisen.md -->
## 2026-12-24 – Stridslarmet, inträdet och krisen: rättelser inför utläggning 7

- **Minuterna är ett spann:** "Jagare S-4 på väg mot oss, 6 till 13 minuter (god lösning)", ur osäkerheten i avstånd, fart och kurs. På en osäker lösning
  sägs inga minuter: "kanske här inom några minuter (osäker lösning)". Larmen kommer lika tidigt.
- **Ubåtar:** "fientlig" heter bara en säkert klassad, utländsk ubåt i krig. Annars "okänd ubåt", och "Den kan vara en av våra" när staben meddelat en
  egen båt. Övningsduellen larmar inte för båten ni övar mot. En säkert fientlig ubåt som hållits i tre minuter ger beredskap också på en dålig lösning.
- **Revun:** får de kontakt eller skjuter blåses den också efter ett larm ur plottet eller i skjutläget, om det inte är mindre än fem minuter sedan. Aldrig
  på ett gammalt tecken, och aldrig mot vårt eget fartyg i övningen. Flygets och vårt eget anfalls beredskap tystar inte jagarens. Är ni i en
  annan avdelning kallar vakthavande er också för beredskapen.
- **Gå in i världen:** en ny kapten tar aldrig en frånvarandes båt medan ett annat av haven har en ledig plats, och svarar ett hav inte i tid får ni
  aldrig en båt till i ett annat. På telefonen heter knappen "Visa haven" och "Dölj haven".
- **Slutet:** startade servern om medan ni läste slutet får ni beskedet när ni går in, inte tyst en ny båt. Har ni läst det klart kommer det inte igen,
  också om förbindelsen dog. Var ni ombord står det inte "medan ni var borta". Facit säger bara ett avstånd som översikten visade.
- **Var:** `stations/alert.py`, `knowledge.foreign_submarine`, `Scenario.drill`, `PlotTeam.shown`, `server/intradet.py` (`TAKES`), `Area._boat_for`, `NoAnswer`,
  `Area._end_aboard`, `Areas.unread`.
- **Mätt:** nya frön, 260 h: 0,48 ⇒ 0,57 stridslarm/h (målet högst 0,7), 0 av 75 sjunkbomber utan larm före, det första larmet kom
  högst 2 s senare. Beredskap före 10 av 16 torpeder i `duell-kort` (förut 0). Sanningen låg inom minuternas spann i 14 av 23. `kalibrering/README.md`.

<!-- 2026-12-24-svansen-och-direktiven.md -->
## 2026-12-24 – Slutgranskningen inför utläggning 7: direktiven medan vi skakar av oss en skuggare

- **Svansen:** `direktiv normal` och `snabb` tog båten upp på turbin igen efter varje råd att smyga, så att uppdraget nästan aldrig löstes
  (3 av 16) och 4 av 8 båtar sänktes i krig. Medan uppdraget pågår väntar nu farten i direktivet (också i `håll undan`), och starpom säger det en
  gång på skrivbordet (`DirectiveMixin._shaking_tail`). Norska havet, frön 1060–1065, fred och krig: löst i 32 av 32, 0 sänkta.
- **Frågan om fortare tid** går inte till en kapten vars telefon ringer eller vars eget `tid till …` går: ett ja strök valet utan ett ord.
- Provköraren känner plottets ben strax före passets kurs (`skytt.KNOWN`).

<!-- 2026-12-24-tappat-nat-i-fullt-hav.md -->
## 2026-12-24 – Tappat nät i ett fullt hav: tillbaka till båten

- **I spel:** är alla åtta platser tagna och en kapten byter nät kommer han tillbaka till sin båt. Förut fick han "området är fullt" och
  hamnade i menyn, för hans egen döda anslutning räknades mot honom. Nu är svaret "båten har redan en kapten" tills servern märkt att den
  är död, och klienten försöker igen av sig själv. Detsamma när hela världen är full.
- **Var:** `Areas._full`, `AreaProcess.captains` (`server/omrade.py`). Test: `tests/test_overgivna.py`.
- **Mätt** (`tappad_i_fullt_hav.py`, frö 5, nord3, åtta inne): "området är fullt" i 48 s ⇒ "båten har redan en kapten" från första försöket,
  och inne i sin egen båt efter 58 s, när servern släppt den döda anslutningen (samma väntan som i ett hav med sju).

<!-- 2026-12-24-uppdraget-vantar.md -->
## 2026-12-24 – Uppdraget väntar medan båten vilar

- **Fristen står still** när båten vilar och de andra spelar, för uppdrag som bara gäller den egna båten: fotot, spaningen, råken, posten och fyrarna.
  Starpom säger den nya fristen när han lämnar över. Förut kunde ett foto bli "missad" 30 s efter att kaptenen kommit tillbaka.
- **Mål som rör sig väntar inte.** Är konvojen, fraktfartyget, Polarisbåten eller skuggaren borta säger starpom det, och staben ger ett nytt uppdrag inom
  en minut. I slutrapporten står "avbruten medan båten vilade", inte "missad".
- **En båt som vilar håller inte sin plats** mot de andras uppdrag: i Barents med fyra vilande får den som går in en order genast (12 av 12 frön; med
  platserna spärrade 7 av 12).
- `sim/vilan.py`, `docs/system/scenarier.md` (Uppdraget och vilan). Sparade världar läses som förut, utan ny version av sparformatet.

<!-- 2026-12-24-utlaggning-7-ihop.md -->
## 2026-12-24 – Inträdet, krisen, stridslarmet och medbåtarna ihop

- **Staben och slutet:** har er båt nyss slutat i ett litet hav skickar staben er aldrig dit, menyn och ordern säger varför, och i de stora haven går
  den nya båten in minst 30 nm därifrån. Ingen blir utelåst: är det havet det enda med plats är det öppet.
- **Medbåtarna är aldrig kaptener:** de står varken bland nyheterna om kamraterna eller i världens slutrapport, räknas inte i stabens val av hav eller i
  takten för flera båtar, och i facit står "(under stabens befäl)". Har en spelares båt fått en förlorad medbåts namn säger staben inte att den
  tystnat, och tvärtom.
- **Var:** `Server._shut`, `_closed_until` och `_lost`, `stangdaHav` i `meny.ts`, `ComradesMixin` (`_staff_after`), `_staff_boats_message`,
  `Tempo._cap`. Ett test per söm: `tests/test_somnar.py`.
- **Mätt:** fingeravtrycket mot version 6: bara stridslarmet flyttar scenarierna. Sparfilerna från version 6 går att läsa (`sparprov.py`).

<!-- 2026-12-24-vad-rapporten-leder-till.md -->
## 2026-12-24 – Vad rapporten leder till: en annan båt skickas, och staben ber om bekräftelse

- **I spel:** rapporterar ni en konvoj, ett transportfartyg, en jagare eller en främmande ubåt med god lösning skickar staben en annan båt dit, en kamrat
  utan uppdrag eller en medbåt. Ni får genast veta vilken, och sedan hur det gick: båtens egen rapport om målet, en sänkning, eller att den inte
  fann det. Når ingen dit och är ni lediga får ni målet själva. Är lösningen osäker ber staben er bekräfta den inom en timme, och svaret avgör:
  målet blir er nästa uppgift, en annan båt skickas, eller ingen.
- **Regler:** högst en följd per rapport. Ingen tas från ett uppdrag han har. Staben räknar bara på det som rapporterats, så en felaktig rapport skickar båten fel,
  och den säger aldrig att en båt är förlorad. Den som är jagad eller har order att tiga får ingen fråga, och får båten en sådan order
  medan frågan är öppen faller den. Inga nya order och inga nya vyer.
- **Rättat på vägen:** konvojens kurs och fart i den sända rapporten var hastighetens öst- och norddel ("BASKURS 353, -13 KNOP"). Det gäller också
  det kamraterna fick vidare av staben.
- **Efter granskningen:** en god rapport om samma mål, från vilken kapten som helst, avgör en öppen fråga, och samma kontakt ger ingen fråga två gånger.
  Två lediga kaptener får inte varandras mål. En sänkning någon annanstans räknas inte som det rapporterade målet. Posten på en ubåts väg slutar med
  "FANN INTE" i stället för "HAR INTE SVARAT". Tankfartyg som klassats till slut räknas nu, också i det kamraterna får veta (tabellen sökte "tanker").
- **Var:** `sim/svaret.py` (`AnswerMixin`), `sim/foljder.py` (regeln, delad av alla delar), `stations/radio/confirm.py`, `Task.origin`,
  `RadioMessage.confirm`. Huvudstabens egen "FÖLJ KONVOJEN" gäller nu bara scenarierna.
- **Mätt** (ja-boten, fyra hav, fred, kris och krig, frön 1–8, ensam och med tre medbåtar, 1529 h i speltid): 81 rapporter, 67 med något staben
  kan vilja veta mer om, 21 av dem (31 %) fick en följd, alla sagda inom en timme; förut ingen. Alla kom i Karibien och Norska havet: i Clyde bar
  rapporterna för gamla lösningar och i Barents var kaptenen ensam under isen. Ordertakten står still (579 ⇒ 581 uppgifter, dötiden som förut).
- **Svagheten:** följderna slutar sällan väl. Ingen av de 15 frågorna besvarades av ja-boten (den jagades eller hörde inget nytt), och ingen av de
  fem skickade båtarna fann målet. Med sanna rapporter om riktiga fartyg fann medbåten målet i 1 av 14: hon går i 8 knop mot jagare i 15, och
  jagas ofta bort när hon hittat dem. Siffrorna i `kalibrering/README.md`, Vad rapporterna leder till.
- **Tester:** `tests/test_svaret.py`. Mätningen: `kalibrering/rapporterna.py`, i `varld.py takt … medbatar=0,3`, och `kalibrering/rapportens_vag.py`.

<!-- 2026-12-23-hytten.md -->
## 2026-12-23 – Kaptenens hytt (H1–H4), kortare hjälp och Radio Moskva i radiohytten

- **I spel:**
  - **Avdelning 2 är kaptenens hytt.** `gå hytten` lämnar befälet till starpom, `gå centralen` tar tillbaka det. Kojen, sömnen, mässen och kortspelet är borta.
  - **Tiden går till något:** `tid till samband`, `målet`, `kontakt` eller `04:30`, högst 60×, och saktar i tid. En fråga ringer, `fortsätt` tar upp det
    igen, vid fara är kaptenen i centralen. Annat nytt är en lapp på skrivbordet.
  - **Direktiv till starpom:** vart (`posten`, `patrullera`, `följ S-1`, `håll undan`), hur (`tyst`, `normal`, `snabb`) och när han ringer (`ring alltid`,
    `örlog`, `fara`). Att rädda båten går alltid före.
  - **Skrivbordet**, också i telefonen: ordern, direktiven, lapparna, och knappar för rapporten, uppdrag, byta hav, telegrammen, loggboken och korten.
  - **`hjälp` är kort:** de vanligaste orderna, och resten i grupper (`hjälp vapen`). Ordlistan är `hjälp ryska`.
  - **Radio Moskva hörs i radiohytten** när sändningen är inspelad. Tills filerna finns är den text som förut.
- **Äldre sparfiler:** sparformat 7. Kaptenen i mässen eller kojen är i hytten, och en väckningstid blir tiden till det klockslaget. `EPOCH` är orörd.
- **Var:** `sim/stations/cabin.py`, `directives.py`, `rooms.py`, `starpom.py`; `sim/state.py` (`_v6_to_v7`); `sim/orders.py` (`help_text`, `HELP_GROUPS`),
  `Station.HELP_GROUP`; klientens `vyer/skrivbord.ts`, `ljud/moskva.ts`, `mobil/hytt.ts`; `web/exportera.py` (`ljud.moskva`), `web/spela_in_radio.py`.
- **Mätt:** `kalibrering/hytten.py`, siffrorna i `kalibrering/README.md`, Direktiven.
- **Rättat efter granskningen (2026-12-24):**
  - En felstavad order i hytten stoppade spelet, och på servern havet för alla. Nu står navigatörens "Menade ni …?" i loggen, och ingen ringer om det.
  - `tid till målet` når fram: starpom säger nej till sökben och omvägar, lägger tillbaka kursen efter en gir, räknar mötet med ett mål som går och
    säger genast nej när vi inte hinner ifatt. `direktiv posten` håller möteskursen i stället för att riva upp den.
  - Går ni bara genom hytten, med pilarna till torpedrummet, behåller ni befälet.
  - `sov`, `väck mig`, `mässen` och `spela kort` svarar med vad som finns i stället. Kojen är borta ur texten.
  - Skrivbordet ber er svara bara medan telefonen ringer. Kommer sambandet medan en fråga håller tiden säger starpom det.
  - **Var:** `sim/stations/cabin_goal.py` (ny), `cabin.py`, `directives.py`, `rooms.py`, `CommandSpec.now` i `sim/orders.py`, `langsamt` i `skrivbord.ts`.
- **Tester:** `tests/test_hytten.py`, `tests/test_orders.py`, `tests/test_radiohytten.py`, klientens `skrivbord.test.ts`, `moskva.test.ts`, e2e `skrivbord*.spec.ts`.

<!-- 2026-12-23-vk1-provkoraren.md -->
## 2026-12-23 – VK1: provköraren för haven

- **I spel:** ingenting ändrat. För den som bygger: botar spelar världens fyra hav och passen i fred, kris och krig, och larmar när spelet gör
  sådant granskarna förut fick hitta för hand (stilla under färd, råd som vänds, råd som inte går att följa, uppdraget oense, fiende vid
  inträdet, fara utan råd, sanningens id …).
- **Så körs den:** `skytt.py haven`, eller `matning_ci.py haven` i Actions (~3 min). `mot=<commit>` spelar en äldre commit med dagens regler,
  `uppdrag=<slag>` jämför förlusterna med uppdraget och utan. `provkorare.yml` kör den på pull requests som rör `sim/` och fullt på natten.
- **Beviset:** stilla under isen 25 larm i 8 av 9 spel före rättelsen av 9.5, 0 efter; ubåten vid inträdet i 22 av 32 spel före rättelsen av
  9.6, 0 efter; duellen i krig förlorade 13 av 24 mot 0 av 24 utan uppdraget före, 0 av 24 efter.
- **Nya larm** på 180 spel av version 6 med frön som reglerna inte ställts in på (91–92): 19 på 648 speltimmar, 0,59 per 20 h, äkta och falska.
  Med de kända rådkrockarna inräknade 0,96.
- **Rådens ordning märks:** råd åt var sitt håll 123 på 648 speltimmar före den, 23 efter (olika frön). De som är kvar står i `docs/TODO.md`.
- **Kända fynd räknas för sig** (`skytt.KNOWN`) och ger inte felkod. Råd som krockar står par för par; ett nytt par larmar.
- **Var:** `kalibrering/orakel.py` (`HavsOrakel`), `skytt.py`, `varldsorakel.py`, `matning_ci.py`. **Tester:** `tests/test_orakel.py`,
  `tests/test_varld_matning.py`.

<!-- 2026-12-23-vk2-rapporterna.md -->
## 2026-12-23 – VK2: rapporterna ur Actions kommer med git

- **I spel:** ingenting. För den som bygger: en molnsession når inte artefakterna i GitHub Actions, och fick förut inga mätrapporter.
- **Mätningarna** (`matning_ci.py`) och **testerna** (`tests/ci.py`) lägger rapporten som en commit överst på sin egen gren (`matning/…`, `test/…`) och
  skriver den i loggen. Startaren hämtar den med git; artefakten är reserven. Aldrig på main eller någon annan gren.
- **De fallna testerna** kommer kort: jobben, testernas namn och slutet av loggen (jobbet `rapport` i `tester.yml`).
- **`kontroll.py` i Actions** på det egna arbetsträdet: `matning_ci.py kontroll [scenarier=…] [frön=N]`.
- **`behåll=1`** låter grenen ligga kvar, och `matning_ci.py hämta <namn>` tar rapporten senare.
- **Rättat:** `passet.py` läste ett jobbs `frö=9` som fröna 1–9, så i Actions räknades låga frön flera gånger. Siffrorna för passen som mätts i Actions
  är vägda mot de låga fröna (`docs/TODO.md`).
- **Var:** `kalibrering/ci_rapport.py` (ny), `matning.yml`, `tester.yml`, `kalibrering.yml`. **Tester:** `tests/test_ci_rapport.py`.
- **Provat:** en mätning av passen och en kontroll, startade och hämtade från molnet.

<!-- 2026-12-23-vk3-andringsloggen.md -->
## 2026-12-23 – VK3: ändringsloggen i småfiler

- **I spel:** ingenting. Varje steg är en egen fil i `docs/andringar/`, och `docs/andringar/bygg.py` bygger in dem överst i `docs/ANDRINGAR.md`.
- **Ingen krock:** en gren lägger till sin fil och rör inte loggen. Den som slår ihop bygger. Provet i `tests/test_andringar.py` slår ihop två
  grenar med riktig git: småfilerna krockar inte, två poster överst i loggen (som förut) gör det.
- **Krockar loggen ändå** (två grenar har byggt den eller skrivit för hand) säger git till. Ta ena sidan hel och bygg om.
- **En rättad post:** varje byggd post bär sitt filnamn i en kommentar, så rubriken går att ändra och bygga om.
- **Testet vaktar** att det byggda är precis vad filerna säger. En post som väntar på hopslagningen är tillåten på en gren men inte på main eller i en pull request
  mot main. En post skriven för hand kastas aldrig: skriptet säger att den ska in i en fil.
- **De äldre posterna** (354) står kvar som de var.
- **Var:** `docs/andringar/bygg.py`, `tests/valj.py`, `CLAUDE.md`.

<!-- slut på de byggda posterna; härunder orört -->

## 2026-12-23 – IN1: ett val för att gå in i världen

- **För spelarna:** menyn börjar med **Gå in i världen**. Staben väljer havet, menyn säger vilket och varför ("Staben behöver er i Karibien. Två
  kaptener är där."), och skälet står i ordern. Hinner havet bli fullt får spelaren det näst bästa och får veta det. **Välj hav själv** fäller ut
  de fyra haven och världskartan. Den som har en båt ute ser "Fortsätt i …" i stället.
- **Reglerna** (`server/intradet.py`): aldrig ett hav som är fullt, slutar, spelar klart en gammal värld eller är stängt för spelaren; en ny kapten till
  Karibien, aldrig under isen; helst där en till tre kaptener är; inte samma hav som sist om två är lika bra; annars där staben har flest slags uppdrag.
- **Var:** `Server._staff_sends`, `Areas.status` (`staben`), `Room.sent_here`, `varld.with_reason`, `stabensVal` och `gaInText` i `meny.ts`.

## 2026-12-23 – SP3: menyn säger när ett fullt hav får en plats

- **För spelarna:** hör platserna till kaptener som är borta står det "fullt" i listan, och beskrivningen börjar med att alla platser är tagna och när
  nästa tidigast blir ledig, i spelarens egen tid. Aldrig vems. Den som har en båt i havet ser det som förut.
- **Var:** `plats_kl` i `Areas.status` (`/k114/omraden`), `nastaPlats`, `omradesRader` och `kaptenerna` i `meny.ts`. En äldre server skickar inte fältet.

## 2026-12-23 – SP2: båten till en annan webbläsare, struken före utläggningen

- **Struken 2026-12-24** (kaptenens beslut: onödig). Den byggdes, men har aldrig funnits hos spelarna: en båt hör till webbläsaren den började i, som förut.
- **Kvar av bygget:** menyns sida om vad servern sparar, nu med en egen rad, **Det servern sparar** (`web/client/src/sparas.ts`, `sparas.js` hämtas
  när raden öppnas, så att klienten håller sig under 1 MB).
- **Rättat under bygget:** en menyrad som skulle vara dold syntes ändå på datorn, t.ex. "Fortsätt i …" när båtens värld hade slutat.

## 2026-12-23 – SP1: det kaptenerna skriver sparas bara så länge det behövs

- **För spelarna:** servern glömmer orderna när ingen kopia av havet behöver dem längre (oftast efter ett halvt dygn), sparar inte text som inte är
  en order, och kortar `fel`-texten till 80 tecken. När en värld är slut sparas havet men inte det kaptenerna skrev. Händelseloggen gallras efter
  30 dygn. Det står i klarspråk i README på båda språken.
- **Rättat efter granskningen:** de 30 dygnen gäller nu också kopiorna: texten stryks ur en kopia efter 15 dygn, räknat från när havet skrevs
  (`COPY_TEXT_S`), och huvudfilens order går högst 15 dygn bak. Fria ord efter `begär`, `förslag` och `ladda tub` sparas inte, och havet minns inte
  platsen i en `kurs mot`. Menyn och README säger att loggen har avtryck av både namn och nätadress.
- **Uppspelningen är som förut:** samma rapporter ur sparfilen (tre frön i `tests/test_spelarnas_text.py`); bara citatet i "förstod inte «…»" på en rad med
  flera order skiljer. Den når så långt bak som den äldsta kopian, och en arkiverad fil går inte att spela upp förbi en order.
- **Rättat under bygget:** gick en order inte att läsa skrev områdets process raden till serverns logg, med text och ibland spelarens nyckel. Nu bara felet.
- **Var:** `CommandRegistry.readable`, `Room.forget_orders`, `Area._forget_text`, `sparande.without_text`, `Store.oldest_start`, `handelser.prune`,
  `Server.prune_logs`. Att stryka texten ur en fil med åtta båtar tar 0,04 s. Sparfilens format är oförändrat (ett nytt fält, `sparade`, som får saknas).
- **Gamla arkiv på servern** rensas med `k114-admin rensa-arkiv --ja` (kaptenens beslut), en gång efter utläggningen: `docs/TODO.md`.

## 2026-12-23 – Rättelser efter granskningen av krisen, kamraterna, tiden och slutet

- **Facit** jämför bara med det plottet verkligen visade, med kvaliteten ("4,0 sjömil (osäker lösning)"), och "Fienden fann er aldrig" sägs bara när det gick bra.
- **Slutet går inte förlorat:** laddas sidan om eller bryts förbindelsen under de sista sekunderna ligger beskedet med facit kvar i menyn tills
  kaptenen läst det till sista bladet. Klienten går aldrig in igen av sig själv efter slutet, och servern ger då ingen ny båt.
- **En ny värld:** båtarna har samma id:n i varje värld, så nästa förlust gav varken besked eller regeln om platsen. Nu gäller varje slut sin
  värld. Regeln är också en per hav: ett slut i Clyde öppnar inte packisen.
- **Den som skriver en order när båten förloras** stänger inte längre bladen: tangenterna är låsta 1,5 s på varje blad (`LAS_S`), och blanksteget
  gäller bara om orderraden var tom.
- **Kamraterna:** ett löst uppdrag sägs först när båten rapporterat det. Tyst blir aldrig en båt med samma namn som en som är till sjöss, och epokens slutrapport räknar per båt.
- **Krisen:** nord3 och Clyde har egna ord den 25 och 27, Radio Moskva byter med världens tid i alla hav, och starpom talar om vändpunkten först när telegrammet är läst.
- **Tiden:** ingen ombeds om mer än havet kan gå, och frågan finns bara när ett ja höjer takten.
- **Smått:** skrovet visas lägst som 0 %, en sänkt båt har aldrig "Skador: inga", ett stängt hav har klockslaget i spelarens egen tid, båtnamn bryts
  inte vid bindestrecket, och en sida öppnad före E3 klarar läget `avtal` (servern skickar det i `skede`).
- **Tester:** ett eller flera per fel, i `tests/test_nybat.py`, `test_facit.py`, `test_kamrater.py`, `test_krisdagar.py`, `test_taktfragan.py` och klientens.

## 2026-12-23 – SF1: slutet, och en ny båt efter det

- **I spel:** förloras båten hörs de sista sekunderna: avdelningarna rapporterar och tystnar en efter en medan djupet ökar (Enter eller ett tryck
  hoppar över). Sedan beskedet för sig på en mörk skärm, och **vad som ledde dit ur facit**: vem som hörde båten, hur, när och på vilket avstånd, vad
  båten gjorde då, och bredvid vad besättningen trodde ("Plottet sa 4,0 sjömil, sant 1,5"). Alla slags slut har beskedet och facit, också de goda.
  Därefter slutrapporten som förut, med knapparna Ny båt (i världen) och Till menyn.
- **Rätt orsak:** en båt vars skrov brast av en sjunkbomb är nu "sänkt av sjunkbomber" i slutrapporten, inte bara "skrovet brast".
- **Utloggad när båten slutade:** beskedet och facit möter kaptenen i menyn när hen kommer tillbaka, en gång, i alla hav (förut bara i passen).
- **En ny båt** i samma hav börjar minst 30 nm från platsen där den förra slutade. Clyde och packisen är för små: de är stängda för kaptenen i två
  timmar (verklig tid), och menyn säger varför och till när. Är inget annat hav öppet eller ledigt får hen gå in ändå, så långt bort som möjligt.
- **Var:** `sim/facit.py` (anteckningarna och orden, sanning), `server/nybat.py` (reglerna, `slut.json`), `sim/entry.py` (`AVOID_NM`), `web/client/src/vyer/slutet.ts`.
- **Rättat på vägen:** områdets sparfil med KM1:s tredje räknare gick inte att läsa igen, så havet hade börjat om vid nästa omstart. Aldrig utlagt.
- **Kontroller:** fingeravtrycket är oförändrat. **Tester:** `tests/test_facit.py`, `tests/test_nybat.py`, `web/client/test/slutet.test.ts`, `e2e/slutet*.spec.ts`.

## 2026-12-23 – KM4: tiden i ett delat hav

- **I spel:** går havet långsammare än kaptenen valt säger en rad varför och för vem ("B-59 är jagad. Tiden går i 1×."), aldrig var båten är.
- **Be om fortare tid:** en knapp frågar de kaptener som håller takten. De svarar Ja eller Nej; ett ja är deras egen order. Ingen tvingas, den
  som är jagad frågas aldrig, och havet får en fråga högst var femte verkliga minut. Orden `be om tid`, `tid ja` och `tid nej` går också att skriva.
- **Var:** `sim/taktfragan.py` (`Room.tempo`, `s.takt` i sändningen), `web/client/src/vyer/takt.ts`. Protokollets nummer är oförändrat.
- **Tester:** `tests/test_taktfragan.py`, `web/client/test/takt.test.ts`.

## 2026-12-23 – KM1: nyheterna om kamraterna

- **I spel (alla fyra haven):** staben berättar om de andra spelarnas båtar: ett sänkt örlogsfartyg eller konvojfartyg, ett löst uppdrag, och en båt som
  staben inte längre hör av. Allt nytt samlas vid sambandstiden, högst ett telegram per tillfälle och tre per dygn. Bara båtens namn och havet.
- **Bara det staben kan veta:** en sänkning först när båten rapporterat den, en förlorad båt först när den varit tyst i fyra timmar. Förut sade
  staben genast att en sänkt båt "lämnat" havet.
- **Epokens slutrapport** säger vad varje båt bidrog med, i alla hav.
- **Var:** `sim/kamrater.py` (`ComradesMixin` i `WorldTheatre`), händelsen `kamrat` och `bragder` i `server/varldslaget.py`.
- **Tester:** `tests/test_kamrater.py`.

## 2026-12-23 – E3: krisen dag för dag

- **I spel (världens hav och passen):** krisen följer de verkliga dagarna 22–28 oktober. Varje dag har ett kort telegram från staben vid sambandstillfället och en
  nyhet på Radio Moskva när antennen är uppe. Beredskapen stiger mot den 27, den svarta lördagen, och den 28 är krisen löst.
- **Kriget kommer bara av spelarna.** Förut bröt det ut av kalendern den 28. Nu slutar världen i fred ett dygn efter överenskommelsen, om inte
  kaptenerna tippat den till krig före dess. Regeln för det är oförändrad. Ett hav som redan är i krig när versionen läggs ut förblir det.
- **Vändpunkten är gemensam:** kriget eller överenskommelsen når alla båtar i alla hav i samma stund, på långvåg, och starpom säger ett ord om det.
- **Var:** `sim/krisdagar.py` (dagarna, Radio Moskva), `sim/epok.py` (`AGREEMENT`, `end_at`), `WorldTheatre.crisis_day`, `stand_down`, `urgent`,
  `server/varldslaget.py`.
- **Att spela in:** `docs/TODO.md`. Radio Moskvas nya inslag läses tills vidare av webbläsarens ryska röst.
- **Tester:** `tests/test_krisdagar.py`.

## 2026-12-23 – Beredskap och stridslarm i två steg (SL1)

- **I spel:**
  - **Beredskap:** är en jagare eller patrullbåt på väg mot oss, en fientlig ubåt eller flyget nära, eller har kaptenen beordrat `anfall`, säger
    vakthavande skälet och minuterna lugnt: "Klart till strid." Inget larmljud. Har starpom befälet ringer telefonen.
  - **Stridslarm:** när de är högst fem minuter bort, när de har oss eller skjuter, och i skjutläge. Larmet säger varför.
  - **Samma steg** kommer igen först efter en halvtimmes lugn. Det som gällde redan när kaptenen tar över sägs på nytt.
  - **Inget larm** för civila, våra egna, målet för vår uppgift eller en jagare som i fred bara följer oss.
- **Var:** `sim/stations/alert.py`, `Knowledge.hunt_why`, `StarpomStation.ALARM_LEVELS`. Systemet: `docs/system/besattning.md`.
- **Mätt:** `kalibrering/stridslarm.py`, siffrorna i `kalibrering/README.md`, Beredskap och stridslarm. Beredskapen kommer med god marginal när den
  kommer, men före vart fjärde till femte bombanfall; i de korta scenarierna går 0,78 stridslarm/h (0,51 med haven, målet 0,7).
- **Tester:** `tests/test_stridslarm.py`.

## 2026-12-23 – M10.2 och M10.3: medbåtarna i haven

- **I spel:** är ni få kaptener i ett av världens hav skickar staben ut egna båtar dit, styrda av datorn: tre när du är ensam (en i Clyde), ingen när
  ni är fyra. Telegrammen säger "under stabens befäl", vilken ruta de har, när de lämnat havet och när de inte svarat vid två
  sambandstillfällen. Menyn visar dem för sig. En jakt på dem hörs på håll.
- **Spelarna går före:** en medbåt lämnar sin plats genast när en kapten behöver den, räknas inte mot de tolv, och får aldrig ett mål som en
  spelare har order om. Skjuter någon på dem gäller samma varningar och följder som för en spelares båt.
- **De drar inte fienden till dig:** en medbåts pejlade sändning kallar aldrig dit jaktgruppen eller flyget nära en spelare.
- **Servern:** `K114_MEDBATAR` (standard 3, 0 stänger av). Blir lasten för hög tar servern hem medbåtar stegvis, spelarna rörs aldrig.
- **Var:** `sim/medbatar.py`, `server/medbatar.py` (`Crew`, `Governor`), `campaign.StaffBoats`, `AreaDef.staff_most`, `net.Room.staff_in`.
- **Mätt:** `kalibrering/README.md`, Medbåtarna. Fingeravtrycket är oförändrat och sparfiler från 967438b6 går att läsa.
- **Kvar:** målet att märka dem 1–3 gånger i timmen nås i Karibien och nästan i Norska havet, men inte i Clyde och Barents (godtaget).
- **Tester:** `tests/test_medbatar.py`, `web/client/e2e/medbatar.spec.ts`.

## 2026-12-23 – Rådens ordning: rättelser efter granskningen

- **I spel:**
  - **Turbinen kommer genast** när jakten börjar strax efter ett råd som bara gällde djupet (helikoptern doppade, en boj pingade). Förut upp till nio minuter.
  - **Kursen mot uppgiften och plottets ben** vänder inte varandra: vägen står i tio minuter, och bryts ett ben säger navigatören det.
    Han ber inte heller om vägen igen medan benet eller fixen i råken pågår.
  - **Fixen som inte får vänta** tas innan navigatören föreslår nästa kurs. Tas den inte inom en minut uppe gäller radarn igen.
  - **Rapporten om ett fartyg** väntar inte på att målet slutat pinga, och tre minuter efter en jakt i stället för tio till trettio.
  - **Ett nej gäller:** samma råd om uppdraget, fixen eller rutinen kommer inte igen på en halvtimme. Det som räddar båten kommer som förut.
  - **Mindre:** djupråd också när de pingar medan en torped kan gå tyst akterut; radion föreslår inte att gå upp när tiden inte räcker; sonar ber inte om 4 knop
    strax efter att själv ha bett om högre fart.
- **Beslut, konvoj-mot:** vakthavandes sprint till 220 m genast står kvar, fast ja-boten klarar scenariot mer sällan (71 ⇒ 59 av 112). Med ett kort steg till
  sonars djup först blev det 62, men två båtar förlorades (0 utan), och turbinen skulle åter dröja.
- **Var:** `sim/advice.py` (`_goal`, `differs`, `masts_hold`, `SIGN_REPORT_S`, `DECLINED_S`), `Game.declined`, `suggest(about=…)`, `evasion.py` (`shake_run`),
  `FixMixin.fix_first`, `NavigationStation._task_watch`, `radio/sending.py` (`_too_late`).
- **Mätt:** `kalibrering/README.md`, Vägen upp, rättelserna. **Kvar:** `docs/TODO.md`.
- **Tester:** `tests/test_advice.py`, `tests/test_report.py`.

## 2026-12-23 – Besättningen minns varför vi gick ned

- **I spel:**
  - **Upp till masterna:** har radar, flyg eller jakt drivit ned oss, eller någon pingat nära, väntar fixen, titten och annat som kan vänta
    tills det varit tyst en stund. Väntan växer för varje gång och blir kort om båten har flyttat sig.
  - **Det nödvändiga går ändå** (rapporten ordern kräver, sambandstiden, fixen före grunt vatten) och säger risken: "Radarn var mycket stark
    för 20 minuter sedan: en kort titt."
  - **Fixen före grunt vatten tas klart** innan vi dyker för en fartygsradar. Flyg, en ping eller jakt avbryter den som förut.
  - **Inte till botten** när vi just gått upp för en fix, eller när staben väntar på fyrarna.
  - **Ur granskningen av 9.6:** båten ligger kvar uppe tills stabens svar kommit, duellens sökben väntar på plottets ben, ubåten vi ska rapportera
    är inget skäl att vänta på djupet, och sonar ber inte om 120 meter medan vakthavande smyger på 50 under Svansen.
- **De nya råden** (9.4–9.6 och passen) har nivå och kedjor som de andra.
- **Var:** `sim/advice.py` (`masts`, `MastRisk`), `Station.mast_risks`, `suggest(needed=…)`, `FixMixin.fix_must`/`fix_first`, `SonarRoom.mast_errand`.
- **Mätt** (ja-boten, 900 h, två omgångar frön): råd upp som blev ned inom 10 min 405 ⇒ 180. Siffrorna och det som inte blev bättre:
  `kalibrering/README.md`, Vägen upp.
- **Tester:** `tests/test_advice.py`.

## 2026-12-23 – Rådens ordning: besättningen står fast

- **I spel:** besättningens råd har fem nivåer: rädda båten, undkomma, uppdraget, veta mer, rutinen.
  - **Lägre råd väntar** medan fienden jagar oss, eller medan en nära radar eller ett flygplan stänger vägen upp till masterna, och
    kommer när faran är över. Varningar och rapporter kommer alltid. Får en sambandstid vänta säger radion det en gång, och varför.
  - **Ett samlat råd under jakt:** vakthavande väger ihop sonar och maskin ("djup 220, turbin och fart 13"). Förut sa sonar 120 meter och
    maskin 220 en stund senare.
  - **Rådet står fast i tio minuter** om inget viktigt händer. Kaptenens egen order gäller genast, och `förslag` går förbi spärren.
  - **Vänder de säger de varför:** "Vi avbryter fixen. Flygradar, nära … Föreslår djup 60."
- **Rättat på vägen:** ett förslag som släpptes i kön räknades som givet och kom inte igen på flera minuter; radions råd efter ett väntat
  hot försvann om det nekades; lyssningsgiren kunde lämna båten i 4 knop.
- **Var:** `sim/advice.py` (nivåerna och reglerna), `sim/stations/evasion.py` (`off.suggest.shake`), `Station.suggest(level=…, follows=…,
  deadline=…)`, `Station.concerns`, `later`, `Game.followed`. Äldre sparfiler läses som förut (`EPOCH` orörd).
- **Mätt** (`kalibrering/radbyten.py`, ja-boten, 10 scenarier, 4 frön): 3,5 ⇒ 1,3 vända råd per timme, och 44 av de 51 som är kvar säger
  varför. Karibien, 12 andra frön i 6 h: 3,0 ⇒ 1,1, ingen båt förlorad varken före eller efter. Förluster och uppdrag på 32 nya frön per
  kort scenario som förut eller bättre (krig-kort klarar 19 av 32, förut 5). Undantaget är konvoj-mot, se `kalibrering/README.md`.
- **Tester:** `tests/test_advice.py`.

## 2026-12-23 – 9.6: Norska havets uppdrag

- **I spel (världens Norska hav):** staben har tre nya uppdrag.
  - **Svansen:** en amerikansk atomubåt följer oss i vårt eget kölvatten. Vakthavande föreslår en gir och smygmotorn, lyssnar åt flera håll och
    säger till när vi är fria. I krig anfaller den om den har oss 40–50 minuter efter ordern, i fred och kris aldrig.
  - **Duellen:** en amerikansk atomubåt vaktar en ruta. Vakthavande föreslår sökben, radion rapporten, och staben svarar inom en minut.
    I krig får den angripas, men den skjuter bara om den hört oss skjuta.
  - **Övningsduellen:** två kaptener utan uppdrag får samma mötesplats. Den som först rapporterar den andra vinner. Inga vapen, aldrig i krig.
  - Ordern säger hur länge den gäller, och vakthavande säger själv till när tiden är ute.
- **Samma villkor ombord och hos staben:** `sim/duellen.is_quarry` läses av båda. För svansen går staben efter vakthavandes besked.
- **Rättat under bygget:** scenariots ubåt i krig fällde ja-boten i 5 av 16 spel (0 före 9.6), en gång innan ordern nått båten; ubåten låg kvar i timmar efter
  uppdraget och spärrade nästa; duellen lades ut 4–6 nm från den som just gått in; besättningen fortsatte söka efter att staben avslutat uppdraget.
- **Rättat efter granskningen:** staben drog tillbaka Svansen, duellen och "följ" innan sambandstillfället kommit; skuggaren jagade vidare en
  annan båt när dess egen var sänkt eller omplacerad; råd som kaptenen avböjt upprepades i full takt; rapporten om ubåten kvitterades som en
  begäran; skuggarens frist i krig var kortare än de 35 tysta minuter som krävs för att vara fri.
- **Var:** `sim/norska.py`, `sim/duellen.py`, `sim/stations/tail.py`, `sim/stations/duel.py`, upplägget `jakten`, `Task.rival`,
  `Knowledge.order_until`, botkaptenens `Svansen`, `Duell` och `Ovningsduell`.
- **Mätt:** `kalibrering/README.md`, Norska havets uppdrag. Fingeravtrycket är oförändrat och sparfiler från 8f4df58 går att läsa.
- **Tester:** `tests/test_norska_uppdrag.py`.

## 2026-12-23 – V4: rättelser efter granskningen av passen

- **Ett fullt pass tar aldrig en frånvarande kaptens båt.** Förut gick platsen till den femte båten när en av de fyra varit borta mer än ett dygn.
  Nu räknar lobbyn ut vägen åt den femte, som i ett fullt pass annars.
- **Fast i menyn:** dog passets process mellan avfärden och kvittensen sade Norska havet att båten var i passet, och passet att den var i Norska havet.
  Lobbyn litar nu på sin egen fil när överfarten redan står där (gäller alla hav).
- **Förlorad medan kaptenen var borta:** menyn säger att båten gick förlorad i passet medan starpom hade befälet, och "Fortsätt i …" försvinner.
  Förut var svaret "det finns inget sådant område". Var kaptenen ombord såg han slutet själv och får inget extra besked.
- **Ingen fix i passen.** Navigatören bad om periskopdjup efter knappt tre timmar, mot ordern att gå oupptäckt och starpoms 200 meter.
- **Ett ben och kursen tillbaka är en plan.** Plottets ben går i tio minuter, sedan säger navigatören "Tillbaka på vår väg", och nästa ben kommer
  tidigast 35 minuter efter det förra. Sonar bryter det inte för en kontakt som hamnat akterut. Förut 8–14 av varje per pass, ofta inom en minut.
- **Rakt över linjen:** ingen föreslår ett ben eller en gir inom tre sjömil från hydrofonlinjen. Ja-boten hördes oftast mitt i ett ben längs den.
- **Ryggen i Färö-Islandspassagen tas i ett steg:** navigatören läser kortet sex sjömil framåt, föreslår djupet över hela ryggen och djupet
  tillbaka när den är passerad. Förut fem steg upp och inget förslag ned.
- **Var:** `server/omrade.py` (`_arrive`, `_lost_away`, `Areas.boat_of`), `server/app.py` (`LostPlace`), `stations/passage.py` (`vetoes`, `on_leg`,
  `leg_gap`, `_ridge`), `plot.py`, `baffles.py`, `web/client/src/main.ts`.
- **Minnesgränsen på servern** höjs från 1 till 1,5 GB (`deploy/k114.service`, kaptenens beslut): värsta omstarten med passen är 917–937 MB.
  **Tjänstfilen läggs in för hand** (`deploy/installera.sh` som root) före utläggningen (`docs/SERVER.md`).
- **Kalibrering:** `kalibrering/README.md`, "De spelade passen"; `passet.py` har en bot till, `rusa` (28 knop på 100 m).
  **Tester:** `tests/test_passet.py`, `test_passen_pa_servern.py`, `web/client/test/varlden.test.ts`.

## 2026-12-23 – 9.5: stöten i isen (Barents uppdrag, tredje och fjärde granskningen)

- **Stöten i isen** (`IceMixin._keel_watch`, alla hav med is): navigatören ger aldrig själv en djuporder. Han föreslår djup 60 som larm, likadant i alla
  lägen, och det som pågick går vidare under kölarna. Kaptenens nej, eget djup och nödblåsning gäller. Förut dök han mot kaptenens djup, och upphävde en
  nödblåsning.
- **Isen uppifrån** skriver inte längre över ett djupare beordrat djup.
- **Ur en råk** föreslås djupet först och farten sedan, till nästa uppgift ("kurs mot posten, turbin, fart 8" i ytläge gav en stöt varje gång), efter
  rapporten och med `sök råk`. Efter en stöt grundare än 60 m föreslås inte längre "back 2" eller "fart 5".
- **Aldrig kvar under isen:** nere ur råken föreslås farten, och ett kursförslag från stillaliggande har alltid en fart (`_still_watch`). Tolv timmar med
  ja-boten i krig, frön 221, 223–225, 228 och 229: 348 minuter stilla i perioder över fem minuter ⇒ 0, och fler uppdrag hinns med.
- **`vak` går före sökandet:** en order om `vak` från ytan bryts inte längre av ett väntande `sök råk`.
- **Grunt djup under vägen:** farten saktar till 3 knop under 45 m.
- **"Vi hinner inte"** räknar med den beordrade farten om den är över 6 knop, och nämner farten som räcker.
- **Platsen i ordern** väljs en gång per sambandstillfälle (stympat och helt telegram lika). Staben söker hela ringen, och finns ingen plats blir det
  ett annat uppdrag i stället för en plats som ligger under båten.
- **Frasen** om den långa råken: för- eller akterskeppet.

## 2026-12-23 – 9.5: rättelser efter den andra granskningen (Barents uppdrag)

- **Råden:** ett nej medan båten ligger still får stå i tio minuter (frågan kom varannan). Når ordern båten i en råk som duger föreslås ytläge, eller
  rapporten om den redan är uppe. Kommer ordern på periskopdjup med osäkert bestick går fixen först. Räcker tiden inte sägs det en gång.
- **Djupet:** `sök råk` på periskopdjup säger att båten måste ned först, och på 19–44 m att det bara går i 3 knop; djup 60 föreslås.
- **Efter en stöt i isen** går navigatören ned under kölarna och sedan vidare, också på väg till en öppning (`vak`), där båten förut kunde
  ligga still i en halvtimme. Det gäller alla hav med is.
- **Vid kanten** räknas platsen med bestickets osäkerhet i allt ombord, som hos staben (`_near_lead`).
- **Platsen** väljs om när telegrammet når båten närmare än 3 eller längre bort än 7 nm (`ICE_TOLD_NM`).
- **"För smal"** heter det inte längre om en lång råk där för- eller akterskeppet har is över sig.
- **Tester:** ett per punkt i `tests/test_barents_uppdrag.py`; alla faller på koden före. Scenarierna oförändrade (fingeravtrycket).

## 2026-12-23 – 9.5: Barents uppdrag

- **I spel (världens Barents, i fred, kris och krig):** staben har ett nytt uppdrag under packisen. Telegrammet ger en plats där isflyget sett
  råkar, 4–6 sjömil bort. Navigatören föreslår **`sök råk`**: han tar båten dit under isen, letar med isekolodet i en spiral, föreslår att
  stoppa under en råk som räcker och sedan ytläge. Uppe föreslår radion en kort rapport, som säger hur isen är. Ordern gäller fyra timmar.
- **Samma villkor ombord och hos staben:** rapporten ska vara sänd från en råk inom 1,5 sjömil från platsen, uppe genom isen, och ha börjat
  sändas före klockslaget i ordern (`dispatch.at_ice_place`).
- **Det som avgjorde**, i tur och ordning: platsen läggs vid en råk som rymmer skrovet hur båten än ligger, räknad dit isen drivit; spiralen går
  rakt genom platsen och börjar om efter 45 min (den gick först runt råken); och isekolodets fel ger inte larm om att isen driver in när
  nyisen nätt och jämnt går att bryta (ett frö fick arton larm och missade uppdraget).
- **Granskningen** rättade också: ett nej till ytläge eller ett periskopdjup i råken ger inget förslag om att gå därifrån, sökandet slutar när fienden
  har oss, och rapporten föreslås bara när antennen är fri.
- **Var:** `sim/isuppdrag.py` och `sim/stations/navigation/ice_task.py` (nya), `SentReport.ice`, radions `_ice_report_advice`, botkaptenens
  `Raken`. `sök råk` står inte i handboken än: den ligger i klientens `ord.json`.
- **Mätt:** se `kalibrering/README.md`, Barents uppdrag. Scenarierna oförändrade (fingeravtrycket), sparfiler från 8f4df58 går att läsa
  (`sparprov.py`), världsoraklet i Barents (4 frön, 4 båtar, 4 h) utan larm.
- **Tester:** `tests/test_barents_uppdrag.py`.

## 2026-12-23 – De ryska rösterna borta, Radio Moskva kvar

- **I spel:** besättningen talar svenska, vilka röster webbläsaren än har. De ryska fraserna står kvar i loggen men läses inte upp:
  "Jest, kurs 090" hörs som "Kurs noll nio noll", och den korta kvittensen är "Uppfattat". Valet av talets språk är borta ur
  Inställningar, och `tal ryska` och `tal svenska` svarar att besättningen talar svenska. Skyltar, rubriker, telegram och ordlistan
  är oförändrade. Radio Moskva sänder på ryska, i menyn (inspelad) och i radiohytten (webbläsarens ryska röst, annars
  översättningen på svenska). Nytt för den som hade valt svenskt tal: också där hörs radiohyttens sändning nu på ryska.
- **Var:** `web/client/src/tal.ts` (`BESATTNINGEN`, `RADIO_MOSKVA`, `uttal`), `ryska.ts` (`utanRyska`), `installning.ts`, `sidor.ts`,
  `orderrad.ts`, `skarm.ts`, och klientens texter i `web/exportera.py`. `sim/`, `ui/` och protokollet är orörda.
- **Tester:** `test/tal.test.ts`, `ryska.test.ts`, `sidor.test.ts`, `skarm.test.ts`; `e2e/start.spec.ts`, `e2e/mobil.spec.ts`.
  Klienttesterna får 30 s var (`vitest.config.ts`): de tyngsta tar runt en sekund men slog i standardgränsen 5 s på en
  belastad dator (`overfart.test.ts`, `varldskarta.test.ts`, `instrumentorder.test.ts`).

## 2026-12-23 – Båten i ett pass på världskartan (hopslagningen av V3 och V4)

- **I spel:** en båt i Björnöpassagen eller Färö-Islandspassagen står på världskartan, både ombord och i menyn: egna båten och kamraterna i
  passets ring, och under halva vägen dit på den halvan av linjen. Havet på vardera sidan har raden "X går genom Björnöpassagen".
- **Stabens ord:** "GÅR GENOM BJÖRNÖPASSAGEN" om en båt i ett pass, och ordern in i passet har också VÅRA ANDRA BÅTAR.
- **Var:** `web/client/src/varldskarta.ts` (`passvag`, `vagen`), `menykarta.ts` (`i_pass`), `sim/world_map.py`, `varld.with_comrades`,
  `Areas.status` (`i_pass` bara när någon är i ett pass). Telefonen ritar samma blad.
- **Rättat:** i menyn på en telefon syntes bara kartans text, inte bilden: telefonens uppställning gällde bara ombord (`stil.css`).
- **Tester:** `tests/test_varldskartan.py`, `web/client/test/varldskarta.test.ts`, `e2e/varldskarta.spec.ts` (dator och telefon).

## 2026-12-23 – V4 b–e: de spelade passen, Björnöpassagen och Färö-Islandspassagen

- **I spel:** begär kaptenen resan till nästa hav går halva vägen i hytten, sedan väcker starpom: båten är vid passet. Kaptenen för den ungefär
  21 sjömil förbi hydrofoner, ett eller två bevakningsfartyg och ett flygplan, och resten går i hytten igen. Barents till Clyde går genom
  båda passen. Skickar staben båten vidare på egen hand tar starpom den igenom som förut, uträknat.
- **Besättningen:** starpom föreslår smygmotor, 200 meter och 5 knop. Navigatören säger när ett handelsfartyg går över linjen nära oss
  (luckan) och vilken fart som tar oss över under dess buller, aldrig mer än framdrivningen klarar, och ger tillbaka farten 2 sjömil förbi linjen.
- **Att bli hörd kostar en jakt, inte båten:** fartygen bryter efter tre fällningar och vilar fyra timmar (`GUARD_PATTERNS`, `GUARD_REST_S`).
- **Servern:** två listor (`all_areas`, `world_areas`), fyra platser i varje pass, in bara med en överfart. Fullt pass eller knappt minne: uträknat.
  Passet kastas när sista båten lämnat det. Haven börjar inte om.
- **Klienten:** "Fortsätt i Björnöpassagen" och "Fortsätt i Färö-Islandspassagen" i menyn.
- **Var:** `sim/passteatern.py`, `scenario/passen.py`, `area.BJORNO`, `area.GIUK`, `overfart.PASS_LEGS`, `stations/passage.py`, `server/omrade.py`, `app.py`.
- **Kalibrering:** `kalibrering/README.md`, "De spelade passen". **Tester:** `tests/test_passet.py`, `test_passen_pa_servern.py`, `test_overfart.py`.

## 2026-12-23 – V4 a: hydrofonlinjen kan ligga åt valfritt håll

- **I spel:** ingenting än. Det är grunden för de spelbara passen mellan haven (`docs/PLAN_EN_VARLD.md`, V4).
- **Linjen** (`harbor.HydrophoneLine`) kan ligga åt vilket håll som helst (`phone_line`), på eget djup (`depth_m`, 40 m som förut), och höra
  varje båt för sig (`per_boat`: ett larm per båt i samma lyssning, med båten i larmet). Hamnskydden i Sundet och Clyde har kvar ett larm per
  lyssning och samma dragningar.
- **Kalibrering:** fingeravtrycket är oförändrat. **Tester:** `tests/test_harbor.py`.

## 2026-12-23 – Mobilvyn: granskningens åtta fynd om trycken

- **Efter kontrollen:** ett drag som börjar brant vrider när fingret går i sidled, skälet döljer inte kurs, fart, djup och befäl, och en
  kamrat som sagts vara på väg och sänks försvinner från världskartan efter 30 min.
- **Periskopets knappar** klipps inte längre i liggande läge (`stil.css`; provet i `e2e/mobil.spec.ts`).
- **I spel (telefonen):** periskopet hoppar inte när en fråga krymper bilden mitt i ett drag, eller när masten kommer upp under fingret.
  Skälet på en nedtonad knapp ligger aldrig över Ja och Nej, och ett tryck på det tar bara bort det. Ett finger som låg kvar när vyn
  byttes glöms. Ett lodrätt svep från horisontremsan vrider inget. Korten i mässen och sonarns tid tar täta tryck. Ringer telefonen i
  tornet finns knappen Svara.
- **Var:** `mobil/drag.ts` (ytan låst vid dragets början, `isPrimary`, `lostpointercapture`), `utsikt.ts`, `sonar.ts`, `rummen.ts` (samma
  kort är samma knapp), `vyer/knappar.ts` (`skalplats`), `Klickorder.ge` (`samma`). Datorns vyer är oförändrade.
- **Tester:** ett per fel i `test/mobilvyer.test.ts`; draget och skälet också i `e2e/mobil.spec.ts`.

## 2026-12-23 – Världskartan: granskningens nio fynd

- **I spel:** en båt ur en värld sparad före kartan har läget och kamraterna som staben redan sagt. En kamrat som varit i vårt hav och
  gått tillbaka står på kartan igen. En kamrat i vår order som sänks ger ett telegram, inte två. `Tab` ur kartan går tillbaka till hytten
  när kaptenen är där och starpom har befälet, och till hytten när överfarten började med kartan öppen. Foten säger tangenterna.
- **Var:** `Game._recall_world`, `WorldTheatre._comrades_told`, `_missing_comrades`, `phase_told`; klientens `Spelskarm.stoppa` (tidtagaren
  som blev kvar), `starpomVaktar`.
- **Tester:** ett per fel i `tests/test_varldskartan.py`, `test/varldskarta.test.ts` och `test/overfart.test.ts`.

## 2026-12-23 – Mobilvyn MV3: alla datorns vyer på telefonen

- **I spel (telefonen):** Centralen är vägen till allt: periskopet, rodret, sonarn, kartbordet, ubåten, avdelningarna, telegrammen och i
  världen världskartan. **Avdelningarna:** en knapp per rum, och kaptenen går dit. **Mässen:** tryck på ett kort i handen för att lägga
  eller slå med det. **Ubåten:** djupprofilen eller systemen. **Världskartan** går att öppna också under en överfart.
- **Inget står längre som "finns inte i mobilvyn än".** Ordet `telegram` visar bara telegrammen under Läget.
- **Var:** `mobil/centralen.ts`, `rummen.ts`, `ubat.ts`, `varlden.ts`. Ingen ny order, `sim/` är orört, datorns vyer ser ut som förut.
- **Mätt:** ensamspelets väntan och Pythons minne i emulerad telefon (`web/README.md`, Storleken och starttiden).
- **Tester:** `test/mobilvyer.test.ts`, `e2e/mobil.spec.ts`. Provat i emulerad telefon, inte på en riktig (`docs/TODO.md`).

## 2026-12-23 – Mobilvyn MV2: utsikten och sonarn

- **I spel (telefonen):** en ny flik, Centralen, med stationerna. **Periskop och brygga:** dra i bilden så vrids periskopet eller blicken
  med fingret, nyp för hög och låg förstoring, tryck på horisontremsan för att vrida dit; knappar för periskop upp och ned, svep, foto,
  förut och periskopdjup. **Sonar:** vattenfallet med en bäring som dras eller trycks fram; under det står vem som hörs där och
  kontaktens fyra knappar. Liggande fyller bilden bredden tills besättningen frågar något.
- **Draget är kaptenens hand** på periskopet, som datorns pilar: högst fyra order i sekunden, ingen rad i loggen. Aktiv sonar går först
  efter Ge order, med en varning om vad den kostar. Tornet öppnar utsikten.
- **Var:** `mobil/centralen.ts`, `utsikt.ts` (ärver `Utsikt`), `sonar.ts` (ärver `Sonar`), `drag.ts`. Ingen ny order, `sim/` är orört, och
  datorns vyer ser ut som förut.
- **Tester:** `test/mobilvyer.test.ts`, `e2e/mobil.spec.ts`. Provat i emulerad telefon, inte på en riktig.

## 2026-12-23 – En värld V3: världskartan

- **I spel:** en karta över de fyra haven, vägarna mellan dem och passen, med datum, läge och våra andra båtar vid namn. Den öppnas med
  `världskartan` (också `världskarta`, `världen`), från skrivbordet i hytten, också under en överfart, och överst under VÄRLDEN i
  menyn. Under överfarten går den egna båten längs vägen.
- **Ombord är kartan så gammal som sambandet.** Ordern vid inträdet säger var våra andra båtar är, och ändringarna kommer i högst ett
  samlat telegram per sambandstillfälle. Kartan skriver när staben sade det. I menyn syns läget nu.
- **Aldrig på kartan:** fienden, beredskapen, jakter, lägen i havet, vems båten är, eller att en båt omplacerats.
- **Undantaget** från regeln om inga nya vyer (kaptenens ja 2026-12-22) står i `CLAUDE.md`. Verkstaden `ui/` har den inte.
- **Var:** `sim/world_map.py` (ny), `Knowledge.fleet`, `campaign.WorldTheatre` (`comrades`), `server/varldslaget.py` (`comrades`,
  `map_boats`), klientens `varldskarta.ts`, `vyer/varldskarta.ts` och `menykarta.ts`. `PROTOCOL` och sparfilernas version är oförändrade.
- **Mätt:** ~1 kB per båt med elva andra båtar ute, bara när kartan ändrats (förut inget). Menyns svar öppnar inget stängt hav.
- **Tester:** `tests/test_varldskartan.py`, `test/varldskarta.test.ts`, `e2e/varldskarta.spec.ts`, bilderna `varldskarta-*`.

## 2026-12-23 – 9.4: rättelser efter granskningen (Clydes uppdrag)

- **Fyrarna:** besättningen och staben räknar nu likadant. Fyrarna syns ofta redan där ordern kommer, och radion föreslog då rapporten
  direkt och sa att uppgiften var löst, fast staben ville ha den från platsen och till slut skrev missad. Nu gäller fixen och
  rapporten bara inom 4 sjömil från platsen, också ombord.
- **Inspelningen:** ett band på vilken Polarisbåt som helst löser uppdraget, också hos staben. Förut sa radion att uppgiften var löst när
  bandet var på en ingående båt, medan staben väntade på den utgående. En båt vi redan har på band ges inte som nytt mål.
- **Var:** `staff_tasks.near_lights_place`, radions `_lights_sent` och `_lights_report_advice`, `uppdrag._judge_own` och `_record_task`.
- **Mätt** (`clydes_uppdrag.py`, ja-boten, fred, 16 frön): som förut, inspelningen 16 av 16 och fyrarna 16 av 16.
- **Tester:** `tests/test_clydes_uppdrag.py`.

## 2026-12-23 – 9.4: Clydes uppdrag

- **I spel (världens Clyde, i fred, kris och krig, bara i mörker):** staben har två nya uppdrag.
  - **Inspelningen av Polarisbåten:** telegrammet säger var och när den går förbi på väg ut från Holy Loch, och uppdraget ges bara om
    båten hinner dit. Navigatören föreslår ett **väntläge** vid sidan av dess väg, säger när vi är framme och när den väntas, och
    föreslår smygmotorn och djup 50. Sonar spelar in 10 minuter när den går förbi. Radion tiger tills bandet är klart.
  - **Fyrarna:** gå till en plats där minst två fyrar syns, ta fix på dem och sänd en kort rapport. Rapporten säger vilka fyrar som lyser.
- **Handprovet 2026-12-20** (Polarisbåten hördes aldrig i 6 av 8 spel i hela Clyde) är löst i världen. Scenariot `clyde` är oförändrat.
- **Det som avgjorde bandet**, i tur och ordning: ingen lägesrapport före passagen (den pejlades, och jaktgrupperna kom: 10 av 16 i fred),
  djupet i väntläget (radarn hade drivit båten under skiktet), och fören mot Polarisbåtens väg i väntläget (med aktern dit låg den i döda
  sektorn före passagen).
- **Var:** `sim/uppdrag.py` (`_record_task`, `_lights_task`), `sim/stations/navigation/staff_tasks.py` (ny, del av navigatören),
  `TransitAI.way`, `SentReport.lights`, radions `_lights_report_advice`, botkaptenens `Inspelning` och `Fyrarna`.
  `kalibrering/varldsorakel.py` tar nu `hav=clyde`.
- **Mätt, uppdragen** (`kalibrering/clydes_uppdrag.py`, ja-boten): inspelningen 32 av 32 i fred, i kris och i krig; fyrarna 16 av 16 i fred
  och i kris, 15 av 16 i krig (en båt förlorad).
- **Mätt, takten** (`varld.py takt`, 12 h, 8 frön, i Actions): inom målet i alla sex fallen, p95 4,4–5,2 min. Ja-botens p95 steg från
  3,3 till 4,7 i fred och från 2,8 till 5,2 i kris, och den längsta luckan i krig från 9 till 19 min. Den passiva boten förlorade 3 av 8 i krig (förut 2).
- **Mätt, övrigt:** scenarierna oförändrade (fingeravtrycket, `kontroll.py`), sparfiler från 8f4df58 går att läsa (`sparprov.py`), världsoraklet
  i Clyde (6 frön, 4 båtar, 8 h) utan larm från uppdragen.
- **Tester:** `tests/test_clydes_uppdrag.py`.

## 2026-12-23 – 9.3: rättelser efter granskningen (Jagad)

- **Var jagarna är:** staben ger de två jagarnas lägen var för sig, den närmaste först. Förut gavs punkten mitt emellan dem, ofta 1–3
  sjömil från båten, och vakthavande kunde föreslå en kurs rakt mot en av dem. Nu går vägen undan från båda. Prov med 16 frön: minst 76°
  från den närmaste jagarens sanna bäring (förut 1° i frö 16, 5° i frö 10).
- **En sänkt jagare löser inte uppdraget** medan den andra jagar. Det är klart när ingen haft båten på 20 minuter.
- **Tyst betyder tyst:** radion väntar ingen lägesrapport och föreslår ingen sändning medan ordern är att skaka av jagarna, och staben
  klagar inte på att den saknas.
- **Tiden räknas från telegrammet.** Kom det ett tillfälle för sent blev uppdraget "undkom" fast jagarna hade båten.
- **Var:** `uppdrag._hunted_message`, `RadioMessage.also`, `freighter._way_out`, `campaign._judge_for`, radions `_report_due`.
- **Mätt** (`karibiens_uppdrag.py jagad`, ja-boten, 16 frön, före och efter): oförändrat, 9 av 16 i kris och 16 av 16 i krig.
- **Tester:** `tests/test_karibiens_uppdrag.py`.

## 2026-12-23 – 9.3: Karibiens uppdrag

- **I spel (världens Karibien):** staben har tre nya uppdrag.
  - **Fraktfartygen mot Kuba** (fred och kris, i dagsljus): gå nära ett sovjetiskt fartyg, fotografera det genom periskopet och
    rapportera. Vakthavande räknar kursen dit och föreslår periskopdjup, titten och fotot. Utkiken ser flaggan, och på en säker
    bild går namnet att läsa; det står i rapporten, och staben svarar.
  - **Linjen** (kris och krig): rapportera läget på en jagare vid karantän- eller blockadlinjen. En jagare som jagat oss får rapporteras
    efteråt också på en dålig lösning, om läget är känt på 2 sjömil.
  - **Jagad** (kris och krig, aldrig som första order): två jagare är på väg mot oss. Klart när ingen haft oss på 20 minuter.
- **Guantánamo och konvojen** gavs redan sedan 9.2. Telegrammet säger nu att ankarplatsen hör till basen, och en ny fotouppgift vill ha
  nya bilder: förut teg vakthavande om båten redan hade en bra bild.
- **Inget anfall i fred:** navigatören föreslog `anfall S-1` mot konvojer i världens fred, och radion höll då inne rapporten. Nu
  föreslås det inte i fred och kris, eller medan staben vill ha något annat.
- **Var:** `sim/uppdrag.py`, `sim/stations/freighter.py` (ny, del av vakthavande), `campaign.WorldTheatre`, `dispatch.reportable`, radions
  `_wanted_ship`, `headquarters.py`, botkaptenens `Frakt`, `Linjen` och `Undkom`.
- **Mätt, uppdragen** (`kalibrering/karibiens_uppdrag.py`, ja-boten, 8 frön): fraktfartyget 6 av 8, linjen 4 i kris och 2 i krig, jagad 4 i
  kris och 8 i krig. I första bygget klarade boten aldrig linjen (0 av 8 i kris, 0 av 4 i krig): den gick i marschfart rakt in i jagarna.
- **Mätt, takten** (`varld.py takt`, 12 h, 8 frön, i Actions): inom målet i fred, kris och krig med båda botarna. Ja-boten som i 9.2 (p95
  1,6–2,5 min). **Den passiva boten fick det glesare:** p95 6,0 ⇒ 10,3 min i fred och 8,6 i kris, längsta luckan 31 min, för den som
  har ett uppdrag och inget gör får ingen trafik mot sig. Scenarierna är oförändrade (fingeravtrycket, `kontroll.py`).
- **Tester:** `tests/test_karibiens_uppdrag.py` (varje uppdrag med två båtar).

## 2026-12-23 – Djupförslagen håller sig ovanför botten: starpom, vakthavande och trimmaren, och radion

- **Felet:** tre förslag hade fast djup, också på grunt vatten: starpoms `djup 150` efter kärnvapenrådet, vakthavandes `djup 40` i
  väntan på mörkret och trimmarens `djup 25` när sjön suger. Radions `djup 100` efter en sänd rapport rättades 2026-12-22
  (`_leave_advice`); den lösningen gäller, molnets egen (`_suggest_leave`) togs inte in.
- **I spel:** alla fyra går högst så djupt som navigatören går med på (`Station.dive_depth`), och tiger när vi redan är på väg minst
  lika djupt. Starpom säger "gå djupt" bara om 150 meter, annars "gå ned". Är det för grunt säger starpom och vakthavande inget, och
  trimmaren föreslår högsta farten utan kavitation och säger att den bara hjälper rodren något.
- **Trimmaren** föreslår aldrig en fart som kaviterar (förut `fart 7` på 17 m i sjö 6, där gränsen är 6,7 knop, och strax bad maskin om
  `fart 6`): räcker inte 6 knop blir rådet `djup 25`.
- **Radion** föreslår inte längre `djup 100` när kaptenen redan beordrat djupare, bara farten, och på för grunt vatten inte en fart vi redan gör.
  "Under skiktet" säger han inte där det inte finns något skikt (under isen).
- **Oförändrade med fast djup:** isens 60 m (under kölarna, grundare vore farligt; botten i Arktis och Barents ligger under 800 m),
  övningens steg (övningsområdet är över 450 m djupt) och de som bara tar oss uppåt.
- **Var:** `sim/stations/council.py`, `sim/war.py` (`AWAY`), `stations/daylight.py`, `stations/trim.py`, `radio/station.py`.
  Tester: `tests/test_djupforslag.py`, `tests/test_clyde_varld.py`.
- **Kalibrering:** fingeravtrycket är oförändrat i alla scenarier (2 frön, 30 min): inget av råden ändras
  där, inte heller av trimmarens fartgräns. Världens hav på servern är inte mätta.

## 2026-12-23 – 9.2: rättelser efter granskningen

- **Den första ordern** är aldrig ett anfall, också när båten går in strax före ett sambandstillfälle, och ingen styrka läggs ut
  medan starpom visar båten.
- **Bevakningen** är gjord först när rapporten sänts från posten. En lägesrapport på vägen dit räknas inte, och radion föreslår en ny
  när vi är framme. Förut sa radion att bevakningen var gjord medan staben väntade vidare.
- **Aldrig samma mål åt två** gäller också fartygen: följer en båt konvojens eskort får ingen annan konvojen.
- **Var:** `campaign.WorldTheatre._staff`, `uppdrag._taken`, radions `_post_watch` och `_post_reported`.
- **Tester:** `tests/test_uppdrag.py`.

## 2026-12-23 – 9.2: stabens uppdrag, den som kommer in, och takten

- **I spel (världen):** du får en order när du går in: spana, fotografera, följ en jagare eller bevaka en post vid en led. En ny
  kapten som får båten visad får den efteråt. När uppgiften är klar ger staben en ny vid nästa sambandstillfälle, högst ungefär en
  timmes gång bort. Två båtar får aldrig samma mål, och inget anfall beordras i fred och kris.
- **`begär uppdrag`** (eller `begär uppdrag spaning`, foto, anfall, bevakning): den som är ensam i havet får svar om en minut, om
  antennen är uppe. Är flera inne fördelar staben, och svaret är nej. Sändningen kan pejlas som varje rapport.
- **Takten:** hör du ingen och saknar uppdrag i 20 minuter kommer ett handelsfartyg förbi, under isen ubåten på väg till
  drivstationen.
- **Var:** `sim/uppdrag.py` (`TaskingMixin`), `campaign.WorldTheatre`, radion (`RequestTask`, `_staff_reply`, `_post_watch`),
  `PassageStation._shown_around`, `dispatch.SentReport.task`. Bara i hav med en epok. Ett telegram räknas inte längre som ett larm
  som avbryter rundturen och manöverprovet (`maneuver_trial`).
- **Mätt** (`varld.py takt`, 12 h, 8 frön, fred, kris och krig, i Actions): tiden mellan händelser i väggtid i tid 10 är inom målet i
  alla haven med båda botarna, median 0,2–1,1 min och p95 1,5–6,6 min. Före hade den passiva boten p95 22–25 min i Karibien i fred och kris och 16
  i Norska havet i fred. Clyde och Barents hade inga uppgifter, nu 25–43 på 8 spel med ja-boten. Hela tabellen:
  `kalibrering/README.md`. Scenarierna är oförändrade (fingeravtrycket, `kontroll.py`).
- **Snabbare prov:** `anslutningsprov.py` går utan pauser om inget annat sägs (`paus=0`): en halv speltimme på 3,5 min väggtid. V6 tog
  2 h 50 min för två speltimmar. `paus=60` när avbrotten provas.
- **Inte byggt:** uppdraget ur menyn (`docs/TODO.md`, beslut), och inget upplägg kräver två båtar än (`Setup.captains` finns, 9.6).
- **Farligare för den som inget gör:** i Norska havet i krig förlorade den passiva boten 13 av 32 båtar mot 6 före; ja-boten ingen.
  Barents är fortfarande tommast: en tredjedel av tiden utan både kontakt och uppdrag.
- **Bildjämförelsen:** menyns två referensbilder för Mac är förnyade. Det som skilde är havets text från V1 och V2, inte 9.2.
- **Tester:** `tests/test_uppdrag.py`, `test_varld_matning.py`, `test_anslutningsprov.py`.

## 2026-12-23 – Tryckspärren: knapparna under en kontakt, kortet och raden

- **I spel:** två snabba tryck på en kontakt gav en order (också Skjutläge) när det andra hamnade 45–60 bildpunkter från det första.
  Nu tar knapparna som just fällts ut inget tryck på en halv sekund, var på dem man än trycker, på telefon och dator.
- **Kortet** om att ett tryck inte räknades låg på telefonen över Ja, Nej och Ge order och bad kaptenen trycka igen. Nu täcker det
  aldrig frågan eller en orderknapp, och ber honom se efter vad som står där nu.
- **Telefonens kontaktrader** har fast höjd, med klassningen under namnet. I tid 10 sväljs inga tryck längre för att siffrorna radbryts;
  bara när en annan kontakt just tagit radens plats (1–2 av 92 tryck i proven).
- **Datorns utseende** är oförändrat, utom kortets text och att det flyttar sig undan orderknappar.
- **Var:** `web/client/src/tryck.ts`, `stil.css`, `mobil/kontakter.ts`. Tester: `test/tryck.test.ts`, `e2e/mobil.spec.ts`, `e2e/kontakter.spec.ts`.
- **Fixturen** `sjokort-konvoj.json` är gjord om på macOS: V2:s (b86a861) var gjord på Linux, och plottets lägen skilde i åttonde decimalen.

Hotraden (KAVITERAR) överst på telefonen har alltid sin plats: förut sköt den fliken 18 px när den kom, och ett avsett
tryck räknades inte.

## 2026-12-23 – En order som legat i en död förbindelse gäller inte

- **I spel:** en order skriven strax innan nätet försvann kunde verkställas när det kom tillbaka, också `eld`. Nu kastar servern den om
  den kommer för sent eller på en förbindelse som ersatts, och loggen säger vilken order som inte gavs. Ett långsamt nät förlorar inget.
- **Loggen** säger bara att en order är osäker om servern inte kvitterat den, inte längre alla från de sista 10 sekunderna.
- **En kapten borta:** servern ger ett livstecken var 10:e sekund, så en död förbindelse märks på 20 s i stället för 140.
- **Hänger ett hav** (dess process) säger servern inte längre att det lever, och en order som legat där över 10 s ges inte.
- **Efter ett avbrott** går ingen order förrän servern hälsat på den nya förbindelsen. Beskedet om en kastad order sägs en gång, också om
  sidan laddas om, och säger hur länge sedan det var.
- **Äldre sidor och botarna** påverkas inte; protokollet och sparfilerna är oförändrade.
- **Var:** `server/forbindelse.py` (ny), `server/app.py`, `server/omrade.py` (ramarna `q`, `s` och `p`), `web/client/src/anslutning.ts`, `spel.ts`,
  `skarm.ts`, `main.ts`. Tester: `tests/test_forbindelse.py`, `test/anslutning.test.ts`. `docs/SERVER.md` § 3.

## 2026-12-23 – KN2 och MV1 efter granskningen

- **Inga oavsiktliga order:** en knapp som just flyttat sig eller kommit fram under pekaren eller fingret tar inget tryck på en halv sekund,
  och ett dubbelklick ger aldrig två order. En knapp som stått still går direkt som förut. En enda spärr, dator och telefon.
- **Förbindelsen:** en order skriven när ledningen dött sägs inte längre ha gått fram. Order som kanske inte nådde båten står i loggen och
  skickas aldrig om av sig själva. En död förbindelse märks också medan en annan kapten är borta. Serverns del: raden ovan.
- **Telefonen:** Ja och Nej ryms alltid, också med tangentbordet uppe och liggande; ordlistans svenska ord ryms; Tab i orderfältet
  byter inte flik. Ett uppdrag vars sida varit fryst fortsätter där det stod.
- **Datorn:** ett dubbelklick på en kontakt tar inte längre fokus från orderraden.
- **Var:** `web/client/src/tryck.ts` (ny), `anslutning.ts`, `skarm.ts`, `orderrad.ts`, `mobil/fraga.ts`, `mobil/skarm.ts`, `vyer/knappar.ts`,
  `vyer/oversikt.ts`, `stil.css`, `web/worker.py`. Tester: `test/tryck.test.ts`, `test/anslutning.test.ts`, `e2e/kontakter.spec.ts`,
  `e2e/mobil.spec.ts`, `tests/test_webbworker.py`.

## 2026-12-23 – MV1: spelet på telefonen, första etappen

- **I spel:** på en telefon har spelet en egen vy med flikarna Läget, Styr, Karta, Kontakter och Hytten. Kurs, fart, djup, befäl och
  besättningens fråga med Ja och Nej syns alltid. En dragen visare ger ordern först med Ge order. Menyn och inträdet i världen
  går med tryck. Eld, salva, kärnladdning och nödblåsning skrivs. Vyerna som inte är byggda än säger det.
- **Släckt skärm eller bytt app:** starpom tar befälet, och när kaptenen kommer tillbaka är han ombord igen utan att göra något.
- **Rättat för alla:** klienten gav upp för gott när förbindelsen varit borta i en minut mitt i ett spel. Nu försöker den så länge
  det behövs. Den försöker också genast när skärmen tänds eller nätet kommer tillbaka.
- **Datorn:** utseendet är oförändrat. Varningen om att spelet är för dator är borta; ett litet fönster på datorn har datorns vy.
- **Var:** `web/client/src/mobil/` (ny), `telefon.ts`, `anslutning.ts`, `main.ts`, `meny.ts`, `sidor.ts`, `skarm.ts`, `stil.css`,
  `ord.json` (`mobil`, ur `web/exportera.py`). Tester: `test/mobil.test.ts`, `test/anslutning.test.ts`, `e2e/mobil.spec.ts` (fyra
  telefonprojekt), `bilder/mobil.spec.ts`. `docs/system/vyer.md`, Mobilvyn.

## 2026-12-23 – KN3: knappar i avdelningarna

- **I spel (webbklienten):** i rummet där kaptenen är står knappar för det han kan göra där. Torpedrummet: Ladda för varje tom tub,
  med den torped minören själv skulle välja, och Skenmål. Radiohytten: Sänd rapport, Avlyssna, Radio Moskva. Maskinrummet:
  Smygmotor eller Turbin, Länsa, Reparera. Kojerna: Mässen, Sov. De står i den tomma ytan under rummets rader, och inget trängs undan.
- **Ett klick är den skrivna ordern,** också när starpom har befälet. Kärnladdningen laddas aldrig med en knapp. Vid kortbordet står
  inga knappar: korten behöver ytan.
- **Var:** `web/client/src/vyer/rumsknappar.ts` (ny), `avdelningar.ts`, `knappar.ts`, `instrumentorder.ts` (`Klickorder.med`), `skarm.ts`,
  `vy.ts`, `stil.css`; `antenn_m` och `torr_t` i `ord.json` ur `web/exportera.py`; fixturen `omladdning.json`. Tester:
  `test/rumsknappar.test.ts`, `e2e/rumsknappar.spec.ts`. `docs/system/vyer.md`.

## 2026-12-23 – KN2: knappar på kontakterna

- **I spel (webbklienten):** ett klick på en kontakts rad i översikten fäller ut fyra knappar under den: Lösning, Periskop, Följ
  och Skjutläge. De är de skrivna orderna `S-3`, `periskop S-3`, `följ S-3` och `anfall S-3`. Skjutläge flyttar båten, inget skjuts.
  Samma rad igen eller ett klick någon annanstans fäller ihop. Högst en kontakt är utfälld, och raden följer sin kontakt.
- **Inget trängs undan:** listan rullar i sin egen ruta. I ett litet fönster ryms bara kontakten och dess knappar åt gången.
- **Skälen är försiktiga:** Skjutläge är nedtonad bara när klienten säkert vet att det inte går. Annars svarar navigatören.
- **Var:** `web/client/src/vyer/kontaktknappar.ts` (ny), `oversikt.ts`, `knappar.ts` (andra grupper än instrumentens), `stil.css`.
  Tester: `test/kontaktknappar.test.ts`, `e2e/kontakter.spec.ts`, bilden `konvoj-kort-*-kontakt`. `docs/system/vyer.md`.

## 2026-12-23 – En värld V1 och V2: rättelser efter granskningen

- **Hemkallelsen och ordern om ett annat område** följer med när havet flyttas till världens dag. De kommer genast vid inträdet, och
  båten har minst 12 timmar på sig. Den som går in när världen snart är slut kallas också hem genast.
- **Världens slut** når haven som är öppna också när kriget redan pågår. En båt på väg mellan två hav när världen byts är
  kvar, och kaptenen får inte två. Den som redan fått veta om en gammal värld får det inte igen.
- **Kärnladdningen** är aldrig självförsvar: ordern förbjuder den.
- **Flytten skjuts upp** också för den som sänkt en annan spelares båt eller ett civilt fartyg, eller brutit freden, och inte hunnit kallas hem.
- **Karibien:** i ett hav som börjar efter att Moskva vänt handelsfartygen finns inga sovjetiska leder.
- **Sonar:** en avlägsen pingare som blivit starkare sägs en gång, också när bäringarna spretar.
- **Menyn** lovar ingen båt i ett hav som spelar klart den förra världen, och säger inte att en båt i en värld som slutat ligger kvar.
  Fjärrskrivaren visar inte krisen innan den kommit.
- **Starpoms genomgång** säger att vi är hemkallade, eller skickade vidare, när ordern redan gällde. En vanlig genomresa får ordern vidare
  vid sambandstillfället som förut. Går en båt in i ett hav just när världen slutar får kaptenen veta det sedan.
- **Var:** `server/varldslaget.py`, `server/omrade.py`, `campaign.WorldTheatre.standing_orders`, `inpassering.HOME_S`,
  `sim/epok.py`, `sonar_room.py`, `meny.ts`, `menytext.ts`. `sparprov.py` prövar nu okvitterade överfarter i en värld som börjar om.

## 2026-12-23 – En värld V2: ett datum i alla haven

- **I spel:** ett hav där ingen varit på åtta timmar, och som ligger minst ett halvt dygn efter världen, flyttas till världens dag
  när det öppnas. Båten är kvar med namn, skrov, skador, torpeder och patrulltid; plotten, loggboken och uppgiften börjar om, och
  starpom säger: "Staben har flyttat oss medan ni var borta. Det är den 27 oktober." Den som är borta en kvart eller en
  kväll märker ingenting. En skarp torped i vattnet, eller en hemkallelse på väg, skjuter upp flytten.
- **Takten:** det hav som ligger främst går högst 10× när en annan kapten är med i världen. Platsraden säger varför. Den som är ensam, och de
  som ligger efter, har 60× som förut.
- **Överfarten** räknas inte i dygn längre: båten kommer fram på världens dag. Starpom säger vägen och passet, och frågan om djupt
  eller fort säger att djupt hörs mindre.
- **Namnen:** 48 båtnamn, tolv per hav. Två båtar i världen heter aldrig likadant, och en båt behåller sitt namn på vägen.
- **Datumen:** almanackan i hytten skriver "2 november" i stället för "33 oktober". Menyns stridsberedskap och fjärrskrivare
  följer världens läge och datum när servern svarar.
- **Sonar:** en avlägsen pingare i kanten av en riktning som redan sagts efter inträdet sägs inte en gång till.
- **Var:** `Area._behind` och `_rebuild` (`server/omrade.py`), `WorldState.pace` och `names_away` (`server/varldslaget.py`),
  `Epoch.begin(state=…)` och `open` (`sim/epok.py`), `WorldTheatre.already`, `inpassering.rebuilt`, `World.used_s`,
  `ownship.home_names`. `docs/SERVER.md` (Den gemensamma världen), `docs/system/scenarier.md`. Tester: `tests/test_varldsdatum.py`.
- **Vid en omstart** läses ett hav i taget in. Siffrorna: `docs/SERVER.md` och `kalibrering/README.md`.
- **Vid utläggningen** börjar världarna om en gång (`sim.state.EPOCH` 2). Scenariernas fingeravtryck är oförändrat.

## 2026-12-23 – En värld V1: ett läge i alla haven

- **I spel:** de fyra haven har samma läge. Världen börjar den 21 oktober 1962 i fred (kl 19.00 UTC, lokal tid i varje hav),
  krisen kommer den 22 och kriget den 28. Skjuter kaptenerna skarpt kan det gå fortare, i vilka hav de än är: två kaptener eller
  tre händelser inom ett dygn, aldrig ett enda skott, och högst ett steg per dygn. Självförsvar räknas inte längre.
- **Skott i ett annat hav** kommer som ett telegram utan båtens namn, högst var tredje timme. Slutrapporten säger vilka som
  utlöste krisen och kriget, och i vilket hav ("K-114 i Norska havet").
- **Kärnladdningen** avslutar bara skyttens patrull, inte världen. **Världens slut** är en vecka efter krigsutbrottet, för alla
  haven: ett dygn före kallar staben hem alla båtar. Kaptener i ett öppet hav får spela klart i högst en timme. Den vars båt låg i ett stängt hav får veta varför den är
  borta, vart han än går. Att alla båtar i ett hav slutat avslutar inte världen.
- **Menyn** säger världens läge och datum, om slutet är nära och hur den förra världen slutade.
- **Var:** `server/varldslaget.py` (ny: läget, filen, första gången, återskapandet), `server/omrade.py` (ramen `v`, ordern
  `varlden`, områdesfil 9), `sim/epok.py` (världstiden, `tips`, ledda epoker), `campaign.WorldTheatre.world_state`,
  `Readiness.hear`, `kalibrering/spela_upp.py`, `sparprov.py`. `docs/SERVER.md` (Den gemensamma världen).
- **Vid utläggningen:** haven från förut kopieras till `fore-varlden/` och börjar om i den nya världen; båtar på väg mellan hav
  följer med. Scenariernas fingeravtryck är oförändrat.

## 2026-12-23 – Rättelser efter hopslagningen av ytläget, knapparna och råden

- **Förslag att gå ned** ges inte när vi redan är på väg djupare: efter `under skiktet` sade vakthavande "djup 60" för radarn, och ett
  ja stannade båten i skiktet. Gäller radarn, flyget, bryggan och periskopet (`Station.down_depth`). Förslag som tar oss djupare än
  ordern kommer som förut.
- **Äldre sparfiler:** båtar i hav sparade före ytlägets regler får nu veta att jagaren följer dem, så att besättningen inte tjatar om
  dykning (sparformat 6, `state._v5_to_v6`). Prövat mot sparfiler gjorda med det utlagda 2ce4b13.
- **Botten:** en fart som navigatören nekar lättar inte och avbryter inte nedläggningen. Ett bottenförslag som står eller väntar dras
  tillbaka när jakten börjar, utom vid ett vrak. Jagade går vi inte upp genom skiktet för ett grund framåt om djupet räcker där vi är.
  Navigatören föreslår en gir (`_hunted_turn`, under all jakt när grundet kräver 50 m eller grundare), och tiger kaptenen stoppar
  han båten före grundet med ett larm (`_shoal_guard`). Har kaptenen girat gäller de vanliga varningarna.
  Med fart och djup på samma rad säger navigatören inte ett djup som kaptenen redan bytt ut (`stations/navigation/bottom.py`).
- **Botkaptenen** (inte inkopplad än) lämnar ytläget själv: genast när de har oss eller ett hot är nära, annars efter 5 minuter. Han
  ligger kvar vid vatten, eld eller rök i båten, utan reaktor, och för sambandet när ingen är nära (`Botkapten._fran_ytan`).
- **Tester:** `test_ytlage.py`, `test_state.py`, `test_botkapten.py`, `test_tre_fel.py`.

## 2026-12-22 – Order med ett klick: mätarna och åtta knappar

- **I spel (webbklienten):** gyrot, djupmätaren, fartmätaren och telegrafen tar order med ett klick, i översikten och i den stora
  instrumentvyn. En streckad visare visar ordern innan klicket. Under mätarna, och på instrumentens rubrikrad i översikten,
  står åtta knappar: Periskopdjup, Under skiktet, Smygmotor/Turbin, Ligg still, Periskop, Fix, Läget och Sänd rapport. En
  knapp som inte går att använda är nedtonad och säger varför.
- **Ett klick är en skriven order:** den står i loggen, besättningen svarar och frågar, och orderraden behåller sin text. Ett
  dubbelklick är en order. Inget klick ger order efter slutet eller när kaptenen inte är i centralen. Eld, kärnladdning och
  nödblåsning har inga knappar. Tangenterna och de skrivna orderna är som förut.
- **Ny order:** `under skiktet`. Sonar väljer djupet under språngskiktet och över botten, och svarar när inget skikt finns eller
  botten är för grund.
- **Den stora instrumentvyn är omlagd:** de fyra mätarna som tar order överst, knapparna under, de sju andra mätarna nederst. I ett litet
  fönster viker knapparna för avläsningarna.
- **Var:** `web/client/src/vyer/instrumentorder.ts` och `knappar.ts` (nya), `central.ts`, `instrumentband.ts`, `oversikt.ts`,
  `skarm.ts`, `stil.css`; gränserna i `ord.json` ur `web/exportera.py`; `BelowLayer` i `sim/stations/sonar_room.py`. Högsta farten med skador är `StatusSnapshot.max_speed`. Tester:
  `tests/test_below_layer.py`, `test/instrumentorder.test.ts`, `e2e/instrument.spec.ts`. `docs/system/vyer.md` (Orderna med ett klick).

## 2026-12-22 – Aldrig slut i ytläge

- **I spel:** ingen patrull slutar längre för att båten ligger uppe, varken nära eller långt från fienden, i uppdragen eller i
  världen. Förut räckte en minut sedd av en jagare, också av en 40 sjömil bort som bara hade en pejling.
- **I krig, eller med skarpa regler,** skjuter jagaren som ser oss med sina kanoner från 4,5 sjömil. De första 90 sekunderna
  missar allt, sedan kommer nedslagen närmare. Bryggan säger att den styr mot oss, att den skjuter och hur långt bort nedslagen är,
  och föreslår att vi dyker. En träff skadar skrovet och en avdelning. Den som ligger kvar nära kan förlora båten.
- **I fred och kris** kommer jagaren fram, följer oss på 0,4 sjömil och signalerar med lampan, utan att skjuta eller fälla.
  Dyker vi jagas vi som förut. Går vi upp på övningsladdningarna lugnas läget som förut (B1), men nu när jagaren är framme, en
  gång per uppstigning, och patrullen går vidare.
- **På grund eller för skadad för att dyka:** patrullen går vidare tills tiden är ute eller kaptenen avslutar.
- **Var:** `World._forced` och `can_force` borta; `enemy.DestroyerAI._against_surfaced`, `_shoot`, `weapons.fire_guns`,
  `damage.shell_hit`, `epok.Epoch.went_up`, `stations/bridge.py` (`bridge.closing`, `bridge.shells`, `bridge.lamp`),
  `Knowledge.shelled_t` (torpedrummet frågar inte om skarpt skott när vi beskjuts). Utfallet `forced` går fortfarande att läsa ur
  äldre sparfiler. Tester: `tests/test_ytlage.py`.
- **Rättat efter granskningen:** jagaren som följer oss håller undan när vi girar (förut kunde den köra in i oss: 2 av 8 frön,
  nu minst 0,38 sjömil i 56 prov). Inskjutningen börjar om när båten dykt och kommit upp igen, och för varje ny båt. En jagare
  som brutit jakten bryr sig åter om en båt som går upp i dess åsyn. Träffar sägs som träffar också i fart, lampan gäller bara
  båten den riktas mot, och medan jagaren följer oss utan att skjuta föreslår ingen dykning, sprint eller skenmål för dess skull
  (`Knowledge.followed`).
- **Mätt:** `kalibrering/README.md` (Aldrig slut i ytläge).

## 2026-12-22 – Två fel i besättningens råd: "lämna platsen" och farten efter botten

- **I spel:** radion föreslår inte längre `djup 100` där kortet visar 50 meter. Den går så djupt botten och skrovet tillåter ("så djupt
  vi kan här: djup 45"), och kommer vi inte under periskopdjup föreslår den bara farten, aldrig så att propellern kaviterar.
- **En fart efter `botten`** tar båten till ett säkert djup i stället för rakt i grunden: där vi är, men 30 meter över den botten
  navigatören känner till. Han säger det: "Vi avbryter vägen ned till botten och går på 90 meter" eller "Vi lättar från botten,
  upp till 90 meter". Kaptenens eget djup går före. Ett djup som navigatören nekar avbryter inte nedläggningen.
- **Kortet och ekolodet, aldrig sanningen:** är kortet fel är rådet fel, som förut.
- **Var:** `RadioStation._leave_advice`, `BottomMixin._lift` och `_depth_off_bottom` (`stations/navigation/bottom.py`). Tester:
  `tests/test_tre_fel.py`. Hittat av botkaptenen (Clyde, frö 8 och 13).
- **Kalibrering:** fingeravtrycket är oförändrat: scenarierna når inte de lägena på 30 minuter.

## 2026-12-22 – Botkaptenen flyr torpeden också från en grund botten

- **I spel:** ingenting än, botkaptenen är inte inkopplad (M10.2).
- **Felet:** låg han på botten grundare än cirka 55 meter fanns inget eget djup att ge. Då sade han nej till undanmanövern och låg
  kvar utan skenmål, kurs eller fart. Nu går han på besättningens order, och navigatören tar båten till ett säkert djup.
- **Var:** `Botkapten._fran_botten`; `test_a_torpedo_alarm_on_a_shallow_bottom_makes_him_run` (50 m botten, en Mk 37).

## 2026-12-22 – Navigatören föreslår inte botten när fienden redan har oss

- **I spel:** "Föreslår att vi lägger oss på botten" kommer bara medan hotet är hållet men inte har kontakt. Är vi jagade kommer det
  inte, utom vid ett vrak på kortet. Kaptenens egen `botten` fungerar som förut.
- **Varför:** båten saktar från 12 knop till en knop, rakt under jagaren, och lättar igen när bomberna faller. Karibien, 24 h, 31 nya
  frön, samma läge spelat med ja och med nej: av 30 förslag förlorades båten inom 4 h 9 gånger med ja och 0 med nej.
- **Var:** `BottomMixin._settle_proposal`; `tests/test_tre_fel.py`. Siffrorna i `kalibrering/README.md` (Botten under jakt).
- **Kalibrering:** jagad med ja-boten: undan 6 ⇒ 8 av 8. De andra scenarierna som baslinjen.

## 2026-12-22 – 9.1: scenariernas upplägg i världen

- **I spel:** ingen skillnad än. Världen kan nu lägga ut ett scenarios styrkor runt en båt, i sin egen tid och sitt eget väder,
  men ingen gör det av sig självt förrän staben ger uppdragen (9.2–9.6). Prova med lägesbyggaren: `-a "upplägg konvoj B1"`.
- **Nio upplägg:** konvojen, styrkan, karantänjagaren, jagade och ankarplatsen (Karibien; de två första också i Norska havet),
  Polarisbåten (Clyde), packisens ubåt (Barents), duellens ubåt (Norska havet och Barents) och svansen (Norska havet). Scenarierna
  och världen delar byggarna.
- **Bara när världen passar:** konvojen och duellen kräver krig, svansen en båt i minst 5 knop, och Polarisbåten går bara ut om
  natten räcker tills den passerat båten. Ryms styrkorna inte läggs inget ut.
- **Resten av världen är orörd,** och ingen styrka hamnar nära en annan spelares båt. Staben ger uppgiften bara till den båt den
  lades ut för. Därefter gäller världens regler: konvojen går ut ur området, jagarna går hem efter tre timmar, sänkt är sänkt.
- **Två avsteg från scenarierna:** jagarna i jagade kommer från 9–14 nm med en grov pejling, inte 2–3 nm bort mitt i jakten, och
  ankarplatsens fartyg ligger på öppet vatten med en patrullbåt, utan nät och hydrofoner.
- **Var:** `sim/scenario/varldsupplagg.py` (ny), byggarna i `sim/scenario/` (utbrutna, samma dragningar), `Theatre._track` och
  `_sail`, `Task.setup` och `boat`, `WorldTheatre.guests`, `_reserved` och `world_rules`, `kalibrering/lage.py`. Tester:
  `tests/test_varldsupplagg.py`, `tests/test_lage.py`.
- **Rättat efter granskningen:** bara en Polarisbåt är på väg i taget (kalenderns avgång blir uppläggets). En annan båt inom räckhåll
  får veta av staben att konvojen finns: "EN ANNAN BÅT HAR UPPGIFTEN." Avståndskraven gäller varje fartyg, också eskorten och
  patrullbåten. Svansen går aldrig djupare än 280 m. Testet av hemgången prövar den nu i varje spel.
- **Mätt:** siffrorna i `kalibrering/README.md` (Uppläggen i världen).

## 2026-12-22 – D1: flyget fäller sonarbojar medan det söker

- **I spel (världen):** ubåtsjaktflyget lägger ut ett mönster av bojar när fienden söker, inte bara när det redan har ett läge.
  "Tungt plask i bäring 127, som släppt från hög höjd", och vid det tredje: "Flyget lägger ut sonobojar i ett mönster: de söker
  en ubåt här." Bojarna kring ett läge hörs annorlunda: "Lätt plask i bäring 127, släppt lågt. De tror sig ha en ubåt här."
  Det larmar alltid när plasket hörs, också mitt i ett sökfält.
- **När:** en ring kring en pejling eller sänkning yngre än 3 h (en gång per tecken), annars en linje när beredskapen är uppe.
  Inget i lugn, och inget medan en jagare har ett läge på en ubåt.
- **Bojarna lyssnar** passivt. En boj som hör båten tre gånger i rad ger flygplanet och jagarna ett läge med 1 nm osäkerhet. Det är
  ovanligt: de är till för att höras, inte för att fånga.
- **Var:** `sim/buoys.py` (`BuoySearch`), två rader i `sim/campaign.py`, `sonar.buoy.field` och `sonar.buoy.ring` i `stations/sonar_room.py`.
  Tester: `tests/test_buoys.py`. `docs/system/scenarier.md` (Bojfältet).
- **Kalibrering:** fälten försvagades två gånger på vägen. Slutversionen: verktygsboten i Karibien förlorar 7 av 32 båtar före
  och 8 efter; de andra botarna och Norska havet är oförändrade inom bruset. Dötiden sjönk knappt: andelen i luckor över 30 min
  gick från 29 till 25 % för verktygsboten i Karibien och stod annars stilla. Siffrorna i `kalibrering/README.md`. Scenarierna är
  oförändrade (`kontroll.py` som baslinjen).

## 2026-12-22 – D1: barometern faller före väderomslaget

- **I spel (världen):** "Barometern faller, 1,8 millimeter på 2 timmar. Sjön blir grövre, och periskopdjupet blir svårt i natt."
  Vakthavande säger det ett par timmar före grövre sjö, och föreslår periskopdjup för att sända lägesrapporten eller ta en
  fix innan. Bara när staben väntar en rapport som kan sändas nu eller besticket är gammalt och osäkert, och aldrig när
  fienden är nära.
- **På djupet säger barometern inget:** han läser av den med en mast uppe, eller får trycket ur väderrapporten på långvåg.
  Den som ligger djupt utan flytkabel får alltså ingen varning.
- **Ur vädrets egen modell:** trycket följer sjögången de närmaste fyra timmarna. Vädret självt är oförändrat.
- **Var:** `sim/weather.py` (`ahead`, `pressure_mm`), `sim/stations/barometer.py`, `RadioStation.report_ahead`,
  `Station.on_world_patrol`. Tester: `tests/test_barometer.py`. `docs/system/hav.md` (Barometern).
- **Kalibrering:** ~1,4 varningar per dygn, median 2 h före omslaget. Scenarierna är oförändrade (fingeravtrycket).
  Mätt tillsammans med bojfältet.

## 2026-12-22 – R1–R6: rumsljuden

- **I spel:** varje avdelning låter. I torpedrummet rasslar kättingen, bakluckan slår igen, skottet dånar och trådtrumman snurrar. I
  maskinrummet följer turbinen farten. I radiohytten hörs morsen, sändaren och kortvågen, i kojerna sorlet och korten som blandas, i
  tornet sjön, vinden och kondensen. Genom skotten är resten av båten dämpad, och sjunkbomberna hörs inifrån.
- **I centralen** är ljudet oförändrat. Larmen hörs överallt, och rummets ljud tränger aldrig undan dem. Volymen är bakgrundens.
- **Var:** `web/client/src/ljud/rum.ts` och `rumsmix.json` (nya), `ljudbord.ts`, `mixer.ts` (taket, `grupp`), `volym.ts`;
  `sim/stations/mess.py` (`_mess_cues`: sorlet och given, `dealt_t`). Tester: `rumsljud.test.ts`, `tests/test_avdelningarna.py`.
- **Mätt** (`ljudmat.py --rum`, `ljudspel.py rum=`; ingen har lyssnat): rummen ligger −5,2 till +5,6 dB mot centralen i samma läge, det
  långa larmet 10,7 dB över det högsta rummet och det korta 4,9. Fingeravtrycket är oförändrat.

## 2026-12-22 – R1–R6 efter granskningen: tolv fel

- **I spel:** sjunkbomber skakar båten bara när de är nära (inom ~550 m, lika i alla farter; förut kunde de på 2 nm skaka mer än de på 0,5). Tavlan i
  radiohytten glömmer inget när båten går ned, och en båt som går in senare i ett världshav börjar på orderns dag. Vakthavande
  kallar inte för det kaptenen själv skrev ("Menade ni …?", `avsluta`, en stations fråga om hans order), och kallelsen
  försvinner när förslaget är besvarat. Kriget är en nyhet i mässen bara när det kom, telegrampunkten släcks när båten går ned i
  sambandstillfället, och länspumpens rad säger varför den står och om vattnet stiger. `hytt` ur ett annat rum går till
  avdelning 2 och tar inte befälet från starpom. ↓ förbi den senaste ordern ger tillbaka det man skrev. I tornet syns starpoms
  samtal och ERT BESLUT, och Enter svarar. Går kaptenen iväg under rundturen följer han med till nästa steg; en panel
  han själv öppnar på vägen står kvar, och slutar rundturen medan han är i ett annat rum är det rummets vy som visas.
- **Protokollet är 6** (`sim/remote.py` `PROTOCOL`, `spel.ts` `PROTOKOLL`): rummen är nya klasser på tråden. En flik från före
  utläggningen får beskedet att ladda om. Den nya sidan godtar också 5, tills servern har bytt.
- **Var:** `sonar_room.py` (`SHAKE_RL`, `bangs`), `radio/station.py` (`air_t`, `_antenna_up`), `radio/cabin.py`, `stations/rooms.py`
  (`OWN_WORDS`, `_asked_back`, `_call_stands`), `Station._ask(type)`, `mess_talk.py`, `engine_room.py`, `skarm.ts`,
  `orderrad.ts`, `utsikt.ts`. Ett test per fel. Fingeravtrycket är oförändrat.

## 2026-12-22 – R6: mässens repliker

- **I spel:** medan kaptenen sitter i mässen sägs det ibland något runt bordet, utan namn: efter ett lyckat anfall, när en jakt är
  över, när ett telegram eller kriget har kommit, och när det är länge sedan vi var uppe. Högst var femte minut i verklig tid, och
  aldrig mer än loggboken säger.
- **Var:** `sim/stations/mess_talk.py`, ny rapport `mess.talk` med ryska fraser, rutin i talet. Tester:
  `tests/test_massens_repliker.py`. Fingeravtrycket är oförändrat: ingen bot går till mässen.

## 2026-12-22 – R5: kommandotornet och luckan

- **I spel:** överst i utsikten står hur det är i tornet: mörkret och kondensen på djupet, sjön mot tornet och ljuset ur periskopet
  på periskopdjup, vattnet som rinner av när vi bryter ytan, och luckan, ljuset, regnet och dimman i ytläge. Vakthavandes
  kallelse till centralen syns också där.
- **Var:** `sim/stations/tower.py` ur djupet, ljuset och vädret; klientens `utsikt.ts`. Tester: `tests/test_tornet.py`,
  `utsikt.test.ts`. Fingeravtrycket är oförändrat.

## 2026-12-22 – R4: radiohytten

- **I spel:** vid sambandstillfället kommer femsiffergrupperna en i taget och slås sedan upp i kodboken. När vi sänder räknas
  grupperna, och efter 10 s ser alla på klockan. På antenndjup går Radio Moskva i högtalaren, och på tavlan står det vi vet
  om krisen, så gammalt som det vi senast hörde.
- **Var:** `sim/stations/radio/cabin.py` ur radions station och kunskapen. Vad staben har till oss syns aldrig i förväg. Tester:
  `tests/test_radiohytten.py`. Fingeravtrycket är oförändrat.
- **Inte inkopplat:** tre av Moskvas sändningar är ordagrant menyns och har en inspelad röst i `ui/radio`; i radiohytten hörs bara kortvågen.

## 2026-12-22 – R3: maskinrummet

- **I spel:** farten och tystnaden märks tydligast här: turbinen från tomgång till att durken skakar, smygmotorns sus, pumparna
  bakom skottet, hettan. Slitaget syns innan det går sönder: heta lager, packboxar som gråter, propellern som smattrar.
- **Skadorna** syns i rummet där de sitter: läckan och hur tätningen går, vattnet, branden, länspumpen, reparationen. Slagen hörs
  genom skotten i resten av båten, utom när de lagar tyst. Ingen reaktorpanel, inga siffror.
- **Var:** `sim/stations/engine_room.py`, kallad av maskin och skadekontrollen. Tester: `tests/test_maskinrummet.py`.
  Fingeravtrycket är oförändrat.

## 2026-12-22 – R2: torpedrummet

- **I spel:** i torpedrummet står tuberna med sina torpeder och det som är kvar i ställen. Omladdningen går steg för steg:
  bakluckan och kättingen, torpeden in i röret, kablarna och gyrot, kontrollen, och bakluckan igen. I tystnad är kättingen
  lindad i trasor och allt tar längre tid. Skottet känns: stöten, tryckluften, vattnet som rinner ur röret. Trumman snurrar
  medan tråden håller och stannar när den går av.
- **Var:** `sim/stations/torpedo_room/compartment.py` ur stationens egna tuber; mallarna registreras med `rooms.register`.
  Tester: `tests/test_torpedrummet.py`. Fingeravtrycket är oförändrat.

## 2026-12-22 – R1: båten som karta

- **I spel:** kaptenen befinner sig någonstans i båten. Överst i alla vyer står båten med fem avdelningar och tornet, var han
  är och var något händer (laddning, läcka, telegram). Med tom orderrad går han med pilarna, med ett klick eller med `gå
  radiohytten`, `gå 4`; Esc till centralen. Rummen är text: vad som finns där och vad man märker och hör, utan siffror.
- **Tiden** går i 10× i avdelningarna när det är lugnt, och vakthavande kallar vid larm, förslag och telegram.
- **Ändrat:** hyttens vy är avdelningarnas (`hytt` kvar som alias), och bilderna av hytten och mässen är borta; kortbordet är
  kvar. Tab går bara mellan panelerna, utsikten är tornet. Orderradens historik är ↑ ↓ bara när raden har text. Tystnad i
  båten stoppar kortspelet.
- **Var:** `sim/rooms.py`, `sim/stations/rooms.py`, `Station.room_items`, `Game.rooms()` (vyn `rooms` i `GameView`); klientens
  `batremsa.ts`, `avdelningar.ts`, `skarm.ts` (`platsbyte`, `pil`). Tester: `tests/test_avdelningarna.py`, `batremsa.test.ts`.
- **Äldre världar** läses utan migrering, och klienten tål en server utan rummen.
- **Kalibrering:** ingen; fingeravtrycket är oförändrat.

## 2026-12-22 – M10.1: botkaptenen, medbåtarnas kapten

- **I spel:** ingenting än. Botkaptenen är byggd, prövad och mätt men inte inkopplad i haven, servern eller menyn (M10.2).
- **Vad han är:** en kapten som spelar som en spelare, genom `GameView` och de vanliga orderna, aldrig genom sanningen. Han följer
  stabens order, svarar på besättningens förslag, väjer för jagare innan de har kontakt, skjuter sällan och bara på stabens
  order, och aldrig kärnladdningen. Han är försiktig eller rak ur fröet, tänker var femte sekund och sparas med havet.
- **Var:** `sim/botkapten/`, `tests/test_botkapten.py`, boten `botkapten` i `kalibrering/varld.py`. Beskrivningen i
  `docs/system/scenarier.md` (Botkaptenen).
- **Kalibrering:** 24 h i de fyra haven, 72 båtdygn på den slutliga koden: ingen båt förlorad, ingen på grund, ingen sänkning. 24
  av dem är på frön ingen rättelse gjorts mot. Tidigare omgångar hade förluster och grundstötningar, var och en med sin rättelse
  (`kalibrering/README.md`). Få uppgifter utförda: 5 av 209. Spelet och de gamla botarna är oförändrade (samma fingeravtryck).
- **Hittat på vägen, rättat samma dag** (se avsnitten ovan): radions "lämna platsen" föreslog 100 m också där kortet visar 50, navigatören
  föreslog botten medan de har oss, och `fart` efter `botten` lät djupordern stå.

## 2026-12-22 – L3: ljuden som saknades, och skilda volymer

- **I spel:** helikopterns sänksonar hörs: två korta, ljusa pulser som glider nedåt, skilda från jagarens långa ton. Den glesas som de
  andra pingarna. Förut var den tyst fast sonar rapporterade den.
- **Omladdningen och slammer hörs i centralen**, dämpade av skotten: kättingen när torpeden går in, bakluckan när den stängs, och lösa
  föremål som far i durken när båten lutar brant. En kollision får smällen genom skrovet. Svagare i hytten, och omladdningen svagare
  på smygmotorn och under jakt.
- **Tre volymer** i inställningarna: larm, hydrofon och bakgrund, med ett kort prov när man ändrar. 100 % är blandningen som förut.
  Larmen går inte under 50 %; bara `ljud av` tystar dem. Under spelet: `ljud larm 50`, `ljud hydrofon 50`, `ljud bakgrund av`.
- **Skadekontrollens ljud** är omvägda mot varandra: reparationens slag och filningen 6 dB starkare, pumparna 4, dropparna 4 svagare.
- **Bara ljudet** är ändrat: loggen, rapporterna och `sim/` är desamma. Verkstaden får sänksonaren och skadekontrollens nya styrkor.
- **Var:** `web/client/src/ljud/volym.ts` och `egna.ts` (nya), `mixer.ts` (en nod per grupp), `ljudbord.ts`, `pingar.ts`, `sidor.ts`,
  `ui/audio.py` (`synth_dip_ping`), `ui/ambience.py` och `mal.ts` (styrkorna). Tester: `test/ljudslag.test.ts` (inget slag tyst av
  misstag), `test/volym.test.ts`, `test/pingar.test.ts`, `tests/test_webbljud.py`.
- **Mätt** (`ljudspel.py`, `ljudmat.py --ombord`; ingen har lyssnat): sänksonaren 4,3 gånger i timmen i Karibien i tid 1 och 11,6 i
  tid 10, fortfarande högst 5 pingar i minuten utan någon nära; slammer 1,2 och 4,2. Filerna är 2,47 MB.

## 2026-12-22 – L2: ljudens kvalitet

- **I spel:** explosionerna, kärnladdningen, avfyringen, reaktorn och turbinen har fått ett mellanregister, så att de ska höras
  också i en bärbar dators högtalare.
- **Samma ljud kommer inte två gånger i rad:** ping, detonation och is finns i fyra varianter, plask, brytningsljud och avfyring i tre.
- **Det som hörs svagt låter dovare och med mer eko**, inte bara lägre. Det följer signalöverskottet, som är det enda klienten vet,
  och gäller också propellrarna i bakgrunden. En ren ton (ping, undervattenstelefon) behåller sin ton.
- **Propellrarna går fortare när målet gör det:** takten följer plottets skattade fart när lösningen är god eller säker, annars som
  förut. Farten är den som redan står i översiktens kontakttabell; inget nytt skickas från servern.
- **Knak, droppar, reparationens slag och sorlet** kommer med oregelbundna mellanrum i stället för på samma ställe var 6:e sekund.
- **Bara ljudet** är ändrat: loggen, rapporterna och `sim/` är desamma. Verkstaden får mellanregistret, inte resten.
- **Var:** `web/client/src/ljud/klang.ts` (ny), `mixer.ts` (varianter, händelser, eko, `skarva`), `mal.ts` (`propellertakt`,
  `plottetsFarter`), `web/ljud.py` (`VARIANTER`, `HANDELSER`, `beds`), `ui/ambience.py` (`_with_mid`), `ui/audio.py`. Tester:
  `test/ljudkvalitet.test.ts`, `tests/test_webbljud.py`.
- **Mätt** (`kalibrering/ljudmat.py`; ingen har lyssnat): genom en högtalare utan bas låter explosionen 3,7 dB starkare,
  kärnladdningen 5,2, reaktorn 5,2, turbinen 3,5, avfyringen 1,9 och smällen i avdelningen 12,7, medan den totala nivån är
  0,4–2,0 dB lägre. A-vägt, närmare hur örat hör, är de flesta av dem däremot 3–6 dB starkare också i hörlurar. Slingornas skarvar
  är inte större än slingans egna knyckar, och filerna är 2,46 MB (förut 2,79).

## 2026-12-22 – L1 rättat efter granskningen: jakten hörs hela vägen, och bara det som hörts räknas

- **I spel:** en jagare som jagar oss hörs tätt så länge jakten pågår. Förut gällde det bara den första minuten, och sedan
  gallrades hans pingar på 65–74 dB som en patrulljagares. Tätheten slutar när sonar säger att takten minskat, eller när vi inte
  längre är jagade.
- **Ett ljud som aldrig hördes tystar inte nästa.** Det första ljudet av varje slag var tyst, för att det inte var hämtat, och
  räknades ändå: undervattenstelefonen kunde dröja en minut. Nu räknas ljudet först när det spelats, och hydrofonens och de egna
  ljuden hämtas så fort ljudet är på, som larmen.
- **Bara ljudet i webbklienten** är ändrat.
- **Var:** `web/client/src/ljud/pingar.ts` (`Pinggles.jakt`, `prova`, `spelad`), `transienter.ts` (`prova`, `spelat`), `ljudbord.ts`
  (`FORLADDA`, `hort`). Tester: `test/pingar.test.ts`, `test/larm.test.ts`.
- **Mätt** (`mat_ljud.mjs`, som nu räknar hela jakten som nära; ja-boten, frön 1–4 i 8 h, Clyde 1–2): jägarnas pingar på 65–74 dB i
  tid 1, före L1 ⇒ L1 ⇒ nu: Karibien 179 ⇒ 55 ⇒ 176 av 183, Norska havet 253 ⇒ 89 ⇒ 250 av 256, Clyde 48 ⇒ 21 ⇒ 48 av 48.
  Utan någon nära är det fortfarande högst 5 pingar i minuten.

## 2026-12-22 – L1: hur ofta ljuden hörs

- **I spel:** när ingen är nära hörs några pingar i minuten i stället för tiotals, och en rapport låter dig höra tre pingar
  från den den gäller. En jagare nära eller i snabb takt hörs tätt som förut, och går alltid före.
- **Det långa stridslarmet** betyder nu fara: torped, laddningar nära, en nära eller snabb pingare, kärnladdning. En avlägsen ping
  eller ett avlägset plask ger en kort, låg ton. Medan samma fara pågår blir larmet kort, aldrig tyst; en ny fara ljuder alltid långt.
- **Isen** knakar ungefär en gång i minuten i tid 10, inte elva. Avlägsna signalladdningar, undervattenstelefonen, bojarna och de korta
  larmen om samma sak upprepas glesare.
- **Rättat på köpet:** det första larmet kunde vara tyst, för att ljudet hämtades först när det behövdes, och ett larm kunde
  falla bort när sex ljud redan hördes.
- **Bara ljudet i webbklienten** är ändrat. Loggen, vattenfallet, rösten, `sim/` och verkstaden är desamma.
- **Var:** `web/client/src/ljud/` (`pingar.ts`, nya `larm.ts` och `transienter.ts`, `ljudbord.ts`). Tester:
  `test/pingar.test.ts`, `test/larm.test.ts`.
- **Mätt** (`kalibrering/ljudspel.py` och `web/client/mat_ljud.mjs`, ja-boten, 40 h per hav, tid 10): pingar utan någon nära
  2,7–5,0 ⇒ 1,2–1,9 i minuten och högst 5 (förut 55); över hela patrullen 4,5–6,6 ⇒ 2,8–3,8; det långa larmet 13–18 ⇒ 5–9 i
  timmen; isen 10,7 ⇒ 1,2 i minuten. Ingen har lyssnat.

## 2026-12-22 – B1: patrullrapporten

- **I spel:** slutrapporten börjar med tre till fem meningar av starpom: när och var patrullen började, kontakterna, de
  viktigaste händelserna (zampolitens fråga och vad vi gjorde, skotten, den längsta jakten, rapporterna) med datum, och slutet.
- **Var:** `sim/patrol_report.py` (kunskap, `tests/test_import_boundaries.py` vaktar), `sim/logbook.py` (`times`, `choice`),
  `Game._story`, `ui/widgets.py`, klientens `remsor.ts`. Berättelsen sparas inte. Tester: `tests/test_patrol_report.py`.
- **Tid i befäl** räknas nu från inträdet för en båt som går in i ett hav som redan pågår, inte från havets början. En
  sparfil från före B1 får starten ur `World.boarded_t` vid inläsningen (`Game._after_load`).
- **Rättat efter granskningen:** `ytläge` och `djup 0` efter zampolitens fråga räknas som att vi gick upp, inte bara
  nödblåsningen (förut stod det "vi höll ut").

## 2026-12-22 – B1: Archipov-ögonblicket

- **I spel:** har jagarna hållit båten nere i två timmar med övningsladdningar, och har Moskva inte hörts på sex, tar
  zampoliten själv upp frågan om kärnladdningen, högst en gång per patrull. Starpom svarar: "De fäller övningsladdningar.
  Det är ingen attack." Ingen av dem föreslår en order. Kaptenen går upp, håller ut, skjuter eller kallar rådet, där starpom
  säger nej. Kärnladdningen kräver tre nycklar och upprepad order som förut.
- **Följderna i epoken:** den som går upp på signalerna lugnar havet (beredskapen ned till golvet, händelserna före räknas
  inte, staben telegraferar till de andra); patrullen är slut som förut. Ett skarpt skott inom en timme efter en signal höjer beredskapen
  och väger som två händelser, men tippar aldrig ensamt (7.8:s regel).
- **Kunskapen** har fått jakterna (`Knowledge.hunts`): från första till senaste tecknet, med fällningarna.
- **Var:** `sim/war.py` (`held_down`, gränserna), `sim/stations/council.py`, `sim/knowledge.py` (`Hunt`), `sim/epok.py`
  (`went_up`, `Incident.weight`), `sim/campaign.py` (`calmed`), radions `moscow_t`. Tester: `tests/test_archipov.py`.
- **Kalibrering:** fingeravtrycket är oförändrat; ögonblicket kom i 4 av 30 långa jakter
  när gränserna valdes och i 3 av 39 på nya frön, `kontroll.py` som baslinjen (`kalibrering/README.md`).
- **Beslutat av kaptenen:** kärnladdningen är förbjuden i alla världens hav också i krisen, och ett ensamt skott tippar aldrig.
- **Sparfilernas** version är oförändrad (`sparprov.py --fran 6f078d5`: felkod 0).

## 2026-12-22 – K1 rättat efter granskningen: linjen på kortet, och skytten när området stängt

- **I spel:** en kaptens nya båt i Karibien har karantänlinjen på kortet där den ligger när han går in. Förut låg märket kvar
  på linjens gamla plats, 24 nm fel efter flytten den 29, tills stabens telegram togs emot.
- **Den som skjuter mot en annan spelares båt** och lämnar sin medan torpeden går kallas hem när den träffar, också om området
  stängt emellan. Förut glömdes han då.
- **Var:** `sim/sea.py` (`Sea.wake`), `sim/campaign.py` (`WorldTheatre.marks`), `server/handelser.py` (`Watch.shooters`),
  `server/omrade.py` (`skyttar` i sparfilen, får saknas: ingen ny version). Tester: `tests/test_epoken.py`.
- **Kalibrering:** ingen. Scenarierna är oförändrade.

## 2026-12-22 – Den som sänker en annan spelares båt slipper inte undan genom att lämna sin

- **Felet:** staben kallar hem skytten 45 s efter träffen (`goals.OwnBoatSunk`). Den som i krig, eller i ett hav från före 7.8,
  lämnade båten före det slapp hemkallelsen och väntan på en ny båt. I fred fångades han redan för skottet (`peace_shots`).
- **Nu** kallas ägaren hem när båten lämnas eller platsen går till en annan, också om området stängt emellan, och en gång. Lämnar han
  båten medan torpeden går kallas han hem när den träffar.
- **Var:** `server/handelser.py` (`Watch.left`, `Watch._why`, `Watch._sank_own`). Tester: `tests/test_epoken.py`. Spelet är oförändrat.

## 2026-12-22 – K1: havens startdatum

- **I spel:** en ny epok börjar på havets egen dag: Clyde den 20 oktober i fred, Barents den 24, Karibien den 26 och Norska
  havet den 27 i kris. Förut började alla den 20 i fred. Kriget kommer den 28 kl 06.30 och epoken slutar en vecka
  senare, som förut.
- **Ett hav som börjar i kris** har beredskapen uppe från första sekunden, och i Karibien ligger karantänlinjen där med jagarna på
  plats och på kortet. Ordern säger vad som hänt; inga gamla telegram kommer. Där räcker det att kaptenerna tippar läget en
  gång för att få krig.
- **Menyn** säger vilken dag och i vilket läge havet börjar, också när det börjar om. Efter ett slut går havet till sin egen dag.
- **Genomgången ombord** berättar bara det som hänt: linjens jagare från den 25 och skotten den 27 från den 28.
- **Överfarten** till ett hav med tidigare datum: båten får havets dag, order och patrull från inträdet, och dygnen till sjöss
  fortsätter räknas framåt.
- **Pågående hav** behåller sin dag (`Epoch.start`); hav från före 7.8 har ingen epok och spelar klart. Inga versioner höjda.
- **Var:** `sim/area.py` (`AreaDef.epoch_start`: här ändras dagen), `sim/epok.py` (`begin`, `open`), `sim/campaign.py` (`already`,
  `line_mark`), `sim/scenario/varld.py`, `sim/crisis_story.py`, `server/omrade.py` (`nasta`), klientens meny.
  Tester: `tests/test_epoken.py`, `tests/test_overfart.py`.
- **Kalibrering:** `snabbvarld.py --epok` spelar havet som servern öppnar det. Inget hav är tomt eller hårdare att överleva;
  siffrorna i `kalibrering/README.md`. Scenarierna är oförändrade.

## 2026-12-22 – 7.8 rättat efter granskningen: kärnladdningen, skytten som loggar ut och krigets ordning

- **Kärnladdningen** avslutar epoken som en kärnladdning också när den sänker ett neutralt fartyg: skytten kallas hem, och
  de andras slutrapport säger vem. Förut stod det att varje båt sänkt ett neutralt fartyg.
- **Den som skjuter skarpt i fred**, loggar ut så att området stänger och sedan lämnar båten för ett annat hav (eller förlorar
  platsen) kallas hem och får vänta, som den som är inne. Förut slapp han undan.
- **En ensam person med två nycklar** räknas som en kapten också när området stängt emellan: lobbyn minns vilka nycklar som
  gått in från samma nät. Omstartad lobby glömmer det.
- **Ett krig som tippas** mitt på dagen får sina händelser i kalenderns ordning och med dess avstånd. Förut gick huvudstyrkan
  före blockadlinjen.
- **En jagare som håller B-36 nere** när kriget börjar fäller skarpt mot spelarna när den släppt den, inte signalladdningar.
- **Var:** `sim/world.py`, `sim/weapons.py`, `sim/epok.py` (`_schedule`, `broke_peace`), `sim/campaign.py` (`new_phase`),
  `server/handelser.py` (`Watch.left`), `server/omrade.py`, `server/granser.py` (`Guard.same`). Tester: `tests/test_epoken.py`.
- **Kalibrering:** ingen. Ändringarna gäller bara hav med epok.

## 2026-12-22 – 7.8: epoken, kris som kan tippa

- **I spel:** varje hav på servern börjar i fred den 20 oktober 1962. Karantänen kommer den 22 och kriget den 28, eller
  tidigare om kaptenerna skjuter skarpt. Staben telegraferar, beredskapen stiger och fienden får nya order. Den som går in
  senare får en order efter läget då. En vecka efter krigsutbrottet, eller när någon avfyrar en kärnladdning, är epoken slut
  för alla, och havet börjar om i fred.
- **Mot sabotage:** ett enda skott eller en sänkning tippar aldrig läget; det krävs två kaptener eller tre händelser. Den som
  skjuter skarpt i fred utan att vara angripen kallas hem och får vänta på en ny båt, också om han lämnar båten direkt.
  Slutrapporten och händelseloggen säger vilka som tippade det.
- **Omstarten:** ett slutat hav börjar om när den siste kaptenen gått, senast 15 min efter slutet. De som är kvar skickas till
  menyn. Menyn visar klockslaget, läget (fred, kris, krig) och på en rad hur den förra epoken slutade.
- **Var:** `sim/epok.py` (ny), `sim/campaign.py`, `sim/goals.py` (`PeaceShot`), `sim/scenario/varld.py`, `sim/sea.py`,
  `server/omrade.py` (sparfilens version 8), `server/handelser.py`, klientens meny och slutrapport.
  `docs/system/scenarier.md`, Epoken. Tester: `tests/test_epoken.py`.
- **Kalibrering:** ingen. Uppdragen och världarna utan epok är oförändrade; epokens siffror är valda, inte mätta.

## 2026-12-22 – S1 rättat efter granskningen: sänkta båtar, loggens början och besök som pågår

- **En båt som lever igen** efter en omstart från en kopia räknas inte längre som sänkt vid varje utloggning.
- **Hur långt bak loggen når** (`fran`) gäller det visade havets egen logg, och står vid varje hav när alla visas. Förut kunde
  lobbyns äldre logg få fem dygns spel att se ut som nittio.
- **`--dygn N`** räknar också den som är inne nu men gick in före gränsen. Ett besök som avbröts (processen dog) räknas inte dit.
- **Orden:** `peace_broken`, `nuclear` och `epok` står på svenska i utskriften.
- **Världsoraklet** larmar en gång per period av låg fart, också när båten vilat i den; vilan räknas fortfarande inte.
- **Var:** `server/statistik.py`, `kalibrering/orakel.py` (`slow_rest`), `kalibrering/varldsorakel.py`. Tester:
  `tests/test_statistik.py`, `tests/test_varldsorakel.py`. Spelet är oförändrat.

## 2026-12-22 – S1: statistik ur händelseloggen, och världsoraklets bot svarar

- **`k114-admin statistik [område] [--dygn N] [--json]`** säger hur världen används: antal spelare, hur länge de spelar (median,
  p90), var och när de slutar (sänkt, avbruten, utloggad …, med tiden i patrullen, och särskilt de som inte kommit tillbaka),
  dötiden per hav, sänkningar, förluster, omplaceringar och spärrar. Bara antal och tider: inga adresser, namn eller hashar.
- **Loggen** fick det som saknades: raden `ut` har tiden i patrullen, utfallet och besökets dötid, en ny rad `slut` säger hur
  en patrull slutade också när kaptenen var borta, och `ut` skrivs även när servern stängs med kaptener inne. Äldre rader går
  att räkna, men har ingen dötid. Dötiden har samma definition som mätningarna: koden flyttade till `server/dotid.py`.
- **Världsoraklet** (fyndet i U1 stämde): botarna fick aldrig rapporterna, så ja-boten svarade aldrig ja. Nu svarar den
  363–480 gånger per lopp (4 båtar, 12 h, frön 1–4): inga förlorade båtar (förut 4), inget tjat (förut 21 larm), och inget larm
  i regel 1–6. Kvar är `upprepar` 20: flera avlägsna pingare på en gång. Oraklet räknade också tiden i vila som låg fart.
- **Var:** `server/statistik.py`, `server/dotid.py`, `server/handelser.py` (`Stay`, `Watch`), `Area`, `server/admin.py`,
  `kalibrering/varldsorakel.py`. `docs/SERVER.md` § 3, `kalibrering/README.md`. Tester: `tests/test_statistik.py`,
  `tests/test_varldsorakel.py`. Spelet är oförändrat.

## 2026-12-22 – U2 rättat efter granskningen: provet stör ingen frånvarande och känner igen den nya sidan

- **Frånvarande kaptener:** provets bot valde helst ett hav utan kaptener inne, och det är just där en frånvarandes båt kan ligga
  kvar i ett hav som står stilla. Havet hade då börjat gå i tid 10 med hans båt under starpom, vid varje utläggning. Nu går
  boten aldrig in i ett sådant hav (`vilar` i `/k114/omraden`). Finns inget annat hoppar den över med en varning.
- **Sidan:** den förra sidan godtogs som den nya. Nu står commiten i första raden av `app.js` och `worker.js`, och provet väntar
  upp till 180 s på rätt version.
- **Medan servern väntar på rummen** (`--vantar`) är ett nytt hav eller ett nytt protokoll en varning, inte ett fel. Hälsan
  säger protokollet (`proto`), så att boten inte tar en båt den inte kan föra.
- **Faller provet mitt i** avbryter boten sin patrull om den är ansluten, så att platsen blir ledig.
- **Var:** `kalibrering/utlaggningsprov.py`, `Area.summary`, `Areas.status`, `Server.health`, `web/client/bygg.mjs`, `pages.yml`.
  Tester: `tests/test_utlaggningsprov.py`, `tests/test_bygg.py`. Spelet är oförändrat.

## 2026-12-22 – U2: provet efter utläggningen, och menyns rubrik

- **Efter varje utläggning** provar `pages.yml` det som just lades ut: att klienten laddar på Pages, att servern svarar och
  sparar, och att en bot kan gå in i världen, ge en order, logga ut, få tillbaka sin båt och avbryta patrullen. Faller något
  blir körningen röd och säger vad. Ingen ssh, och de andra spelarna märker inget.
- **Hälsan säger om servern sparar:** `tillstand` (datamappen finns och går att skriva i) och `las` (låset i den hålls). Tjänsten gick
  i över ett dygn med en gammal tjänstefil och sparade inget, utan att något sade det. Provet säger då att tjänstens fil
  behöver installeras om för hand.
- **Områdenas läge** (`/k114/omraden`) säger om ett hav har en ledig plats (`ledig`): boten tar aldrig en frånvarande kaptens.
- **Menyn:** rubriken är "VÄRLDEN · välj hav". Den förra var längre än listan och klipptes. En lång rubrik bryts nu i stället,
  till exempel båtens namn under "ER BÅT".
- **Var:** `kalibrering/utlaggningsprov.py`, `.github/workflows/pages.yml` (jobbet `prov`), `Server.health`, `Areas.status`,
  `web/client/src/meny.ts` och `stil.css`. `docs/SERVER.md` § 5. Tester: `tests/test_utlaggningsprov.py`, e2e `start.spec.ts`.
  Provat mot en lokal server och ett lokalt bygge, också med en datamapp som inte går att skriva i (rött). Spelet är oförändrat.

## 2026-12-22 – Omplaceringen kräver ja från två nätadresser

- **I världen** räckte det att två spelare i samma hem ville ha bort en tredje: den ene begärde och den andre sade ja. Nu måste
  ja-rösterna komma från minst två olika nätadresser (kaptenens beslut). Två i samma hem får fortfarande båda rösta, men
  behöver ett ja utifrån. De andra kraven står kvar: minst tre kaptener, minst två ja, två tredjedelar av svaren.
- **Den som begär** räknas som förut som ett ja, med sin adress. Adressen gäller från när ordern gavs, också om kaptenen sedan
  tappar förbindelsen eller byter nät.
- **Faller begäran på detta** får ingen veta något, precis som när rösterna inte räcker. Händelseloggen säger skälet:
  `samma_adress` eller `roster`.
- **Samma adress** är samma sak som i gränsen för båtar per adress: IPv4-adressen eller IPv6-nätet /64, som en saltad hash. Den
  finns bara i minnet, aldrig i områdets sparfil.
- **Var:** `server/omplacering.py` (`apart`, `Moves.before` och `after`), `Area.message`. Tester: `tests/test_omplacering.py`.
  Spelet är oförändrat.

## 2026-12-22 – Sovjetisk står kvar i plottet

- **Felet** (rest från granskningen av G4): en av våra båtar sedd i månljus ("ubåt i ytläge, sovjetisk (Projekt 627)", osäker) blev
  "trolig ubåt" (god) när sonar hörde den. Då försvann ordet sovjetisk ur plottet, och torpedrummet frågade före ett skott bara om
  staben hade meddelat en egen båt i närheten.
- **Nu** står nationaliteten kvar när ett ord av samma slag kommer utan den, och den tillkommer när ögat ser den efter sonar.
  De två stöder varandra, som typen: klassningen blir god i vilken ordning de än kommer. Sonar säger ingen rad, för slaget är redan
  känt. Samma sak för den sovjetiska spaningstrålaren. Säger sonar ett annat slag gäller den säkrare klassningen som förut.
- **Bara "sovjetisk"**, inte "amerikansk": det är ordet som gör en kontakt till en av våra. Sonars säkrare ord om en amerikansk jagare
  ersätter alltså fortfarande det vi såg i månljuset. Övningens bevakningsfartyg är vårt med båda orden och får sonars sista ord som förut.
- **Mätt:** fingeravtrycket är oförändrat i alla scenarier, och `kontroll.py` säger "som baslinjen".
- **Var:** `same_but_soviet`, `ContactTrack.improves` och `classified_with` (`sim/knowledge.py`). Tester: `tests/test_utkik_typ.py`.

## 2026-12-22 – G4 rättat efter granskningen: undervattenskontakten och typen i månljuset

- **En egen båt som dyker:** såg periskopet på natten bara lanternorna ("ytfartyg", osäker) och båten sedan dök, stod plottet
  kvar på ytfartyg när sonar hörde en "möjlig undervattenskontakt". Då frågade torpedrummet inte om det kunde vara en av våra.
  Nu är en undervattenskontakt mer än ett fartyg vid lika kvalitet, också när sonar återfinner kontakten.
- **Typen går före kvaliteten:** en trupptransport eller ett tankfartyg sett i månljus (osäker) försvann när sonar sade "ytfartyg,
  stort …" (god), och kom sonar först rättade ögat inte plottet. Nu står typen alltid kvar. De två iakttagelserna stöder
  varandra, så klassningen blir god i vilken ordning de än kommer; sonar säger då ingen rad, för typen är redan känd.
- **Mätt:** fingeravtrycket (60 min, frön 0–3) är oförändrat i alla scenarier, och `kontroll.py` säger "som baslinjen".
- **Var:** `ContactTrack.improves` och `classified_with` (`sim/knowledge.py`), `Knowledge._on_detected`, `lookout.plot_type`,
  `SonarRoom.update`. Tester: `tests/test_utkik_typ.py`.

## 2026-12-22 – G4: utkiken rättar radarns klassning

- **Felet:** såg radarn ett fartyg först stod det "ytfartyg (radar)" med god kvalitet i plottet, och där blev det kvar när
  periskopet eller bryggan sedan såg en jagare. Rapporten sade jagare, plottet ytfartyg.
- **Nu** är radarns ord osäkert: radarn vet att det är ett fartyg, inte vilket. Det utkiken ser ersätter det, i dagsljus med god
  kvalitet och i månljuset (siluetten) med osäker. På natten, med bara lanternor, ändras inget, utom för ett fartyg till ankars,
  som ankarljusen visar. Avståndet och bäringen ur radarn är som förut.
- **En regel för alla:** en klassning ersätter spårets när den är säkrare, eller lika säker men med en typ där spåret bara säger
  "ytfartyg". Ett sämre ord ersätter aldrig ett bättre: sonars "trolig jagare" ersätter inte längre jagaren vi sett (det gjorde
  den förut, också utan radar), och sonars "ytfartyg" efter radarn ger ingen rad. Sonars sista, säkra steg gäller som förut.
- **Följder:** besättningens förslag, torpedrummets frågor och rapporten till staben läser orden och får nu den typ vi sett.
  Torpedrummet frågar inte mer än förut om egna båtar för ett radarfartyg. Rösten säger utkikens och radarns ord på ryska (förut
  "klassningen förtydligas").
- **Mätt:** fingeravtrycket ändras medvetet i övning, övning-kort, konvoj-kort, konvoj-mot och krig-kort (60 min, frön 0–3); övriga är
  oförändrade där, och krig och clyde skiljer sig senare i spelet.
  `kontroll.py` säger "som baslinjen" (sparad efteråt). Clyde ja klar 2 ⇒ 3 av 16. Krig-kort ja klar 4 ⇒ 2 av 16, men 20 ⇒ 22 av 112 med fler frön: slump. Sonars
  klassningsrader blir en tredjedel färre i krig-kort och konvoj-kort. TMA som förut. Siffrorna i `kalibrering/README.md`.
- **Var:** `ContactTrack.improves` och `classified_type` (`sim/knowledge.py`), `lookout.plot_type` (periskopet och bryggan),
  `OfficerStation.update`, `SonarRoom.update`, `russian.CLASS_RU`. Tester: `tests/test_utkik_typ.py`.

## 2026-12-22 – A4 rättat efter granskningen: begäran i kön och den som lämnar havet

- **En begäran som väntar på sin tur** faller nu om den som begärde själv omplaceras eller lämnar havet under tiden. Förut
  startade den ändå med hans ja, så att den omplacerade kunde få en annan omplacerad under sin timme. Händelseloggen säger
  `nekad: omplacerad` eller `borta`.
- **En tillfrågad kapten som lämnar havet** väntar staben inte längre på: beslutet kommer när alla som är kvar svarat, inte
  först efter 10 min. Den som bara tappat förbindelsen har kvar sin båt och kan fortfarande svara.
- **Var:** `server/omplacering.py` (`Moves._waited_reason`, `poll`), tre tester i `tests/test_omplacering.py`.

## 2026-12-22 – A4: omplacering genom omröstning

- **I världen** kan kaptenerna i ett hav be staben flytta en båt som förstör för de andra: `begär omplacering B-130`. Det går
  när minst tre kaptener är där. Radion sänder begäran vid nästa sambandstid, på periskopdjup, med läget och den vanliga
  pejlrisken.
- **Staben frågar de andra** med ett telegram: "Staben har fått begäran om att omplacera B-130. Instämmer ni?" Svaret är
  `staben ja` eller `staben nej`, inom 10 min verklig tid. Ett vanligt `ja` till besättningen blir aldrig en röst. Den som
  begärt räknas som ett ja. Den utpekade får inget veta om frågan, och ingen får veta hur någon röstat.
- **Beslutet:** minst två ja, och minst två tredjedelar av dem som svarat. Då får båten order till ett annat hav, starpom för den
  dit med överfarten, och kaptenen får inte gå in i havet han lämnade på en timme ("Omplacerad från Karibien, åter tidigast
  14.05" i menyn). Är det fullt dit båten ska väntar den vid kanten med starpom, och kaptenen kommer till menyn. Båten,
  skadorna och patrullen följer med.
- **Skydden:** en begäran i timmen per kapten, samma båt högst en gång i timmen, ingen begäran under de första 15 min i havet,
  och den som själv omplacerats varken begär eller röstar under sin timme. Allt står i händelseloggen:
  `k114-admin logg --typ omplacering`.
- **Var:** `server/omplacering.py` (reglerna), `sim/stations/radio/moves.py` (orden), `sim/net.py` (`move_rule`,
  `staff_question`, `move_out`), `PassageStation.move_out`, `Ban.omrade` i `server/sparrar.py`, `Moved` i `server/app.py`.
  Tester: `tests/test_omplacering.py`, `web/client/test/omplacering.test.ts`.
- **Uppdragen är oförändrade:** order och frågor finns bara i världen.

## 2026-12-22 – G3 rättat efter granskningen: ögat rättar radarns svaga eko

- **Radarn först, sedan periskopet eller bryggan:** rapporten sade "snorkeln från en ubåt", men plottet stod kvar på "svagt eko
  (radar)", och torpedrummet frågade inte om det kunde vara en av våra båtar. Nu är ekots klassning dålig (förut god), så att
  utkiken i dagsljus och sonar rättar den. Gäller bara master (`MAST_KINDS`); "ytfartyg (radar)" är oförändrat.
- **Test för dykförslaget på natten:** en okänd jagare på 1,5 nm ger inget förslag, från periskopet eller bryggan; är den klassad
  som trolig jagare kommer det. Koden var rätt, men inget beteendetest vaktade den.
- **Mätt:** fingeravtrycket är oförändrat och `kontroll.py` säger "som baslinjen".
- **Var:** `OfficerStation._observe` (`quality`). Tester: `tests/test_utkik_typ.py`.

## 2026-12-22 – G3: Foxtrots snorkel syns, och natten avslöjar inte typen

- **Snorkeln.** En Foxtrot som snorklar (B-36 vid Kuba, dieselbåtarna i världen) kunde aldrig ses: den går på exakt 10 m, och
  bara det som var grundare syntes. Nu ser utkiken "snorkeln från en ubåt" på kort håll: ~1,2 nm i ett svep, ~3,5 nm i en titt
  mot bäringen, aldrig över 4 nm och inte i sjögång 6. Vems den är ser han inte (plottet: "ubåt på snorkeldjup"); det säger
  sonar. På natten syns den bara i månglittret. Radarn får ett svagt eko inom 2 nm. Fiendens syn på oss är oförändrad.
- **Andra kaptenernas master** i världen följer samma regel: de syns på kortare håll än förut, och på natten inte alls utan
  månljus. Förut hade ett ensamt periskop lanternor.
- **Typen på natten.** När bara lanternorna syntes stod "sovjetisk trålare med antenner" i utsiktens datarad och i svepets
  tabell. Nu står "okänt fartyg", om inte utkiken sett typen tidigare eller sonar klassat den; då står det ordet ("trolig
  jagare"). Spelet skickar inte typen till klienten, och lanternorna ritas som på ett handelsfartyg.
- **Förslaget att dyka** för en jagare inom 3 nm kommer på natten bara när vi vet att det är en jagare. Förut avslöjade det typen.
- **Översikten, sjökortet, loggens rader och talet** gick igenom: de läser plottets klassning och läckte inte.
- **Mätt:** fingeravtrycket är oförändrat i alla scenarier och `kontroll.py` säger "som baslinjen": botarna är aldrig nära B-36.
  Provspelat kuba, 8 frön, med en båt som följer B-36: snorkeln rapporterades i 7.
- **Var:** `periscope.above_water` och `Vessel.shows_as` (en regel i stället för tre villkor), `periscope.detectable`,
  `stations/lookout.py` (`ship_type`, `masts_show`), `ContactTrack.known_type`; klienten `siluett.ts`, `utsiktritning.ts`.
  Tester: `tests/test_utkik_typ.py`, `test/siluett.test.ts`.

## 2026-12-22 – 7.10 rättat efter granskningen: beskedet, kanten och minnesgränsen

- **Beskedet om en förlorad plats** prövades en gång, innan området svarat. Togs platsen medan ägaren var på väg in fick han en ny
  båt utan besked, och beskedet kom nästa gång och stoppade honom fast han hade en levande båt. Nu får han beskedet och ingen båt
  (`_lost_place`, `_still_there`, områdets ram `b`), och ett gammalt besked stryks när han har en levande båt.
- **De som väntar vid kanten** efter en överfart räknades mot havets åtta, så att en ägare fick "området är fullt" fast hans båt
  väntade på honom. Nu räknas bara de som har en båt där (`AreaProcess.aboard`), också i menyns "6 av 8". Världens tolv räknar
  alla anslutna som förut.
- **Minnesgränsen** 1 GB följer inte med en utläggning: `deploy/installera.sh` måste köras om som root (`docs/SERVER.md` § 5).
  Har tjänsten mindre än så är taket åtta kaptener i världen som förut, i stället för att tjänsten dödas mitt i spelet.
- **Var:** `server/app.py`, `server/omrade.py` (`Areas.enter`, `max_boats`, `memory_limit`). Tester: `tests/test_overgivna.py`.

## 2026-12-22 – 7.10: tolv kaptener på servern, och övergivna båtar till sjöss

- **Tolv kaptener inne samtidigt** i världen (förut åtta), högst åtta i ett hav som förut. Den nionde i ett hav får "området är
  fullt" och den trettonde i världen "världen är full, försök senare". Taket räknar kaptenerna som är inne, som menyn, inte
  båtarna. Gränserna per adress är desamma: två båtar inne och tre nycklar.
- **Övergivna båtar.** Är ett hav fullt får den som vill in platsen vars kapten varit borta längst, minst 24 timmar i verklig
  tid (`ABANDONED_S`). Det gäller också den som väntar vid kanten efter en överfart. Finns det plats rörs ingen, och en ansluten
  kaptens båt, en båt i havet eller en på väg mellan två hav tas aldrig. Tiden går när havet står still och överlever en omstart.
  Förut kunde åtta kaptener som aldrig kom tillbaka stänga ett hav för gott.
- **Den som kommer tillbaka** får veta det en gång i menyn ("er plats i Karibien har gått till en annan kapten: ni var borta i mer
  än ett dygn och havet var fullt …"), väljer hav och får en ny båt. Patrullen räknas som avbruten, inte som en förlust.
  Menyns beskrivning av haven säger regeln.
- **Sparformat 7** för områdena: `seen` är när kaptenen senast var ombord (förut när han gick in), och beskeden som lobbyn inte
  kvitterat. Filer sparade av 9856930 läses: samma epok, samma båtar (`sparprov.py`, felkod 0).
- **Rättat:** skälet i websocketens stängningsram klipptes vid 120 tecken, men ramen rymmer 123 byte och å, ä och ö tar två, så
  den hemkallades besked gav `control frame too long` i loggen. Nu klipps det på byte utan att dela ett tecken.
- **Lasten** (Macen, tid 10): 308–556 MB och 0,29–0,38 kärna med tolv kaptener, som fick 8,8–10×. Fyra hav med åtta båtar var i
  filen och tolv kaptener in samtidigt: 866 MB. `MemoryMax` är därför 1G i `deploy/k114.service` (256M förut); `CPUQuota` är
  oförändrad, med liten marginal. Mätbotarna går nu in med det fasta kortet, som klienten. Tabellen i `docs/SERVER.md` § 6.
- **e2e:** provet av rundturen föll ibland, när besättningen föreslog något annat före starpom, eller en
  kontakt nära höll inne erbjudandet: havets frö var slumpat. E2e-servern har nu ett fast frö: `python -m server --seed N`.
- **Var:** `server/omrade.py` (`_abandoned`, `_evict`, `_reclaim`, `place_from`, `last_seen`), `server/overgivna.py`,
  `server/app.py` (`LostPlace`, `close_reason`), `server/overfarter.py` (`freed`), `sim/net.py` (`Room.rest`); klienten `main.ts`
  (`platsenBorta`), `anslutning.ts`, `minbat.ts`. Tester: `tests/test_overgivna.py`, `varlden.test.ts`.

## 2026-12-21 – H2 rättat efter granskningen: båtar i två hav, och rundturen och provet var för sig

- **Båtar i två andra hav** (från före H2, eller när servern dog mitt i ett byte): menyn frågade om dem om vartannat utan slut,
  och spelaren kom aldrig in i ett tredje. Nu frågar den om en i taget och minns svaren. Ingen båt är lämnad förrän han är inne.
- **Båten på väg till havet han väljer:** den andra båten, som han svarat att han lämnar, lämnas nu när den på väg är inne. Förut
  behöll han två, och den lämnade tog en plats.
- **Havet båten just lämnat:** väljer han det i menyn frågar den om han lämnar båten på väg, som för de andra haven. Förut följde
  han alltid med båten. Efter ett avbrott följer klienten båten som förut.
- **`rundtur` och `manöverprov` i krigspatrullen** (`krig`, `krig-kort`) kraschade. Nu går rundturen, och provet får svaret att
  det tas på patrull i världens hav.
- **Nytt djup där det är för grunt:** momentet är då bara farten framåt, starpom säger varför, och det blir klart. Förut
  väntade det på en djuporder som ingen föreslagit, och provet avbröts efter 5 min.
- **En sak i taget:** `manöverprov` avslutar en rundtur som pågår, och `rundtur` får nej medan provet pågår.
- **Var:** `server/app.py` (`leave_areas`, `_leaving`, `_crossed`, `igen`), `server/overfarter.py` (`drop` per hav),
  `maneuver_trial.py` (`_speed_only`), `harbor_officer.py`; klienten `anslutning.ts` (`igen`), `main.ts` (`lamna` är en lista).
  Tester: `tests/test_byt_hav.py`, `tests/test_manoverprov.py`, `varlden.test.ts`, `overfart.test.ts`.

## 2026-12-21 – H2: haven öppnas direkt, hamnen blir verkstad

- **Menyn** visar de fyra haven: Karibien (krisen), Firth of Clyde (fred), Barents hav (under isen) och Norska havet (krig),
  med datum och kaptener. Spelaren väljer ett och är ombord direkt i en ny båt, på 7.9:s inträdesplatser. En båt ute står
  överst ("Fortsätt i Karibien"). Den som sänkts eller gått hem väljer hav igen. Förut började alla med provturen från kajen i
  Poljarnyj, och Clyde, Barents och Norska havet nåddes bara med överfarten.
- **En båt i världen åt gången.** Väljer spelaren ett annat hav frågar menyn en gång: fortsätt med båten, eller lämna den (hon
  går hem, platsen blir ledig, och det går inte att ångra). Den som vill ta med båten använder överfarten, som är kvar. Servern
  avgör, också för samma nyckel i flera flikar; är det nya havet fullt är den gamla båten kvar.
- **Starpom ombord:** genomgången först, sedan erbjuds rundturen, som nu går till sjöss, och efter den ett **manöverprov**: fart,
  gir, stopp, back, nytt djup, tyst gång, periskopdjup med en fix (under isen isekolodet), och tillbaka. En gång var per
  spelare; `rundtur` och `manöverprov` går alltid. Provet är inget uppdrag och rör inte utfallet, har inget vapenmoment, och
  slutar med "Vi tar provet en annan gång" av ett larm, ett hot inom 4 nm eller en egen order om annat. Bot som svarar efter
  5 s: 7–12 min (Barents 7, Clyde 10, Karibien och Norska havet 11, där stjärnfixen tar två).
- **Hamnen** (`kola`) är borta ur serverns områden och ur överfartens väg (Barents – Norska havet – Clyde – Karibien). Koden och
  testerna är kvar som verkstad: `K114_HAMNEN=1` på en lokal server, och raden bara med `?utveckling=1`. Regeln som tar en
  förtöjd båt ifrån en frånvarande kapten gäller aldrig i haven.
- **Sparade filer:** en hamn i datamappen stängs när lobbyn startar. Den som hade sin båt vid kajen väljer hav och får en rad om
  varför, en båt på väg från Kolafjorden kommer fram som förut, och filen läggs i arkivet. Provat med en fil sparad av 9856930
  (`tests/data/hamnen-9856930.json.gz`). Sparformat 5: manöverprovets station läggs till i äldre hav. En klientsida från före
  steget som frågar efter hamnen får "hamnen är stängd. Ladda om sidan och välj ett hav i menyn".
- **Provturen** (`?scenario=provtur`) är bevarad. Två texter ändrade: orderns punkt 6 och slutets mening pekar inte längre mot
  Norska havet och Karibien. Rundturen går nu att göra i alla scenarier med ordet; förut svarade starpom att den tas vid kajen.
- **Var:** `server/omrade.py` (`WORLD_AREAS`, `HARBOR_ENV`, `owners_live`, `give_up`, `boat_of`), `server/app.py` (`HasBoat`,
  `_chooses`, `_elsewhere`, `_new_sea`), `server/hamnen.py`, `sim/net.py` (`Room.offer`, `give_up`), `sim/overfart.py`
  (`HARBOR_LEGS`, `leg`), `sim/stations/maneuver_trial.py`, `harbor_officer.py`, `sim/state.py`; klienten `meny.ts`, `minbat.ts`
  (förut `hamn.ts`), `sidor.ts` (`LamnaBaten`). `docs/SERVER.md`, `docs/system/`. Tester: `tests/test_byt_hav.py`,
  `tests/test_manoverprov.py`, `e2e/varlden.spec.ts`.

## 2026-12-21 – G2: spaningstrålaren och Foxtrot

- **Den sovjetiska spaningstrålaren syns i bilden** (Kuba): en trålare med tre höga master, rår, spröt och trådantenner
  (Okeanklassen, 50 × 9 m, masten 18 m). Förut ritades inget på dagen, fast utkiken ropade ut den. Antennerna syns när
  siluetten gör det och plottet har fått typen; på natten har den fiskebåtens ljus.
- **Foxtrot** (projekt 641, 91,3 × 7,5 m) har två modeller, ytläge och snorkel. I dag ser utkiken den aldrig: den snorklar på
  10 m, och bara det som är grundare än 10 m syns.
- Skummet vid ett periskop eller en snorkel ligger vid foten av masten; förut blev det lika högt som masten.
- **Var:** `web/client/src/siluettmatt.json` (måtten), `siluettTyp` i `siluett.ts`, `web/siluetter/fartyg.py`.
  `siluetter.json` är nu 140 kB (45 kB komprimerad). `sim/` och `ui/` är orörda. Tester: `test/siluett.test.ts`.

## 2026-12-21 – G2: nya fartyg i periskopet och på bryggan

- **Varje fartygstyp känns igen på formen:** jagaren (Fletcher), bevakningsfartyget (Riga, projekt 50), patrullbåten
  (95 fot), trupptransporten (Haskell), handelsfartyget (Victory), fartyget till ankars med bommarna uppe, tankfartyget
  (T2), Polarisbåten (George Washington), Projekt 627A i ytläge och på periskopdjup, och fiskebåten. Förut var de block.
  Alla i tre vinklar: `docs/bilder/siluetter.png`.
- **Måtten är desamma** (längd, bredd, skrovets höjd i fören, masttopp), så avståndsbedömningen och stadimetern är
  oförändrade. Snett ifrån är fartygen något smalare än blocken, eftersom ett skrov är spetsigt.
- **Inget svävar:** överbyggnaderna låg förut ovanför däcket akterut. Fartyg delvis under horisonten ritades också en bit
  ovanför den, med himmel under skrovet; nu står det som syns på horisonten.
- **Lanternorna** sitter på masten, på bryggans sida mot oss och i aktern (förut mitt på fartyget), och röken kommer ur
  skorstenen.
- **Var:** `web/siluetter/` (modellerna och skripten), `web/client/siluetter.json` (118 kB, 38 kB komprimerad, hämtas när
  spelet börjar, inte på startsidan), `web/client/src/vyer/siluett.ts`. Verkstaden (`ui/`) och `sim/` är orörda. Tester:
  `test/siluett.test.ts`, `test/utsikt.test.ts`.

## 2026-12-21 – U1: sparfilerna från den utlagda servern provas innan något läggs ut

- **En ny version av servern läggs bara ut om den kan läsa världarna som den förra sparade.** Den utlagda versionen bygger
  sparfiler för alla sina områden, med båtar ombord, i vila och på väg mellan två områden. Den nya koden läser dem, spelar
  vidare och startar den riktiga servern med dem. Går något fel läggs varken servern eller sidan ut.
- **Ett borttaget område** får inte stoppa servern, och kaptenen med båten där får inte fastna: han får en ny båt i ett
  öppet område. Provat med en kopia av koden där hamnen togs bort och haven öppnades.
- **En värld som börjar om** godtas bara om `sim.state.EPOCH` höjts i samma ändring.
- **Var:** `kalibrering/sparprov.py` (`--fran COMMIT`, också för hand), `.github/workflows/sparprov.yml`, `pages.yml`
  (`server` kräver `sparprov`), `tester.yml`. `docs/SERVER.md` § 5. Tester: `tests/test_sparprov.py`. Spelet och servern är
  oförändrade.

## 2026-12-21 – P1 rättat efter granskningen: ingen dubbel ping, ingen "någon söker" mitt i jakten

- **En ping i sekunden då sonar slutar lyssna** sades både för sig ("Aktiv sonar i bäring 046 …") och i sammanfattningen:
  världens tick går före stationerna, och lyssnandet hade slutat utan att sammanfattningen sagts. Nu hör den till
  sammanfattningen. Med eskorter som pingar var 15–30:e s hände det ungefär vart tionde inträde.
- **Jagaren som jagar oss** kallades en ny avlägsen sökare ("Någon söker. Svaga pingar, troligen långt bort.", och förslag
  om skiktet) så snart en av dess pingar blev svag, till exempel när vi gått under skiktet. Nu gäller jaktens regler som i
  uppdragen.
- **Var:** `SonarRoom._on_sound` (`listening`, `hunted`), `_far_ping`. Tester: `tests/test_world_pings.py` (två nya, och
  sammanfattningens bäringar prövas med 3° tolerans). Bara i världen: scenarierna oförändrade.

## 2026-12-21 – P1: en samlad pingrapport när båten går in i världen

- **När en båt går in i ett av världens områden** (en ny båt, en båt från ett annat område, kaptenen tillbaka ur vilan)
  lyssnar sonar en minut och säger sedan de avlägsna pingarna på en rad: bäringarna, att de är svaga och långt bort, och
  att de söker, troligen inte efter oss. Raden kommer efter starpoms genomgång. Hörs inga pingar sägs inget. Kaptenen
  provspelade och möttes av pingar inom 5–18 s i alla 20 hav i Karibien, ofta 4–6 rader den första minuten, från eskorter
  12–40 nm bort.
- **Sedan** sägs en avlägsen ping bara i en ny riktning, när den blivit 6 dB starkare, eller när en pingare som hörts
  avlägsen kommer nära (larm). Samma eskorter upprepas inte.
- **"De jagar något långt bort" var två eskorter i samma bäring.** Var och en pingar var 15–30:e s, och tillsammans gav de
  korta mellanrum. I världen räknas avlägsna pingar inte längre som en ökad takt. Nära pingar larmar som förut, också de
  första sekunderna: stridslarmet, vakthavandes förslag och undanmanövern är oförändrade.
- **Mätt** (en kapten in, frön 1–20): pingrapporter de första 2 minuterna Karibien 127 ⇒ 20, Norska havet 131 ⇒ 20 (fler
  än en i 20 av 20 hav ⇒ 0); första timmen 177 ⇒ 81 och 185 ⇒ 86. En jagare flyttad till 4 nm larmar på samma sekund som
  förut (38 av 40 hav; i de två andra larmade den förut inte alls).
- **Bara i världen:** scenarierna är oförändrade (fingeravtrycket). **Var:** `SonarRoom._entry_check`, `_entry_summary`,
  `_far_ping` (`ENTRY_LISTEN_S`, `FAR_SAME_DEG`, `FAR_TOLD_S`, `FAR_STRONGER_DB`), `sonar.ping.summary` och
  `sonar.ping.stronger` med ryska fraser, `mission["woke_t"]` i `Sea.wake`. `docs/system/besattning.md`. Tester:
  `tests/test_world_pings.py`.

## 2026-12-21 – 7.9 rättat efter granskningen: ingen båt går in intill en jaktubåt

- **Minst 4 nm till en fientlig jaktubåt** där båten går in, både sent och när havet skapas. Kravet går före avståndet till
  de andra båtarna. Med 7.9 räknades jaktubåten inte alls, och en patrull kunde börja inom skotthåll innan sonar hört något.
- **Mätt:** sent inträde med jaktubåten på måfå i sin ruta: inom 4 nm 14 av 800 i Karibien, 5 av 800 i Norska havet och
  24 av 620 i Nord-3, nu 0. Priset är i Nord-3, som har åtta platser åt åtta båtar: närmaste paret i median 5,8 nm (förut
  5,9), som minst 3,4 (5,5) på 40 frön. De andra haven är som förut. En ensam båt börjar där den gjort, utom Nord-3 frö 13.
- **Var:** `entry.place` (`RETURN_CLEAR_NM`). Tester: `tests/test_entry.py`.

## 2026-12-21 – 7.9: båtarna börjar långt från varandra i alla områden

- **Åtta båtar i samma hav börjar så långt isär som vattnet tillåter.** Närmaste paret i median, 40 frön: Karibien 14,8 nm
  (förut 9,4), Norska havet 15,1 (5,3), Clyde 4,8 (1,4), Nord-3 5,9 (1,8). Målet är 15 nm i de stora haven, 5,5 i Nord-3 och
  4,5 i Clyde: mer ryms inte med åtta båtar i det djupa vattnet utanför fiendens rutor.
- **Den som går in sent börjar också långt från de andra.** Platsen valdes förut när havet skapades, och sedan räckte 4 nm.
  Nu väljs den om när båten går in, efter var de andra är då. Ingen rapport säger att den byttes. En ledig båt som ingen
  haft tar inte längre upp plats.
- **Överfarten:** alla åtta från Kolafjorden kom in i samma ruta på 13 × 9 nm. Nu har Norska havet nio platser i norra
  och östra halvan, åtta längs södra kanten för den som kommer från Clyde, och Karibien nio i nordost.
- **Minst 100 m vatten** där båten börjar, också en sjömil runt om (förut 40 m, fast båten går på 80).
- **Var:** `sim/entry.py` (`Entry`, `place`), `AreaDef.entries`, `apart_nm` och `start_clear_nm` i stället för `start_box`,
  `Leg.entries`, `WorldTheatre.entry_place`, `Sea.wake`. Tester: `tests/test_entry.py`.
- **Mätt** i Actions (24 h, frön 1–8): ja- och verktygsboten förlorar ingen båt i Norska havet, Clyde eller Barents, som förut,
  och tiden i långa luckor ligger inom 5 procentenheter från förut. En ensam båt i Karibien börjar där den gjort.
  Scenarierna är oförändrade (`kontroll.py`, fingeravtrycket). Siffrorna i `kalibrering/README.md`.

## 2026-12-21 – Hela ordern syns på en mindre skärm

- **För spelaren:** ordern på fjärrskrivaren i början tar hela höjden ned till orderraden (loggen och djupremsan under är
  tomma då). I ett lågt fönster står telegrammets huvud, underskriften och "Tryck Enter …" till vänster och ordern till
  höger. Är ordern ändå längre än fönstret följer papperet med medan texten skrivs, och foten syns alltid. Förut fick
  ordern bara mittfältet: på 1280 × 720 syntes 420 av 640 punkter, utan tecken på att det fanns mer.
- **Var:** `web/client/src/stil.css` (`.fjarrskrivare`, `@container`), `vyer/fjarrskrivare.ts` (`vidSlutet`). Prov:
  `e2e/start.spec.ts`. Mätt i 1280 × 720, 1366 × 620 och 900 × 600 (inget utanför) och 700 × 600 (en kolumn, följer med).

## 2026-12-21 – 7.7 rättat efter granskningen: gamla hav hör stabens order, och ingen fastnar på vägen

- **Hav sparade före 7.7:** kunskapen hör nu ordern till nästa område också där (`_v3_to_v4` lägger till prenumerationen).
  Förut gick överfarten aldrig att göra, och i hamnen kom stabens telegram var 10:e sekund. Telegrammet lämnas nu en gång.
- **En båt till sjöss ges aldrig bort:** bara hamnens båtar som gjort provturen och legat ett dygn utan kapten ersätts.
  Förut kunde en båt i Karibien med order till Clyde få en ny ägare.
- **Fullt hav:** den vars båt väntar på en plats kan gå in i hamnen och få en ny båt; den andra står kvar vid kanten. Förut
  skickades han tillbaka till det fulla havet varje gång. Hytten säger det, och skiljer på fullt hav och full värld.
  Starpom nämner väntan i lägesrapporten i båda fallen.
- **En överfart som området känner kvitteras alltid**, också när båten inte finns kvar. Förut kunde den spärra spelaren för gott.
- **Menyn** tar bort raden för havet båten lämnade när den går vidare.
- **Var:** `sim/state.py`, `stations/passage.py`, `overfart.trip_lines`, `server/omrade.py`, `overfarter.py`, `app.py`,
  `hamn.ts`. Ett test per fel i `test_state.py`, `test_overfarter.py` och `overfart.test.ts`.

## 2026-12-21 – 7.7: överfarten mellan områdena

- **Båten går från hav till hav:** Kolafjorden – Norska havet – Firth of Clyde – Karibien, och Barents hav norrut. Efter
  provturen, och när patrullen i ett område är slut, ger staben order till nästa. `begär norska havet` (clyde, karibien,
  barents hav) ber om ett; svaret kommer vid nästa sambandstillfälle, och ett hav längre bort nås ett i taget.
- **Vid kanten:** navigatören föreslår kursen dit och sedan `överfart`. Är passet bevakat frågar starpom en gång: djupt och
  långsamt, eller fort. `ja` är djupt, `nej` fort. Hörs vi (15 eller 60 %) är beredskapen höjd när vi kommer fram och en
  jaktubåt ligger akterut.
- **En till två minuter i hytten**, med dygnen på lappen. Sedan går klienten själv in i nästa hav, stabens order skrivs ut
  och starpom håller lägesrapporten. Skrov, skador, torpeder och båtens nummer följer med; loggboken räknar "Dygn till sjöss".
  Är havet fullt väntar båten vid kanten, och hytten och menyn säger det.
- **Menyn** visar det nya havet bara för den som har sin båt där.
- **Servern:** en båt på väg står alltid i minst en fil (området den lämnar, lobbyns `overfarter.json`, området den kommer
  till), och samma överfart ger aldrig två båtar. Områdets fil är version 6, havets sparformat 4 (stationen
  `PassageStation`); äldre filer migreras och `EPOCH` är oförändrad.
- **I världen slutar provturen inte längre patrullen.** Uppdraget `provtur` med en båt är som förut.
- **Scenarierna är oförändrade:** fingeravtrycket är detsamma och `kontroll.py` ger baslinjen. Överfarten finns bara i
  världen med flera båtar.
- **Var:** `sim/overfart.py`, `stations/passage.py`, `scenario/inpassering.py`, `campaign.py`, `server/overfarter.py`,
  `omrade.py`, `app.py`, klientens `anslutning.ts`, `skarm.ts`, `hytt.ts`, `hamn.ts`, `meny.ts`. Tester:
  `test_overfart.py`, `test_overfarter.py`, `overfart.test.ts`.

## 2026-12-21 – 7.6 rättat efter granskningen: hamnen blir aldrig full, och stabens uppgifter från andra båtar

- **Stabens vidare rapporter:** en annan båts kontakt räknas fram till rapportens tid med rapporterad kurs och fart
  (förut stod lösningens gamla läge med rapportens klocka), läget är osäkrare ju äldre lösningen var (1,5 nm och 4 nm per
  timme), och en lösning äldre än en timme nämns inte; då tar staben nästa kontakt i rapporten.
- **Aldrig er egen båt som "ubåt":** en ubåt som inte är säkert klassad förs inte vidare när den kan vara en av våra, så
  långt staben vet: inom 5 nm eller 2σ från stabens bild av en spelares båt, eller i B-36:s ruta eller väg. Har en båt inte
  rapporterat på flera timmar är osäkerheten stor, och staben tiger då om de flesta oidentifierade ubåtar.
- **Hav sparade före 7.6** får de nya båtnamnen överallt (ordern, sluttexterna, loggboken, plottet) och hamnens station, så
  att staben och kaptenen säger samma namn och `rundtur` svarar. Sparformatets version 3 (`state._v2_to_v3`); `EPOCH` är
  oförändrad, så världen börjar inte om. Provat med en fil skriven av koden i 07291af.
- **Hamnen blir aldrig full av båtar som lämnats vid kajen:** är alla åtta platser tagna får en ny spelare platsen efter den
  förtöjda båt vars kapten varit borta längst. Den kaptenen får en ny båt nästa gång. En båt som lagt ut tas aldrig.
- **Radisten i rundturen** säger att det är tyst under provturen och att `radio` gäller på patrull; förut lovade han ett
  sambandstillfälle som inte finns.
- **Fingeravtrycket:** bara `provtur` skiljer sig (radistens rad); de andra scenarierna är oförändrade.
- **Var:** `campaign._relay`, `_may_be_ours`, `sim/state.py`, `Area._reclaim`, `Sea.renew`, `harbor_officer.py`. Tester:
  `test_spelarbatar.py`, `test_state.py`, `test_hamnen.py`.

## 2026-12-21 – 7.6 (2): hamnen, rundturen, provturen, och en startmeny som bara visar världen

- **En ny båt börjar vid kajen.** Kolafjorden är världens första område. Båten ligger förtöjd i Poljarnyj, upp till åtta
  båtar vid samma kaj, och stabens första order är en provtur: ut genom fjorden i ytläge, dykning utanför mynningen, en
  fix, provdjup och kontakt med SKR-112. När den är anmäld säger staben Norska havet och vidare mot Karibien. Den vägen
  byggs i 7.7; tills dess går man direkt till Karibien ur menyn. Fred: inga fiender, bara övningstorpeder.
- **Rundturen** (valfri): starpom erbjuder den när kaptenen kommer ombord. Ja: centralen, sjökortet, sonar, ubåten,
  utsikten, hytten och loggboken, i Tab-ordningen. Vyn byts av sig själv, stationerna presenterar sig och kaptenen provar
  en order per steg. `vidare` eller `Esc` går till nästa, `rundtur slut` avbryter, och det går att svara `ja` hela
  vägen. Nej går direkt till genomgången. `rundtur` tar den senare, så länge båten ligger vid kajen.
- **Vid kajen** förbereds en djuporder bara; kurser, vapen och ping får svaret att båten ligger förtöjd. Fart framåt lossar
  trossarna, och starpom föreslår `farleden, fart 8`.
- **Genomgången:** Operation Anadyr, de fyra Foxtrot-båtarna, det som hänt till och med dagens datum, och ordern. En
  kortare när en båt börjar en patrull i ett annat område. Scenarierna är oförändrade.
- **Startmenyn** visar hamnen (lägesrapporten om båten och nästa order) och världens områden. Svarar servern inte står det
  under sidhuvudet, och menyn frågar igen var 10:e sekund (var 30:e när den svarar). Uppdragen, rummen och "Gå med i ett
  rum" står bara i utvecklingsläget, `?utveckling=1`; `?scenario=…` går som förut.
- **Utåt:** stjärnan på menyns ubåt och i sidhuvudet är borta, och sidhuvudets fält är dovt i stället för rött. Första gången
  visas en inledning om oktober 1962, de fyra båtarna, Vasilij Archipov och vad spelet är; den går att läsa igen i menyn.
- **Sparas bara i webbläsaren:** att inledningen är sedd (`k114.inledning`), och båtens namn, senaste område, klocka och
  slutrapportens mening per server (`k114.hamn`).
- **Webbläsarproven** kör fyra uppdrag i workern (kuba-kort, arktis-kort, clyde-in, provtur) i stället för alla.
- **Var:** `sim/scenario/hamnen.py`, `sim/stations/harbor_officer.py`, `sim/crisis_story.py`, `goals.TrialGoal`,
  `OwnSystems.moored`, `StatusSnapshot.tour`, `server/omrade.py` (`WORLD_AREAS`); klienten `meny.ts`, `hamn.ts`,
  `sidor.ts` (`Inledning`), `skarm.ts` (`rundturen`). Tester: `tests/test_hamnen.py`, `varlden.test.ts`, `sidor.test.ts`,
  `skarm.test.ts`, e2e `varlden.spec.ts` och `start.spec.ts`.

## 2026-12-21 – Testerna i Actions jämnade ut: 16 min ⇒ drygt 7

- **I spel:** inget. `sim/`, `server/`, `ui/` och klienten är orörda.
- **Varför det blivit långsamt** (`test/k-7-4` 16 min 48 s, omkörd med tider per test 15 min 54 s; pytest (3) 16,6 och
  15,7 min):
  - Löparna är olika snabba. Samma tester tar ~1,6 gånger så lång tid på AMD EPYC 7763 och ~0,75 på EPYC 9V45 som på en Xeon
    6975P. Vilken ett jobb får är slump, och en långsam löpare ensam gjorde en jämnt planerad del 10,7 min i stället för 6.
  - Natten i Clyde (7.1, tre spel på 8 h i ett test) tog 351–592 s och hamnade i del 3, som redan hade krisen, flottan
    och stabens uppgifter. De 86 nya testerna är 9 av sviten 80 processorminuter, varav Clyde 6.
  - Delarna gjordes efter namnets crc32, utan hänsyn till tiden, och xdist delade ut testerna i klungor, så att långa
    tester i samma fil väntade på varandra i en arbetare medan de andra stod still.
  - Spelen själva är bara ~9 % dyrare i processortid än i morse (Karibien, tre frön, växelvis mätt).
- **Nu:** `--shard I/N` delar efter uppmätt tid (`tests/tider.json`, `tests/tider.py`: längst först till den del som har
  minst), de långa går först i delen och ett i taget till arbetarna (`--maxschedchunk 1`). Sex delar i stället för tre, för
  att också en långsam löpare ska hinna. Varje jobb skriver testernas tider (artefakterna `tider-*`) och löparens
  processor. `tests/test_tider.py` ser att varje test i sviten körs exakt en gång.
- **Förnya tidsfilen:** `uv run python tests/tider.py [körning …]` (utan nummer: senaste gröna; flera är bättre). Löparnas
  fart räknas bort. Ett test som saknas i filen räknas som 10 s (långsamt) eller 0,1 s.
- **Delade tester**, samma frön och speltider: natten i Clyde per frö, B-36 nere (1–3, 4–6), krisen och underrättelserna
  (1–2, 3–4), övningens program per frö. Där kravet gällde flera spel ihop ger delarnas krav tillsammans minst det
  gamla, så de är lite strängare: Polaristelegrammet krävs i varje spel (förut två av tre), och av krisens och
  underrättelsernas fyra spel måste de två första klara det (förut tre av fyra vilka som helst).
- **Test som föll ibland:** `test_flera_batar.py::test_the_time_scale_is_the_lowest_wish_…` förutsatte att det gått under
  0,25 s sedan förra sändningen. Testets eget fel (framkallat med `VIEW_GAP_S = 0`), rättat i testet.
- **Mätt** (jobbens tid, min), två gröna körningar i rad efteråt: pytest 6,8/5,7/3,5/4,1/5,7/6,6 och
  7,0/4,0/5,0/3,3/5,6/5,4; hela körningen 7 min 17 s och 7 min 7 s. Nu sätter e2e (chromium 1/2, 6,8–7,1) och den
  långsammaste löparen tiden.

## 2026-12-21 – 7.6 (1): båtarnas historiska namn, och staben berättar vad de andra rapporterat

- **För spelaren:** båtarna i världen heter som de som var där: B-59, B-130 och B-4, sedan fler ur samma serie (B-57, B-85,
  B-133, B-139, B-116). Den fjärde av Foxtrot-båtarna, B-36, är besättningens granne i kvadraterna norr om Kuba som förut
  och är ingen spelares. Rapporterar en annan kaptens båt en jagare, en ubåt eller en konvoj för staben det vidare vid nästa
  sambandstillfälle: "B-59 RAPPORTERAR KL 09.40: JAGARE CIRKA 12 SJÖMIL NORDOST OM ER, KURS CIRKA 120, FART 15 KNOP."
  Läget kommer till plottet.
- **Ur det som sändes:** staben läser rapporten (`dispatch.SentReport`), med dess fel, aldrig sanningen, och säger båtens
  namn, aldrig spelarens nyckel. Våra egna båtar och handelsfartyg förs inte vidare, en ny rapport ersätter en som väntar,
  och en som är äldre än två timmar släpps.
- **Oförändrat:** en ensam båt (scenarierna, `karibien` med en båt, mätningarna) och övningsduellen heter K-114 och K-119.
- **Var:** `ownship.BOAT_NAMES`, `scenario/varld.py` (`ALONE`), `campaign.FriendReport` och `WorldTheatre._relay`. Tester:
  `tests/test_spelarbatar.py`.

## 2026-12-21 – 7.5: områdenas fasta kort som statiska filer

- **För spelaren:** att gå in i världen är lättare för nätet. Land, djupkurvor, vrak och fyrar är desamma i varje spel
  sedan 7.1–7.4, så klienten hämtar dem som en fil från startsidan, en gång, och webbläsaren har den sedan kvar. Rummet
  skickar dem inte längre, inte heller efter en tappad förbindelse. Sjökortet ser ut som förut.
- **Så går det till:** `web/kortfiler.py` (i `web/bygg.py`) skriver `kort/<område>-<hash>.json` för varje område med fast
  kort, och `kort/kort.json` som säger vilken fil som gäller. Klienten (`kortfil.ts`) hämtar områdets fil och säger
  namnet när den går in (`"kort"` i `enter`). Är det havets kort svarar servern med namnet i hälsningen, och filens
  delar har då numren 0, 1, 2 … i båda ändarna (`ChartItems(fixed)`), så att bara nummersträckorna går.
- **Passar det inte skickas allt som förut:** ingen fil, längre väntan än 5 s, en sida och en server från olika
  utläggningar, eller ett sparat hav med ett äldre kort. Därför är protokollet oförändrat (`PROTOCOL` 5): en äldre sida
  går mot en ny server och tvärtom.
- **Namnet** är innehållets hash med koordinaterna avrundade till 0,0001 nm. Pages och servern räknar det var för sig,
  och sista decimalen kan skilja mellan datorer (provat med skakade koordinater).
- **Inte med:** uppdragen i workern (inget går över nätet där) och övningsduellen (dess botten dras ur fröet i varje rum).
- **Mätt**, den första sändningen med alla vyer (JSON, och komprimerad): Karibien 607 ⇒ 9 kB (65 ⇒ 2,4), Clyde
  4 536 ⇒ 10 kB (213 ⇒ 2,4), Norska havet 389 ⇒ 9 kB (42 ⇒ 2,2), Nord-3 194 ⇒ 9 kB (24 ⇒ 2,3). Filerna är 83, 437,
  54 och 25 kB (komprimerade 23, 80, 13 och 8). Servern packar Clydes första sändning på 12 ms i stället för 88.
- **Var:** `sim/chartfile.py`, `navigation/bottom.py` (`contour_items`, räknad en gång per kort i processen i stället för
  en gång per båt), `remote.ChartItems` och `ChartTable`, `net.Seat.connect(chart)`, `server/app.py`, `server/omrade.py`.
  Tester: `tests/test_chartfile.py`, `web/client/test/kortfil.test.ts`, e2e `varlden.spec.ts` (inga djupkurvor i
  serverns ramar, men på sjökortet). Fingeravtrycket är oförändrat.

## 2026-12-21 – 7.4 rättad efter granskningen: jagaren på väg hem försvinner inte vid kanten, båtarna börjar isär

- **En jagare på väg hem i Norska havet försvinner inte mitt för sonarn.** Baserna där är punkter 4 nm utanför
  kartkanten, men kustområdenas regel (framme vid basen = i hamn) gällde också där: jagaren kretsade vid punkten och togs
  bort fast en båt var 6,6 nm bort. Nu säger `PatrolDef.harbor` (falskt för `area.NORSKA`) att det inte finns någon hamn.
  Jagaren fortsätter 30 nm förbi basen (`campaign.HOME_FAR_NM`) och tas bort först när ingen båt är inom 15 nm, som i
  Karibien. Clyde är som förut.
- **Flera båtar i samma hav börjar längre isär.** När 15 nm mellan båtarna inte gick att få i startrutan tog
  `varld._clear_start` den sista prövade platsen, nu den bästa av dem (60 försök). Tre båtar i Norska havet, 20 frön:
  närmaste paret som minst 7,1 nm (förut 1,0), i median 13,0 (8,3). Åtta båtar: i median 4,6 (1,8), i Karibien 9,8 (3,4).
  Startrutorna är oförändrade, så i de små (Clyde och Nord-3) blir det fortfarande bara 1–4 nm. En ensam båt börjar där
  den alltid gjort.
- **Rutterna "väster" och "sydväst" i Norska havet hade bytt namn med varandra.** Konvojerna kommer från sydväst och
  styrkorna från väster. Kalendern är densamma.
- **Mätt** i Actions (norska-varld, 24 h, frön 1–8, förut inom parentes): ja förlorad 0 av 8 (0), jagad 33 % (32);
  verktyg förlorad 0 (0), jagad 31 % (40), en båt hemkommen; passiv förlorad 3 (3). `kontroll.py` som baslinjen.

## 2026-12-21 – 7.4: Norska havet i världen

- **I spel (`norska-varld`):** Norska havet är världens fjärde område, 60 × 60 nm, **i krig** den 28 oktober. Det finns
  ännu inte i menyn eller på servern. NATO:s konvojer och styrkor går från väster och söder mot Nordnorge, båtarna
  kommer in från nordost på väg från Kola, och nätterna är långa. Jagarna kommer från Skottland och Norge och går hem dit.
  Spaningsflyget kommer från väster. B-94, en av Norra flottans dieselbåtar, patrullerar i väster (B-36 är vid Kuba), och
  två amerikanska jaktubåtar har var sin ruta. Stabens telegram handlar om Norge: beredskapen höjs den 28 oktober kl 18,
  och huvudstyrkan för Nordnorge lämnar Skottland strax efter midnatt.
- **Svansen är oförändrad.** Dess hav (`area.NORSKA_SVANSEN`) är mitten av världens. Världens botten och kort är samma
  fasta kort (`chart_seed` 1960) med origo utanför det (`AreaDef.window` med negativt origo), så ryggen och slätten
  fortsätter.
- **Beslut 11:s steg (1) och (2)** för Norska havet gjordes redan i 7.3. Det här är steg (3).
- **Var:** `area.NORSKA`; `area.PatrolDef.leash_nm` och `hunt_from_base` (öppet hav: ingen gräns för en jakt, och
  jaktgruppen efter en pejling är redan till sjöss); `area.Crisis.text` (områdets egna telegram); `area.SubPatrol.name` som
  den sovjetiska båtens namn (`FoxtrotAI.name`, `HeldNews.name`; äldre sparfiler säger B-36);
  `varld.NORSKA_WORLD_ORDER`, `WORLD_SCENARIOS["norska-varld"]` och sluttexten ("förlorad i Norska havet").
  `kalibrering/varld.py` och `matning_ci.py` tar `scenario=norska-varld`. Testerna: `tests/test_norska_varld.py`.
- **Mätt** i Actions (24 h, frön 1–8), bredvid Karibien efter 7.3:
  - ja: förlorad 0 av 8 (Karibien 2). Jagad 32 % av tiden (33), 29 % av tiden i luckor över 30 min (30).
  - verktyg: förlorad 0 av 8 (2). Jagad 40 % (44), 26 % i luckor över 30 min (15).
  - passiv: förlorad 3 av 8 (0): båten utan kapten går rakt fram genom konvojernas och jagarnas vatten.
  - `kontroll.py` och fingeravtrycket: som förut, i alla scenarier.
  - Tre båtar i samma hav i 10 h med världsoraklets regler (frön 1–3): inga fel ur sanningen, bara sonars upprepade
    "Aktiv sonar" när flera jagare pingar samtidigt, som också finns i Karibien.

## 2026-12-21 – 7.3 rättad efter granskningen: fiskeflottan i kvadrat 7, navigatörens "klar" i fast ordning

- **Fiskeflottan i kuba och kuba-kort dras ur fröet igen.** Den seedades med `seabed.base`, som är en konstant sedan
  kvadrat 7 är ett utsnitt ur Karibiens fasta kort (7.3 (2)): samma fyra fartyg på samma ställen i varje spel, och FV2 på
  2 668 m, eftersom banken bara är kanten i nordost (~5 % av kvadraten) och 30 försök i hela rutan inte räckte. Nu dras
  flottan ur botten-strömmen (sist, så att inget annat flyttas) i rutan 12–19,5 nm där kanten ligger
  (`kuba.FLEET_BOX_NM`); alla trålare på 40–250 m i 40 av 40 frön. Spaningstrålaren som jagaren skuggar ligger därmed
  olika i varje spel, som före 7.3.
- **Navigatörens "klar" kommer i fast ordning** (kurs, fart, djup; `navigation.station.PENDING_ORDER`). `_pending` är
  en mängd och itererades i hashordning, så när två order blev klara i samma sekund följde ordningen
  `PYTHONHASHSEED`: fingeravtrycket skilde mellan processer (ovning-kort frö 0, t = 1227), och 7.3 (1) tog en sådan
  skillnad för slump. Fanns före 7.3. Fingeravtrycket med `PYTHONHASHSEED` 7 och 11 är nu lika i alla scenarier.
- **krig-kort har bara mittgrundet.** Kvadrat 14:s berg ligger utanför den korta variantens 20 nm (hav.md rättad; inget
  i spelet ändrat).
- **Var:** `scenario/kuba.py`, `stations/navigation/station.py`. Testerna: `tests/test_area.py` (flottan olika i varje
  frö och på banken), `tests/test_nav_done_order.py`.
- **Mätt** (`kontroll.py`, alla scenarier, frön 0–7 och 0–15): som baslinjen; kuba ja 8 av 8 patrullen slut, kuba-kort
  ja rapporterad 4, missad 2, patrullen slut 2 av 8, som förut. Baslinjen är inte omsparad.

## 2026-12-21 – Utsikten sist i Tab-ordningen

Efter översikten (Ö1–Ö6) förstorade Tab bara panelerna, och bryggan och periskopet nåddes bara med ordet `utsikt`
(`brygga`). Tills R1 gör utsikten till tornet (↑ från centralen) går Tab efter ubåten till utsikten och sedan
tillbaka till översikten (`web/client/src/vyer/vy.ts`, `tabOrdning`; raden när kaptenen tar befälet säger det).
Hytten och loggboken nås som förut med sina ord.

## 2026-12-21 – 7.3 (2): Karibiens fasta kort, delat av kvadraterna och världen

- **I spel:** Karibien har ett fast kort, samma botten och sjökort i varje spel och i världspatrullen
  (`area.KARIBIEN.chart_seed` 1942, `seabed.karibien_seabed`, 60 × 60 nm). Det är byggt efter världens platser:
  västra banken med fiskeläget och ankarplatsen vid kanten, bankkanten i nordostra hörnet, mittgrundet, djupt längs Kuba,
  ett berg i varje kvadrat och fyra vrak från 1942. Kvadrat 7 (kuba), kvadrat 12 (konvojen) och kvadrat 14
  (krigspatrullen, den korta varianten 20 nm av den) är utsnitt ur det, med origo 40,40, 12,36 respektive 28,14. Förut
  drogs en bank längs västra eller östra sidan om i varje spel. Nu ligger fiskebåtarna i kvadrat 7 på bankkanten i
  nordost, och kvadraterna 12 och 14 är djuphav med ett berg (14 också mittgrundet; krig-kort har bara
  mittgrundet). Kvadraternas platser för solen och
  månen är utsnittens mitt (kvadrat 7 24,5 ⇒ 22,8° N, gryningen ~2 min senare). Norska havet (svansen) har ett eget
  fast kort (`chart_seed` 1960). Trafiken, vädret och dramat dras som förut ur spelets frö.
- **Bankerna är smala med avsikt.** Över en bank på 150–250 m kommer båten inte under jagarnas laddningar. Med västra
  banken 16 nm bred och en kustbank 10 nm längs Kuba förlorade verktygsboten i världen 2 ⇒ 5 av 8, alla över bankerna;
  med 11 och 5 nm fortfarande 5 av 8. Nu är västra banken 6,5–7,5 nm (som förr den enda banken, ~5 nm) och längs Kuba
  är det djupt (Gamla Bahamakanalen).
- **Var:** `seabed.karibien_seabed`, `Seabed.window` och `shifted` i bankerna, bergen, ryggen och rännan;
  `AreaDef.window` (utsnittet ur ett annat områdes fasta kort) och `seabed_last` (Karibiens botten dras sist i världen,
  som förut); `scenario/varld.py`. Testerna: `tests/test_area.py` (samma kort i alla frön och varianter, kvadraterna lika
  med världen på samma ställe) och `tests/test_seabed.py` (utsnittet). Klientens fixturer och bildreferenserna för
  kuba-kort och konvoj-kort är omtagna.
- **Mätt** (`kontroll.py`, frön 0–7, konvojerna och krig-kort 0–15): kuba, konvojerna, krig-kort och svansen-kort samma
  utfall. kuba-kort ja rapporterad 5 ⇒ 4 av 8, med 16 frön 6 ⇒ 6. krig ja förlorad 2 ⇒ 0 av 8, med 16 frön 3 ⇒ 1 (frö 6
  sänktes förut på banken, 127 m; kvadrat 14 har ingen bank). Världen i Actions (`varld.py`, 24 h, frön 1–8, före ⇒
  efter): ja förlorad 2 ⇒ 2, verktyg 2 ⇒ 2, luckor över 30 min 28 ⇒ 30 % och 17 ⇒ 15 %. Baslinjen är sparad för de åtta
  scenarierna.

## 2026-12-21 – 7.3 (1): Karibiens kvadrater och Norska havet som områden

- **I spel:** inget. Scenarierna i Karibien och Norska havet bygger sitt hav ur områden (beslut 11 steg 1), som Clyde
  och Barents: `area.KVADRAT7` (kuba, den 24 oktober: platsen, vädret med prognosen "tilltagande till 4", regnet,
  trafiken och flyget från Key West, botten och kortet), `area.KVADRAT12` (konvojen, den 28: hård vind, samma trafik
  och flyg), `area.KARIBIEN_KRIG` (kvadrat 14, krigspatrullen, som nu också har sin botten) och `area.NORSKA`
  (svansen: natten, havsbruset 60 dB, strömmen 0,3 kn mot 30°, djuphavet med en rygg). Scenarierna har bara dramat.
- **Var:** `sim/area.py` (de fyra områdena, `KUBA_TRAFFIC` och `KUBA_AIR` flyttade hit, `AreaDef.weather_later`,
  `make_seabed(rng, size_nm, start)`: Karibiens botten håller berget borta från startplatsen), `seabed.AREA_SEABEDS`
  ("kuba"), `scenario/kuba.py`, `konvoj.py`, `krig.py` och `svansen.py`. Jagad och sundet är orörda. Testet står i
  `tests/test_area.py`.
- **Mätt:** Fröets dragningar sker i samma ordning som förut, och fingeravtrycket är oförändrat.

## 2026-12-21 – 7.2 (3), rättat: T-3 är inte Nord-7, och Nord-7 är inget mål i världen

- **I spel (`barents-varld`):** Sonar klassar den amerikanska isön T-3 som "dieselgenerator, främmande isstation", inte
  som drivstationen. Förut tog navigatören den för Nord-7: "kurs mot drivstationen" styrde mot T-3, och nära den sa han
  "Vi är vid Nord-7. Föreslår ytläge." Navigatören föreslår inte längre att gå till Nord-7 i världen (förut efter 5 s
  och sedan var 15:e minut, och ja-boten drog båten dit), och inte stopp eller ytläge vid den, om inte kaptenen själv
  beordrat `drivstationen`. Arktis och duellerna är oförändrade (fingeravtrycket).
- **Ett hav som lever en vecka** (flera båtar, `SEA_S`): stationerna driver 0,25 kn (inte en halv sjömil i timmen,
  som kommentaren sa) och är ute ur området efter ~72 h. En station som drivit ut läggs ut igen där den började, och en
  båt som går in senare får dem i ordern där de ligger då.
- **Var:** `arctic.ForeignStation` (`Vessel.sonar_kind`, `sonar._CLASS_STAGES["foreign_station"]`, ryskan i
  `russian.CLASS_RU`; `Knowledge.benign` räknar "isstation"), `arctic.IceCamps` (spawnern), `area.IceCamp`
  (`AreaDef.stations`), `scenario/varld.py` (`_camp_positions`, `renewed_boat`), `navigation/ice.py`
  (`station_task`: `near_station` och `station_go`). Testerna i `tests/test_barents_varld.py`, ett per fel; det
  långsamma testet prövar nu att båten inte fastnat (tid mot isen, rörelse sista timmen) i stället för avståndet till
  en station, och driften prövas i världen, inte ur konstanterna.
- **Mätt** i Actions (`varld.py scenario=barents-varld`, 24 h, frön 1–8): alla 8 patrullerar med alla tre botarna.
  Ja-boten får sitt första förslag efter 10 min (förut "gå till Nord-7" efter 5 s). Jaktubåten följde den 15 gånger
  (förut 2: båten drogs mot Nord-7 i väster, utanför jaktubåtens ruta), sköt aldrig; beredskapen högst 1,9 (1,5), 63 %
  av tiden i luckor över 30 min (68 %). `kontroll.py` som baslinjen.

## 2026-12-21 – 7.2 (3): Barents i världen, packisen i Nord-3

- **I spel:** Packisen i Nord-3 är världens tredje område, `barents-varld`, **i fred** den 24 oktober. Det finns
  ännu inte i menyn eller på servern. Havet är Nord-3:s: det fasta kortet, packisen som driver, isens ljudprofil och
  polarnatten. Drivstationerna Nord-7 och T-3 driver med isen. En amerikansk jaktubåt patrullerar kring T-3 efter
  kalendern. Ordern säger: spana under isen, oupptäckt, och sänd bara från vakar och råkar.
- **Beredskapen under isen:** Under isen finns inga jagare och inget flyg. Efter en pejling eller en sänkning leder
  fienden i stället den närmaste jaktubåten till sin bild av platsen. Den söker där så länge beredskapen säger och går
  sedan tillbaka till sin ruta. Finns ingen jaktubåt i området kommer en in. Stabens telegram talar om ubåtar under
  isen.
- **Navigatören:** Under isen och grundare än kölarna föreslår han vägen ut på 60 m ("Djup 60, under kölarna"). Förut
  föreslog han vägen ut på turbinen i 8 knop på periskopdjup, och båten gick in i en isköl.
- **Var:**
  - `area.NORD3`: `subs`, `stations`, `places`, `start_box`.
  - `campaign.WorldTheatre`: `under_ice`, `_sub_search`, `SubSearch`, `_sub_searches_done`, `ICE_NOTICES`;
    `_patrol` skickar inga jagare under isen.
  - `scenario/varld.py`: `ICE_WORLD_ORDER`, isen och drivstationerna, `WORLD_SCENARIOS["barents-varld"]`.
  - `navigation/exit_route.py`: `exit_depth`.
  - `kalibrering/varld.py` och `matning_ci.py` tar `scenario=barents-varld`. Verktygsboten går inte till
    periskopdjup under isen, och jaktubåtarnas sökningar räknas som jaktgrupper.
  - Testerna står i `tests/test_barents_varld.py`.
- **Mätt** i Actions (`varld.py scenario=barents-varld`, 24 h, frön 1–8):
  - ja: 8 patrullerar. 18 pejlingar och lika många sökningar med jaktubåten; den följde 2 gånger och sköt aldrig.
    Beredskapen högst 1,5. Lucka i median 8 min, 68 % av tiden i luckor över 30 min.
  - verktyg: 8 patrullerar (före rättelserna förlorades 3 av 8 efter 12–14 h: skrovet brast efter upprepade kollisioner
    med iskölar på periskopdjup).
  - passiv: 8 patrullerar; jaktubåten följde 4 gånger och bröt alla.
  - Scenarierna är oförändrade (fingeravtrycket), och så är Karibien och Clyde.

## 2026-12-21 – 7.2 (2): Barents fasta kort

- **I spel:** Kolafjorden och Nord-3 har var sitt fasta kort, med samma botten, land och sjökort i varje spel och i
  världen. De dras ur områdets eget frö (`AreaDef.chart_seed`, 1952 för Kolafjorden och 1962 för Nord-3), inte ur
  spelets. Förut drogs fjordens läge, böj, holmar och djup om i varje övning. Nu är fjorden en som ligger nära mitten av
  det som drogs. Den är nästan rak ut från Poljarnyj, så bryggan ser fartyget som möter oss redan från kajen.
  Tidvattnet, isen, trafiken och dramat dras som förut ur spelets frö. Duellens korta hav (10 nm) är en del av Nord-3:s
  kort.
- **Var:** `area.KOLA.chart_seed` och `area.NORD3.chart_seed`. `make_seabed` bygger det fasta kortet i områdets storlek
  (cachen har nyckeln område och storlek). `tests/test_area.py` provar samma botten och kort i alla frön och varianter,
  medan tidvattnet och isen skiljer. `tests/test_massen.py` väntar in bryggans första rapporter. Klientens fixtur
  `utsikt.json` och bildreferenserna för ovning-kort på macOS är omtagna.
- **Mätt** (`kontroll.py`, frön 0–7): ovning passiv på grund 8 av 8, median 18 ⇒ 16 min; ja klar 8 av 8, 122 ⇒ 124 min;
  ovning-kort oförändrat. Arktis och duellerna har samma utfall per frö, eftersom djuphavsbotten inte når någon under
  isen. Utfallen är som i förra baslinjen, och baslinjen är sparad för de sju scenarierna.

## 2026-12-21 – 7.2 (1): Barents som område, Kolafjorden och packisen

- **I spel:** inget. Barents är två områden (beslut 11 steg 1): `area.KOLA`, Kolafjorden från Poljarnyj och
  övningsområdet utanför mynningen, och `area.NORD3`, packisen i Nord-3. Kolafjorden har platsen och klockan (UTC+3),
  havsbruset, strömmen, tidvattnet, botten och kortet (`seabed: "kola"`) och trafiken längs farleden. Nord-3 har
  polarnatten, havsbruset, strömmen, packisen (`IceDef`), isens ljudprofil (`ArcticProfile`) och botten. Scenarierna har
  bara dramat. Övningen har kajen, fartyget som möter oss, övningsområdet med bevakningsfartyget och målen. Arktis har
  stationen, den amerikanska ubåten och branden. Duellen har isön och ubåten, och dessutom sin egen klocka och isdrift
  (0,2 kn).
- **Var:** `sim/area.py` (`IceDef`, `FairwayDef`, och fälten `profile`, `current_set`, `night_visibility_nm`, `ice` och
  `fairway` i `AreaDef`; `make_seabed(rng, size_nm)` och `make_fairway_traffic`), `seabed.AREA_SEABEDS` (kola,
  arctic), `scenario/ovning.py`, `arktis.py` och `duell.py`. Testerna står i `tests/test_area.py`.
- **Mätt:** Fröets dragningar sker i samma ordning som förut, och fingeravtrycket är oförändrat.
## 2026-12-21 – Verktyg: kortbilden och snabbmätningen med dötiden

- **I spel:** Inget ändras. Det här är två utvecklarverktyg för de nya havsområdena (7.2–7.4) och för dötiden (9.2).
- **Var:**
  - `kalibrering/kortbild.py` ritar ett områdes kort som PNG ur sanningen till `logs/kortbild/`. Kortet visar land,
    djup och djupkurvor, is, leder, rutter, ankarplatser, fiskelägen, ubåtarnas rutor, krisens linjer och
    Polarisbåtarnas väg. Det visar också patrullernas baser och rutor, bevakningen, fyrarna och inträdet. Fartygen
    ritas vid start eller vid `--tid`/`--dygn`. Ett scenarios hav ritas med `--scenario`. Verktyget har inga nya
    beroenden: numpy och zlib, och ett eget typsnitt på 5 × 7 punkter.
  - `kalibrering/snabbvarld.py` kör världens mätning på ungefär en minut: 2 frön, 6 h och ja-boten.
  - `kalibrering/dotid.py` mäter dötiden: luckorna mellan händelserna per båt, i speltid och i väggtid i tid 10. Den
    räknar kontakt, order från staben, telegram, förslag, larm och rapport av vikt. `varld.py` kan ta in den i 9.2;
    hur det görs står i `kalibrering/README.md` (Snabbmätningen och dötiden).
  - Testerna står i `tests/test_kortbild.py` och `tests/test_dotid.py`.
- **Mätt:** Ja-boten, frön 1–2, 6 h. I Karibien var luckan i median 2 min, p95 14 min och längst 28 min speltid (2:46
  väggtid i tid 10). I Clyde var luckan i median 3 min, p95 18 min och längst 78 min (7:49). Utan rapporterna av vikt
  var p95 47 och 59 min.

## 2026-12-21 – 7.1 (3), rättat: Polarisbåten förtöjer, och freden kommer tillbaka efter ett skott

- **I spel:** En ingående Polarisbåt i `clyde-varld` förtöjer vid depåfartyget i Holy Loch när vägen är slut och
  ligger still. Förut gick den vidare i 10 kn, ut ur Holy Loch och ned i firthen, så länge någon båt var inom 15 nm.
  En jagare eller patrullbåt som hört ett skott i fred blir skarp som förut. En timme efter att den sista torpeden var
  i vattnet går den tillbaka till signalladdningar, om den inte har en båt. Förut var den skarp för gott, och
  bevakningen fällde skarpt mot de andra båtarna, som aldrig skjutit, långt efter att skytten kallats hem.
- **Var:** `area.Transit.moor` och `clyde.TransitAI.moor` (i klassen `False`, så att en sparad värld utan fältet läses
  som förut), `campaign.WorldTheatre._calm_down`, `_shot_t` och `PEACE_LETHAL_S`. Testerna står i
  `tests/test_clyde_varld.py`.
- **Mätt:** Scenarierna är oförändrade (fingeravtrycket); `TransitAI` i scenariot `clyde` förtöjer inte.

## 2026-12-21 – 7.1 (3): Clyde i världen

- **I spel:** Firth of Clyde är världens andra område, `clyde-varld`, **i fred**. Det finns ännu inte i menyn eller på
  servern; det beslutet väntar. Ordern säger patrullera i mynningen, lyssna efter Polarisbåtarna, rapportera och inte
  skjuta. Kalendern sänder ut en utgående Polarisbåt efter 2–4 h och sedan var 16–30 h, och en ingående efter 8–20 h.
  Staben säger dem som underrättelser, en gång per båt ("AMERIKANSK UBÅT AV TYP POLARIS … UTGÅENDE."), och ger dem
  aldrig som uppgift. Inspelningen som uppgift väntar på M9.4. Patrullerna och jaktgrupperna går ut från baserna, Holy
  Loch och söder om mynningen. De fäller signalladdningar, lyssnar i lugn och går hem till närmaste basen. I fred
  bryter jagarna en jakt efter 2 h med båten under sig. Sänker någon ett fartyg kallas bara skytten hem, och världen
  går vidare för de andra. Fartyg som förtöjt i Greenock tas bort efter 2 h. Karibien är oförändrad.
- **Var:**
  - `sim/area.py`: `Transit`, `PatrolDef` och fälten `at_war`, `transits`, `patrol`, `moored`, `places`, `start_box`,
    `start_course` och `helos` i `AreaDef`, kalenderns "transit" och `make_traffic(world=True)`.
  - `sim/campaign.py`: `_transit`, `ASSIGNABLE`, `_roe`, `_home_box`, `_gone_home`, `_send_area_patrol`, `_hunt_start`
    (krok i `theatre.py`), `adopt_guard` och `PEACE_GIVE_UP_S`.
  - `enemy.DestroyerAI.practice_counts`, `traffic.TrafficDef.moored_gone_s` och `goals.PeaceBroken` per båt.
  - `scenario/varld.py`: `WORLD_SCENARIOS` och `build_world`; rummet byggs ur områdets definition.
  - `kalibrering/varld.py` och `matning_ci.py` tar `scenario=clyde-varld`.
  - Testerna står i `tests/test_clyde_varld.py`.
- **Mätt:** `varld.py` i Actions (`matning_ci.py`, 24 h, 8 frön).
  - ja och verktyg: alla 8 patrullerar efter 24 h. Ingen förlust och inget sänkt. Det kom 19 underrättelser och
    16 telegram per dygn. Botarna sände 30–31 rapporter, alla pejlade, vilket gav lika många jaktgrupper.
  - Jakterna: ja hade 15 med anfall och verktyg 29. Båten kom undan i alla, efter i median 129 och 137 min (längst
    152 och 175 min). Båten var jagad 23 % av tiden med ja och 40 % med verktyg. Beredskapen nådde högst 1,9–2,0.
    Riktmärket för ja: luckan i median 6 min, med 40 % av tiden i luckor över 30 min.
  - passiv: 5 av 8 patrullerar. De andra 3 driver på grund med tidvattnet och tvingas upp (`forced`), som i
    scenariot, där den passiva boten går på grund i alla 16 frön.
  - Före rättelserna låg en jaktgrupp över ja-boten på botten hela natten, och handelsfartygen samlades i Greenock.
  - Karibiens tillstånd är detsamma (30 min, frön 0–3; bara de nya tomma fälten tillkommer), och fingeravtrycket är
    oförändrat.

## 2026-12-21 – 7.1 (2): Clydes fasta kort

- **I spel:** Firth of Clyde har samma botten, land, vrak och sjökort i varje spel (clyde, clyde-in och världen):
  dragna ur områdets eget frö (`AreaDef.chart_seed` 1962), inte spelets. Förut varierade djupen ±8 % och kortets små fel
  med fröet. Tidvattnet, molnen, bevakningen, fisket och trafiken dras som förut ur spelets frö. Ett fast kort är det
  som gör områdenas kort till statiska filer (M7) möjliga.
- **Var:** `area.AreaDef.chart_seed` och `make_seabed` (byggs en gång per process och delas: botten är oföränderlig);
  scenariot drar fortfarande sitt tal för botten, så att resten av fröet inte flyttas. `tests/test_area.py` (samma
  botten och kort i alla frön och båda varianterna, tidvattnet och molnen olika).
- **Mätt** (`kontroll.py --bara clyde,clyde-in`, frön 0–15): clyde passiv på grund 16 som förut (142 min); ja klar
  3 ⇒ 2, missad inspelning 12 ⇒ 14, tiden ute 1 ⇒ 0; clyde-in passiv tiden ute 16 som förut; ja inspelad 12 ⇒ 14.
  "Som förra baslinjen" (inom bruset); baslinjen sparad för de två. `kalibrering/clyde.py` (frön 1–16): clyde-in ja
  inspelad 12 ⇒ 14, verktyg 13 ⇒ 15, besticksfel vid slutet i medel 0,80 ⇒ 0,77 nm; clyde ja klar 3 ⇒ 2, verktyg 4 ⇒ 2,
  besticksfel ja 0,16 ⇒ 0,22 nm (högst 0,36 ⇒ 0,53), verktyg 0,19 ⇒ 0,20. Övriga scenarier oförändrade (fingeravtrycket).

## 2026-12-21 – 7.1 (1): Firth of Clyde som område

- **I spel:** inget. Clydes hav är ett område (`area.CLYDE`, beslut 11 steg 1): platsen och klockan, havsbruset,
  tidvattnet, molnen, botten och sjökortet, fyrarna, bevakningen (hydrofonlinjen och patrullbåtarna), fiskebåtarna
  och trafiken med färjan. Scenariot (`scenario/clyde.py`) håller bara dramat: Polarisbåten och när den går, vår
  plats, målen, ordern och sambandet.
- **Var:** `sim/area.py` (`TideDef`, `CloudDef`, `GuardDef`, `TrawlDef`; `AreaDef` har fått fälten för kustområden,
  `environment(clock_start, …)`, `make_seabed`, `make_traffic`; `weather` och `air` kan vara None), `seabed.AREA_SEABEDS`.
  `tests/test_area.py` (Clyde bygger sitt hav ur området).
- **Mätt:** fröets dragningar i samma ordning som förut: hela tillståndet (`Game.to_state`) vid start och efter 10 min
  är detsamma i clyde och clyde-in, 12 frön var; fingeravtrycket oförändrat.
## 2026-12-21 – README på engelska, MIT-licens och förhandsbild för länkar (synligheten på GitHub)

- **I spel:** inget ändras. Spelets sida har nu en beskrivning och Open Graph-/Twitter-taggar på engelska
  (`web/client/index.html`), så att en länk till spelet visar titel, en rad och en bild; bilden
  `social-preview.png` (1280×640) byggs med till Pages av `web/client/bygg.mjs`. `<title>` är fortfarande `K-114`.
- **Bilderna utåt neutrala** (kaptenens beslut 2026-12-21, kriget i Ukraina): förhandsbilden visar instrumentbandet och
  vattenfallet ur översikten (konvoj-kort, frö 5, på väg ned med roder) under titeln K-114 och "Real-time submarine
  simulator · Cold War, 1962", i mörka färger; ingen stjärna, stämpel eller kyrillisk text. README:s skärmbilder är
  översikten och sonarrummet (`docs/bilder/sonar.png` i stället för menyn, som har stämpeln och den röda stjärnan), med
  panelernas ryska rubriker dolda i bilden. `og:title` säger inte "Soviet".
- **README:** den svenska README ligger oförändrad i `README.sv.md` (med en rad under "Om spelet": spelet är en
  historisk simulering och hyllar inte Sovjetunionen eller dagens ryska stat). `README.md` är en kortare engelsk
  skylt: spela i webbläsaren, skärmbilder (`docs/bilder/oversikt.png`, `docs/bilder/sonar.png`), vad spelet är, världen
  och uppdragen, hur det är byggt, Development och licensen. Spelet är fortfarande på svenska; engelskan (E1–E5) står
  kvar i `docs/ENGELSKA.md`. Det här är README-delen av E6; Spela och handboken på engelska kommer med E5–E6.
- **Licensen:** `LICENSE`, MIT, "Copyright (c) 2026 Thohig".
- **Repots förhandsbild:** `docs/bilder/social-preview.png` laddas upp för hand under Settings › Social preview (går
  inte via API).
- **Tester:** `tests/test_gamla_webben_borta.py` läser den svenska README ur `README.sv.md` och prövar den engelska
  (Pages-länken, inget `uv run` före Development, bilderna och licensen); `tests/test_bygg.py` och e2e
  (`flytt.spec.ts`) prövar att förhandsbilden finns i bygget.
## 2026-12-21 – Testerna i Actions: uppdragen i en webbläsare utanför main

- **I spel:** inget. Proven per uppdrag i workern (`@uppdrag`, `web/client/e2e/uppdrag.spec.ts`, 24 uppdrag) går i
  Firefox och WebKit bara vid push till main, i en ny nattlig körning (03.00 UTC, main) och när de begärs
  (`tests/ci.py alla=1`, inför en utläggning); vid `tests/ci.py` och pull request bara i Chromium. Resten av e2e går som
  förut i alla tre. Pages väntar som förut på testerna för en push till main, som alltid kör alla tre.
- **Var:** `.github/workflows/tester.yml` (`schedule`, indata `alla`, `E2E_UPPDRAG` i e2e-steget, `--grep-invert
  @uppdrag` i Firefox/WebKit; `concurrency` per händelse, så att natten aldrig avbryter en push till main som
  `pages.yml` väntar på; `setup-uv` med `cache-dependency-glob: uv.lock` och `cache-python`), `tests/ci.py` (`alla=1`).
- **Mätt** (jobbens tid, min): före (push till main och en `ci.py`) e2e chromium 11,4/11,8, firefox 11,8/11,6, webkit
  11,6/12,0, pytest 5,6–11,1. Efter (två `ci.py namn=snabbare`) firefox 1,2/1,3, webkit 1,5/20,2 (andra gången tog
  installationen av WebKits paket 19 min, löparens nät), chromium 11,9/11,6, pytest 5,0–8,1 och 7,5–9,5. Ungefär
  21 löparminuter mindre per körning; väggtiden är som förut ~12 min, eftersom Chromium med uppdragen sätter den.
  Cachen gav inget mätbart: uv:s cache var redan på (`enable-cache`), och uv, Python och `uv sync` tog 2–5 s före
  och 2–7 s efter (andra körningen: träff i cachen för både paketen och Python). pytest-jobbens spridning är
  testerna själva (delen och löparen), inte installationen. Andra körningen föll på ett tidsberoende servertest
  (`test_omraden.py::test_the_lobby_starts_an_area_process_and_closes_it_when_the_last_boat_goes`, går igenom lokalt).
- **Chromium i två jobb** (samma dag): `e2e (chromium 1/2)` kör första halvan av `@uppdrag`,
  `e2e (chromium 2/2)` andra halvan och allt utom `@uppdrag` (Playwrights `--shard`; `uppdrag.spec.ts` går parallellt,
  så de delas ett och ett, 12 och 12). Bygget till Pages går i del 1. Det längsta provet (övningen till slutrapporten,
  ~6 min) står nu först i filen: sist gick det ensamt efter de andra (första försöket: del 2 8,7 min, del 1 3,6). Efter:
  chromium 1/2 6,9 min (provet 6,2), 2/2 4,5, firefox 1,1, webkit 1,4. Körningen (`ci.py`) 12 min 26 s ⇒ 8 min 59 s;
  nu sätter pytest-jobben väggtiden (7–9 min). Fyra delar i pytest provades (6,1–8,6 min mot 7,3–8,8, fler
  löparminuter): de långa testerna själva sätter tiden, så tre delar som förut. Nästa steg där är att dela upp de
  längsta testerna.
- **Testet som föll:** `test_omraden.py::test_the_lobby_starts_an_area_process_and_closes_it_when_the_last_boat_goes`
  väntade på 60 spelsekunder i tid 10 inom 20 s. Lobbyn drar havets frö ur slumpen, och i ~4 % av haven (5 av 120
  lokalt) hör sonar en pingande jagare under den första minuten: den nya kontakten och maskins förslag om smygmotorn
  sätter takten till 1, och 60 s hanns inte. Inget fel i servern; testet väntar nu på 15 spelsekunder (30 s), som
  hinns också i takt 1. 60 gånger med `-n 4` bredvid nätets och områdenas tester: alla gick igenom.
- **Kvar:** uppdragen blir färre i steg 7.6 (gjort: fyra).

## 2026-12-21 – T1: plottet snabbare, varmstart

- **I spel:** inget som syns. Plottlaget räknar varje lösning från spårets förra lösning på samma ben (framräknad till
  den senaste bäringen) i stället för att söka från sju startavstånd varje gång; bara när den inte konvergerar, passar
  sämre än normaliserad chi² 2 (`tma.WARM_MAX_FIT`, målet har troligen girat) eller hamnar orimligt (fart > 35 kn,
  avstånd utanför 0,5–28 nm) söks som förut. Efter en omstart (`tma_from_t`) börjar det alltid från början.
  Brytpunktstestet börjar från samma lösning, och dess två ben från den raka. Plottet tittar aldrig i sanningen;
  kvaliteten härleds som förut ur kovariansen.
- **Var:** `sim/tma.py` (`_warm_fit`, `solve(warm=…)`, `maneuver_statistic(warm=…)`; varmstarten är en del av cachens
  nyckel, så att samma indata alltid ger samma svar också efter en laddning), `Knowledge.resolve`,
  `PlotTeam._target_turned`. `tests/test_tma.py` (samma lösning som kallstarten över 8 frön, återfall från en dålig
  varmstart, samma svar efter en tömd cache, brytpunktstestet ser giren men inte en rak kurs).
- **Mätt:** plottet mot sanningen (`tma_kvalitet.py`, ja-boten, övning/kuba/konvoj-kort/sundet/krig-kort, 16 frön):
  goda grovt fel 4,8 ⇒ 4,7 %, > 3σ 5,6 % som förut, säkra 430 ⇒ 435 med grovt fel 0,7 % som förut. Tid per spelsekund
  och båt (`profil.py`, frö 1): konvoj-kort 1,45 ⇒ 1,18 ms (TMA 0,68 ⇒ 0,41), krig-kort 1,00 ⇒ 0,94 (TMA 0,24 ⇒ 0,17),
  karibien med 8 båtar 1,29 ⇒ 1,28 (TMA 0,059 ⇒ 0,045; där är det paketen och sonarens svep). Fingeravtrycket flyttar
  (sista decimalen), `kontroll.py` som baslinjen.
- **Inte gjort, och varför:** glesare omräkning (högst var 20:e s) och brytpunktstestet vid behov. Plottet räknar redan om
  var 30:e s (`PLOT_INTERVAL`), inte vid varje ny bäring, och brytpunktstestet går bara med omräkningen; efter
  varmstarten är det ~9 % av TMA i konvoj-kort, så att glesa ut det skulle fördröja manöverlarmen för någon procent.
- **Baslinjen och världen:** `kontroll.py --spara` efter varmstarten (som förra baslinjen; konvoj-kort ja missad konvoj
  3 ⇒ 2 av 16, frö 9, krig-kort ja klar 6 ⇒ 5 av 16, frö 13: varmstartens sista decimal, inom bruset). Världens
  riktmärke i Actions (`matning_ci.py 24 passiv,ja,verktyg 8`, `t1-fore` på f8d683d ⇒ `t1-efter` på 7660bd7): rapporten
  tecken för tecken samma (ja 28 % i luckor > 30 min, vägd 24 min; verktyg 17 %, 12 min; utfallen desamma).

## 2026-12-21 – H1: granskningens rättelser (radions stängning, slutrapportens skador, baslinjen)

- **Radion (H1 (3)):** fick stängningsförslaget om periskopdjup inte ges (navigatörens nej 2 min efter kaptenens order
  nedåt, sonars nej medan bandet går, vakthavandes när radarn ser masterna, eller ett redan stående förslag) sa radion
  "vi är uppe, sänd rapport, så går den" på djupet och teg sedan. Nu försöker den igen varje sekund så länge mer än
  1 min är kvar (`CLOSING_RETRY_LEFT_S`) och säger sist "vi behöver periskopdjup och sedan sänd rapport" (`held`, rysk
  fras). `tests/test_report.py`.
- **Slutrapporten (H1 (5)):** raden Skador räknade bara seriens första skada, inte de på raden "Fler skador!"
  (`damage.more`); `Logbook` räknar nu skadorna (`data["count"]`). `tests/test_damage.py`.
- **Baslinjen:** `kalibrering/baslinje.json` sparad efter H1 (3) (kuba-kort ja rapporterad 3 ⇒ 5 av 8), så att
  söndagens `kontroll.py` inte faller på den medvetna flytten.

## 2026-12-21 – H1 (6) och (7): helikopterns dopp, stampvinkelns slammer

- **I spel:** sonar säger helikopterns dopp (`sonar.dip`) med hela förklaringen och som larm bara vid första doppet
  (eller efter 15 min utan dopp, `DIP_FRESH_S`), och som larm igen när den flyttat > 15° i bäring (`DIP_NEW_DEG`) eller
  blivit mycket stark; annars en kort rad, "Helikoptern doppar igen, bäring …", som är rutin för talet
  (`data["routine"]`). Rysk fras för den korta raden. Gäller scenarierna och världen.
- **Varför:** handprovet 2026-12-20: 7–10 larm per helikopter med samma långa mening, var ~6:e min i 45–60 min.
- **Mätt:** kuba 0–7 (`skytt.py ja`): 56 dopp, alla larm ⇒ 9 larm och 47 korta; världen (`varldsorakel.py båtar=3
  timmar=6 frön=1-3 bot=ja`): 98 larm ⇒ 17 larm och 74 korta; utfallen oförändrade. `tests/test_helo.py`.
- **Stampvinkeln (7):** CLAUDE.md (Kalibrering) och `docs/system/besattning.md` säger nu ärligt att slammret "som jagare
  pejlar" i praktiken nästan aldrig hörs: jagaren som har oss anfaller i full fart och är döv av sitt eget brus
  (handprovet: 1 av 233 slammer med en lyssnande jagare hördes, median −20 dB på 1,4 nm, skrovknaket 0 av 1134).
  Nivåerna är oförändrade: stämning, inte en risk.

## 2026-12-21 – H1 (5): skadekontrollen – ett mönster sjunkbomber, en replik

- **I spel:** skadorna ur samma mönster sjunkbomber sägs som en replik: den första genast (`damage`, haverilarmet),
  de som kommer inom 10 s efter den samlas och sägs på en rad efteråt (`damage.more`, "Fler skador!": den svåraste
  graden, avdelningarna, komponenterna, läckan; `EngineeringStation`, `DAMAGE_MERGE_S`). Det sänkta provdjupet
  (`dc.test_depth`) sägs först 15 s efter seriens senaste skada (`TEST_DEPTH_QUIET_S`), alltså en gång med det sista
  värdet. Gäller alla jakter, i scenarierna och i världen.
- **Varför:** handprovet 2026-12-20 (jagad, nej-boten): 2–7 skadelarm ur samma mönster, 12 skaderelaterade repliker
  på en minut, provdjupet sagt mitt i serien och igen efter den.
- **Mätt** (`skytt.py nej|ja jagad,jagad-kort 0-7 240`, 16 spel var): nej-boten `damage` 132 ⇒ 87 + 30 `damage.more`,
  `dc.test_depth` 105 ⇒ 80; ja-boten 15 ⇒ 10 + 2, 12 ⇒ 9; utfallen oförändrade. `kontroll.py` i
  `kalibrering/README.md`. `tests/test_damage.py`.

## 2026-12-21 – H1 (4): talnivån – plottets manöver larm bara för hot, mellanstegen rutin

- **I spel:** plottets "har troligen ändrat kurs" (`plot.maneuver`) är larm bara när kontakten kan jaga oss (jagare,
  patrullbåt, ubåt i undervattensläge: `knowledge.hunter_class`, ur sonars klassning i vilket steg som helst), annars en
  vanlig rapport (och sänker inte tidskomprimeringen). Konvojens sicksack (`plot.convoy.turn`) är rutin
  (`ROUTINE_TYPES`), och en station kan märka en enskild rapport som rutin (`data["routine"]`, `phrases.speech_rank`):
  plottets bättre lösning utom säker, och sonars klassning i mellanstegen ("ytfartyg", "troligt handelsfartyg"), båda
  utom för ett fartyg som kan jaga oss. Loggen har allt som förut; det som ändrats är vad `tal viktigt` läser upp.
- **Mätt** (`talniva.py <scenario> 4 --typer`, repliker/h på nivån viktigt, före ⇒ efter): kuba-kort 91 ⇒ 87,
  konvoj-kort 124 ⇒ 115, jagad-kort 95 ⇒ 90, duell-kort 114 ⇒ 112, clyde-in 61 ⇒ 54, världen (karibien) 51 ⇒ 47. I
  konvoj-kort `plot.improved` 2117 ⇒ 1044 tecken, `plot.convoy.turn` 1845 ⇒ 0, `plot.maneuver` 2683 ⇒ 2289 (det som är
  kvar är eskortens jagare). `kontroll.py` i `kalibrering/README.md`. `tests/test_speech_level.py`.

## 2026-12-21 – H1 (3): radion – stängningen blir ett förslag när bara en dålig lösning håller oss nere

- **I spel:** när ordern kräver en rapport och fönstret stänger om 5 min, och det enda som håller oss på djupet är en
  dålig lösning på ett örlogsfartyg (inte jagade, inget anfall eller flyg, inget hot med lösning ≥ osäker inom 5 nm,
  inget örlogsfartyg tappat nyss utan lösning eller med en som duger), är `radio.closing` ett förslag om periskopdjup
  ("lösningen är dålig, men tiden går ut"), och uppe föreslår radion sändningen trots den dåliga lösningen. Ett
  örlogsfartyg som tappats med bara en dålig lösning räknas som den dåliga lösningen (`_only_poor_holds`,
  `_threat_lost(sure_only=True)`): i handprovets frön var det så väntan höll. `radio.clear` ("föreslår periskopdjup")
  sägs en gång till efter 2 min om det inte besvarats (`CLEAR_REPEAT_S`, `_clear_watch`): ett annat förslag tog dess
  plats, eller kaptenen teg; ja eller nej avslutar. Gäller scenariernas fönster och världens sambandstider.
- **Varför:** handprovet 2026-12-20 i kuba-kort: 3 av 16 rapporter missades på en jagare som plottet kallade "kanske
  4,7–5,6 nm" och som var 8–9 nm bort vid stängningen, och i frö 3 kom radions förslag och plottets ben samma sekund och
  radions försvann.
- **Mätt:** kuba-kort 0–15 (ja): rapporterad 4 ⇒ 6 av 16 (frö 3 med det upprepade förslaget, frö 4 med stängningens; i
  12 och 15 tog flygradarn oss ned igen), konvoj-kort 0–15 oförändrat; världen (`varldsorakel.py båtar=3 timmar=6
  frön=1-3`): samma larm före och efter, ett stängningsförslag. `kontroll.py`: kuba-kort ja rapporterad 3 ⇒ 5 av 8.
  `tests/test_report.py`.
- **Oraklet:** `upprepar` (H1 (1)) räknar per kontakt som beteckningen, telegrammets nummer eller bäringen i 30°-steg:
  i världen hörs flera okända pingare på en gång ("Någon söker" i fyra bäringar på 10 s, `tests/test_varldsorakel.py`).

## 2026-12-21 – H1 (2): bandet – ingen förföljelse efter "hinner inte ikapp", inga master medan bandet går

- **I spel:** efter "vi hinner inte ikapp" (`sonar.record.outrun`) föreslår sonar ingen förföljelse mot bäringen
  ("kurs mot den, fart 5", också mot den sista bäringen akterut) så länge plottet saknar en lösning ≥ osäker, i 15 min;
  med en lösning räknar avskärningen som förut. Medan bandet går (gott ljud de senaste 60 s, högst 10 min från att det
  började) säger sonar nej till förslag om periskopdjup och fix (`RecordingMixin.vetoes`, `_taping`): navigatören
  föreslår bottenfix eller väntar, och radions förslag att gå upp väntar. Gäller allt sonar spelar in, i scenarierna och
  i världen; väntläget vid farleden i hela Clyde hör till Clydes uppdrag i världen (planens 9.4).
- **Varför:** handprovet 2026-12-20 i clyde-in: 8 förslag "kurs mot den" i 3 av 16 spel medan avståndet växte 0,2–0,4
  nm per 5 min, och navigatörens fix vid 22 min drev oss upp till radarn och under skiktet mitt i bandet (frö 15: 8 av
  10 min på bandet).
- **Mätt:** `kontroll.py` som baslinjen, fingeravtrycket oförändrat; clyde-in 0–15 med ja-boten: bandet 12 av 16 före
  och efter, förföljelse efter outrun 5 ⇒ 1, fix medan bandet gick 2 ⇒ 1 (`kalibrering/README.md`).
  `tests/test_clyde.py`.

## 2026-12-21 – H1 (1): länsningen med hysteres, oraklet larmar för upprepningar

Första rättelsen efter handproven 2026-12-20 (underlaget i `kalibrering/README.md`, Siffrorna).
- **I spel:** när faran (8 t i tystnad, 15 t efter `läns stopp`) startat länspumparna går de nu tills vattnet är nere
  under 6 t respektive 13 t (`BILGE_HUSH_RESUME_T`, `BILGE_HOLD_RESUME_T`), och "farligt mycket vatten"
  (`dc.bilge.danger`) sägs en gång per tillfälle. Förut stannade pumparna strax under 8 t, startade igen, och larmet
  kom var 2–4:e s: 206 gånger på 10 min i jagad med en kapten som sa nej till länsningen, och pumparna (124 dB) slogs
  av och på i samma takt. `DamageControlStation._bilge`, `_danger_pumping`.
- **Buggjakten:** oraklet larmar `upprepar` när samma rapporttyp (om samma kontakt) kommer 4 gånger på 60 s, utom det
  som följer händelser en och en (`REPEAT_OK`); skytten har läget `nej` (nej på varje förslag), som hittar sådant.
- **Mätt:** `kontroll.py` som baslinjen, fingeravtrycket oförändrat; nej-boten i jagad frö 4 och 9 och jagad-kort frö 7:
  `dc.bilge.danger` 93/207/93 ⇒ 1/1/1. `tests/test_damage.py`, `tests/test_orakel.py`.

## 2026-12-21 – A3 rättat: den som tiger räknas mot den som håller havet, spärren kortas aldrig, bara overksamheten utan väntan

Granskningen av A3 hittade fyra fel; ett test för vart och ett (`tests/test_mot_sabotage.py`). Fingeravtrycket orört
(bara rummet i `sim/net.py` och lobbyn).
- **Lyftet uteblev när de andra tiger:** de som inte gett en order på 5 min föll ur både takten och jämförelsen, så en
  kapten som höll tid 1 med en order var 4:e minut höll havet för gott mot en ärlig kapten som bett om tid 10 och sedan
  väntade ut överfarten. Nu räknas den som tiger inte när takten bestäms (han håller inte havet nere), men hans önskan
  räknas mot den som håller det: lyftet till tid 5 efter 10 min som planen säger (`Room._live`, `_judge`). Och ett larm
  som sänker båtens takt räknas som en order (`Seat.scale_seen`): en jagad kapten som tiger räknas 5 min efter larmet,
  inte 5 min efter sin senaste order.
- **Den automatiska spärren kortade administratörens:** andra hemkallelsen på ett dygn ersatte en längre spärr satt
  med `k114-admin` (samma hashbörjan) med ett dygn och dygnets skäl. Nu läses listan först, och en spärr som räcker
  minst lika länge står kvar (`Server._recalled`).
- **Varje fel från området tog bort väntan:** sedan A3 gav alla fel som området stänger med (också «felaktigt
  meddelande» och havets slut) utloggning utan väntan. Nu bara `IDLE_LEFT`, och markeringen tas alltid bort när
  anslutningen slutar (förut blev den kvar om anslutningen också var sparkad).
- **Proven:** två kaptener i tid 1 mot en tredje i 10 (inget lyft), den som tiger efter `tid 10`, larmet som order, och
  hela vägen över nätet: `OwnBoatSunk` i områdets egen process ger lobbyns väntan (ramen `h` genom `AreaProcess._read`).

## 2026-12-21 – A3: mekaniken mot sabotage i spelet

- **I spel:** inget för den som spelar ett uppdrag eller är ensam i havet (fingeravtrycket oförändrat; bara rummet i
  `sim/net.py` och servern ändrades). I världen med flera kaptener:
  - **Hemkallad för en sänkt egen båt** (7.0): den som sänkt en annan spelares båt kallas hem som förut och får sedan
    vänta 30 min i verklig tid innan han går in igen och får en ny båt; andra gången på ett dygn spärras hans
    spelarnyckel ett dygn. Menyn säger det: «hemkallad till Poljarnyj efter att ha sänkt en egen båt: en ny båt i
    världen tidigast …» och «spärrad från servern till …: två egna båtar sänkta på ett dygn». Områdets process ser
    utfallet (`handelser.Watch`, raden `hemkallad` med `skal` `egen_bat`) och säger till lobbyn (ramen `h`); lobbyn för
    in det i `hemkallade.json` (`server/hemkallade.py`) och spärrar i spärrlistan (`sparr` med `auto` i loggen).
  - **Takten:** en kapten som inte gett en order på 5 min räknas inte när havets takt bestäms, och ingen ensam håller
    havet under tid 5 i mer än 10 min när de andra vill högre (han räknas sedan som tid 5, raden `lyft` i journalen).
    Räknat i rummets verkliga tid (`Room.real_s`, summan av klockans steg), inte i speltid. Förut höll en kapten som
    bad om tid 1, eller aldrig bad om något, havet i tid 1 för alla.
  - **Borta i 20 minuter:** en kapten som inte rört något (order, `fel`, eller en tangent eller ett klick: klienten
    skickar `{"op": "narvaro"}` högst en gång i minuten i världen) lämnar befälet åt starpom genast, som vid en
    utloggning utan väntan, och klienten säger det och går inte in igen av sig själv. Båten väntar på honom.
  - **Krisen** som inte tippar på ett skott, och hemkallelsen för den som skjuter skarpt i fred, är en regel för 7.8
    (planen): världen är i krig från början i dag.
- **Var:** `sim/net.py` (`Room._captains`, `_judge`, `scale`, `Seat.order_real`, `touch_real`, `touch`, `is_presence`),
  `server/omrade.py` (`Area._idle`, `touch`, `recall_own`, ramen `h`), `server/handelser.py` (`Watch`),
  `server/hemkallade.py`, `server/app.py` (`_recalled`, `_presence`, `recalled_text`, `banned_text`),
  `web/client/src/anslutning.ts` (`narvaro`, de slutgiltiga felen), `main.ts`, `kalibrering/spela_upp.py` (raden
  `lyft`) och `anslutningsprov.py` (botarna som ser slutet skickar närvaron). Tester: `tests/test_mot_sabotage.py`,
  `web/client/test/anslutning.test.ts`. `docs/SERVER.md`, Mot sabotage i spelet.

## 2026-12-21 – A2 rättat: varje `fel` i loggen, starta om går tillbaka, inga filer under en lobby utan socket

Granskningen av A2 hittade tre fel; ett test för vart och ett (`tests/test_admin.py`). Spelet är orört.
- **`fel` slutade loggas:** raden skrevs bara när antalet markeringar ändrades, och det står still när området har sina
  100 (`MARKS_KEPT`, de äldsta går). Nu syns en ny markering på att den sista är en annan (`AreaProcess.message`).
- **`starta-om` utan kopia gick inte tillbaka:** att spara (också när området stängs inför omstarten) tar en kopia om
  den senaste är äldre än en timme, så den nyaste kopian var ofta samma hav som huvudfilen; kaptenerna togs ut och
  samma hav lästes in. Nu tas den nyaste kopian som inte är huvudfilen (`Store.older_backup`), och finns ingen säger
  verktyget det.
- **Verktyget ändrade filerna under en lobby som gick:** utan socket (lobbyn utan `--data`, eller socketen gick inte att
  öppna) trodde det att servern inte gick, skrev spärren i `sparrar.json` (som lobbyn skrev över med sin lista nästa
  gång) och bytte huvudfilen under ett öppet område. Nu håller lobbyn ett lås i datamappen (`lobby.lock`,
  `sparande.hold_lobby_lock`) och verktyget säger nej när det är taget; och spärrlistan läser filen före varje ändring,
  så att en spärr bredvid lobbyn aldrig skrivs över.

## 2026-12-20 – A2: händelseloggen, spärrlistan och k114-admin

- **I spel:** inget för den som spelar ensam eller som vanligt (fingeravtrycket oförändrat, `sim/` orört). På servern
  kan den som sköter den se vad som hänt i världen och hålla ute en spelare som medvetet saboterar för andra.
- **Händelseloggen** (`server/handelser.py`): `<datamapp>/logg/<område>.jsonl` och `logg/lobby.jsonl`, en JSON-rad per
  händelse, roterad vid 2 MB med fem gamla filer. Områdets process skriver in och ut, `fel` (numret, aldrig texten) och
  epoken, och läser efter varje steg ur sanningen det som hänt: skarpa skott, sänkningar (vems torped), båtar sänkta (av
  vem), hemkallelser och krisens steg (`Watch`, som inte ändrar spelet). Lobbyn skriver spärrarna, `nekad`, `sparkad`
  och `starta_om`. Personerna som de 16 första tecknen av spelarnyckelns SHA-256 och adressens saltade hash.
- **Spärrlistan** (`server/sparrar.py`, `<datamapp>/sparrar.json`, 0600): en spelare eller en adress (hashens början)
  med utgångstid och skäl, kvar efter en omstart; lobbyn prövar adressen vid varje anslutning och spelaren när den går in
  i ett område. Den spärrade får "spärrad från servern till …", och klienten försöker inte igen (`anslutning.ts`).
- **`k114-admin`** (`server/admin.py`, `deploy/k114-admin`, installerat av `installera.sh`): `batar`, `logg`, `sparka`,
  `sparra`, `hav`, `sparrar`, `kopior`, `starta-om`. Det talar med lobbyn genom `<datamapp>/admin.sock` (unix-socket,
  0600), aldrig över nätet, och körs på servern som tjänstens dynamiska användare med `systemd-run`. Sparkad: starpom tar
  befälet genast; starta om: området sparas och stängs, huvudfilen går till arkivet och kopian blir huvudfil.
- **Proven:** `tests/test_admin.py`, lokalt, också mot en lokalt startad server. Inget är kört mot den riktiga servern.

## 2026-12-20 – A1 rättat: båtarna per adress, väntan per nyckel, klientens takt

Granskningen av A1 hittade tre fel; ett test för vart och ett (`tests/test_granser.py`, `web/client/test/anslutning.test.ts`).
- **En adress tog alla båtarna:** 3 nya nycklar i timmen, och varje nyckel fick en båt för gott; "2 båtar per adress"
  räknade bara samtidiga anslutningar. En adress som gick in och ut med en ny nyckel ägde alla 8 båtarna i karibien
  efter 2 h 40 min, och nästa spelare fick "området är fullt". Nu räknar lobbyn per nät (IPv4-adressen eller IPv6-nätet
  /48, `granser.net_key`, `Guard.network`) högst 3 nycklar som gått in de senaste 7 dygnen (`KEYS_PER_NET`,
  `KEY_MEMORY_S`); den fjärde får "för många båtar i världen från samma adress", de egna går alltid in igen.
- **Väntan per adress och också när den inte behövdes:** `Guard.grace` förbrukade adressens väntan vid varje avslut,
  också för den siste i området (där starpom tar befälet ändå) och vid en vanlig utloggning, och två spelare i ett hem
  delade den. Nu räknas den per nyckel och frågas bara när andra är kvar i området (`Server._grace`).
- **Klientens takt:** 30 order på 10 s, medan serverns hink stänger efter 20 i en följd. Klienten har nu en egen hink,
  15 i en följd och 5 i sekunden (`anslutning.ts` `TAKT_FOLJD`, `TAKT_PER_S`), och tömmer aldrig serverns.

## 2026-12-20 – A1: gränser mot missbruk på servern, och fuzzprovet

- **I spel:** inget för den som spelar ensam eller som vanligt (fingeravtrycket oförändrat). På servern: en spelare som
  medvetet saboterar för andra stoppas av gränser per anslutning och per adress, och en kapten som går in och ut
  håller inte längre havet stilla för de andra.
- **Adressen:** görs genast i lobbyn om till en saltad hash (HMAC-SHA256, `server/granser.py`, `Guard.address`);
  saltet ligger i serverns tillstånd (`<datamapp>/salt`, 0600, skapat första gången, aldrig i repot). Lobbyns räknare
  (`server/lobby.py`) och de nya räknar bara hashen, i minnet; inget om adressen sparas, och en rad i loggen om en
  gräns har hashens 12 första tecken (högst en gång i timmen per adress och gräns). Inga namn och ingen chatt.
- **Gränserna** (`server/granser.py`): order 10/s med en hink på 20 per anslutning (förut 40 på 10 s), meddelandet
  högst 4 KiB och bara en order (`sim.net.order_text`: vanlig JSON med en rad text; trasigt, för djupt, ogiltig UTF-8
  stänger anslutningen i lobbyn och når aldrig områdets process, som bara får orderna omskrivna av lobbyn), 10 nya
  anslutningar i minuten per adress (och som förut 3 samtidigt), 3 nya spelarnycklar i timmen per adress (en ny nyckel
  tar en ledig båt för gott), 5 `fel` i timmen per adress (fler går inte till området), högst 2 båtar samtidigt per
  adress. `/k114/omraden` läser filerna högst en gång i sekunden (och när någon gått in eller ut).
- **`wire.decode` på klientens meddelande är borta:** `Seat.handle` läste ordern med `wire.decode`, så en klient kunde
  få rummet att importera en modul i `sim` och bygga en dataklass ur den (`{"__c": "sim.world:World", …}`) innan ordern
  avvisades. Nu läses bara en text.
- **Väntan på en försvunnen kapten:** havet väntar `GRACE_S` (120 s) bara när anslutningen varat minst 60 s och
  adressen inte fått havet att vänta de senaste 10 min (`Guard.grace`); annars tar starpom befälet genast
  (`Area.leave(grace=False)`). Fuzzprovet hittade det: angriparnas korta besök höll havet på 2 spelsekunder på en
  minut för de ärliga kaptenerna.
- **Fuzzprovet** (`kalibrering/fuzzprov.py`, på V6): servern lokalt med de riktiga gränserna, adresserna genom
  `X-Forwarded-For`; två ärliga kaptener i tid 10 med en order var 5:e sekund, och samtidigt 14 trasiga meddelanden
  efter inträdet och 10 som första meddelande, en flod (2 000 order), `fel` om och om igen, en tredje båt, nya nycklar,
  15 anslutningar på en gång och tysta, och 160 trasiga anslutningar från 40 adresser. Larm om en kapten märker något
  (fel, lucka över 5 s, havet stod), en gräns saknas, områdets process byter pid, servern dör, en loggrad som inte är
  en gräns, en adress i klartext i loggen eller datamappen, ett sant id (`OWN2`, `PD1`, `SSN-1` …, ur sparfilen) i
  trafiken till någon klient, minnet över 256 MB. 150 s: inga larm, alla angrepp stoppade, 1 494 spelsekunder för
  kaptenerna, längsta lucka 1,2 s, minnet som högst 160 MB, 50 sanna id:n prövade mot 18 MB trafik.
- **Provat:** `tests/test_granser.py` (hashen och saltet, hinken, varje gräns, väntan, meddelandets form, ett område
  utan väntan; över nätet trasigt, flod och en tredje båt; fuzzprovet i 45 s). Mätverktygen (`anslutningsprov.py`,
  `omraden_last.py`, `server_matning.py`) lyfter gränserna i sin egen server med `granser.lift()`.

## 2026-12-20 – V6 rättat: anslutningsprovet larmar inte falskt och prövar alla platser

- **I spel:** inget (`sim/` och `server/` oförändrade); granskningens tre fel i `kalibrering/anslutningsprov.py`.
- **Båten slutade när alla gick:** båtar som slutat får sin nya båt före stängningen (`Prov.handle_over`, sedan
  `settle`), och "samma nyckel igen" godtar en ny båt när den gamla slutat enligt botens egen bild (`over`) eller den
  första sändningen efter hälsningen (platsen `slut` eller förnyad under nytt namn), inte bara provets bild från före
  stängningen (`Bot._judge_return`). Jämförelsen av båtarna vid öppnandet räknar inte en sådan plats
  (`names_differ`). Förut kunde det ge `fel_båt` och, med 8 botar, `öppnas_annorlunda`.
- **Undantaget efter "alla går"** hävs för alla platser när området öppnats och botarna är tillbaka (`Watch.lift`):
  en plats som ingen kommer tillbaka till (en lämnad nyckel) prövas åter mot `utan_befäl`, `kapten_kvar` och
  `vila_uteblir`; förut var reglerna av för den resten av loppet.
- **Första planen** räknar bara sina egna steg (`Prov.plan_i`): förut räknades slut, alla går och in igen med, så
  ett steg ur planen (t.ex. ny nyckel) kunde hoppas över och det långsamma testet hängde på tiden.
- **Provat:** tre nya tester i `tests/test_anslutningsprov.py`, ett per fel.

## 2026-12-20 – Bildjämförelsens referenser efter den nya översikten (V4), också för Linux

- **I spel:** inget; verktyget för felsökning av klientens utseende (`npm run bilder`) jämför åter mot bilder av den
  nya översikten (centralen med instrumentbandet, vattenfallet över hela bredden, loggboken som egen vy).
- **Var:** `web/client/bilder/referens/darwin/` och nya `referens/linux/`, 36 bilder var. I `bilder/bilder.spec.ts`
  är bilden `*-central` bytt mot `*-instrument` (den förstorade instrumentpanelen): ordet central öppnar nu
  översikten, så provet föll och bilden hade blivit översikten en gång till. Snabbtelefonens lampa i instrumentbandet
  tas ur bilderna (`bilder/dolj.css`, `stylePath`, `display: none`): den lyser för den som rapporterat inom `TALA_S` på
  sidans klocka, men rapporten kommer när workern levererar den, i verklig tid, och översikten skilde 1 000–1 200
  bildpunkter ungefär var tredje körning (lampraden flyttade sig efter textens bredd, så en mask räckte inte).
- **Provat:** på Macen 10 jämförelser av 10 gröna efter ändringen. Referenserna för Linux skrevs av jobbet `bilder` i
  Actions (`tests/ci.py bilder=1`, `--update-snapshots=missing`) och jämfördes sedan där: två körningar
  gröna, 7 prov av 7 (`test/bilder-linux-1` och `-2`, körningarna 50672296849 och 50673864591; alla jobb gröna).

## 2026-12-20 – V6: anslutningsprovet mot en lokal server

- **Vad det är:** ett verktyg för felsökning, inget i spelet (`sim/` och `server/` oförändrade, fingeravtrycket
  detsamma). `kalibrering/anslutningsprov.py` startar servern lokalt och låter 4–8 botar spela i Karibien över
  websocketen som spelare gör med anslutningen: den bryts kortare och längre än `GRACE_S` (också tills båten vilar),
  de loggar ut och in, går in med en ny spelarnyckel, och alla går mitt i och sist. Larmen har världsoraklets form
  (typ, båt, tid, klocka, text, sammanhang) och loggen skyttens (`sok.py anslutning --larm`).
- **Reglerna:** samma båt tillbaka med samma nyckel och en ledig båt med en ny; starpom tar befälet efter `GRACE_S`,
  inte före, och ingen båt står utan kapten och starpom; båten vilar `REST_AFTER_S` spelsekunder efter starpom och
  vaknar med lägesrapporten; området stängs när den siste gått, har sparfilen och öppnas med samma tid, båtar och epok;
  inga okända rader i serverns logg, inga fel till botarna, minnet under taket (256 MB). Kortade `GRACE_S` och
  `REST_AFTER_S` (`grace=`, `vila=`) gäller bara provets egen server (områdets process startas genom provet).
- **Loppen** (spelets tider, tid 10): 6 botar 2,2 h (55 min) och 8 botar 1,3 h (24 min): 55 avbrott och utloggningar,
  2 nya nycklar, området stängt och öppnat två gånger per lopp, minnet som högst 211 MB (när området öppnades igen),
  serverns logg tom, ingen bot fick nej. De fann ett fel i `sim/`, inte rättat (steget rör inte spelet, `docs/TODO.md`):
  ett larm på nivån fara får starpom att lämna befälet åt en kapten som loggat ut, så att båten går utan befäl tills
  vilan och kaptenen får "Kapten, ni har befälet" i stället för lägesrapporten (1 av ~18 återkomster, 2 av ~19 i ett
  tidigare lopp).
- **Provat:** `tests/test_anslutningsprov.py` (reglerna utan nät; ett lopp med 4 botar och kortade tider, slow).

## 2026-12-20 – Avdelningarnas ljud (förrenderade, inte inkopplade)

- **Vad det betyder i spel:** inget än. Ljuden till rummen i båten som karta (torpedrummet, kojerna och mässen,
  radiohytten, maskinrummet, tornet och det gemensamma) finns förrenderade och kan spelas med namn, så att rummen
  (R1–R6) kan använda dem utan att röra ljudets byggsteg.
- **Var det bor:** `web/ljud.py` (`synth_avdelning`, `synth_avdelning1`, mappen `avdelning/`; `--namn` skriver
  `web/client/test/fixturer/ljudnamn.json`), `web/client/src/ljud/avdelning.ts` (`AVDELNINGSLJUD`, `rummetsLjud`,
  `avdelningsmal`, `spelaAvdelningsljud`, `forladda`), provet `web/client/test/avdelningsljud.test.ts`. 19 nya ljud
  (11 slingor och 8 engångsljud) och 12 gamla under nya namn; listan i
  `docs/system/granssnitt.md` (Avdelningarnas ljud).
- **Storleken:** ljudet i `dist` växer ~0,63 MB (2,16 ⇒ 2,80 MB); klienten hämtar ett ljud först när det spelas.
## 2026-12-20: Svaga pingar hörs inte under 65 dB

Kaptenens beslut: gränsen för svaga pingar i webbklientens ljud höjs från 10 till 65 dB signalöverskott (`SVAG_SE`, `web/client/src/ljud/pingar.ts`). Pingarna mättes till 52–115 dB i spelet, så 10 dB tystade nästan inget; med 65 hörs patrullerande jagare på 10–15 nm inte alls, medan pingar efter sonars rapport (ökad takt, mycket starka) och starka pingar hörs som förut. Spelet är oförändrat.

## 2026-12-20 – Pingarna glesare i webbklienten

- **I spel:** hydrofonen spelar inte längre varje ping. Med `ljud ping viktiga` (standard) hörs varje pingare högst var
  4:e sekund i verklig tid (i tid 10 var en patrulljagare ett ping var 3:e sekund), svaga pingar under 10 dB inte
  alls, mycket starka (≥ 75 dB) och alla från en pingare i 60 s efter att sonar rapporterat den (ny pingare, snabb takt,
  mycket starka pingar) högst en per sekund. `ljud ping alla` som förut, `ljud ping av` inga. Loggen, vattenfallet och
  spelet är oförändrade; valet sparas i inställningarna (raden Pingar) och står i Order och ordlista.
- **Var det bor:** `web/client/src/ljud/pingar.ts` (`Pinggles`), `ljudbord.ts` (`hort`, `rapport`, `pinglage`),
  `orderrad.ts`, `skarm.ts`, `main.ts` (`Klient.pinglage`), `installning.ts`, `sidor.ts`; `docs/system/granssnitt.md`.
- **Provat:** `web/client/test/pingar.test.ts` (falsk ljudklocka: glesningen, källorna, svaga och starka, fönstret,
  orden och det sparade), `sidor.test.ts`. Pingarnas signalöverskott mätt i `jagad-kort`, `kuba` och `konvoj-kort`:
  52–115 dB, sällan under gränsen; glesningen gör det mesta.
## 2026-12-20 – Ö rättat: djuprodren i instrumenten, kanten mot loggremsan

- **I spel:** djuprodrens mätare i instrumentbandet är mätartavlans högra halvcirkel vriden till en övre (upp till
  vänster, ned till höger), så att den är lika stor som de andra halva mätarna i stället för en smal båge; libellen står
  inte i bandets avläsning (lutningen har sin egen). Loggremsan under översikten och vyerna har en kant överst och dess
  översta, halvt synliga rad bleknar bort, så att panelerna tydligt slutar ovanför den; sjökortet och djupprofilen i
  översikten har en tunn ram.
- **Var:** `web/client/src/vyer/instrumentband.ts` (`liggande`), `stil.css`. Prov i `test/instrumentband.test.ts`.

## 2026-12-20 – Ö6: loggboken är en egen vy

- **I spel:** loggboken är kaptenens bok, en egen vy över hela mittfältet i stället för ett lager över den öppna vyn:
  samma rapporter, telegram, systemrader och tabeller som förut, med huvudraden och orderraden kvar. `logg` öppnar och
  stänger den från vilken vy som helst, `telegram` visar bara remsorna, och Esc går tillbaka till den vy kaptenen kom
  från. Den står inte i Tab-ordningen (Tab stänger den och förstorar nästa panel). PageUp och PageDown bläddrar i den,
  och i loggremsan när den är stängd; de öppnar inget lager längre. Loggremsan under översikten står kvar, och
  slutrapporten öppnar boken som förut. Hjälpen, handboken och orderradens rad säger det.
- **Var:** `web/client/src/vyer/loggbok.ts`, `skarm.ts` (inget lager per skärm längre; vyns tangenter vilar medan boken
  står), `vyord.ts` (`LOGGRAD`, handbokens rader), `orderrad.ts`, `stil.css`. Prov i `test/loggbok.test.ts`,
  `e2e/duell.spec.ts`, `e2e/start.spec.ts`. `docs/system/vyer.md` (Loggboken).

## 2026-12-20 – Ö5: översikten är centralen, panelerna förstoras

- **I spel:** Tab förstorar översiktens paneler i tur och ordning – instrumenten (mätartavlan), sjökortet, sonar och
  ubåten – och går tillbaka till översikten efter den sista; den förstorade fyller översiktens yta med allt som vyn
  visade förut, med sina tangenter. Esc tillbaka, ett klick på en panel förstorar den, och orden `instrument`,
  `sjökort`, `sonar` och `ubåt` växlar sin panel. `central` är översikten. Utsikten och hytten har ingen plats i
  Tab-ordningen längre: de nås med sina ord. Loggens rad om vyerna, handboken och orderradens hjälp säger det nya.
- **Var:** `web/client/src/vyer/vy.ts` (`PANELVYER`, `tabOrdning`), `vyord.ts` (orden, rubrikerna, texterna),
  `skarm.ts` (`oppna` med rubriken `forstoring`, `nasta`, orden), `oversikt.ts` (klicket), `central.ts` (namnet
  `instrument`), `orderrad.ts`, `sidor.ts`, `stil.css`, och en dold plats för båtremsan (R1) överst. Prov i
  `test/vyer.test.ts`, `test/hytt.test.ts`, `test/loggbok.test.ts`. `docs/system/vyer.md` (Översikten).

## 2026-12-20 – Ö4: ubåten i översikten

- **I spel:** i det stora rutnätet går djupprofilen ned till krossdjupet (provdjupet och krossdjupet syns med skiktet,
  botten, isen, spåret och det beordrade djupet), utom över en känd botten som är grundare. Systemtavlan är en smal
  kolumn bredvid som bara visar det som inte är normalt, panel för panel i gult och rött med det värsta först och de
  avdelningar som larmar, annars "alla system normala"; radions samband (SAMBAND) står alltid där. Ett mindre
  fönster har tavlan som förut.
- **Var:** `web/client/src/vyer/systemtavla.ts` (`avvikelser`, `NORMALA`, `ALLTID`), `oversikt.ts` (`Tavla.smal`,
  `Djupremsa.helt`, `heltDjup`), `stil.css`. Prov i `test/oversikt.test.ts`.

## 2026-12-20 – Ö3: sonar i översikten

- **I spel:** i det stora rutnätet går vattenfallet över hela bredden (000–360) under instrumenten, ungefär en
  femtedel av höjden, med de hållna kontakternas namn i en rad ovanför strecken (hot först; ett namn som krockar står
  inte), döda sektorn akterut skuggad efter vår kurs över tiden och sonars ljud markerade som i sonarvyn.
  Kontakttabellen har sonars klassning bortom första ledet och hur säker den är på en rad under namnet
  ("tvåskruv, trolig jagare · god"). Sonarvyn skuggar också döda sektorn, med en post i teckenförklaringen.
- **Var:** `web/client/src/vyer/sonar.ts` (`namnrad`, `dodaSektorn`, `huvud`, `DODA_SEKTORN_GRADER`),
  `oversikt.ts` (`klassning`, raden `klassrad`), `stil.css`. Döda sektorns bredd (±30°, `OwnShip.baffle_deg`) står
  inte i kontraktet än och är en konstant i klienten. Prov i `test/sonar.test.ts` och `test/oversikt.test.ts`.

## 2026-12-20 – Ö2: instrumenten i översikten

- **I spel:** översikten har centralens instrument överst (panelen INSTRUMENTEN): gyrot, djupet, farten, telegrafen,
  sidrodret, djuprodren, lutningen, trimmen, batteriet, länsen och klockan i liten skala med samma ritning och samma
  visare med tröghet som mätartavlan, det beordrade som gul markering; julgranen som en remsa under, och periskopet,
  tornluckan och snabbtelefonen som lampor med den station som talar ("talar: sonar"). Skalornas tal ritas inte i den
  lilla skalan (de hade blivit mindre än texten): avläsningen under varje mätare är exakt. Ett fönster smalare än
  1400 bildpunkter får instrumenten som en rad siffror.
- **Var:** `web/client/src/vyer/instrumentband.ts` (`Instrumentband`, `BANDET`, `talar`), `central.ts` (`Instrument`
  och lamporna exporterade), `oversikt.ts` (`band`, `rapport`), `skarm.ts` (rapporterna till översikten), `stil.css`.
  Prov i `web/client/test/instrumentband.test.ts`.

## 2026-12-20 – Ö1: översikten i högre upplösning och ett stort rutnät

- **I spel:** i ett stort fönster (från 1400 bildpunkter i bredd, `STOR_PX`) står vattenfallet över hela bredden och
  sjökortet, kontakterna, djupprofilen och systemtavlan bredvid varandra under det; ett mindre fönster har spalterna
  som förut. Kortets och profilens linjer är tunnare, och vattenfallets canvas ritas om när upplösningen byts
  (fönstret flyttas till en annan skärm).
- **Var:** `web/client/src/vyer/oversikt.ts` (`Oversikt.storlek`, klassen `stor`; spalterna blir `display: contents`
  och panelerna får rutnätets ytor i `stil.css`), `dom.ts` (`dpr`, `vidUpplosning`), `vyer/sonar.ts`. Prov i
  `web/client/test/oversikt.test.ts`.
## 2026-12-20 – V4 rättat: bildjämförelsen följer spelet, kuba-kort i rött ljus, stegningen köas

- **`tests/valj.py`** kör bildjämförelsen också när `sim/` (med nätet), `web/sim_paket.py` eller det klientens bygge
  kopierar (`index.html`, `bygg.mjs`, typsnitten) ändrats: rapporterna, plottet och sjökortet syns i bilderna, så en
  medveten spelförändring gjorde förut referenserna inaktuella i tysthet (`test_valj.py`).
- **kuba-kort** går på natten i rött ljus (`body.rott`), som är detsamma i båda färgsättningarna: 6 av 10 ljusa bilder
  var byte för byte de mörka. Uppdraget prövas nu bara i mörka (`Fall.farger`), de ljusa referenserna är borta (36
  bilder kvar), och `test/bilder.test.ts` ser att ingen ljus referens är lik den mörka.
- **Stegningen under vakten** (`k114Stega` innan vakten i ett kort uppdrag är klar) kastades: workern tog befälet när
  vakten blev klar men stegade aldrig. Befälet och det som väntar på det bor nu i `web/client/src/befalet.ts`
  (`Befalet`, utan Pyodide): order och stegningar köas i ordning och görs när befälet tagits (`test/befalet.test.ts`).
- `Klient.ensam` har sin doc-kommentar igen; `test/kallkod.test.ts` ser att ingen doc-kommentar står lös ovanför en annan.

## 2026-12-20 – V4: bildjämförelsen av klienten

- **Vad det är:** ett verktyg för felsökning, inget i spelet. `npm run bilder` i `web/client` tar skärmbilder av menyn
  och varje vy (översikt, central, sjökort i båda färgerna, sonar, ubåten, utsikten, loggboken, hytten, mässen) i
  `kuba-kort`, `konvoj-kort` (med ett periskopsvep) och `ovning-kort` i ytläge (bryggan), i mörka och ljusa färger,
  1600×1000, och jämför dem med referensbilderna i `web/client/bilder/referens/darwin/` (46 bilder, 7 MB). Det som
  flyttat syns i Playwrights rapport med före, efter och skillnad (`npx playwright show-report bilder-rapport`);
  `npm run bilder:uppdatera` skriver om referenserna efter en medveten ändring.
- **Samma bild varje gång:** uppdraget går stilla i workern (`?stilla`): spelets klocka står efter befälet och går bara
  när provet stegar (`window.k114Stega`, `LokalAnslutning.stega`, `Ensam.step` i `web/worker.py`; `Ensam.frame` stegar
  inte), och sidans klocka är Playwrights (`page.clock`), så att menyns stjärnor, lamporna och visarnas tröghet ritas
  likadant. Tre körningar efter varandra gav samma bilder; en huvudrad som flyttats 40 bildpunkter gav ~1900 punkter
  skillnad i varje bild (toleransen 600).
- **Var det bor:** `web/client/bilder/bilder.spec.ts`, `playwright.bilder.config.ts`, `web/worker.py` (`still`,
  `step`), `ensam.ts`, `worker.ts`, `main.ts`; `tests/valj.py` kör jämförelsen när klientens utseende ändrats;
  `tests/ci.py bilder=1` kör jobbet `bilder` i `tester.yml` (bara när det begärs: referenserna för Linux saknas än,
  jobbet skriver dem och de hämtas till `web/client/bilder-ci/`). `sim/` är orört (fingeravtrycket).

## 2026-12-20 – 7.0 rättat: skott mot en båt klassad som vår, och kärnladdningen mot en annan spelares båt

- **I spel:** torpedrummet frågar nu en gång före ett skarpt skott mot en ubåt som sonar klassat som sovjetisk (en
  annan spelares båt eller B-36), också utan stabens telegram: "Kapten, torpedrummet. S-4 är klassad som en av våra:
  ubåt, atomdriven, sovjetisk (Projekt 627). Ska vi skjuta ändå?"; upprepad order skjuter, aldrig som förslag,
  övningstorpeden frågas inte. Förut var den säkrast identifierade egna båten den minst skyddade: `tr.friendly` hoppade
  över både stabsfrågan och `torp.confirm` (den är ett krigsfartyg), och i världen finns ingen fredsspärr, så `eld S-x`
  gick genast. En kärnladdning som sänker en annan spelares båt inom 0,6 nm räknas nu som en träff: offrets orsak är
  "torpederad" (förut "skrovet brast") och skyttens slutrapport har "Egna ubåtar sänkta"; utfallet är kärnladdningens.
- **Var det bor:** `torpedo_room.firing._own_boat_near` (`torp.own_class`, svensk och rysk fras),
  `weapons._boat_torpedoed` (ur `_hit_boat` och kärnladdningens gren i `_detonate`); `docs/system/scenarier.md`.
- **Provat:** `tests/test_spelarbatar.py` (`eld S-7` mot en klassad 627: frågan och ingen torped; kärnladdningen mot
  K-119). Scenarierna med en båt oförändrade (fingeravtrycket).

## 2026-12-20 – 7.0: spelarnas båtar känner igen varandra, och sänkt slutar som förlust

- **I spel (världen med flera båtar):** staben meddelar när en annan av våra båtar gått in i området och var den
  patrullerar enligt stabens egen bild ("K-119 (PROJEKT 627) HAR GÅTT IN … OCH PATRULLERAR CIRKA 19 SJÖMIL ÖSTER OM
  ER. SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR."), och när den lämnat; läget kommer i plottet med båtens namn. Sonar klassar en
  annan spelares båt som en ubåt och känner igen den i sista steget, "ubåt, atomdriven, sovjetisk (Projekt 627)": då
  är den vänlig som B-36. Torpedrummet frågar en gång före ett skarpt skott mot en ubåt som inte är klassad som
  sovjetisk när staben har en av våra båtar inom 10 nm ("Staben har K-119 i området … Ska vi skjuta ändå?"). Starpoms
  lägesrapport nämner hur många andra båtar staben meddelat. Sänker en båt en annan spelares båt är det den båtens
  förlust (orsak "torpederad", slutrapporten, båten ur havet) och skyttens hemkallelse till Poljarnyj
  (`own_boat_sunk`, "Egna ubåtar sänkta" i slutrapporten); de andra går vidare.
- **Felet:** en egen torped i en annan spelares båt gick genom `weapons._sink`, som bara satte `sunk`. Båtens spel
  slutade aldrig: besättningen rapporterade och föreslog vidare i en båt som låg stilla, ingen slutrapport, inget utfall
  (världsoraklets regel 1 och 2, `tests/test_varldsorakel.py` visar nu att larmen inte kommer). Den sänkta båtens sonar
  sade också "Enorm detonation" för torpeden i det egna skrovet: kärnladdningen känns nu igen på källnivån
  (`TransientHeard.nuclear`), inte på signalöverskottet.
- **Var det bor:** `campaign.FriendlyBoat`, `WorldTheatre._friend_boats`/`_tell_boats`/`_friend_boat_message`,
  `radiogram.RadioMessage.friend`, `events.FriendlyBoatReported`, `Knowledge.friendly_boats`/`friendly_boat_near`,
  `sonar._CLASS_STAGES["sub627"]`, `torpedo_room.firing._own_boat_near` (`torp.own_boat`), `starpom._friends`,
  `weapons._hit_boat`, `goals.OwnBoatSunk`, `ownship.boat_name`; `docs/system/scenarier.md` (Världspatrullen).
- **Provat:** `tests/test_spelarbatar.py` (två och tre båtar, `world_patrol_room`), `tests/test_varldsorakel.py`.
  Scenarierna med en båt är oförändrade (fingeravtrycket); `kontroll.py` mot baslinjen.

## 2026-12-20 – V3 rättat: ett område som stängs med kaptener ombord, och uppspelningens markering

- **I spel:** stängdes ett område medan kaptener spelade (lobbyn stängdes eller driftsattes, processen fick SIGTERM
  eller dödades) stod deras platser som tagna utan starpom när området öppnades igen, och havet stod still tills alla
  som varit ombord kommit tillbaka. Nu tar starpom de båtarna när havet ska gå (`Area._captains_gone`, första
  `frame`), som om kaptenerna gått när området stängdes; den som kommer tillbaka direkt har kvar befälet. I journalen
  (`ut`, `starpom`), så att uppspelningen gör detsamma. Felet fanns före V3.
- **Verktyget:** `spela_upp.py --fel 0` säger att markeringarna räknas från 1 (gav förut den sista), och börjar
  uppspelningen i markeringens egen kopia (`--fel N` utan `--fore`) prövas markeringen mot startläget genast (förut
  aldrig).
- **Beslut som väntar:** spelarnas egen text (orderna som de skrevs, `fel`-texten) står i områdets sparfil, kopiorna
  och arkivet (`docs/TODO.md`, Beslut); filens docstring och `docs/SERVER.md` säger det nu.
- **Provat:** `tests/test_omraden.py` (stängt med två kaptener, en kommer tillbaka, havet går) och
  `tests/test_spela_upp.py` (`--fel 0`, markeringen i sin egen kopia). Spelet (`sim/`) är oförändrat.

## 2026-12-20 – V3: spela upp en spelares värld (`kalibrering/spela_upp.py`, `fel`)

- **I spel:** i världen kan kaptenen skriva `fel <kort text>` (också bara `fel`) där något verkar fel. Loggen svarar
  "Antecknat." och inget mer; besättningen hör det inte. I uppdragen och lobbyns rum (som inte sparas) är `fel` en
  order som besättningen inte förstår, som förut.
- **Servern:** rummet (`sim/net.py`, `Room.journal`) för en journal över det som ändrar havet utöver spelens egna steg:
  kaptenens order (`Seat.handle`), kaptenen in och ut (`Seat.connect`, `Room.release`), starpom (`Seat.hand_over`),
  vilan (`Room.tend`), en ny båt (`Room.renew`) och havets takt (`Room.advance`), med världens tid och ett löpnummer.
  Markeringen (`Room.note`): tiden, båten, texten och var båten låg. Bara världens områden slår på dem
  (`server/omrade.py`, filens version 5 med migrering från 4); området sparas genast vid en markering och en kopia
  läggs i `omraden/fel/` (`sparande.Store.mark_copy`, de 20 senaste, följer med epoken till arkivet). Nya båtar görs
  av `omrade.renew_boat`, som servern och uppspelningen delar.
- **Verktyget:** `kalibrering/spela_upp.py` öppnar ett områdes fil (huvudfilen, en kopia), listar markeringarna
  (`--lista`) och spelar upp journalen från filens tid eller från en markering (`--fel N --fore 10m --efter 5m`, från
  den nyaste fil bredvid som sparats före), med rapporterna per båt, sanningsloggen och världsoraklet. Det jämför
  båtarna med det antecknade och med den nyaste filen. Kommandot som hämtar filerna från servern (ssh, sudo tar) står i
  `kalibrering/README.md`; det är inte kört.
- **Klienten:** `fel` går till servern som en order; `noted` i sändningen ger svaret i loggen (`ord.json` `fel`,
  `web/exportera.py`).
- **Provat:** `tests/test_spela_upp.py`: markeringen sparas genast med sin kopia, ett vanligt ord blir ingen markering,
  rummen utan sparfil antecknar inte, migreringen från version 4, och uppspelningen ur kopian vid markeringen ger samma
  rapporter per båt som servern (två kaptener, order, utloggning, starpom, vila, en båt som slutar och ersätts) och
  båtarna där den sista filen säger; ur en tidigare kopia når den markeringen där den antecknades.
- Spelet (`sim/`) är oförändrat utom journalen och markeringen i rummet (fingeravtrycket).

## 2026-12-20 – M8.6: mätt efter bytet (klienten på Pages)

- **I spel:** inget ändras. Klienten på startsidan (utlagd från `a4b6ac4`) mätt mot Pages med det nya
  `web/client/mat_pages.mjs` (Playwright, kalla varv i ny profil och ett varmt; byten som de går över nätet; klienten
  får en server som ligger nere, så att mätningen aldrig rör spelservern). Chromium och WebKit: **0,36 MB** till menyn,
  som syns efter **0,1–0,2 s**; menyns ljud (0,95 MB) hämtas efter att den syns; första uppdraget hämtar Pyodide och
  numpy (8,1 MB) och `k114-sim.zip` (0,6 MB) och står på fjärrskrivaren efter **~4,5 s** kall och ~3,9 s varm. Den
  gamla webben hämtade ~15 MB innan något syntes. Lokalt (8.1, okomprimerat) var klienten 0,65 MB; Pages komprimerar.
- **Kvar:** serverns last och trafik en vecka efter bytet (hälsan, `IPAccounting`) går inte att mäta än och står i
  `docs/TODO.md` under Köra om, den 27 december; det kräver SSH till servern. Firefox startar inte lokalt och är inte
  mätt mot Pages (den går i Actions mot den lokala klienten, 8.1).
- **Var:** `web/README.md` ("På Pages"), `docs/SERVER.md` § 6 ("Mätt efter bytet"), planen och `docs/BYTET.md`
  markerade.

## 2026-12-20 – M8.5: verkstaden städad

- **I spel:** inget ändras (inget i `sim/`, `ui/` eller klienten). Spelet i eget fönster är borta: `fonster.py`
  (textual-serve och pywebview), `ikon/bygg-app.sh` (K-114.app, inte installerad sedan 2026-11-21),
  `ikon/webb/app_index.html` (fönstrets sida), `ikon/K-114.icns` och `tests/test_fonster.py`. Extran `fonster` i
  `pyproject.toml` är borta och `uv.lock` gjord om utan pywebview, textual-serve och deras beroenden (aiohttp, jinja2,
  qtpy, pythonnet …). Verkstaden är `uv run main.py` i terminalen (`docs/BYTET.md`, beslut 4).
- **Kvar:** `ikon/bygg.py` gör bara webbens png-filer (inte längre `.icns`), som klienten kopierar. `say`-talet i
  Textual står kvar som det är (beslut 5): `web/spela_in_radio.py` spelar in Radio Moskva med Milena genom
  `MacSay.render`, provat efter städningen.
- **Dokumenten:** `CLAUDE.md`:s Kommandon utan `fonster.py` och `bygg-app.sh`; `tests/valj.py` räknar inte längre
  `fonster.py` till gränssnittet; `docs/TODO.md`:s handprov i terminalen och i den gamla webben strukna (loggboken i
  Terminal, 80 × 24, centralen som text, huvudskärmens remsa), frågorna om spelet står kvar som handprov i klienten;
  `docs/SERVER.md` § 0, `docs/FLERSPEL.md` (de två fönstren är historia), planen och `docs/BYTET.md` markerade.
- **Prov:** `tests/test_gamla_webben_borta.py` vaktar att filerna och extran är borta, att png-filerna och `MacSay`
  står kvar.

## 2026-12-20 – M8.4: dokumentationen efter bytet

- **I spel:** inget ändras. Det spelarna läser beskriver nu klienten på startsidan: README:s Spela (webbläsarna,
  ~9 MB första uppdraget, `ctrl+l`, varningsraden på telefon och webbläsarens förstoring i stället för textstorleken,
  `karibien` bland `?scenario=`), menyns FLERSPEL med **Världen** (ett eget avsnitt: åtta kaptener, båten minns av
  webbläsaren utan inloggning, patrullen två dygn, havet sju dygn) och övningsduellen som rader i menyn, inte en egen
  sida. "Spela utan webbläsare" är borta: `uv` står under **Utveckling** med klienten, servern och verkstaden (Textual,
  fryst), utan `fonster.py` (bort i 8.5). Ljudraden och "Övrigt" utan `ctrl+q` och Alva, periskopets fartyg som
  siluetter.
- **Arbetsreglerna och utredningarna:** `CLAUDE.md` (inledningen, Språk: README leder bara till klienten och `uv` är
  ingen reserv; Kommandon: `main.py` som verkstaden, klientens och startsidans kommandon, `fonster.py` och
  `bygg-app.sh` märkta för 8.5; Webbversionen: verkstaden fryst), `web/README.md` (inledningen, kommandona för
  klienten och servern lokalt; "skrivs om i 8.4" borta), `docs/SERVER.md` § 0 (byggt med bytet) och § 4 (byggt som
  klienten; Pyodide-transporten byggdes aldrig, också i § 7; beslutet om verkstaden avgjort), `docs/system/vyer.md`
  och `granssnitt.md` (klienten är spelet och Textual förlagan och verkstaden; "flerspelsklienten" heter klienten),
  planens bild och § 3 (M8 före M7, M8:s sex steg i en tabell) och `docs/ENGELSKA.md` beslut 2 (efter M7 och efter
  bytet; E6 skrivs i den nya README).
- **Prov:** `tests/test_gamla_webben_borta.py` vaktar att Spela inte har `uv`, `fonster` eller `/flerspel/`, och att
  Världen, Flerspel och Utveckling finns.

## 2026-12-20 – Profilering och snabbare simulering

- **Spelet är detsamma, bara snabbare:** samma frö ger samma rapporter, vyer och sparfiler som förut (fingeravtrycket
  120 min × 3 frön mot main, världen med 8 båtar, `kontroll.py` som baslinjen). Scenarierna går 1,6–1,9× fortare
  (krig-kort 1,98 → 1,03 ms per spelsekund), världen med 8 båtar 1,6× (2,97 → 1,91 ms per båt och spelsekund, ~15 %
  av en kärna i tid 10 på Macen), så att mätningar, botar och tester går fortare och servern får plats för fler båtar.
- **Verktyget** `kalibrering/profil.py` (`--scenario KEY` eller `--varld N`): ms per spelsekund och båt för varje del
  (världens tick, AI:erna, stationerna, kunskapen och TMA, vyerna, paketen, sparandet), mätt utifrån utan ändringar i
  `sim/`, och cProfile med de dyraste funktionerna. Siffrorna och listan över snabbningarna i `kalibrering/README.md`
  under Profilering.
- **TMA** (`sim/tma.py`, var 46–65 % av tiden i scenarierna): Levenberg–Marquardt räknar inte jakobianen i
  försökspunkterna eller om normalekvationerna efter ett avslaget steg; den raka lösningen sparas för brytpunktstestet
  på samma bäringar (`_straight_fit`), och lösningen på oförändrade bäringar räknas inte om (`_fit`). Cacharna ligger i
  modulen, nycklade på bäringsobjekten, och sparas inte med spelet.
- **Sonarens svep** (`World.hydrophones`, `Maskers`): bruset och fartygen som kan dölja räknas en gång per svep och
  ordnas efter bäring, i stället för alla fartyg för varje kontakt.
- **Paketen till spelarna** (`sim/remote.py` `_ById`, `sim/wire.py`): vyernas delar slås upp efter objektet först,
  och JSON-kodningen tar de vanliga typerna först.
- **Småsaker:** radion läser klockan en gång per varv över sambandstillfällena, trålaren räknar bottnen under trålen
  bara när ubåten är nära.
- **Skulle ändra spelet** (inte gjort): kölens punkter i ett numpy-anrop (sista biten skiljer), färre startavstånd i TMA.
## 2026-12-20 – M8.3 rättat: arbetsreglerna om webben, byggets test för typsnitten

- **`CLAUDE.md`** beskrev ännu den borttagna webben som gällande (Textual i Pyodide, `THREADS`, `MenuSound(threaded=False)`,
  `WebOut`, `WebPlayer`, `WebSpeech`). Webbversionens punkt beskriver nu klienten (`web/client/`, workern `web/worker.py`
  med `Game.warm_up_steps`, kontraktet, ljudet, typsnittet i `web/client/fonts/`); `README.md` nämner inte heller
  `WebPlayer` och `WebSpeech`. `tests/test_gamla_webben_borta.py` vaktar att namnen är borta ur båda och ur koden.
- **`tests/valj.py`:** det klientens bygge kopierar (`web/client/fonts/`, `bygg.mjs`, `index.html`, `flerspel.html`)
  ger byggets test (`tests/test_bygg.py`) lokalt, så att ett borttaget typsnitt märks före Actions (`CLIENT_BUILD`).

## 2026-12-20 – M8.3: den gamla webbens kod bort

- **Borta:** `web/index.html` (xterm.js och Pyodide), `web/start.py`, `web/pyodide_driver.py`, `web/web_audio.py` och
  `tests/test_webb.py`. Startsidan är klienten sedan 8.2, så inget av det byggdes eller publicerades längre. Spelet
  ändras inte (inget i `sim/`); i terminalen är allt som förut.
- **Pyodide-vägarna i `ui/` bort:** `THREADS` och `_run_warmup_steps` i `ui/app.py` (vakten går alltid i en tråd),
  `audio.WebPlayer`, `_web_soundboard` och `NO_WEB_SOUND`, `voices.WebSpeech` (`backend()` väljer bara `MacSynth`/`MacSay`),
  `ambience.output()`/`OUTPUT` (menyn tar `AmbientOut`) och `keys.WEB`. `MenuSound(threaded=False)` blev
  `MenuSound(run=…, sleep=…)`: en tråd och `time.sleep` som standard, och testerna kör syntesen och sändningen direkt.
  Provet av sändningen utan tråd, av `WebSpeech` och av drivrutinens `open_url` gick med vägarna.
- **Kvar, för klientens skull:** `Game.warm_up_steps` (workern går vakten med den; provet flyttat till
  `tests/test_webbworker.py`), typsnittet och `web/typsnitt.py`. Typsnittet flyttade till klienten, `web/client/fonts/`
  (`bygg.mjs` kopierar därifrån): planen sade att `fonts/` och `typsnitt.py` skulle bort, men klientens `stil.css`
  använder samma filer. `ord.json` tar ljudets tak ur `MixPlayer.MAX_SOUNDS` (samma 6 som `WebPlayer`) och ljudtangenten
  ur `keys.CLIENT_SOUND_KEY` (`ctrl+l`), så kontraktet är oförändrat.
- **`tests/valj.py`:** `web/` ger inte längre gränssnittets långsamma tester (de var för Textual i Pyodide). Pythonfilerna i
  `web/` utanför kontraktet ger sina egna tester (`WEB_TESTS`: workern, bygget, ljudet, radion, typsnittet).
- Dokumentationen i `web/README.md` (filerna), `README.md` (katalogen) och `docs/system/granssnitt.md` (ljudet);
  resten skrivs om i 8.4.

## 2026-12-20 – M8.2 rättat: varningen täcker inte orderraden, bygget till Pages provas i Actions

- **Varningen på telefon står i flödet** (`web/client/src/stil.css`): `body` är en kolumn, `#app` tar det som blir kvar
  och raden står under den. Förut låg den fast över sidans nedersta rad, och i ett uppdrag är det orderraden: på
  telefon (390×844) och i fönster under 800×500 px syntes varken det kaptenen skrev eller väntande förslag förrän han
  tryckt Stäng. Prov: `e2e/flytt.spec.ts` (på telefon, `kuba-kort`: hela `.orderrad` ovanför raden och det som syns
  mitt i den är orderraden; föll med den gamla CSS:en, 836 mot ≤ 714).
- **Bygget till Pages provas i Actions.** `tests/test_bygg.py` (klienten i roten, ikonerna, `fonts/`, `flerspel/`, ingen
  `k114.zip`) hoppade över sig själv utan node, och pytest-jobben har ingen: provet kördes aldrig. Nu kör e2e-jobbet
  (Chromium, efter `npm ci`) `tests/test_bygg.py` med `K114_KLIENT_KRAVS=1`, och då faller provet i stället för att
  hoppas över. `test_pages_bygget_provas_i_actions` vaktar steget i `tester.yml`.

## 2026-12-20 – M8.2: klienten på startsidan (bytet)

- **Startsidan är klienten.** `web/bygg.py` bygger inte längre den gamla webben (Textual i Pyodide, `k114.zip`,
  `index.html` med xterm.js): den förrenderar klientens ljud till `ljud/`, packar `py/k114-sim.zip` och bygger klienten
  till roten när `web/client/node_modules` finns. `pages.yml` bygger klienten till `_site/` i stället för
  `_site/flerspel/`. Sidans titel är "K-114", och ikonerna (`k114-32.png`, `k114-180.png`) kopieras av `bygg.mjs`.
- **`flerspel/` skickar vidare** till `../` med frågan och `#` (`web/client/flerspel.html`, `location.replace`; Pages har
  inga omdirigeringar på servern). `/flerspel/?scenario=kuba` startar alltså uppdraget på startsidan. Det sparade i
  webbläsaren (`k114.spelare`, `k114.plats`, `k114.installningar`) gäller hela adressen och följer med.
- **Varningen på telefon** (`web/client/src/telefon.ts`, planens beslut 8): ett fönster mindre än 800×500 px eller
  pekskärm utan mus ger en rad längst ned (för dator, vrid telefonen om den står upp, vyerna nås med ord eftersom Tab och
  Esc saknas). Ingen spärr: menyn och uppdragen går under raden. Stäng sparar valet under den gamla webbens nyckel för
  "Spela ändå" (`k114.spelaAndå`), så att den som redan valt får slippa. Knappen tar aldrig fokus från orderraden.
- **Textual-menyns Flerspel** (`ui/menu.py` `MULTIPLAYER_URL`) leder till startsidan, där Världen och Flerspel står i
  menyn. Klientens väg för uppdrag utan worker (`Miljo.uppdrag`, till Textual-versionen på `../?scenario=`) är borta:
  på startsidan hade den lett utanför sidan.
- **Prov:** `e2e/flytt.spec.ts` i alla tre webbläsarna (startsidan med titeln och ikonerna och utan `k114.zip`,
  `flerspel/` vidare med frågan och `#` till ett uppdrag, `k114.spelare` och inställningarna kvar efter flytten, raden
  på telefon), `test/telefon.test.ts` (vitest) och `tests/test_bygg.py` (bygget, `_site/` med klienten). Provat för hand
  med `_site/` under `/silent-service-txt/` som på Pages: `/` och `/flerspel/?scenario=kuba` hamnar rätt.
- Inte utlagt: 8.2 och 8.3 läggs ut tillsammans, så att ingen sida pekar på kod som tagits bort. Spelet (`sim/`) är
  oförändrat.

## 2026-12-20 – M8.1: kontrollpunkt C mätbar (bytet)

- **Varje uppdrag provas i workern** (`web/client/e2e/uppdrag.spec.ts`): ett Playwright-prov per nyckel i menyns
  uppdrag (23, också `karibien`): ordern på fjärrskrivaren, vakten klar, befälet, 5 spelminuter i tid 10 med några
  order och ett `ja`, utan fel på sidan eller i konsolen. `ovning-kort` går till slutet med slutrapporten och Enter
  till menyn. Lokalt gick alla i Chromium och WebKit (35–56 s per uppdrag, övningen till slutet 6 min).
- **Tre webbläsare:** `playwright.config.ts` har projekten chromium, firefox och webkit; uppdragen, startsidan och
  ensamspelet går i alla tre, servern och rummen bara i Chromium. `tester.yml` kör `e2e` som ett jobb per webbläsare
  (tre prov åt gången). `tests/valj.py` kör lokalt bara Chromium och hoppar över `@uppdrag`.
- **Startsidan utan server** (`e2e/start.spec.ts`): servern på en port där ingen lyssnar. Menyn syns direkt, Världen
  och ett nytt rum säger att servern inte svarar, och ett uppdrag går. WebKit spärrar port 9 innan den försöker, så
  provets döda server är 8819.
- **Listan** över det spelaren hade i den gamla webben och **storleken och starttiden** står i `web/README.md`
  (Kontrollpunkt C), med provet "det spelaren hade i den gamla webben" för ljudet, talet, loggboken, telegrammen,
  `hjälp` och frågan innan sidan stängs. Luckan: varningen på telefon, som redan är en del av 8.2. Klienten utan
  workern är 0,65 MB; menyn syns på 0,1–0,3 s och första uppdragets order på 2,5–4,2 s lokalt (Pyodide och numpy 8,1 MB).
- Spelet (`sim/`) och klientens kod är oförändrade.
- **Rättat efter granskningen:** proven hade inte gått i Actions före commiten. Nu gröna i alla tre webbläsarna
  (Chromium 11,7 min, Firefox 12,0, WebKit 12,1, under 40 min-gränsen; Firefox för första gången). `?seed=` provas nu
  också: efter `ovning-kort` visar Inställningarna "Senaste uppdraget hade frö 5" (fröet ur workerns `hello`) medan
  fröets inställning är slumpad, så att en trasig läsning av adressen i `main.ts` faller.

## 2026-12-20 – Världsoraklet: larm mot sanningen med flera båtar

- **Ett orakel för världen** (`kalibrering/varldsorakel.py`): 2–8 båtar i karibien genom rummet (`sim/net.py`) som
  servern kör dem, en bot per båt (passiv, ja, verktyg, undvik ur `varld.py`, skjut som skyttens, eller blandat),
  kaptener som loggar ut och in (starpom, vila, väckning) och båtar som slutar och ersätts (`Sea.renew`). Efter varje
  sekund prövas reglerna: sänkt båt utan utfall, rapporter efter slutet, vilande båt som rör sig, hörs, pejlas eller
  skadas, båt i havet utan befäl, tiden ute utan slut, havet slut utan att världen slutat, sanningens id i rapporterna,
  sonar som hör sin egen båt, och `orakel.py` per båt. Loggarna som skyttens (`sok.py varld-<bot> --larm`).
- **`orakel.py`** går genom `g.boat` i stället för `world.own`, och grundstötningen och det sänkta neutrala fartyget är
  krokar (`_grounded`, `_mine`) som världsoraklet gör till båtens egna. Skytten är oförändrad.
- **Det kända felet fångas** (`tests/test_varldsorakel.py`): en egen torped som sänker en annan båt (`weapons._sink`)
  sätter bara `sunk`, utan utfall; båtens spel går vidare och dess besättning rapporterar (bl.a. `sonar.nuclear`, "Enorm
  detonation", för en vanlig torped). Rättas i 7.0.
- **Körningen** (4 båtar, 12 h, frön 1–4, blandat och skjut): inget larm i regel 1–6; ur `orakel.py` tjat (sonars
  djupändring mot sjunkbomberna, radions kortrapport), låg fart kvar 3 gånger och en säker men fel lösning (siffrorna i
  `kalibrering/README.md`, Buggjakt). Skjut-boten fick ingen säker lösning på 12 h och sköt aldrig.
- Spelet (`sim/`) är oförändrat.
## 2026-12-20 – Lägesbyggaren (`kalibrering/lage.py`)

- **En felsökningsfråga på en rad** i stället för ett nytt skript: läget ur ett scenario och frö (`--scenario`,
  `--seed`, världen med `--batar N` som `world_patrol_room` + `Sea`, rummen), ur en sparfil (`Game.to_state`) eller ur
  ett områdes fil från servern (`omraden/<nyckel>.json.gz`, läst med `server.omrade.migrate`, sparad tillbaka som område).
- **Ändringar** med `-a` eller en JSON-fil (`--fil`): placera en båt eller kontakt relativt en annan (`B2 = 2 nm 000
  från B1, djup 120`), nya kontakter med scenariernas AI (`+jagare DD9 = … jakt B1`; handel, fiske, foxtrot, ubåt),
  order genom besättningen (`5m B1 > kurs 180`), `bort`/`rensa`, `sjö`, `klocka`, `vakna`. Uppvärmningen körs först
  (`--utan-uppvarmning` hoppar över den).
- **Utskrift:** rapporterna per båt med klocka och tid sedan start, sanningen mellan valda enheter (`--par`, `--var`),
  plottet mot sanningen (`--plott`), översikten och sjökortet i text, `--spara`, `--sanning`, ja-boten (`--ja`).
  Exemplen i `kalibrering/README.md` under Lägesbyggaren. Tester: `tests/test_lage.py`.
- **Vad det visade direkt:** två båtar på 2 nm (80 m, 5 kn) i Karibien hör inte varandra på 20 min; på 0,5 nm med den
  ena i 12 kn klassar den andra den som atomdriven ubåt efter 2 min.
- Spelet (`sim/`) är oförändrat (fingeravtrycket).
## 2026-12-20 – Webbklientens översikt som terminalens, mörka färger som standard, sjökortets färger för sig

Kaptenen jämförde skärmbilder av Textual-grafiken och klienten: översikten var för gles (bara kontakttabellen,
uppdraget och en djupstapel; loggen tog resten).

- **Översikten som den gamla** (`web/client/src/vyer/oversikt.ts`, `skarm.ts`, `stil.css`): samma paneler och ungefär
  samma disposition som `ui/overview_render.py`, ritade med klientens egna ritare. Vänster spalt SJÖKORT (kortet kring
  vårt beräknade läge i den skala som rymmer lösningarna, minst 3 nm), VATTENFALL (10 min med kontakternas rader) och
  DJUP (profilen senaste timmen); höger spalt KONTAKTER, gyrot med bäringsrepeatern bredvid UPPDRAG/PERISKOP och
  systemtavlans paneler (TRIM, SONAR, VAPEN …, de lugna på raden "allt i ordning"). Rubrikerna med ryskan exporteras ur
  `PANEL_RU` (`web/exportera.py`, `ord.json` `oversikt`). Loggen tar en femtedel av höjden (förut 40 %), och
  DJUPMÄTARE står bredvid den som terminalens: en rad per djup i djupordning (`vyer/djup.ts`, `render_gauge`), inte
  längre en stapel. Panelerna följer fönstret.
- **De mörka färgerna är standard** (`tema.ts` `STANDARD`, `index.html`): en ny spelare får mörk bakgrund med ljus och
  färgad text, som terminalen. Ett sparat val (`k114.farger`) gäller som förut; ordet `färger` och knappen står kvar.
- **Sjökortet ljust eller mörkt för sig** (`tema.ts` `sattKort`/`bytKort`, `orderrad.ts`, `skarm.ts`): orden
  `sjökort ljust`, `sjökort mörkt` och `sjökort färger` (växla), och `*` i sjökortsvyn; sparat (`k114.sjokort`). Utan val
  följer kortet spelets färger. Gäller sjökortsvyn och översiktens kort; rött ljus ligger ovanpå. Värdena står i två
  block i `stil.css` som testet håller lika med spelets dag- och nattkort (`test/tema.test.ts`).
- Tester: `test/oversikt.test.ts` (panelerna, ritarna, skalan, repeatern, djupmätaren), `test/tema.test.ts` (standarden,
  kortets val, växlingen, CSS-blocken och rött ljus), `test/skarm.test.ts` (orden och tangenten), e2e (`*` i sjökortet).
  Inget i `sim/` ändrat; ingen ny data behövdes.
## 2026-12-20 – M6.7–6.8 rättat efter granskningen

- **Kaptenen sov kvar i 1× utan att veta varför** (`sim/stations/starpom.py` `keeps_time_scale`, `on_suggestion`): ett
  larmförslag som starpom själv verkställde inom mandatet (konvoj-kort frö 3: vakthavandes "Radarn är mycket stark.
  Föreslår djup 60") sänkte tiden till 1× genom `Game`, men starpom väckte inte: ingen telefon, ingen lampa. Nu står
  sömnens takt kvar, lampan tänds (skälet `alarm`, larmets text) och beslutet står i lägesrapporten; fara och frågor
  väcker som förut. Felet fanns före 6.7–6.8 och gäller Textual också. Det förra steget sade fel: i konvoj-kort och
  konvoj-mot väckte starpom inte genast, tiden gick bara ned. Med rättelsen (frö 3): kuba, kuba-kort, duell, svansen-kort,
  jagad, jagad-kort, sundet*, clyde*, konvoj, ovning*, krig* och karibien ringer; arktis, arktis-kort, duell-kort,
  duell-torped, konvoj-kort och konvoj-mot lämnar tillbaka befälet (fara, kaptenen i centralen). Test:
  `test_starpom.py` (larmförslaget håller sömnen och tänder lampan).
- **Hytten prövas i alla scenarier** (`tests/test_webbworker.py`, långsamt, ett fall per scenario): sömnen i 60× slutar
  i att telefonen ringer, att befälet lämnas tillbaka eller att sömnen står kvar, aldrig 1× i hytten utan att det ringer
  (föll i konvoj-kort och konvoj-mot före rättelsen).
- Spelet med kaptenen i centralen är oförändrat (fingeravtrycket).

## 2026-12-20 – M6.7–6.8: hytten i scenarierna

- **Det mesta fanns:** hytten i klienten (5.3) går i workern som mot servern, `sov` ger 60× (`starpom.SLEEP_SCALE`)
  och `Room.scenario` har inget tak med en båt. Båtens ljud dämpas i hytten (`mal.ts` `dampat`, som `ambience.muffled`,
  provat mot `ljudmal.json`), och telefonen och knackningen är larmen till `xo.ring` och `xo.orderly`.
- **Provat i alla scenarier** i workern (`web/worker.py`, CPython): `starpom har befälet`, `sov`, 60× tills starpom
  ringer (kuba frö 3 efter ~34 min speltid, kuba-kort efter 5–13 min). I duell-torped, jagad, konvoj-kort och
  konvoj-mot går tiden inte upp (torpeden i vattnet, jagade, konvojen nära): starpom väcker genast, som i Textual.
  (Rättat efter granskningen, ovan: i konvoj-kort och konvoj-mot gick tiden ned till 1× utan att han väckte.)
  Test: `tests/test_webbworker.py` (sömnen i 60× med en titt var `FRAME_S`, ringer, `svara`, `jag har befälet`).
- **I Chromium med Pyodide** (e2e `ensam.spec.ts`, kuba-kort frö 5): hytten öppnas, `sov` ger 60× i huvudraden,
  712 spelsekunder på 12,4 s (57×) tills telefonen ringer, Enter svarar och `jag har befälet` stänger hytten.
- **Rösten där kaptenen är** (`ljudbord.ts` `talEffekt`, `tal.ts`, som `audio.speech_effect`): starpom i telefonen i
  hytten och stationerna utanför centralen i högtalartelefonen läses med volymen 0,9, viskningen i tystnad i båten
  0,5 (`ord.json` `tal_effekt`, `fjarr_roller` ur `audio.EFFECT_GAIN`, `REMOTE_ROLES`). Talsyntesen går inte genom
  mixern, så det finns inget band eller filter; centralen genom skottet hörs inte alls, som förut (`franCentralen`):
  en lägre röst skulle ändå säga orden. Tester: `tal.test.ts`, `ljud.test.ts` (telefonen och knackningen i hytten).
- Spelet (`sim/`) är oförändrat.

## 2026-12-20 – M5.6 rättat efter granskningen

- **Menyn lovade en ny båt i ett hav som är slut medan kaptener är kvar** (`web/client/src/meny.ts` `omradesRader`):
  med `borjar_om: "havet"` sade menyn att världen börjar om och "ni får en ny båt", men så länge en kapten är inne
  får den som har en båt i havet sin gamla båt och ser slutet (`Area._boat_for`); världen börjar om först för en kapten
  utan båt där, eller när den siste gått och området öppnas igen. Nu säger raden det, med kaptenerna kvar (`kaptener`).
- **Dygnet och datumet hörde inte ihop** (`server/omrade.py` `sea_day`, `Areas.status` `dygn`, `dygn_av`): klienten
  räknade dygnet ur havets sekunder, datumet räknas efter klockan (start 06.30), så de sista 6,5 timmarna varje dygn
  stod t.ex. "dygn 1, 29 oktober". Nu räknar servern dygnet som datumet och klienten visar bara; veckan i Karibien är
  8 datum (28 oktober 06.30 till 4 november 06.30), "dygn 2 av 8".
- **En spelare från före 5.6 fick "ni får en ledig båt"** (`omradesRader`, `Varlden.nyckel`, `main.ts`): epoken i
  menyn kommer ur `k114.epoker`, som skrivs först vid ett inträde efter 5.6. Har spelaren en nyckel för servern men
  ingen sparad epok (eller läget saknar epok) säger raden nu att hans båt väntar om han har en, annars en ledig.
- **Ingen halv `.tmp` kvar** (`server/sparande.py` `write_parts`): gick havet inte att koda halvvägs (`StateError`)
  låg den halvskrivna filen kvar bredvid sparfilen; nu tas den bort och felet går vidare. Huvudfilen var aldrig i fara.

## 2026-12-20 – M5.6: världen i menyn, och lasten med flera områden

- **Världen i menyn** (`web/client/src/meny.ts`, `main.ts`; texterna i `server/omrade.py` `AREA_MENU`, `ord.json`
  `meny.omraden`): "Världen – norr om Kuba" står först i flerspelet. Beskrivningen säger vad världen är och läget, som
  menyn frågar servern om när den visas: epoken, havets dygn och datum ("Epok 1. Havet är inne på dygn 2 av 8, 29
  oktober."), om världen börjar om när nästa kapten går in (havets tid slut, eller en driftsättning som inte gick att
  migrera), kaptenerna inne just nu och ett fullt område eller en full värld. Webbläsaren minns epoken där spelaren
  senast gick in (`k114.epoker`, ur hälsningen), så menyn säger före inträdet om spelarens förra värld har slutat;
  förut fick han veta det först i loggen efteråt (5.5). Enter går in; ett nej ("området är fullt") ger menyn tillbaka
  med raden markerad. `?omrade=karibien` finns kvar.
- **Läget ur servern** (`GET /k114/omraden`, `server/app.py`, `Areas.status`): lobbyn öppnar inget område för det.
  Områdets process skriver läget bredvid sparfilen (`omraden/<nyckel>.lage.json`: epoken, kodens epok, havets tid och
  slut, om havet är slut) när området öppnas och varje gång det sparas (`Area.summary`). Inga spelare och inga nycklar;
  läsbart från `origins` med CORS.
- **Sparandet tog halva minnet** (`sim/state.py` `save_text`, `Sea.state_text`, `server/sparande.py` `write_parts`,
  `Area.state_parts`): området byggde hela havet som en dict och sedan som text var 5:e spelminut, med 8 båtar efter 6 h
  ~140 MB Python-objekt (sparfilen 17 MB som JSON), och minnet gick inte tillbaka. Nu kodas havet ett objekt i taget
  och packas medan det skrivs; filen är densamma (provat: samma JSON). Spelet är oförändrat (fingeravtrycket).
- **Lasten med flera områden** (`kalibrering/omraden_last.py`, ny): servern startad lokalt med en tillfällig datamapp,
  en bot per båt genom lobbyn i tid 10 (ja var 20:e s, kurs var 30:e spelminut, tiden igen 3 s efter ett larm), 6 h,
  minnet och processorn per process med `ps`. Flera områden är mätningens kopior av Karibien (`karibien_prov1` …,
  `K114_PROVOMRADEN`, bara i mätningens server). På Macen, före ⇒ efter sparandet i bitar:

  | båtar | områdets minne (topp) | områdets processor | allt (lobbyn och områdena) |
  |---|---|---|---|
  | 8 i ett område | 222 (242) ⇒ 151 (151) MB | 36 ⇒ 33 % av en kärna, 5,0 ⇒ 4,8 ms per båt och spelsekund | 251 ⇒ 193 MB, 37 ⇒ 34 % |
  | 4 + 4 i två | 153 + 133 (153, 145) ⇒ 95 + 102 (96, 103) MB | 18 + 14 ⇒ 16 + 18 % | 333 ⇒ 246 MB, 32 ⇒ 35 % |

  Lobbyn 29–49 MB och under 1 %. **Målet från 3.7** (8 båtar i tid 10 ~¼ kärna och ~110 MB här efter 6 h) **är inte
  nått**: ~⅓ kärna och 151 MB (havet i processen, `varld_last.py`, 29 % och 120 MB; servern lägger till sändningarna
  och ramarna). Det ryms i 256 MB och 100 % (på servern ~2,5 gånger långsammare per kärna: ~0,85 kärna), men två
  områden med 4 tar mer än ett med 8 (varje process börjar på ~60 MB). Kvar: att **öppna** ett område med 8 båtar efter
  6 h tar ~215 MB på Macen (hela filen läses som en dict, ~140 MB, innan havet byggs), och med lobbyn är det över 256 MB.
  Mäts på servern i nästa steg (`docs/TODO.md`).

## 2026-12-20 – M5.5 rättat efter granskningen

- **En sparfil med fel form öppnar kopian** (`server/omrade.py` `migrate`, `_check`, `SHAPE_ERRORS`): en fil som går
  att läsa men saknar ett fält (`token` i version 1, `code_epoch`, platser som inte är platser) gav KeyError eller
  TypeError ur `Area.__init__`, så området gick inte att öppna alls och varje inträde fick "området stängdes", fast
  kopiorna var hela. Nu prövas formen i migreringen och en sådan fil är som en trasig: nästa kopia, annars en ny epok.
- **Den nyaste kopian är inte huvudfilen** (`Store.save`, `Store.backup(link=False)`): kopian när det sparas var en hård
  länk till filen som nyss skrevs, samma fil på disken, så en skada på huvudfilen skadade också den nyaste kopian
  (och testet av en halv fil skrev genom länken och prövade aldrig en halv fil). Nu en riktig kopia (0,7 MB i timmen);
  kopian när området öppnas är fortfarande en länk till filen som lästes, som skrivs om med en ny vid nästa sparande.
- **Kaptenen som är borta i två epoker får veta det** (`Area.former` är nu ägare ⇒ skäl, områdets fil version 4 med
  migreringen från 3): förut byggdes listan bara av den slutande epokens båtar och skälet skrevs över, så en kapten från
  epok 1 som inte kom tillbaka före epok 2:s slut fick aldrig `epoch_end`. Var och en får sitt eget skäl.
- **Världen börjar om medan någon ser slutet** (`Area._restart`, `SEA_OVER`): epoken slutade bara när områdets process
  startade, så så länge en kapten satt kvar efter att havets tid tagit slut fick varje ny spelare "området är fullt".
  Nu börjar världen om när en spelare utan båt vill in i ett hav som är slut: den gamla världen sparas och arkiveras,
  kaptenerna som såg slutet får "havets tid är slut: världen börjar om, gå in igen" (och `epoch_end` när de kommer
  tillbaka), och det nya havet byggs ur ett frö som följer av det gamla. En kapten med en båt i den gamla världen ser
  fortfarande slutet när han går in.
- **Havet står inte still när den sista båten i det slutar** (`sim/sea.py` `Sea._ready`): världen gick när alla båtar
  bett om sekunden och "inte alla slutat", men lediga båtar i vila har inte slutat. När den enda båten i havet slutade
  (havets tid slut, eller båtens egen patrull) medan de lediga vilade steg världen utan slut i `Sea.request`, och
  områdets process stod still med 100 % processor. Hittat när testet för världen som börjar om körde havet till slutet.
  Nu går världen bara när någon båt är kvar i havet (inte slutat och inte i vila).
- Spelet är oförändrat (fingeravtrycket; i `sim/` bara villkoret i `Sea._ready`, som är detsamma när ingen båt vilar).
  Tester i `tests/test_sparande.py`: fel form med en hel kopia (tre fall) och utan, version 3, en kapten borta i två
  epoker, världen som börjar om med en kapten kvar (havet kört till slutet), havet som stannar när den sista båten i
  det slutar, ingen kopia samma fil som huvudfilen, och den halva filen på riktigt.

## 2026-12-20 – M5.5: sparandet på servern och epoken

- **Packad sparfil** (`server/sparande.py`): världens område sparas som `omraden/<nyckel>.json.gz` (gzip nivå 6, med
  `fsync` och `os.replace`). 8 båtar efter en timme: 3,6 ⇒ 0,7 MB, 0,03 s att packa; `to_state` tar 0,17 s. När det
  sparas är som förut: var 5:e spelminut (högst var 30:e sekund), när en kapten går, när den sista gått och vid SIGTERM.
  En opackad `<nyckel>.json` från 5.1–5.4 läses och ersätts av den packade.
- **Säkerhetskopior** (`Store.backup`): i `omraden/kopior/`, en när området öppnas (om den senaste är äldre än 10 min)
  och högst en i timmen när det sparas, som hårda länkar (de kostar inget förrän filen skrivs om); de 12 senaste
  behålls. Går huvudfilen inte att läsa (en halv fil, en trasig disk) öppnas området ur den senaste kopia som går, och
  den trasiga läggs i arkivet.
- **Epoken** (`Area._new_epoch`, `sim.state.EPOCH`): ett område har ett epoknummer. Världen börjar om när havets tid
  är slut eller alla båtar slutat (förut `.slut.json`) och vid en driftsättning som inte går att migrera: filens epok
  är äldre än kodens `EPOCH` (höjs för hand när en ändring i `sim/` inte går att migrera), havet byggt för färre båtar,
  eller varken filen eller någon kopia går att läsa med den nya koden (förut `.olasbar.json` och `.farre.json`). Filen
  och kopiorna läggs i `omraden/arkiv/<nyckel>-epok<n>-<tid>/` (3 epoker kvar). Kaptenerna som hade en båt i den gamla
  världen (ägarnas SHA-256 i `former`) får en gång `epoch_end` i hälsningen, och klientens logg säger "Staben har
  kallat hem alla båtar: världen har börjat om (epok 2) …" eller "Havets tid är slut …". Områdets fil version 3
  (migreringen från 2: epok 1).
- Provat lokalt: lobbyn med en egen datamapp, en båt i tid 10 i 40 s (sparad under spelet med en kopia), sedan en fil
  med lägre epok: nästa inträde fick `epoch_end: driftsattning`, epok 2, och den gamla världen med kopian låg i arkivet.
- Spelet är oförändrat (fingeravtrycket; `sim/` fick bara konstanten `EPOCH`). Tester: `tests/test_sparande.py`
  (filen, kopiorna, en opackad fil, en trasig fil ur kopian, epoken vid driftsättning och en gång till kaptenen, ett hav
  som koden inte kan läsa, arkivet), `test_omraden.py`/`test_flera_batar.py`/`test_vila.py` efter den packade filen,
  `skarm.test.ts` (raden i loggen).

## 2026-12-20 – M5.4 rättat efter granskningen

- **Ett område låser sig inte** (`server/omrade.py` `Area._renew`, `Sea.renew`, `Room.renew`, `varld.renewed_boat`):
  en båt som slutat låg i vila för gott, så sju båtar som slutat och en frånvarande ägare gav "området är fullt" för
  alla andra, och havet stod still eftersom ingen kapten med levande båt fanns. Nu ersätts en båt som slutat (och vars
  kapten inte ser slutet) av en ny, ledig båt med samma namn, en ny besättning och ett eget id när någon behöver en:
  nyckelns egen båt först, annars den som slutat längst sedan. 8 båtar i havet samtidigt, inte 8 under havets livstid.
- **Slutrapporten är båtens** (`World.tally`, `mission["by_boat"]`; `Game._end`, `goals.report_summary`,
  `council_summary`, `theatre.task_summary` med `boat`): med flera båtar räknades torpederna, rapporterna, jagarens
  kontakter, sjunkbomberna, sambandstiderna, kärnvapenrådet och krigsuppgifterna för hela havet, så en båt som gått in
  sent fick de andras. Nu räknas allt per båt: torpederna båten skjutit, rapporterna den sänt, kontakterna på den,
  sjunkbomberna inom 3 nm (`CHARGE_NEAR_NM`), sambandstiderna från inträdet, dess råd, uppgifter, sänkningar
  (`war_sunk` med `boat`) och pejlingar. Med en båt som förut.
- **Patrullen räknas från inträdet** (`World.boarded_t`, `World.boat_patrol_end`, `World.sea_end`,
  `WorldTheatre._recall_at`, `WorldTheatre.boarded`, `Station.patrol_end`): staben kallade hem efter 48 h världstid och
  havet slutade vid 60 h för alla, också för den som gick in efter 40 h, och telegram som samlats medan båten låg ledig
  kom timmar gamla. Nu kallar staben hem 48 h efter inträdet och båtens tid är ute 60 h efter det ("Tiden ut" i
  översikten och starpoms varning följer); havet har en egen tid, 7 dygn (`varld.SEA_S`, kalendern och sambandstiderna
  dras så långt), och nära den kommer hemkallelsen så långt före som patrullen annars har. Vid inträdet töms stabens kö
  utom blockadlinjens senaste läge, B-36 meddelas på nytt och staben vet var den satte båten. Med en båt som förut.
- Fingeravtrycket är detsamma (`separate`, `sea_end` och den längre kalendern bara med fler än en båt). Tester i
  `tests/test_flera_batar.py`: området som inte låser sig (också efter sparandet), slutrapporten per båt, patrullen
  från inträdet.

## 2026-12-20 – M5.4: flera båtar i samma område

- **Åtta båtar per område** (`server/omrade.py`, `BOATS`): ett område byggs med 8 båtar. De som ingen haft väntar i
  vila utanför havet (`Sea.rest`) och kostar inget att stega; den som går in tar en (`Seat.connect` ⇒ `Sea.wake`).
  En båt som går in i ett område som redan gått börjar sin patrull då (`events.Boarded`): sambandstiderna som gått
  räknas inte som missade, besticket räknas från inträdet och vakthavandes tystnad från nu. Platsen heter `ledig` tills
  någon tagit den, och klientens platsrad visar inte de lediga i ett område.
- **Takten** (`sim/net.py`, `Room.shared_cap`, `SHARED_SCALE_CAP` = 10): den lägsta önskan bland kaptenerna som förut,
  och högst 10× när mer än en båt är i havet (också starpoms båtar, som kostar lika mycket). Ensam i havet går sömnen
  och mässen i 60× som i 5.3. Samma tak gäller lobbyns övningsrum (beslut 5: tid 10 på servern); på samma dator (TCP,
  workern) inget tak. Klientens huvudrad visar havets takt och kaptenens önskan efter pilen när de skiljer sig
  (`TAKT 10× ▸ 60×`, `VARLDEN.md` § 2).
- **Varje båt slutar för sig** (`World.separate`, `World.boat_outcomes`, `Sea.retire`; världspatrullen med fler än en
  båt): sänkt, `avbryt patrullen`, tvingad upp, ett civilt fartyg sänkt med båtens egen torped (`mission["sunk_by"]`)
  eller hemkallad och ute (`PatrolGoal`) slutar bara den båten; den tas ur havet och de andra går vidare. Förut slutade
  hela havet för alla när en båt sjönk. Spelarens nyckel får då en ny ledig båt i samma hav (platsen `slut`); havet
  börjar om först när världen slutar (tiden, eller alla båtar klara).
- **Lobbyn säger nej till den nionde** (`Areas.enter`, `AreaFull`): "området är fullt" vid 8 kaptener i området,
  "världen är full, försök senare" vid 8 i alla områdena tillsammans (`MAX_WORLD_BOATS`; 256 MB och en kärna, planens
  3.7). En sparfil från före 5.4 (en båt) börjar om och står kvar som `<nyckel>.farre.json`.
- Provat lokalt: två kaptener i samma områdesprocess över lobbyn (websocket), samma klocka och den lägsta takten. Med
  åtta båtar är processen 50 MB direkt efter bygget; en båt i havet i tid 10 som förut, två båtar ~2,4 gånger så mycket
  processor per spelsekund (sparfilen 1,2 MB efter en timme med två båtar).
- Fingeravtrycket är detsamma (alla scenarier): `separate` finns bara med fler än en båt, `Boarded` bara när en ledig
  båt går in. Tester: `tests/test_flera_batar.py` (åtta båtar, den nionde, taket, övningsrummen, båten som kommer sent,
  varje båt för sig, det civila fartyget, lobbyns nej, en gammal sparfil, två kaptener över nätet), `test_omraden.py`
  efter åtta båtar, `skarm.test.ts` (platsraden i ett område, takten i huvudraden).

## 2026-12-20 – M5.3 rättat efter granskningen

- **Besticket följer med ur vilan** (`sim/sea.py`, `sim/events.py` `Relocated`, `stations/navigation/station.py`): flyttade
  `Sea.wake` båten till en säker plats sa den det inte till någon, och besticket stod kvar där båten låg (4 nm fel i
  provet, kvar efter 10 min). Nu är flytten starpoms gång dit: navigatörens bestick följer med, osäkrare som för gången i
  5 kn (σ + 0,1 nm per sjömil), och starpom säger i lägesrapporten hur långt och i vilken kurs han flyttat båten.
- **Vilande båtar räknas** (`World.all_boats`; `goals.py`, `campaign.py`): världspatrullen slutade för hela området när
  båtarna som var kvar i havet var klara, medan en båt som inte kallats hem vilade. Nu räknar `PatrolGoal` och duellens
  utfall de vilande, och stabens telegram och beredskapens meddelanden ställs i kö också åt dem (inget avgörs eller ges
  medan de vilar).
- **Tyst överlämning vid utloggningen** (`sim/net.py`, `Seat.hand_over`, `events.BY_ROOM`): starpoms «Jag har befälet,
  kapten» kom i samma ögonblick som lägesrapporten när kaptenen kom tillbaka, vid varje återanslutning, och ordern
  räknades som kaptenens. Nu ger rummet ordern (`by=BY_ROOM`): ingen kvittens och ingen inmatning.
- **Mässen i rummets takt** (`stations/mess.py`, `Game.real_scale`, `Room.advance`): motspelarna räknade med båtens egen
  takt (60×) när rummet gick i den andra kaptenens 1×, och ett kort tog 2 minuter. Nu räknar de verkliga sekunder i den
  takt havet faktiskt går.
- **Platsen `vila` i klienten** (`spel.ts`, `skarm.ts`, `stil.css`; orden ur `net.SEAT_WORDS` via ord.json): «kaptenen
  borta, båten vilar» i stället för den råa strängen.
- Fingeravtrycket är detsamma (alla scenarier, mot b346f33): inget av det rör en båt utan rum. Tester: tre nya i
  `tests/test_vila.py` (och xo.took i den gamla om utloggningen ensam), mässens takt mätt i 60×, 1× och i ett rum med två båtar (`tests/test_massen.py`), platsraden
  (`skarm.test.ts`).

## 2026-12-20 – M5.3: hytten i världen och mässen

- **Hytten i webbklienten** (`web/client/src/vyer/hytt.ts`, förlagan `ui/cabin.py`): när starpom tar befälet öppnas
  hytten av sig själv, och den stängs när kaptenen har befälet igen; i Tab-ordningen bara då. En scen i SVG i trä och
  lampsken: «Каштан» med lampan (släckt, lyser, blinkar när det ringer), almanackan med orderns dag, skeppsklockan,
  repeatrarna för kurs och djup, dörren med ljuset under, skrivbordet med nattlampan och kojen (zzZ när kaptenen sover).
  Under den starpoms stående order och raden om telefonen eller beslutet, ERT BESLUT som en lapp med stationens egna
  ord, och Enter på en tom rad svarar. Samma vy i workern (scenarierna) och mot servern. Ordet `hytt` står i handboken.
- **Utloggningen är hytten** (`docs/VARLDEN.md` § 7; `sim/net.py`, `sim/sea.py`, `server/omrade.py`): går den siste
  kaptenen i ett område tar starpom befälet genast och havet står still; den som kommer tillbaka får befälet av
  starpom med lägesrapporten (`xo.handback`). Hade kaptenen redan lämnat över (sover, mässen) behåller starpom det
  tills han kommer. Spelar andra i området för starpom båten efter 2 min, och efter 15 spelminuter (`REST_AFTER_S`) går
  den till vila: ur havet (`Sea.rest`, `World.resting`), där den inte hörs, syns, kan sänkas eller håller tillbaka
  takten, och tillbaka där den låg (`Sea.wake`) eller på närmaste säkra plats om en fiende eller en annan båt är
  närmare än 4 nm. Med en båt per område (till 5.4) gäller vilan rummen med flera båtar.
- **Mässen** (`sim/durak.py`, `sim/stations/mess.py`; beslutat 2026-12-19): hyttens andra läge, ingen ny vy.
  `mässen` ⇒ starpom har befälet och tiden går i 60×; kaptenen spelar podkidnoj durak mot två platser som bara är
  kortens baksidor på bordet (inga figurer, inga namn, inget prat; regeln mot besättningsfigurer står kvar).
  `lägg 3`, `slå 3`, `ta upp`, `klar`, `ny giv`, `spela vidare`, `lämna mässen`. Motspelarna lägger efter fasta regler
  med 2 verkliga sekunders mellanrum, bara medan kaptenen sitter vid bordet. Det som väcker i hytten avbryter, och i
  mässen också sonar och lampan (1×); ringer telefonen spelas inga kort förrän kaptenen svarat, och larmet tar honom
  till centralen med korten kvar på bordet. Slumpen ur kortspelets egen ström (`rng_for("mässen")`). I klienten är
  mässen duken med motspelarnas baksidor, leken med trumfen, omgångens par och kaptenens hand numrerad med det som
  går upplyft, och ovanför mässens skott med lamporna, samovaren, klockan och telefonen; i Textual samma bord i tecken.
- **Väckningen** fanns (`stations/starpom.py`): kontakt, konvoj, telegram, larm. Stigande beredskap når besättningen
  som stabens telegram (`campaign.NOTICES`), och telegram ringer.
- **Fingeravtrycket är detsamma** (alla scenarier, 2 frön, mot a76f9f3): ingen bot spelar kort, och
  `StatusSnapshot.cards` står utanför `repr` (fingeravtrycket hashar ögonblicksbildens repr). `kontroll.py` behövdes
  inte: spelet är oförändrat.
- Tester: `tests/test_massen.py` (reglerna och att varje giv slutar i 43 frön utan att ett kort försvinner, orderna,
  avbrotten, slumpströmmen, sparandet), `tests/test_vila.py` (vilan, tillbaka där den låg och till en säker plats,
  sparad med havet, ensam i området), `web/client/test/hytt.test.ts` mot den nya fixturen `hytt`.

## 2026-12-20 – M5.2 rättat efter granskningen

- Servern skapar aldrig spelarens nyckel längre: klienten skapar den själv (128 slumpade bitar, `crypto.getRandomValues`,
  `nySpelarNyckel`) och sparar den i `localStorage` innan den första gången går in (`iOmradet`), och skickar den alltid.
  Förut gav servern båten till en nyckel den just skapat och sparade ägaren innan klienten hade sparat nyckeln: en
  gammal cachad sida (annan version), en flik som stängdes innan hälsningen kom, eller vilken klient som helst som
  skickade `enter` en gång band båten för gott till en nyckel som ingen hade, och med en båt per område var området
  fullt för alla, också för spelaren själv. Nu svarar servern "ingen spelarnyckel: ladda om sidan" (`spelare.NO_KEY`,
  i lobbyn innan någon process startas och i `Area.enter`), och en webbläsare som inte sparar nyckeln går inte in.
- En nyckel per server (`k114.spelare` är `{server: nyckel}`): att gå in i världen på en annan server (`?server=…`, en
  lokal server) skrev förut över den förra serverns nyckel, och båten där kom ingen åt. 5.2:s enda nyckel
  (`{player, server}`) läses som förut och behålls.
- Kvar (TODO): en båt kan fortfarande tas av en klient som skickar en giltig nyckel och aldrig kommer tillbaka; hur
  länge en båt hör till en nyckel som inte kommer tillbaka (`seen`) är fortfarande öppet.
- Tester: `tests/test_omraden.py` (utan nyckel får ingen en båt och området står öppet; lobbyn säger nej utan
  nyckel), `web/client/test/anslutning.test.ts` (nyckeln sparas före första `enter` och är densamma efter en bruten
  förbindelse, en webbläsare som inte sparar går inte in, en nyckel per server, 5.2:s format, nyckelns form).

## 2026-12-20 – M5.2: spelaren och båten

- I världen hör båten till spelarens nyckel: en anonym nyckel (128 slumpade bitar) som servern ger i hälsningen första
  gången (`"player"`) och webbläsaren sparar i `localStorage` (`k114.spelare`, per server). Ingen inloggning, inget namn,
  ingen adress. Den som kommer tillbaka med nyckeln får samma båt, också efter att området stängts och öppnats igen;
  ingen annan nyckel får den, och en ny spelare utan båt får en båt som ingen äger eller "området är fullt". Med en båt
  per område (till 5.4) betyder det att den första spelaren har båten tills patrullen slutar: en sänkt eller hemkallad
  båt ger ett nytt hav, och samma nyckel får då en ny båt (`VARLDEN.md` § 8.1).
- Servern sparar aldrig nyckeln, bara dess SHA-256 (`owner`) och när båten senast hade sin kapten (`seen`), i områdets
  sparfil (version 2; en fil från 5.1 migreras, och platsens gamla nyckel blir ägarens). Platsens egen nyckel
  (`Seat.token`, rummens) går aldrig till klienten i världen (`token` är tom), och hälsningen säger om båten blev
  spelarens nu (`new_boat`: ordern skrivs då ut på fjärrskrivaren).
- Var det bor: `server/spelare.py` (nyckeln, formen, SHA-256), `server/omrade.py` (`Area.enter`, `owners`, `seen`,
  `migrate`), `server/app.py` (`{"op": "enter", "area": …, "player": …}`; något som inte ser ut som en nyckel ger en ny),
  `web/client/src/anslutning.ts` (`spelarNyckel`, `iOmradet`, `SPELARE`; nyckeln glöms aldrig av klienten, inte heller
  när spelaren lämnar), `main.ts` (`?omrade=karibien` går in i området direkt, för utvecklingen tills menyns rad i 5.6).
- Provat lokalt: servern med en tom datamapp och klienten mot den; nyckeln sparades, en omladdad sida kom tillbaka till
  samma båt med samma order, och ett område sparat i 5.1 med en båt som en annan nyckel hade sa "området är fullt".
- Tester: `tests/test_omraden.py` (båten hör till nyckeln och ingen annan, en ny båt i ett nytt hav, en nyckel som
  inte är en nyckel, migreringen från 5.1, lobbyn säger nej till en annan spelare), `web/client/test/anslutning.test.ts`.

## 2026-12-20 – M5.1 rättat efter granskningen

- Ett meddelande från klienten som är giltig JSON men inget objekt (`[]`, `5`, `"x"`) dödade områdets orderläsning
  tyst: processen läste inget mer, sparade aldrig och dödades efter 20 s, och allt sedan området öppnades var borta.
  Nu är det fel för den anslutningen bara (`Seat.handle` kräver ett objekt, `Area.message` fångar allt), en rad från
  lobbyn som inte går att läsa hoppas över, och orderläsningen sätter alltid stoppet (`finally`), så att området
  sparas när det stängs. Faller klockan sparas området och processen slutar.
- Området sparas också under spelet: när en kapten går och var 5:e spelminut, högst var 30:e verklig sekund
  (`SAVE_EVERY_GAME_S`, `SAVE_MIN_REAL_S`; 33 ms att skriva). En process som dödas (minnet, systemd) förlorar bara det
  senaste.
- En ny kapten utan nyckel som tar en båt som en annan kapten lämnat får en ny nyckel, aldrig den förres (den förre
  stängdes annars ute och den nye behöll nyckeln för gott). Vem som äger en båt är fortfarande 5.2.
- Hälsningens `seed` i ett område är ett eget nummer (`Area.public`, sparat med havet, telegrammets nummer i klienten),
  aldrig fröet: fröet bygger hela havets sanning (kalendern, konvojerna, B-36, botten), och en klient som läst det
  kunde räkna fram var konvojerna kommer.
- Tester: `tests/test_omraden.py` (meddelanden som inte är objekt, ny nyckel, hälsningens nummer, sparandet under
  spelet, och processen med skräprader som sparar när en kapten går och när den stängs), `tests/test_net.py`.

## 2026-12-20 – M5.1: en process per aktivt område

- På servern: världens område (världspatrullen norr om Kuba, en båt) går att gå in i från lobbyn med
  `{"op": "enter", "area": "karibien"}` (med platsens nyckel, `token`, tillbaka till sin båt). Lobbyn startar en
  process per område (`python -m server.omrade`) när den första båten går in, skickar orderna dit och sändningarna
  tillbaka, och ber den spara och stänga när den sista gått. Ett område utan båtar har ingen process, bara en sparfil
  (`<data>/omraden/karibien.json`: havet ur `Sea.to_state`, fröet och platsernas nycklar, inga personuppgifter); nästa
  båt går vidare där världen stod. En patrull som slutat (alla båtar sänkta, hemkallade eller avbrutna) står kvar som
  `karibien.slut.json`, och området börjar om med ett nytt frö. Hälsan har `omraden` och `i_omraden`, och `alla_rum`
  räknar öppna områden (bytet av version väntar på dem).
- Var det bor: `server/omrade.py` (`Area`: rummet, anslutningarna, klockan och sparfilen i en process, utan nät;
  processens ramar på stdout; `AreaProcess` och `Areas` på lobbyns sida), `server/app.py` (`_in_area`, `_deliver`,
  hälsan, SIGTERM), `--data` i `python -m server` (standard `$STATE_DIRECTORY` på servern, annars
  `~/.local/state/k114`), `StateDirectory=k114` i `deploy/k114.service`. Processen sparar också vid SIGTERM/SIGINT och
  när lobbyn dör (stdin tar slut). Tester: `tests/test_omraden.py` (sparat och inläst går vidare med samma rapporter,
  slutad patrull, ramarna; lobbyn med riktiga processer i `--slow`).
- Mätt på Macen: ett område öppnas på 0,3 s, processen är ~63 MB efter en spelad timme, sparfilen ~0,7 MB och 40 ms att
  skriva. Inget i `sim/` ändrat: fingeravtrycket och `kontroll.py` oförändrade. Klienten har ingen väg in än (*Världen*
  i menyn är 5.6), och vem som äger en båt avgörs i 5.2: utan nyckel tar en ny kapten båten om ingen har den.

## 2026-12-20 – Förlusterna i världspatrullen: jakten går att undkomma

- Kaptenens beslut 2026-12-19: "att vara jagad är inte dötid, och det ska vara möjligt att undkomma". Utrett med
  sanningen och botarnas rapporter: båtarna gick förlorade för att områdets patrulljagare (någon gång blockadlinjens)
  höll dem i timmar och fällde var 4:e min när de kom ikapp, tills skrovet brast. Besättningens råd (djupt och fort,
  djupbyte mot laddningarna, vänta med att sända nära ett hot, lämna platsen efter sändningen) var inte felet: en ny
  mätbot som i stället smyger under skiktet i 3 kn förlorades i alla 16 spel. Jakten var för hård.
- I spel: områdets jagare (patrullerna, jaktgrupperna, blockadlinjens) bryter en jakt de inte kommer någon vart med,
  30 min med båten utan att komma in och fälla eller sex skarpa fällningar, och går hem med sin grupp; en patrull
  ersätts senare av en ny som inte vet var båten är, blockadlinjens jagare går tillbaka till sin plats och jagar igen
  efter en timme. Beredskapen sjunker fortare efter 3 lugna timmar (halveringstiden 90 min i stället för 6 h), mot
  krisens golv. Scenariernas jagare är som förut (`DestroyerAI.give_up_s`, `patterns`, `gave_up_t`; tiden räknas från
  första anfallet, inte medan en jaktgrupp söker kring en pejling;
  `campaign.GIVE_UP_S`, `PATTERNS`, `PICKET_REST_S`, `WorldTheatre._broken_off`; `area.READINESS_QUIET_S`,
  `READINESS_QUIET_HALF_LIFE_S`). Tester: `tests/test_jakten_bryts.py`, beredskapen i `tests/test_campaign.py`.
- Maskin, i alla scenarier: snabbstoppade reaktorn igen under uppstarten föreslogs aldrig omstart igen, för ordern
  `starta reaktorn` stod kvar som bestående (en båt smög på batteriet i 6 h tills en eskort hittade den). Nu gäller
  ordern bara medan reaktorn startar eller är i drift (`EngineeringStation.order_in_force`;
  `tests/test_suggestion_withdrawn.py`). Fingeravtrycket och `kontroll.py` oförändrade.
- Riktmärket (`kalibrering/varld.py`): tiden som jagad räknas inte i luckorna (en jakt bryter en lucka), den jagade
  tiden står på en egen rad med riktmärket som förut som jämförelse; jakterna ur sanningen (undan, förlorad, pågår);
  mätboten `undvik` (också i `matning_ci.py`, inte bland standardbotarna).
- I Actions (16 frön, 24 h), före ⇒ efter: ja förlorad 12 ⇒ 3, jakterna undan 59 ⇒ 97 %, i luckor > 30 min 25 %,
  vägd 21 min (med jakten i luckorna 64 ⇒ 44 %, 53 ⇒ 25 min), jagad 66 ⇒ 36 % av tiden; verktyg förlorad 8 ⇒ 1, undan
  67 ⇒ 99 %, 17 %, 14 min (72 ⇒ 36 %, 89 ⇒ 19 min), jagad 83 ⇒ 45 %; undvik förlorad 16 ⇒ 13. Beredskapen median vid
  24 h 3,4 ⇒ 2,9 (ja) och 3,8 ⇒ 2,3 (verktyg). **Målet för dötiden (30 %, 20–30 min) är nått.** Nattens sändningar
  behövdes inte och är inte byggda. Fingeravtrycket oförändrat, `kontroll.py` som baslinjen. Siffrorna i
  `kalibrering/README.md` (Förlusterna).

## 2026-12-20 – M3b 3.14: riktmärket efter M3b

- Ingen ändring i spelet: slutmätningen av M3b (3.8–3.13) mot utgångsläget, och rapporten i planen
  (`docs/PLAN_VARLDEN_D3.md`, under M3b). I Actions, frön 1–8, karibien 24 h och krig 14 h som referens
  (`3-14-botar`, `3-14-krig`), lasten lokalt (`varld_last.py`, 1–8 båtar i tid 10, 2 och 6 h).
- Riktmärket, utgångsläget ⇒ efter: ja i luckor > 30 min 74 ⇒ 62 %, vägd median 83 ⇒ 49 min, telegram 4 ⇒ 14 per
  dygn; verktyg 68 ⇒ 80 %, 76 ⇒ 135 min; passiv 92 ⇒ 94 %, 669 ⇒ 340 min; krig som förut (ja 50 %, 30 min, verktyg
  48 %, 27 min). **Målet (högst 30 % och 20–30 min) är inte nått.** Nästan all dötid är jakt (ja 47 av 62 %, verktyg
  76 av 80 %; utanför jakten 15 och 4 %): beredskapen stiger till "stark" och stannar (median > 3 från 10–12 h, förut
  0,5–0,9), och patrulljagarna följer båten i timmar. Natten 00–06 är tommast (ja 70–90 %, verktyg 93–97 %). Ja-boten
  förloras i 5 av 8 (förut 0), verktyg 3 som förut.
- Lasten, 8 båtar i tid 10 efter 6 h: 22 ⇒ 29 % av en kärna, 105 ⇒ 120 MB, sparfilen 10,9 ⇒ 17,5 MB, fartygen 75 ⇒ 99;
  över målet från 3.7 (~¼ kärna, ~110 MB) men inom servern; mäts på servern i M5.6.
- Förslag, inte byggt (väntar på beslut): om jakten räknas som dötid; att jakten går att undkomma och tar slut
  (patrulljagaren ger upp, beredskapen sjunker mot golvet); en bot som undviker för mätningen; stabens sändningar på
  fasta tider också på natten. Siffrorna i `kalibrering/README.md` (3.14).

## 2026-12-19 – M3b 3.13: krisens kalender i världspatrullen

- Världspatrullen följer nu krisens dagar i spelets historia (kriget från morgonen den 28), samma i alla frön och aldrig
  för en båt. 28 okt 08.00: karantänen blir blockad, och **blockadlinjen** dras tvärs över lederna mot Kuba i norra
  delen; två jagare kommer in från norr och patrullerar var sin halva (pingar, skarpa regler, släpper en jakt 6 nm
  från linjen), och fraktfartygen mot Kuba stoppar vid dem och vänder. 12.00: Moskva beordrar de sovjetiska
  fraktfartygen att **vända** (som den 24 oktober 1962): de som är på väg girar hem, och inga fler går in. 18.00:
  **beredskapen** höjs till minst 1,5 och sjunker inte under det (en andra patrull som pingar, flyget oftare,
  jaktgrupperna fortare). 29 okt 00.30: **huvudstyrkan** för landstigningen går längs rutten norr (staben ger den som
  uppgift eller underrättelse som de andra). 12.00: linjen **flyttas** närmare Kuba, och samma jagare går dit. Staben
  telegraferar varje händelse till alla båtar (linjens ändar räknade från stabens bild av vårt läge, linjen i plottet),
  och Radio Moskva sänder igen från den 29 (regeringens förklaring, fartygen som återvänder).
- Var det bor: `area.Crisis` och `AreaDef.crisis` (händelserna "kris" i `Calendar`, en egen ström sist så att inget
  annat flyttas), `Readiness.floor`/`raise_floor`, `campaign.WorldTheatre._crisis`, `_draw_line`, `pickets`,
  `CrisisNews`, `CRISIS_TEXT`, `traffic.turn_soviet` och `TrafficGenerator.soviet_turned`, en sovjetisk led mot Kuba
  (0,5 fartyg i timmen) i `area.KARIBIEN`, `broadcasts.day_now` (radion hör dagens sändningar). Krigspatrullen
  (`KARIBIEN_KRIG`) har ingen kris. `varld.py` har en rad "krisen". Tester: `tests/test_crisis.py`.
- Riktmärket i Actions (16 frön, 24 h; före: med rättningen av avgångarna, `3-13-fore` ⇒ `3-13-slut`): ja i luckor
  > 30 min 62 ⇒ 64 %, vägd 51 ⇒ 53 min, förlorade 8 ⇒ 12; verktyg 63 ⇒ 72 %, 50 ⇒ 89 min, förlorade 11 ⇒ 8. 18 och 26
  fraktfartyg vände på order, sonar hörde linjens jagare 12 och 16 gånger, radion tog emot 21 och 14 av krisens
  telegram. Dötiden flyttade sig inte mot målet: krisen ger 1–2 telegram per dygn vid sambandstillfällena, och jakten
  (48 och 66 % av speltiden, mest av områdets patrulljagare) står i vägen som efter 3.11; golvet 1,0 i stället för 1,5
  gav samma (`3-13-slut-b`). Fingeravtrycket skiljer bara i karibien, `kontroll.py` som baslinjen. Sparprovet efter
  6 h tar frö 4 (frö 3 förloras nu före 6 h) och B-36-provet tiden då B-36 hålls nere i det nya havet.

## 2026-12-19 – M3b: världens nya avgångar faller inte bort

- En konvoj eller styrka som avgick längs en rutt i världspatrullen föll tyst bort när sidledsspridningen
  (`Route.side_nm`) la startpunkten strax utanför området plus `OUT_NM` (rutterna börjar 4 nm utanför kanten): 29 av
  200 avgångar på 16 frön och ett dygn, mest på rutterna norr och nordost. Nu prövas bara det som var på väg när området
  började och redan hunnit mer än 1 nm (`campaign.DEPART_RUN_NM`, `WorldTheatre._depart`); en ny avgång går alltid.
  Hittat när krisens kalender (3.13) skulle skicka huvudstyrkan. Bara karibien: fingeravtrycket oförändrat.
  Test: `tests/test_campaign.py` (200 avgångar). Riktmärket i Actions (16 frön, `3-12-ratt` ⇒ `3-13-fore`): ja i
  luckor > 30 min 64 ⇒ 62 %, vägd 56 ⇒ 51 min; verktyg 64 ⇒ 63 %, 52 ⇒ 50 min.

## 2026-12-19 – M3b 3.12 rättad: jagaren som håller B-36 har inte oss

- Gick en båt nära B-36 medan en jagare höll den nere (till exempel för att identifiera eller följa den) räknades
  jagarens datum på B-36 (σ 1 nm, alltså 3 nm) som att den hade oss: nedhållningen släpptes genast med skarpa
  insatsregler på B-36:s plats, beredskapen steg ("sedd") fast jagaren aldrig hört eller pingat oss, och staben
  telegraferade "HÅLLS NERE AV JAGARE" för en nedhållning som varat 10 s. Nu är datumet på B-36 jagarens
  `held_datum` (`sim/enemy.py`), och `World._hunting_us` räknar inte det (`sim/world.py`): bara när jagaren själv
  får en av våra båtar (pingar, utkik, pejling, ett eget datum) släpper den B-36 och jagar oss där vi är. Staben får
  veta nedhållningen först när den hållit 10 min (`subpatrol.HELD_NEWS_S`; `b36_held` räknas då).
- Skådeplatsens `at_war` (jaktubåtens fria vapen efter en sänkning) sätts ur scenariot (`varld.AT_WAR`, samma till
  `Scenario` och `WorldTheatre`); standardvärdet är fred, så en fredsvärld byggd utan det låter inte jaktubåten skjuta.
  I dag är karibien i krig, så spelet ändras inte av det.
- Riktmärket i Actions (16 frön, 24 h, `3-12-slut2` ⇒ `3-12-ratt`): ja i luckor > 30 min 61 ⇒ 64 % (jagade 41 ⇒ 45 %),
  vägd 50 ⇒ 56 min, telegram per dygn 15 ⇒ 13, förlorade 8 ⇒ 8, B-36 nerhållen 25 ⇒ 19 (de korta räknas inte); bara
  frön 13 och 14 skiljer (13 förlorad, 14 inte: spridningen). Verktyg oförändrat (64 %, 52 min, förlorade 12). Fingeravtrycket
  oförändrat, `kontroll.py` som baslinjen. Tester: `tests/test_subpatrol.py` (ett per fel).

## 2026-12-19 – M6.6: inställningarna och handboken i webbklientens meny

- Menyn har raderna Inställningar och Order och ordlista, som i Textual-versionen. De öppnas i menyns mitt
  (`web/client/src/sidor.ts`); sidhuvudet, fjärrskrivarremsan, musiken och radion går vidare, och Esc går tillbaka.
- Inställningarna: ljud, talets språk, uppläsningen och slumpfröt, med Textual-versionens hjälptexter. De sparas i
  `localStorage` (`installning.ts`, `k114.installningar`) och gäller från början; fröet används av nästa uppdrag
  (`?seed=` i adressen går före), och hjälpen säger det senaste uppdragets frö.
- Order och ordlista: orderna per roll ur stationernas `COMMANDS`, vyernas och ljudets ord, tangenterna (ljudet med
  ctrl+l) och besättningens ryska ord.
- Texterna är konstanter i `ui/settings.py`, `ui/manual.py` och `ui/menu.py` och exporteras till `ord.json`
  (`handbok`, `installningar`); ingen synlig ändring i Textual utom att ljudets hjälp visar ctrl+l i webben (`ui/keys.py`).
- Efter slutet går Enter på en tom orderrad tillbaka till menyn, som i Textual ("Uppdraget är slut – Enter: tillbaka
  till huvudmenyn", `ui/app.py` `OVER_PLACEHOLDER`), och inget obesvarat förslag står kvar.
- Tester: `web/client/test/sidor.test.ts`, `web/client/e2e/ensam.spec.ts` (ett uppdrag ur menyn i workern till
  slutrapporten, och sidorna).

## 2026-12-19 – M6.5: menyns uppdrag i workern

- Menyns uppdrag öppnas inte längre i Textual-versionen (`../?scenario=…`): telegrafklockan ringer och uppdraget går
  ensamt i workern (`Klient.ensam`, 6.4). Ordern skrivs ut på fjärrskrivaren medan vakthavande gör vakten före
  kaptenen; foten säger "Vakthavande gör klart vakten …" och sedan "Tryck Enter för att ta befälet." som i Textual.
  Klockan börjar när kaptenen tar befälet (Enter, Esc eller den första ordern).
- När kaptenen tar befälet skriver loggen "Du har befälet …", hjälpen och vakthavandes utrop i högtalaren, som läses
  upp (`ui/app.py` `_start`; också i flerspelet, med raden om flera båtar). Texterna är konstanter i `ui/app.py` och
  exporteras till `ord.json` (`befal`, med utropet per scenario ur `ui/telegram.py`); ingen synlig ändring i Textual.
- Ensam visas ingen rumskod och inga platser. "Till menyn" och sidan själv (`beforeunload`) frågar under ett uppdrag.
- Tester: `web/client/test/skarm.test.ts` (foten, befälet, menyn till workern och tillbaka).

## 2026-12-19 – M6.4: ensamspelet i en worker i webbklienten

- Ett uppdrag kan köras i webbklienten utan servern: `?scenario=ovning-kort` i `flerspel/` laddar Pyodide, numpy och
  `sim/` i en Web Worker (`web/client/src/worker.ts`, `ensam.ts`; `web/worker.py`, `web/sim_paket.py` ⇒
  `py/k114-sim.zip`, ~0,6 MB), utan Textual, `rich` och `ui/`. Workern kör ett rum med en båt (`sim.net.Room.scenario`)
  och skickar samma meddelanden som servern, så skärmen, vyerna och ljudet är desamma; vakten före kaptenen
  (`Game.warm_up_steps`) går i bitar medan ordern skrivs ut, och klockan börjar när kaptenen tar befälet.
- Rummets klocka är `sim.net.Clock`, utlyft ur `server/app.py` och `net._clock`: servern och TCP-servern kör den i
  asyncio, workern på `setTimeout`. `Room.step` är tillsynen och havet för ett rum ensamt. Ingen ändring i spelet.
- Tester: `tests/test_webbworker.py` (hälsningen, vakten, befälet, ett uppdrag till slutet, inga ui-moduler, paketet
  bara `sim/`), `web/client/test/ensam.test.ts`.

## 2026-12-19 – M3b 3.12: andra ubåtar i området

- I världspatrullen är B-36 och en amerikansk jaktubåt i området större delen av tiden, efter kalendern (händelserna
  "ubåt", `area.SubPatrol`; B-36 12–20 h i östra delen, jaktubåten 10–16 h i den norra, 2–6 h emellan, en åt gången
  var), aldrig lagda ut för en båt. `sim/subpatrol.py` (`SubFleet`, `PatrolSSN`, `HoldDown`), `sim/foxtrot.py` (in och
  ut ur området, hålls nere), `sim/campaign.py` (stabens telegram, insatsreglerna), `sim/arctic.py` (patrullen bruten
  ur `SubmarineAI.step`, oförändrad i Arktis och Svansen).
- B-36 snorklar in från kanten och ut igen och smyger på batteriet i sin ruta. Staben meddelar alla båtar när den gått
  in ("B-36 (PROJEKT 641) PATRULLERAR … SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR", rutans mitt i plottet). Ser en
  patrullerande jagare (8 nm) eller flyget (15 nm) snorkeln går en jagare dit och håller den nere med övningsladdningar
  och signalen att gå upp i 90 min, som B-59 och B-36 i oktober 1962; staben säger det vid nästa tillfälle. Får jagaren
  en av våra båtar släpper den B-36 och jagar oss skarpt.
- Jaktubåten (Skipjack, tystare än vi, bättre sonar) patrullerar i 5 kn, följer och dokumenterar oss högst 90 min när
  den hört oss och bryter sedan; att den har oss höjer beredskapen. Den skjuter bara med skäl: i krig när vi sänkt ett
  fartyg i området, och alltid när den hört oss skjuta. Med stark beredskap som skäl sänkte den 2 av 16 botar med ett
  skott utan att sonar någonsin haft den (beredskapen stiger av pejlingar och jakter, som inte är angrepp), så det togs
  bort. Sonar och plottet klassar båda som i duellen; de hörs nästan aldrig (sonar gav dem en beteckning 4 gånger på
  32 spel), och så ska det vara. Båten börjar där den började före 3.12: jaktubåten räknas inte bland fienderna som
  starten håller 12 nm från (`scenario/varld._clear_start`; med den flyttades starten i frö 2 in bland jagarna).
- Riktmärket i Actions (16 frön, 24 h), 3.11 rättad ⇒ 3.12: ja i luckor > 30 min 67 ⇒ 61 % (jagade 46 ⇒ 41 %), vägd
  54 ⇒ 50 min, telegram per dygn 10 ⇒ 15, förlorade 10 ⇒ 8; verktyg 69 ⇒ 64 % (62 ⇒ 55 %), 73 ⇒ 52 min, förlorade
  10 ⇒ 12 (andra frön; ja och verktyg ihop 20 ⇒ 20). Målet (30 %, 20–30 min) är kvar långt borta. Det som når kaptenen är telegrammen och jagarna som pingar på B-36 i fjärran. Fingeravtrycket skiljer bara i
  karibien. Tester: `tests/test_subpatrol.py`.

## 2026-12-19 – M6.3: startmenyns ljud i webbklienten

- Webbklientens startmeny låter som Textual-versionens (`web/client/src/ljud/menyljud.ts`, `MenuSound`): musiken och
  hamnen, fjärrskrivaren medan remsan skriver, och Radio Moskva när sändningen börjar (ratten och kortvågsbruset,
  musiken sänks till en fjärdedel, rösten ur inspelningen efter inställningen på ljudklockan, bruset 0,8 s efter).
  En sändning utan inspelning är bara brus, som i Textual-versionen utan Milena.
- Avfärden: ett uppdrag eller ett rum valt ⇒ telegrafklockan och musiken och hamnen tonar bort. Ett uppdrag öppnas i
  Textual-versionen när klockan ringt (högst 1,5 s, `AVFARD_S`, tills 6.5); i ett rum skriver fjärrskrivaren ordern
  med ljud, och menyns ljud stängs när kaptenen tar befälet (`Spelskarm.fjarrljud`). Tillbaka i menyn börjar musiken om.
- Provat i webbläsaren: musiken och hamnen, Radio Moskva efter 25 s, avfärden till ett rum med fjärrskrivaren
  ovanpå båtens ljud, och menyns mixer stängd när ordern stängs.

## 2026-12-19 – M6.2: webbklienten låter som Textual-versionen

- Webbklienten (`web/client/src/ljud/`) spelar de förrenderade ljuden (6.1) med Web Audio. `mal.ts` är
  `ambient_targets` rakt av (reaktorn, turbinen, flödet, kavitationen, knaket, läckan, pumparna, isen, branden,
  luften, besättningen, svävet när de jagar oss och de tre starkaste kontakterna i sina bäringar; dämpat i hytten),
  och vitest kräver samma mål som Python ger i 19 lägen (`web/fixturer.py` `SOUNDS` ⇒ `ljudmal.json`).
- `mixer.ts` är `Ambience`: varje slinga en `AudioBufferSourceNode` som loopar exakt slingan inne i det vikta,
  volym, panorering och takt glider med `setTargetAtTime` (0,8 s, huvudvolymen 0,4 s), ett lager som byter ljud tonar
  över, enstaka ljud har märken och ett tak, och allt går genom tanh. Nivån i webbläsaren mätt mot Pythons mixer:
  menyn 0,05–0,10 RMS mot 0,06–0,12.
- `ljudbord.ts` är `SoundBoard` utom talet: larmet till rapporten (talet väntar 70 % av ett långt larm, annars hälften:
  `Tal.vanta`), hydrofonljuden panorerade efter relativ bäring och starka efter signalöverskottet, de egna ljuden och
  skeppsklockans glas. I hytten hörs centralen inte (`franCentralen`, också i talet). Filerna hämtas när de behövs;
  utan filer (e2e) är det tyst utan fel. `ljud`, `ctrl+t` och `ctrl+l` slår av och på allt ljud.
- Provat i webbläsaren mot servern: båtens slingor efter fart och kavitation, egen ping, förslagets signal, ljudet av
  och på. Felsökning: `k114ljud` i konsolen (`niva()`, mixrarnas `lagerNu`).

## 2026-12-19 – M6.1: webbklientens ljud förrenderat

- Webbklienten (`web/client/`) har ingen Python, så ljudet görs till filer när sidan byggs: `web/ljud.py` (anropas av
  `web/bygg.py`) syntetiserar båtens 25 slingor, larmen och klockorna, hydrofonljuden, menyns musik, hamn, fjärrskrivare,
  telegrafklocka och ratt med samma funktioner som Textual-versionen (`ui/ambience.py`, `ui/audio.py`,
  `ui/menu_audio.py`), och Radio Moskvas inspelningar genom kortvågsmottagaren (`radio_voice`). 66 ljud, MP3 ~2 MB
  (som wav 15 MB), i `flerspel/ljud/` med `ljud.json`.
- MP3 har avkodarens fördröjning i början: varje slinga får 0,25 s av sig själv vikt runt i båda ändar, och klienten
  loopar exakt slingans längd därinne. Ljudet är periodiskt, så det blir ingen skarv var fönstret än hamnar.
- Tabellerna som klienten behöver (larm per rapporttyp, hydrofonljuden, volymerna, menyns nivåer) exporteras till
  `ord.json` (`exportera.py`, `ljud`); konstanterna som stod som tal i koden (`LONG_CUES`, `BELL_VOLUME`,
  `SOUND_VOLUME`, `MIX_VOLUME`, menyns `TELEGRAPH_GAIN` …) har fått namn. Inget hörs annorlunda.
- Pages kör nu `bygg.py` med `uv` (numpy och `soundfile`, ny i dev-gruppen). `tests/test_webbljud.py`.

## 2026-12-19 – M3b 3.11 rättad: patrullbåten som svänger ut har oss fortfarande

- Sonar släppte en jakt efter tre svaga pingar i rad. Det stämmer för jagaren (230 dB, svag bortom ~8 nm) men inte för
  hamnens patrullbåt (196 dB), som hörs lika svagt på 0,3 nm: i sundet-in (frö 0) släppte sonar jakten mitt i
  patrullbåtens anfall, jakttecknen uteblev i en minut, och när pingarna blev starka igen kom ett nytt stridslarm och ett
  nytt förslag om djupbyte; resten av spelet skilde sig. Nu går operatören på hur jakten började: kom pingarna aldrig
  säkert nära (ett skikt över gränsen, `_ping_near`) är jakten över efter tre svaga i rad som i 3.11 (eskorten på
  gränsen i världspatrullen); har de varit säkert nära är de svaga pingarna jakttecken som förut, och jakten är över
  först efter 30 min utan en nära ping (`HUNT_FAR_SURE_S`; med 3 min släpptes patrullbåten igen i sundet-in, som går
  0,5–1 nm bort i över 15 min). `sim/stations/sonar_room.py`.
- Fingeravtrycket är nu detsamma som före 3.11 i alla scenarier (också sundet-in), `kontroll.py` som baslinjen.
- Riktmärket i Actions (16 frön, 24 h), 3.11 ⇒ rättat: ja i luckor > 30 min 69 ⇒ 67 % (jagade 54 ⇒ 46 %), vägd 66 ⇒
  54 min, förlorade 9 ⇒ 10; verktyg 70 ⇒ 69 % (64 ⇒ 62 %), 85 ⇒ 73 min, förlorade 10 ⇒ 10. Tester:
  `tests/test_ping_distance.py` (patrullbåten på 0,3 nm förblir jagad; jagaren som varit nära släpps efter 30 min).

## 2026-12-19 – Startmenyn i webbklienten (6.3, utom ljudet)

- Webbklienten (`web/client/`) öppnar nu med Textual-versionens huvudmeny i stället för den enkla flerspelsmenyn:
  sidhuvudet som hemlig handling på rött fält med ryska och svensk översättning, К-114 och stridsberedskapen (krigsfara
  och full blinkar), uppdragen i avdelningarna ÖVNING, KRISEN och KRIGET med varianter och längd, beskrivningen med
  stämpeln efter datumet, К-114 vid kaj i braille (stjärnor, fjällen, kranen, lampan, snön), fjärrskrivarremsan med
  kalendern 1–28 oktober och Radio Moskva som bryter in efter 25 s och sedan var 95:e s. Färgerna är menyns egna,
  ockra och flaggrött, i både ljusa och mörka färger. ↑ ↓ och Enter, klick markerar och dubbelklick öppnar.
- Flerspelet är en avdelning i samma lista: "Fortsätt i rum X", en rad per rum i `ROOMS` ("Övningsduellen – nytt rum")
  och "Gå med i ett rum" med kodfältet i beskrivningen; färgvalet för spelet är en rad. Utan server säger beskrivningen
  det, och resten av menyn fungerar. Uppdragen körs inte i klienten än (6.4–6.5): Enter öppnar dem i Textual-versionen
  i webbläsaren (`../?scenario=…`).
- Inget är skrivet två gånger: `web/exportera.py` lägger menyns texter, tider, uppdrag (beskrivningen som `brief()`
  skriver den, som [text, stil]), rum och färger i `ord.json` (`meny`). Sidhuvudets, remsans och radions texter och
  remsans bakgrund är nu konstanter i `ui/menutext.py`, bildtexten i `ui/menu_scene.py`; Textual-menyn ser ut som förut.
  `menytext.ts` (remsan, radion, richs stilar som CSS) och `menybild.ts` (bilden, samma räkning som `render_scene`)
  provas mot `test/fixturer/meny.json` (`web/fixturer.py MENUS`): samma tecken i remsan, samma tider för radion, och
  bilden ruta för ruta (≥ 99,5 %, Math.sin och libm kan skilja i sista biten).
- Ljudet väntar på 6.1–6.2 (förrenderade slingor och mixern i TypeScript): musiken, hamnen, fjärrskrivaren,
  telegrafklockan vid avfärd och Radio Moskvas inspelade röst (`ui/radio/`). Remsan visar redan radions text.

## 2026-12-19 – M3b 3.11: fienden söker

- I världspatrullen går en jaktgrupp efter en pejlad sändning eller en sänkning till fiendens bild av platsen
  (pejlfixet med dess fel, eller där fartyget sjönk; aldrig vårt sanna läge), söker först kring punkten och sedan utåt
  i en ring som växer med 4 kn, de två jagarna åt var sitt håll i 15 kn med långsam pingtakt: sonar hör någon som
  söker utan att jaga oss, och ringen kommer och går förbi. Får en jagare kontakt och tappar den börjar ringen om
  där; en ny pejling medan gruppen söker flyttar sökningen dit. De ger upp efter beredskapens tid (90 min + 60 min per
  steg, högst 6 h; förut alltid 3 h i en ruta kring fixet). En sänkning ger nu också jaktgruppen (förut bara flyget).
  `campaign.WorldTheatre._search`, `_sinkings`, `enemy.RingSearch`, `DestroyerAI.search`; krigspatrullen som förut.
- Sonar: en pingare som jagade oss ger jakttecken bara för starka pingar, och efter tre svaga i rad är dess jakt över
  (`HUNT_FAR_PINGS`). Förut höll en eskort 10–20 nm bort som pingade var 16–19 s båten "jagad" i timmar, och radion
  väntade och ingen föreslog masterna. Alla scenarier: fingeravtrycket skiljer bara i sundet-in, `kontroll.py` som
  baslinjen.
- Den jagade tiden är mest en jagare i anfall i 15 kn som följer en ubåt i 13–15 kn på djupet strax utanför dödzonen
  utan att komma ikapp. `DestroyerAI.overtake_kn` (12 kn fortare efter 20 min utan att fälla) bryter det, men då gick
  15 av 16 spel förlorade (botarna gör inget åt jagaren); den är av, `campaign.OVERTAKE_KN = None`, ett beslut.
- Riktmärket i Actions (16 frön, 24 h), 3.10 rättad ⇒ 3.11: ja i luckor > 30 min 78 ⇒ 69 % (jagade 67 ⇒ 54 %), vägd
  124 ⇒ 66 min, förlorade 4 ⇒ 9; verktyg 72 ⇒ 70 %, 127 ⇒ 85 min, förlorade 8 ⇒ 10. Tester:
  `tests/test_fienden_soker.py`, `tests/test_ping_distance.py`.

## 2026-12-19 – M3b 3.10 rättad: periskopet uppe och spaningens rapport

- Håller kaptenen periskopet uppe (`periskop upp`, pilarna i periskopvyn) vid sambandstiden föreslår radiomannen nu
  rapporten: periskopet uppe räknas som rundblicken. Förut väntade han på titten hela sambandstiden och sa bara att
  fönstret stängde (`SendingMixin._look_first`).
- Den korta lägesrapporten bär inga kontakter och räknas inte längre som spaningens rapport: förut slutade radion
  föreslå spaningsrapporten efter en kort rapport, och uppgiften blev missad. Har staben gett en spaningsuppgift och
  plottet en lösning när sambandstiden öppnar föreslår radion hela rapporten (efter rundblicken), som också är
  lägesrapporten, i stället för den korta (`RadioStation._task_reported_t`, `SendingMixin._task_target`). Krigspatrullen
  har inga sambandstider: `kontroll.py` som baslinjen, fingeravtrycket oförändrat. Tester: `tests/test_sambandstider.py`.
- Riktmärket i Actions (16 frön, 24 h), 3.10 ⇒ rättat: ja i luckor > 30 min 75 ⇒ 78 % (jagade 60 ⇒ 67 %), vägd 80 ⇒
  124 min, förlorade 7 ⇒ 4 (frön 1, 8 och 10 klarar dygnet och blir jagade längre); verktygsboten oförändrad (72 %,
  127 min, förlorade 8), den håller inte periskopet och får sällan spaning med en lösning vid sambandstiden.

## 2026-12-19 – M3b 3.10: sambandstiderna som dygnets rytm

- I världspatrullen väntar staben en lägesrapport var 6:e timme (var fjärde sambandstillfälle: 01.30, 07.30, 13.30 och
  19.30, i ordern), eller en vid något tillfälle efter förra sambandstiden. De andra tillfällena tas emot på långvåg som
  förut. Radiomannen förvarnar 10 min före ("staben väntar vår lägesrapport", och vad som kom efter förra sändningen:
  flygradar nära eller jagarna efter n minuter), föreslår på periskopdjup först en rundblick i periskopet och sedan den
  korta rapporten med pejlrisken, och när den gått att lämna platsen under skiktet (djup 100, fart 8 eller 4 på
  smygmotorn). Han väntar på djupet för hot som vid alla tillfällen. Översikten: "nästa 09:00, om 1 h; lägesrapport 13:30".
- Går sambandstiden utan rapport frågar staben vid nästa tillfälle ("LÄGESRAPPORTEN KL 07.30 SAKNAS"), andra gången
  "BEKRÄFTA ATT NI ÄR OSKADDA". En rapport ger staben en färsk bild av vårt läge, men den kortaste (22 s) pejlas i 80 %
  av fallen: beredskapen stiger, flyget och jaktgruppen kommer. Pejlas båten vid två sambandstider i rad lär sig
  fienden rytmen: flyget söker kring den senaste pejlplatsen 15 min före nästa, och staben varnar en gång ("SÄND
  LÄGESRAPPORTEN VID ETT TIDIGARE TILLFÄLLE"); en sambandstid utan pejling glömmer en.
- Var det bor: `Scenario.report_windows` (`sim/scenario/common.py`, satt i `scenario/varld.py`, `REPORT_EVERY`);
  radion `RadioStation._report_due`, `_report_pending`, `_report_data`, `_watch_answer`, `SendingMixin._look_first`,
  fraserna `radio.prewarn` (`report`, `after`), `radio.suggest.report` (`position`), `radio.suggest.look`,
  `radio.suggest.leave`; `Headquarters.schedule_missed`; fiendens minne `campaign.Rhythm`, `WorldTheatre._rhythm_acts`
  (`RHYTHM_*`), stabens varning `StaffWarning`. En förvarning som ett veto stoppade (2 min efter en order nedåt) prövas
  igen vid sambandstiderna; förut kom den först med vakthavandes initiativ 10 min senare. De gamla scenarierna har inga
  sambandstider: fingeravtrycket oförändrat, `kontroll.py` som baslinjen. Tester: `tests/test_sambandstider.py`.
- `varld.py`: rapporterna och flyget vid sambandstiden i rapporten, och i riktmärket den del av de långa luckorna då
  fienden hade oss (`jagade`); rundblicken före rapporten räknas som rutin, som långvågens förvarning.
- Riktmärket i Actions (16 frön, 24 h), före ⇒ efter: ja i luckor > 30 min 73 ⇒ 75 %, vägd 80 ⇒ 80 min; verktyg 68 ⇒
  72 %, 74 ⇒ 127 min; förlorade ja 4 ⇒ 7, verktyg 6 ⇒ 8. Steget flyttar inte dötiden: rapporterna pejlas (ja, frön 1–8:
  12 rapporter, 10 pejlade, 10 jaktgrupper), och 60–65 % av speltiden ligger i långa luckor medan fienden har oss
  (jakten ger inga nya kontakter eller förslag). Det som är kvar är jakten (3.11). Med frön 1–8 gav rundblicken
  ja 75 ⇒ 69 % och 96 ⇒ 67 min (kontakter 24 ⇒ 26 per dygn); över 16 frön är det inom spridningen.

## 2026-12-18 – Testerna i CI i tre delar

- CI:s `pytest --slow` stoppades vid 30 min med 94 % klart (pushen c690464): M3b:s långa spel i världspatrullen
  (`test_campaign.py`, `test_world_sea.py`, var och ett 45–130 s) har gjort sviten ~13 min längre. Lokalt (10 kärnor)
  8,5 min, 1683 tester.
- `--shard I/N` i `tests/conftest.py`: testet hör till en del efter crc32 av namnet (stabilt mellan datorer, inte
  `hash`), delarna är tillsammans alla testerna, var och ett en gång (564/552/567 av 1683). `tester.yml` kör
  `--slow` i tre jobb (`matrix.del`, `fail-fast: false`, 30 min var). `pages.yml` väntar som förut på hela körningen.

## 2026-12-18 – Mätningen i GitHub Actions rättad efter granskningen

- Ingen ändring i spelet. `kalibrering/matning_ci.py`: mätningens commit blir offentlig, men tog med alla ospårade
  filer som inte var ignorerade (en `.env` med serverns adress hade kommit med, och ett inbäddat git-repo som gitlink).
  Nu kommer av ospårade filer bara spelets slag i spelets kataloger med (`UNTRACKED_DIRS`: `sim/`,
  `ui/`, `tests/`, `kalibrering/`, `server/`, `web/`; `UNTRACKED_SUFFIXES`; `deploy/` och roten aldrig), aldrig något som liknar en hemlighet eller
  ett inbäddat repo (`split_untracked`); skriptet säger vilka som lämnats utanför. `.gitignore` har `.env` och nycklar.
- SIGTERM och SIGHUP (terminalen stängd, kill) avslutade python utan `finally`: grenen `matning/*` blev kvar och
  körningen gick vidare i Actions. Nu stoppar de som Ctrl-C (`STOP_SIGNALS`), och en stängd terminal stoppar inte
  städningen (`say`).
- `gh` som inte var inloggat eller inte svarade gav 5 min tyst väntan och sedan en körning som ingen stoppade. Nu prövas
  `gh` före pushen (`check_gh`), `find_run` slutar efter tre fel i rad med felet, och varje fel efter pushen stoppar
  körningen, inte bara grenen.
- Dokumentationen sa att testerna och `kontroll.py` "stannar lokalt", fast de körs i `tester.yml` och
  `kalibrering.yml`; menat var att `matning.yml` bara kör mätningen. Tester: `tests/test_varld_matning.py`.
- Provat i Actions (commit 7e86733): `riktmärke timmar=1 botar=ja frön=1-2` gick igenom på 1 min 20 s med rapport, och
  SIGTERM mitt i en körning stoppade den (`cancelled`) och tog bort grenen; inga `matning/*` kvar på GitHub.

## 2026-12-18 – Mätningen i GitHub Actions provad

- Ingen ändring i spelet. `matning_ci.py riktmärke 24 ja,verktyg 1-16` körd i Actions: rapporten är tecken för tecken
  densamma som Macens (`varld.py riktmärke 24 ja,verktyg 16`, commit 1232335), också per frö (ja 73 %, 80 min;
  verktyg 68 %, 74 min). Tiden 14 min 32 s mot 30 min 32 s lokalt; det längsta fröet avgör. Siffrorna i
  `kalibrering/README.md` (Mätningen i GitHub Actions).
- Provat också: ett ocommittat arbetsträd (en ny ospårad fil kom med i commiten; HEAD, indexet och stashen orörda),
  ett frö som misslyckas (sammanslagningen säger vilket, felkod 1) och Ctrl-C. Rättat: Ctrl-C når python två gånger
  (terminalen och `uv run`, som skickar den vidare), och den andra avbröt `gh run cancel`, så körningen fortsatte i
  Actions. Nu gäller bara den första (`matning_ci.FirstInterrupt`), och en körning som inte hunnit synas när Ctrl-C
  kom letas upp och stoppas. Grenen `matning/*` togs bort i alla fallen.

## 2026-12-18 – Världspatrullens mätning i GitHub Actions

- Ingen ändring i spelet. Botarnas mätning i världspatrullen (`kalibrering/varld.py`, standardläget och riktmärket)
  kan köras i GitHub Actions med ett frö per jobb, så att 16 frön tar några minuter i stället för 15–25 lokalt.
  `uv run python kalibrering/matning_ci.py` med samma argument som `varld.py` (och `namn=`) mäter arbetsträdet som
  det är, också ocommittat: en commit gjord med en tillfällig indexfil på HEAD (grenen, indexet och stashen rörs
  inte), med argumenten i `.matning.json`, pushad till `matning/<namn>`; skriptet väntar på körningen, hämtar
  artefakten `rapport`, skriver rapporten och sparar den i `.matning/<namn>/`, tar bort grenen och säger hur lång tid
  det tog.
- `.github/workflows/matning.yml` (push till `matning/**`; `tester.yml` kör bara main och PR): planen gör matrisen ur
  `.matning.json` (`matning_ci.py plan`, bara standardbiblioteket, prövar argumenten), ett jobb per frö (botarna
  parallellt, `fail-fast: false`, tidsgräns efter speltiden), sist sammanslagningen som laddar upp rapporten och
  skriver den i sammanfattningen; saknas ett frö säger den vilket och misslyckas.
- `varld.py`: fröna som lista eller intervall (`3,7,9`, `1-16`, `frö=3`; ett tal är som förut 1–N), argumenten
  också med namn (`timmar=`, `botar=`, `frön=`, `scenario=`), `--ut FIL` skriver radernas rådata som JSON och
  `ihop FIL…` slår ihop dem till exakt samma rapport som en körning i en process. `tests/test_varld_matning.py`:
  uppdelat och ihopslaget ger samma rapporttext (påhittade rader, båda lägena; riktiga spel en halvtimme med
  `--slow`), ett saknat frö nämns, planens prövning.

## 2026-12-18 – M3b 3.9 rättad: fiskebåtarna hemma ligger förtöjda

- En fiskebåt som kommit hem styrde förut mot hamnen i 7–9 kn tills ingen båt var inom 15 nm. Alla som kom hem samlades
  i samma punkt och körde i cirklar där, och för varje ny resa kom en båt till: en båt som patrullerade Gamla
  Bahamakanalen eller kustbanken (hamnen 6 nm söder om kanten) höll kvar dem utan gräns (fast på (30, 6) i 48 h: 8 ⇒ 25
  fiskebåtar). Nu saktar den in inom 1 nm från hamnen och ligger förtöjd, stilla (strömmen flyttar den inte); ligger
  fler än två vid samma hamn går den som kom först in. Flottan går upp och ned med dygnet (7–19) och växer inte.
- `sim/fishing.py` (`Fisherman`: fasen "port", `port_t`, `moor`; `FishingFleet.step`, `PORT_MAX`). Bara
  världspatrullen; de gamla scenarierna oförändrade (fingeravtrycket, `kontroll.py`). `tests/test_world_sea.py`: hemma
  nära en båt ligger de stilla och den första går in; båten fast i kanalen 48 h, två frön, flottan växer inte.
- Mätt (`varld.py 24`, 8 frön; `riktmärke` 16 frön), före ⇒ efter: ja-boten oförändrad (16 frön 72 ⇒ 73 %, 80 ⇒ 80
  min). Verktygsboten 63 ⇒ 68 %, vägd 55 ⇒ 74 min, kontakter 34 ⇒ 29 per dygn: en del av vad 3.9 gav den var de
  cirklande fiskebåtarna vid hamnen. Mot före 3.9 är det 72 ⇒ 68 %, 86 ⇒ 74 min. Lasten efter ett helt dygn (8 båtar i tid 10; förut mätt bara 2 och 6 h): 4,05 ms
  per båt och spelsekund, 32 % av en kärna, 178 MB, 124 fartyg; inom målet (256 MB, 100 %), men fartygen växer över
  dygnet (74 efter 6 h).

## 2026-12-18 – M3b 3.9: havet är aldrig tyst

- I världspatrullen (`karibien`) går fisket och handeln efter kalendern och området. **Fiskelägena**: kubanska
  nattfiskare med lampor på västra banken, kustbanken längs Kuba och mittgrundet går ut på kvällen (kl 17 ±1,5 h)
  och hem på morgonen, bahamiska dagbåtar på bankkanten i nordost tvärtom, och några dagbåtar på de kubanska lägena;
  antalen dras per dygn. Båtarna går ut från hemmahamnen i 7–9 kn, trålar på läget med trålen ute (vajern som i
  Fisket: går vi in i den fastnar vi och fiskaren ropar på radion) och går hem. **Handeln**: sju leder i stället för
  två, med Gamla Bahamakanalen längs Kuba, Floridaleden mot Windwardpassagen och fraktfartygen mot Kuba från nordost
  (hälften sovjetiska, som stoppar för jagarna och vänder hem). Det som gått ut ur området och är långt från båtarna
  tas bort (förut gick handelsfartygen rakt fram för evigt). 10–20 handelsfartyg och 5–10 fiskebåtar dygnet runt;
  konvojerna och ankarplatsens vaktjagare gömmer sig bland dem, och en sänkt fiskebåt är ett neutralt fartyg.
- `sim/area.py` (`Ground`, `AreaDef.grounds`, kalenderns händelser "fiske", dragna sist ur kalenderns ström så att
  rutterna och ankarplatsen står kvar), `sim/fishing.py` (`Fisherman`, `FishingFleet`, `OpenWater`),
  `sim/campaign.py` (`WorldTheatre.fleet`), `sim/traffic.py` (`TrafficDef.remove_out_nm`; None i scenarierna, som
  är oförändrade). `tests/test_world_sea.py`: kalendern (fiskelägena flyttar inget annat, nattbåtarna ute kl 02 och
  inte kl 12), en fiskebåts resa ut, på läget och hem, den som var ute vid start, handelsfartygen som tas bort, att
  havet aldrig är tomt varje timme under ett dygn i fyra frön och inte fylls, och att flottan sparas.
- Mätt (`varld.py 24`, 8 frön, och `riktmärke` med 16 frön), före ⇒ efter: verktygsboten (periskopet var 5:e min)
  ser det nya havet: kontakter 21 ⇒ 34 per dygn, luckor över 30 min 72 ⇒ 63 %, vägd median 86 ⇒ 55 min (8 frön 73 ⇒
  60 %, 99 ⇒ 42 min). Ja-boten nästan inte: kontakter 20 ⇒ 24, 69 ⇒ 72 %, 63 ⇒ 80 min (8 frön 71 ⇒ 73 %, 68 ⇒ 90
  min; spridningen). I sjögång 4 hörs ett handelsfartyg bara 2–3 nm från oss på 80 m och en trålande fiskebåt
  0,5 nm, och ja-boten ligger djupt; det civila havet syns när båten kommer upp, vilket sambandstiderna (3.10) ska
  ge. Passiva boten oförändrad (93 %). Lasten, 8 båtar i tid 10 (2 h): 1,25 ⇒ 1,78 ms per båt och spelsekund, 10 ⇒
  14 % av en kärna, 41 ⇒ 55 fartyg; efter 6 h 16 ⇒ 20 %, 69 ⇒ 74 fartyg, minne 123 ⇒ 111 MB. Målet 8 båtar per område håller. De gamla scenarierna oförändrade
  (fingeravtrycket, `kontroll.py`).

## 2026-12-18 – M3b 3.8 rättad: en uppgift som inte nått båten avgörs inte mot sanningen

- I världspatrullen kunde staben förlora ett helt sambandstillfälle: en uppgift som ännu inte sänts drogs tillbaka när
  konvojen passerat båtens **sanna** läge, men staben valde ur **sin bild** av läget, där konvojen gick att nå, och
  valde samma uppgift igen var 10:e s tills det var en minut kvar. Då låg ingenting i kön när fönstret öppnade:
  varken uppgift, "fortsätt patrullera" eller underrättelse (frö 3 och 4 med ja-boten, två till tre tillfällen per
  dygn). Nu står uppgiften kvar till tillfället; om båten hinner fram avgör staben ur sin bild när tillfället
  kommer (som förut), och det som avgörs mot sanningen är bara det som nått båten. Innan dess dras den tillbaka bara
  när allt i den är sänkt eller den lämnat området. Staben räknar nu verkligen aldrig från sanningen innan
  telegrammet nått båten.
- `sim/campaign.py` (`WorldTheatre._judge_for`). `tests/test_campaign.py` (uppgiften står kvar över fem prov inom
  förberedelsen och sista minuten, och avgörs mot sanningen först när den tagits emot).
- Mätt (`varld.py 24`, 8 frön), före ⇒ efter: ja-boten uppgifter 21 ⇒ 24, underrättelser 71 ⇒ 60, luckor över 30
  min 73 ⇒ 71 %, vägd median 70 ⇒ 68 min, 2,3 ⇒ 2,5 stunder/h; verktyg uppgifter 18 ⇒ 21, 75 ⇒ 73 %, 119 ⇒ 99 min
  (spridningen: ett förlorat spel till); passiv oförändrad i riktmärket (uppgifter 2 ⇒ 7, ingen mottagen). Inga
  slingor kvar (frö 3: sju tillbakadragningar på dygnet, en per missat tillfälle, mot 24 i rad förut). De gamla
  scenarierna oförändrade (fingeravtrycket, `kontroll.py`).

## 2026-12-18 – M3b 3.8: staben ger bara det du hinner

- I världspatrullen (`karibien`) ger staben bara en uppgift som båten hinner fram till: inom 4 nm från konvojen eller
  styrkan på dess baskurs medan den är kvar i området, i 8 kn från sambandstillfället och inom 4 timmar; ankarplatsen
  med fartygen kvar minst en timme när båten är framme. Den som hinner först väljs (förut: den närmaste inom 20 nm i
  sidled). Missar båten tillfället och hinner sedan inte fram dras uppgiften tillbaka utan ett ord.
- Det som går förbi utom räckhåll blir en **underrättelse** vid samma tillfälle, en gång per rörelse: "FRÅN HUVUDSTABEN.
  UNDERRÄTTELSE. KONVOJ … KL 10.32 CIRKA 26 SJÖMIL SYDVÄST OM ER, KURS CIRKA 190, FART 10 KNOP. UTOM RÄCKHÅLL FÖR ER."
  Läget hamnar i plottet (`kurs mot konvoj 5` går), men det är ingen uppgift.
- Staben vet bara det den vet: den räknar från sin bild av vårt läge (där den satte båten, sedan läget i senaste
  rapporten vi sänt, 4 nm osäkrare per timme), aldrig från sanningen (förut läste valet båtens sanna läge). Är bilden
  osäkrare än 5 nm säger telegrammet "OM ERT LÄGE KL 06.30" i stället för "OM ER". Rapportera läget, så ger staben det
  ni hinner.
- `sim/campaign.py` (`_staff_picture`, `_reach`, `_choose`, `_intel`, `Intel`, `Assignment.known`, `told_of`);
  `Theatre._message` tar läget telegrammet räknas från (`origin`; krigspatrullen oförändrad); radion antecknar båtens id
  och det sända läget i `report_truth` (`sending._truth_of`). `kalibrering/varld.py` räknar underrättelserna.
  `tests/test_campaign.py` (stabens bild och inte sanningen, räckhåll framför och inte bakom konvojen, underrättelser
  över fyra frön, tillbakadragen uppgift).
- Mätt med botarna (8 frön, 24 h), riktmärket före ⇒ efter: ja-boten telegram 4 ⇒ 7 per dygn, luckor över 30 min
  74 ⇒ 73 %, vägd median 83 ⇒ 70 min; verktyg 68 ⇒ 75 %, 76 ⇒ 119 min (spridningen mellan spelen: en sänkning och en
  jakt mindre; verktygsboten missar tillfällena medan den anfaller), passiv oförändrad (ingen antenn). Uppgifter ja
  24 ⇒ 21, verktyg 24 ⇒ 18, och 71–77 underrättelser. Målet (dötiden högst 30 % och vägd högst 20–30 min, ändrat
  2026-12-17) är långt borta: underrättelserna kommer vid tillfällena, där det redan händer något. Krigspatrullen och de
  andra scenarierna är oförändrade (fingeravtrycket, `kontroll.py`). Siffrorna i `kalibrering/README.md`.

## 2026-12-17 – M3b 3.14a: riktmärket för världen mätt

Inget ändras i spel, bild eller nät; bara en mätning och utgångsläget för M3b.

- `kalibrering/varld.py riktmärke [timmar] [botar] [frön] [scenario]` (och en rad i den vanliga rapporten): stunderna
  värda kaptenens uppmärksamhet, en ny kontakt (första rapporten som nämner en ny beteckning), ett telegram från staben
  eller ett förslag som inte är rutin och inte samma förslag igen (`Attention`, `ROUTINE_SUGGESTIONS`). Luckorna mellan
  stunderna: median, 90:e percentilen, andelen speltid i luckor över 30 min och medianen vägd efter tid.
  `tests/test_varld_riktmarke.py` räknar på konstruerade rapporter; `tests/valj.py` kör det när `kalibrering/` ändras.
- Utgångsläget, 8 frön (karibien 24 h, krig 14 h): ja-boten i världen lucka median 7 min, p90 58, 74 % av speltiden i
  luckor över 30 min, vägd median 83 min (krig 6 min, 35, 52 %, 32 min); verktyg 6, 45, 68 %, 76 (krig 5, 24, 46 %, 25);
  passiv 17, 134, 92 %, 669 (krig 5, 188, 90 %, 290). Medianen av luckorna är under 20 min redan nu (stunderna kommer i
  klungor), så det som ska flytta i 3.8–3.13 är andelen i långa luckor och den vägda medianen. Siffrorna i
  `kalibrering/README.md` (Världspatrullen) och i planen vid 3.14.

## 2026-12-17 – Rummet går med en kapten

- I flerspelet stod klockan stilla tills båda båtarna hade en kapten: med en flik togs ordern emot men inget hände
  (ytläge såg ut att inte fungera). Nu går havet så snart den första kaptenen tagit sin båt. Starpom för den lediga
  båten (`starpom har befälet`, som när en kapten varit borta 2 min) tills dess kapten kommer och tar befälet
  (`jag har befälet`). Platsraden visar "K-119: starpom".
- Takten är den lägsta bland de anslutna kaptenerna: starpoms båt håller inte tillbaka den som spelar ensam. Är ingen
  kapten ansluten står havet; en kapten som nyss tappat anslutningen väntas in i 2 min som förut.
- `sim/net.py` (`Room.manned`, `_starpom_on_free_boats`, `scale`); `tests/test_net.py`, `tests/test_server.py`,
  `web/client/e2e/duell.spec.ts`.

## 2026-12-17 – M3.7: lasten mätt igen, målet för området och servern

Inget ändras i spel, bild eller nät; bara siffrorna och målet. 3.7 är därmed byggt.

- `kalibrering/varld_last.py` som i M3.6 (1, 2, 4 och 8 båtar i tid 1 och 10 i 2 h, 1 och 8 båtar i tid 10 i 6 h, frö 1),
  före ⇒ efter i `docs/PLAN_VARLDEN_D3.md` (3.6, Lasten per område) och `kalibrering/README.md`.
- Minnet växer inte längre med patrullen: 8 båtar i tid 10 efter 6 h 283 ⇒ 105 MB, per båt utöver den första 29 ⇒ 6 MB
  (efter 2 h 8 ⇒ 4 MB). Processorn är densamma inom bruset; det som växer från 2 h till 6 h är att området fylls
  (41 ⇒ 75 fartyg), inte historiken.
- Sparfilen med 8 båtar efter 6 h är kvar på 10,9 MB: med fler båtar har var och en färre bäringar, och filen är
  djupprofilens hörda ljud (3 h) och vattenfallets märken (1 h), med fasta fönster. Med en båt 2,3 ⇒ 1,5 MB.
- Målet: högst 8 båtar per område i tid ≤ 10 (~¼ kärna och ~110 MB på Macen efter 6 h, ~½ kärna på servern), och
  8 sammanlagt på servern (256 MB och 100 %), ett område med 8 eller två med 4, bredvid lobbyns 20 rum. Står i planen
  vid 3.6 och i M5.4 och M5.6.

## 2026-12-17 – M3.7: färre än sex sonarbäringar gallras inte

Inget ändras i spel eller vyer; gallringen höll inte sitt eget löfte.

- `ContactTrack.prune` skyddade de 6 senaste sonarbäringarna bara när spåret hade minst 6. Ett spår med 1–5 passiva
  bäringar och sedan mer än en timme av pingar eller bryggbäringar tappade dem, och sonars utrop (medelvärdet av de 6
  senaste, utan tidsgräns) fick en annan bäring och drift. Nu står den äldsta skyddade sonarbäringen kvar också när de är
  färre än 6 (och det som kommer efter den, som förut). Test: `test_fewer_than_six_sonar_bearings_are_never_pruned`.

## 2026-12-17 – M3.7: kunskapens bäringar gallras

Inget ändras i rapporterna eller vyerna (fingeravtrycket 360 min oförändrat), utom solfjädern i ett sällsynt fall.

- Plottets spår (`ContactTrack.observations`) behöll varje bäring hela patrullen; i världspatrullen var de 61 % av
  sparfilen efter 6 h. Nu gallras ett spår till den senaste timmen före sin senaste bäring (`ContactTrack.prune`, anropad i
  `Knowledge.on_bearing`; `OBS_KEEP_S` 3 600, i klumpar var ~10:e min, `OBS_PRUNE_SLACK_S`), men aldrig de 15 senaste
  (plottets tabell) eller de 6 senaste sonarbäringarna (sonar ropar ut medelvärdet utan tidsgräns). Tappade spår får inga
  nya bäringar och behåller sin sista timme.
- Allt som läser bäringarna läser högst en timme bakåt (TMA-fönstret 30 min, vattenfallet 1 h, driften 3 min …;
  `tests/test_knowledge_prune.py` vaktar konstanterna), utom fyra som läste hela historiken. De läser nu en
  sammanfattning av det gallrade i spåret (`pruned_n`, `pruned_ping_t`, `pruned_look_t`, `own_course0`,
  `pruned_own_turned`; `n_bearings()`, `last_ping_t()`, `last_look_t()`, `own_turned()`): pingarnas q i
  `Knowledge.resolve` (har spåret pingat sedan `tma_from_t`; ingen ping är `None`, inte −10⁹, som alltid hade varit
  ≥ ett ogirat spårs `tma_from_t`), `plot.solution` (`need`: har vi girat sedan första bäringen), `plot.table`
  ("582 bäringar") och vakthavandes titt före skottet (`age`). Standardvärdena är "inget gallrat", så äldre sparfiler
  läses som förut utan migrering.
- Den medvetna ändringen: solfjädern på sjökortet och periskoptittens girprov (`PlotTeam._recent_leg`) tar benet sedan
  `tma_from_t` men högst timmen före den senaste bäringen, så att de inte beror på när gallringen råkade falla. Det
  märks bara när plottet inte märkt någon gir på över en timme (solfjädern drar då sina 10 linjer över den senaste
  timmen; lösningen själv använder 30 min) eller vid en titt efter mer än en timmes tystnad.
- Världspatrullen, en båt, ja-boten, frö 1: efter 6 h 4 157 ⇒ 1 832 bäringar och sparfilen 2 380 ⇒ 1 516 kB; efter 24 h
  9 910 ⇒ 2 696 bäringar och 6 056 ⇒ 3 102 kB. Resten av filen styrs av aktiviteten: djupprofilens hörda ljud
  (3 h), vattenfallets märken (1 h) och slumpströmmarna.
- `kalibrering/gallring_ab.py` kör samma frö med och utan gallring (`OBS_KEEP_S` 10⁹) och jämför rapporterna och vyerna
  (status, sjökort, profil, sonar, systemtavla, översikt var 5:e min): samma i karibien frö 1 och 3 (6 h; 2 325 och 563
  gallrade), konvoj frö 1 (4 h; 948), krig frö 1 (2,5 h) och 2 (6 h), krig-kort frö 1. Långsamt test:
  `tests/test_knowledge_prune_game.py` (krig, 2,5 h).

## 2026-12-17 – M3.7: mätningen av sjökortets tabell

Inget ändras i spel, bild eller nät; bara mätvärdet.

- `kalibrering/varld_last.py` räknade tabellens minne (`sjokort_tabell_mb`) med två skilda `seen`-mängder för spåren och
  blocken, men blocken är snitt av spårens punktlistor och pekar på samma punkter, som då räknades två gånger. Nu
  `table_bytes` med en gemensam mängd: världspatrullen, en båt, tid 10 efter 6 h 1,3 ⇒ 1,2 MB; tid 1 efter 2 h 1,7 MB
  som förut (delarna desamma, 3 409 och 5 093). Test: `tests/test_varld_last.py`.

## 2026-12-17 – M3.7: sjökortets tabell gallrad

Inget ändras i spel eller bild (bara nätet; fingeravtrycket oförändrat). Protokollet är höjt till 5 (`PROTOCOL`,
klientens `PROTOKOLL`): en gammal sida säger "ladda om sidan".

- Serverns sjökortstabell (`ChartItems`) och klientens (`ChartTable`, `tabeller.ts`) glömde aldrig en del. Allt som
  ändras varje sekund (egen position, etiketterna, lösningarna och bestickets sista bit sedan fixen, ett nytt `Track`
  varje sekund med upp till ~200 punkter) fick ett nytt nummer som låg kvar till `LIMIT` (200 000, ~12 h i tid 1). Nu
  som sonarns: numren ur en räknare, och när tabellen blivit mer än dubbelt så stor som vyn (+ 256) glömmer servern
  resten och säger `pruned`, och klienten gör likadant. `reset` räknar numren.
- Långa spår (> 32 punkter: besticket, djupkurvorna) går som ett huvud utan punkter och block om 32 punkter, numrerade
  efter innehållet (`blocks` i paketet, `new`-poster med tre element). Bestickets fulla block är desamma från sekund
  till sekund, så bara det sista blocket och huvudet går. Blocken glöms med spåren. Delningen sker i nätlagret, inte i
  `chart_items`, så `g.chart()` och fingeravtrycket är desamma.
- Världspatrullen, en båt, tid 10 efter 6 h (`kalibrering/varld_last.py`): serverns tabell 62 774 delar och 15,8 MB ⇒
  3 409 delar och block och 1,2 MB (vyn 2 217); processens minne 82 ⇒ 62 MB. Tid 1 efter 2 h: 33 703 och 7,7 MB ⇒
  5 093 och 1,7 MB. Sändningen 2 700–9 000 ⇒ 1 800–3 400 byte (besticket var 55–75 %); packning och uppackning
  oförändrade (0,5–0,6 ms och 0,1–0,2 ms).
- Tester: `tests/test_net.py` (tabellen glömmer i kuba-kort med kursbyten och en fix, en del som kommer tillbaka skickas
  igen, ett spår på 100 punkter med en punkt till ger ett block och ett huvud, och långsamt världspatrullen i 2 h i tid
  1), `web/client/test/sjokort.test.ts` (fixturens paket med besticket i block, `pruned`); `web/fixturer.py`
  `record_chart` har fått `packets`.
- Kvar i 3.7: kunskapens bäringar (sparfilen).

## 2026-12-17 – M3.7: granskningens rättelse

Inget ändras i spel eller bild (bara nätet; fingeravtrycket oförändrat).

- Efter gallringen nådde serverns tabell aldrig 50 000 delar, så `reset` slog aldrig till, och en klient som inte läser
  `pruned` (cachad webbkod från före M3.7) glömde aldrig något och växte utan gräns. `SonarItems.pack` räknar nu numren
  (`self.next`) mot `LIMIT`: vid 50 000 nummer (~30–40 h) säger servern `reset`, båda tömmer och numren börjar om från 0
  (`tests/test_net.py`, en gammal klient med `LIMIT` 400 håller sig under gränsen).

## 2026-12-17 – M3.7: djupprofilen gallrad

Inget ändras i spel eller bild. Fingeravtrycket ändras bara för att profilvyn bär färre ljud: med ljuden i båda
hopslagna per sekund efter samma regel är det detsamma i alla scenarier (frön 0–1, 30 min; rapporterna, läget,
sjökortet, sonarn och tavlan oförändrade).

- Mätningen i kontrollpunkt B (M3.6) sa att navigatörens djuplogg för hela patrullen följde med i varje profilvy
  (7 ⇒ 23 ms). Den är sedan länge kapad till 3 h (`PROFILE_KEEP_S`, högst 1 082 punkter), och bygget kostar
  ingenting. Siffran var `kalibrering/varld_last.py`:s, som skickade profilen hel genom `wire.dumps` i stället för
  som tillägg (`ProfileItems`, som `net.Seat.push`). Det gör skriptet nu, och tabellen i `kalibrering/README.md` och
  `docs/PLAN_VARLDEN_D3.md` är omräknad: 1 båt i tid 1 4,4 ⇒ 1,9 ms per spelsekund, 8 båtar i tid 10 efter 6 h
  6,8 ⇒ 3,1 ms och 54 ⇒ 25 % av en kärna.
- Det som växer i profilen är sonarens hörda ljud, till ~99 % patrullernas pingar (~3 500 efter 3 h). Sonar behåller
  nu ett ljud per sekund (`SonarRoom._note`): en sekund hamnar alltid i en kolumn i terminalen och en ruta i webben,
  och där vinner det med högst `EVENT_PRIO` (flyttad till `sim/profile.py`; `ord.json` oförändrad), det senare vid
  lika. 3 483 ⇒ 2 987 ljud efter 3 h; samma bild provad i alla bredder, tidsskalor och "nu"
  (`tests/test_profile.py`).
- Sonarns och profilens tabeller hos servern (`SonarItems`) gallrades aldrig: varje ping fick ett nummer som låg kvar
  till 50 000 (~30–40 h, ~10 MB per plats), och klienten växte lika mycket. Numren tas nu ur en räknare och
  återanvänds aldrig; blir tabellen mer än dubbelt så stor som vyn (+ 256) glömmer servern resten och säger `pruned`,
  och klienten (`SonarTable`, `tabeller.ts` `SerieTabell`) gör likadant. En klient som inte läser `pruned` packar ändå
  upp rätt. En båt i världspatrullen: sonarns tabell 11 686 ⇒ 1 532 delar efter 6 h, profilens 5 402 ⇒ 2 613; efter
  12 h 749 och 2 034.
- Kvar i 3.7: sjökortets tabell hos servern (`ChartItems`) och kunskapens bäringar (sparfilen).

## 2026-12-17 – M4.14: granskningens rättelser

- Slutade spelet medan fjärrskrivaren stod uppe (utan vy öppen) låg den kvar under loggboken och tidtagaren gick;
  först en andra Enter eller Esc stängde den, och då kom orderns remsa efter донесение och slutrapporten. Nu stänger
  `Spelskarm.slutet` alltid fjärrskrivaren först.
- Översiktens lager ligger kvar under en vy som i terminalen (`ui/logdrawer.py`, `on_unmount`): PageUp på översikten,
  Tab till en vy och Esc tillbaka ger loggboken nere igen, med samma filter (`Spelskarm.oversiktsLager`).
- донесение står i stabens ljusröda fält som `report_header` i `ui/telegram.py`, och chiffertelegrammets svenska rad
  under ШИФРОГРАММА är dämpad (nytt namn `--remsa-under` i alla tre färgblocken).
- Bläddringstestet gick bara igenom för att happy-dom tillåter ett negativt `scrollTop`; nu har loggen mått och ett
  klämt `scrollTop`, och ett fall prövar en logg som ryms i lagret. Playwright bläddrar bakåt och framåt i en logg som
  är längre än lagret och prövar översiktens lager under en vy. Ett test per fel i `test/loggbok.test.ts`.

## 2026-12-17 – M4.14: loggboken som lager, telegrammen och fjärrskrivaren

- Flerspelsklientens loggbok är ett lager som i terminalen (`web/client/src/vyer/loggbok.ts`, som `ui/logdrawer.py`):
  PageUp i vilken vy som helst fäller ned loggen över vyns nedre 70 % ovanför orderraden (först står den sist, sedan
  en sida bakåt), PageDown en sida framåt och upp förbi slutet, Esc med tom rad upp före vyn. Orden `logg` (av och på,
  från telegrammen till hela loggen) och `telegram` (bara remsorna, rubriken räknar dem; utan remsor terminalens
  "Inget mottaget än …"). Det är samma logg i ett annat läge, utanför flödet så att vyn inte ändrar storlek; en ny
  vy fäller upp det. Loggen håller 2000 rader (`MAX_LINES`). Inget av det når servern.
- Telegrammen syns: stabens radiogram, våra rapporter och Radio Moskva fanns redan i `Report.data` (`telegram`,
  `telegram_kind`, `text`) men slängdes. Nu blir de remsor under radiomannens rad (`remsor.ts`, som `ui/strips.py`):
  ryskan på rött fält till vänster, svenskan till höger, texten maskinskriven under, 96 tecken bred; stabens telegram
  på ljusare rött, Radio Moskva kursiv, ett stympat telegram № ?.
- Den hemliga ordern skrivs ut på fjärrskrivaren över mittfältet i ett nytt rum (`fjarrskrivare.ts`, som
  `ui/teletype.py`): chiffertelegrammets huvud med numret ur fröet, stämpeln och staben, texten 45 tecken i sekunden med
  markören, underskriften när den är klar. Enter gör den klar och sedan stängd; Esc, Tab, en vy eller en order stänger
  den direkt, och ordern blir loggens första remsa ("ordern, hemligt"). Rummets klocka står inte still för den. En
  sparad båt som tas tillbaka får remsan direkt.
- Slutet är inte längre en egen ruta: донесение till staben som gav ordern med uppdragets stämpel, texten, orsaken,
  raderna och patrullens förlopp sist i loggen, och lagret nere i full höjd (`ui/app.py _on_game_ended`); en öppen vy
  stängs.
- Ur Python: stämplarna per scenario och rum (`stamp_for`), staberna, lagrets andel och storlek, remsans bredd och
  fjärrskrivarens takt i `ord.json loggbok` (`web/exportera.py`; `ui/logdrawer.py MAX_LINES` och `ui/teletype.py CPS`
  är nya namn för talen som stod i koden). Slutrapportens rader är en egen funktion, `ui/widgets.py ending_rows`, som
  terminalen använder som förut. Fixtur `loggbok.json` (`web/fixturer.py LOGBOOKS`): kuba-kort med ja-boten
  (stabens telegram och vår rapport), ovning-kort med `radio moskva` två gånger, ordern i sju scenarier och rum, och
  slutrapporter med kärnladdning, samband, råd och krigspatrull. `test/loggbok.test.ts` kräver terminalens remsor,
  huvud, underskrift, донесение och rader, och prövar tangenterna, orden, filtret, slutet, fjärrskrivaren med falska
  tidtagare och färgerna i ljusa och mörka. Playwright: fjärrskrivaren, lagret över sjökortet och utsikten i båda
  färgerna, översikten, den omladdade sidan och slutet. Spelet är oförändrat.
- Kvar: efter en omladdad sida finns bara ordern; loggen och telegrammen bor i klientens sida (`hello` bär ingen
  historik), som hör till M5 (den pågående patrullens loggbok sparas).

## 2026-12-17 – M4.10–4.13: granskningens rättelser

- Sjön, glittret, regnet och vågtoppen stod still mellan sändningarna: `Spel` byter status i samma objekt, så vyn
  märkte aldrig en ny sändning och räknade tiden 2 s före. Nu jämförs sändningens speltid (`Utsikt.mottagenTid`).
- Mellanslaget (vrid förut) och ↓ (periskop ned) tar över en väntande vridning (`slappVrid`): den skickas inte efter,
  och nästa ←/→ räknar från okularet i stället för det gamla målet.
- En nedhållen tangent i okularet (↑, ↓, mellanslag, +/=/−) ger en order, inte en per repetition: orderraden ger
  vyn `KeyboardEvent.repeat` (`Vy.tangent(key, upprepad)`); ←/→ slås ihop som förut, bryggans blick upprepas.
- Det mulna lagret har en egen klass (`ut-molntacke`): stilmallens opacitet för `.ut-moln` tog över attributet, så
  himlen täcktes till 85 % och månen och solen försvann. I rött ljus är en gammal bild blek men inte grå.
- Ett test per fel (`utsikt.test.ts`, `vyer.test.ts`): samma spel med ny status, mellanslaget mot en väntande
  vridning, repetitionerna, moln, regn och dimma ritade och månen tonad, ingen regel i stilmallen över en opacitet
  som ritningen sätter, och filtret i rött ljus.

## 2026-12-17 – M4.10–4.13: utsikten i klienten

- Flerspelsklientens vy Utsikten (`utsikt`, `brygga`, `periskopbild` …; sist i Tab-ordningen, som i terminalen) är
  bryggan och periskopet i en vy (`web/client/src/vyer/utsikt.ts`, som `ui/lookout.py`, `ui/periscope.py` och
  `ui/bridge.py`): bryggans panorama när luckan är öppen och periskopet nere (↓ kikarens okular, ↑ tillbaka), annars
  periskopets okular. Bara utkikens bild (`bridge_picture`, `periscope_picture`), aldrig världen.
- Ritningen (`utsiktritning.ts`) i SVG: okularet som en rund lins med sikte, gradering och stadimeterns streck i hög
  förstoring; panoramat med fördäcket eller kölvattnet, räcket och bäringsskalan; 360°-remsan med land, is, föremålen,
  beteckningarna med avstånd, en kort titts klamrar och synfältet. Fartygen är ytor (`siluett.ts`, samma projektion
  som `ui/silhouettes.py` med profilerna exporterade): verklig vinkelstorlek med terminalens minsta masthöjd, fören åt
  höger när vi ser styrbordssidan, bortskurna av horisonten och vågtopparna, bogvåg och rök. På natten bara
  lanternorna (topp, sidoljus på bogens sida, akter) med sitt sken.
- Ljuset: himlen efter fasen (dag, skymning, nautisk, natt), skymningens sken åt solen, solen, månen med fasen
  (tilltagande ljus till höger), stjärnorna och molnen efter täcket, glittret under sol och måne; eld och blixt på
  natten, vattenpelaren och plasket på dagen. Sjögången: kammar fasta i världen som driver, vita gäss från Beaufort 5,
  horisonten som gungar på bryggan från 5, vågtoppen som sköljer över periskopet (`crest_m`). Sikten: dis vid
  horisonten efter sikten, dimma och regn efter bildens nya fält.
- Osäkerheten syns och räknas bara ur bilden: oskärpa efter avståndets och vinkelns kvalitet och avståndet mot
  sikten, opacitet mot siktens gräns, bleka föremål från ett tidigare svep, en bild äldre än 60 s grå, och det som
  ligger utanför en kort titt nedtonat. Dataraden har kvaliteten i ord i sin färg. Rött ljus och båda färgvalen som
  i resten av klienten (`--ut-…`).
- Tangenterna bara med tom orderrad: periskopet uppe ←/→ `vrid periskop` 5° (en nedhållen pil slås ihop till högst
  4 order i sekunden), mellanslag förut, `+`/`−` förstoring i hålläge, ↓ ned; nere ←/→ byter föremål och ↑ hissar;
  bryggan ←/→ 15°, mellanslag förut, `+` kikaren, `−` ögat. Periskopets order är kaptenens hand som i terminalen
  (`Vy` får `hand`, en order utan rad i loggen); blicken, kikaren och valet är vyns egna och når aldrig servern.
- Ur Python (`web/exportera.py`, `ord.json utsikt`): synfälten, stegen, ögonhöjderna, horisonten, våghöjderna,
  sjöns kammar, isen, händelserna, fartygens höjder och profiler. Bilder ur fyra spel som fixtur (`web/fixturer.py
  LOOKOUTS`, `utsikt.json`: konvoj-kort i sjö 5 efter ett svep, uppe i hög förstoring och nere med en gammal bild;
  ovning-kort på bryggan med land; jagad-kort på natten med en kort titt; sundet-in med dåliga avstånd och nätet).
  `test/utsikt.test.ts` kräver terminalens rubrik, dataradens text, ljusfasen, ordningen, valet och siluetternas
  bredd och höjd, ritar i ljusa och mörka färger, och prövar tangenterna, oskärpan och diset. Playwright tabbar till
  utsikten och byter färger; ↑ ger en order utan rad i loggen.
- Avvikelser från kartläggningen: SVG överallt (ingen canvas), en fixtur med sju bilder i stället för en per fall,
  och ingen fixtur med dimma (inget av de prövade fröna gav dimma vid svepet; regnet och dimman prövas inte mot en
  riktig bild).

## 2026-12-17 – Molnen och regnet i utkikens bild

- `PeriscopePicture` har två nya fält med standardvärde: `cloud` (molntäcket 0–1, `Light.cloud`) och `weather`
  ("rain", "fog" eller None, `Showers.kind`), fyllda av `sky_of(light, env)` i periskopet och på bryggan. Det är vad
  utkiken ser, och webbklientens utsikt (M4.12–4.13) ritar molnen och regnet efter dem i stället för som dekor.
  Inget i spelet ändras (fingeravtrycket lika); äldre sparfiler fylls i av sig själva. `web/typer.py` ger fälten i
  `kontrakt.ts`. Prov i `tests/test_sky.py`.

## 2026-12-17 – M4.8–4.9: granskningens rättelser

- Snabbtelefonen missade rapporter som kom innan centralen öppnats första gången: vyerna skapas först när de öppnas,
  och `Spelskarm.rapport` gav bara rapporten till de vyer som fanns. Nu håller skärmen rollernas senaste rapport med
  klockan när den kom (som `app._spoke` i `ui/app.py`) och ger dem till en vy när den skapas (`Vy.rapport(r, t, nar)`);
  en Tab inom 3 s efter en rapport visar stationen tänd resten av tiden, som i terminalen.
- I rött ljus hade den gula zonen (provdjupet till krossdjupet, lutningen, länsen) samma färg som ringen och skalans
  tal och smälte ihop med ringen. `--c-zon-gul` har nu ett eget orangerött värde där.
- Ett test per fel (`test/vyer.test.ts`: en rapport före första öppningen; `test/tema.test.ts`: zonerna skiljer sig
  från ringen, strecken, talen och varandra i alla tre uppsättningarna), som fallerar på den förra koden.

## 2026-12-17 – M4.8–4.9: centralen i klienten

- Flerspelsklientens vy Centralen (`central`, `centralen`, `centralposten`; först i Tab-ordningen, som i terminalen) är
  en mätartavla under mässingsskylten `ЦЕНТРАЛЬНЫЙ ПОСТ · centralen` (`web/client/src/vyer/central.ts`, som
  `ui/central.py` och `ui/central_render.py`): gyro, sidroder och telegraf på vänstra väggen, fart, djuproder och djup på
  högra, lutning, trim, batteri, läns och klocka i raden under. Bara egna instrument och vem som talar, aldrig något om
  andra fartyg.
- Mätarna (`instrument.ts`, som `ui/instruments.py` och `ui/central_instruments.py`) i SVG: matta urtavlor, prov- och
  krosszonen, kavitationszonen som flyttar med djupet, det beordrade som ◆ på ringen och ▸ i avläsningen, telegrafens
  handtag och maskinens svar, B för back, libellen. Avläsningen är exakt; visarna vrids varje bildruta med terminalens
  tröghet (τ 0,5 s, kursen den korta vägen) så länge vyn står framme, och loopen slutar av sig själv när den byts.
- Periskopet hissas och okularet pekar dit periskopet ser relativt fören; tornluckan visar himlen (dag eller natt) och
  någon på stegen när bryggan bemannas eller utryms. Julgranen med lampan och ordet (öppen, blåser), snabbtelefonen
  med nio stationer som lyser i rollens färg i 3 s efter en rapport (ny krok `Vy.rapport`, också medan vyn är stängd).
  Larmlamporna blinkar vid jakt och brand, röken fyller uppifrån och vattnet nerifrån i tre nivåer, starpoms skylt
  på durken. Rött ljus som i resten av klienten; färgerna är namn i alla tre uppsättningarna (`--c-…`, `--roll-…`).
- Ett fönster under 760 × 400 bildpunkter får avläsningarna som rader i terminalens ordning (`READOUT_WALLS`), inte
  mindre mätare. Vyn har inga egna tangenter.
- Ur Python i stället för avskrivet (`web/exportera.py`, `ord.json central`): skalornas gränser, tröghet, telegrafens
  steg och vinklar, julgranen, telefonen, skyltarna och radernas ordning (`STARPOM_SIGN` är nu ett namn i
  `ui/central_render.py`). En natt i kuba-kort (frö 1) med djupbyten, periskopet, en gir och back som fixtur
  (`web/fixturer.py CENTRALS`, `central-kuba.json`) med varje mätare som `build_dials` ger den; `test/central.test.ts`
  kräver samma skalor, zoner, märken, visare och avläsningar för alla 29 sändningarna, och ritar i ljusa och mörka
  färger och rött ljus. Playwright tabbar till centralen först och byter färger med den öppen.

## 2026-12-17 – M4.6–4.7: granskningens rättelser

- Nivåernas etiketter i profilen ritades med kontur: regeln för de streckade linjerna (`.profil .p-niva`) träffade
  också namnen och talen till höger och vänster, och krossdjupets fick 2 px, kladdigt i liten mono. Konturen gäller nu
  bara linjerna (`line.p-niva`); namnen är vanlig text i nivåns färg som i `profile_render`.
- En lodning före fönstret ritades ändå: djupare än skalan som `▾` i vänstermarginalen ovanpå djupets tal (eller
  utanför bilden), och en sträcka som tog slut före fönstret som en smal yta vid kanten, med sitt djup i bottenbandets
  skala. Nu tar `ProfilRam.strackor` bara sträckor som når in i fönstret och pilen ritas bara i det, som terminalens
  `_sounded_columns` och `g.put`.
- Ett test per fel (`test/ubat.test.ts`), som fallerar på den förra koden.

## 2026-12-17 – M4.6–4.7: ubåten i klienten

- Flerspelsklientens vy Ubåten (`ubåt`, `profil`, `system`; Tab efter sonaren) är varvets ritning
  (`web/client/src/vyer/ubat.ts`, som `ui/boat.py` och `ui/boat_render.py`): genomskärningen överst, djupprofilen till
  vänster och systemtavlan till höger. Smalare än 800 bildpunkter står profilen över tavlan; ger genomskärningen
  profilen och tavlan mindre än 260 bildpunkter blir avdelningarna lampor i rubriken (`I II III …` i tillståndets färg,
  `≈ 6 ton`). Rubriken säger djupet, det beordrade, farten, kursen och det värsta (`FARA`).
- Profilen (`profilritning.ts`, som `ui/profile_render.py`) som SVG: nivåerna streckade efter tecknet, provdjupet som
  varnar från 90 % och krossdjupet förbi provdjupet, vårt djup som en linje, det beordrade med pil, flytkabeln, båten.
  Grund botten i bilden (kortets djup prickat, lodningarna som ytor, färska eller gamla, en lodning gäller till nästa);
  djupare bryts axeln och botten får ett band med egen skala i hundratal, `?` där ingen vet och "ekolod ger
  bottendjupet" när inget är känt. Isen per kolumn, ljudremsan under med det viktigaste ljudet per ruta och de nära
  inverterade. `+`/`−` djupskalan, ←/→ tiden, mellanslag automatiskt, bara med tom orderrad; läget når aldrig servern.
- Genomskärningen (`skrovritning.ts`, som `render_hull`): rundad för, avsmalnande akter med roder och propeller, tornet
  över III, avdelningarna i tillståndets färg med nummer, namn och läge, vattnet per avdelning (annars i kölsvinet),
  skotten gula när de är stängda, trimtankarna i I, III och IX, "~ 6 ton vatten, läcker, skotten stängda" under.
- Tavlan (`systemtavla.ts`) i HTML: panelerna efter allvar med stridsavdelningen på ryska, märket, etiketten, stapeln
  och texten, torpedrören (laddat, "SET-53 3:12" under laddning, tomt). Får den inte plats fälls lugna paneler efter
  `FOLD_ORDER` till raden "allt i ordning: …" och sedan visar de oroliga bara larmen, som `render_compact_panels`;
  i bredd två spalter. Färgerna är namn i alla tre uppsättningarna (`--r-…` ritningen, `--p-…` profilen, `--t-…`
  tillstånden, `--u-…` vattnet, skotten, tankarna).
- Ur Python i stället för avskrivet (`web/exportera.py`, `ord.json ubat`): skylten, skalorna, stegen, de streckade
  nivåerna, ljudens företräde, förklaringen (och tavlans tillstånd, `boat_render.STATE_LEGEND`), panelerna med rysk
  skylt, fällningsordningen, märkena och orden. En riktig ubåt efter sjunkbomberna ur jagad-kort (frö 2, passiv kapten,
  28,5 min) som fixtur (`web/fixturer.py BOATS`, `ubat-jagad.json`) med vad terminalen räknar ur den
  (`auto_time_zoom`, `auto_depth_zoom`, fällningen per höjd); `test/ubat.test.ts` provar porten mot det och ritar i
  ljusa och mörka färger. Duellens fixturer prövar nu också systemtavlan. Playwright tabbar till ubåten och tillbaka och
  byter färger med den öppen. `djup.ts` (djupmätaren) använder profilens hjälpare.
- Rättat på vägen: `FARA` i rubriken var osynlig i rött ljus (texten `--ljus` på `--hot`, samma färg); nu `--falt`.

## 2026-12-17 – Djupprofilens sändning som tillägg

- Djupprofilen skickades hel vid varje sändning (högst 4/s): vårt djup och sjökortets djup växer med en punkt var 10:e s
  i tre timmar, ~12 kB efter 45 min i clyde-in och upp mot 50 kB efter tre timmar. Nu går den som sonaren
  (`ProfileItems`/`ProfileTable` i `sim/remote.py`, samma packning som `SonarItems`): serierna som tillägg med punkten
  för just nu kapad, nivåerna, lodningarna, isen och ljuden som nummer. Clyde-in efter 45 min: 275 byte per sändning.
  `Seat.push` och `PushGame` packar och packar upp; klienten har `ProfileTable` i `tabeller.ts`. Protokollet höjt
  till 4. Prov i `tests/test_net.py` (samma vy varje sekund, och storleken efter 45 min).

## 2026-12-17 – M4.4–4.5: granskningens rättelser

- Sonarens etiketter stannar i vattenfallet: en etikett som krockade kunde flyttas upp ovanför bildens kant och ritas
  över bäringsskalan (konvojen, 30 min: `S-6` och `S-7`). Etiketten för ett spår överst står nu just innanför kanten,
  och skalan och golvet är upptagna (`placeraEtiketter(…, w, h)`), som terminalens `_label` som bara skriver i
  vattenfallets rutor.
- Kontaktradernas tak räknas ur vattenfallet och raderna tillsammans (terminalens hela höjd), inte ur vattenfallet
  ensamt, som krymper när raderna blir fler: antalet kunde pendla mellan 3 och 4 i varje bildruta.
- `färger` ritar om den öppna vyn genast. Sonarens canvas läser färgerna när den ritas och behöll de gamla tills nästa
  sändning, som aldrig kommer medan rummet står eller efter slutet.
- I rött ljus har lösningens kvaliteter (`--s-q0`–`--s-q3`) egna nyanser, mörkare till ljusare, skilda från hotens och
  de okända kontakternas spår; förut var god samma färg som en okänd kontakt och dålig samma som ett hot.
- Ett test per fel (`test/sonar.test.ts`, `skarm.test.ts`, `tema.test.ts`), som fallerar på den förra koden.

## 2026-12-17 – M4.4–4.5: sonaren i klienten

- Flerspelsklientens sonar ritar vattenfallet som terminalens (`web/client/src/vyer/sonar.ts`, `sonarritning.ts`, som
  `ui/sonar.py` och `ui/sonar_render.py`), men i full upplösning: varje bäring är en prick, bunden med en linje när
  nästa ligger inom 30 s och 12°, ljusare och bredare ju starkare ljudet är. En sträcka över bildens kant delas i
  två i stället för att strykas. Plottets lösning är streckad i kvalitetens färg (↑ döljer den), en fientlig torped
  ritas över allt, neutrala och tappade är dämpade, pingarna under spåren, våra girar som en svag linje tvärs över.
- Prickarna och linjerna ritas på en canvas ur en ritlista av rena funktioner (provas utan canvas); skalan med
  `för/sb/akter/bb` och F eller N på linjalen, klockslagen, marginalens `↻`/`↺` och egna ljud och etiketterna
  (`S-3`, `torped 1`, `∅`, `‹gir`, kortets regler så att de inte krockar) är SVG ovanpå. Färgerna är namn (`--s-…`,
  grön fosfor på mörk skärm i båda färgvalen, rött ljus ovanpå) som canvasen läser ur `stil.css` vid varje ritning.
- Under bilden en rad per kontakt (bäring, drift i ord, lösningens och klassningens kvalitet; "… och n till"), och
  teckenförklaringen. Tangenterna som terminalens: `+`/`−` fönstret 10/30/60 min, ←/→ vrider 30°, mellanslag norr
  eller fören i mitten, ↓ sann/relativ, ↑ lösningen; bara med tom orderrad, och läget når aldrig servern.
- Ur Python i stället för avskrivet: teckenförklaringen, stegen och `drift_words` med provvärden (`web/exportera.py`,
  `ord.json sonar`), och en riktig sonar ur konvoj-kort som fixtur (`web/fixturer.py SONARS`, `sonar-konvoj.json`:
  vyn, de sista sekundernas paket, kursen vid olika tider och kontaktraderna i ord), som `test/sonar.test.ts` packar
  upp och ritar i ljusa och mörka färger. Playwright tabbar sjökort → sonar → översikt och byter färger med sonaren
  öppen.

## 2026-12-17 – Sonarens sändning: punkten för just nu kapas

- Kurslinjen (navigatören) och plottets lösningar slutar med en punkt för just nu som byts varje sekund. Den fick
  `SonarItems` att skicka om hela serien vid varje sändning, ungefär 7 av 10 kB. Nu har en serie också hur många
  punkter i slutet som kapats: `[serie, bort, kapa, nya, huvud]` (`sim/remote.py _tail`, `SonarTable` och klientens
  `tabeller.ts`). Konvoj-kort efter 30 min: tillägget 15 kB ⇒ 1–6 kB (det som är kvar är lösningar som räknats om).
  Protokollet är höjt till 3 (`PROTOCOL`, klientens `PROTOKOLL`); fixturerna är gjorda om.

## 2026-12-17 – M4.3: sjökortets teckenförklaring, och Tab i webbläsaren

- Under kortet står teckenförklaringen med terminalens 29 poster, varje tecken i sin stils färg. Den exporteras ur
  `ui/chart.py LEGEND` (`web/exportera.py`, `teckenforklaring`), så att terminalen och klienten aldrig går isär.
- Playwright-provet (`e2e/duell.spec.ts`) tabbar till sjökortet, zoomar med `+` (raden förblir tom och har fokus) och
  tabbar tillbaka till översikten.
- Efter granskningen: linjer och ringar som går genom bilden ritas fast ändarna eller mitten ligger utanför
  (klippta mot bilden), en bärings etikett står där linjen lämnar bilden (terminalens sista synliga ruta), en vänd
  etikett står helt till vänster om sitt märke och ingen etikett går utanför vänsterkanten, rutnätets tal ligger
  ovanpå land, och ett klick i kortet ger orderraden fokus tillbaka (utom när text är markerad).

## 2026-12-17 – M4.2: sjökortet ritat i klienten

- Flerspelsklientens sjökort ritar allt som terminalens gör (`web/client/src/vyer/kortritning.ts`, som
  `ui/chart_render.py`): lagren i ordning, besticket prickat och farleden streckad, kust och djupkurvor som linjer
  och djupsiffrorna på dem, land som en yta, osäkerhetens ringar streckade och bleka (inte när de ryms i märket),
  bäringslinjer och fartvektorer som börjar utanför märket, märkena med symbol och etikett, blyertsen, solfjädern
  och torpedbanorna. Kontakternas och öppningarnas färg följer lösningens kvalitet, det bleka är blekt.
- Etiketterna krockar inte: högre lager först, inom ett lager det nyaste; en etikett som inte får plats prövas en
  och två rader upp och ned och stryks annars, aldrig över ett märke; vid högerkanten står den till vänster.
  Kontakter och huvudstabens punkter utanför bilden får en pil vid kanten med etiketten.
- Varje stil är en klass och varje färg ett namn i `stil.css` (dagkort, nattkort, rött ljus). `web/fixturer.py`
  spelar in ett riktigt kort ur konvoj-kort (`CHARTS`, `sjokort-konvoj.json`) som `test/sjokort.test.ts` ritar i
  ljusa och mörka färger.

## 2026-12-17 – M4.1: vyerna i klienten, och sjökortets grund

- Flerspelsklienten har vyer utöver översikten (`web/client/src/vyer/vy.ts`, `VYER`, som `ui/views.py`): en vy fyller
  mittfältet, och huvudraden, förslaget, platserna och orderraden står kvar; loggen krymper till en remsa.
  Tab går översikt → sjökort → översikt (också med text i raden), Esc stänger vyn med tom rad och tömmer annars
  raden, och vyns ord växlar den (`sjökort`, `kort`, `karta`; `översikt` tillbaka). Vyns tangenter gäller bara med
  tom rad och går före orderhistoriken; bokstäver är aldrig vytangenter.
- Sjökortet (`src/vyer/sjokort.ts`) ritas som SVG i sjömil: papperet, rutnätet med tal vid kanterna, kvadraten och
  båten. `+`/`−` zoomar i 13 steg (8–750 bildpunkter per sjömil), pilarna flyttar, mellanslag följer båten igen.
  Kortets färger (dag- och nattkort, rött ljus) är namn i `stil.css`.
- `test/vyer.test.ts` vaktar att varje vy i klienten finns i `ui/views.py` (beslut 7).

## 2026-12-17 – M4.0: färgerna och tätt läge i klienten

- Flerspelsklientens färger är namn med tre uppsättningar värden i `web/client/src/stil.css`: ljusa (`:root`),
  mörka (`body[data-farger=morka]`) och rött ljus (`body.rott`, natt och stridslarm), som ligger ovanpå båda.
  Avstånd och storlekar är också namn, satta för det täta läget (text 13 px, mätare 18 px, mindre luft).
- Spelaren väljer: ordet `färger` växlar, `färger ljusa` och `färger mörka` väljer (klientens egna ord,
  `web/exportera.py` `COLOUR_WORDS`, går aldrig till servern), och menyn har en knapp. Valet sparas i
  webbläsaren (`src/tema.ts`) och sätts när sidan laddas.
- Huvudskärmen i tätt läge: mätarremsan på en rad utan ryskan (den står i talet och loggen), kontakterna som
  en tabell (kontakt, bäring, drift, avstånd, kurs · fart, lösning) med slaget som en rand och det tappade blekt.
- Vakterna (`test/tema.test.ts`): ingen färg i en vy eller utanför de tre blocken, varje uppsättning sätter
  samma namn, och rött ljus vinner över de mörka. Tabellens celler i `test/oversikt.test.ts`.

## 2026-12-17 – Mätningen på servern, och komprimeringen med hela fönstret

- `kalibrering/server_matning.py --mot wss://… --stats "…"` mäter mot den riktiga servern: tjänstens minne,
  processor och utgående trafik ur systemd, websocketens ping och tiden till svar. Högst ett rum (lobbyns
  gränser per adress); skriptet säger ifrån om andra har rum, och hänger inte när servern säger nej.
- Hetzner, ett rum: 35–41 MB, 0,9 % (tid 1) och 3,5 % (tid 10) av en kärna, ping ~27 ms. Men trafiken var
  ~9 gånger uppskattningen: 2,4 kB/s per spelare i tid 1 och 13 kB/s i tid 10. Orsaken var websockets
  standardfönster för komprimeringen, 12 bitar. Servern komprimerar nu med hela fönstret (15 bitar), som
  lokalt ger 0,3 kB/s i tid 1. Siffrorna i `docs/SERVER.md` § 6; mätas om när det är utlagt.

## 2026-12-17 – M1.10: K-114 på servern

- Flerspelets server går på den gemensamma servern bakom `/k114`. Flerspelssidan på GitHub Pages har serverns
  namn inbyggt (variabeln `K114_SERVER`), och varje push till main lägger ut servern före sidan (`pages.yml`,
  jobbet `server`; första versionen 69a5e3132cf7).
- Kontrollerat utifrån efteråt: hälsan `{"rum": 0, "spelare": 0, "alla_rum": 0}`, en websocket från
  `https://thohig.github.io` öppnas, en annan `Origin` får 403, och de andra spelen svarar som förut.
  Läget på servern står i serverrepots `docs/gemensam-server.md`.
- Kvar är kontrollpunkt A: två kaptener på den riktiga sidan.

## 2026-12-17 – M1.10 förberedd: serverrepot, och utläggningen säkrare efter granskningen

- **Serverrepot** (`thohig-server-hetzner`, lokal commit): `/k114*` till 127.0.0.1:8802 i Caddyfile och i
  `cloud-init.yaml`, porten i portlistan, väntan på `"alla_rum": 0` i `caddy/installera.sh`, `k114` i trafikvakten
  och dess test, och tabellerna i `docs/gemensam-server.md`. Inget är lagt på servern.
- **Granskningen** (tre granskare, var och en med en verifierare) hittade ett allvarligt fel i M1.9:
  importkontrollen kör paketets kod som `k114-deploy`, i en mapp som den användaren ägde, där `k114-byt` som
  root skrev läget och pekarna. Kod i paketet eller ett förgiftat beroende kunde då få root att skriva i
  valfri fil. Nu skriver `k114-deploy` bara i `/opt/k114/utlagg`. Root äger `/opt/k114`, hemmet och
  `authorized_keys`. `k114-byt` läser bara ett kontrollerat id därifrån och har härdats i systemd.
- **Övriga fynd:** `k114-deploy` har fått ett lås, och `pages.yml` avbryter inte längre en körning (en
  avbruten utläggning kunde lägga ut en äldre version efter en nyare). En misslyckad version prövas inte igen
  varje minut. Actions varnar när servern väntar på rum medan sidan publiceras. Kontrollen utifrån kräver
  K-114:s hälsa och godtar inte längre Caddys reservsvar. Dokumenten säger nu 256 MB och `"alla_rum": 0`, och
  att `K114_SERVER` är en variabel.
- **Provat lokalt** med riktigt uv och en riktig server: första utläggningen, oförändrat paket, ny version,
  trasig version tillbakalagd och inte prövad igen. `tests/test_deploy.py` har fått prov för id:t, länkar och
  läget.

## 2026-12-17 – M1.9: utläggningen av flerspelets server

- **`deploy/`** följer Ubåtssims mönster (`docs/SERVER.md` § 5):
  - `installera.sh` (en gång som root): användaren `k114-deploy` med tvingat kommando och uv 0.13.15 med
    kontrollsumma under `/opt/k114/bin`. Tjänsten och bytet installeras, och Caddy rörs inte.
  - `k114.service`: `DynamicUser`, skydden, `MemoryMax=256M`, `CPUQuota=100%` och `IPAccounting`.
  - `k114-deploy`: tar ett paket från stdin, godtar bara `sim/`, `server/`, `pyproject.toml`, `uv.lock` och
    `.python-version`, installerar med uv (Python 3.12) och provar importen.
  - `k114-byt` med timern: byter när `"alla_rum": 0`, och lägger tillbaka den förra versionen om den nya inte svarar
    inom 15 s.
  - `packa.py`: samma källor ger samma paket.
- **`pages.yml`** har jobbet `server`, som skickar paketet över SSH före sidan. Det hoppas över tills hemligheterna
  `K114_SSH_HOST`, `K114_SSH_KEY` och `K114_SSH_KNOWN_HOSTS` finns.
- **Mätningen** (`kalibrering/server_matning.py`, § 6): 20 rum i tid 10 tar 72 MB och 17–26 % av en kärna. Trafiken
  är ~1 MB/h per spelare i tid 1 och ~3,3 MB/h i tid 10 (deflate).
- **Provat lokalt** med låtsad systemctl: väntan på rum, byte, oförändrat paket, återställning och avvisade paket.
  `tests/test_deploy.py` vaktar det, och `tests/valj.py` kör testerna när `deploy/` ändrats.
- **Kvar:** 1.10, serverrepot och hemligheterna (din SSH). På servern är inget provat än.

## 2026-12-17 – M3.6: Lasten per område

- `kalibrering/varld_last.py`: 1, 2, 4 och 8 båtar (ja-boten) i världspatrullen i samma värld, i tid 1 och tid 10, med
  vyerna byggda och packade som servern gör för en spelare. Mäter processor per båt och spelsekund (havet och vyerna
  var för sig), minne och sparfil. Tabellen i `kalibrering/README.md` och i rapporten till kontrollpunkt B
  (`docs/PLAN_VARLDEN_D3.md`).
- Vad det visade: havet tar 0,3–0,6 ms per båt och spelsekund, vyerna resten; 8 båtar i tid 10 är ~¼ kärna och 118 MB
  efter 2 h men ~½ kärna och 270 MB efter 6 h, för att djupprofilen bär hela patrullens djuplogg och sjökortets tabell
  växer. Att gallra dem är en sak före M5.
- Världspatrullen har namn för 8 båtar (`varld.NAMES`), och ett test att 8 båtar börjar fria från fienden.

## 2026-12-17 – M3.5: Den långa patrullen sparad, botarna och kontrollpunkt B

- **Spara och fortsätta:** en världspatrull sparad efter sex timmar och inläst går vidare med samma rapporter, vyer och
  sparfil (`tests/test_state.py`), likaså två båtar i samma område efter två timmar. I verkstaden:
  `uv run python kalibrering/varld.py spara FIL timmar [frö] [bot]` (efter 6 h: 2,6 MB, samma 500 rapporter de följande
  6 h). Ingen rad "Fortsätt" i menyn än: det kräver `ui/app.py`.
- **Botarna** (`kalibrering/varld.py`, passiv, ja och verktyg som i `krig.py`): beredskapen per timme, uppgifterna,
  jaktgrupperna och patrullerna. Siffrorna i `kalibrering/README.md`, rapporten i `docs/PLAN_VARLDEN_D3.md`
  (kontrollpunkt B).
- **Kalibrerat efter första mätningen:** patrulljagarna lyssnar bara i lugn och pingar från beredskap 1,5 (passiva
  boten förlorad 3 av 8 ⇒ 0); tätare tidtabell (konvojer var 3–6 och 4–8 timme, styrkor var 5–9, ankarplatsen 2–5
  timmar emellan) och räckvidden 20 nm (uppgifter 15 ⇒ 24 på 8 dygn med ja-boten); "fortsätt patrullera" när en
  uppgift är avgjord och inget nytt finns (ordern blir patrull igen i stället för att stå kvar på anfall).
- **Kontrollerna:** `pytest --slow` 1591 gröna; `kontroll.py` mot baslinjen oförändrad för alla gamla scenarier.
  Världspatrullen står inte i `kontroll.py` (`UTAN`): den slutar nästan aldrig inom 15 h och mäts med `varld.py`.
- Kvar till M5: båtens kunskap gallras inte efter TMA-fönstret (bäringarna växer med patrullen); flera båtar som rum
  på servern; AI-ubåtar i världen.

## 2026-12-17 – M3.4: Order och mål per båt

- **Stabens order per båt** kommer ur läget (`campaign.Assignment`, sedan 3.2) och blir båtens
  `Knowledge.order_tasks` genom telegrammet (`TasksOrdered`), som i krigspatrullen. Får två båtar samma konvoj
  säger telegrammet "EN EGEN UBÅT OPERERAR I OMRÅDET", utan namn.
- **Målet per båt** (`goals.PatrolGoal`): en båt är klar när staben kallat hem just den (`mission["recalled_boats"]`)
  och den lämnat området i undervattensläge utan att någon har den; världen slutar när alla båtar är klara eller
  sänkta. Uppgifterna avgörs per båt och order (`mission["war_tasks"]` med båtens id).
- **Flera båtar** (`scenario.varld.world_patrol_room`): ett `Scenario` per båt i samma värld (K-114, K-119 …),
  minst 15 nm isär och 12 nm från fienden vid start. Inte i menyn och inget rum på servern än (M5); provat med
  `Sea` i `tests/test_campaign.py`: egna uppdrag och egen numrering, samma konvoj till båda, slutet per båt.
- En båt: samma spel som i 3.3 (fingeravtrycket för `karibien` oförändrat).

## 2026-12-17 – M3.3: Beredskapen per område

- **Fienden minns** (`area.Readiness`, sanning, en siffra per område): stiger när jägarna får en båt (+0,5, högst en
  gång i timmen hur många jagare det än är), när ett flygplan själv hittar en (+0,5 per plan), när nätet pejlar en
  sändning (+1) och för varje sänkt fartyg (+1); halveras på 6 h speltid; högst 5.
- **Det beredskapen styr** (`campaign.WorldTheatre._readiness_acts`):
  - patrullerande jagare: 1 i lugn, en till för var 1,5 steg, högst 4. De kommer in från Kubasidan och söker var
    sin ruta på 30 × 30 nm; de som blir över och inte har något går hem och tas bort när ingen båt är nära;
  - flyget: i lugn var 2–4 timme (`KARIBIEN.air`), senast 4 h / (1 + beredskapen) efter förra planet;
  - jaktgruppen efter en pejling: spärrtiden 60 min / (1 + 0,5 · beredskapen), och den startar 15 % närmare per steg
    (högst 60 %; `Theatre._send_hunters` tar avståndet, krigspatrullen oförändrad).
- **Besättningen får veta det** genom stabens telegram när beredskapen går över 1,5 ("ökad ubåtsjaktverksamhet") och
  3 ("stark"), och när den sjunker igen ("har minskat"), med hysteres 0,5. Aldrig siffran; ett osänt telegram ersätts
  av det nyare.
- Första provet (ja-boten, 12 h, frö 1–3): beredskapen 1–3,5 efter 12 h, 1–3 patruller. Utan spärren per timme drev
  den till taket på tre timmar (varje eskort som tappade och fick oss igen räknades) och ja-boten sänktes.
- `tests/test_campaign.py`: halveringen, patrullerna upp och ned, telegrammen utan siffror, flyget, jaktgruppen
  närmare.

## 2026-12-17 – M3.2: Krigsskådeplatsen efter kalendern (världspatrullen)

- **Nytt scenario `karibien`** (krigsavdelningen, "Världspatrullen norr om Kuba"): två dygns patrull i
  kvadraterna norr om Kuba, 60 × 60 nm (`sim/scenario/varld.py`). Ordern säger bara patrullera; ingenting i
  havet är lagt ut för oss. Hemkallad: ut ur området i undervattensläge, som i krigspatrullen.
- **Motorn** (`sim/campaign.py`, `WorldTheatre`, en underklass till `Theatre`): konvojerna och styrkorna avgår
  längs rutterna och fartygen ankrar vid banken när kalendern säger det, var båten än är. Det som var på väg när
  området började ligger så långt fram på rutten som det hunnit. Det som lämnat området tas bort när ingen båt är
  nära.
- **Staben per båt** (`Assignment`): strax före sambandstillfället det närmaste båten kan nå (en konvoj som går
  förbi inom 15 nm de närmaste 4 timmarna, ankarplatsen inom 30 nm) och inte haft; telegrammen numreras per båt.
  Når inte telegrammet båten innan det är för sent dras uppgiften tillbaka utan ett ord. Avgörandet som i
  krigspatrullen, per båt, i `mission["war_tasks"]` med båtens id. Hemkallelsen per båt: torpederna (räknade per
  båt), skrovet eller två dygn.
- **Båten börjar** minst 12 nm från närmaste fientliga fartyg.
- `Theatre.pending`/`deliver` tar radions båt (krigspatrullen bryr sig inte); fingeravtrycket för de gamla
  scenarierna är oförändrat. Konvojens fartyg skapas nya för varje konvoj: delade konstanter blir kopior när
  världen sparas, och sparfilen skilde sig då före och efter en inläsning (`test_state`, alla scenarier).
- Provat: `tests/test_campaign.py` (samma konvojer med båten i ett annat hörn, uppgift 1 till båten, det som gått
  ut tas bort, hemkallelsen när torpederna är slut).

## 2026-12-17 – M3.1: Karibien som område, med kalendern

- **Havsområdet** är en egen klass (`sim/area.py`, `AreaDef`): platsen, storleken, sjögången och vädret, regnet och
  dimman, den civila trafiken och flyget. Krigspatrullen bygger sitt hav ur `KARIBIEN_KRIG` (kvadrat 14, 30 nm);
  fingeravtrycket är oförändrat. Planen sa Norska havet, men `krig` ligger norr om Kuba: området blev Karibien
  (beslutat 2026-12-17).
- **Världens område** `KARIBIEN`: kvadraterna norr om Kuba, 60 × 60 nm, med tre rutter (två för konvojer, en för
  landstigningsstyrkor) och en ankarplats vid banken i väster.
- **Kalendern** (`Calendar`) dras en gång ur områdets frö: avgångarna längs varje rutt och fartygen på ankarplatsen,
  var och en med sin egen ström, så att en längre horisont bara lägger till händelser i slutet. Den sparas med
  världen (`tests/test_area.py`).

## 2026-12-17 – M1.11: Flerspel i huvudmenyn och i README

- **Huvudmenyn** har Flerspel ovanför Inställningar, med en beskrivning bredvid. Enter öppnar flerspelets sida
  (`ui/menu.py`, `MULTIPLAYER_URL`). I webben öppnas `flerspel/` bredvid spelet i samma flik, eftersom
  `pyodide_driver.open_url` gör adressen relativ. I terminalen öppnas Pages-sidan i webbläsaren. Provat i den
  byggda webbversionen.
- **`web/bygg.py`** bygger med `flerspel/` när webbklienten är installerad, så att länken fungerar lokalt.
- **README:** flerspelet under Spela, och kommandona och filerna under Utveckling och Arkitektur. I `web/README.md`
  står hur `K114_SERVER` byggs in.
- **Kvar i M1:** 1.9 (utläggningen) och 1.10 (serverrepot, din SSH). Tills dess säger Pages-sidan att ingen server är
  inställd.

## 2026-12-17 – M1.8: e2e med två kaptener, och granskningens rättelser

- **E2e** (`web/client/e2e/duell.spec.ts`, Playwright med Chromium): den riktiga servern
  (`python -m server --alla-origin` på port 8812) och den byggda klienten. Två webbläsare med var sin
  `localStorage`. Testet går igenom:
  - rummet och koden, skriven med gemener;
  - båda platserna;
  - att klockan går;
  - `kurs 090` till "Jest, kurs 090";
  - `tal av`, som stannar i klienten;
  - ja med knappen på navigatörens förslag, tills besättningen säger "Verkställer: …";
  - en omladdad sida som tar tillbaka båten;
  - slutet hos båda;
  - inga fel i sidan;
  - och, i ett eget test, att en kod som inte finns ger fel i menyn.

  Tar ~11 s. `tests/valj.py` kör det när `web/client/`, `server/` eller nätet ändrats. CI har jobbet `e2e` i
  `tester.yml`, som laddar upp spåren när något går fel.
- **Granskningen** (tre granskare och tre prövare): 21 fynd höll vid prövningen. Rättat:
  - **Återanslutningen:** "båten har redan en kapten" med vår egen nyckel betyder att servern ännu inte märkt att
    den gamla förbindelsen dött (ping 20 + 20 s). Det felet räknades som slutgiltigt, och nyckeln glömdes för gott
    efter ett wifi-byte. Nu försöker klienten igen.
  - **Platsen glöms bara när rummet är borta**, och bara om det är just den här anslutningens plats. En fel kod i
    "Gå med" eller en andra flik raderar inte längre ditt rum.
  - **Platsen gäller en server:** en länk med `?server=` till en annan server får varken "Fortsätt" eller nyckeln.
  - **Felen syns:** en ny anslutning som inte kommer in visar försöken och har en väg tillbaka till menyn, och ger
    upp efter en minut. En annan protokollversion stänger förbindelsen och säger varför. En ogiltig adress kraschar
    inte.
  - **Vakt mot halvöppna förbindelser:** går rummet utan att något hörts på 20 s öppnas förbindelsen igen.
    Order skickas först efter hälsningen.
  - **Läget:** tillstånden heter `av`, `varning` och `fara` i spelet, men klienten letade efter engelska namn, så
    "fienden har oss" stod utan ■ och utan rött. Namnen och panelernas ordning exporteras nu ur `sim/`.
  - **Talet:** "tal av" eller "ljud av" mitt i en replik läste ändå resten. Kön är nu först in, först ut, och gammal
    rutin släpps när nästa ska sägas, som `Speaker`. Kvittensen är "Есть" med rysk röst också när besättningen
    talar svenska.
  - **Rött ljus:** kvalitetsordens och kortens färger var fasta och blev oläsliga på rött. Nu är de variabler.
  - **Loggen** står still när kaptenen läser bakåt och den översta raden gallras (Safari ankrar inte).
    PageUp och PageDown bläddrar.
  - **Fixturkontrollen** tål flyttal som skiljer i sista biten (1e-9), eftersom CI kör på Linux och fixturerna görs
    på macOS.

## 2026-12-17 – M1.4–1.6: webbklientens huvudskärm, orderrad och meny

Två kaptener kan nu mötas i övningsduellen i webbläsaren. Provat mot `python -m server --alla-origin` med två flikar:
rummet startades, den andra gick med med koden, navigatörens förslag besvarades med ja-knappen, och en omladdad sida
kom tillbaka till samma båt med klockan gående.

- **Huvudskärmen** (`web/client/src/skarm.ts`, `vyer/`), i grafiken C (beslut 9):
  - mätarremsan med det beordrade i gult och maskinen och det som är fel till höger;
  - kontakterna som kort, med kanten i kontaktens färg och kvaliteten i ord;
  - läget (UPPDRAG, PERISKOP);
  - djupmätaren ur djupprofilens nivåer och den senaste lodningen;
  - loggen som remsa, där de ryska fraserna har den kyrilliska som titel;
  - platserna i rummet.
- **Rött ljus** (`body.rott`) när det är natt eller vi är jagade, som centralen (`ui/central_render.py`). Stridslarmet
  kommer när de jagar oss, så det behövs ingen egen flagga.
- **Orderraden:**
  - ordern som text, med de senaste orderna under pil upp och ned;
  - förslaget och frågan med ja och nej, som skickas som vanliga order;
  - klientens egna ord (ljud, tal, vyer) stannar i klienten;
  - vyerna som inte finns än säger det.
- **Menyn:**
  - starta övningsduellen eller gå med med kod;
  - fortsätt i rummet med den sparade nyckeln, eller lämna det;
  - fel från servern visas i menyn;
  - slutet visas med sammanfattningen ur `GameEnded`.
- **Testerna:** `test/skarm.test.ts` (happy-dom) spelar fixturerna genom skärmen. De hittade att talet kraschade i en
  webbläsare utan `SpeechSynthesisUtterance`.
- **Upptäckt i spelet, inte ändrat:** i övningsduellen säger ordern det sanna avståndet ("cirka 4 sjömil väster").
  Stabens startplats för den andra båten har däremot σ 1,5 nm per axel, och kan hamna 0,3 nm från oss. Då föreslår
  navigatören kurs mot en punkt nästan där vi står. Står i `docs/TODO.md`.

## 2026-12-17 – M1.7: klientens tal, ryska och tal med komma

Klienten tar orden och konstanterna ur Python och provas mot Pythons egna svar.

- **`web/exportera.py` → `web/client/src/ord.json`:** innehåller
  - vyernas ord ur vyregistret;
  - ljud- och talorden;
  - talnivåerna och talets takt per roll;
  - den korta kvittensen;
  - ordlistans ryska;
  - kvalitetens namn;
  - provvärden för formateringen, räknade med `sim/fmt.py`.
- **`format.ts`:** `nm`, `kn`, `knDir`, `kurs` och `klocka`. Python avrundar exakta halvor till jämnt
  (`round(0,25, 1)` = 0,2) men `toFixed` uppåt, så halvorna avrundas för hand. Provat mot 28 värden ur Python.
- **`ryska.ts`:** `delar` (som `russian.segments`) och `talText` (kurser siffra för siffra, som
  `audio.speech_text`). Python ger samma svar på testernas meningar.
- **`tal.ts`:** webbläsarens talsyntes, med samma urval som `Speaker.wanted`:
  - talnivå, rang och tidskomprimering;
  - samma sak om samma kontakt högst var tredje minut;
  - kort kvittens;
  - Milena för ryskan, Alva för resten;
  - en kö där larm och förslag går först och gammal rutin släpps.
- **Vakterna:**
  - `test_klientkontrakt.py` faller om `ord.json` inte är aktuell, och om något av klientens egna ord tolkas som
    en order.
  - `valj.py` gör om filen när `sim/` eller `ui/` ändras.

## 2026-12-17 – M1.3: klientens förbindelse med servern

- **`anslutning.ts`:**
  - Skapar ett rum eller går med med kod, och sparar platsen (kod och nyckel) i `localStorage`.
  - Ansluter igen med samma nyckel när förbindelsen bryts, efter 1, 2, 4 … högst 30 s.
  - Ger upp och glömmer platsen när rummet är borta, fullt eller stängt, eller när servern har en annan version.
  - Order kapas till 200 tecken och skickas högst 30 per 10 s, eftersom servern stänger vid 40.
- **`adress.ts`:** vart klienten ansluter.
  - `?server=ws://…` går först.
  - På localhost är det den lokala servern (port 8802).
  - Annars `wss://` till värden i GitHub-variabeln `K114_SERVER`, som Pages-bygget sätter med esbuild. Värden står
    aldrig i repot.
- **Provat mot den riktiga servern** (`python -m server --alla-origin`): två klienter möttes med kod, havet gick,
  och `kurs 090` gav "Jest, kurs 090." och navigatörens förslag.

## 2026-12-17 – M1.2: klientens kontrakt med spelet

Klienten och spelet får inte gå isär: typerna och riktiga sändningar kommer ur Python och provas i klientens tester.

- **Typerna** (`web/typer.py` → `web/client/src/kontrakt.ts`, genererad): alla dataklasser som når gränssnittet,
  följda från vyerna och händelserna i `sim/protocol.py`. Det är 47 klasser och `Quality`. En dataklass blir ett
  objekt med fälten och `_typ`.
- **Hålet som hittades:** `SystemsView.items` var en lista utan typ, så systemtavlans delar (`Gauge` …) kom inte med
  i kontraktet. Nu är fältet typat i `sim/systems.py`. Det är bara en annotering, och fingeravtrycket är oförändrat.
- **Fixturerna** (`web/fixturer.py` → `web/client/test/fixturer/`): övningsduellen i ett rum i samma process.
  Hälsningen och sändningarna till båt 0 sparas som servern skickar dem, med vyerna `Game` ger efter den sista.
  Duellen spelas 240 s med order, och en kort duell slutar med `GameEnded`. Filerna har en fast nyckel och körs
  med `PYTHONHASHSEED=0` (mängdernas ordning), så de blir lika varje gång.
- **Klienten:**
  - `wire.ts`: trådens märken.
  - `tabeller.ts`: sjökortets och sonarens nummer, som `ChartTable`/`SonarTable`.
  - `spel.ts`: hälsningen, läget, vyerna och händelserna, som `PushGame.poll`.
  - `fixturer.test.ts` packar upp sändningarna och kräver samma vyer som spelet.
- **Vakterna:**
  - `tests/test_klientkontrakt.py` faller om typerna eller fixturerna inte stämmer med spelet.
  - `tests/valj.py` gör om båda när `sim/` ändras och kör klientens tester.

## 2026-12-17 – M1.1: webbklienten som projekt

Första steget i M1 (`docs/PLAN_VARLDEN_D3.md`): en tunn klient i TypeScript som ska ersätta Textual-gränssnittet
över nätet. Inget syns för spelaren än.

- **Projektet:** `web/client/` med TypeScript 7, esbuild och vitest (`npm run build`, `npm run check`). Bygget
  (`bygg.mjs`) ger `app.js`, sidan, stilen och typsnitten från `web/fonts/`, som Textual-versionen använder.
- **Stilen** (`src/stil.css`) har grafiken C:s färger (beslut 9). Rött ljus är klassen `body.rott`.
- **Pages** bygger klienten till `flerspel/` bredvid Textual-versionen (`pages.yml`). **CI** kör klientens
  typkontroll och tester i ett eget jobb (`tester.yml`, `klient`).
- **`tests/valj.py`:** ändringar i `web/client/` kör `npm run check` (och `npm ci` först om det behövs) i stället
  för Textuals långsamma gränssnittstester.

## 2026-12-17 – M2.2–M2.5: världen, båten och stationerna sparas; alla scenarier provade

Resten av M2 (`docs/PLAN_VARLDEN_D3.md`). Inget ändras i spelet (fingeravtrycket är detsamma). Ett spel sparat när
som helst, i vilket scenario som helst, också två båtar i samma hav, går vidare exakt som om det aldrig sparats.

- **Världen (2.2):** fartygen, AI:erna, vädret, isen, torpederna och sjunkbomberna i vattnet och spridarna
  (trafiken, flyget, helikoptern, B-36, krigsskådeplatsen) sparas utan egen kod. Världen når inget av båtarnas spel:
  sanningen kan sparas för sig. Sjökortets rutnät (`functools.cached_property`) sparas aldrig; isens fält packas
  med zlib.
- **Båten (2.3):** kunskapen, plottets spår och lösningar och rapportkön. I sparfilen delar kunskapen inga objekt
  med världen och har inga sanningens klasser (designprincip 3, testat).
- **Stationerna (2.4):** en krok i `Station` (`save_state`/`load_state`, cachar i `SAVE_SKIP`); `Game` känner
  ingen station. Navigatörens djupkurvor ritas igen ur kortet efter inläsningen (Clyde-in 5,4 MB ⇒ 0,2 MB).
- **Alla scenarier (2.5):** varje scenario (frö 2, ja-boten, de korta efter överlämnandet) spelas utan avbrott
  och sparas varje minut; sparfilen 1 min in, den sista med minst 5 min kvar och en mitt emellan läses in och ger
  samma rapporter, vyer och samma tillstånd (hela sparfilen) minut för minut i 10 min eller till samma slut.
  Övningsduellen med två båtar sparad efter 1, 10 och 25 min likaså. Därtill sparat mitt i: torped och
  sjunkbomber i vattnet, anfall och följande, pågående fix, radion i luften, starpom med befälet.
- **Vyerna ändrar inget tillstånd** (utan verkan i spel): plottets blyertsmärken rensas i `update` i stället för när
  sjökortet ritas, och ljusets cache (`Environment._light_cache`) sparas inte. Annars skilde sig sparfilen efter
  en femminutersgräns beroende på om vyerna ritats.
- **Inläsningen kör ingen kod:** bara klasser och funktioner i `sim/` och några behållare, prövade mot sin sort
  (`_ALLOWED`, `_FOREIGN`); prövat med elva tillverkade filer. Frysta konstanter (`TORPEDO_TYPES`, `CommandSpec`)
  sparas som namn, också i en dict på modulnivå, så att de är samma objekt efter inläsningen.
- **Fälten ur filen är data:** inget fält får skugga en metod, egenskap eller klass (`state.check_fields`, också i
  `Station.load_state`), `_after_load` hämtas ur klassen; annars kunde en tillverkad fil byta en metod mot något
  annat anropbart i `sim/`. Det som inte går att läsa tillbaka (klassmetoder, metoder utanför `sim/`, sammansatta
  numpy-typer) vägras redan när det sparas; en cykel genom en hashad nyckel ger `StateError`. Torpedrummets
  avslutade banor rensas i `update`, inte när sjökortet ritas (samma sak som blyertsmärkena).
- **Det som inte går:** lambdor, lokala funktioner och `itertools`-iteratorer i det som sparas (`StateError` säger
  vilket fält); numpy-vyer som delar minne blir egna kopior (inget i spelet har sådana).
- **Version 2** av formen: slumpens tillstånd som base64 (3,4 kB per ström i stället för 7). Migreringen 1 ⇒ 2
  (`MIGRATIONS`) är provad med en riktig fil i version 1 (`tests/data/state_v1.json`) och med ett helt spel.
  Saknar en äldre fil ett fält som en dataklass fått sedan får det sitt standardvärde.
- **Storleken** efter 10 min med ja-boten (JSON, och packad med gzip): se tabellen i planen, M2.

## 2026-12-17 – M2.1: spelet går att spara (formen)

Första steget i att spara världen (`docs/PLAN_VARLDEN_D3.md`, M2). Inget ändras i spelet (fingeravtrycket är
detsamma); ett pågående spel går nu att spara mitt i och läsa in igen.

- **Formen** (`sim/state.py`, anteckningen i planen): en JSON-dict med en tabell över objekten, klassen som namn och
  fälten som JSON, versionsnummer och migreringar (`MIGRATIONS`). Inte `pickle`. Slumpströmmarna sparas med hela
  sitt tillstånd, också stationernas (`rng_for`).
- **API:** `Game.to_state()`/`Game.from_state(state)` och `Sea.to_state()`/`Sea.from_state(state)`.
- **Det som fick ändras för det** (utan verkan i spel): bussens prenumerationer i kunskapen och stationerna är
  metoder i stället för lambdor; rapportköns löpnummer är ett tal (`ReportQueue._seq`) och ingen
  `itertools.count`; fiskebåtarnas vattenkrav är en klass (`clyde.DepthBand`).
- **Prov** (`tests/test_state.py`): typerna, ordningen, delade objekt, slumpen, numpy, migreringen, och kuba frö 1
  sparat efter 5 min ger samma rapporter, lägen och vyer de följande 5 min.

## 2026-12-17 – M0.4: det som ligger under en vy skrivs inte om

Steg 0 ur `docs/GRAFIK_WEBB.md`. Vyerna blir jämnare i webbläsaren, och datorn arbetar mindre.

- **Felet:** `_pump` (`ui/app.py`) uppdaterade huvudraden på huvudskärmen var 0,05 s också när en vy låg över den,
  och då skrev Textual om hela skärmen. Varje vy gick ut ~40 gånger i sekunden fast vyn ritar om 2–4 gånger.
- **Rättat:**
  - Under en vy uppdateras varken huvudraden, djupmätaren eller översikten. När huvudskärmen syns igen ritas allt
    om direkt.
  - `StatusBar.show` skriver inte om en rad som inte ändrats.
- **Mätt** med drivrutinen för webben (`PyodideDriver`) och en låtsasterminal, kuba frö 3, 150×45:

  | | före | efter |
  |---|---|---|
  | huvudskärmen | 39 skrivningar/s, 46 kB/s | 7/s, 26 kB/s |
  | centralen | 46/s, 795 kB/s | 10/s, 166 kB/s |
  | sjökortet | 42/s, 546 kB/s | 4/s, 46 kB/s |
  | sonaren | 40/s, 723 kB/s | 2/s, 35 kB/s |
  | ubåten | 39/s, 909 kB/s | 5/s, 90 kB/s |
  | utsikten | 41/s, 316 kB/s | 2/s, 15 kB/s |

- `tests/test_webb.py` räknar skrivningarna på huvudskärmen och i sjökortet (under 15/s; utan rättelsen 39).

## 2026-12-17 – M0.3: talets rang följer med rapporten

- `speech_rank`, `spoken` och mängderna `ROUTINE_KINDS`, `ROUTINE_TYPES` och `NOT_ROUTINE_TYPES` har flyttat från
  `ui/audio.py` till `sim/phrases.py`. `phrases.render` fyller i `Report.rank` (0 rutin, 1 viktigt, 2 larm och förslag)
  och `Report.spoken` när rapporten levereras. De går över nätet med rapporten, så att en klient utan Python
  väljer vad som läses upp efter talnivån utan att känna rapporttyperna.
- `ui/audio.py` hämtar namnen därifrån; inget ändras i vad som läses upp. `tests/test_speech_level.py` prövar att
  rangen fylls i och går över `wire`.

## 2026-12-17 – M0.2: sjökortet komprimeras, de statiska filerna väntar till M7

- **Mätt:** Clydes första sjökort är 4,6 MB i JSON men ~210 kB med deflate (övningen 830 ⇒ 49 kB). Websocketen
  komprimerar redan varje meddelande (permessage-deflate, standard i `websockets` och i alla webbläsare), så det
  som går på tråden är det mindre.
- **Djupkurvorna skiljer sig mellan frön** (Clyde frö 3 och 4 ger olika kort), så statiska filer per scenario går
  inte. De flyttas till M7, där världens områden är fasta (`docs/PLAN_VARLDEN_D3.md`).
- `server/app.py` säger `compression="deflate"` uttryckligen. `tests/test_server.py` kräver att förbindelsen har
  `PerMessageDeflate` och att Clydes första sjökort komprimerat är under 300 kB.

## 2026-12-17 – M0.1: sonaren skickas som tillägg

Första steget i `docs/PLAN_VARLDEN_D3.md`. Ingen ändring i spelet (fingeravtrycket samma).

- **`SonarItems` och `SonarTable`** (`sim/remote.py`): det som har punkter (bäringsspåren, torpederna, plottets
  lösning, vår kurs) är en serie per kontakt. Klienten får hur många punkter i början som fallit bort efter en timme
  (`KEEP_S`) och de nya i slutet, och övriga fält bara när de ändrats. Ändras punkterna på annat sätt skickas serien
  hel. Transienterna, girarna och raderna får ett nummer första gången, och numren går som sträckor.
- **Mätt** i konvoj-kort efter 30 min, frö 3: hel vy 268 kB, tilläggen 15 kB i median och högst 19 kB över en minut.
  Det som är kvar är plottets lösningar, som räknas om varje sekund. Med högst 4 sändningar i sekunden blir det
  ~60 kB/s i stället för ~1 MB/s per spelare.
- Protokollet är höjt till 2 (`PROTOCOL`). `test_the_interface_plays_a_boat_on_the_server` väntar nu upp till
  10 s på svaret i stället för 2 s; det föll ibland när testerna kördes parallellt, också före ändringen.

## 2026-12-17 – Servern steg 2: rum med kod över websocket, starpom när kaptenen är borta

Andra steget i `docs/SERVER.md`. Inget syns för spelaren än (webbens meny är steg 3).

- **Lobbyn** (`server/lobby.py`): ett rum startas med en kod på fyra bokstäver utan förväxlingsbara tecken
  (`CODE_CHARS`) och hittas med den, oavsett skiftläge. Gränser per IP-adress, IPv6 per /64: 3 anslutningar,
  6 nya rum i timmen; högst 20 rum. Ingen kapten ansluten på 10 min eller rummet 3 h gammalt: det stängs.
  Hälsan `{"rum", "spelare", "alla_rum"}` räknar anslutna kaptener (starpom räknas inte).
- **Websocket-servern** (`server/app.py`, `websockets` 17, extra `server` och i dev-gruppen): `/k114` och
  `/k114/halsa`; bara `Origin` `https://thohig.github.io` (fel ger 403, hälsan svarar utan); `X-Forwarded-For`
  bara från 127.0.0.1 (Caddy); första meddelandet `create` eller `join` (med koden, och nyckeln för att ta
  tillbaka sin båt); sedan bara order, högst 40 på 10 s och 4 kB styck; ett felaktigt meddelande stänger bara
  den anslutningen. En klocka för alla rum.
- **Platserna** (`sim/net.py`): varje plats har en nyckel i hälsningen; ingen annan kan ta en båt som någon haft.
  Borta i 2 min (`GRACE_S`): starpom tar befälet med spelets egen order och havet går vidare; tillbaka med
  nyckeln: `jag har befälet`. Läget har `seats` (kapten, starpom, borta, ledig), och en sändning går ut när
  det ändras.
- **`python -m server`** ersätter `server.py`; `--tcp` är den lokala TCP-servern. `tests/valj.py` kör
  `tests/test_server.py` när `server/` ändrats. `tests/test_server.py`: koderna, gränserna, stängningen, starpom,
  adressen från Caddy, att `server/` aldrig importerar Textual eller `ui/`, hälsan, Origin, två kaptener med en
  kod, fullt rum, fel kod, nyckeln, ett felaktigt meddelande.

## 2026-12-17 – Testerna efter ändringen, och webben väntar på dem

- **Webben publiceras först när testerna gått igenom.** `pages.yml` startar efter `tester.yml` (`workflow_run`) för
  en push till main och bygger den commit som testades. Förut publicerades en push som bröt något ändå. För hand
  (`workflow_dispatch`) publiceras main utan att vänta.
- **`tests/valj.py`** väljer testerna ur `git diff` (arbetskopian mot HEAD, ren kopia: senaste commiten, eller
  `--mot REF`): de snabba för all kod; gränssnittets långsamma (`-m "slow and ui"`, 35 tester) för `ui/` och `web/`;
  fingeravtrycket för `sim/` mot utgångsläget, räknat i en tillfällig arbetskopia och sparat per commit i
  `.fingeravtryck/` (51 s första gången, sedan 25 s), och de långsamma spelen (86 tester) bara om spelet ändrats;
  nätets tester; de ändrade testfilerna; allt när `pyproject.toml`, `uv.lock` eller `conftest.py` ändrats; inget
  för bara dokumentation. `--visa` visar planen.
- **Markören `ui`** sätts av `tests/conftest.py` på långsamma tester som rör gränssnittet (`run_test`, `SubApp`,
  något ur `ui/` eller `web/`).
- Mätt: snabba 18 s, alla 3:40; de tyngsta är hela spel över frön (övningens ja-bot 96 s, starpom 83 s, Clydes
  inspelning 79 s). `tests/test_valj.py` prövar reglerna.

## 2026-12-17 – Servern steg 1: rummet äger klockan, servern skickar

Första steget i `docs/SERVER.md`. Över nätet frågar klienten aldrig per sekund: det går inte i webbläsaren
(ingen väntan i Pyodide), och en fråga per spelsekund och klient vore för mycket över nätet.

- `sim/net.py`: `Room` håller havet, en `Seat` per båt och klockan (`advance`: den lägsta takt någon kapten valt,
  larm släpper resten som lokalt, och havet står tills varje båt har en kapten). `Seat.push` ger det som hänt:
  händelserna direkt, läget, och alla vyer när versionen ändrats men högst fyra gånger i sekunden (`VIEW_GAP_S`).
  Klienten får bara skicka order (högst 200 tecken); `tick`, uppvärmningen och vyerna är rummets.
- Sjökortets delar (spår, lodningar) får ett nummer första gången de skickas (`remote.ChartItems`, `ChartTable`)
  och skickas sedan som sträckor av nummer: Clyde 4,3 MB per sjökort i JSON blir ~9 kB per sändning (alla vyer),
  kuba-kort och konvoj ~10 kB; 1–7 ms på servern.
- `remote.PushGame` (klienten): `GameView` ur sändningarna, `poll()` läser det som kommit (gränssnittet varje
  bildruta, ny i `GameView` och `NAMES`; i `Game` och `RemoteGame` gör den inget), order går iväg utan väntan.
  `net.connect` ger ett `PushGame` över TCP (`TcpChannel`, en läsande tråd) och väntar på första sändningen.
- `tests/test_net.py`: klockan och takten, att havet står, sändningarna, att bara order tas emot, sjökortets nummer
  (samma sjökort tillbaka, < 1/20 av storleken andra gången, tabellen börjar om), `PushGame` utan frågor, två
  klienter över TCP, fullt rum, båten tagen igen, gränssnittet mot servern. Fingeravtrycket oförändrat.

## 2026-12-17 – Övningsduellen: den andra båten syns, och båtens nummer

- **Periskop, brygga och radar ser den andra båten** (`sim/periscope.py`, `boats_in_view`, `BoatSighting`): i ytläge
  som "sovjetisk atomubåt i ytläge" (`sub627`), på periskopdjup bara när den har periskop, radar eller antenn uppe
  ("master från en ubåt på periskopdjup", `sub627_masts`, 2,5 m över vattnet); djupare ingenting. Radarn får eko från
  masterna inom 2 nm (`MAST_RADAR_NM`). Radarvarnaren hör den andra båtens radar (`has_radar`), och vakthavande
  föreslår då djup 60 som mot en jagare. Masterna läses som de stod förra sekunden: den andra båtens stationer går
  efter våra i samma sekund. Periskopbilden har profiler för båda (`ui/silhouettes.py`).
- **Båtens nummer ur scenariot** (`Scenario.boat_name`, standard K-114): de allmänna sluttexterna säger rätt båt,
  servern skickar namnet (`hello["name"]`) och fönstrets titel blir båtens nummer.
- Fiendens pejlnät, utkik och radar gick redan mot alla båtar (steg 2).
- Duellbotarna (`kalibrering/duell_ovning.py`, frön 1–8): samma utfall som förut, ingen av dem hade masterna uppe nära
  den andra. Fingeravtrycket för ensamspel oförändrat.

## 2026-12-17 – Flerspel steg 3c: servern på samma dator

Två terminaler på samma dator, var sin båt i övningsduellen:

```
uv run server.py                 # rummet duell-ovning, frö slumpat (--seed, --port 8714, --host)
uv run main.py --anslut          # i två terminaler: första får K-114, andra K-119
```

- `sim/net.py`: `Room` (havet, en `GameHost` per båt, vilka som är tagna), `serve` (asyncio, en JSON-rad per fråga och
  svar), `TcpTransport` och `connect("värd:port")`, ett `RemoteGame` över TCP. Tappas en anslutning blir båten ledig och
  nästa anslutning tar den; havet väntar under tiden (låstakten). Ett tredje försök får "rummet är fullt".
- `ui/app.py`: `SubApp(remote=…)` hoppar över menyn och visar båtens order; rummets titel ur `ROOMS`. En systemrad säger
  att tiden går när alla kaptener tagit befälet, i den lägsta takten någon valt.
- Bara standardbiblioteket, inget lösenord, ingen kryptering: för samma dator eller ett betrott nät. Webbläsaren
  behöver en websocket, och den hör till servern hos Hetzner (`docs/FLERSPEL.md` §3–4).
- `tests/test_net.py`: två båtar över nätet, låstakten genom nätet, fullt rum, båten tagen igen, gränssnittet mot servern.

## 2026-12-17 – Flerspel steg 3: övningsduellen med två båtar

Två spelare i samma hav: rummet `duell-ovning` (`sim/scenario/duell_ovning.py`, i `ROOMS`, inte i menyn för en
spelare). K-114 och K-119 i Barents hav, 3–4,5 nm isär, var sin order och besättning; övningstorpeder i tub 1–2
och två i reserv. Första övningstorpeden under den andras skrov avgör (`DuelGoal`); annars oavgjort efter 50 min.

- Den andra båten är en ubåt som alla andra för besättningen: sonar hör den (`World.boats` utom den egna bland
  källorna), dess torpeder är torpeder i vattnet (torpedens `owner_id`), egna torpeder söker, passerar och
  träffar den (`weapons._targets`), och skroven kan kollidera. Sanningens id:n (`OWN`, `OWN2`) syns aldrig.
- Utfallet per båt: `World.end(..., per_boat={...})` eller `boat=` (förlorad, avbruten); `Game.outcome_key()` ger
  båtens del (`duel_won`/`duel_lost`, eller `lost_other`/`quit_other` när det gäller den andra).
- Låstakten (`Sea.request`): en båt som slutat väntar ingen på.
- `sim.sea.open_room(key, seed)` ger ett `Game` per båt. `kalibrering/duell_ovning.py` kör två botar (siffrorna i
  `kalibrering/README.md`). `tests/test_room.py`: låstakten, att båtarna hör och träffar varandra, utfallet per båt,
  kollisionen, samma frö ⇒ samma duell.

## 2026-12-17 – Flerspel steg 2: båtarna i världen och havet

Inget ändras i spel (fingeravtrycket, alla scenarier, är detsamma). Steg 2 i `docs/FLERA_UBATAR.md` §11.

- `World.boats` (spelarnas `OwnShip`, i ordning) ersätter fältet `own`. `World.own` finns kvar som egenskap
  (första båten) för tester och verktyg; `tests/test_boats.py` läser `sim/` med `ast` och säger ifrån om
  något där går genom `world.own` eller anropar en båtrelativ hjälpare utan båt.
- Världens hjälpare (`true_range`, `true_bearing`, `in_sight`, `tl_to_own`, `raw_signal_excess`,
  `background_at_own`, `_hunting_us`, `_outside_area`, `_in_fjord`), `masts_clear`, `ice_view`, `baffle_loss`,
  målen (`Goal.check`), vapnen (`launch_torpedo`, `launch_decoy`, torpedens `owner_id`) och sonaren
  (`SonarStation.boat`) tar båten som argument. Rörelsen, isen, botten, kollisionerna, sjunkbomberna,
  kärnladdningen och fiendens torpeder räknar för alla båtar; jagarens lyssnande, master, pejling och pingar
  prövas mot alla. Flyg, helikopter, fiske och Arktis räknar mot närmaste båt (`World.nearest_boat`), isljud
  och trafik läggs ut kring en båt (`World.some_boat`, drar ur slumpen bara med flera båtar).
  Krigsskådeplatsen tjänar den första båten (`Theatre.boat`).
- `sim/sea.py`: `Sea` äger världen och ett `Game` per båt. Ett tick: världen ett steg, sanningsloggen, sedan
  varje båts stationer (`Game._after_world`). `Game.tick()` är båtens begäran (`Sea.request`): med flera båtar går
  världen först när alla bett om nästa sekund, så rummets takt blir den lägsta någon önskat. `Game(scenario)`
  skapar ett eget hav med en båt; `Game(scenario, sea=sea)` tar nästa båt. Båt 2 och senare har egna
  slumpströmmar (`b2:sonar` …), båt 1 samma som förut. Uppvärmning bara med en båt.

## 2026-12-17 – Flerspel steg 1: snittet mellan spelet och gränssnittet

Inget ändras i spel (fingeravtrycket, 2 frön × alla scenarier, är detsamma). Första steget i `docs/FLERSPEL.md`
§5: allt gränssnittet läser går genom ett uttalat snitt, och det snittet går att köra genom JSON.

- `sim/protocol.py`: `GameView`, de 21 namn `ui/` får använda (`NAMES`). `tests/test_protocol.py` läser `ui/` och
  säger ifrån när något når förbi (världen, kunskapen, stationerna).
- Läckorna stängda: välkomstraden läste `world.own.state` (sanningen) och tar nu `status()`; periskopet, bryggan
  och bakgrundsljudet läste kunskapen direkt och tar nu `Game.bridge_picture`, `periscope_picture`,
  `periscope_blocked` och `heard_contacts()` (`HeardContact` i `knowledge.py`: beteckning, klassning, bäring,
  signalöverskott, örlogsfartyg).
- `sim/wire.py`: dataklasser, uppräkningar, tupler och mängder som JSON och tillbaka; läser bara tillbaka klasser i
  `sim` (ingen `pickle`). Alla vyer, bilder och händelser kommer tillbaka lika i sex scenarier.
- `sim/remote.py`: `GameHost` (ett `Game` som svarar på frågor i JSON, samlar gränssnittets händelser mellan svaren)
  och `RemoteGame` (samma `GameView`, vyerna hållna per version som i `Game._view`). `SubApp(game_factory=...)`
  tar ett sådant; `local_remote_game` kör allt genom JSON i samma process. Testat: samma frö och order ger samma
  rapporter och ögonblicksbilder lokalt och genom tråden, och sanningens id:n finns aldrig i det som skickas.
- Att veta till nätet: Clydes sjökort är ~700 kB JSON per vy (kusten och bottnen skickas varje gång), konvoj-kort
  ~60 kB. Det fasta i kortet ska skickas en gång när servern byggs.

## 2026-12-17 – Webbversionen: typsnittets cache och telefonvarningen

- `bygg.py` sätter typsnittens kontrollsumma i sidans adresser (`fonts/k114-mono.woff2?v=…`): ett ändrat
  typsnitt hämtades annars inte förrän webbläsarens cache gått ut.
- Telefonvarningens "Spela ändå" gick inte att klicka sedan WebGL-renderaren (dess canvas låg över);
  varningen och laddningstexten ligger nu överst (`z-index`).
- Prövat och bortlagt: egna fyllda tecken (2 × 4 fyllda delrutor i stället för braillens prickar, U+E000 i
  webbens typsnitt) för periskopets fartyg. xterm klipper tecknen vid cellkanten, så det blev mörka springor
  mellan rutorna också med överhäng, och siluetten såg ut som staplar av rutor; prickarna ser mer ut som en
  bild i ett okular. Egna tecken i typsnittet fungerar (de visades), men inte för ytor som ska gå ihop.

## 2026-12-17 – Webbversionen: tangenterna

- Ljudet har också `ctrl+l` (`ui/keys.py`, `SOUND_KEYS`): webbläsarna på Windows och Linux tar `ctrl+t` (ny flik)
  innan sidan får den. Menyn, handboken och loggen visar `ctrl+l` i webben och `ctrl+t` i terminalen.
- Under ett uppdrag frågar sidan innan den stängs eller laddas om (`beforeunload`, `web/start.py` `in_patrol`):
  `ctrl+w` är orderradens "radera ord" men stänger fliken på Windows och Linux; `cmd+r` laddade om mitt i
  patrullen. I huvudmenyn och när uppdraget är slut stängs sidan utan fråga.

## 2026-12-17 – Läsbar dämpad text

Gäller både terminalen och webben; kontrasten mätt mot bakgrunden #0b0f0c.
- Textual tonar "dim" 80 % i stället för 66 % (`TEXTUAL_DIM_FACTOR` i `ui/__init__.py` och `web/start.py`):
  etiketterna ("Ordern", "Tiden ut", förklaringarna) 3,4 ⇒ 4,4, vanlig dämpad text 5,7 ⇒ 7,9 mot den ljusa 12.
- Ubåtsvyns förklaring: "fara" och "varning" ärvde markeringens färg och blev mörkröd/mörkgul med "dim" ovanpå
  (2,5); nu dämpade som de andra orden (`ui/boat_render.py`, `legend`).
- Djupprofilens texter ("Sonar hörde:", "sonar hörde", "botten okänd", "axeln bruten", "ingen lodning") har egen
  färg, `STYLE["note"]` #6f8470 (4,8); `STYLE["dim"]` (3,0) är kvar för tecknen (`ui/profile_render.py`).
- Instrumentens siffror och namn #56705c ⇒ #6f8470 (3,6 ⇒ 4,8, `ui/central_render.py`, `PALETTES["normal"]`);
  rödbelysningen är oförändrad.
- Linjer, rutnät, kustlinjer och periskopets natt är oförändrade.

## 2026-12-17 – Webbversionen: textstorleken följer fönstret

- Texten växer med fönstret så att vyerna får minst ~150×45 tecken, 14–24 px (1920×1050: 19 px, 172×47;
  1280×720: 14 px som förut). `ctrl`/`cmd` `+ - 0` flyttar storleken i stället för webbläsarens zoom och sparas
  (`web/index.html`, `fontSizeFor`).
- Ett färgtema och en lägsta kontrast i xterm prövades och lades bort: Textual skickar alla färger som RGB, så
  terminalens palett används inte, och lägsta kontrast ljusar upp periskopets natt (hav 1,6, land 1,5, himmel 2,1
  mot bakgrunden). Text med låg kontrast: profilens "fara" 2,5, "sonar hörde" 3,0, etiketterna 3,3.

## 2026-12-17 – Webbversionen: WebGL-renderare och eget typsnitt

- Sidan ritar med xterm.js WebGL-renderare (canvas som reserv, HTML-element sist) i stället för HTML-elementen:
  ramar, linjer och block går ihop över raderna, och ritningen är snabbare (`web/index.html`, `useRenderer`;
  `?renderare=canvas|dom`).
- Eget typsnitt på Pages (`web/fonts/`, `web/typsnitt.py`): DejaVu Sans Mono med brailletecknen ritade i cellen.
  Menlo har ingen braille, så periskopbilden, kompassen och vattenfallet ritades förut med små punkter ur ett
  annat typsnitt; nu syns de som i en bra terminal, och sidan ser likadan ut på Windows och Linux.
- Bara webbversionen ändras; terminalen och spelet är oförändrade.

## 2026-12-17 – Ryska tal: kasus efter prepositioner

- `count`, `dec` och `mmss` tar ett kasus (`sim/russian.py`, `CASES`): genitiv efter "около", "от", "до"
  ("около 3 миль", "около 3 и двух десятых мили", förut "около 3 мили"), prepositiv efter "в" om avstånd
  ("в 2 милях"), ackusativ för tid som varat och efter "через"/"на" ("уже 1 минуту", "через 1 минуту
  1 секунду"). 53 fraser i plottet, navigatören, radion, vakthavande, trimmen, maskin och torpedrummet.
- Bandet: "осталась 1 минута" / "осталось 5 минут" (`recording._left_ru`).
- Bara talet ändras; spelet och kalibreringen är oförändrade.

## 2026-12-17 – Buggjakten: 44 fel rättade

En genomgång av hela kodbasen (en granskare per delsystem, varje fynd prövat av en andra som försökte
motbevisa det, oftast med ett reproduktionsskript). Rättningarna har regressionstester i
`tests/test_buggjakt_*.py`, en fil per delsystem.

Kärnan
- Ryskt tal: en lösning med okänt avstånd läste upp svensk text mitt i ryskan; nu "дистанцию пока определить
  не можем" (`sim/phrases.py`, `ru_solution`).
- "Menade ni …?" gissar aldrig ja, nej eller frågan om förslaget (`CommandRegistry.guess`): ett felstavat "utfr"
  ersatte förut besättningens förslag med "utför", och nästa ja gällde inget.
- Ett sammansatt förslag ("kurs 189, fart 12") rensas när kaptenen själv beslutat varje del (`Game._command_one`
  med `suggestion_redundant`); förut stod det kvar och ett ja vände kaptenens order.

Sensorer
- Plottets tomgångsförslag (`idle_proposals`) prövar samma spärrar som `update`: inga ben bort från bandets mål
  eller på konvojens övriga fartyg (`PlotTeam._leg_blocked`).

Egen båt
- Resten läckvatten (≤ 0,05 t, `damage.DRY_T`) ger inget skrammel: förut +2 dB utstrålat resten av spelet.
- Trimmaren mot tom eller full utjämningstank säger det en gång (`trim.limit`) och föreslår i fara en fart som
  bär, i stället för "pumpar ut N ton" var 20:e s och ett falskt "trimmad" (`stations/trim.py`, `_amounts`).
- Inget "djup 25"-larm när kaptenen beordrat ytläge i grov sjö.
- Fastnat roder i dykläge och back: rätt fras ("drar oss uppåt").
- `besattning.md`: skrovet nöts under det konstruerade provdjupet, som koden gör.

Vapen
- Kärnladdningen på kurs (`eld tub N kurs XXX`) frågar först och skjuts bara på upprepad order; förut gick den
  genast. En salva med en T-5 vägras innan något skjuts (`torpedo_room/firing.py`).
- Ett skott som väntat på rak båt och sedan frågar: ja gäller skottordern, inte kaptenens senaste rad
  (`Station._ask`, `_replay_text`, `Game.asked(text)`, `Game.order_text`).
- En fientlig torped som hörs igen efter döda sektorn är samma torped: "Torpeden hörs igen", inget nytt
  Torpeda-rop, undandjup eller skenmålsförslag (`sim/sonar.py` `regained`, `stations/incoming.py`).

Aktörer
- Den aktiva bojens riktning blandas som enhetsvektorer; förut linjärt i radianer, så 170°/190° blev 34°
  (`sim/air.py`). Utan användbart förra datum ger ekot ingen riktning.
- Grinden i nätet öppnas bara av handelsfartygen, inte av trålare, patrullbåten eller ankrade fartyg (`sim/harbor.py`).
- En sliten trål fastnar inte genast igen: ny trål ute efter 20 min (`sim/fishing.py`, `TRAWL_REPLACE_S`).

Navigatören
- Styruppdrag som beordrar fart (följ, väntläge, vak, stationens spiral) lättar från botten först
  (`_order_ahead` i `navigation/bottom.py`); förut låg båten kvar medan navigatören sa att vi gick.

Havet
- Ubåtens hörtid i Arktis räknas i sekunder (`LISTEN_S`, `US_DETECT_S = 150`), samma balans som förut.
- Clyde-in: ingen färja Wemyss Bay–Rothesay ute mitt i natten (`TrafficGenerator._start_lanes`).

Stationerna
- En pingare som hörs igen efter mer än 15 min börjar om sin jakt (`fast`, `hunting`, `slow_n` nollställs): svaga
  pingar gav förut jakttecken, stridslarm och tystnad, och larmet för starka pingar kom aldrig (`sonar_room.py`).
- Kameran fotograferar inte genom dimman (`officer.py`, `_photo_quality` mot sikten; "Dimman skymmer ankarplatsen").
- Ordonnansens väg behåller kaptenens beslut i hytten och lägesrapporten (`starpom.py`).
- Ett sent ja på lyssningsgiren behåller planen, så "akterut är tomt" med vägen tillbaka kommer; förut blev båten
  kvar i 4 kn (`baffles.py`, `_clear_pending`).
- Periskopet svarar som periskop i undervattensläge, inte som kikaren (`_optic_now`).

Radio och mål
- Staben skickar inte "RAPPORT SAKNAS" och "RAPPORT MOTTAGEN" samtidigt och slutar vänta när rapporten kommit
  (`headquarters.py`, `standing`).
- Rapportmålet godkänns om någon rapport låg i fönstret (`mission["report_times"]`), inte bara den senaste.
- Systemtavlan visar inte ett pågående, redan mottaget fönster som "Nästa samband".
- En avbruten sändning lämnar inte masten "uppe och sänder" (`transmit_until`).
- Ryska: ackusativ efter "через"/"назад" (`russian.MINUTE_ACC`).

Scenarierna
- Konvoj-mot: vakten prövar ett mål igen 90 s efter ett neutralt i banan (`COUNTER_SKIP_S`); vaktjournalen påstår
  inte att salvan är skjuten, vakthavande säger det vid överlämnandet (`off.salvo_away`, `off.no_salvo`).
- B-36 och helikoptrarna följer fröet (kuba, jagad, krig); förut samma läge och tider i alla spel.
- Kuba: tredje sambandstillfället 07.30, inte 08.00 då patrullen slutar. Övningen kort: klockan 11.06 och
  vaktjournalens tid ur den.

Gränssnittet
- Med loggboken nere på översikten hamnade rapporter, order och slutrapporten i lagret och försvann; nu alltid i
  huvudloggen (`SubApp.main_log`). Lagrets spegel nollställs när lagret tas bort.
- PageUp/PageDown och Tab sväljs inte i menyns skärmar. Sjökortets hjälprad: "Tab vidare".
- Hyttens almanacka byter dag efter midnatt (`StatusSnapshot.days`). Djupprofilens tidsskala räknar med profilens
  kolumner. Profilen och djupmätarna varnar mot det skadade provdjupet (`test_depth`, `crush_depth`). Periskopremsans
  klamrar visar bildens förstoring.
- Ljudet: replikertråden avslutas per uppdrag (`MixPlayer.close`), "tal av" tystar resten av repliken, en syntestråd
  per `MacSynth` och dess tempkatalog städas.

Kalibreringen (`kontroll.py`, baslinjen sparad): jagad ja-boten escaped 8 ⇒ 6, lost 0 ⇒ 2 (frö 2 och 3; första
skillnaden är den aktiva sonobojen, som nu pejlar rätt); krig ja-boten patrol_done 5 ⇒ 6 (B-36 och helikoptrarna ur
fröet). Övriga inom marginalen.

## 2026-11-26 – Provspel: förbättringarna

- Dimma: periskopet minns sikten vid senaste titten (`PeriscopeWatch.seen_visibility`). Inom 30 min föreslår
  vakthavande inga konvojtittar eller periskopdjup för dem när konvojen enligt plottet ligger längre bort än
  sikten (konvoj-kort frö 11: sikt 0,7 sjömil, konvojen 4 sjömil bort, två förslag och radarn "mycket stark").
- Grundet: när en bank tvingar oss grundare än 30 m och navigatören inte styr föreslår han närmaste gir dit kortet
  låter oss stanna djupare (`nav.suggest.shoal_turn`), i stället för periskopdjup (clyde-in frö 11). Bandets
  kursförslag prövas mot samma sak (`keeps_depth`).
- En stations fråga om kaptenens egen order står som FRÅGA i huvudraden ("ja upprepar") och "Fråga: ja = … igen"
  i orderraden, inte som FÖRSLAG (`StatusSnapshot.question`).
- Tråden: medan en 53-62T går på tråd säger torpedrummet nej till förslag om gir över 90° från skjutkursen,
  fart över 12 knop och anfall (`WireMixin._wire_vetoes`); inte när de har oss eller en torped kommer.
- "anfall S-7" utan någon S-7: "Kapten, vi har ingen S-7 i plottet." (förut "ingen lösning på S-7").
- Radarvarnaren säger "De kan se våra master!" bara med masterna uppe eller tornet över ytan, annars
  "Sticker vi upp masterna ser de dem."

## 2026-11-26 – Provspel: sex buggar ur loggarna

Provspel med alla botar (skytt i tre lägen, provspel, kaos) gav inga larm eller undantag; felen syntes när
loggarna lästes som kapten.
- Navigatören föreslog vägen ut ur området mitt i torpedlarmet (duell-kort frö 11, "håll farten" en minut
  innan). Nu inget `nav.suggest.exit` medan `Knowledge.torpedo_alarm` gäller (`navigation/exit_route.py`).
  Kalibreringen: duell-kort ja-boten patrol_end 4 ⇒ 6 av 8 (frö 2 tog sig ut med kurs 180 mitt i larmet och
  håller nu undanmanövern; förlorade 3 ⇒ 2, utom området 1 ⇒ 0). Baslinjen sparad.
- Bandet i Clyde: sonar sa "för svag för bandet … vi hinner inte ikapp" och 18 s senare "Halva inspelningen"
  (clyde-in frö 11). Ett enda svagt prov (var 5:e s) räckte. Medan bandet gått de senaste 60 s (`WEAK_AFTER_S`)
  säger förslaget att gå närmare nu "ligger på gränsen för bandet, ljudet svajar", och "hinner inte ikapp" sägs
  inte (`stations/recording.py`, `marginal`). Prövat först: inget förslag alls då; clyde-in med ja-boten gav
  inspelat 12 ⇒ 8 av 16 (förslaget att gå närmare när ljudet svajar är det som får bandet klart), nu 11.
- "Kapten, sonaren är hela." Reparationsrepliken böjer adjektivet efter komponenten: sonaren är hel,
  periskopet är helt, rodren är hela (`damage_control.py`, `_agree`).
- Huvudraden i ytläge sa PERISKOPDJUP och ett rött KAVITERAR (övningen, 10 knop i fjorden), och
  navigatörens panel varnade "kaviterar". Nu YTLÄGE, och ingen kavitationsvarning på ytan (`StatusSnapshot.surfaced`;
  ljudet i världen är som förut, maskin föreslog redan inget).
- Krig-kort frö 11: ett andra `eld S-2` medan den trådstyrda gick mot S-2 gav frågan om långt skott och
  "anfall S-2"; anfallet girade oss över 90° och tråden gick av. Torpedrummet föreslår inget anfall mot ett mål
  som vår torped redan går mot. Navigatören sa "I 24 knop är vi i skjutläge om 87 minuter" och fyra sekunder
  senare "S-2 har redan passerat oss": bakom målet vid ordern räcker nu en gång (`steering.py`).
- Krig-kort frö 11: i skjutläget, konvojen tvärs om 7 minuter, föreslog radion djup 40 och boten gick upp.
  Radion väntar nu på djupet medan navigatören anfaller och 5 min efter att målet skulle vara tvärs
  (`NavigationStation.attack_pending`, `ATTACK_SHOT_S`): `radio.wait_attack`, inga påminnelser eller
  sändförslag, `radio.closing` säger "vi anfaller", och `radio.clear` "Anfallet är över".

## 2026-11-26 – Bandet skär av målet; plottet låter det vara; grundet "här" eller "framåt"

- Clyde-in (ja-boten): sonar föreslog "kurs mot den, fart 5" var femte minut efter en Polarisbåt i 10 knop, som
  drog ifrån, och plottet föreslog samtidigt nya ben bort från den. Nu föreslår sonar kurs med förhåll ur plottets
  lösning i lägsta fart som minskar avståndet (5 kn, sedan strax under kavitationsfarten), kurs mot dess väg när den
  kommer mot oss men korsar för fort, och säger när den går ifrån oss fortare än vi tyst kan gå
  (`sonar.record.outrun`, inget förslag). Plottet föreslår inga ben på målet medan bandet inte är klart.
  Clyde-in frö 202 med ja-boten: bandet klart (förut slut på tiden). `stations/recording.py`, `stations/plot.py`.
- Navigatörens grund framåt prövas mitt i en gir också längs den beordrade kursen, och djupkvitteringen säger
  "här" eller "0,8 sjömil framåt" (förut "här" också för grundet framåt; sundet-in frö 22 sa navigatören "botten
  cirka 20 meter här" och vakthavande föreslog djup 50 en halv minut senare).
- Kalibreringen (`kontroll.py`, alla scenarier, 2026-11-26): duell-kort ja-boten förlorade 5 ⇒ 3 (torpedlarmet),
  clyde-in bandet klart 9 ⇒ 12 av 16, clyde klart 4 ⇒ 5 av 16; övriga som baslinjen. Baslinjen sparad för duell-kort,
  clyde, clyde-in och krig.

## 2026-11-26 – Plottets ben inte i döda sektorn; torped tystnad tidigt går troligen kvar

- Svansen-kort frö 201 (ja-boten): plottet föreslog "kurs 203" med skuggaren i bäring 015, rakt i döda sektorn
  akterut; sonar tappade den, och nästa ljud var torpedrören. Prövat: nästa ben utanför sektorn + 15°. Tillbakatagit
  samma dag: kalibreringen gav svansen-kort skakad av 4 ⇒ 0 av 8 med ja-boten (giren bort är det som skakar av
  skuggaren; frö 201 var undantaget).
- Duell-kort frö 202 (ja-boten): torpeden tystnade tvärs 80 s efter skottet, och sonar antog att den var borta
  ("tystnar den där vi hör"). Maskin föreslog genast 13 knop, ja-boten sa ja och torpeden hann ikapp. Nu går en
  torped som tystnar före 75 % av gångtiden troligen kvar (`RUNNING_FRACTION`, `sim/stations/incoming.py`): larmet
  står, och sonar säger "håll farten". Maskins sprintförslag säger "på aktiv sonar" bara när det var pingar
  (`Knowledge.pinged_t`). `tests/test_enemy_torpedo.py`.
- Kalibreringen: se ovan (bandet skär av målet).

## 2026-11-26 – Vrakförslaget går inte genom grundet

- Provspel (ja-boten, sundet-in frö 22): navigatören föreslog "kurs mot vrak 1" och en halv minut senare en gir bort
  från grundet framför oss (`nav.suggest.land`), två gånger. Förslaget prövade bara avståndet och djupet vid vraket.
  Nu måste raka vägen dit vara fri på kortet (`NavigationStation.path_clear`, `sim/stations/navigation/bottom.py`).
  `tests/test_wrecks.py::test_the_wreck_is_not_suggested_through_the_shallows`.

## 2026-11-25 – Utsikten: bryggan och periskopbilden i en vy

- Bryggvyn och periskopbilden syntes aldrig samtidigt (bryggan bara med luckan öppen). Nu är de en vy, utsikten
  (`ui/lookout.py`, `LookoutScreen`; `utsikt`, `brygga`, `periskopbild`): bryggans panorama när bryggan är bemannad
  (eller luckan på väg) och periskopet nere, annars periskopbilden. Kikarens okular på bryggan (förut periskopvyn i
  ytläge) nås med ↓ från panoramat och ↑ tillbaka. Panelerna är `BridgePane` och `PeriscopePane`; vyns tangenter
  följer det som visas. Tab: central → sjökort → sonar → ubåten → utsikten, fem vyer i stället för åtta före
  loggens och översiktens ändring.

## 2026-11-25 – Loggboken är ett lager (PageUp), översikten huvudskärm i alla fönster

- Loggboken var en egen vy i Tab-ordningen (stort fönster) eller huvudskärmen (litet). Nu fälls den ned över den
  vy som är öppen med PageUp och fälls upp med Esc eller PageDown förbi slutet (`ui/logdrawer.py`); orderraden
  behåller fokus, så kaptenen kan läsa bakåt och ge order i sjökortet eller periskopet. `logg` växlar den,
  `telegram` visar bara remsorna, slutrapporten fäller ned den i full höjd. L gick inte: orderraden tar alla
  bokstäver (`läget`, `länsa`, `ladda` …). Översikten är huvudskärm också i små fönster (loggremsan 7 rader,
  9 från 100 × 30); vyerna `LogScreen` och `OverviewScreen` är borta. Tab: central → sjökort → sonar → ubåten →
  periskopbild. Provat i 80 × 24 med `run_test` och skärmbilder; inte i en riktig terminal eller i webbläsaren.

## 2026-11-25 – Vakthavandes "djup 60" glesas ut obesvarat

- Kuba-kort frö 7 på periskopdjup med jagare och flyg: "Föreslår djup 60" sju gånger på sju minuter medan kaptenen
  teg (fartygsradarn och flygradarn turades om, larm glesades aldrig ut). `Station.suggest(..., alarm_backoff=True)`
  fördubblar nu ett obesvarat larms väntan från dess egen cooldown, högst 10 min (`ALARM_BACKOFF_MAX_S`); används
  för vakthavandes och periskopets `off.suggest.down`. Varje skäl har sin egen nyckel, så ett nytt skäl kommer fram.
  Samma spel: 2 förslag på 15 min. `tests/test_suggestions.py::test_alarm_with_backoff_thins_out_but_not_past_ten_minutes`.

## 2026-11-25 – Förklaringarna bryts mellan posterna i 80 kolumner

- Ubåten-vyn i 80 × 24: förklaringen bröts av terminalen mitt i ("····" sist på en rad, "sjökortets djup" på nästa),
  och med höjden 2 syntes raden "Sonar hörde …" och tavlans normalt/varning/fara aldrig. Nu packas posterna efter
  bredden (`profile_render.legend_items`, `pack_legend`; `#boat-legend` har höjden auto, högst 5). Djupmätaren
  säger "ingen lodning" (förut "ekolod ej lodat", som bröts) och klipper i stället för att bryta.
  `tests/test_boat.py::test_legend_breaks_between_items_and_fits_the_width`.

## 2026-11-25 – Plottet tar tillbaka "nu god" när målet manövrerat strax efter

- Kaosboten (krig-kort, clyde-in): "Lösningen på S-2 är nu god" och 1–30 s senare "S-2 har troligen ändrat kurs …
  vi börjar om". Nu släpps ett köat `plot.improved` för kontakten när manövern upptäcks, och har det redan sagts
  inom 2 min (`RECALL_IMPROVED_S`) säger `plot.maneuver` "Lösningen vi nyss gav gäller inte, vi börjar om".
  `tests/test_tma.py::test_maneuver_right_after_good_takes_the_good_back`.

## 2026-11-25 – Radion väntar på djupet för en jagare med dålig lösning eller nyss tappad

- Konvoj-kort frö 5: jagaren var säker på 4,1 nm, plottet började om efter en manöver (dålig lösning, 5,8 nm), och
  radion föreslog djup 40 för långvågen; två minuter senare hade jagaren oss. Nu räknas en jagare eller ubåt som
  nära också på en dålig lösning, med avståndet minus 1σ (högst 30 %, `POOR_NEAR_F`), och en sådan som plottet
  tappat de senaste 15 min (`LOST_RECENT_S`, `_threat_lost`) utan att den säkert var längre bort än 5 nm
  (`radio.wait_lost`). Vakthavandes påminnelse vid tystnad (`idle_proposals`) föreslår inte heller att gå upp då.
  `radio.wait` säger "kanske 5,8 sjömil, lösningen är dålig och den kan vara närmare"; `radio.clear` säger "inget
  hört av S-4 på 15 minuter" eller "plottet har inga hot nära längre" (förut "plottet har nu kontakten på 5,0
  sjömil" när inget hot fanns kvar). `kontroll.py` för kuba-kort, konvoj-kort, krig-kort: som baslinjen
  (kuba-kort ja 3 rapporterade av 8 som förut). `tests/test_report.py`; `test_starpom.py` tar frö 23 (frö 2
  väntar nu på djupet).

## 2026-11-25 – Radion säger när fönstret stänger utan rapport

- Kuba-kort frö 7: jagaren hade oss genom hela sambandstillfället, radion teg (sändningen pejlas) och spelet tog
  slut på `report_missed` utan ett ord. Nu säger radion 5 min före stängning (högst halva fönstret) att rapporten
  inte är sänd och varför (`radio.closing`, `RadioStation._closing_warning`, `CLOSING_WARN_S`): de har oss, hot
  nära, flyget, vi är för djupt, eller "sänd rapport, så går den". `tests/test_report.py`.

## 2026-11-25 – Provspel: sonar mot land för bandet, djuporder under nödblåsning

- Clyde-in (kaosboten, frö 102): sonar föreslog kurs mot Polarisbåten för bandet (`sonar.suggest.record_close`)
  rakt in mot kortets land, och navigatören föreslog genast en gir bort (`nav.suggest.land`), om och om igen.
  Inspelningen prövar nu kursen mot navigatörens `course_safe` som plottet och döda sektorn redan gör
  (`sim/stations/recording.py`). `kontroll.py` för clyde, clyde-in, arktis och arktis-kort: som baslinjen.
  `tests/test_clyde.py::test_sonar_does_not_steer_us_onto_the_chart_land_for_the_tape`.
- En djuporder under nödblåsningen fick "Jest, djup 60 meter", men blåsningen skrev över den och båten låg kvar
  i ytläge. Nu svarar navigatören `nav.depth.blowing` ("nödblåsningen pågår, … nytt djup när vi är uppe").
  `tests/test_ice.py::test_depth_order_during_an_emergency_blow_is_not_acknowledged`.

## 2026-11-25 – Nödblåsning under tjock is: båten låg fast mot isen

- Provspel (kaosboten, arktis frö 102): efter nödblåsning under is som inte går att bryta låg båten på ~13 m mot
  isen resten av spelet. Navigatören sa "Jest, djup 60" men inget hände. Nödblåsningen höll det beordrade djupet
  på 0 tills båten nått ytan, och under isen kom den aldrig dit. Nu tar blåsningen slut när båten stoppas av isen
  (`sim/ice.py`, stötgrenen): `ice.bump` säger "Nödblåsningen är slut, vi vädrar tankarna. Går ned till … meter",
  och nya djuporder lyds. Tunn is i låg fart bryts som förut.
  `tests/test_ice.py::test_emergency_blow_under_thick_ice_ends_against_the_ice_and_we_can_dive_again`.

## 2026-11-25 – Webbljudet i Safari: väcks av sig själv, kön växer när den tar slut

- I Safari försvann ljudet av och till. Safari stänger Web Audio själv (tillståndet `interrupted`, t.ex. när
  talsyntesen tar ljudet, och `suspended` när fliken göms), och sidan väckte det bara vid nästa tangent. Nu väcks
  det så fort det står still och sidan syns: vid varje tillståndsbyte, när fliken syns, efter varje replik och en
  gång i sekunden (`makeAudio` i `web/index.html`; första tangenten eller klicket krävs fortfarande).
- Safari kör Pyodide långsammare, så ett tungt tick kan tömma kön (0,25 s). `WebOut` fyller nu 0,1 s längre fram
  varje gång kön tagit slut, högst 1 s (`AHEAD_STEP_S`, `MAX_AHEAD_S`, `WebOut.ahead`, `underruns`).
- Mätning i konsolen: `k114ljud` (tillståndsbyten, glappen och deras sammanlagda tid; AudioWorklet mäter hur länge
  kön var tom) och `ljudet: …`-rader för byten och glapp ≥ 50 ms. Provat i webbläsarpanelen (Chromium): avstängt
  ljud kom tillbaka direkt utan tangent, sidan låst 600 ms gav ett glapp på 401 ms och kön 0,35 s. Inte provat i
  Safari. `tests/test_webb.py::test_kon_blir_langre_nar_den_tar_slut_men_har_ett_tak`.

## 2026-11-25 – Radio Moskva talar i webben

- Menyns sändningar är inspelade med Milena i `ui/radio/` (sex filer, ~0,8 MB, 11 025 Hz, namnet är textens
  kontrollsumma) av `web/spela_in_radio.py`. `menu_audio.speak_to_samples` tar inspelningen först, så rösten går
  genom mixern och `radio_voice` också i webbläsaren (där talsyntesen inte kan göra ljud) och i terminalen utan Milena.
- Utan tråd (webben) körde sändningen färdigt på en gång: bruset och den sänkta musiken hördes aldrig. Nu
  väntar rösten in ratten med tystnad först, och händelseslingan avslutar sändningen (`MenuSound._off_air`).
  Provat i webbläsarpanelen: ratten 2,5 s, rösten 11 s, brus och sänkt musik tills rösten tystnat.
- `tests/test_menu_audio.py`: varje sändning har en inspelning (och inga gamla ligger kvar), och sändningen utan tråd.

## 2026-11-25 – Webbljudet: en kanal per ljudutgång

- Medan ordern skrevs ut gick menyns ljud (telegrafen, fjärrskrivaren) och spelets samtidigt, och i webben
  delade de en kö i sidans AudioWorklet: blocken varvades (hackigt, dubbelt så fort) och när menyns ljud
  stängdes tömde det spelets kö. Nu öppnar varje `WebOut` en egen kanal (`audio.channel()` i
  `web/index.html`, `start.JsAudio.channel`) och Web Audio blandar dem. Provat i webbläsarpanelen: två
  kanaler med 65 block på 3 s ljudklocka var, menyns stängd vid överlämnandet.
  `tests/test_webb.py::test_menyns_och_spelets_ljud_far_var_sin_kanal`.

## 2026-11-25 – Liv i världen: regn och dimma, vrak, fiske, helikopter, B-36, ljudet ombord, kollision med fartyg

- Kollision med fartyg (`sim/collision.py`): ett fartyg som går över oss på periskopdjup slår i tornet (periskop och
  radio), skrov mot skrov efter den relativa farten; en jagare med skarpa order rammar en ubåt den ser i ytläge (eller med tornet över ytan)
  (`DestroyerAI._ram`); sonar ropar vid stående bäring och stigande styrka. `tests/test_collision.py`.
- Regn och dimma (`weather.Showers`), vrak (`seabed.Wreck`), fisket (`sim/fishing.py`), helikoptern (`sim/helo.py`),
  B-36 (`sim/foxtrot.py`): se `docs/system/hav.md` och `scenarier.md`. Tester: `test_showers.py`, `test_wrecks.py`,
  `test_fishing.py`, `test_helo.py`, `test_foxtrot.py`.
- Ljudet ombord följer skadekontrollen: läckan sprutar, kölsvinet droppar, pumparna dunkar, reparationen slår (eller
  filar tyst i tystnad), fläktarna står i tystnad (`ui/ambience.py`; statusraden `pumps`, `leak_rate`, `repairing`,
  `hushed`).
- Konvojens klassningar på en rad (`sonar.classified.many`).
- Kalibrering (`kontroll.py --spara`, ny baslinje): mot förra baslinjen (3b5637c) flyttade bara jagad ja (frö 2
  förlorad ⇒ undkom) och krig ja (fullföljd 7 ⇒ 5; frö 4 och 5 slutar i tidsgränsen, en förlust som förut).
  Kuba-kort ja (rapporten sänd 3 ⇒ 6 av 8, radions förvarning) ingår i den nya baslinjen. Med helikopterns Mk 44
  förlorade ja-boten 6 av 8 i krig; den är av.
- Buggar längs vägen: efter ett fastnat djuproder låg båten kvar där rodren drivit den (det beordrade djupet följde
  med; konvoj-mot frö 3 blev liggande på 3,6 m och rammades), nu tillbaka till kaptenens djup; fiskebåtar räknades som hot (vakthavande föreslog att vänta på mörkret för en); torpedrummet
  varnade inte för vänliga fartyg nära målet (bara övningens bevakningsfartyg ska undantas); sonars undanmanöver
  föreslog ett djup under det sänkta provdjupet (jagad frö 84); ett förslag och dess eget larm samma sekund (jagad-kort
  frö 4); `länsa` i en torr båt sa två saker; packboxarna tjatade på besättningens egna 280 m (krig frö 2).

## 2026-11-25 – Skadekontrollen: läckor, avdelningar, länspumpar, reparation och belastning

Vad det betyder i spel (`docs/system/besattning.md`, Skadekontrollen; `sim/damage.py`, `stations/damage_control.py`):
- Skadan sitter där laddningen small: akter om oss rodren och nionde avdelningen, förut sonaren och tuberna. Haverilarmet
  säger var ("Lätta skador vid nionde avdelningen: rodren. Vatteninträngning i nionde, skotten stängda").
- Läckor med sort (packbox, rörgenomföring, svetsfog, spricka) ger mer vatten ju djupare vi är och tätas av avdelningens
  folk, aldrig av sig själva; en spricka läcker kvar, och maskin föreslår då ett djup där pumparna tar det.
- Vattnet ligger i sin avdelning (genomskärningen visar det, skotten gula när de är stängda) och lutar båten; halvfull lämnas
  avdelningen. Saltvatten i batteriet ger kortslutning och brand i andra avdelningen.
- Länspumparna tar mindre på djupet, hörs och står i tystnad tills vattnet blir farligt (`länsa`, `läns stopp`).
- Maskin lagar en sak i taget i sin ordning eller kaptenens (`reparera roder`), hörbart med slag eller tyst i halva takten;
  svåra skador och saltvatten går inte att laga helt till sjöss. Systemtavlan visar läckorna, pumparna, skotten och provdjupet.
- Ett skadat skrov sänker provdjupet (och krossdjupet); besättningens gå-ned-förslag håller sig ovanför. Skrovet nöts som
  förut bara under det konstruerade provdjupet (mot det sänkta gav det en ond cirkel: jagad frö 63).
- Djuprodret kan fastna (maskin föreslår back 5), skadad framdrivning hörs.
- Fel av belastning: tryckvågor gör snabbstopp och ångläcka vanligare en tid, full fart i 20 min värmer lagren (30 min:
  de skär), kavitation gröper propellern, djupkörning nära provdjupet får packboxen att släppa. Maskin varnar och föreslår först.

Buggar hittade längs vägen: ett larm att gå ned med samma djup som förslaget som stod svaldes (jagad frö 3, sonars skäl
"så att de tappar ekot" försvann); "Vi lagar …" kom före haverilarmet om samma skada; provdjupet ropades ut tre gånger på
tio sekunder under bomberna. Tester: `tests/test_damage.py` (31), `tests/test_suggestion_sense.py`.

## 2026-11-25 – Buggjakt med botarna (frön 61–72)

- `ytläge` kraschade spelet när plottet hade ett örlogsfartyg utan lösning före ett hot med lösning inom 4 nm
  (navigatörens fråga om ytläge nära fienden jämförde avståndet med None). Kaosboten, krig-kort frö 71.
  Ett uppmätt avstånd går nu före ett okänt. `NavigationStation._threat_near`.
- Sonar: två avlägsna pingare 9° isär som pingade med 4 s mellanrum slogs ihop till en pingare med falsk
  bäringsdrift, och "Aktiv sonar … Någon söker" kom tre gånger på 46 s (konvoj frö 63, skyttebotens logg).
  Pingar tätare än 6 s (jagaren pingar högst var 6:e s) som skiljer sig mer än 8° är nu två pingare
  (`PING_MIN_GAP_S` 4 ⇒ 6).
- Översikten: "Samband nästa 05:00, om 29 min" och "Tiden ut … 45 min kvar", inte "om 0 h 29 min" (`fmt.duration`).
Tester: `tests/test_playtest_fixes.py`, `tests/test_overview.py`.

## 2026-11-25 – Förbättringar efter provspelet

- Torpedrummet varnar för en kontakt utan lösning vars bäring drar in över den målsökande torpedens kurs under
  gångtiden (operatörens bäringsdrift). Skyttebotarna (`skytt.py lyssna alla 24-31`): clyde-in frö 28 sänkte ett
  handelsfartyg 12° från banan som drog 5°/min mot den, utan varning; nu varnas det och boten avstår.
  `skytt.py ja`/`skjut` frön 24–31: inga larm. `FiringMixin._bearing_crosses`.
- Översikten: bäringsdriften i kontakttabellen (▸/◂ och °/min), nästa sambandstillfälle under UPPDRAG (radion).
- Vattenfallet: etiketterna får en ledig ruta före och efter ("S-7S-3" i en smal spalt).
- Centralen: på en hög vägg står klockan i raden med de mindre instrumenten och fartmätaren får hela rutan.
- Maskin säger varför det slamrar: den branta vinkeln, eller trimmens lutning från 2°.
- GitHub: Pages bygger och publicerar i två jobb (paketet hittades ibland inte i samma jobb); kalibreringskontrollen
  körs varje söndag och för hand (`.github/workflows/kalibrering.yml`) och är röd när något flyttat.
- `kalibrering/talniva.py`: hur mycket varje talnivå läser upp, och vad (för finjustering efter provspel med ljud).
Tester: `tests/test_firing_rules.py`, `tests/test_overview.py`, `tests/test_sonar_view.py`, `tests/test_instruments.py`,
`tests/test_pitch.py`.

## 2026-11-25 – Provspel: översikten i 100 kolumner, kontakttabellen smal, mätarnas etiketter, skott i lutning

- Huvudskärmen i ett 100 kolumner brett fönster gav översikten bara en spalt (panelen får 98 kolumner, gränsen var
  100): sjökortet, vattenfallet och profilen syntes inte. Gränsen är nu 90 (`TWO_COL_W`).
- Kontakttabellen i en smal spalt (under 60 tecken, `COMPACT_W`) kapade kvaliteten ("osäke", "dål"): nu kortas
  klassningen först och lösningen skrivs kort (`2,3nm 218/10,7`); kvaliteten och tappad (∅ i smalt läge, som i
  sonarvyn) får alltid plats, i linje.
- Mätarnas etiketter krockade i små mätare (telegrafens "SAKTA HALV" blev "SAKTHALV"): en etikett som skulle krocka
  med en tidigare ritas inte (`draw_dial`).
- Skyttebotarna (`skytt.py skjut alla 24-31`, 176 spel, inga larm från oraklet) fick 8 skott nekade för lutningen:
  skjutdjupet beordrat och skottet direkt efter. Nu väntar kaptenens skottorder tills båten är rak och skjuts då
  ("Vi skjuter när den är rak", högst 2 min, `LEVEL_WAIT_S`).
Tester: `tests/test_overview.py`, `tests/test_instruments.py`, `tests/test_pitch.py`.

## 2026-11-24 – Stampvinkeln: båten lutar när den byter djup

- Båten lutar när rodren byter djup: cirka 13° i 12 kn, ingen lutning under 2 kn (barlasten), fören 20° upp vid
  nödblåsning. Syns på centralens lutningsmätare, libellen, panelen TRIM och i statusraden.
- Navigatören väljer brant vinkel när fienden har oss eller en torped är i vattnet: djupbytet går 1,4× fortare
  (högst 2,8 m/s), ~19°, och kvittensen säger "Brant vinkel". Bara ned: uppåt slamrade det och eskorten hörde oss.
- Över 15° far lösa föremål i durken: maskin säger det, det hörs i vattnet (135 dB, jagare pejlar det), märket ≡ i
  plottet och sonarvyn. En gång per brant läge.
- Torpedrummet skjuter inte med mer än 7° lutning.
Var: `sim/ownship.py` (`pitch`, `_pitch_step`, `steep`), `NavigationStation._steep`, `hull.clatter` i
`stations/engineering.py`, `MAX_LAUNCH_PITCH`. Tester: `tests/test_pitch.py`.
Kalibrering (`kontroll.py`): krig ja hemma 4 ⇒ 7 av 8, jagad ja undkom 6 ⇒ 7, duell ja undkom lika ofta men
långsammare (median 54 ⇒ 93 min); övrigt som baslinjen. Ny baslinje sparad (`kontroll.py --spara`, 2026-11-25).

## 2026-11-24 – Översikten är huvudskärmen, centralen på hela skärmen med fler instrument

- Huvudskärmen är översikten med loggremsan (9 rader) och djupmätaren under, från 100 × 30 tecken. `Esc` och
  `översikt` går tillbaka dit. I mindre fönster fyller loggen skärmen och översikten är en vy först i Tab-ordningen.
- Centralen är en egen vy på hela skärmen (`central`, först i Tab-ordningen i stort fönster; `ui/central.py`). Inga
  besättningsfigurer: snabbtelefonens panel med en lampa och namn per station visar vem som talar.
- Fler instrument på en hög skärm: LUTNING (дифферент), TRIM (rodrens last), BATTERI och LÄNS (vatten i båten), i en
  rad under de stora (`Geometry.strip_rows`, `ui/instruments.py`).
- Borttaget: den lilla centralen bredvid loggen och `CentralView`; `CENTRAL_WORDS` (ordet `central` öppnar vyn).
Tester: `tests/test_central_render.py` (layouten), `tests/test_instruments.py`, `tests/test_views.py`, Tab-testerna.

## 2026-11-24 – Talnivå: allt läses inte upp (loggen har allt)

- `tal viktigt` (standard), `tal allt`, `tal larm`, `tal av`, och "Uppläsning" i inställningarna. Loggen har alltid
  allt. Viktigt: larm, förslag, kontakter, lösningar och svar; inte rutinen (sonarens bäringar, "hörs igen", "djupet
  nått", trimmen klar, dagsljuset).
- Kvittenserna läses bara "Есть" (Jest), utom med `tal allt`.
- Samma sak från samma station om samma kontakt läses inte igen inom 3 min speltid om inte kvaliteten ändrats.
- Tidskomprimering: från ×2 tystnar rutinen, från ×8 allt utom larm och förslag.
- Larm och förslag läses alltid (utom `tal av`), också upprepade (testat).
- Mätt med ja-boten i sex scenarier: `tal viktigt` läser upp 42 % mindre än `tal allt`, `tal larm` 66 % mindre; loggboken har allt som förut.
Var: `ui/audio.py` (`speech_rank`, `SoundBoard.wanted`, `set_level`), `ui/app.py`, `ui/settings.py`.
Tester: `tests/test_speech_level.py`.

## 2026-11-24 – Översikten: allt kaptenen vet på en skärm

- Ny vy `översikt` (eller `lägesbild`), först i Tab-ordningen. Undantag från regeln om inga nya vyer:
  den samlar de andra. Sjökortet kring oss (skalan rymmer kontakterna), vattenfallet 10 min och djupprofilen till
  vänster; kontakttabellen, uppdraget, periskopet, bäringsrepeatern och systemtavlans paneler till höger.
- Kontakttabellen: plottets kontakter, hot först, med klassning, bäring och, där sjökortet visar lösningen, avstånd,
  kurs och fart framräknade till nu och kvaliteten; tappade nedtonade i 30 min. Ny krok `Station.overview_items()`,
  `Game.overview()`, datan i `sim/overview.py` (kunskap, importtestet). Att läsa vyn ändrar inte spelet.
- UPPDRAG (vakthavande): ordern, tiden ut och kvar, fienden har oss / fiende i närheten. PERISKOP: gradringen.
Tester: `tests/test_overview.py`, `tests/test_views.py`.

## 2026-11-24 – Centralen renodlad: bara egna instrument

- Centralen visar bara den egna båten. Bäringsrepeatern på gyrot och periskopets gradring (`PERISKOP 047 · titt`)
  är borta därifrån; de flyttar till översikten (nästa steg). `render_central` läser aldrig plottets kontakter
  (`test_no_contacts_in_the_central`).
- Renderaren delad: `ui/central_render.py` är scenen (rummet, figurerna, periskopet, lamporna, rök och vatten),
  `ui/central_instruments.py` instrumenten (`rudder_angle`, `plane_angle`, `Needles`, julgranen `openings`,
  `draw_instruments`). `CONTACT_STYLE` bor i `ui/styles.py`.
- Två storlekar i stället för tre: lådmätarna i den lilla bilden är borta (huvudraden visar djup, kurs och fart);
  väggarna har rör med ventilrattar. Mellanstorleken (lådmätare skalade upp till 100 × 22) användes aldrig i spelet.

## 2026-11-24 – Enklare ordergivning: j/n, ja på frågor, babord/styrbord, "Menade ni …?"

- `j` och `n` räcker för ja och nej (`SUGGESTION_COMMANDS`).
- Frågar en station om kaptenens egen order ("Svara ja om vi ska skjuta": fredstid, neutrala i banan, för nära, lång
  gångtid, nödblåsning utan vatten, dykning i fjorden, ytläge med fiende nära) verkställer `ja` den, som att upprepa
  ordern; `nej` släpper den. Stationen anropar `Game.asked()`; `Game.active_question` (60 s, `QUESTION_S`) gäller om
  frågan är nyare än ett väntande förslag och syns i orderraden. Kärnladdningen kräver fortfarande upprepad order.
- `styrbord 30`, `babord 30` (`sb`, `bb`, `gira babord 30`): gir från beordrad kurs; navigatören räknar kursen
  (`TurnBy`, ny krok `Station.resolve` före `intercept`).
- En felstavad order ger "Kapten? Menade ni \"periskopdjup\"?" som förslag, så att `ja` verkställer det
  (`CommandRegistry.guess`: ett ord bytt mot närmaste i ordförrådet med `difflib`, eller två ihopskrivna). Aldrig
  vapen eller avbryt uppdraget (`Order.WEAPON` på eld, salva, kärnvapenrådet).
Tester: `tests/test_order_shortcuts.py`.

## 2026-11-24 – Torpedrummet varnar för fiskebåtar och för handelsfartyg sonar tappat nyss

Oraklet (skjut/lyssna, frön 24–31): i clyde-in frö 29 tog en målsökande SET-53 fiskebåten S-1 utan varning.
Torpedrummet varnade bara för kontakter klassade som handelsfartyg som sonar hörde just då; S-1 var klassad som
fiskebåt och tappad 10 min före skottet, 35° från banan. Nu räknas fiskebåtar som neutrala i varningen
(`FiringMixin._neutral`), och ett neutralt fartyg tappat de senaste 15 min (`LOST_LANE_S`) med sista bäringen inom
45° från banan (`LOST_CONE_DEG`) ger varningen med "tappad för N min sedan". Clyde-in frö 28 (ett handelsfartyg som
sonar aldrig hört, träffat efter 9 min gång) är kvar i oraklet: det fanns inget att varna för. Ja-boten: inga larm
på 176 spel.

## 2026-11-24 – Webbversionen publiceras vid push till main

`.github/workflows/pages.yml` körs nu också vid push till main när `sim/`, `ui/`, `web/` eller `ikon/` ändrats (det som
hamnar i webbversionen); bara dokumentation publicerar inget. För hand som förut (`workflow_dispatch`).

## 2026-11-24 – Vaken: stilla under en bit nyis går vi till öppningen som duger

Maskin föreslog "öppning 10, 190 m" och ordern `vak` stoppade under en ny bit nyis på 20 m som isen drivit in över
oss (arktis frö 16): för smal, och förslaget och ordern talade om olika öppningar. Nu går navigatören, när vi nästan
står stilla under nyis kortare än båten, till den bästa loggade öppningen (`_go_to_opening`): den som maskin och
radion nämner. Ordern är densamma. Arktis och duell som baslinjen.

## 2026-11-24 – Vaken: en kort råk med nyis är inte värd att backa till

Oraklet efter vakändringen (arktis frö 16): navigatören mätte upp en råk med nyis på 50 m och backade dit, fast nyis
kortare än båten varken går att bryta igenom eller ta masterna genom; tjock is, och sedan ändå öppning 7 strax
akterut. Nu säger navigatören att den är för kort och går till den öppning han annars skulle välja
(`nav.vak.too_short`, `_measure_opening`), eller söker vidare i 3 kn. Arktis ja-boten (8 frön): stationen nådd
6 ⇒ 7; duell som förut.

## 2026-11-24 – Öppningen som isen drev in över stryks

Oraklet (ja-boten, frön 16–23, 176 spel) gav ett larm: arktis frö 21, "vak" 4 gånger på 15 min medan isen drev in
över oss på periskopdjup. Navigatören räknade öppningen vi låg stilla under som "nyss passerad" och gick tillbaka
dit: tjock is. Nu stryks en öppning som stänger medan vi ligger stilla med tjock is ovanför (`OpeningNotFound` i
`_sound_ice`), så att varken navigatören eller maskin föreslår den igen. Övningen frö 19 tjatar inte längre om
"kurs mot övningsområdet".

## 2026-11-24 – Lätta från botten också utan reaktorn

Bombade på botten föreslår maskin att lätta (`eng.suggest.lift`), men bara med reaktorn i drift: krig frö 4 lade sig
på 152 m, tryckvågen snabbstoppade reaktorn, och vi låg kvar i 20 min tills de sänkte oss. Nu föreslår maskin att
lätta på elmotorn, så fort det går utan kavitation (`EngineeringStation._sprint(lift=True)`); utan botten ingen
sprint på batteriet som förut. Frö 4 lättar nu men förloras ändå (två jagare i kontakt, 3 kn). Kontrollen visade
också långa krig med ja-boten 7 ⇒ 4 fullföljda av 8: frön som byter utfall åt båda håll, som krig-kort.

## 2026-11-24 – Vaken: mät upp råken och lägg dig i mitten

"Stoppa här" (`vak`) under en råk i fart stoppade på stället: i 5 kn glider vi ~130 m, förbi råken, och
navigatören gick ut 250 m och vände ("Vi gled förbi öppningen", arktis frö 21: fyra försök på 16 min). Nu saktar
navigatören till 1,5 kn rakt över råken ("mäter upp den"), och när isekolodet ser tjock is igen går han back 2 kn
till mitten och stoppar där (`navigation/ice.py`, `_measure_opening`, `_back_to_centre`). Omkastningen görs under
2 kn, så den inte hörs; i beskedet säger navigatören att back i maskin stoppar fortare men hörs, och slår kaptenen
back under mätningen behåller navigatören vaken och stoppar oss i mitten (eller där vi står, om råken fortsätter
förut). Backen som broms direkt (provad förut) ställde oss i kanten där råken började.

Frö 21: ytläge genom nyis på första försöket tre gånger, och vid Nord-7 utan glid. Arktis ja-boten (8 frön):
stationen nådd 5 ⇒ 6, arktis-kort 2 ⇒ 3; passiva oförändrade. Tester: `tests/test_icemap.py` (råk på 90 och
190 m tvärs kursen i 5 kn, kaptenens back före och efter att slutet syns).

## 2026-11-24 – Krig-kort: färre fullföljda patruller var slump

Ja-boten på 32 frön gav 10 `patrol_done` på 3c9ce48 och 5–6 efter provspelets andra omgång. Frö för frö bytte
12 av 32 frön utfall, åt båda hållen, och flödena skiljer sig redan efter några minuter med en rapport 1–2 s
senare (frö 0 och 8, `skillnad.py`); de fullföljda patrullerna slutar 127–172 min av 175, nära gränsen. På 64 nya
frön (32–95): 3c9ce48 12, nuvarande 14. Över 96 frön 22 mot 20: ingen verklig skillnad, ingen ändring.

## 2026-11-24 – Provspelet, omgång två: förslag som slutat gälla, pingarna, skjutdjupet

Oraklets botar (ja, skjut, lyssna) på frön 16–23 i alla scenarier, och rapporttätheten i loggarna.

**Förslag som slutat gälla** (`Game._drop_vetoed`): ett obesvarat förslag som en station nu säger nej till dras
tillbaka med systemraden "Förslaget gäller inte längre". Maskin säger nej till `turbin` när reaktorn inte är i
drift: jagad frö 61 och krig frö 21 föreslog att lätta med turbinen, reaktorn snabbstoppade, och ja gav "turbinen
kan inte köras".

**Två pingare en sekund isär** (`SonarRoom._on_sound`, `PING_MIN_GAP_S` 4 s, `PING_DOUBLE_DB` 2 dB): krig-kort
frö 17 hade två jagare 5° och 4 dB isär som pingade med en sekunds mellanrum. De blev en pingare i "snabb takt"
med 2°/s drift, och varannan ping blev en ny: "Någon söker" 15 gånger och "de har kontakt med oss" 11 gånger på
10 min. Nu är två pingar så tätt samma pingare bara på samma nivå och bäring (jagarens dubbelping vid nytt datum),
och driften räknas inte ur dem.

**Skjutdjupet efter jakten** (`NavigationStation._fire_depth_watch`): krig-kort frö 12 kom till skjutläget samma
sekund som kaptenen valde sprinten till 220 m; förslaget om 90 m släpptes (kaptenen hade beslutat) och sedan sa
ingen något. Nu föreslår navigatören `djup 90` när jakten lugnat sig och målet ännu inte är tvärs. Oraklets
`skjutläge_för_djupt` larmar inte längre när de har oss (då är djupet kaptenens val).

**Bevakningsfartyget girar** (`Knowledge.resolve`, `PATROL_MANEUVER_Q`): övningens bevakningsfartyg går ben på 2,5–4,5
nm mellan slumpade punkter och räknas med processbrus q = 10 (först 30, men då blev torpedövningens lösning för sällan
god: 2 av 4 skott i ovning-kort; med 10 goda grovt fel 3,2 % ⇒ 2,6 %, säkra 0,4 % ⇒ 0,2 %, 24 frön). Ovning frö 20 kallade det säkert på 3,8 nm kurs 249 när det låg
på 1,5 nm kurs 170, rakt mot oss efter en lucka på 6,5 min. Ovning, 24 frön: goda grovt fel 3,2 % ⇒ 2,0 %, säkra
0,4 % ⇒ 0 (2 % färre säkra). En längre spärr efter luckan (luckans längd) provades och gav inget.

**Konvojen** (mellansteg, kontrollen inte klar): fartyg som går i grupp räknas som sicksackande redan innan plottet
känner konvojen (`Knowledge.grouped`: minst två andra hållna fartyg inom 25° i bäring de senaste 5 min; konvoj, 24
frön: goda grovt fel 28 % ⇒ 21 %, krig-kort 5,3 % ⇒ 5,8 %, utfallen i krig-kort lika med och utan). Sonar säger
konvojen som en enhet (`SonarRoom._say_convoy`): tappad helt och hörd igen alltid, "hör N av M fartyg" högst var
10:e min. Övningsledaren skickar oss inte vidare när vi ligger inom 0,5 nm från områdets mitt (ovning frö 19:
cirklar kring mitten i 35 min). Back i maskin under en öppning i isen provades och togs bort (se TODO).

**Mindre:**
- Maskins sprint går inte fortare än turbinen orkar med skadorna (`OwnShip.turbine_max_speed`; krig-kort frö 20:
  "fart 11", högsta 9,8).
- Navigatören föreslår ingen bottenfix på väg ned mot botten eller under 2 kn (kuba frö 16: nekad direkt).
- Övningsledaren föreslår inte `kurs mot övningsområdet` när vi redan styr dit (ovning frö 19: fyra gånger på 15 min).
- Vakthavande föreslår ingen titt på konvojen 15 min efter att flygradarn var nära (`AIR_HOLD_S`; krig-kort frö 18:
  upp, flyget, ned och upp igen fyra gånger på 19 min).
- Samma anmärkningar vid inspektionen inom 15 min: "inget nytt sedan förra inspektionen" (jagad frö 3: samma långa
  rad sex gånger på 20 min).

## 2026-11-24 – Utredningarna och provspelet: pingarna, plottets lucka och spann, botten, isen

**Pingarna** (`SonarRoom._on_sound`): två jagare i nästan samma bäring slogs ihop till en pingare, och en
pingares bäringsdrift räknades fram hur länge som helst. Jagad-kort frö 51: S-2:s gamla drift över 6 min
flyttade den 38°, och när den passerade över oss blev den "Någon söker" igen. Jagad frö 51: en nära passages
−1,7°/s över 91 s gav 55° fel, ny pingare 2 s efter "har tappat S-2". Nu räknas driften fram högst 30 s
(`PING_RATE_HORIZON_S`); efter ett längre uppehåll börjar pingarens bäring om, och två pingare i grinden skiljs
på styrkan (`PING_LEVEL_DEG_PER_DB`). Provspel 2 h, frön 1–8: "Någon söker" jagad 22 ⇒ 17, jagad-kort 20 ⇒ 17,
konvoj-kort 2 ⇒ 0 (det som är kvar är mest de första pingarna); "pingtakten ökat" utan beteckning 11 ⇒ 6, 9 ⇒ 6,
3 ⇒ 1.

**Luckan i plottet** (`knowledge.GAP_S` 600 ⇒ 180 s): övningens bevakningsfartyg girade 150° under 6 min utan
bäringar och kallades säkert 3 s efter att sonar hörde det igen (ovning frö 7, 5,0 nm kurs 003, sant 3,5 nm kurs
157). Nu är en lösning över en lucka > 3 min ett steg lägre i 5 min efter luckan. Mot sanningen (ja-boten,
ovning/kuba/konvoj-kort/sundet/krig-kort, 8 frön): goda grovt fel 5,2 % ⇒ 3,2 %, > 3σ 6,2 % ⇒ 4,6 %; säkra
lika många, grovt fel 0,4 %. Oraklet, ovning 16 frön: inga larm (förut 1 av 12). `tma_kvalitet.py` tar `GAP_S`
från miljön.

**Botten igen efter bomberna** (`navigation/bottom.py`, `SETTLE_AFTER_BOMBED_S` 30 min): jagad frö 61 la sig på
botten, blev bombad där, lättade, och 9 min senare föreslog navigatören botten igen med samma jagare ovanför
(sänkta där). Har skarpa laddningar fallit nära medan vi låg på botten föreslås botten inte igen under jakten på
30 min. Jagad, ja-boten, 32 frön: räddade 21 ⇒ 23, förlorade 11 ⇒ 9.

**Tappade och åter hörda på en rad** (`SonarRoom`, `LOST_BATCH_S` 5 ⇒ 20 s glidande, högst `LOST_BATCH_MAX_S`
60 s): en konvoj vid hörgränsen gav fyra "har tappat" på 50 s. Nu samlas de tills ingen ny kommit på 20 s, och en
kontakt som hörs igen (eller tappas igen) innan raden sagts nämns inte. Provspel frö 61–62: krig-kort 111 ⇒ 75
rader, konvoj-kort 51 ⇒ 33, övriga oförändrade.

**Säker kräver tid** (`knowledge.SURE_MIN_SPAN_S` 20 min): oraklet hittade konvojens fartyg säkra på 0,7–1,2 nm efter
6–10 min bäringar när de låg på 2,8–3,7 nm, kursen 100–180° fel (konvoj frö 1, 4, 5). Mätt mot sanningen per spann:
säkra på 8–20 min grovt fel ~10 %, på över 20 min 0 %. Nu är en lösning säker först när bäringarna spänner 20 min,
om inget avstånd mätts i fönstret (periskop, radar, aktiv sonar). Ja-boten, konvoj/konvoj-kort/krig-kort/kuba/ovning/
sundet/duell-kort, 8 frön: säkra grovt fel 2,9 % ⇒ 0,4 %, > 3σ 3,6 % ⇒ 0,4 % (konvoj 15 % ⇒ 0, krig-kort 8,8 % ⇒ 0),
16 % färre säkra; goda 6,3 % ⇒ 6,6 %.

**Under isen, förslag som krockade** (arktis-kort frö 3): navigatören föreslog öppning 6 och 6 s senare "sök vidare";
maskin föreslog "gå till öppning 4" sekunden efter navigatörens ytläge genom nyisen. Nu föreslår ingen av dem något
annat medan ett förslag står obesvarat (`engineering._smoke_advice`, `navigation/ice._ice_advice`).

**Webbversionen:** ljudet är på från början, som i terminalen (hörs efter första tangenten eller klicket).

## 2026-11-23 (kväll) – Provspel i alla scenarier: torpeden i döda sektorn och det som hittades på vägen

Provspelat med orakelbotarna (`skytt.py`, alla lägen, frön 8–15), provspelskaptenen (`provspel.py`, alla 22
scenarier) och kaosboten (44 spel, inga undantag). Varje fynd har ett test.

**Torpeden i döda sektorn** (den allvarliga): springer vi ifrån en fientlig torped hamnar den rakt akterut och
sonar tappar den. Förut släppte torpedlarmet efter 5 min och maskin föreslog lägre fart (kavitation), sonar 4 kn
och en lyssningsgir, med torpeden kvar bakom oss (Svansen-kort frö 31: förslaget kom med torpeden 0,2 nm bakom,
ja ⇒ sänkta). Nu säger sonar att den ligger i döda sektorn och troligen går kvar, och larmet gäller 12 min från
första bäringen (`incoming.py` `TORPEDO_RUN_S`, `Knowledge.torpedo_astern_until`). Duell-kort, ja-boten, 16 frön:
förlorade 13 ⇒ 6; Svansen-kort 3 ⇒ 2; jagad oförändrad.

**Plottet:** en ubåt i undervattensläge (`submerged_submarine`) och konvojens eskort räknas som sicksackande
(q = 30). Duell-kort: goda lösningar på ubåten grovt fel 69 % ⇒ 50 %, kurs > 90° fel 56 % ⇒ 17 %; konvojerna:
säkra men grovt fel lösningar på jagarna 7 ⇒ 3. Ett avstånd med större σ än avståndet sägs inte i siffror ("kan
vi inte säga ännu", förut "cirka 24,6, någonstans mellan 0,2 och 53,2").

**Förslag som krockade:**
- Samma order från samma station med ett annat skäl (vakthavande: flygradar, 11 s senare radar, båda djup 60).
- Masterna föreslogs sekunder efter att kaptenen beordrat oss ned (sonars djup 120, vakthavandes periskopdjup);
  nu inte de första 2 min (`DOWN_ORDER_HOLD_S`).
- "Gå ned" släpps när ett obesvarat förslag redan tar oss djupare (maskins sprint till 220 m skrevs över av
  "djup 60").
- Smygmotor föreslogs samma sekund som jakten började (maskin uppdateras före sonar) och kom efter "de har oss";
  nu veto när vi är jagade. Sonars fart 4 ges inte på begäran under jakt, och vakthavande kallar då inte läget lugnt.
- Maskins sprint upprepades var 10:e min när vi redan sprang (8 gånger på 90 min); kavitationsrådet räknar farten
  på djupet vi är på väg till.
- Sonar föreslog "djup 120 under skiktet" i ytläge med bryggan bemannad.
- Navigatörens "fart 3, djup 90" i skjutläget säger risken när de har oss.

**Under isen:** vak går tillbaka till en öppning vi lämnat de senaste 90 s ("stoppa här" kom under en 30 m råk,
ordern när vi glidit förbi: "ingen öppning loggad") och tar en som dög för en minut sedan; maskin säger inte "ingen
öppning" strax efter att ha föreslagit en; en öppning där ytläget misslyckades stryks; omläggningen går mot mitten
och hoppas över när vi redan står där (förut "lägger oss mitt i den" två gånger på en sekund). Arktis frö 8 ventilerar
nu i stället för att röken blir livsfarlig.

**Rapporterna:** ett svep med fyra eller fler kontakter (periskop, brygga, radar, aktiv sonar) blir en talad rad och
en tabell (`stations/sweep.py`); flera "hörs igen" samlas; en salva säger sina tuber på en rad; antal med ord och
rätt form ("ett civilt fartyg", "en jagare som eskort", "en minut").

**Annat:** okända pingare följs med sin egen bäringsdrift (sundet frö 51: ett nära fartyg gav fem "Någon söker" och
fem stridslarm på två minuter); en gir ut och tillbaka räknas inte som rak gång; lyssningsgiren väntar dubbelt så
länge efter varje tom lyssning (10, 20, 40 min; Clyde: var 15:e min hela natten) och kommer inte när vi håller
"kurs mot …" (övningen: ping-pong med vakthavande var tionde minut); anfallet styr på lösningen 5 min efter tappad
kontakt och säger varför det slutar; plottet föreslår inget nytt ben medan navigatören styr (krig-kort: plottets ben
avbröt anfallet, som föreslogs tre gånger); navigatören föreslår inte vägen ut medan vi går till en öppning (duell:
vaken avbröts och sambandstillfället missades); trimmaren föreslår aldrig mer fart än maskinen har ("fart 6" på
smygmotorn); en torped med stilla bäring vars nivå inte stiger "kommer inte närmare" (kretsar kring skenmålet),
utan larm och ny undanmanöver (duell-kort: åtta minuter av "den kommer mot oss!"); fartyg under 3 kn blir ingen
konvoj; "sök vidare" levereras inte medan vak pågår, och med rök i båten är en smal öppning vid stationen för
masterna (periskopdjup och ventilera före ytläget).

**Kalibreringen** (ny baslinje, `kontroll.py --spara`, commit cc8eb9e; ja-boten): arktis stationen nådd 3 ⇒ 6 av 8
(förlorade 2, båda röken efter branden), duell-kort förlorad 6 ⇒ 4, konvoj-kort konvojen missad 4 ⇒ 1 av 16, duell
ute 6 ⇒ 4 (resten kvar vid tidsgränsen, ingen förlorad), arktis-kort stationen 3 ⇒ 2; övrigt som förut.
Slowtesterna: 1161 gröna.

## 2026-11-23 – Döda sektorn akterut i alla scenarier, buggjaktens verktyg och det de hittade

**Döda sektorn överallt** (`OwnShip.baffle_deg` = `BAFFLE_DEG` 30°, förut bara Svansen): rakt akterut hör sonar
12 dB + 1,5 dB/kn över 4 kn sämre. Det som behövdes för att det skulle fungera i alla scenarier:
- Sonars lyssningsgir (`sim/stations/baffles.py`) föreslås inte när navigatören styr (anfall, följa, farleden,
  vaken), medan ett hot hålls i plottet (Kuba: 4 kn med jagaren pingande på 2 nm) eller mot kortets land (båda
  sidorna prövas med `course_safe`).
- Ny: en kontakt vi tappat nyss som ligger akterut ger en gir som lägger den tvärs (`sonar.suggest.astern_lost`),
  en gång per tappning, bara för fartyg vi vill höra (övningsfartyget, stora fartyg, Polarisbåten i ytläge; inte
  jagare, ubåtar under ytan eller handel: i Svansen gav giren tillbaka lösningen och ubåten sköt). Utan den låg
  övningens bevakningsfartyg akterut hela lyssningsövningen (ovning-kort klar 8 ⇒ 3).
- Bandspelaren: Polarisbåten akterut utan färsk bäring ⇒ sonar föreslår kursen mot sista bäringen.
- **Gammal bugg:** lyssningsgirens plan glömdes 5 s efter förslaget (tiden räknades från när vi började gå rakt,
  inte från förslaget), så "tomt akterut, tillbaka till kursen" kom aldrig och farten blev 4 kn. Nu räknas tiden
  från förslaget; väljer kaptenen en annan kurs föreslår sonar den gamla farten (`sonar.baffles.speed`); kontakter
  sonar redan kände, handel och övningsfartyget räknas inte som "hört något akterut".

**Buggar som hittades på vägen** (med oraklet och `skillnad.py`):
- Navigatören såg kortet framåt med bestickets osäkerhet åt sidorna men inte framåt: ja-boten gick på grund mot en
  brant strand i Clyde 0,25 nm från besticket. Nu `chart_ahead` med σ framåt.
- Pingpong: navigatören föreslog fix på periskopdjup, vakthavande "radarn mycket stark, djup 50", om och om igen.
  Vakthavande säger nu nej till periskopdjup under en mycket stark radar (`_radar_sees_masts`), navigatören tar
  bottenfixen i stället, och hans två fixförslag har en spärr. Vakthavande föreslår inte samma djup två gånger
  samma sekund (flyg- och fartygsradar).
- Övningen: navigatören föreslog farleden och vakthavande "kurs mot övningsområdet" om vartannat; nu inget
  farledsförslag på sista benet när farleden leder till ett känt mål, och inget områdesförslag när vi styr dit.
- Arktis: "stoppa här" vid stationen i en råk navigatören just sagt var för smal, om och om igen; och vaken till nyis
  kortare än båten (går inte att bryta igenom). Båda borta (`_narrow_at_station`, `IceMap.best`).
- Testet att ja-boten når drivstationen i minst 5 av 8 frön föll på brus: på 16 frön når båda versionerna
  stationen i 11 (gränsen nu 3 av 8).

**Kalibreringen** (ny baslinje, med utfall per frö och 16 frön i Clyde, Clyde-in, konvoj, konvoj-kort och krig-kort):
ja-boten i clyde-in inspelad 3 av 8 ⇒ 11 av 16, krig hemma 5 ⇒ 8 och förlorad 2 ⇒ 0, arktis stationen median 270 ⇒
179 min, jagad förlorad median 49 ⇒ 64 min; övrigt som förut. Clyde 3–4 av 16 klara med och utan sektorn (brus).
Oraklet (ja-boten, alla scenarier, 8 frön): tjat 25 ⇒ 7, skjutläge för djupt 13 ⇒ 0 (larmet räknar nu förslaget),
låg fart kvar 4 ⇒ 0; kvar säker men fel på övningens bevakningsfartyg (TODO).

**Verktygen** (`kalibrering/README.md`, Buggjakt): `skillnad.py` (första rapport som skiljer mellan arbetskopian och
en commit, `spela.py`), `kontroll.py` med utfall per frö, baslinjens commit och 16 frön där slumpen avgör
(`FLER_FRÖN`), `orakel.py` (larm mot sanningen) och `skytt.py` (ja, skjut, lyssna, JSON-loggar) med `sok.py`.

## 2026-11-23 – Minören föreslår den trådstyrda 53-62T

De två 53-62T låg i reserven i alla scenarier utom Övningen men laddades aldrig av sig själv: minörens förslag
tog bara SET-53 och 53-61. Nu föreslår han en 53-62T när ingen tub har eller laddar en ("den trådstyrda: sju
sjömil, och vi styr den mot plottets lösning tills målsökaren tar över"), annars som förut; salvan får 53-61
(`TorpedoRoom._reload_offer`). Lyssnande skyttebot, 11 krigs- och krisscenarier × 8 frön: 5 skott med 53-62T,
ytmål sänkta 9 av 15 skott (förut 5 av 13).

## 2026-11-23 – Långt skott: torpedrummet föreslår anfall, navigatören skjutdjup

Skyttebotens andra körning: 38 skott mot jagare, transporter och tankfartyg på säkra lösningar, inget sänkt;
median 5 nm och 4–10 min gångtid, målet girade under gången i 30 av 34 missar. Nu frågar torpedrummet en gång
före ett skott med en rak torped och gångtid över 5 min ("På den tiden hinner den gira eller ändra fart …
Upprepa ordern om vi ska skjuta ändå", `torp.long_shot`) och föreslår `anfall S-x` (`torp.suggest.close`) när
navigatören hinner till skjutläget och de inte har oss, och inte när vi redan anfaller målet eller dess konvoj
(`FiringMixin._long_shot`, `_can_close`). Målsökarna frågas inte (de söker efter giren). Framme i skjutläget
djupare än 100 m föreslår navigatören också skjutdjup (`fart 3, djup 90`, `ATTACK_DEPTH_MARGIN_M`): förut sa han
"vi är i skjutläge" på 220 m och föreslog bara fart 3. En bot som lyssnar (avstår vid frågan, säger ja till
anfallet, skjuter på god lösning i skjutläget), konvoj/krig/kuba/duell × 8 frön: 13 skott, 5 sänkta (förut 0 av 38).

## 2026-11-23 – Utredningarna efter skyttebotens körning, och beslutet i hytten

- **Säkra lösningar som inte satt sig.** Plottet kallade en lösning säker strax efter att den hoppat (kuba-kort 5:
  god 6,2 nm ⇒ säker 4,4 nm på 90 s, sanningen 6,3 nm och kursen 148° fel) och strax efter en lång lucka i
  bäringarna (krig 2). Mätning (ja-boten, 7 scenarier × 8 frön): efter ett hopp > 1σ var säkra grovt fel i 13 %
  (annars 1,2 %), goda i 33 % (6 %). Nu ett steg lägre i 2 min efter ett hopp och i 5 min efter en lucka > 10 min
  (`Knowledge._settled`, kunskap; `tma.solve` orörd). `tma_kvalitet.py` övning/kuba/konvoj-kort/sundet/krig-kort:
  frön 1–8 säker grova 1,1 % ⇒ 0,5 %, god 5,8 % ⇒ 2,8 %; frön 9–16 säker 2,4 % ⇒ 0,2 %, god 6,5 % ⇒ 4,7 %;
  ~10 % färre säkra, osäker 20 % som förut.
- **Målsökaren tar en neutral bortom målet.** Varningen gäller nu också kända handelsfartyg inom 1 nm från den
  målsökandes bana hela vägen ut (`SEEKER_LANE_NM`, `_lane_ships`); i konvoj-kort 1 varnar torpedrummet nu för S-2.
- **Varningen för en annan neutral räknades som bekräftelse av målet** utan att säga vad målet är: nu säger den
  det ("Och S-7 själv är inte säkert klassad som örlogsfartyg, bara …").
- **Lång gångtid.** Bara 7 av 65 skott med ≥ 4 min gångtid fick en varning (den krävde känd girrytm); nu varnar
  torpedrummet för gångtid över 5 min mot alla mål (`LONG_RUN_S`).
- **Småsaker:** ett köat "skjutlösning på S-x" från före skottet släpps när vi skjuter (`ReportQueue.drop`);
  kontakter som tappas inom 5 s sägs på en rad (`sonar.lost.many`). Navigatörens upprepade kvittens av ett djup
  som redan gäller får vara: en upprepad order upprepas tillbaka.
- **Hytten.** Förslaget starpom ringer om syntes bara som en rad längst ned, och skälen inte alls (hytten visar
  bara starpoms rader, och han sa bara "Radio föreslår sänd rapport. Det beslutet är ert."). Nu: en lapp
  nederst i bilden medan det ringer ("Enter svarar"), och sedan kortet ERT BESLUT mitt i bilden med vem som
  föreslår vad, stationens egna ord och "Skriv ja … nej …, sedan Enter"; starpom läser upp stationens ord i
  telefonen (`ui/cabin_render._decision_card`, `StatusSnapshot.decision_why`, `starpom.suggestion_why`).

## 2026-11-23 – Skyttebotens fynd: vapen i fredstid, salvan, omladdningen

En skyttebot (ja-boten som skjuter `eld`/`salva` på varje säker lösning) spelade alla 22 scenarier × 8 frön.
Det som rättades:
- **Fredstid.** Torpedrummet sköt mot en amerikansk jagare i Kuba utan att fråga (örlogsfartyg frågas aldrig),
  och i Clyde sänktes Polarisbåten utan att något hände: världen avslutar bara när *alla* fiender är sänkta.
  Nu frågar torpedrummet en gång före varje skarpt skott när ordern inte säger krig och vi inte angrips med
  skarpa vapen (`FiringMixin._weapons_hold`, `confirm_once`, kunskap: `Knowledge.at_war`, `war.assess`), och
  målet `PeaceBroken` (`Game` lägger det i scenarier utan `at_war`) avslutar med `peace_broken` när den första
  fienden sjunkit. Är det den sista gäller scenariots `sank`. I testerna är frågan av (fixturen `weapons_free`,
  `@pytest.mark.weapons_hold` slår på den).
- **Salvan.** Med bara en rak tub laddad sa torpedrummet "1 torpeder i solfjäder"; nu blir det ett vanligt skott
  (`torp.salvo_single`) med alla enkelskottets frågor. Salvan frågade inte heller om träffpunkten innanför
  armeringssträckan (`_too_close`, nu gemensam).
- **Omladdningen.** Förslaget kom bara vid tio minuters tystnad och aldrig under jakt; i krig-kort stod tuberna
  tomma i två timmar och torpedrummet sa nej 20–50 gånger. Nu föreslår minören omladdning en minut efter skottet
  (inte medan de har oss, `RELOAD_SUGGEST_S`, igen efter 10 min) och genast när ett skott nekas för att ingen tub
  kan (`_suggest_reload(urgent=True)`).

Skotten (före rättelserna): 33 skott på säkra lösningar, 3 träffar, alla på Polarisbåten i ytläge; 0 av 26 mot
jagare, transporter och tankfartyg (median 4,6 nm, målen girade under gången). Kvar i `docs/TODO.md`.

## 2026-11-23 – Svansen (`svansen-kort`) och sonarns döda sektor

Nytt kort krigsscenario, ~20 min: natt i Norska havet, vi går i 10 kn och en amerikansk Skate skuggar oss i
döda sektorn akterut. Sonar föreslår efter tio minuter rakt en gir och fart 4 för att lyssna i kölvattnet och
säger till om det är tomt; ubåten märker vår fartändring sent och kommer då fram. Sänk den eller skaka av den
(ingen har haft oss på 10 min). Den skjuter när den har sin lösning (12–16 min) eller när vi röjt att vi har den.
Var det bor: `sim/scenario/svansen.py`, döda sektorn `OwnShip.baffle_deg` och `sim/sonar.py` `baffle_loss`
(bara Svansen; idén att införa den överallt i `docs/IDEER.md`), sonarrummets gir `sim/stations/baffles.py`,
skuggningen `SubmarineAI.state = "shadow"` (`sim/arctic.py`), målet `ShakeGoal`. Kalibrering: första rapport
~130 s, ja-boten skakar av 3 av 8, passiv förlorad 5 av 8.

På vägen: utan fart 4 i giren hördes ubåten aldrig (vårt eget brus i 10 kn dränkte den även på sidan), och
sonars utlåtande räknade först varje gir som en lyssning, tog kursen mitt i giren och sa "tomt" fast en kontakt
hörts under lyssningen; nu gäller utlåtandet bara sonars egen gir, kursen tas när giren är klar och varje ny
kontakt under lyssningen räknas.

## 2026-11-23 – Torpeden i vattnet (`duell-torped`) och sammansatta förslag

Ny kort variant i Duellen, ~15 min: den amerikanska ubåten har sin lösning klar och öppnar torpedrören några
sekunder efter att kaptenen tagit befälet; en Mk 37 är i vattnet en halv minut senare, 3–3,5 nm bort. Undan
först, sedan sänk den eller ta er ut. `SubmarineAI.opening_shot_t` (skjuter på lösningen den har, vad den än
hör), `duel_torpedo_scenario`. Kalibrering: passiv förlorad 8 av 8, ja-boten överlever 8, undan 2.

Fel som hittades på vägen: ett sammansatt förslag ("kurs 189, fart 28, djup 234", sonars undanmanöver) tolkades
som en okänd order och släpptes aldrig som redundant, så sonar kunde föreslå samma undanmanöver igen fast allt
redan var beordrat. Nu är det avgjort när varje del är det (`Game.suggestion_redundant`, `_order_decided`).
duell-kort med ja-boten oförändrad. Det förde fram ett äldre fel: en bestående order räknades som gällande
bara för att kaptenen senast gett den, fast ett uppdrag (vaken, styrningen) sedan ändrat fart eller kurs; i
Arktis släpptes då navigatörens "fart 5, djup 60" för att återuppta sökningen (ja-boten nådde öppet vatten i 6
av 8 frön i stället för 8). Nu frågar Game stationerna (`Station.order_in_force`; navigatören svarar för kurs,
fart och djup ur rodren och maskinen).

## 2026-11-23 – huvudmenyn i avdelningar

Uppdragen står i tre avdelningar: ÖVNING, KRISEN (fred, förbli oupptäckt) och KRIGET (vapen fria), med en röd
avdelningsrad i listan; beskrivningen säger avdelningen ("Kriget: vapen fria"). `ScenarioDef.section`
(standard krisen), `SECTIONS` och `section_label` i `ui/menu.py`; `FIRST_GROUPS` är borta. Ett uppdrag får
vara bara kort (förberett för Svansen).

## 2026-11-23 – torpederna på vattenfallet

Sonar hörde torpeder med bäring men ritade dem aldrig: nu står de på vattenfallet. En fientlig torped som
`torped 1` i egen färg över allt annat (bäringen som står still syns), våra egna som `tub 2`, dämpade; etiketten
dämpas när sonar tappat dem. Fientliga ur sonarrummets bäringar (`IncomingMixin.torpedo_traces`), egna ur
torpedrummet (`Running.heard`, `OwnTorpedoHeard.se`), ritade i `ui/sonar_render.py` (`TorpedoTrace`).

## 2026-11-22 – skjutlösningen bara för torpeder ombord

Skjutlösningen räknade kurs och gångtid för alla torpedtyper i spelet, så övningstorpeden stod med i varje
scenario fast den bara finns ombord i övningen. Nu räknar torpedrummet bara på typerna i tuberna eller i stället
(`FiringMixin._aboard`, `firing.py`). Test: `test_the_solution_lists_only_torpedoes_aboard`.

## 2026-11-22 – appens standardmål ~/Applications

Ingen ändring i spel. `ikon/bygg-app.sh` bygger `K-114.app` till `~/Applications` om inget mål anges, i stället
för mappen `~/Projekt/Lokalt` som bara fanns på en dator. README säger inte längre att appen är avinstallerad.

## 2026-11-22 – plottets kurs: en osedd gir hos mål som girar ofta

Provskjutningen visade att plottets säkra lösningar hade kursen fel med mer än 3σ i 18 % av fallen på mål i rörelse.
Mätningen (säkra och goda lösningar mot sanningen, 80 spel): felen satt där målet girat de senaste 5 minuterna (39 %
utanför 3σ, mot 4 % efter 20 min) och hos mål som plottet vet sicksackar (28 %). En gir syns inte i bäringarna
förrän efter några minuter, så den går inte att upptäcka tidigare; att skala osäkerheten med anpassningen eller
pröva anpassningen på de senaste minuterna hjälpte knappt. Nu räknar `tma.solve` för mål med q ≥
`ZIGZAG_MANEUVER_Q` (sicksack, jagare som jagar) med en gir som kan ha skett de senaste 3 minuterna utan att synas
(`RECENT_TURN_S`, `ZIGZAG_LEG_S` 7,5 min, `ZIGZAG_TURN_DEG` 50°), kortat till tiden sedan senaste titten som visade
kursen (periskop, brygga). I spel: konvojfartyg och sicksackande jagare blir säkra bara strax efter en periskoptitt,
annars som bäst goda. Periskopet blir vägen till ett säkert skott mot konvojen.

Mätt: säkra lösningar på sicksackande mål med kurs > 3σ 28 % ⇒ 6 % (antalet säkra där 185 ⇒ 17, goda kvar); alla
säkra 10 % ⇒ 5 %. `tma_kvalitet.py` (övning, kuba, konvoj-kort, sundet, krig-kort, 8 frön): säker grova 1,7 % ⇒ 1,1 %,
> 3σ 5,1 % ⇒ 5,7 %, god grova 5,3 % ⇒ 5,8 %. Provskjutningen (kuba, konvoj-kort, konvoj-mot, sundet-in, krig-kort,
frön 1–8): 53-61 på säkra lösningar 38 % ⇒ 42 % träff, kurs > 3σ 15 % ⇒ 11 %. `kontroll.py`: som baslinjen.

## 2026-11-22 – målsökaren kan ta fel fartyg: torpedrummet varnar

Varningen för handelsfartyg nära banan gällde bara raka torpeder. En målsökande tar det den hör bäst, och i
provskjutningen tog SET-53 ett annat fartyg i 19 av 148 skott (i sundet oftast patrullbåten). Nu varnar
torpedrummet före skottet med en målsökande torped (SET-53, 53-62T) när ett annat känt fartyg (inte egna
örlogsfartyg) enligt plottet ligger inom 0,6 nm från målet när torpeden är framme, eller utan lösning i bäring
inom 10° från kursen (`FiringMixin._seeker_rivals`, `RIVAL_NM`): "S-2 (patrullbåt, bäring 005, 2,0 sjömil) ligger
nära S-1 när den målsökande torpeden är framme. Målsökaren tar det den hör bäst och kan ta fel fartyg. Upprepa
ordern om vi ska skjuta." Samma fråga en gång som för handelsfartygen; `skjutlösning` säger det när en
målsökande torped är laddad.

## 2026-11-22 – anläggningsvinkeln i skjutlösningen

`skjutlösning S-1` säger nu varifrån den raka torpeden kommer in: "Den raka torpeden kommer in 10° från aktern,
styrbord: målet är smalt härifrån och en salva hjälper inte, bättre läge från sidan." (`FiringMixin._aspect`,
`torp.solution` `aspect`). Bara när målet går minst 2 kn och plottets kurs-σ är under 30° (`ASPECT_MIN_KN`,
`ASPECT_MAX_SIGMA`); smalt inom 25° från stäv eller akter (`NARROW_DEG`). I provskjutningen träffade 48 % av skotten
0–20° från för eller akter mot 60 % från sidan med samma sikte.

## 2026-11-22 – benvarningen för alla mål som girar

Torpedrummets varning för att målet kan gira innan torpeden är framme gällde bara konvojens fartyg. I
provskjutningen träffades jagare 1 gång av 84 med 53-61, eftersom de girade under gången. Nu varnar det också för
mål med två märkta girar (benlängden ur plottets girar, `FiringMixin._turn_rhythm`) och för en jagare som jagar
oss (`Knowledge.hunting`, utbruten ur `resolve`): "S-2 jagar och girar hela tiden, och en 53-61 är framme om
5 min 10 s. Den hinner gira. En målsökande torped har större chans." Gångtid under 2 min ger ingen varning
(`HUNTING_RUN_S`). Varningen är aldrig ett förslag att skjuta.

## 2026-11-22 – rapporten säger sänkt, inte träff

Rapporten till staben tog med "TORPEDTRÄFF HÖRD" efter varje detonation av en egen torped, också en som gått av
i förtid eller på grund. Nu räknar radion det sonar hör sjunka (`ContactSunk`, brytningsljudet) och skriver
"FARTYG SÄNKT, BRYTNINGSLJUD HÖRT" (`radio/station.py`, `dispatch.EVENT_TEXT`).

## 2026-11-22 – provskjutning på säkra lösningar: torpederna går på grund, djupet och för tidiga detonationer

En timmes provskjutningar (`kalibrering/skott_saker.py`, nytt: ja-boten spelar, och vid varje säker lösning
spelas fröet om och kaptenen skjuter) gav fyra buggar, rättade här:

- **Torpederna gick genom land.** En 53-61 mot land i Clyde gick 223 s över land och vidare. Nu går alla
  torpeder på grund där botten är mer än 1 m grundare än deras djup (`weapons._ground`, `GROUND_MARGIN_M`);
  en armerad stridsspets detonerar där, en oarmerad, blindgångare eller övningstorped stannar bara.
- **Raka torpeder sänkte ubåtar på djupet.** Egna torpeder träffar nu bara inom `DEPTH_HIT_M` (20 m) i djup,
  som fiendens redan gjorde: 53-61 på 5 m går över amerikanska ubåten på 150 m i duellen. Målsökarna (SET-53,
  53-62T med målsökaren släppt) styr i djup mot det de låst på (`_seek`), aldrig grundare än sitt gångdjup.
- **En gammal "säker" lösning när en kontakt återfanns.** Knowledge behöll lösningen medan kontakten var tappad;
  när sonar fick tillbaka den visade sjökortet i upp till 30 s (till plottets nästa omräkning) en lösning från när
  den tappades (i kuba frö 21: 55 min gammal, 13 nm fel, "S-3 säker, 14 kn"). Nu kastas den när en tappad
  kontakt återfinns (`Knowledge.on_detection`); plottet räknar om ur bäringarna.
- **En förtidsdetonation kallades träff.** En detonation mer än 30 s och en fjärdedel av gångtiden före beräknad
  träfftid ger nu "Tub 1: detonation i bäring 012, 2 min 20 s före beräknad tid. Den har inte nått S-1: den gick
  av i förtid eller tog något annat." (`torp.run.early`, `EARLY_MIN_S`, `EARLY_FRACTION`) i stället för
  `torp.run.hit`. Samma sak när torpeden går på grund före målet.

Provskjutningen före rättelserna (986 skott, 9 scenarier, 32 frön) står i `kalibrering/README.md`.
`kontroll.py` efter rättelserna: som baslinjen.

## 2026-11-22 – webbversionen först i README

README börjar med "Spela": länken till GitHub Pages, ljud med `ljud`, tangenterna i webbläsaren, skärmstorlek
och `?scenario=`/`&seed=` med alla scenarier. Nedladdat (`uv run main.py`, `fonster.py`) står under "Spela utan
webbläsare" som reserv, med `git clone` och uv; testerna och bygget av webben under "Utveckling". `web/README.md`
hänvisar spelare till sidan och `CLAUDE.md` säger att det ska förbli så.

## 2026-11-22 – stilla fartyg hörs mindre

Ett fartyg som ligger still eller glider under 3 kn har bara hjälpmaskinerna igång: källnivån faller linjärt
till 12 dB under framdrivningens vid stopp (`acoustics.source_level`, `IDLE_KN`, `IDLE_DB`; ankrade `moored`
som förut). En stoppad jagare är 125 dB i stället för 137, så sonar hör den kortare och en jagare som stannar
för att lyssna blir svårare att hålla kvar. Målsökarna träffar som förut inom 3 nm men sämre längre ut (53-62T
på 5–6 nm 20–22 ⇒ 14–16 av 24). `kontroll.py`: som baslinjen.

## 2026-11-22 – torpedfel och skrovets ellips

Egna torpeder är inte längre perfekta (`sim/weapons.py`). Gyrot lägger torpeden på kursen med ett fel σ 0,4°
(`GYRO_SIGMA_DEG`, ~40 m vid sidan på 3 nm), var tjugonde stridsspets klickar (`DUD_P`) och var femtionde
går av för tidigt efter armeringen (`PREMATURE_P`); övningstorpeden och kärnladdningen har inga sådana fel.
En blindgångare slår i skrovet med en smäll (`acoustics.DUD_LEVEL` 150 dB, transient `dud`); sonar hör den
och torpedrummet säger "Blindgångare, kapten. Målet är kvar" (`torp.run.dud`). En förtidsdetonation hörs som
en vanlig detonation, men inget brytningsljud följer. Träffytan är skrovets ellips (`HULL_M`, `hull_pass`):
halva längden och bredden per typ plus 10 m, så ett skott rakt för- eller akterifrån måste ligga nästan
mitt på. Övningens "under kölen" räknas likadant. Fiendens Mk 37 mot oss har kvar cirkeln. Provskjutningen
(24 frön): en ensam 53-61 22/18/6/9/1/1 av 24 på 1–6 nm (förut 24/24/10/13/5/3), salvan 15/24 på 3 nm,
målsökarna missar bara på felen. Tester som prövar geometri och rapporter stänger av felen med fixturen
`perfect_torpedoes`; felen prövas i `tests/test_torpedo_faults.py`.

## 2026-11-22 – provskjutningen med eget frö per avstånd

`kalibrering/ytskott.py` ger varje frö och avstånd ett eget spelfrö (`run_seed`) och visar andelen träffar
med 90 % konfidensintervall; standard 24 frön. Förut gav samma frö samma sensorslump och bäring på alla
avstånd, så 48 skott var 8 försök. Nu: en ensam 53-61 träffar 24/24 till 2 nm, 10–13 av 24 på 3–4 nm, 3–5
på 5–6 nm; salvan 19/24 till 4 nm. Ändrar inte spelet.

## 2026-11-21 – CI kör alla tester vid push

`.github/workflows/tester.yml` kör nu `uv run pytest -q --slow` vid varje push till main, inte bara vid
pull request och för hand. Förut hade de 98 långsamma testerna (hela spel, statistik över frön) aldrig
körts i CI, eftersom allt committas direkt på main. Repot är offentligt, så minuterna är gratis.

## 2026-11-21 – testerna rensade från överlapp

Ingen exakt dubblett bland de 1 046 testerna (samma namn i samma fil, samma kropp eller > 90 % lika).
Två överlapp rättade: det långsamma `test_game.py::test_reports_never_reveal_truth_ids` letade bara
efter `DD1` och prövar nu alla sanningens id:n med samma mönster som torpedtestet (döpt om till
`test_torpedo_reports_never_reveal_truth_ids`); `test_menu_audio.py` prövade inte längre `read_wav`, som
bara skickar vidare till `voices.read_wav` (prövas i `test_voices.py`). Noterat: CI har bara kört de
snabba testerna (alla körningar vid push); `--slow` körs bara lokalt.

## 2026-11-21 – ikonen i Safari

Webbsidan länkade bara ikonen i 1024 px utan storlek, och Safari visade ingen. Nu finns en flikikon i
32 px och en `apple-touch-icon` i 180 px (Safaris favoriter och startsida) bredvid den stora, med
storlekar i `web/index.html`. Filerna `ikon/k114-32.png` och `ikon/k114-180.png` görs av
`ikon/bygg.py` (`WEB_SIZES`) och kopieras av `web/bygg.py` (`ICON_SIZES`); `tests/test_webb.py`
kollar att varje länkad ikon finns i bygget.

## 2026-11-21 – webbversionen varnar på telefoner

På en liten skärm (terminalen under 100×30 tecken) eller en pekskärm utan mus säger sidan, innan den
laddar Pyodide, att K-114 är ett textspel för dator. Står telefonen upp ber den om liggande läge, och den
påminner om att vyerna nås med ord (`sjökort`, `sonar`, `ubåt`, `logg`, `central` tillbaka) eftersom
telefonens tangentbord saknar Tab och Esc. Spelet vägrar aldrig: "Spela ändå" startar det och valet
sparas i webbläsaren. Bara `web/index.html` (`mobileWarning`); provat i panelen i mobil- och datorstorlek.

## 2026-11-21 – K-114.app raderad

Appen i `~/Projekt/Lokalt` är borttagen; spelet startas med `uv run main.py`, `fonster.py` eller i
webbläsaren. Inget gick förlorat: appen var bara länkar och ett startskript, och ikonen (`ikon/K-114.icns`,
`k114.svg`, PNG-filerna) finns i repot. `sh ikon/bygg-app.sh` bygger den igen.

## 2026-11-21 – utrett: konvoj-kort och ja-boten efter rättelserna

Ingen försämring. Ja-boten skjuter aldrig i konvoj-kort (avfyring föreslås aldrig som ja-order), så
`convoy_missed` där betyder att konvojen passerade utan skott, inte en missad salva. Att det blev 3 av 8
i stället för 0–1 kommer av färre sprintförslag efter rättelserna: boten jagar inte ikapp konvojen, som
hinner 8 nm bort före tidsgränsen. Siffrorna i `kalibrering/README.md`.

## 2026-11-21 – ljud i webbversionen, W3: inkopplat

Webbversionen har ljud: `ljud` (eller Inställningar) slår på bakgrunden, larmen, hydrofonljuden och talet,
och menyns musik och hamn. `ui/audio.py`: `make_soundboard` bygger i webbläsaren en `WebPlayer` (ljuden i
mixern, talet direkt med `voices.WebSpeech`, inga trådar) och `sound_available()` ersätter
`MacPlayer.available()` i appen och inställningarna. Ljudutgången väljs med `ambience.output()`
(`OUTPUT`, som `web/start.py` sätter till `WebOut`), så `ui/` känner inte `web/`. `MenuSound` körs utan tråd
(`threaded=THREADS`); syntesen låser sidan ~1 s när ljudet slås på i menyn. Provat i panelen: övning-kort
med reaktor, turbin, kontakterna S-1 och S-2 och ryskt tal; menyn med musik och hamn; inga fel i konsolen.

## 2026-11-21 – ljud i webbversionen, W2: talet

`ui/voices.py` har en tredje backend, `WebSpeech`, som `backend()` väljer under Pyodide: den läser upp
med webbläsarens `speechSynthesis` genom sidans brygga (`makeSpeech` i `web/index.html`). Spelets
röstnamn behålls (Alva, Milena); sidan tar den rösten om webbläsaren har den, annars en annan på samma
språk. `render` ger None, så telefon- och skotteffekten och Radio Moskva hörs inte i webben. Chrome kan
tappa en replik utan `onend`: sidan håller kvar replikerna och räknar dem som slut efter en generös gräns,
så att besättningen aldrig fastnar. Provat i panelen (Chromium på Mac): Alva och Milena hittas och en
replik läses upp och tar slut. Ännu inte inkopplat i spelet (W3).

## 2026-11-21 – ljud i webbversionen, W1: utgången

Mixern (`ui.ambience.Ambience`) kan spela i webbläsaren. `web/web_audio.py` (`WebOut`, samma gränssnitt
som `AmbientOut`) fyller från händelseslingan på en kö 0,25 s fram, eftersom Pyodide saknar trådar och
Web Audios ljudtråd inte kan anropa Python; en AudioWorklet i `web/index.html` spelar kön i 22 050 Hz.
Står slingan still längre än kön räcker blir det tyst en stund och kön börjar om. Ännu inte inkopplat i
spelet (W3). Mätt i Pyodide: ~0,3 ms per block om 46 ms, syntesen av bakgrundsljuden 0,2 s, menyns 1 s.
Provat i panelen: ljudklockan går efter ett klick och kön hålls vid 0,25 s. Tester med låtsad sida i
`tests/test_webb.py`.

## 2026-11-21 – webbversionen (GitHub Pages)

Spelet går att spela i webbläsaren, utan ljud. Pyodide kör samma `sim/` och `ui/`, och Textual ritar i
xterm.js genom en egen drivrutin (`web/pyodide_driver.py`: escapesekvenserna till terminalen i sidan,
tangenter och storlek tillbaka på samma händelseslinga, inga trådar). `web/bygg.py` packar spelet bredvid
`web/index.html`; `.github/workflows/pages.yml` publicerar när det körs för hand (inte vid push). Publicerad 2026-11-21 på
https://thohig.github.io/silent-service-txt/ (repot gjort offentligt, kuba-kort provat där). Pyodide saknar trådar, så en
kort variants uppvärmning körs i bitar mellan ritningarna (`Game.warm_up_steps`, samma spel som `warm_up`,
testat). Provat i Chromium: menyn, övning i övningsområdet (uppvärmning, order, förslag, vyerna med Tab).
Simuleringen går 1–2 gånger långsammare än i CPython (övning ~8 ms per tick mot ~4, konvoj och krig < 1 ms).
Lapp: Pyodide 0.29:s `WebLoop.create_task` anropar `asyncio.tasks._set_task_name`, som saknas i Python 3.13.

## 2026-11-21 – rättelser efter provspelet

Ett provspel (~100 spel i alla scenarier: provspelsboten, en kaosbot med udda order, riktade lägen och
krigspatrullen i 14 h, gränssnittet i 80×24, 120×40 och 220×60) gav inga undantag men felen nedan.
- **Loggen i smala fönster:** `ReportLog` ärvde `RichLog`s minsta bredd 78, så i fönster upp till
  ~100 kolumner bröts raderna vid 77 tecken i en 54–64 tecken bred panel och ord försvann. Nu
  `min_width` 20 (`ui/widgets.py`).
- **Telegrammen i nummerordning:** `ReportQueue` lägger ett telegram aldrig före ett tidigare
  (radiogram 8 kom före 7 i krig frö 7).
- **`kurs mot banken`:** navigatören styr mot närmaste vatten där hans sjökort visar 60–250 m botten
  (att lägga sig på) i scenarier med en bank (kuba, jagad); står vi redan där säger han det
  (`navigation/steering.py`, `BANK_*`). Utan känd plats slutar svaret inte längre med ett mellanslag.
- **Minustecken:** `kurs -10`, `fart -3`, `djup -5` ger en förklaring i stället för "Kapten?".
- **Starpom:** citerar kaptenens order med tresiffrig kurs ("kurs 000", inte "kurs 0"), och när
  högtalaren kallat kaptenen står det larmet först i överlämnandet (förut ett senare plottlarm).
- **Sjunkna kontakter:** sonar skickar `ContactSunk` när den hör brytningsljud från en känd kontakt.
  Kunskapen märker spåret (`ContactTrack.sunk_t`, inte längre hållet eller ett hot), sonar glömmer
  dess pingar (förut fick en annan jagare i nästan samma bäring den sänktas namn: "Pingtakten från
  S-3 har minskat" fem minuter efter att S-3 sjönk) och säger inte "Har tappat S-3", torpedrummet
  säger "S-3 har redan sjunkit" i stället för "Tid för torpeden mot S-3", och sjökortet ritar × där
  plottet trodde att den sjönk.
- **Staben i krig och efter hemkallelsen:** `Headquarters.read_order` läser scenariots och
  krigsskådeplatsens telegram före svaren. I krig inget "FÖLJ KONVOJEN" eller "ANGRIP EJ UTAN ORDER";
  hemkallade bara kvittensen. Svaren kommer före de nya orderna (krig frö 7 fick förut "PATRULLEN ÄR
  SLUT" följt av "FÖLJ KONVOJEN" och "ANGRIP EJ UTAN ORDER" vid samma tillfälle).
- **Djupt och fort utan pendling:** maskins sprint (`EngineeringStation._sprint`) godtar ett beordrat
  djup från 180 m ned till 290 m (eller djupgränsen) och räknar farten där; förut föreslog den "djup 220"
  var tionde minut när sonars undanmanöver tagit oss till 280, och ja-boten pendlade 220 ↔ 280 i över en
  timme med skrovknak varje gång (kuba frö 29: 3 knak i stället för ett tiotal). Sonars undanmanöver
  går uppåt bara till skiktet + 60 m. Smygmotor föreslås först 10 min efter senaste jakttecknet
  (`CREEP_AFTER_HUNT_S`; förut turbin och 36 s senare smygmotor).
- **Sonars djupförslag** börjar med "Kapten, sonar." och säger "laddningarna" bara efter sjunkbomber,
  annars "så att de tappar ekot".
- **Glesare under långa jakter:** undervattenstelefonen (2, 4, 8 … högst 30 min emellan, "De sänder
  fortfarande" efter första gången; kuba frö 29 10 rader i stället för ~50), "pingarna är mycket
  starka" per pingare på samma sätt, skenmål högst var 20:e minut (`DECOY_SUGGEST_S`) och med antalet
  kvar när två eller färre återstår.
- **En nära pingare** (≥ `PING_NEAR_RL`) får svänga 1,5°/s i bäring, högst 60°, och är ändå samma
  pingare (sundet: en patrullbåt förbi oss gav "Aktiv sonar … Någon söker" 9 gånger på 3 min).
- **Fråga en gång** (`Station.confirm_once` i `intercept`, `CONFIRM_S` 60 s): navigatören om dykning i
  fjorden och om ytläge när plottet har en fiende inom 6 nm (`SURFACE_THREAT_NM`), maskin om
  nödblåsning utan vatten i båten eller djupfara. Upprepad order verkställs; ett förslag kaptenen sagt
  ja till (`Game.accepting`) och vakten före överlämnandet (`Game.warmup_running`) frågas aldrig.
  Förut: `djup 100` i fjorden ⇒ misslyckad övning efter 0 min, nödblåsning under jakt ⇒ tvingade upp.
- **En minut i ytläge:** `World._check_outcome` slutar med `forced` först när fienden sett oss i
  `SURFACE_GRACE_S` (60 s); utkiken hinner ropa och vi hinner dyka.
- **konvoj-mot:** vaktens salva upprepades blint och sköt rakt igenom torpedrummets varning för ett
  neutralt fartyg i banan (neutral sänkt efter 3 och 9 min i 2 av 24 frön). Nu byter vakten mål.
  24 frön, passiv kapten: anfallen 9, tiden ute 13, förlorad 1, missad 1 (förut neutral sänkt 2).
- **Radarvarnaren** ropar ut samma radar igen bara när styrkan ändrats, den flyttat sig mer än 15° eller
  efter 30 min (`ESM_REPEAT_S`, förut 10); kommer vi upp och bara känner igen dem säger den "samma tre
  radarstationer som förut" (`off.esm.same`). Clyde frö 29: 9 rader på 2 h i stället för 39.
- **För nära för att skjuta:** ligger träffpunkten närmare än armeringssträckan + 0,15 nm frågar
  torpedrummet en gång ("exploderar inte", `torp.too_close`); boten sköt förut på 0,3 nm utan ett ord.
- **Botten under anfall:** navigatören föreslår inte botten när skarpa sjunkbomber fallit nära de
  senaste 5 min (`Knowledge.charged_close`), och ligger vi på botten när de bombar oss där föreslår
  maskin att lätta (`eng.suggest.lift`: turbin och sprintfart). Kalibreringskontrollen visade det:
  ja-boten i krig la sig på botten mitt i anfallet och dog där (2 av 8 förlorade).
- **Prov:** `tests/test_playtest_fixes.py`.

## 2026-11-21 – trådstyrd torped (53-62T, försök)

En trådstyrd försökstorped. Trådstyrda torpeder fanns inte i sovjetisk tjänst 1962 (de kom i slutet
av 60-talet), så den är ett försöksexemplar: två i förråd i alla scenarier utom övningen, inte
laddade från början (`ladda tub 7 tråd`).
- **I spel:** `eld S-1` väljer den före SET-53 om den är laddad. Eldledningen styr den var 20:e s mot
  plottets lösning, räknat från torpedens beräknade läge (skottpunkten och styrordern, inte
  sanningens läge). Styrorder på 10° eller mer sägs. När torpeden enligt räkningen är 0,6 nm från
  målet kapas tråden och målsökaren tar över. Fram till dess söker den inte, så andra fartyg på vägen
  drar den inte till sig. Utan lösning går den vidare på sin kurs och torpedrummet säger det. Skjuten
  på kurs (`eld tub 1 kurs 045`) söker den direkt, som en SET-53.
- **Tråden:** den går av när den är utspelad (5,5 nm), efter 15 s över 12 kn, vid en gir på mer än
  90° från kursen vid skottet, eller av sig själv (~1 % per minut). Torpedrummet varnar vid 12 kn och
  60°, och märker genast när tråden går av, men vet bara varför om det var vår fart, gir eller
  trådens längd. Den nya ordern är `kapa tråden [tub N]`. Hörs en fientlig torped medan vår är på
  tråd föreslår torpedrummet `kapa tråden`, så att undanmanövern är fri.
- **Var:** `weapons.py` (`wire_nm`, `guide_torpedo`, `cut_wire`, `_step_wire`, `WIRE_*`),
  `stations/torpedo_room/wire.py` (`WireMixin`, beräknad bana `path`), `Running.legs`. Kortet ritar
  banan bit för bit efter styrordern.
- **Prov:** `tests/test_wire_torpedo.py`. Mot en jagare 3 nm bort i 12 kn som girar 110° en minut
  efter skottet, med plottet uppdaterat var 10:e s: den trådstyrda träffar i minst 4 av 5 frön, en
  rak 53-61 i högst 1 (provkört: 6 av 6 mot 0 av 6).
- **Ytskott mot stillaliggande mål** (`kalibrering/ytskott.py`, 8 frön, radar varje minut i 10 min):
  träffar av 8 på 1–6 nm: ensam 53-61 8, 7, 2, 2, 2, 2; salva (tre 53-61) 8, 7, 4, 6, 5, 5; SET-53 8 ut
  till 4 nm (räckvidden); 53-62T 8, 8, 8, 8, 7, 7. Plottets fel i sidled växer med ungefär 0,7° i bäring
  och passerar träffradien (0,03 nm) strax under 3 nm, även när lösningen är säker. Målsökarnas 8 av 8
  mot stilla mål är troligen för högt (stoppad jagare 137 dB); se `docs/TODO.md`.
- **Kontroll:** `kalibrering/kontroll.py` som baslinjen (35 min på 4 kärnor).

## 2026-11-21 – provspel i 3 timmar: förslag med omdöme

Ett provspel i 3 timmar speltid i alla långa scenarier (ja-kapten som också tittar, skjuter och ger
rutinorder) gav en rad förslag som en riktig besättning inte hade gett. Rättat:
- **Inte upp när de har oss.** Navigatören föreslog fix på periskopdjup och radion antenndjup för
  sambandet med jagaren 0,3 nm bort och pingarna genom skrovet; den som sa ja jojade mellan 220 och 40 m
  med skrovknak och kavitation. Nu säger vakthavande nej (`OfficerStation.vetoes`) till allt som tar oss
  uppåt (periskop- och antenndjup, ytläge, `djup` ≤ 50 m grundare än beordrat, fix, vak, ventilation)
  medan `Knowledge.hunted`; tät rök (≥ 0,7) och nödblåsning undantagna. Vetot prövas också när förslaget
  levereras (`Game._suggestion_stale`), så ett förslag som låg i kön när jakten började släpps.
- **Ingen periskopfix på väg ned.** "Vi är på periskopdjup, föreslår fix" kom sekunden efter en dykorder och
  vägrades sedan. Villkoret ser nu det beordrade djupet, och navigatören säger nej till `fix` på väg ned.
- **Ned, men inte i botten.** Vakthavandes, periskopets och bryggans "föreslår djup 60/100" följer nu
  navigatörens djupgräns (`Station.dive_depth`, som sonar och maskin redan gjorde); i Clyde föreslogs djup
  60 där kortet visade 40 m. Går det inte under periskopdjup föreslås inget djup.
- **Skenmål bara mot oss.** Torpedrummet föreslog skenmål två sekunder efter att sonar sagt "de jagar
  något långt bort, inte oss". Nu på jakttecken (`HuntSigns`), inte på varje tät ping.
- **Samma förslag en gång.** Navigatören och maskin föreslog båda "fart 5, djup 60" inom sekunder; samma
  order från en annan station inom 30 s (`SAME_SUGGESTION_S`) släpps; senare kommer den fram med sitt
  skäl (ett långsamt test visade grundvarningen 45 s efter sonarns "djup 120" släppt, och båten gick på grund).
- **Rapporten före förslaget.** "Föreslår smygmotor" kom före "ny kontakt", "föreslår djup 60" före
  radarvarnaren. `ReportQueue` lägger ett förslag efter rapporter som ligger inom 6 s i kön.
- **Radions statusrad.** Sa "nästa sambandstillfälle kl 09:00:00" kl 09:15. Nu "pågår, från 09:00 till
  09:20" eller nästa som inte börjat, utan sekunder, och "1 meddelande mottaget".
- **Isen.** Navigatören varnar (`nav.suggest.ice_closing`) också medan vi stiger mot en öppning, och på väg
  mot ytläge när för- eller akterskeppet fått is vi inte kan bryta; "för smal" sägs inte om en råk på 250 m
  där vi bara står snett.
- **Mindre tjat under lång jakt.** Plottet säger "har ändrat kurs" om jagaren högst var 30:e min när vi är
  jagade (`HUNTED_MANEUVER_REPEAT_S`; `plot.hunter` säger hur han jagar), och samma förbättring
  ("lösningen är nu säker") sägs inte igen inom 10 min. Torpedrummet säger ingen ny skjutlösning på ett mål
  som våra torpeder är på väg mot; `skjutlösning` utan kontakt väljer hotkontakten med bäst lösning.
- **Fartyg till ankars** fick kurs och fart ur vinkeln på bogen ("fart cirka 3 knop"). Nu "ligger still"
  (ankarljus i mörker), fart 0 och ingen kurs till plottet, och nästa titt säger "som förut".
- **Ärligare kvalitet.** En trupptransport i 6 kn skattad till 2 kn kallades god med "kurs och fart kan vi
  inte säga", och den raka torpeden missade: kurstaket gällde bara skattad fart ≥ 3 kn. Nu när målet kan
  gå (fart + 2σ ≥ 3 kn). `tma_kvalitet.py` (övning/kuba/konvoj-kort/sundet/krig-kort, 8 frön, 120 min):
  god grova fel 6,5 % ⇒ 5,3 %, säker 2,5 % ⇒ 1,7 %, säker > 3σ 9,5 % ⇒ 5,1 %.
Utrett och lämnat: i Arktis kom vi inte fram på 3 h, men navigatören höll kursen mot Nord-7 hela tiden;
branden stoppar turbinen (5 kn) och vi stannar vid råkarna.
Provspelsboten: `kalibrering/provspel.py` (loggarna i `logs/provspel/`).
Tester: `tests/test_suggestion_sense.py`, `tests/test_tma.py`. Kalibrering: `kontroll.py` (passiv och
ja-boten, alla scenarier, 8 frön) som baslinjen: inget utfall flyttat (krig ja hemma 6, förlorad 1).

## 2026-11-21 – stridslarm bara när den pingande jagaren är nära

Jagarens pingar hörs på 50–100 nm, och snabb pingtakt gav stridslarm och förslag om att undvika också
när jagaren jagade något långt bort. Nu bedömer sonar avståndet på pingarnas styrka: snabb takt med
mottagen nivå ≥ 142 dB (~8 nm; under skiktet räknar operatören med 7 dB för skiktet) är som förut
(`sonar.ping.fast`, `HuntSigns`, stridslarm, djupförslag). Svagare ger `sonar.ping.fast_far` ("De jagar
något långt bort, inte oss") utan larm, högst var 15:e minut per pingare; första pingen är då en vanlig
kontaktrapport ("Svaga pingar, långt bort"). Bedömningen är god när styrkan ligger minst ett skikt från
gränsen, annars osäker ("troligen långt bort"). Blir pingarna starka under jakten kommer larmet då.
Bor i `sonar_room.py` (`PING_NEAR_RL`, `_ping_near`). Tester: `tests/test_ping_distance.py`.
Kalibrering: alla scenarier som baslinjen utom krig ja (8 frön) förlorad 0 ⇒ 2, tidsgräns 2 ⇒ 0;
över 24 frön förlorad 2 ⇒ 4 på olika frön (brus från förloppen som skiljer sig), stridslarm 67 ⇒ 60.

## 2026-11-20 – benförslag, pingar från tappad kontakt och botten före samband

Tre gamla buggar som provspelet visade:
- Plottet gav ett likadant benförslag för varje kontakt (fyra konvojfartyg: fyra "kurs 210" på en halv
  minut). Ett nytt ben ger avstånd på alla bäringar, så nu ett benförslag åt gången, högst var 5:e minut
  (`plot.LEG_GAP_S`), också på vakthavandes initiativ.
- "Har tappat S-2" och strax efter "Pingarna från S-2 är mycket starka": sonar känner igen pingaren också
  när kontakten är tappad. Nu säger den att maskinerna inte hörs, bara pingarna (`data["lost"]`).
- Navigatören föreslog botten en minut efter radions förslag att gå upp till sambandstillfället, så båten
  missade telegrammen. Nu inget bottenförslag medan ett sambandstillfälle väntar, om vi inte är jagade.
Kalibrering: alla scenarier som baslinjen utom kuba-kort ja rapporterad 3 ⇒ 5; krig ja hemma 6.
Tester: `tests/test_old_fixes_pings_legs.py`.

## 2026-11-20 – krigspatrullen efter provspel

Rättat efter en timmes provspel och genomlästa telegram:
- Staben sände "RAPPORT SAKNAS … RAPPORTERA OMEDELBART" i samma tillfälle som hemkallelsen ("rapportera
  inte förrän ni är ute"): den väntade fortfarande på spaningsrapporten. Ett telegram med ny uppgift utan
  rapport häver väntan och stryker påminnelserna i kö (`Headquarters.cancel_report_request`).
- Hemkallad låg båten kvar på botten i sju timmar: navigatören föreslog botten igen och utvägen frågade
  aldrig efter fart med hot i plottet. Nu inget bottenförslag när vi är hemkallade (om vi inte är jagade)
  och `kurs …, fart 4` ut när vi ligger still.
- I krig-kort hade vakten inte konvojen vid överlämnandet (9–11 nm, ibland bara handelsfartyg): den
  startar nu 11–13 nm bort och ligger 5–9 nm bort som i konvoj-kort. Sambandstillfällena var 15:e minut
  gav ständiga förslag om flytkabeln mitt i anfallet; nu var 30:e (07.35, 08.05 …).
- Navigatören upprepade "kurs mot konvoj 1" var 15:e minut; nu upprepas kursen bara mot en fast plats
  (ankarplatsen), en konvoj som rör sig kommer själv.
Kalibreringen i `kalibrering/README.md`; krig-kort verktyg sänker nu 3 av 8.

## 2026-11-20 – krigspatrullen (krig, krig-kort)

Nytt scenario utan fast plan: kriget har börjat och K-114 patrullerar kvadrat 14 tills staben kallar hem
den. Ordern ger en konvoj; sedan sänder staben en uppgift i taget vid sambandstillfällena: fartyg till
ankars att fotografera, en landstigningsstyrka att rapportera kurs och fart om, en ny konvoj. Navigatören
föreslår kurs dit (marschfart till en fast plats långt bort), radion föreslår rapporten när plottet har
styrkan och vakthavande periskopdjup och svep nära ankarplatsen. Pejlas en sändning kommer flyget och en
jaktgrupp; en sänkning drar flyget dit. Efter tre uppgifter (eller torpederna nästan slut, skrovet skadat,
kl 16.30) kallar staben hem oss och utvägen gäller; plottet föreslår då inga TMA-ben och navigatören
föreslår marschfart ut. Slutrapporten listar uppgifterna och det sänkta tonnaget. Kort variant: bara
den första konvojen i en mindre kvadrat, sedan hem.

Var: `sim/theatre.py` (krigsskådeplatsen, sanning), `sim/scenario/krig.py`, `sim/radiogram.py`
(`RadioMessage` med `motion`), `TasksOrdered` och `PositionReported.motion/task` (`events.py`),
`Knowledge.order_tasks_t/task_place/photo_t`, `Waypoint.at`, `Scenario.theatre/escape_task`,
`Game.recalled`, `World.open_ended`, `EscapeGoal.requires_flag`, `enemy.df_probability/df_sigma`. Radion
levererar krigsskådeplatsens telegram efter scenariots (`reception.py`) och föreslår rapporten
(`sending._task_report_advice`); navigatören `_task_watch` och `exit_order`; vakthavande
`_photo_task_watch`. Tester: `tests/test_war_patrol.py`. Kalibrering: `kalibrering/krig.py`; ja-boten hemma
5 av 8 (foto 4), verktygsboten hemma 6 (3 konvojer sänkta, 3 foton, 3 spaningar); kort: ja-boten hemma 4.
Fingeravtrycket för alla andra scenarier oförändrat. `kontroll.py` kör nu upp till 15 h.

## 2026-11-20 – appen i ~/Projekt/Lokalt

Ingen ändring i spel. `K-114.app` ligger nu i `~/Projekt/Lokalt` i stället för `~/Applications`, och
`ikon/bygg-app.sh` bygger dit när inget mål anges (README likaså). Appen har kodmappens sökväg inskriven
(startskriptet, länkarna till `.venv`), så den kan flyttas fritt. Det är en flytt av kodmappen som kräver
att den byggs om.

## 2026-11-20 – vyregistret

Ingen ändring i spel. Vyerna var kopplade för hand i `ui/app.py` (en ordmängd per vy, en gren per vy i
`_view_word`, `action_chart` m.fl. och en egen `tab_views`). Nu står de i `ui/views.py`: `ViewDef` med
skärmen, orden, namnet i handboken, villkoret för Tab-ordningen (`ViewContext`: stort fönster, vem som har
befälet, tornluckan) och för loggboken och telegrammen den metod i appen som tar ordet. Handbokens vyord
(`ui/manual.VIEW_WORDS`) kommer ur registret, så bryggan står nu före periskopbilden där som i Tab-ordningen.
Test: `tests/test_views.py` (Tab-ordningen i olika lägen, inget ord öppnar två vyer).

## 2026-11-20 – torpedrummet och radion som paket

Ingen ändring i spel (fingeravtrycket lika). De två största stationerna är delade som navigatören:
`sim/stations/torpedo_room/` (`station.py`, `common.py`, `phrases.py`, `firing.py` med eldledningen som
`FiringMixin`) och `sim/stations/radio/` (`station.py`, `common.py`, `phrases.py`, `reception.py` med
mottagningen och `sending.py` med rapporten och pejlrisken). Paketens `__init__.py` exporterar samma namn
som förut. Torpedrummets tolkning av `ladda tub …` heter `load_order` (var `_load`, samma namn som metoden).

## 2026-11-20 – statusraden ur stationerna

Ingen ändring i spel (fingeravtrycket lika, 20 min, 2 frön, alla scenarier). `Game.status()` hämtade
sonarns kontakter och brus och periskopets läge direkt ur `SonarRoom` och `PeriscopeWatch`; nu lämnar
stationerna dem själva i `status_fields()`, så att `Game` inte känner någon enskild station i
statusbilden. Kontakternas ordning (hot först, `S-2` före `S-10`) bor i `sonar_view.held_by_kind` och
`designation_order`.

## 2026-11-19 – förslagen i hytten syns

När starpom ringde om ett förslag utanför mandatet var det svårt att se vad man skulle ta ställning till:
hyttens rapportrad hade två rader, och samtalet (ofta ett larm och förslaget i samma mening) klipptes så att
förslaget, som kommer sist, inte syntes. `ja` medan det ringde verkställde förslaget men lät telefonen ringa,
så ordonnansen knackade ändå. Nu har hytten en egen rad ovanför rapporterna (`ui/cabin_render.call_line`):
RINGER blinkar medan telefonen ringer, och när kaptenen svarat står ERT BESLUT med vem som föreslår vad och
ja/nej tills det är besvarat eller inaktuellt (`StatusSnapshot.decision` ur `FirstOfficer.asking`).
Rapportraden är fyra rader. `ja`/`nej` medan det ringer lyfter luren först (`FirstOfficer.intercept`).

## 2026-11-19 – land på hela nattsikten

Landets kontur syntes på natten bara på halva sikten (`NIGHT_LAND = 0.5`), alltså ~1,25 nm. I Clyde, som
spelas helt i mörker, såg periskopet och bryggan därför nästan aldrig land utom tätt intill stränderna i
sunden. Nu syns landet ut till hela sikten även på natten (2,5 nm, längre i månsken), i både periskopet
(`PeriscopeWatch._observe_land`) och på bryggan (`BridgeWatch._land`); konstanten är borta.
Navigatörens fixar påverkas inte (fyrarna, inte landet).

## 2026-11-19 – sparsammare CI

GitHub Actions-minuterna tog slut: `--slow` (10–20 min) kördes vid varje push på alla grenar, även för
ändringar i `.md`. Nu (`.github/workflows/tester.yml`): push bara till `main` och då bara de snabba testerna,
`--slow` vid pull request och manuellt (`workflow_dispatch`), `paths-ignore` för `**.md` och `docs/**`,
`timeout-minutes` 30. Lokalt: `uv run pytest -q` före varje commit, `--slow` före större steg (CLAUDE.md).
Kalibreringsbaslinjen sparad om med clyde och clyde-in (`kontroll.py`, `MAX_H` 10 h).

## 2026-11-19 – «Клайд»: Firth of Clyde (N2–N6)

Nytt scenario `clyde` och kort variant `clyde-in` (menyn efter sundet). Natten till 20 oktober 1962: in
förbi Pladda, spela in en Polarisubåt som går ut från Holy Loch, ut söder om Pladda före gryningen.
- **N2 molnen** (`environment.Clouds`, `Environment.clouds`, `Light.cloud`): täcket släcker månljuset och
  stänger stjärn- och månfixen från 0,6 ("molnen täcker himlen"); uppklarningar 10–25 min.
- **N3 fyrarna** (`seabed.Lighthouse`, `light_visible`, `Scenario.light_list` ⇒ `Knowledge.lights`,
  `navigation/fixes.py` `_start_light_fix`, `lights_expected`): med fyrlista ger natten fix bara på fyrar som
  syns (lysvidd, land emellan): två σ 0,1, en σ 0,2, ingen ingen. Navigatören föreslår periskopfix på natten
  bara när kortet säger att en fyr borde synas. Fyrarna står på sjökortet (✶).
- **N4 geografin** (`seabed.Firth`, `clyde_seabed`): bassänger med branta väggar, Arran och Cumbraeöarna
  som ellipser, Holy Loch som vik; kortet med 0,1 nm fel. Bottnen räknas i ett rutnät (0,05 nm) en gång,
  annars tog den 3/4 av tiden per tick (7 ⇒ 2 ms).
- **N5 motståndet och målen** (`sim/clyde.py`, `scenario/clyde.py`, `goals.RecordGoal`,
  `stations/recording.py`): Polarisbåten (`TransitAI`, ~150 dB i ytläge i 10 kn) går ut 00:30 ± 30 min;
  sonarrummets bandspelare spelar in den (10 min med SE ≥ 8 dB, bara med ordern `inspelning`) och föreslår
  djup 40 eller kurs mot den; inspelningen ⇒ `RecordingMade` ⇒ `Knowledge.recorded`. Hydrofonlinje och
  patrullbåt i västra rännan, en patrullbåt vid Toward–Dunoon (lyssnar i fred, pingar när de söker,
  `DestroyerAI.quiet_patrol`); Largs-rännan obevakad. Fiskebåtar (`FishingAI`), handelsfartyg och färjan
  (`ClydeTraffic`). Ingen minering (fred). Under inspelningsordern föreslår varken navigatören botten eller
  sonar skiktet om vi inte är jagade.
- **N6 kort variant** `clyde-in`: 01:20, söder om Little Cumbrae 1,9–2,6 nm från farleden, besticket σ 1,0
  (`Scenario.start_fix_sigma`), Polarisbåten 3–4 nm bort, tidvattnet vänder; 40 min.
- **Kalibrering:** se `kalibrering/README.md` (Clyde). Tester i `tests/test_clyde.py`.

## 2026-11-19 – jagarkaptener med temperament (J1–J2)

Jagarna jagar olika: en metodisk kapten som förut, en envis som söker saktare och längre (håller ett
gammalt datum en halvtimme) och en ivrig som stänger i 27 knop, söker i 16 (hör sämre, hörs mer), går in
på ett osäkrare datum och ger upp tidigare. Temperamentet dras ur en egen ström så att jagarens övriga
slump står still; hamnens patrullbåtar är alla metodiska. Spelaren får veta det bara genom plottet: efter
tio minuters jakt "Om jagaren S-1: han pingar tätt, var 8:e sekund" (och farten när lösningen räcker), efter
25 minuter "Han har jagat oss i 25 minuter och ger inte upp." `enemy.py` (`Temperament`, `TEMPERAMENTS`,
`draw_temperament`), `stations/plot.py` (`_hunter_watch`, `hunter_data`); tester i `tests/test_temperament.py`.
Provkörning (ja-boten, jagad-kort/kuba-kort/konvoj-kort, 8 frön): plottet säger pingtakten i de flesta
jakter; farten aldrig (lösningen på en jagare som jagar oss är dålig).

## 2026-11-19 – tystnad i båten och skrovknak (H1)

**Tystnad i båten:** när plottet tror att vi är jagade och vi smyger (smygmotorn eller högst 6 kn, under
ytan) säger vakthavande "Tystnad i båten …", och sedan talar besättningen lågt: loggboken skriver
rapporterna kursivt grått och talet blir lägre och dovare (effekten `hushed`). Larm ropas som förut.
Tystnaden hävs när det varit lugnt eller fort i en minut. Ingen order. `stations/officer.py`
(`_hush_watch`, `_hush_filter` i `ReportQueue.filters`), `ui/audio.py` (`hushed_voice`), `ui/widgets.py`.

**Skrovknak:** en djupändring fortare än 1 m/s under 80 m (rodren i ungefär 6 kn och uppåt) knakar var
25:e meter, en transient på 132 dB som jagaren kan höra rakt ovanför. Under jakt säger maskin det, högst
var tredje minut: "Skrovet knakar när vi går ned, kapten. Det hörs i vattnet. Långsammare djupändring, i
låg fart, knakar inte." `ownship.py` (`_groan_step`), `stations/engineering.py`. Tester i
`tests/test_hush.py`.

## 2026-11-19 – nedräkning för torped i vattnet (T1)

När bäringen till en fientlig torped står still säger sonar hur länge det är kvar: "Torpeden bäring 045.
Bäringen står still, den kommer mot oss! Framme om cirka 1 minut 20." Tiden räknas ur hur fort ljudet
växer (nivån stiger 8,7 dB per gång avståndet halveras … τ = 8,7 / lutningen), med kvalitet ur
spridningen i avläsningarna och ett modellfel på 20 %. Under 90 s ropas den var 10:e sekund; längre än 4
minuter sägs ingen tid. `stations/incoming.py` (`eta_estimate`), `sonar.py` (`IncomingTorpedo.level`);
tester i `tests/test_torpedo_countdown.py`. Mot sanningen: god inom 30 % eller 10 s i 83–92 % av fallen.

## 2026-11-19 – omladdningen hörs (O1)

En omladdning slamrar två gånger: när torpeden körs in i tuben (30 s efter ordern) och när bakluckan
stängs. Slammret är en transient på 145 dB som jagaren hör och tar som datum, som omkastningen
(`enemy.py`). På smygmotorn eller när vi är jagade laddar minören försiktigt utan order: åtta minuter i
stället för fem och 12 dB svagare ("Vi tar det försiktigt, åtta minuter. Det slamrar ändå när torpeden går
in."). Under jakt föreslår han inte omladdning självmant. Plottet och sonarvyn märker slammret som ett
eget ljud (¤). `stations/torpedo_room.py` (`_clank`, `_load_quietly`, `RELOAD_QUIET_S`),
`acoustics.RELOAD_LEVEL`; tester i `tests/test_reload_noise.py`. Kalibrering: med jagaren i 5 kn hörs
slammret på 1 nm över skiktet men inte på 2 nm under; det försiktiga hörs inte på 1 nm.

## 2026-11-19 – starpom respekterar telefonorder (S1)

En order kaptenen ger per telefon medan starpom har befälet ändrar starpom inte själv på ett förslag de
första tio minuterna: han ringer i stället ("Sonar föreslår djup 150. Ni beordrade djup 50 klockan
03:12. Det beslutet är ert."). Larm och jakttecken går före som förut, och förslag om något annat
(kurs när kaptenen beordrade djup) beslutar han själv. Order som gavs i centralen före överlämnandet
räknas inte. `stations/starpom.py` (`phone_orders`, `SLOTS`, `_against_phone_order`, `PHONE_ORDER_S`);
tester i `tests/test_starpom.py`.

## 2026-11-19 – färre order

Hjälpen och ordlistan i menyn har färre order; de gamla formerna finns kvar som tysta synonymer
(`CommandSpec` utan hjälptext). Tester i `tests/test_simple_orders.py`.

- **`S-1`** (bara beteckningen, `AskContact` i `sim/orders.py`): plottets lösning och solfjädern;
  torpedrummet lägger till skjutlösningen när en tub är laddad och plottet har en lösning ≥ osäker (inte
  civila). Ersätter `läge S-1`, `plot S-1` och `skjutlösning S-1` i hjälpen.
- **`fix` väljer** (`_start_any_fix`): på periskopdjup eller i ytläge som förut (landmärken om land syns);
  djupt nere fix mot botten när kortet har djup och botten är brant (`_bfix_possible`), annars ber
  navigatören om periskopdjup. `stjärnfix` och `bottenfix` står inte i hjälpen; stjärnfixen föreslår
  navigatören själv.
- **`eld S-1`** (`FireAt`, `_pick_tube`): torpedrummet väljer den laddade tub som når, målsökande före raka
  före övning, aldrig kärnladdningen (den kräver tubens nummer). Bekräftelsen för icke-örlogsfartyg och
  varningen för neutrala i banan gäller som förut.
- **`torped`** visar tuberna och, om några går, torpederna i vattnet (ersätter `tuber` och `torpeder`).
- **`läget`** (vakthavande, `off.situation`): djup, kurs, fart, kontakter och besticket. `lägesrapport` när
  kaptenen själv har befälet ger samma sak i stället för att starpom vägrar.
- **Periskopet:** bara `periskop` och `periskop S-3`/`047` i hjälpen; upp, ned, vrid och förstoring med
  tangenterna i periskopbilden. **Back:** `back 3`; telegrafens ord är synonymer. **Småsaker:** `ljud`
  växlar, `radio moskva` i stället för `lyssna radio`, `sänd rapport S-3` och `förslag sonar` ur hjälpen.
- **Kalibrering:** `kontroll.py` som baslinjen (besättningens förslag om `fix` ges på periskopdjup och går samma väg som förut).

## 2026-11-19 – långvågen och sambandsschemat (L1–L4)

Telegrammen kan tas emot på djupet. Tester i `tests/test_radio_vlf.py`, detaljer i
`docs/system/besattning.md` (Sambandstillfällena och långvågen).

- **L1 Schemat:** ett missat sambandstillfälle säger när staben sänder om (nästa tillfälle); efter det
  sista når det oss inte.
- **L2 Flytkabeln:** på långvåg tar radion emot på ≤ 50 m och ≤ 5 kn på fem minuter (masten på antenndjup
  fortfarande en minut). Radiomannen sköter kabeln, föreslår djup 40 och fart 3 (antenndjup när vi går fort
  eller ordern kräver rapport), och säger till när farten drar kabeln under. Ingen kabel under is. Ingen ny
  order.
- **L3 Kvaliteten:** hel eller stympad ur mörker, fart ≤ 3 kn och djup ≤ 40 m (två av tre). Stympat visas
  som remsa med oläsbara grupper; radion föreslår djup och fart och lyssnar vidare.
- **L4 Vyerna:** djupprofilen visar flytkabelns djup och kabeln när den är ute, systemtavlan kabelns tid
  kvar, loggen "på långvåg".
- **Kalibrering:** `kontroll.py` som baslinjen utom jagad ja: escaped 6 ⇒ 5, lost 2 ⇒ 3 (frö 2: förvarningen
  under jakten gav en annan förslagsföljd; ±1); `baslinje.json` sparad efter långvågen. `kalibrering/langvag.py` (ja-boten, 8 frön): kuba tar nu emot
  på långvåg (9 radiogram, 4 stympade, förut 10 med masten), sundet 8 med masten och 2 på långvåg (förut 8),
  arktis och duell oförändrade (is respektive masten). Konvoj 1 mot 3: andra förslag tar båten djupare
  under fönstret; utfallen lika.

## 2026-11-19 – kaptenen är i centralen direkt

`jag har befälet`, högtalarens rop vid fara och starpoms rop före skjutläget ger kaptenen befälet och
lägesrapporten i samma tick. De 40 sekunderna i gången utan order (`WALK_S`, `captain_at == "walking"`,
`xo.walking`, `Starpom.intercept` för gången) är borta, liksom hyttvyns bild av gången och dörrens läge
`open`. Ropet före skjutläget kommer 2 min före (förut 2 min + gångtiden): kaptenen står i centralen lika
tidigt som förut. Kod i `sim/stations/starpom.py` och `ui/cabin_render.py`, tester i `tests/test_starpom.py`.
`kalibrering/starpom.py` (8 frön): utfallen som ja-boten (kuba 8 patrol_end, konvoj 8 convoy_missed);
kuba 2–10 ringningar och 0–2 fara, konvoj 1–9 och 1–4. Med `salva`: konvoj 0 sänkt (förut 1), konvoj-kort
1 anfallen och 1 neutral sänkt (förut 0 och 1), inom ±1.

## 2026-11-19 – kärnvapenbeslutet (KV1–KV8)

Förebild B-59 den 27 oktober 1962. Tester i `tests/test_war_council.py` och `tests/test_nuclear_keys.py`.
Detaljer i `docs/system/besattning.md` (Kärnvapenrådet).

- **KV1 Ordern som kunskap.** Vad ordern och telegrammen säger om kärnladdningen (förbjuden, bara på order
  från Moskva, villkorad, tillåten) och om kriget läses in som kunskap (`NuclearOrderRead`).
- **KV2 Bomberna klassas ur datan.** Sonaren vet inte längre om en sjunkbomb är skarp: den hör bara hur
  starkt det smäller. En signalladdning nära låter som en skarp långt bort; med plottets avstånd till
  jagaren blir det ett omdöme med kvalitet. Maskin känner skador och tryckvågor. Kalibreringen oförändrad.
- **KV3 Krigsbedömningen** (`sim/war.py`): skarpt angrepp med kvalitet, skadat skrov, om staben kan nås.
- **KV4 Zampoliten och rådet** (`stations/council.py`): `kärnvapenråd`. Zampoliten (Gromov) och starpom röstar
  efter fasta regler; tre nycklar ger en skarp kärnladdning i tio minuter. Starpom föreslår att gå undan.
- **KV5 Torpedrummet** kräver nycklarna; det villkorade tillståndet (R5) är ersatt.
- **KV6 Slutet:** en detonerad kärnladdning avslutar spelet (`nuclear`); slutrapporten visar vad rådet trodde
  mot sanningen.
- **KV7 B-59-regeln:** utan order från Moskva säger starpom ja bara om angreppet är säkert, staben avskuren
  och skrovet skadat.
- **KV8 Hök-boten** (`kalibrering/rad.py`): kuba inga nycklar (zampoliten ja 3 av 23 på signalladdningar som
  togs för skarpa, starpom aldrig); jagad nycklar 9 av 22, kärnladdningen skjuten i 4 av 8; jagad-kort inga.

## 2026-11-19 – periskopets händelser, sjögångens verkan, vädret och siluetterna i braille

Byggt i ordningen P1–P2, V1–V4, V5, SB1–SB3. Tester i `tests/test_periscope_events.py`,
`tests/test_sea_effects.py`, `tests/test_weather.py` och `tests/test_silhouettes.py`. Detaljer i
`docs/system/utkik.md` (Periskopet, Periskopbilden) och `docs/system/hav.md` (Sjögången, Vädret).

- **P1–P2 Periskopet ser händelser** (`sim/stations/lookout.py`, delad med bryggan). Plask, vattenpelare och
  träffar i okularet, bara det som når över horisonten och vågtopparna (plask 5 m, pelare 25 m, träff 60 m):
  ögat 1,5 m upp ser ett plask på ~6 nm, en pelare på ~12. `off.periscope.column`/`hit`, okularet ritar
  dem, och utkiken (bryggan och periskopet) ger plottet blyertsmärken där det syntes (`EventSighted`).
- **V1–V4 Sjögångens verkan.** Havsbrus +2,5 dB per Beaufortsteg från 3, jagarens ping −3 dB per steg från
  5, sjöklotter mot masterna från 4 (flyget och jagaren), sjörök från 5, vågtopparna skymmer fartyg och
  plask, bedömningarnas σ +10 % per steg över 3. Grov sjö är alltså dålig för båda sidor.
  Sjön suger båten mot ytan nära ytan från 4: i låg fart på periskopdjup i Beaufort 5 bryter tornet ytan
  och syns 15 s som en ubåt i ytläge. Trimmaren ser djupmätaren slå och föreslår fart eller djup innan
  (larmförslag); periskopet sköljs över en del av tiden. Konvojen går i Beaufort 5.
- **V5 Vädret** (`sim/weather.py`). Sjögången ändras ett steg i taget, högst var 30–60:e minut, mot
  prognosen i ordern (`VÄDER:`): kuba 3 → 4, konvoj 5 (4–6). Egen slumpström. Bryggan, periskopet och
  sonaren (havsbruset) säger till när sjön ändrats.
- **SB1–SB3 Siluetterna i braille** (`ui/silhouettes.py`). Profiler i meter med samma höjder som utkiken
  räknar med, projicerade efter vinkeln på bogen, skurna av horisonten och vågorna, i verklig vinkelstorlek
  men med minsta masthöjd 8 prickar (låg, bryggan) och 20 (hög, kikaren); i verklig skala vore en jagare på
  2 nm nästan osynlig i låg. Bogvåg efter farten, rök ur ångarna, vattenpelaren som stiger och faller.
  ASCII-siluetterna borta.
- **Kalibreringen** (`kontroll.py`, 8 frön): allt som baslinjen utom konvojerna (Beaufort 5): konvoj ja
  missar efter 149 min mot 112, konvoj-mot passiv anfallen 4 ⇒ 2. Baslinjen sparad för konvojerna.
  `konvoj_salva.py konvoj-kort`: 1 sänkt av 8 (förut 0–2).

## 2026-11-19 – back i maskin (B1–B4)

Tester i `tests/test_astern.py`. Detaljer i `docs/system/besattning.md` (Back i maskin).

- **B1 Order och rörelse** (`sim/ship.py`, `sim/ownship.py`, navigatören). `back N`, `back`/`sakta back`,
  `halv back`, `full back`. `ShipState.astern` med farten som belopp; maskinen slår om via stopp och bromsar
  0,15 kn/s, backfart 8/3 kn, gir ⅓ och djuproder 30 % akterut. Besticket och fartvektorn följer `track`.
  Ryska: Malyj/Srednij/Polnyj nazad.
- **B2 Ljud.** Omkastningen är en transient (120 + 2,5·fart dB) som jagaren pejlar; propellern kaviterar
  akterut vid halva farten och maskin föreslår `back N`; plottet och sonarn märker omkastningen.
- **B3 Vyer.** Huvudraden, systemtavlan, ubåtsvyn, hytten och överlämnandet säger back; centralens logg
  visar B och telegrafen har läget B.
- **B4 Kollisioner och förslag.** Akterut tar propellern och akterrodren skadan; navigatören föreslår att
  gå loss åt andra hållet efter ett tvärstopp mot is eller när vi står fast mot land, sedan en kurs bort
  i 5 kn, och stopp när vi backar mot grunt vatten. Inte efter en grundstötning (båten kommer loss själv;
  med back där gick jagad frö 2 förlorat). Fingeravtrycket (30 min, 2 frön, alla scenarier) oförändrat mot före ändringen.

## 2026-11-19 – radion (R1–R6)

Byggd i ordningen R1+R2, R3, R4, R6, R5. Tester i `tests/test_dispatch.py`,
`tests/test_headquarters.py` och `tests/test_nuclear_condition.py`. Detaljer i
`docs/system/besattning.md`.

- **R1 Rapporten har innehåll** (`sim/dispatch.py`, kunskap). `sänd rapport` (allt),
  `sänd kort rapport` (eget läge och det som hänt), `sänd rapport S-3` (en kontakt). Radiomannen
  sätter ihop rapporten ur kunskapen: bestick med σ, kontakter med lösning ≥ osäker (hot först, högst
  fem), konvojens baskurs och det som hänt sedan förra rapporten (spaningsfoto, hörd torpedträff,
  jagade). Längden i femsiffergrupper ger sändningstiden i morse: 6 s + 4 s per grupp (kort rapport
  ~22 s, två kontakter ~46 s; förut alltid 30 s). Radiomannen säger tid och pejlrisk och föreslår
  kort rapport när hela vore stor risk. Det sända står som remsan ДОНЕСЕНИЕ i loggen
  (`ui/strips.py`, kind "outgoing") och publiceras som `ReportTransmitted`.
- **R2 Pejlningen beror på längden** (`sim/enemy.py`, `DF_*`; `Emission.duration`). Kortvågen sänds
  ut med sin längd när sändningen slutar eller avbryts. Under 10 s pejlas den aldrig, över 25 s
  alltid, däremellan linjärt; datumets σ = 1,5 nm · √(30 s / längd), 0,7–3 nm (förut alltid 1,5 nm).
- **R3 Huvudstaben** (`sim/headquarters.py`, kunskap, ägs av radion). Vet bara vad vi sänt. Svarar
  vid nästa sambandstillfälle, högst tre telegram: kvittens, följduppdrag ur innehållet (konvoj ⇒
  "FÖLJ KONVOJEN", jagare ⇒ "UNDVIK UPPTÄCKT", jagade ⇒ "BRYT KONTAKTEN") och upptrappning när en
  väntad rapport uteblir ("RAPPORT SAKNAS", sedan "BEKRÄFTA ATT NI ÄR OSKADDA"). En rapport väntas
  när ordern kräver det eller ett telegram ber om det (kubas andra, flaggan `report_requested`).
  Det rapporterade sparas (`received`) för en framtida kampanj.
- **R4 Sambandet i slutrapporten** (`goals.report_summary`, `ui/widgets.radio_rows`). Radion
  antecknar sanningen bakom varje rapport (`mission["report_truth"]`). Slutrapporten visar
  sambandstillfällen med rapport, största felet i rapporterat eget läge och kontakternas medianfel i
  läge och kurs. Staben vet aldrig felen.
- **R6 Radiospaning** (`avlyssna`). På antenndjup avlyssnar radiomannen amerikansk trafik i en
  minut: flygradio inom 150 nm, örlogsfartygens radiotelefoni inom 60 nm och om jagarna rapporterar
  kontakt till varandra (larm). Kvalitet ur hur mycket som hördes. `InterceptHeard` ⇒
  `Knowledge.intercept`. Vid tystnad på antenndjup föreslår han avlyssning högst var 30:e minut.
- **R5 Villkorat tillstånd för T-5.** Ett telegram kan ge tillstånd på villkor (flaggan
  `nuclear_condition`): i jagad bara om vi angrips med skarpa sjunkbomber efter telegrammet;
  signalbomber räknas inte (`mission["real_charges"]`). Uppfyllt frågar torpedrummet en gång och
  skjuter på upprepad order inom en minut; aldrig i salva, och avfyring föreslås som förut aldrig
  som ja-order. Zampolitens samtycke är inte byggt (se `docs/IDEER.md`).

Kalibrering efter R1–R6 (8 frön, ny `baslinje.json`): kuba-kort ja rapporterat 2 ⇒ 3 (kortare
sändningar pejlas mer sällan); arktis ja tid till stationen 295 ⇒ 336 min (median, se isekolodet
nedan). Inget annat flyttat. Ryska talet rent över alla scenarier.

## 2026-11-18 (kväll) – fem fel från provspelet

Utredda (orsak och återskapning i commit-meddelandena) och rättade. Detaljer i `docs/system/hav.md`.

- **Pingar "för första gången" igen** (`stations/sonar_room.py`). När sonar tappat en jagare som
  kontakt blev nästa ping en ny okänd pingare ("Någon söker"). Nu matchas en ping utan beteckning
  också mot kända pingare inom bäringsgrinden som pingat de senaste 15 min (`PING_KNOWN_S`).
- **Båten fast mot stranden** (`seabed.bottom_contact`). En gir svängde in aktern i land, och varje
  steg ställdes tillbaka, även de som ledde bort från land: båten stod 18 min med fart på loggen och
  besticket gled 0,35 nm. Nu får ett steg som inte gör kontakten värre gälla (gör giren det värre
  gäller förflyttningen med förra kursen). Trycker båten mot land står den still (loggen 0) och
  maskin säger `bottom.pressed` var 2:a minut; `bottom.touch` högst en gång per minut.
- **Ytläge med fören eller aktern under is** (`navigation/ice.py`). Båten gled till öppningens bortre
  ände, och navigatören prövade bara isen ovanför tornet. Nu lodar isekolodet också för och akter
  (`hull_clear`); ytläge föreslås bara när hela skrovet har is vi kan bryta, annars lägger
  navigatören om mot mitten (`nav.vak.reposition`, högst två gånger). Periskopdjup kräver bara
  tornet. arktis-kort (48 körningar): stötar efter ytläge 7 ⇒ 3, "tjock is" efter ytläge 7 ⇒ 1,
  stationen nådd 17 ⇒ 13 (omläggningarna tar tid).
- **Kurs mot land** (`navigation/bottom.py`, `stations/plot.py`). Kortets strand ligger upp till
  0,3 nm fel; stod besticket på kortets land fast vi flöt visade alla kurser land, och navigatören
  tiger. Nu föreslår han kursen mot närmaste vatten på kortet (`nav.suggest.chart_land`, larm), och
  plottets ben prövas mot kortet (`course_safe`): annars giren åt andra hållet, annars inget förslag.
- **Fingeravtrycket** (`kalibrering/fingeravtryck.py`): filnamnet efter `--spara`/`--jämför` räknades
  som minuter; flaggorna kan nu stå var som helst.

Kalibrering: jagad ja undkommit 4 ⇒ 6.

## 2026-11-18 – förslagen och talet

- **Ryskt tal för alla repliker.** 76 typer saknade rysk fras och lästes som "товарищ командир,
  …"; nu har alla som läses upp en. Det som aldrig läses upp står i `phrases.NO_SPEECH`, och testet
  kräver rysk fras för allt annat (förut 80 %). Svensk fritext i data läses inte på ryska: skälet
  bär en nyckel (`why`) eller sägs allmänt ("Выполнить не могу"). T-5 läses "Т 5".
- **Larmförslag står 30 s** (`Game.held`, `ALARM_HOLD_S`). Ett vanligt förslag tog förut ett
  väntande larms plats (t.ex. "sänd rapport" över "flygradar nära – djup 60"). Nu väntar det tills
  larmet är besvarat eller stått 30 s (det nyaste vinner) och släpps om det blivit äldre än 60 s,
  redan är beslutat eller någon station säger nej. Mastorder (sända, periskop, radar, foto) föreslås
  inte när det beordrade djupet är under periskopdjup (`Station.MAST_ORDERS`). 45 korta spel:
  larmförslag ersatta av rutin 7 ⇒ 0. kuba-kort ja rapporterat 3 ⇒ 2 (boten lyder nu flyglarmet).
- **Radion efter flyget** (`AirRadarHeard`, `Knowledge.air_close_t`). Radarvarnarens svep ger
  kunskap om flygradarn. Radion föreslår inte att sända medan den hörs nära, och föreslår
  periskopdjup igen när flyget varit tyst i två minuter och minst 2½ min av fönstret är kvar.
  Vakthavande föreslår djup 60 så länge flygradarn är nära (förut bara när styrkan ändrades).
