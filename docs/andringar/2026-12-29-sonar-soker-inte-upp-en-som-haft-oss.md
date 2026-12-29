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
