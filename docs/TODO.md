# K-114 – att göra

Konkreta öppna uppgifter: sådant som behöver köras om, provas, utredas eller beslutas. Idéer som
inte är beställda står i `docs/IDEER.md`. Uppdaterat 2026-12-25 (hela listan prövad mot koden, UT5). Ta bort det som blir gjort
och för in det i rätt dokument (CLAUDE.md, `docs/system/`, `kalibrering/README.md`).

## Köra om

- **Passens siffror ur Actions** (2026-12-23): `passet.py` spelade fröna 1–N i jobbet för frö N, så sammanslagningen räknade låga frön flera
  gånger. Rättat; andelarna i `kalibrering/README.md` ("De spelade passen") som mätts i Actions är vägda mot de låga fröna och ska
  mätas om efter rådens ordning. De som mätts lokalt berörs inte.

- **Den som är klar med sin del av ett gemensamt uppdrag när kamraten loggar ut får ingen order** (KM2, funnet 2026-12-25 i granskningen av BK2): `_coop_watch` räknar bara
  tiden borta för kamraten till den som har sin del kvar. Är din del klar och kamraten vilar med sin kvar står uppdraget som pågående, och staben ger dig inget nytt
  så länge han vilar. Rättat för dem som valt att segla ihop (`paret._company_in`), men inte för stabens egna par: det ändrar spelet för dem som spelar i dag. Rättningen är att
  alltid räkna båda (stryk villkoret `both`).
- **Stabens egna par får veta om en förlust i samma sekund** (KM2, funnet 2026-12-25 i rättningen av BK2): sänks den ena säger staben genast att den inte är med längre, och
  efter ett missat anfall letar spanaren vidare i upp till fyra timmar. För dem som valt att segla ihop väntar ordet i 15 min (`samarbete._coop_gone`), och spanaren ställs in. Gör
  samma sak för alla när KM2 rörs nästa gång.
- **Konvojen för två** (BK2, 2026-12-25): botarna löser den aldrig (`kalibrering/README.md`), så den ges bara åt två vana kaptener. Mät med en skjutande bot, som för de ensamma
  anfallen (UT6), innan den ges åt fler. (Avledningen går att lösa: verktygsboten 8 av 16.)
- **Färre rapporterade ubåtar i duellen efter rådens ändringar till utläggning 12?** (2026-12-25, 2e4b790 ⇒ 8e3905a7, Norska havet i krig): 71 ⇒ 63 av 128 (p 0,08), på 128 nya
  frön 70 ⇒ 67 (p 0,65). Inte visat och inte uteslutet. Mät 256 nya frön till (2256–2511, i Actions) innan någon letar orsaken bland d73e5613, 876de578 och 63158199.
- **Inbjudan genom en överfart, hela vägen** (BK3, 2026-12-26): provad i webbläsare från Nord-3 till Norska havet tills de två seglade ihop, men inte till den gemensamma ordern, och
  ordern att gå dit kommer sedan dess genast. Ta tiden igen, och prova en överfart genom två hav.
- **Mobilvyn på en riktig telefon** (MV1, 2026-12-23; provad bara i emulerad telefon): iPhone med Safari och helst en Android med
  Chrome. Tangentbordet mot orderfältet (också med förslagsraden), urtaget och hemstrecket stående och liggande, drag och
  nyp på sjökortet utan att sidan rullar, draget på gyrot, släckt skärm och bytt app i 10 s, 1 min och 10 min mitt i en
  jakt, byte mellan wifi och mobilnät, ljudet och talet efter släckt skärm, batteriet under en timme. Dessutom (MV2, MV3):
  draget i utsikten och i sonarn, skrivbordet i hytten, och ensamspelet: hur länge man väntar på ordern på mobilnät, om `kuba` går i 60× utan att
  släpa efter, och om telefonen stänger sidan när minnet tryter (emuleringen har datorns processor och minne, `web/README.md`).

