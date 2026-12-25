# K-114 – att göra

Konkreta öppna uppgifter: sådant som behöver köras om, provas, utredas eller beslutas. Idéer som
inte är beställda står i `docs/IDEER.md`. Uppdaterat 2026-12-20. Ta bort det som blir gjort
och för in det i rätt dokument (CLAUDE.md, `docs/system/`, `kalibrering/README.md`).

## Köra om

- **Passens siffror ur Actions** (2026-12-23): `passet.py` spelade fröna 1–N i jobbet för frö N, så sammanslagningen räknade låga frön flera
  gånger. Rättat; andelarna i `kalibrering/README.md` ("De spelade passen") som mätts i Actions är vägda mot de låga fröna och ska
  mätas om efter rådens ordning. De som mätts lokalt berörs inte.


- **Uppdragsråd mellan två jaktlarm** (prövat 2026-12-25, ingen ändring): 13 av 3 382 uppdragsråd drogs undan av jakten på 552 timmar. Lät vi faran "hunted" hålla nivå 3–5 i
  åtta minuter till blev det 21, och 87 klara uppgifter mot 90 (96 spel, frön 11–16). Ta inte upp det igen utan en ny idé.
- **Målrapporten och det vanliga sambandet i duellen** (2026-12-25): går ja-boten upp för sambandstiden före rapporten om ubåten rapporterar den i 40 av 87 spel,
  annars i 37 av 41. Så var det också före rådens ordning (41 av 78, 46 av 50). Ska sambandet vänta när plottet snart har målet? Kaptenens beslut.
- **`kontroll.py` mot baslinjen** efter rådens ordning och rättelserna: inte kört efter de sista ändringarna (~30 min).
- **Mobilvyn på en riktig telefon** (MV1, 2026-12-23; provad bara i emulerad telefon): iPhone med Safari och helst en Android med
  Chrome. Tangentbordet mot orderfältet (också med förslagsraden), urtaget och hemstrecket stående och liggande, drag och
  nyp på sjökortet utan att sidan rullar, draget på gyrot, släckt skärm och bytt app i 10 s, 1 min och 10 min mitt i en
  jakt, byte mellan wifi och mobilnät, ljudet och talet efter släckt skärm, batteriet under en timme. Dessutom (MV2, MV3):
  draget i utsikten och i sonarn, skrivbordet i hytten, och ensamspelet: hur länge man väntar på ordern på mobilnät, om `kuba` går i 60× utan att
  släpa efter, och om telefonen stänger sidan när minnet tryter (emuleringen har datorns processor och minne, `web/README.md`).

- **Serverns last och trafik en vecka efter bytet** (M8.6, *den 27 december 2026 eller senare*; bytet lades ut
  2026-12-20): på servern `systemctl show k114 -p CPUUsageNSec,MemoryPeak,MemoryCurrent,IPIngressBytes,IPEgressBytes,
  ActiveEnterTimestamp` (`IPAccounting`; räknarna börjar om vid omstart, så räkna per dygn sedan starten), `/k114/halsa`
  och `/k114/omraden` några gånger om dagen, journalens fulla områden och tappade anslutningar. Skriv siffrorna i
  `docs/SERVER.md` § 6 ("Mätt efter bytet") och `docs/ANDRINGAR.md`, mot målet 8 båtar, ~½–¾ kärna och ~120 MB. Kräver
  din SSH: du gör det, eller jag på din uttryckliga order. Klientens storlek och starttid på Pages mättes om samtidigt
  med `cd web/client && node mat_pages.mjs`.

- **Bildjämförelsen vid varje push** (V4, 2026-12-20): referenserna för Linux står i
  `web/client/bilder/referens/linux/`, och jämförelsen gick igenom i två körningar i Actions (`tests/ci.py bilder=1`).
  Jobbet `bilder` kan nu gå vid varje push (villkoret `inputs.bilder` i `tester.yml` bort; ~1–2 min med installationen).
  Samtidigt i `web/README.md` (Bildjämförelsen): listan säger centralen, som nu är instrumentpanelen (`*-instrument`),
  och att referenserna bara finns för macOS; snabbtelefonens lampa tas ur bilderna (`bilder/dolj.css`).

