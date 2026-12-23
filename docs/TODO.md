# K-114 – att göra

Konkreta öppna uppgifter: sådant som behöver köras om, provas, utredas eller beslutas. Idéer som
inte är beställda står i `docs/IDEER.md`. Uppdaterat 2026-12-20. Ta bort det som blir gjort
och för in det i rätt dokument (CLAUDE.md, `docs/system/`, `kalibrering/README.md`).

## Köra om

- **Passens siffror ur Actions** (2026-12-23): `passet.py` spelade fröna 1–N i jobbet för frö N, så sammanslagningen räknade låga frön flera
  gånger. Rättat; andelarna i `kalibrering/README.md` ("De spelade passen") som mätts i Actions är vägda mot de låga fröna och ska
  mätas om efter rådens ordning. De som mätts lokalt berörs inte.

- **Radions råd efter en djuporder** (2026-12-23): kommer ordern att gå djupare sedan radions råd att lämna platsen skapats men innan
  det sagts, levereras rådet ändå med sitt eget, kanske grundare djup. Pröva det mot det beordrade djupet vid leveransen
  (`Game._suggestion_stale`).
- **Mobilvyn på en riktig telefon** (MV1, 2026-12-23; provad bara i emulerad telefon): iPhone med Safari och helst en Android med
  Chrome. Tangentbordet mot orderfältet (också med förslagsraden), urtaget och hemstrecket stående och liggande, drag och
  nyp på sjökortet utan att sidan rullar, draget på gyrot, släckt skärm och bytt app i 10 s, 1 min och 10 min mitt i en
  jakt, byte mellan wifi och mobilnät, ljudet och talet efter släckt skärm, batteriet under en timme. Dessutom (MV2, MV3):
  draget i utsikten och i sonarn, kortbordet, och ensamspelet: hur länge man väntar på ordern på mobilnät, om `kuba` går i 60× utan att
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

- **"Fören ligger an, föreslår back 2" när vi just lättat från botten** (`nav.suggest.unstick`, `_unstick_watch`; hittat 2026-12-22, inte
  rättat): kölen har kontakt några sekunder till, och navigatören tror att vi sitter fast. Med ja går båten akterut i 2 knop mitt under
  bomberna (Karibien, botkaptenen, frö 413). Samma 14 lägen med ja till botten: 5 förlorade med rådet och 3 utan. Gäller också spelare.
- **Vraket under jakt** (`nav.suggest.wreck`, `wreck_settle`): föreslås än när de har oss. Bara två förslag om att lägga sig vid vraket i
  mätningen 2026-12-22, så det är inte prövat om det skadar som den öppna botten gör.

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
  kalibrerat; jagaren hör slammret 1 av 233 gånger. Nivåerna oförändrade, CLAUDE.md säger det ärligt (H1 (7)).
- ~~Skadekontrollen (2026-11-25): för mycket larm i följd?~~ Ja, besvarat huvudlöst 2026-12-20 och rättat i H1 (1) och
  (5): länsningen med hysteres, skadorna ur ett mönster en replik, provdjupet en gång efteråt.
- ~~Ljudet ombord: läckan, droppet, pumparna, reparationen~~ Mätt och omvägt 2026-12-22 (L3, `kalibrering/README.md`, Hur ljuden
  låter i siffror): slagen drunknade under dropparna. Inte avlyssnat.
- Livet i världen: trålens fångst (`trawl.caught`, 0 gånger med botarna), kollisionen på periskopdjup och jagarens ramning. Regn, dimma och vrak är
  besvarade huvudlöst 2026-12-20 (glesa och lagom); helikopterns dopp tjatade och är rättat i H1 (6).

## Utreda