- **Serverns last och trafik en vecka efter bytet** (M8.6, *den 27 december 2026 eller senare*; bytet lades ut
  2026-12-20): på servern `systemctl show k114 -p CPUUsageNSec,MemoryPeak,MemoryCurrent,IPIngressBytes,IPEgressBytes,
  ActiveEnterTimestamp` (`IPAccounting`; räknarna börjar om vid omstart, så räkna per dygn sedan starten), `/k114/halsa`
  och `/k114/omraden` några gånger om dagen, journalens fulla områden och tappade anslutningar. Efter utläggning 13 också `k114-admin last` (per hav, ST5). Skriv siffrorna i
  `docs/SERVER.md` § 6 ("Mätt efter bytet") och `docs/ANDRINGAR.md`, mot målet 8 båtar, ~½–¾ kärna och ~120 MB. Kräver
  din SSH: du gör det, eller jag på din uttryckliga order. Klientens storlek och starttid på Pages mättes om samtidigt
  med `cd web/client && node mat_pages.mjs`.

- **Bildjämförelsen av sig själv** (V4, 2026-12-20): jobbet `bilder` i `tester.yml` går bara när det begärs (`tests/ci.py bilder=1`; inte med `alla=1`). Att bilderna är gröna före en
  utläggning är ett villkor i `docs/KO.md` som någon måste minnas. Förslag: låt `alla=1` ta med dem (`tests/ci.py`, `tests/urval.py`), eller kör dem vid varje push.

- **Vraket under jakt** (`nav.suggest.wreck`; mätt 2026-12-25, 96 spel): rådet skadar inte, 6 båtar förlorade med det och 6 utan, jagade 34 % mot 35 % av tiden. Kvar: det kan
  komma några sekunder efter vakthavandes undanmanöver, och då gäller kaptenens ja vraket; och fyra gånger på en timme fast han sagt ja (clyde kris sänder 14).

- **Efter hopslagningen till utläggning 7** (2026-12-24):
  - Lasten på servern med alla fyra haven, medbåtarnas egna platser och passen samtidigt (`docs/SERVER.md` § 6): räknat 0,54 kärna på Macen, aldrig mätt i en körning.
  - `varld.py takt` med medbåtarnas platser i hav med många frånvarande: jagad tid och förluster är bara mätta i hav med lediga platser.
  - Backas utläggningen: `k114-backa` lägger tillbaka versionen och världen tillsammans (ST4), men **skripten är inte installerade på servern**: på kaptenens ord, med
    kommandona i `docs/SERVER.md` § 5, Bytet och backningen, före utläggning 13. Se efter nästa byte att `/opt/k114/lage` nämner kopian.
  - **Pythons version på servern:** `k114-deploy` tar sedan 2026-12-25 den som står i `.python-version` (3.12); förut tog den nyaste som fanns. Gäller när skripten är installerade, från nästa
    utläggning med ändrat paket. Se efter då: `/opt/k114/aktuell/.venv/bin/python -V`.
  - Bildprovet av världskartan ombord är ostadigt: 1 av 5 på en belastad Mac (och hyttens första körning). `pageshow` eller `online` väcker klienten,
    provets låtsasserver är tyst, och provets klocka går förbi `VAKNA_S`: "förbindelsen dog medan sidan vilade" står i loggraden på bilden.

- **Bjud in en kamrat, kvar efter slutgranskningen** (2026-12-26):
  - Den nya kamraten får inte det första uppdraget erbjudet när paret tar slut: frågan stryks när den kommer på tur medan de seglar ihop. Att bara låta den vänta räcker inte (prövat): staben
    ger genast en vanlig order när paret är slut, och med en sådan frågar starpom aldrig. `första uppdraget` går att säga själv, och klienten bör fråga vid nästa inloggning (läst, inte provat).
    Lösningen är att staben låter bli den vanliga ordern när frågan väntar, men inte håller tillbaka den gemensamma (`HarborOfficer.showing`).
  - Kallas kamraten hem först när han är på väg ligger mötet kvar tills båten är borta eller tiden är slut (högst sex timmar): bara när han går ombord prövas det (`may_go`),
    och när båda är inne i samma hav (`LEAVING`).
  - Startar servern om under resan sägs inget ombord om att mötet är glömt. Packningen kunde bära att resan gjordes på en inbjudan, så att staben säger det vid framkomsten.