- **Vraket under jakt** (`nav.suggest.wreck`; mätt 2026-12-25, 96 spel): rådet skadar inte, 6 båtar förlorade med det och 6 utan, jagade 34 % mot 35 % av tiden. Kvar: det kan
  komma några sekunder efter vakthavandes undanmanöver, och då gäller kaptenens ja vraket; och fyra gånger på en timme fast han sagt ja (clyde kris sänder 14).

- **Efter hopslagningen till utläggning 7** (2026-12-24):
  - Linux-referensbilderna för hytten, båtremsan och skrivbordet är från före H1: `tests/ci.py bilder=1`, och bilderna in i `web/client/bilder/referens/linux/`.
  - `kontroll.py` mot baslinjen: stridslarmet och spaningen är ändrade, och spela sedan in en ny med `--spara`.
  - Lasten på servern med alla fyra haven, medbåtarnas egna platser och passen samtidigt (`docs/SERVER.md` § 6): räknat 0,54 kärna på Macen, aldrig mätt i en körning.
  - `varld.py takt` med medbåtarnas platser i hav med många frånvarande: jagad tid och förluster är bara mätta i hav med lediga platser.
  - Backas utläggningen: version 6 läser inte sparformat 7 (`sim/state.py`). Bestäm före utläggningen vad som då görs med havens filer (kopiorna från före?).
  - Bildprovet av världskartan ombord är ostadigt: 1 av 5 på en belastad Mac (och hyttens första körning). `pageshow` eller `online` väcker klienten,
    provets låtsasserver är tyst, och provets klocka går förbi `VAKNA_S`: "förbindelsen dog medan sidan vilade" står i loggraden på bilden.

- **Slutproven som ändå faller** (ST3, 2026-12-25): räkna under de två utläggningar som följer på förkontrollen (`tests/forkontroll.py`) hur många
  slutprov som faller och på vad. Är något av det synligt på några sekunder hör det hemma där.

## Prova för hand (klienten)

Handproven i terminalen och i den gamla webben (Textual i Pyodide) är strukna i M8.5: klienten är spelet, och Textual
är verkstaden (`docs/BYTET.md`). Det som var frågor om terminalens bild (loggboken i Terminal, 80 × 24, centralen
som text, huvudskärmens remsa) gäller inte längre. Kvar är frågorna om spelet, som gäller i klienten:
- ~~Bandet i Clyde (2026-11-26)~~ Besvarat huvudlöst 2026-12-20 och rättat i H1 (2): "hinner inte ikapp" är rätt mot
  sanningen (Polarisbåten har redan passerat tvärs), förföljelsen efter den och fixen under bandet är borta. Väntläget
  (6 av 8 spel i hela Clyde hörde aldrig Polarisbåten) är byggt i världens Clyde, 9.4; scenariot är oförändrat.
- ~~Torpedlarmet (2026-11-26): för länge i 28 knop?~~ Besvarat huvudlöst 2026-12-20: lagom, Mk 37 går nästan alltid
  hela gångtiden (11,6 min), 1,8 % av larmtiden utan torped i vattnet; ingen ändring.
- ~~Radion i kuba-kort och konvoj-kort (2026-11-25)~~ Besvarat huvudlöst 2026-12-20 och rättat i H1 (3): lagom i
  konvoj-kort, för försiktig i kuba-kort när bara en dålig lösning höll oss nere; stängningen är då ett förslag.
- Talnivån: låter "Есть" som kvittens rätt (går inte att pröva huvudlöst)? Mängden är besvarad huvudlöst 2026-12-20
  och glesad i H1 (4): 60–125 repliker/h på `tal viktigt`, mest plottet; manövern larm bara för hot, mellanstegen rutin.
- ~~Stampvinkeln i spel~~ Besvarat huvudlöst 2026-12-20: ~2 slammer per jakt, lutningen ~13° (19–22° jagade) som
  kalibrerat; jagaren hör slammret 1 av 233 gånger. Nivåerna oförändrade, `kalibrering/README.md` (Kalibreringen) säger det ärligt (H1 (7)).