- **Provkörarens fynd** (VK1, 2026-12-23, `skytt.KNOWN`; `skytt.py haven`, `sok.py haven --larm`). Stryk raden i `KNOWN` när ett är rättat.
  - Råden drar åt var sitt håll, 125 par på 648 speltimmar (rådens ordning). När den är inne: stryk paren den rättar i
    `skytt.PAIRS` och mät om. Ett par som inte står där är ett nytt larm.
  - Båten blir liggande i fart 0: den ligger på botten, navigatören föreslår periskopdjup för en fix och båten lättar, radarn driver
    ned den till 60 m, och ingen föreslår fart (clyde krig ja frö 62 kl. 21.47 och 71 kl. 21.09; karibien krig ja frö 71 kl. 15.44).
  - `frakt`: titten i periskopet föreslås var femte minut fast sikten är 0,3 nm (karibien kris ja frö 13 och 21), och `sök`-kursen kommer
    en minut före lastens kurs åt andra hållet (frö 41, 42 och 23).
  - Bombad i smygfart eller stilla i fem minuter utan ett råd (clyde krig ja frö 1, 22.15–22.20).
  - Undanmanövern föreslår `djup 220` och `djup 250` där botten är 210 och 206 m (karibien fred borta frö 12, 17.12).
  - Posten (`bevakning`): staben räknar 5 nm från båtens sanna läge, radion 3,5 nm efter besticket. De är oense i upp till 20 min.
  - Väntläget, `sänd kort rapport` och plottets ben kommer tätt efter kaptenens nej.
  - Inträdet: en jagare 5–6 nm bort när ingen prövad plats uppfyller båda kraven (`entry.place`).
- **Städa de ryska replikerna** (2026-12-23): klienten läser inte längre `Report.speech`. Kvar är `RU_PHRASES` i varje station,
  `phrases.register_ru`, `russian.fallback` och böjningarna, testet som kräver en rysk fras per rapport, `Report.speech` i
  protokollet, och `tal ryska` i verkstaden. Ordlistan (`WORDS`, `ru()`), all rysk text och Radio Moskvas `ru` ska stå kvar.
- **Starpom lämnar befälet åt en utloggad kapten** (V6, 2026-12-20, `kalibrering/anslutningsprov.py`): när rummet låtit
  starpom ta befälet för en kapten som loggat ut (`Seat.hand_over`, `by=BY_ROOM`) och ett larm på nivån fara kommer
  (`starpom.alarm_level`, alla larm som inte står i `ALARM_LEVELS`: pingar nära, sjunkbomber …), kallar starpom
  kaptenen i högtalaren och lämnar över (`StarpomStation._wake` ⇒ `_arrive`, med `xo.handback` till ingen). Rummet
  tror att starpom för båten (`Seat.starpom`, platsen säger "starpom"), men båten har ingen som svarar på förslagen förrän
  vilan; kaptenen som kommer tillbaka får "Kapten, ni har befälet" (`xo.captain_has`) i stället för lägesrapporten.
  Provet med 6 botar i 2 h: 1–2 av ~18 återkomster från starpom eller vilan. Förslag: stationen vet att kaptenen loggat ut
  (överlämningen `BY_ROOM`) och väcker då inte (lampan och besluten inom mandatet som i sömnen), eller väcker bara en
  kapten som är ombord. Rör `sim/` (inte fingeravtrycket, bara rummen): kaptenens beslut.

- B-36 som hålls nere i världspatrullen (M3b 3.12): i två spel av 32 hölls den nere 7 gånger på ett dygn, och staben
  säger det varje gång. Pröva för hand om telegrammen blir tjat (en gång per nedhållning, eller bara den första på
  några timmar) och om B-36 borde gå ifrån platsen där den hölls innan den snorklar igen.

- Flerspelsklientens loggbok efter en omladdad sida (M4.14): bara ordern kommer tillbaka, för `hello` bär ingen
  historik och loggen bor i sidan. Minst telegrammen (`Knowledge.telegrams`, utan våra egna rapporter) kunde gå genom
  `GameView`; hela loggboken hör ihop med att patrullens loggbok sparas (M5).