- **Rensa arkiven från före SP1** (kaptenens beslut 2026-12-23), när versionen med SP1 och SP3 är ute: `ssh <administratören>@<servern> sudo k114-admin rensa-arkiv`
  visar filerna, och med `--ja` stryks texten. Filer som inte går att läsa nämns och rörs inte: titta på dem för hand.
- **`k114-admin` på servern** (A2): kommandot lades in för hand 2026-12-21, men det står ingenstans att det är provat där. Kör `k114-admin batar` nästa gång någon är inne på servern.
- **Lasten på servern med tolv kaptener** (7.10, mätt på Macen, `docs/SERVER.md` § 6; `MemoryMax=1536M` sedan V4, läggs in för hand före
  utläggningen, och `CPUQuota=150%`): mät där när fler spelar (`systemctl show k114 -p MemoryPeak,CPUUsageNSec`).
- **Radio Moskvas nya sändningar** (UT7, 2026-12-25): kör `web/spela_in_radio.py` på Macen, sedan `web/exportera.py`: tio nya sändningar (`sim/utbrottet.py`, `BROADCASTS`) är bara text. Undantagen för dem i
  `tests/test_menu_audio.py`, `test_krisdagar.py` och `test_webbljud.py` kan strykas efteråt.
- **`dygn` i överfartens meddelande** (`server/overfarter.py`, `Crossings.message`): bara för sidor som laddades före V2. V2 har
  varit ute i flera utläggningar, så fältet kan tas bort nu.
- **Slutproven som ändå faller** (ST3, 2026-12-25): räkna under de två utläggningar som följer på förkontrollen (`tests/forkontroll.py`) hur många
  slutprov som faller och på vad. Är något av det synligt på några sekunder hör det hemma där.

## Prova för hand (klienten)

- **Sjökortet på en riktig telefon** (SK1–SK4): nyp och drag, från närmast till världskartan och tillbaka, Clyde med det streckade. Samtidigt som mobilvyn ovan.
- **Ljudet ombord** (läckan, droppet, pumparna, reparationen): mätt och omvägt 2026-12-22 (L3), men ingen har lyssnat.
- **Livet i världen:** trålens fångst (`trawl.caught`, 0 gånger med botarna), kollisionen på periskopdjup och jagarens ramning.

## Utreda

- **En gammal order i ett gemensamt uppdrag prövas inte** (`WorldTheatre._stale`, UT6, 2026-12-26): den byts aldrig för den ena, så hörs den timmar sent kan konvojen vara borta. När
  den ges vet staben var anfallaren är, och den sänds genast på långvåg. Hur ofta den hörs sent är inte mätt.
- **Anfall på en annan båts rapport** räknar med hörhåll (`_meet`, 4 nm; medbåten 2 nm), också på ett mål som går ifrån båten. Bara lägets ålder prövas. Hur ofta det ger ett omöjligt
  anfall är inte mätt: `anfall_i_krig.py` har en enda kapten.