- ~~Skadekontrollen (2026-11-25): för mycket larm i följd?~~ Ja, besvarat huvudlöst 2026-12-20 och rättat i H1 (1) och
  (5): länsningen med hysteres, skadorna ur ett mönster en replik, provdjupet en gång efteråt.
- ~~Ljudet ombord: läckan, droppet, pumparna, reparationen~~ Mätt och omvägt 2026-12-22 (L3, `kalibrering/README.md`, Hur ljuden
  låter i siffror): slagen drunknade under dropparna. Inte avlyssnat.
- Livet i världen: trålens fångst (`trawl.caught`, 0 gånger med botarna), kollisionen på periskopdjup och jagarens ramning. Regn, dimma och vrak är
  besvarade huvudlöst 2026-12-20 (glesa och lagom); helikopterns dopp tjatade och är rättat i H1 (6).

## Utreda


- **Provkörarens fynd** (`skytt.KNOWN`; `skytt.py haven`, `sok.py haven --larm`). Stryk raden i `KNOWN` när ett är rättat. Råden som krockade är genomgångna
  (utläggning 12, 2026-12-25, `docs/andringar/2026-12-25-radens-krockar.md`). Kvar:
  - Upp för rapporten några minuter efter att vakthavande tagit oss ned, eller efter sonars skikt för en avlägsen pingare (karibien krig ja 1, norska krig borta 1 och slump 1):
    plottets lösning är ny och åldras, och rapporten väntar bara 3 min efter jakt och radar (`SIGN_REPORT_S`). Rådet säger själv vad det bryter. Ett kaptensbeslut.
  - `radio.suggest.leave` och fem minuter senare upp för nästa fyr (fyrarna frö 22); `radio.clear` "inga hot nära längre" en halv minut efter nära pingar (linjen frö 11);
    `trim.heave` mot djup 25 medan radion sänder (duellen frö 6). Radions och trimmens filer.
  - Svansen: på 50 m mitt i det uppdraget föreslår ingen skiktet när en jagare närmar sig (`_layer_unwanted`, frö 7). Med avsikt, men ingen säger att det är så.
  - Fler frön (21–28, alla fyra haven, 384 spel): 71 larm före rättelserna och 56 efter, mest i isen, och de flesta fanns redan före. Flytkabelns 40 m och en halv till två minuter
    senare vägen ned till 60 m för nästa post eller råk (nord3 fred och kris ja 28, sänder 25, slump 27; `nav.vak.search` är rättad, och `task_dive` ber inte om 60 m när vi redan
    är på väg djupare; kvar är `lead` och `task_dive` från kabelns djup). Kölarna tar oss
    ned och radion upp igen, och båten ligger sedan stilla (nord3 ja 22). Clyde: `radio.prewarn_vlf` och fyra minuter senare tillbaka till väntläget (stavfel 28).
  - Inträdet: bara Clyde i krig, i ett hav som gått några timmar med flera båtar (12 av 180 inträden under 6 nm, närmast 3,5). Kravet där är 5 nm
    (`start_clear_nm`), oraklets gräns 6. Större avstånd ändrar svårigheten: kaptenens beslut (2026-12-25).