- Övningsduellen (`sim/scenario/duell_ovning.py`): ordern ger det sanna avståndet och väderstrecket till den
  andra båten. Stabens startplats (`known_positions`, σ 1,5 nm per axel) kan ändå hamna nästan på oss, sett
  2026-12-17 som "0,3 sjömil ± 1,6". Navigatören föreslår då kurs mot vår egen position. Antingen dras felet så att
  platsen stämmer med ordern, eller så säger ordern också "osäkert". Vänta tills M2 (spara världen) är inne, eftersom
  den rör `sim/`.

## Beslut som väntar på kaptenen

- **Radio Moskva i radiohytten** (2026-12-23): bara menyns sex sändningar är inspelade. I radiohytten läser webbläsarens ryska
  röst, och utan en sådan hörs den svenska översättningen. Ska patrullens tolv sändningar (`sim/broadcasts.py`) också spelas in, så
  att alla hör dem? Tre har samma text som en inspelning i menyn. Inspelningarna görs med Milena, och Apples licens gäller
  personligt bruk (`web/README.md`, `spela_in_radio.py`).
- **Uppdraget ur menyn** (9.2, 2026-12-23): den som är ensam i ett hav ber om ett uppdrag i radion (`begär uppdrag spaning`), och
  alla får en order vid inträdet. Planen (M9) vill ha det också i menyn, under havet. Det är inte byggt: ett nytt val i menyn syns
  för spelarna, och menyn byggs om i molnet (KN2, KN3, MV1). Ska det in efter dem, eller räcker radion?
- **Omplaceringen** (A4, 2026-12-22, `docs/SERVER.md` § 3; ja från två nätadresser är beslutat och byggt samma dag): (1) den som begärt
  räknas som ett ja, för med tre kaptener går det annars aldrig; (2) orden `staben ja` och `staben nej` i
  stället för `ja` och `nej`; (3) "fullt överallt" är grannområdena, för överfarterna går bara dit (från Karibien bara till
  Firth of Clyde).

- **Missbruk som gränserna per adress inte stoppar** (A1, 2026-12-20, `docs/SERVER.md` § 3): många adresser (ett
  botnät, eller en spelare som byter nät) kan ta områdets 8 båtar, som hör till nycklarna så länge de lever (en adress
  eller ett IPv6-nät /48 själv bara 3 under en vecka, sedan granskningen av A1). Sedan 7.10 blir en båt vars nyckel
  inte kommit tillbaka på ett dygn ledig när havet är fullt; en angripare måste alltså in med varje nyckel varje dygn.
  Resten av vägen är en inloggning (personuppgifter: ett beslut). Takten som en kapten höll i tid 1 för alla är löst i A3 (2026-12-21).
- **Mot sabotage i spelet** (A3, 2026-12-21, `docs/SERVER.md` § 3): (1) det spelarna ser på ett nytt sätt: «hemkallad
  till Poljarnyj … tidigast … (UTC)», «spärrad … : två egna båtar sänkta på ett dygn» och «ingen order och ingen tangent
  på 20 minuter …», i UTC som A2:s spärr: lokal tid i klienten i stället? (2) Takten: när en kapten lyfts till tid 5
  (eller inte räknas för att han inte gett order) säger inget honom varför havet går fortare än han bett om; en rad i
  loggen eller i platsraden? (3) En kapten som sover i hytten (starpom har befälet) och inte rör något på 20 min tas
  också till menyn, och väcks då inte av telefonen; ska den som sover undantas? (Han håller inte takten: han räknas
  inte efter 5 min utan order.) (4) `hemkallade.json` håller ägarens hela SHA-256 i ett dygn, som områdets sparfil.

- **Händelseloggen och spärrarna** (A2, 2026-12-20, `docs/SERVER.md` § 3): (1) loggen knyter spelarnyckelns hash till
  adressens hash, och raderna står kvar tills rotationen tar dem (2 MB per fil, fem gamla, ingen tidsgräns): räcker
  det, eller ska raderna gallras efter en tid (t.ex. 30 dygn) och det skrivas i `docs/FLERSPEL.md` § 4? (2) Det
  spelarna ser på ett nytt sätt: "spärrad från servern till den … (UTC)" och "servern tog er ur spelet: starpom har
  befälet"; ska skälet visas för den spärrade? (3) `sparka` håller ingen ute (en omladdad sida går in igen): ska den
  ge en kort spärr av sig själv? (4) `deploy/k114-admin` (systemd-run med
  tjänstens dynamiska användare) installerades för hand på servern 2026-12-21: är kommandot provat där?