- **Provkörarens fynd** (`skytt.KNOWN`; `skytt.py haven`, `sok.py haven --larm`). Stryk raden i `KNOWN` när ett är rättat. Råden som krockade är genomgångna
  (utläggning 12, 2026-12-25, `docs/andringar/2026-12-25-radens-krockar.md`). Kvar:
  - Upp för rapporten några minuter efter att vakthavande tagit oss ned, eller efter sonars skikt för en avlägsen pingare (karibien krig ja 1, norska krig borta 1 och slump 1):
    plottets lösning är ny och åldras, och rapporten väntar bara 3 min efter jakt och radar (`SIGN_REPORT_S`). Rådet säger själv vad det bryter. Tio minuter är prövat och
    inte infört (`docs/andringar/2026-12-25-rapporten-efter-jakten.md`): se *Beslut som väntar på kaptenen*.
  - `radio.suggest.leave` och fem minuter senare upp för nästa fyr (fyrarna frö 22); `radio.clear` "inga hot nära längre" en halv minut efter nära pingar (linjen frö 11);
    `trim.heave` mot djup 25 medan radion sänder (duellen frö 6). Radions och trimmens filer.
  - Fler frön (21–28, alla fyra haven, 384 spel): 71 larm före rättelserna och 56 efter, mest i isen, och de flesta fanns redan före. Flytkabelns 40 m och en halv till två minuter
    senare vägen ned till 60 m för nästa post eller råk (nord3 fred och kris ja 28, sänder 25, slump 27; `nav.vak.search` är rättad, och `task_dive` ber inte om 60 m när vi redan
    är på väg djupare; kvar är `lead` och `task_dive` från kabelns djup). Kölarna tar oss
    ned och radion upp igen, och båten ligger sedan stilla (nord3 ja 22). Clyde: `radio.prewarn_vlf` och fyra minuter senare tillbaka till väntläget (stavfel 28).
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
- **Kanten under jakt** (2026-12-25): regel g låter i en fara `nav.suggest.area` gå före råden på nivå 3–5, men medan de har oss väntar rådet ändå på undanmanövern (regel a), och kursen bort
  från pingaren prövas mot kortets djup, inte mot havets kant. Läst i koden, inte sett i spel.
- **Vägen hem, utanför det snabba läget** (2026-12-24, `skytt.py haven skede=hem`, karibien frö 5): oraklet räknar starpoms "Verkställ" till fyra olika förslag på 40 s som en upprepning (`upprepar`, boten stavfel).
- **Städa de ryska replikerna** (2026-12-23): klienten läser inte längre `Report.speech`. Kvar är `RU_PHRASES` i varje station,
  `phrases.register_ru`, `russian.fallback` och böjningarna, testet som kräver en rysk fras per rapport, `Report.speech` i
  protokollet, och `tal ryska` i verkstaden. Ordlistan (`WORDS`, `ru()`), all rysk text och Radio Moskvas `ru` ska stå kvar.
- B-36 som hålls nere i världspatrullen (M3b 3.12): staben säger det nu högst en gång på sex timmar per båt. Kvar att pröva för hand: borde B-36 gå ifrån platsen
  där den hölls innan den snorklar igen?

- Loggboken efter en omladdad sida (M4.14): ordern och de senaste telegrammen kommer tillbaka (SM1, `sim/telegrammen.py`), resten inte. Hela
  loggboken hör ihop med att patrullens loggbok sparas (M5).

- **Tid 10 efter ett nytt larm** (granskat 2026-12-25): står båten redan i tid 1 och har kaptenen inte gett någon order på fem minuter gäller en annan
  kaptens tid 10 trots ett nytt larm (`Room._judge` ser larmet bara som att takten sänks, och 1 kan inte sänkas). Samma sak när telefonen ringer en andra
  gång i hytten. Fanns före utläggning 12. Förslag: anteckna larmets tid där spelet begär tid 1, och jämför den.

- **Minnestoppen när ett hav öppnas:** en inläsning av områdets fil i bitar sänker den (`sim/state.py` `_Loader` läser `src` också efter att
  objektet är fyllt, `key`).

- **Packisen, det som är kvar** (2026-12-25, 72 spel på 5 h): slingan med fixen är borta (13 ⇒ 0), vägarna upp 280 ⇒ 266. Kvar:
  - Ungefär var sjätte väg upp bryts av att isen driver in under de fyra minuterna. Navigatören mäter inte isens drift och kan inte räkna på den.