- **Fynden ur provet av övergångarna** (ST7, 2026-12-25; `skytt.py haven övergång=alla frön=1-6 läge=snabbt`, ja-boten, uppdrag, skede, sätt, frö och klockslag; frö 1 med `läge=fullt`). Alla hör till råden:
  - Lyssningen akterut är klar och sonar vill ha farten tillbaka, en minut senare ger vakthavande kursen till fraktfartyget med fart 5 (`sonar.baffles.clear` >
    `off.suggest.freight_course`): foto order hytten 2 kl. 15.33.02 och foto råd vila 3 kl. 15.39.04 (karibien fred), frakt råd hytten 2 kl. 07.33.02 (kris). Tio fall.
    Med plottets ben i stället för sonars fart: frakt order vila 1 kl. 07.36.03. Båda paren står i `skytt.KNOWN`: stryk raden när de är rättade.
  - Faror utan råd i en minut: jagad råd vila 2 kl. 14.54.01, framme ut 4 kl. 15.16.31 och framme vila 5 kl. 14.12.51 (karibien krig, 220 m); inspelning svar hytten 1
    kl. 21.31.09 (sjunkbomb) och 21.34.41, order vila 6 kl. 20.55.11 (clyde krig); bevakning råd vila 5 kl. 21.40.11 och fyrar order vila 5 kl. 21.41.21 (clyde fred);
    anfall framme vila 4 kl. 19.53.31 och duell råd hytten 1 kl. 20.18.41 (norska krig).
  - Upp mot ned: spaning svar vila 6 kl. 21.28.04 (skiktet > `photo_up`), råken order vila 4 kl. 21.59.02 och råd hytten 5 kl. 21.45.23 (`up` och `lead`); svansen råd ut 4 kl. 19.20.32
    (`tail_away` > `tail_turn`); linjen svar vila 5 kl. 15.08.53 (`suggest.slow` > `baffles.clear`); bevakning råd hytten 3 kl. 21.59.24 (`shoal_turn` > `land`);
    fyrar framme vila 3 kl. 21.06.02 (`radio.suggest.leave` > `record_wait`).
  - Samma råd: fyrar framme vila 1 kl. 20.58.03 (`radio.suggest.lights` fyra gånger på tio minuter); bevakning råd vila 5 kl. 22.30.23 (vrak 2 fyra gånger på en timme).
  - Ur provet på det hopslagna trädet (granskningen av PR 43, frö 1, `läge=snabbt`): låg fart kvar i 30 min, anfall svar hytten 1 kl. 21.39.00 (norska krig, fart 4);
    det första uppdragets råd mot sig självt, `first.step` djup 60 och åtta minuter senare periskopdjup, första råd ut 1 kl. 14.42.39 (karibien fred);
    och sjunkbomben utan råd i inspelning svar hytten 1, där kl. 21.26.21.
  - Bevakningens post klar och navigatören föreslår kurs dit i samma sekund (framme vila 1 kl. 23.38.05, bara i `läge=fullt`; `skytt.KNOWN`).
- **Linjeuppdraget löst ombord men inte hos staben** (karibien krig ja frö 102, 1 av 6 spel, 2026-12-25): rapporten räknas av staben inom 15 sjömil från platsen
  (`LINE_NEAR_NM` i `sim/uppdrag.py`) i det sanna läget, 18,4, medan plottets lösning låg 10,6 fel och radion sade "Uppgiften är löst". Uppdraget kan då stå kvar i fyra timmar
  (`LINE_MAX_S`). Förslag: avgör linjen på besättningens besked, som posten (`post_done`), eller godta rapportens läge med dess osäkerhet.
- **Kanten under jakt** (2026-12-25): regel g håller inte tillbaka `nav.suggest.area` i en fara, men medan de har oss väntar rådet ändå på undanmanövern (regel a), och kursen bort
  från pingaren prövas mot kortets djup, inte mot havets kant. Läst i koden, inte sett i spel.
- **Vägen hem, utanför det snabba läget** (2026-12-24, `skytt.py haven skede=hem`, karibien frö 5): oraklet räknar starpoms "Verkställ" till fyra olika förslag på 40 s som en upprepning (`upprepar`, boten stavfel).
- **Städa de ryska replikerna** (2026-12-23): klienten läser inte längre `Report.speech`. Kvar är `RU_PHRASES` i varje station,
  `phrases.register_ru`, `russian.fallback` och böjningarna, testet som kräver en rysk fras per rapport, `Report.speech` i
  protokollet, och `tal ryska` i verkstaden. Ordlistan (`WORDS`, `ru()`), all rysk text och Radio Moskvas `ru` ska stå kvar.
- B-36 som hålls nere i världspatrullen (M3b 3.12): staben säger det nu högst en gång på sex timmar per båt. Kvar att pröva för hand: borde B-36 gå ifrån platsen
  där den hölls innan den snorklar igen?

- Instrumentbandet: batteriets "80 % urladdning" (reaktorn stoppad) och backens fart på engelska ("BK 2.4 ▸ BK 4") klipps i sina spalter från 1440
  punkter. Så var det också före SM1. Länsmätaren blev synligt mindre av SM1: dess spalt är 89 punkter vid 1440, mot 123 när alla var lika breda.