- **Spelarnas text i områdets sparfil** (V3, 2026-12-20): journalen (`Room.journal`, högst 50 000 rader) håller varje
  order som kaptenen skrev, ordagrant (upp till 200 tecken, också text som inte är en order), och `fel` sparar
  kaptenens text. Det står i huvudfilen, kopiorna, `fel/` och epokens arkiv, knutet till båten och genom ägaren till
  nyckelns SHA-256. Får spelarnas egen text sparas på servern, och hur länge? Vägar: godkänn (och skriv det i
  `docs/FLERSPEL.md` § 4 och `docs/SERVER.md`), eller begränsa: bara order som går att tolka i journalen, `fel`-texten
  kortad eller utan, journalen bort ur arkiverade epoker. Uppspelningen behöver orderna som de skrevs (en order som
  inte förstods ger också en rapport).
- Flerspel via en Hetzner-server (`docs/FLERSPEL.md`): vilken väg, delad båt eller båt mot båt, och ska
  steg 1 (gränssnittets protokoll, utan nät) göras ändå? Flera ubåtar i samma hav (`docs/FLERA_UBATAR.md`):
  läge A (samma hav, egna order) eller B (övningsduell) först, och tiden som rummets lägsta önskan?
  En bestående gemensam värld i stället för scenarierna (`docs/VARLDEN.md`): sparas båten (krockar med
  avslaget tjänsteblad), finns en egen värld lokalt som reserv, och ska steg 3–4 där (spara världen, Norska
  havet som värld för en båt) provas före nätet?

- Världens båt och nyckeln (M5.2, 2026-12-20): ska nyckeln gå att flytta till en annan webbläsare (visa den och klistra
  in), eller räcker det att den följer webbläsaren? (Hur länge båten hör till en nyckel som inte kommer tillbaka är
  beslutat i 7.10: ett dygn i ett fullt hav.)
- Tiden i världens hytt (M5.3, 2026-12-20): planens beslut 5 säger "tak 10×, hytten och sömnen i 60× bara lokalt",
  men `VARLDEN.md` § 2 och 5.3 säger 1–60× med en ombord. Byggt: ensam i området går sömnen och mässen i 60× också på
  servern (havet väntar ändå på den enda båten); sedan 5.4 högst 10× med mer än en båt i havet. Gäller det, eller ska
  servern ha 10× också för den som är ensam?
- Havets egen tid (M5.4 rättat, 2026-12-20): patrullen räknas nu från båtens inträde (hemkallelsen efter 48 h, tiden
  ute efter 60 h), och havet har en egen tid, 7 dygn (`varld.SEA_S`, valt utan beslut), då det slutar för alla och
  börjar om; den som går in nära slutet får en kortare patrull (hemkallelsen 12 h före havets slut), och sluttexten är
  `patrol_end` som för båtens egen tid. Sedan 7.8 är havets slut epokens (15 dygn, eller en vecka efter ett tidigare
  krig). Ska en båt få gå in så nära slutet? En båt som slutat ersätts av en ny med samma namn (K-119 igen): rätt, eller nya namn?