- **En kontakt som bara setts i periskopet hålls för alltid** (`ContactTrack.held`, 2026-12-26): bara sonar släpper kontakter. Anfallet och titterna mot en sådan konvoj tar nu
  slut, men den står kvar på kortet och räknas som ett hot i plottet (`threat_held`). Att släppa den ändrar radions väntan, rapporterna och bottenråden: mät i så fall först.
- **Kortet när staben väljer ett annat hav än klienten trodde** (UT3, UT9): då har klienten fel fil, och servern skickar hela kortet. Det går, men kostar minne i Clyde. Förslag:
  kortets namn för alla haven i `enter`.

- **Råden från slutgranskningen av utläggning 13** (2026-12-26, inte rättade strax före utläggningen):
  - Två pingar i samma sekund, från två okända jagare i närliggande bäring, kan byta plats i sonars minne (`_on_sound`): larmet om pingtakten kom då 70 s sent (`pingtakt.py`,
    karibien krig frö 2509, `sänder`, sett av AN2:s granskare). Förslag: para ihop dem på styrka och bäring tillsammans.
  - Botten föreslås medan staben frågat efter lägesrapporten (`rapport` i `order_tasks`) och inget annat uppdrag pågår: rapporten går då inte förrän båten lättat. Hur ofta är inte mätt.
  - Språnget mot en konvoj som sonar tappat får 30 minuter, inte de 60 som `ATTACK_BLIND_BASE_S` ger med känd baskurs: plottet stryker konvojen först (`plot.FORGET_S`). Ska det få
    60 måste plottet hålla den under anfallet; mät i så fall.

### Prövat: ta inte upp igen utan en ny idé

- **Större marginal under språngskiktet i djupråden** (AN3, 2026-12-26, ingen ändring): 15 och 20 meter i stället för 3 gav ingen vinst i Norska havet och Karibien; Clyde i krig är inte avgjort och mäts om
  ("Marginalen under skiktet i djupråden" i `kalibrering/README.md`). Skiktet hinner ibland förbi på kvällen, och då säger sonar till.
- **Uppdragsråd mellan två jaktlarm** (prövat 2026-12-25, ingen ändring): 13 av 3 382 uppdragsråd drogs undan av jakten på 552 timmar. Lät vi faran "hunted" hålla nivå 3–5 i
  åtta minuter till blev det 21, och 87 klara uppgifter mot 90 (96 spel, frön 11–16). Ta inte upp det igen utan en ny idé.
- **Målrapporten och det vanliga sambandet i duellen** (2026-12-25): går ja-boten upp för sambandstiden före rapporten om ubåten rapporterar den i 40 av 87 spel,
  annars i 37 av 41. Siffrorna 87 och 40 gick inte att återskapa ("Radion efter klockan" i `kalibrering/README.md`). Så var det också före
  rådens ordning (41 av 78, 46 av 50). Att låta sambandet vänta högst 15 min när plottet har en möjlig ubåt är prövat (UT8) och borttaget: 63 ⇒ 62 rapporterade av 128. Ta inte upp det igen utan en ny idé.
- **Starpom utloggad i ett anfall girar ofta** (`sim/stations/keep_off.py`, 2026-12-25, 36 spel à högst 2 timmar, frö 41–58, Karibien och Norska havet): 68 girar på minst
  90 grader på 66 timmar, en i timmen, sonars lyssning och plottets ben inräknade. Två ändringar prövade på samma frön, ingen rättad: tio minuter mellan hans girar (`TURN_S` 600) ger 69,
  och ett förbud att vända om i 40 minuter (`FLIP_S` 2400) ger 56 men mer tid inom 3 sjömil från eskorten (408 minuter mot 381) och 0,1 sjömil närmare i snitt.
  Pröva på nytt bara om det märks i spel.