- Loggboken efter en omladdad sida (M4.14): ordern och de senaste telegrammen kommer tillbaka (SM1, `sim/telegrammen.py`), resten inte. Hela
  loggboken hör ihop med att patrullens loggbok sparas (M5).

- **Starpom utloggad i ett anfall girar ofta** (`sim/stations/keep_off.py`, 2026-12-25, 36 spel à högst 2 timmar, frö 41–58, Karibien och Norska havet): 68 girar på minst
  90 grader på 66 timmar, en i timmen, sonars lyssning och plottets ben inräknade. Två ändringar prövade på samma frön, ingen rättad: tio minuter mellan hans girar (`TURN_S` 600) ger 69,
  och ett förbud att vända om i 40 minuter (`FLIP_S` 2400) ger 56 men mer tid inom 3 sjömil från eskorten (408 minuter mot 381) och 0,1 sjömil närmare i snitt.
  Pröva på nytt bara om det märks i spel.

- **Tid 10 efter ett nytt larm** (granskat 2026-12-25): står båten redan i tid 1 och har kaptenen inte gett någon order på fem minuter gäller en annan
  kaptens tid 10 trots ett nytt larm (`Room._judge` ser larmet bara som att takten sänks, och 1 kan inte sänkas). Samma sak när telefonen ringer en andra
  gång i hytten. Fanns före utläggning 12. Förslag: anteckna larmets tid där spelet begär tid 1, och jämför den.

## Beslut som väntar på kaptenen

- **Omplaceringen** (A4, 2026-12-22, `docs/SERVER.md` § 3; ja från två nätadresser är beslutat och byggt samma dag): (1) den som begärt
  räknas som ett ja, för med tre kaptener går det annars aldrig; (2) "fullt överallt" är grannområdena, för överfarterna går bara dit (från Karibien bara till
  Firth of Clyde).

- **Missbruk som gränserna per adress inte stoppar** (A1, 2026-12-20, `docs/SERVER.md` § 3): många adresser (ett
  botnät, eller en spelare som byter nät) kan ta områdets 8 båtar, som hör till nycklarna så länge de lever (en adress
  eller ett IPv6-nät /48 själv bara 3 under en vecka, sedan granskningen av A1). Sedan 7.10 blir en båt vars nyckel
  inte kommit tillbaka på ett dygn ledig när havet är fullt; en angripare måste alltså in med varje nyckel varje dygn.
  Resten av vägen är en inloggning (personuppgifter: ett beslut). Takten som en kapten höll i tid 1 för alla är löst i A3 (2026-12-21).
- **Mot sabotage i spelet** (A3, 2026-12-21, `docs/SERVER.md` § 3): `hemkallade.json` håller ägarens hela SHA-256 i ett dygn, som områdets sparfil.

- **Händelseloggen och spärrarna** (A2, 2026-12-20, `docs/SERVER.md` § 3): (1) Det
  spelarna ser på ett nytt sätt: "spärrad från servern till den …" (tiden i spelarens egen klocka sedan UT1) och "servern tog er ur spelet: starpom har
  befälet"; ska skälet visas för den spärrade? (2) `sparka` håller ingen ute (en omladdad sida går in igen): ska den
  ge en kort spärr av sig själv? (3) `deploy/k114-admin` (systemd-run med
  tjänstens dynamiska användare) installerades för hand på servern 2026-12-21: är kommandot provat där?

- **Rensa arkiven från före SP1** (kaptenens beslut 2026-12-23), när versionen med SP1 och SP3 är ute: `ssh <administratören>@<servern> sudo k114-admin rensa-arkiv`
  visar filerna, och med `--ja` stryks texten. Filer som inte går att läsa nämns och rörs inte: titta på dem för hand.
- En båt nära havets slut (M5.4, 2026-12-20): den som går in nära slutet får en kortare patrull. Ska en båt få gå in så nära? Och en båt som slutat
  ersätts av en ny med samma namn, om namnet är ledigt (`inpassering.free_name`): rätt, eller nya namn?