- Epoken och sparandet (M5.5, 2026-12-20): när havets tid är slut börjar världen nu om som en ny epok (samma som vid
  en driftsättning som inte går att migrera), och den gamla kaptenen får en rad i loggen ("Staben har kallat hem alla
  båtar …" eller "Havets tid är slut …") vid nästa inträde, och menyn säger det före (5.6). Texterna och
  att havets slut räknas som epok är valda utan beslut. Kopiorna: 12, högst en i timmen, och 3 arkiverade epoker per
  område (~0,7 MB per fil med 8 båtar efter en timme): rätt, eller fler/färre? Ingen kopia lämnar servern.
- Epoken (7.8, 2026-12-22), valt utan beslut: gränserna för att tippa (två kaptener, eller tre händelser med 30 min emellan inom ett dygn);
  att en ensam kapten så kan tippa med tre båtar; och att samma nätadress är en kapten. (Haven följs åt, självförsvar är
  ingen händelse och kärnladdningen avslutar bara skyttens patrull sedan V1, `docs/PLAN_EN_VARLD.md`.)
- `dygn` i överfartens meddelande (`server/overfarter.py`, `Crossings.message`): bara för sidor som laddades före V2. Ta bort
  fältet när V2 varit utlagt en utläggning.
- Världen i menyn (M5.6, 2026-12-20): raden "Världen – norr om Kuba" först i flerspelet, med en beskrivning och
  läget ur servern (epoken, havets dygn och datum, att världen börjar om, kaptenerna inne just nu, fullt), och om
  spelarens förra värld har slutat (webbläsaren minns epoken). Texterna är valda utan beslut, och antalet kaptener inne
  syns nu före inträdet (i spelet syntes det redan på platsraden): rätt, eller ska menyn inte säga hur många som spelar?
- Haven direkt (H2, 2026-12-21), valt utan beslut: den som lämnar sin båt för ett annat hav kan inte ångra det, och båten går hem
  utan slutrapport. Menyns rad säger båtens namn,
  hav, klockan och slutrapportens mening, bara i webbläsaren (`k114.hamn`). Radio Moskva, fjärrskrivaren och hamnbilden står
  kvar i menyn.
- Överfarten (7.7, 2026-12-21), beslut som väntar: väntan vid kanten har ingen övre gräns (men sedan 7.10 ger en kapten som
  varit borta ett dygn sin plats).
- Menyn och ett hav fullt av frånvarande (7.10, 2026-12-22): menyn räknar kaptenerna som är inne. Hör alla åtta båtarna till
  kaptener som varit borta kortare än ett dygn visar den "0 av 8", och en ny kapten får "området är fullt". Ska menyn säga det
  före (servern vet när en plats tidigast blir ledig, `Area.place_from`)?
- **Första utläggningen med provet** (U2, 2026-12-22): läs jobbet `prov` i `pages` och bekräfta att boten var inne och att
  hälsan sade att servern sparar. Provet är bara kört mot en lokal server och ett lokalt bygge.
- Menyns bilder för Linux (`meny-morka`, `meny-ljusa`, `meny-inledning`) saknas sedan 7.6: `tests/ci.py bilder=1` gör
  dem, och de läggs i `web/client/bilder/referens/linux/`.
- Lasten på servern med tolv kaptener (7.10, mätt på Macen, `docs/SERVER.md` § 6; `MemoryMax=1536M` sedan V4, läggs in för hand före
  utläggningen, och `CPUQuota=150%`): mät där när fler spelar (`systemctl show k114 -p MemoryPeak,CPUUsageNSec`).
- Minnet i Clyde (7.10): ~400–440 MB med 8 kaptener mot ~160 i Karibien. Sjökortets fasta delar är egna objekt per båt och
  står i varje båts `remote.ChartItems`; delade mellan båtarna vore det en bråkdel. En inläsning av områdets fil i bitar
  sänker toppen när det öppnas (`sim/state.py` `_Loader` läser `src` också efter att objektet är fyllt, `key`).
- Helikopterns Mk 44 (`HeloDef.torpedo`) är av: med den förlorade ja-boten 6 av 8 i krig. Ska den på med en
  mildare regel (t.ex. två eko i rad, eller bara i krig-kort)?
- Snorkel: K-114 har ingen i spelet. Hade den riktiga 627A en (för dieselgeneratorerna)? I så fall kan det bli
  ett system (batteriet laddas på snorkeldjup när reaktorn står; hörs och syns), en order.

## Små brister i bilden

Inget just nu.