## Beslut som väntar på kaptenen

Allt här fungerar som det är. Säger kaptenen inget händer inget.

- **Inloggning?** En ihärdig spelare med många nätadresser kan ta alla platser i ett hav genom att komma tillbaka varje dygn. Bara en inloggning stoppar det, och den kräver
  personuppgifter (`docs/SERVER.md` § 3).
  *Rekommendation:* vänta tills någon faktiskt gör så.
- **Helikopterns torped?** Den är avstängd (`HeloDef.torpedo`): med den på förlorade ja-boten 6 av 8 spel i krig.
  *Rekommendation:* låt den vara av.
- **Snorkel på K-114?** Den finns inte i spelet, och ingen har kontrollerat om den riktiga båten hade någon. Den skulle ladda batteriet när reaktorn står, och bli ett nytt system med en ny order.
  *Rekommendation:* bygg den inte.
- **Rapporten efter en jakt: vänta tio lugna minuter i stället för tre?** Prövat (UT10): det spelade roll i 3 av 84 spel och gav varken mer eller mindre jakt. Det tar bort några råd som
  strax avbryts, men kräver undantag för uppdrag med sluttid och för spaningen.
  *Rekommendation:* behåll tre minuter.
- **Ska en helikopter som pingar i närheten också hålla rapporten?** I dag gör den inte det: i ett spel gick båten upp medan helikoptern letade och ned igen 80 sekunder senare (karibien krig ja 212).
  *Rekommendation:* ja, men mät först att rapporterna ändå kommer fram.
- **Omplaceringen: ska den som begär omröstningen räknas som ett ja?** Så är det i dag. Annars går det aldrig med tre kaptener.
  *Rekommendation:* behåll.
- **Ska en spärrad spelare få se varför?** I dag ser han hur länge spärren gäller; skälet bara när servern själv spärrat.
  *Rekommendation:* nej, skälet är skrivet för den som sköter servern.
- **Ska `k114-admin sparka` hålla spelaren ute en stund?** I dag kan han ladda om sidan och gå in igen; `sparra` håller honom ute så länge man vill.
  *Rekommendation:* nej, två kommandon för två saker.
- **Får en ensam kapten ändra världens läge?** Tre händelser inom ett dygn räcker, två om den ena är en kärnladdning eller ett skott mot jagare som bara signalerat, med minst 30 minuter emellan, också från en och samma kapten med tre båtar efter varandra. Spelare på samma
  nät räknas som en kapten.
  *Rekommendation:* behåll, den som skjuter utan att vara angripen kallas hem och får vänta på en ny båt.
- **Får en kapten gå in när världen snart är slut?** I dag får han det, med en kortare patrull, och staben kallar hem honom med de andra.
  *Rekommendation:* ja, hellre en kort patrull än en stängd dörr.
- **Ska en båt som förlorats få en efterträdare med samma namn?** I dag får nästa båt namnet om det är ledigt.
  *Rekommendation:* behåll, namnen är få och kända.
- **Räcker säkerhetskopiorna?** Tolv per hav, högst en i timmen, och de tre senaste avslutade världarna. Alla ligger på samma server.
  *Rekommendation:* antalet räcker.

## Små brister i bilden

- Starpom i befälet säger "Trim föreslår trimma. Verkställ." fyra gånger på 43 s (`xo.accept`, Norska havet, OWN40 i `sparprov.py --fran f03f9bb6`, 2026-12-26). Ofarligt; inte utrett.
- Instrumentbandet: batteriets "80 % urladdning" (reaktorn stoppad) och backens fart på engelska ("BK 2.4 ▸ BK 4") klipps i sina spalter från 1440
  punkter. Så var det också före SM1. Länsmätaren blev synligt mindre av SM1: dess spalt är 89 punkter vid 1440, mot 123 när alla var lika breda.