- Epoken och sparandet (M5.5, 2026-12-20): när havets tid är slut börjar världen nu om som en ny epok (samma som vid
  en driftsättning som inte går att migrera), och den gamla kaptenen får en rad i loggen ("Staben har kallat hem alla
  båtar …" eller "Havets tid är slut …") vid nästa inträde, och menyn säger det före (5.6). Texterna och
  att havets slut räknas som epok är valda utan beslut. Kopiorna: 12, högst en i timmen, och 3 arkiverade epoker per
  område (~0,7 MB per fil med 8 båtar efter en timme): rätt, eller fler/färre? Ingen kopia lämnar servern.
- Epoken (7.8, 2026-12-22), valt utan beslut: de tre händelserna räknas med 30 min emellan; att en ensam kapten så kan tippa med tre båtar; och att
  samma nätadress är en kapten. (Gränserna själva, två kaptener eller tre händelser inom ett dygn, är beslutade: `docs/PLAN_EN_VARLD.md`.)
- `dygn` i överfartens meddelande (`server/overfarter.py`, `Crossings.message`): bara för sidor som laddades före V2. Ta bort
  fältet när V2 varit utlagt en utläggning.
- Haven direkt (H2, 2026-12-21), valt utan beslut: den som lämnar sin båt för ett annat hav kan inte ångra det, och båten går hem
  utan slutrapport. Menyns rad säger båtens namn,
  hav, klockan och slutrapportens mening, bara i webbläsaren (`k114.hamn`). Radio Moskva, fjärrskrivaren och hamnbilden står
  kvar i menyn.
- Överfarten (7.7, 2026-12-21), beslut som väntar: väntan vid kanten har ingen övre gräns (men sedan 7.10 ger en kapten som
  varit borta ett dygn sin plats).
- **Första utläggningen med provet** (U2, 2026-12-22): läs jobbet `prov` i `pages` och bekräfta att boten var inne och att
  hälsan sade att servern sparar. Provet är bara kört mot en lokal server och ett lokalt bygge.
- Lasten på servern med tolv kaptener (7.10, mätt på Macen, `docs/SERVER.md` § 6; `MemoryMax=1536M` sedan V4, läggs in för hand före
  utläggningen, och `CPUQuota=150%`): mät där när fler spelar (`systemctl show k114 -p MemoryPeak,CPUUsageNSec`).
- Sjökortet (SK1–SK4): prova på en riktig telefon (nyp och drag, från närmast till världskartan och tillbaka, Clyde med det streckade).
- Minnet i Clyde (7.10): ~400–440 MB med 8 kaptener mot ~160 i Karibien. Sjökortets fasta delar är egna objekt per båt och
  står i varje båts `remote.ChartItems`; delade mellan båtarna vore det en bråkdel. En inläsning av områdets fil i bitar
  sänker toppen när det öppnas (`sim/state.py` `_Loader` läser `src` också efter att objektet är fyllt, `key`).
- Helikopterns Mk 44 (`HeloDef.torpedo`) är av: med den förlorade ja-boten 6 av 8 i krig. Ska den på med en
  mildare regel (t.ex. två eko i rad, eller bara i krig-kort)?
- Snorkel: K-114 har ingen i spelet. Hade den riktiga 627A en (för dieselgeneratorerna)? I så fall kan det bli
  ett system (batteriet laddas på snorkeldjup när reaktorn står; hörs och syns), en order.

## Små brister i bilden

### Efter omprovet av rådens ordning (2026-12-23, frön 600–619, 654 h per sida)

- **Packisen, det som är kvar** (2026-12-25, 72 spel på 5 h): slingan med fixen är borta (13 ⇒ 0), vägarna upp 280 ⇒ 266. Kvar:
  - 27 gånger på 72 spel säger radion "djup 100" efter rapporten ur råken och fem minuter senare "stoppa här" för nästa sambandstid. `vak` bär inget djup, så regeln
    om tio minuter ser det inte. Att låta den gälla tar bort 16 av de 27 och kostar sambandstider (missade 38 ⇒ 54): kaptenens beslut.
  - Ungefär var sjätte väg upp bryts av att isen driver in under de fyra minuterna. Navigatören mäter inte isens drift och kan inte räkna på den.
