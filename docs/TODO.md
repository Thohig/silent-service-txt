# K-114 – att göra

Konkreta öppna uppgifter: sådant som behöver köras om, provas, utredas eller beslutas. Idéer som
inte är beställda står i `docs/IDEER.md`. Uppdaterat 2026-12-25 (hela listan prövad mot koden, UT5). Ta bort det som blir gjort
och för in det i rätt dokument (CLAUDE.md, `docs/system/`, `kalibrering/README.md`).

## Köra om

- **De schemalagda körningarna är stoppade** (kaptenens ord 2026-12-31; vad de visade: `docs/andringar/2026-12-31-schemalagda-korningar-stoppade.md`). `provkorare` och `kalibrering` är avstängda
  i GitHub, så provköraren går inte heller på pull requests eller för hand där (`matning_ci.py haven` går som förut). Nattschemat i `tester.yml` är bortkommenterat och slutar gälla först när det nått main.
  Slå på: Actions › flödet › Enable workflow för de två, och ta bort `#` i `tester.yml` och ändra tillbaka raden i `tests/test_urval.py`.
- **Provkörarens två sista nätter, det som inte stod här förut** (frö 364 och 365 på `f837fe85`; inget är utrett):
  - `sonar.suggest.slow` (fart 4) och två till tre minuter senare `sonar.baffles.clear` med den gamla farten: spanaren norska krig framme vila 364 (OWN38 kl. 20.36.49, 13 ⇒ 4 ⇒ 13) och råken nord3 krig
    råd och svar hytten 365 (OWN25, 8 ⇒ 4 ⇒ 8). Kom båda nätterna, så börja här. Pröva om det är sonars avsedda lyssning akterut (då hör det hemma i `orakel.PLANNED`) eller två råd som inte vet om varandra.
  - Vraket fyra gånger på 59 minuter fast kaptenen sagt ja, båda nätterna: fyrar clyde fred svar vila 364 (OWN14 kl. 22.06.43) och jagad karibien krig råd vila 365 (OWN2 kl. 17.01.22). Samma som *Vraket under jakt* nedan.
  - Radions "Vi avbryter dykningen undan radarn" två minuter efter vakthavandes djup 90: frakt karibien kris svar vila 365 (OWN2 kl. 07.32.23), fem sekunder efter radions eget "Sambandet får vänta, det finns flyg nära".
  - Jagare utan råd på 61 s: linjen karibien krig framme vila 364 (OWN kl. 17.41.11, djup 28, fart 7, inte jagade).
- **`test/kamrat.test.ts` lämnar en timer efter sig** (natten 2026-12-30): alla 915 test gick igenom, men `Startmeny.rita` (`meny.ts:842`, ur timern på rad 821) ritade efter att testet stängt sidan, "document is not defined",
  och `npm run check` föll. Grönt natten efter på samma commit. Stoppa menyns timer när testet är klart.
- **`e2e/flytt.spec.ts:23` i WebKit** (natten 2026-12-25): uppdraget ur adressen startade inte på tre minuter, två försök i rad. Grönt alla nätter sedan dess; titta om det kommer igen.
- **Referensbilderna med ett vattenfall** (SB1, 2026-12-27): bruset ändrar sonar-, instrument-, översikts- och kontaktbilderna och telefonens. Före utläggning 18: `tests/ci.py bilder=1`,
  se igenom `web/client/bilder-ci/nya/` och lägg dem i `bilder/referens/linux/`. Klientens Playwright-prov är inte heller körda med bruset.
- **Passens siffror ur Actions** (2026-12-23): `passet.py` spelade fröna 1–N i jobbet för frö N, så sammanslagningen räknade låga frön flera
  gånger. Rättat; andelarna i `kalibrering/README.md` ("De spelade passen") som mätts i Actions är vägda mot de låga fröna och ska
  mätas om efter rådens ordning. De som mätts lokalt berörs inte.

- **Navigatörens fix flyttar inte de gamla bäringarna** (2026-12-27): `BearingObs.own_x/own_y` behåller läget från före fixen, så ett hopp (norska krig frö 9: 0,61 nm) läses som att vi flyttat oss,
  och plottet får goda och säkra lösningar som är fel, oftast för långt bort. Flytta lägena med rättelsen eller börja om från fixen; pröva hur rättelsen ska fördelas bakåt.
- **"Fler skador" säger inte var läckan är** (granskningen 2026-12-28): haverilarmet säger "Vatteninträngning i sjunde", raden bara "Vatteninträngning, skotten stängda", och
  när den samlar två avdelningar (Clyde krig frö 30: "vid sjätte och nionde") vet kaptenen inte var vattnet kommer in förrän inspektionen, upp till en minut senare. Sedan haverilarmet
  ropas en gång per anfall bär raden fler läckor. Lägg läckornas avdelningar i `damage.more` (`EngineeringStation._say_damage_batch`) och säg dem; frasen finns på svenska, engelska och ryska.
- **En läcka efter den tredje "Fler skador" i minuten väntar** (2026-12-29): raden ropas högst tre gånger i minuten (`DAMAGE_MORE_PER_S`), så en läcka strax efter den tredje kan vänta upp till 47 s tills den sägs (45 s av regeln och besättningens 0–2 s; förut 13–14 s).
  Sett en gång (Clyde krig frö 1: 15 s); inget av 30 andra spel hade fyra rader inom 65 s, och i motgranskningens 88 nya spel (Clyde och Karibien i krig, jagad med nej-boten,
  frö 100–135 och 200–213) höll regeln aldrig en rad. Vanliga botspel räcker alltså inte: mät med tätare anfall eller en konstruerad anfallsserie hur ofta det sker, och pröva om
  läckans avdelning då ska sägas för sig. Rytmen under ihållande beskjutning är ojämn (en läcka var 5:e s i 5 min: rader 14, 24, 33, 78, 89, 99, 143 … s, alltså tre med 10 s
  mellan och sedan cirka 44 s tystnad); ett jämnare tak, 20–25 s mellan raderna efter den andra, ger samma tre i minuten med en värsta väntan på 20–25 s. Ett val, inget fel.
- **Skadorna som samlats när båten sänks sägs aldrig** (granskningen 2026-12-28): jagad med nej-boten frö 40–63: 231 sagda av 270 sanna, alla 24 båtarna förlorade; Clyde krig frö 20, 29
  och 30: 5 osagda i tre förlorade båtar. Lika före och efter haverilarmets rättning. Pröva om slutrapportens rad Skador ska räkna dem (`Logbook`), eller om raden ska sägas före slutet.
  Sedan tre-i-minuten-regeln (2026-12-29) är fönstret längre för den fjärde raden: upp till 47 s mot cirka 13 (konstruerat: läcka 31 s efter haverilarmet och sänkt 39 s senare
  är osagd nu, sagd förut). I motgranskningens 88 spel var 15 skador osagda, alla i förlorade båtar; de fyra som öppnades kom 1–8 s efter det sista haverilarmet och beror inte
  på regeln, de åtta i jagad är inte öppnade.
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
  - Efter utläggning 15 (`docs/SERVER.md` § 5, steg 4): att `/opt/k114/lage` nämner kopian av världen, att `/opt/k114/kopior` har en fil, och att servern gått över till
    Python 3.12 (`/opt/k114/aktuell/.venv/bin/python -V`). Skripten installerades 2026-12-26.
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
- **`dygn` i överfartens meddelande** (`server/overfarter.py`, `Crossings.message`): bara för sidor som laddades före V2. V2 har
  varit ute i flera utläggningar, så fältet kan tas bort nu.
- **Slutproven som ändå faller** (ST3, 2026-12-25): räkna under de två utläggningar som följer på förkontrollen (`tests/forkontroll.py`) hur många
  slutprov som faller och på vad. Är något av det synligt på några sekunder hör det hemma där.

## Prova för hand (klienten)

- **Sjökortet på en riktig telefon** (SK1–SK4): nyp och drag, från närmast till världskartan och tillbaka, Clyde med det streckade. Samtidigt som mobilvyn ovan.
- **Ljudet ombord** (läckan, droppet, pumparna, reparationen): mätt och omvägt 2026-12-22 (L3), men ingen har lyssnat.
- **Livet i världen:** trålens fångst (`trawl.caught`, 0 gånger med botarna), kollisionen på periskopdjup och jagarens ramning.

## Utreda

- **Stympat telegram med en fara som inget spärrar** (granskningen av larm-362, 2026-12-28): med ekot, radarn eller ett nära fartyg (`Game.danger_now` "echo", "radar", "ship"), utan jakt
  och utan ett följt råd inom tio minuter, föreslår radion fortfarande djup 40 och fart 3 (Karibien kris frö 106: två jagare "mycket starka, genom skrovet" och sonobojar; krig frö 102: radar;
  kris 101, 103: nära fartyg). Det följer Rådens ordning (faran har inga `blocks`), och i frö 106 drogs förslaget tillbaka tre minuter senare när jakten började. Ska beskedet sägas utan råd då också?
  Det vore en ny regel för just det här rådet (`_garbled_yields`), inte rådens ordning: pröva i spel vad ja-boten förlorar på att gå upp till 40 m under pingarna innan något ändras.
- **Det stympade telegrammets test under verklig jakt** (samma granskning): `tests/test_radio_vlf.py` bygger faran med en påhittad `Concern` på radions egen `concerns` och de följda råden
  direkt i `Game.followed`/`lately`. Den verkliga jakten (med vakthavandes veto, `HUNTED_UP_DEPTH`) och ett följt jaktråd i ett spelat världshav täcks inte av något test, bara av de riktade
  spelen i `docs/andringar/2026-12-28-stympat-under-fara.md`. Ett långsamt test i ett världshav (Karibien kris, ett frö med jakt vid en sambandstid) vore det rätta.

- **Ned för patrullbåten på 4,4 sjömil och upp igen tio minuter senare** (larm-362, 2026-12-29; inget larm i oraklet): vakthavandes gräns för ett örlogsfartyg vid
  ankarplatsen är 5 sjömil (`RADIO_SAFE_NM`) så länge vi är mer än 3,5 sjömil från platsen och 3 (`PHOTO_SAFE_NM`) innanför (`_ship_at_the_anchorage`,
  `_photo_soon`). Karibien fred frö 362, övergången foto framme vila: "S-5 är nära. Föreslår djup 60" med patrullbåten på 4,4 sjömil (17.07.33), och tio
  minuter senare periskopdjup igen (fixen, sedan bilderna), med patrullbåten kvar i nästa svep ("Örlogsfartyg: S-5"). Före rättningen var den då 3,6 sjömil bort. Förut dolde sonars råd om skiktet det (rättat,
  `docs/andringar/2026-12-28-skiktet-vantar-pa-fotograferingen.md`). Att utreda: ska den som redan är uppe för titten ha gränsen 3 sjömil hela vägen in
  (som `FREIGHT_STAY_NM` för fraktfartyget)? Mät förlorade båtar i krig och kris före ett byte.
- **Övergångarna vila och ut går inte att spela om lika** (samma mätning): "foto karibien fred framme vila" frö 8 och "fyrar clyde fred framme ut" frö 1
  (`overgangar.run`, `PYTHONHASHSEED=0`, på en Mac) gav tre olika följder av rapporter på tre körningar, två av dem med samma kod; stammarna var lika.
  Före/efter-jämförelser av enstaka övergångar säger därför mindre än de ser ut att göra. Att utreda: vad i utloggningen eller vilan som inte följer fröet.
- **"Vi avbryter smygandet" utan skäl på väg mot fraktfartyget** (granskningen av larm-362, 2026-12-29; nytt, inte i `skytt.KNOWN`): `råd_vänds` på `eng.suggest.creep`
  (drivning turbine ⇒ electric) och 8 min senare `off.suggest.freight_course` "kurs 106, turbin, fart 6" med `change.why` None, så oraklet ser inget skäl (`sim/stations/freighter.py`).
  Karibien fred stavfel frö 8, 15:14:02, fraktuppdraget givet med `skytt.offer` efter 20 min och oraklet startat därefter (inte provkörarens par): "Vi avbryter smygandet. Fraktfartyget
  är S-2 cirka 3,3 sjömil bort i bäring 045. Föreslår kurs 106, fart 6, så möter vi det." (smygmotorn följd 520 s tidigare). Samma ord utan larm i frö 2 (14:57:32, 118 s efter
  smygmotorn), och "Vi ändrar farten vi höll" efter kavitationsrådet i frö 8 (14:47:34). Felet fanns före 74e3cfa2 (ingen lyssningsgir var följd). Att utreda: är farten 6 med
  turbin värd att bryta smygandet 3 sjömil från fartyget, och ska rådet i så fall säga varför (`change.why`) eller hålla sig till elmotorns fart?
- **Flyktfarten kommer tillbaka efter lyssningen akterut, och sonar ber om fart 4 tio minuter senare** (sett vid rättningen av `låg_fart_kvar`, 2026-12-29,
  `docs/andringar/2026-12-28-farten-efter-flytkabeln.md`; gammalt beteende, inget larm): efter en jakt står vakthavandes 13–16 knop kvar, sonar lyssnar akterut och ber sedan om
  "fart 13 igen" (`baffles._back_speed`: farten före giren), och tio minuter senare säger samma station "Vi hör dåligt i 13 knop. Föreslår fart 4" (`_suggest_slow`). Svansen krig ja
  frö 6 (22:16:34 och 22:26:57), jagad krig ja frö 17 (fart 7 16:26:05 och 16:39:48, fart 4 16:50:12). Att utreda: ska farten tillbaka vara högst den sonar hör i när farten före
  giren var en flyktfart?
- **Farten efter lyssningen med flytkabeln ute: två vägar kvar där den inte kommer tillbaka** (granskningen av `låg_fart_kvar`, 2026-12-29,
  `docs/andringar/2026-12-28-farten-efter-flytkabeln.md`; båda i världen, sedda i sonder mot `baffles.py`, inte i spel):
  1. *Ja inom fem sekunder.* Följs radions "fart 3" FÖRE sonars "Akterut är tomt. Föreslår kurs 000 och fart 3 igen" (i jagad frö 17 kom den efter), antecknas den låga farten
     (`_back_low`) först när `_back_again` körts en gång, var femte sekund. Ett ja dessförinnan byter radions post på fartaxeln bland de följda mot `sonar.baffles.clear`
     (`Game.follow`), `_still_slow` ger False och påminnelsen stryks: 3 knop kvar. Botarna svarar efter 20 s och når det inte, en människa kan. Ja efter 3 s: ingen fart tillbaka;
     efter 8 s: "fart 7". Rättning att pröva: anteckna `_back_low` i samma stund som påminnelsen sätts i `_clear_listen` (tre ställen).
  2. *Den övergivna giren.* Tar kaptenen en annan kurs under lyssningen medan radions "fart 3" står, frågar `_clear_listen` `round(st.ordered_speed) == CLEAR_KN` och inte
     `_still_slow`: varken "fart 7" eller någon påminnelse (i fart 4 kommer "Vi lyssnar inte akterut längre. Föreslår fart 7 igen"). Med kabeln ännu ute ska det i så fall bli
     en påminnelse, inte farten genast.
- **Följden lyssning akterut och sedan kursen mot fraktfartyget är tunt prövad** (samma granskning, `docs/andringar/2026-12-28-efter-lyssningen-akterut.md`): den är sällsynt, ett
  spel av 62 på nya frön nådde den (karibien fred stavfel frö 21, 15:05:02, rätt och utan larm), utöver de två larmspelen. I kris är den inte prövad alls efter staben: fraktuppdraget
  gick inte att ge med `skytt.offer` på tre timmar i 8 spel av 8 (frö 6–9, ja och slump). Varför det inte går att ge där är inte utrett.
- **Två kanter i väntan på giren mot en tappad kontakt** (motgranskningen 2026-12-29, `docs/andringar/2026-12-29-tappad-akterut-och-fraktfartyget.md`; lästa i koden, inte
  sedda i spel): (1) hörs kontakten igen och tappas inom de tjugo sekunder sonar samlar raden sägs ingenting (`SonarRoom.update`, "hörd igen och tappad innan det sagts"), men
  `freighter._heard_since` räknar bäringen som hörd, så kursen mot fraktfartyget kan komma utan besked, och oraklet larmar då `råd_vänds` med rätta. Att skilja det från "sagd och
  sedan tappad" kräver att sonar minns vad den sagt (ett nytt fält, och en migrering). (2) Hör kontakten till en känd konvoj och bara en del av konvojen hörs igen säger sonar
  "Vi hör N av M" (`sonar.convoy.count`), högst var `CONVOY_SAY_S`, eller ingenting: oraklets `HEARD_AGAIN` räknar bara "Konvojen hörs igen". Fraktuppdraget och en konvoj i
  samma hav är inte sett.
- **Tre små saker till i samma väntan** (motgranskningen 2026-12-29, lästa i koden, inte spelade; de två första är falsklarm i oraklet, inga gömda fel): (1) oraklet minns
  bara sonars senaste gir mot en tappad kontakt (`HavsOrakel.lost_astern`). Ber sonar om en gir mot en annan kontakt medan den första är följd (nyckeln är per kontakt, så det
  går 30 s senare) pekar minnet på den nya, och den rätta följden mot fraktfartyget larmar `råd_vänds`. (2) Stryker plottet kontakten mitt i väntan släpps kursen genast
  (avsett, `freighter._heard_since`; spelets halva tvingad), men oraklet får inget besked och larmar. (3) `freight_course_due()` svarar ja under hela väntan, så plottets nästa
  ben, navigatörens sökben och sonars väg tillbaka hålls i upp till tio minuter för ett råd som inte kommer strax. Troligen ofarligt; räkna in `_sonar_listens` där om namnet ska stämma.
- **Anfallsordern när målet är tvärs: fyra anteckningar** (motgranskningen 2026-12-29 av `docs/andringar/2026-12-29-anfallet-nar-malet-ar-tvars.md`; egna skript, inget sett som
  fel i ett helt spel). (1) *Anfallet pågår kortare i luckan:* `_attack_pass_t` sätts med negativt `along`, så `attack_pending()` gäller 300 s minus tiden sedan målet var
  tvärs: i 16 knop upp till 67 s kortare, och mot ett mål i 1 knop 0,29 nm förbi tvärs är det falskt redan när "tvärs nu" sägs. Följden är liten (radion, stridslarmets håll
  och bottenrådet släpper tidigare). En rad rättar: `max(0, along)` till passeringstiden. Testet prövar bara 12 knop. (2) *"Tvärs nu" nästan i kölvattnet:* villkoret har ingen
  nedre gräns åt sidan, så 0,3 nm från vägen och 0,15 nm bakom (målet cirka 27° akter om tvärs) ger "vi är i skjutläge … 0,3 sjömil om babord"; närmare vägen är det ett
  akterskott. Samma brist finns sedan förut i det vanliga skjutläget (tvärs inom 8 min, valfritt litet avstånd från vägen). Vinkeln är räknad, inte prövad med skott; 1,2–2,5 nm
  från vägen är målet högst 7–14° akter om tvärs. (3) *Den korta framryckningen föll bort när vi är snabbare än målet:* en order i luckan mot ett mål i 6 knop med oss i fart 14
  gav förut "framme om 6 minuter i 14 knop", mot mål i 1–5 knop "framme om 16 minuter i 3 knop" eller "Föreslår fart 4/6"; nu "tvärs nu" och styruppdraget slutar. Beskedet är sant
  och kaptenen kan skjuta, men navigatören styr inte närmare. (4) *Jakt ikapp långt efter passagen utan känd baskurs:* "passerat" kräver baskurs eller mindre än 3 nm, så en ny
  order 18 minuter efter "tvärs nu" gav "I 4 knop hinner vi inte. I 14 knop är vi i skjutläge om 53 minuter, kurs 056. Det kräver turbinen." (anfall norska krig frö 370,
  t=8643). Äldre än rättningen, och inte fallet i ändringsfilens Kvar (mer än 2,5 nm från vägen). Inget larm, för turbinfarten föreslås inte som ja-order.
- **Luckor i "sonar söker inte upp en som haft oss"** (2026-12-29, `docs/andringar/2026-12-29-sonar-soker-inte-upp-en-som-haft-oss.md`; lästa i koden och i fyndets
  spel, ingen är mätt): giren mot en kontakt som tappats akterut (`baffles._astern_lost_watch`) ges inte för en kontakt sonar sagt har oss (`SonarRoom.hunting_pingers`).
  Det som står kvar: (1) *Pingaren utan namn.* Beteckningen följer med pingen bara medan maskinerna hörs (`sim/sonar.py`), eller i `PING_KNOWN_S` efteråt; en pingare
  som heter "okändN" utan `was` knyts aldrig till kontakten, och då ges giren som förut (vaktat i `tests/test_baffles_everywhere.py`). (2) *Doppsonar, bojar, plask och
  sjunkbomber* ger jakttecken utan kontakt (`HuntSigns` bär ingen beteckning): fartyget som ledde helikoptern dit söks upp. (3) *"Nyss gått undan för" utan ping*: inget knyter
  vakthavandes undanmanöver till en kontakt. (4) *Inget tidsfönster:* den som en gång haft oss söks inte upp av det rådet så länge sonar minns vem pingaren var, också timmar senare, och
  också om pingen gällde kamratens båt eller om den är uppdragets mål (plottets ben och anfallet finns kvar). (5) *Lyssningen akterut frågar inte vem som ligger där:* i
  fyndets spel (frakt karibien kris råd vila 363, båt 2) kom i stället sonars vanliga "Vi har gått rakt i 12 minuter … Föreslår kurs 296 och fart 4" 07:46:03, fyra minuter
  efter den uteblivna giren, och S-5 och S-6 hördes igen 07:48:08. Den spärras bara av `hunted` (300 s) och `threat_held`. Ska den vänta längre efter en jakt? Det är båtens
  läge och inte kontaktens, flyttar varje jakt i baslinjen och är kaptenens beslut.
  (6) *Minnet av vem pingaren var stryks* (motgranskningen 2026-12-29, visat i kod genom den riktiga `_on_sound`, inte sett i spel): har sonar släppt beteckningen
  (`_forget_names`, 900 s utan maskiner) och pingarna sedan tiger i över 900 s stryker `_on_sound` `was` vid nästa ping (grenen `fresh`); detsamma om en namnlös ping knyts
  till posten medan den gamla kontakten hålls. Då är `hunting_pingers` tom och giren ges igen ("S-9 ligger akterut nu … Föreslår kurs 270"). Kedjan är lång: kontakten måste
  höras igen och tappas akterut utan att pinga med namn däremellan. Låt `was` stå kvar, eller låt det vara en lucka; docstringen i `sim/stations/baffles.py` ("hur länge
  sedan det än var") ska då rättas. (7) *Oraklets `söker_upp_jägaren` ser inte (6):* det knyter bara `sonar.ping.fast` med beteckning, och där sägs "har oss" utan namn.
  Efter en rättning av (6) kan det vidgas med `sonar.ping.slow` med beteckning efter en namnlös `sonar.ping.fast`. För brett är det inte visat vara (0 larm i 9 övergångar,
  frö 364–372, och i 96 scenariospel).

- **En gammal order i ett gemensamt uppdrag prövas inte** (`WorldTheatre._stale`, UT6, 2026-12-26): den byts aldrig för den ena, så hörs den timmar sent kan konvojen vara borta. När
  den ges vet staben var anfallaren är, och den sänds genast på långvåg. Hur ofta den hörs sent är inte mätt.
- **Anfall på en annan båts rapport** räknar med hörhåll (`_meet`, 4 nm; medbåten 2 nm), också på ett mål som går ifrån båten. Bara lägets ålder prövas. Hur ofta det ger ett omöjligt
  anfall är inte mätt: `anfall_i_krig.py` har en enda kapten.
- **Provkörarens fynd** (`skytt.KNOWN`; `skytt.py haven`, `sok.py haven --larm`). Stryk raden i `KNOWN` när ett är rättat. Råden som krockade är genomgångna
  (utläggning 12, `docs/andringar/2026-12-25-radens-krockar.md`, och utläggning 18, `docs/andringar/2026-12-27-raden-som-sade-emot.md`). Kvar:
  - Upp för rapporten några minuter efter att vakthavande tagit oss ned, eller efter sonars skikt för en avlägsen pingare: plottets lösning är ny och åldras, och rapporten väntar bara
    3 min efter jakt och radar (`SIGN_REPORT_S`). Rådet säger själv vad det bryter. Tio minuter är prövat och inte infört (`docs/andringar/2026-12-25-rapporten-efter-jakten.md`).
  - Kursen till fraktfartyget fem minuter efter plottets ben (frakt order vila 1, karibien kris): benet får fem minuter (`LEG_S`). Tio tog bort larmet men gav 13 procent mer tid som
    jagad (24 par), och är inte infört.
  - `radio.suggest.leave` och fem minuter senare upp för nästa fyr (fyrarna frö 22, ett frö; grundet lyfter båten däremellan); `trim.heave` mot djup 25 fyra gånger medan radion sänder
    (linjen krig frö 5, frakt fred frö 2 och 6; en längre titt är mätt 2026-12-26 och inte införd, `kalibrering/README.md`, Larmens rättningar).
  - Isen (nord3), fyra larm på 88 spel: `nav.vak.too_narrow` 'fart 5, djup 60' fyra gånger på 39 minuter (kris ja 69), still tio minuter på 60 m medan rapporten väntar (kris ja 73),
    och ned från en för trång råk och tre till nio minuter senare upp i nästa (kris ja 53, kris sänder 25).
    Still tio minuter igen natten 2026-12-28 med starpom i befälet (råken nord3 krig råd hytten 362, OWN26 kl. 21.18.40): väntan före nästa råk är 600 s när en order getts efter att båten stannat (`LEAD_SUGGEST_S`, `ice_task.py`), samma tal som oraklets gräns.
  - Isen: flytkabelns "djup 40", och en halv till tre minuter senare ned till 60 m: `nav.suggest.lead` efter 59 s (nord3 krig stavfel frö 106), `resume` ("stilla under tjock is") efter
    102 och 103 s (krig ja 113, kris ja 134), `keel` efter 25 s (krig ja 115, kris ja 307), ett på omkring 15 spel. Att låta `lead` och `task_dive` vänta på radion är prövat
    2026-12-27 (92 spel) och inte infört: i frö 106 kom "djup 60" i stället 100 s senare, ur `resume`, och antalet blev detsamma.
  - Clyde: `radio.prewarn_vlf` och fyra minuter senare tillbaka till väntläget (stavfel 28, boten girade själv bort, ett frö).
- **Fynden ur provet av övergångarna** (`skytt.py haven övergång=alla`), körda om 2026-12-27. Kvar, alla på ett enda frö och därför inte rättade:
  - Samma titt före skottet fyra gånger på fyra minuter i mörkret (`off.suggest.fire_look`, spaning råd vila 4 kl. 19.21.02, karibien kris): kom inte igen på 21 andra frön av spaningen och anfallet (110 övergångar) och 24
    anfall i krig. En spärr (inte samma titt inom 10 min när den förra inget visade) är skriven och lagd åt sidan; ta upp den om det kommer på fler frön.
  - Fara utan råd i en minut: inspelning order vila 6 kl. 20.55.11 (clyde krig), anfall svar vila 3 och karibien krig borta 2 (OWN2 kl. 18.37.31; 1 av 6 spel, frö 2–7 à 6 h). En jagare kommer
    inom tre sjömil utan att jaga oss, och plottets lösning är dålig (i det sista började plottet om fyra minuter tidigare; båten gick på 100 m i 8 knop på radions råd, och rådet om jakten kom två minuter senare).
    Igen natten 2026-12-28 (inspelning clyde krig råd ut och råd vila 362, OWN13 kl. 20.52.11: väntläget på 50 m i 2 knop, pingar genom skrovet): sonar tiger avsiktligt om skiktet under inspelningen (`_layer_unwanted`), men ingen säger varför båten ligger kvar.
  - Upp mot ned: fyrar framme vila 3 kl. 21.06.02 (`radio.suggest.leave` > `record_wait`; grundets djup 70 däremellan; också bevakning order vila 361 kl. 21.11.04, medbåten OWN14, se Prövat), anfall svar ut 2 (`sonar.suggest.layer` > `attack_hold`).
  - Radarn och bandet: vakthavandes "djup 70" för en mycket stark radar, och 21 s senare navigatörens "djup 50, så hör sonar den bäst" (`off.suggest.down` > `nav.suggest.record_ready`, clyde fred och
    kris ja frö 6 kl. 21.05.02, 1 av 12 frön). Inte utrett.
  - Medbåtens inspelning kort efter vilan: 29 minuter dit i 12 knop, 25 kvar (`uppdrag_för_kort`, bevakning framme vila 363 kl. 22.29.40, 1 av 25 övergångar).
  - Följ råd hytten 361 kl. 20.56.40 (karibien kris, OWN2): `nav.suggest.shoal` djup 260, och sju minuter senare vakthavandes djup 280 undan pingarna. Ett frö.
  - Pingarnas styrka fram och tillbaka: "starka nu", "svagare men fortfarande svaga" och "starka nu" på 47 s från flera pingare i närliggande bäring (`sonar.ping.stronger`, första råd ut 364 kl. 15.07.50,
    1 av 40 övergångar). Hör troligen ihop med att två pingare byter plats i sonars minne (`_on_sound`, längre ned).
  - Isen: svarar kaptenen aldrig på "ytläge" men ja till radions "antenndjup" ligger båten kvar på 28 m under råken i ordern, högst 67 minuter (20 spel, nord3 kris 1–20, 5 h). Navigatören säger "ytläge"
    igen var elfte minut och glesare, och driver isen in kommer larmet med djup 60. Ingen båt förlorades. Inte ändrat: "djup 60" där vänder navigatörens eget råd, som är det uppdraget väntar på.
  - Bevakningens post klar och navigatören föreslår kurs dit i samma sekund (framme vila 1 kl. 23.38.05, bara i `läge=fullt`; `skytt.KNOWN`): inte körd om.
- **Linjeuppdraget löst ombord men inte hos staben** (karibien krig ja frö 102, 1 av 6 spel, 2026-12-25): rapporten räknas av staben inom 15 sjömil från platsen
  (`LINE_NEAR_NM` i `sim/uppdrag.py`) i det sanna läget, 18,4, medan plottets lösning låg 10,6 fel och radion sade "Uppgiften är löst". Uppdraget kan då stå kvar i fyra timmar
  (`LINE_MAX_S`). Förslag: avgör linjen på besättningens besked, som posten (`post_done`), eller godta rapportens läge med dess osäkerhet.
  Sett på ett andra frö natten 2026-12-28 (karibien krig sänder 2, kl. 17.44.20): ombord räknas 12 sjömil i plottets läge (`radio/common.py`), hos staben 15 i det sanna.
- **Kanten under jakt** (2026-12-25): regel g låter i en fara `nav.suggest.area` gå före råden på nivå 3–5, men medan de har oss väntar rådet ändå på undanmanövern (regel a), och kursen bort
  från pingaren prövas mot kortets djup, inte mot havets kant. Läst i koden, inte sett i spel.
- **Städa de ryska replikerna** (2026-12-23): klienten läser inte längre `Report.speech`. Kvar är `RU_PHRASES` i varje station,
  `phrases.register_ru`, `russian.fallback` och böjningarna, testet som kräver en rysk fras per rapport, `Report.speech` i
  protokollet, och `tal ryska` i verkstaden. Ordlistan (`WORDS`, `ru()`), all rysk text och Radio Moskvas `ru` ska stå kvar.
- B-36 som hålls nere i världspatrullen (M3b 3.12): staben säger det nu högst en gång på sex timmar per båt. Kvar att pröva för hand: borde B-36 gå ifrån platsen
  där den hölls innan den snorklar igen?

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

- **Väntläget genast efter "vi lämnar platsen"** (2026-12-27, ingen ändring): kommer ordern om bandet när en rapport just sänts tar radions råd (djup 100, fart 8) kaptenens ja, och navigatören säger
  väntläget igen först efter 10–13 minuter, ibland två minuter efter maskins "smygmotor" (OWN14, bevakning vila frö 361–363). Fick rådet komma efter 5 minuter (`follows="radio.suggest.leave"`)
  blev det första bandet löst i 19 av 24 spel som förut (clyde fred 1–24, `sänd kort rapport` efter 10 minuter), båten framme i väntläget i 18 mot 16 och ingen förlorad i någondera, och larmet kom i stället för djup 100 mot 50.
  Fyra larm natten 2026-12-28 (bevakning clyde fred 362, OWN14: `eng.suggest.creep` och två minuter senare `nav.suggest.record_wait` med turbin); paret står inte i `skytt.KNOWN` och räknas som nytt varje natt. En ny idé som inte är prövad: låt väntläget pröva ett nyss följt smygmotorråd, som duellens ruta gör (`duel.py`, raderna kring `eng.suggest.creep`).
- **Större marginal under språngskiktet i djupråden** (AN3, 2026-12-26, ingen ändring): 15 och 20 meter i stället för 3 gav ingen vinst i Norska havet och Karibien, och ingen säker
  vinst i Clyde i krig på nya frön (55 mot 41 förlorade på 224 par, p 0,07) ("Marginalen under skiktet i djupråden" i `kalibrering/README.md`). Skiktet hinner ibland förbi på kvällen, och då säger sonar till.
- **Uppdragsråd mellan två jaktlarm** (prövat 2026-12-25, ingen ändring): 13 av 3 382 uppdragsråd drogs undan av jakten på 552 timmar. Lät vi faran "hunted" hålla nivå 3–5 i
  åtta minuter till blev det 21, och 87 klara uppgifter mot 90 (96 spel, frön 11–16). Ta inte upp det igen utan en ny idé.
- **Målrapporten och det vanliga sambandet i duellen** (2026-12-25): går ja-boten upp för sambandstiden före rapporten om ubåten rapporterar den i 40 av 87 spel,
  annars i 37 av 41. Siffrorna 87 och 40 gick inte att återskapa ("Radion efter klockan" i `kalibrering/README.md`). Så var det också före
  rådens ordning (41 av 78, 46 av 50). Att låta sambandet vänta högst 15 min när plottet har en möjlig ubåt är prövat (UT8) och borttaget: 63 ⇒ 62 rapporterade av 128. Ta inte upp det igen utan en ny idé.
- **Starpom utloggad i ett anfall girar ofta** (`sim/stations/keep_off.py`, 2026-12-25, 36 spel à högst 2 timmar, frö 41–58, Karibien och Norska havet): 68 girar på minst
  90 grader på 66 timmar, en i timmen, sonars lyssning och plottets ben inräknade. Två ändringar prövade på samma frön, ingen rättad: tio minuter mellan hans girar (`TURN_S` 600) ger 69,
  och ett förbud att vända om i 40 minuter (`FLIP_S` 2400) ger 56 men mer tid inom 3 sjömil från eskorten (408 minuter mot 381) och 0,1 sjömil närmare i snitt.
  Pröva på nytt bara om det märks i spel.
- **Kvar efter omgranskningen av larmen** (2026-12-27, små, äldre än ändringen): svansens gir räknas ut några sekunder innan rådet sägs och prövas inte om, så en kontakt som
  sonar får just då kan ligga åt det hållet (norska krig, svansen given, frö 810; 1 av 53 spel). Släpper starpom ett mål som börjat pinga i det första uppdraget säger han inte varför
  (bara sett med en inlagd ping, aldrig i 30 vanliga spel).
- **Kursrådet hör till sin order: två gränser** (granskningen 2026-12-29, bara konstruerade, inte sedda i ett helt spel; `NavigationStation._task_over`).
  (1) `_task_order` minns bara den senaste platsen. Ersätts uppgiften genast av en ny med en annan plats, utan patrull emellan, släpps varken det köade
  eller det uppskjutna rådet mot den gamla: "kurs mot plats 1" sägs sekund 2 och "kurs mot plats 2" sekund 5, och ett råd uppskjutet av jakten sägs
  fast ordern bytts till fraktfartyget. Så var det också före regeln. En väg: minns ordern per plats i stället för bara den senaste, och mät om.
  (2) Varje `TasksOrdered` utan ny plats räknas som att uppgiften är över, också när staben säger om samma uppgift och `Knowledge.task_place` står kvar.
  I dag finns en sådan replik, `sim/forsta.py` ("… DET ÄR INTE FARTYGET VI SÖKER. UPPGIFTEN GÄLLER."), och den slår inte fel eftersom navigatören
  inte ger kursråd i det första uppdraget; en ny replik av samma slag för en uppgift med plats skulle tysta `_task_watch` för gott. Kommer uppgiften
  och "löst" samma sekund (samma `order_tasks_t`) sägs rådet ändå.
  Sedan 2026-12-29 frågar också rådet att röra sig igen under isen (`_still_watch`) `_task_over`: en sådan replik skulle där ge "fart 5" utan vägen
  till platsen fast uppgiften gäller.
- **Klientens fixturer följer med i commits från en annan dator** (motgranskningen 2026-12-29): 87df746c ("Fler skador") tog med fem filer i `web/client/test/fixturer/` där
  bara sista decimalen skiljer (Linux mot Mac, t.ex. `utsikt.json`: `110.9903708238554` mot `110.99037082385539`), utan samband med rättningen; fyra av dem har flyttat igen
  på grenen. Ofarligt brus, men en molnsession bör inte committa omgjorda fixturer: pröva om `web/exportera.py` ska avrunda, eller om regeln ska stå i `docs/ARBETSSATT.md`.
- **Kvar i mätverktygen** (2026-12-27, små): `facitmatt.py` lägger ihop medelfelen för två kvaliteter som om de vore oberoende, så "kan vara slump" sägs hellre för ofta (Norska havet:
  14,0 ± 5,4 procentenheter räknat per farvatten); raderna säger inte vilken version de kommer ur. `databas.py skriv … som=` klarar inte en liten körning med uppdrag där inget av havens
  spel pågick till slutet, och en ensam äldre uppdragsrad kan få fel längd.

## Beslut som väntar på kaptenen

De elva äldre frågorna avgjordes 2026-12-26: allt förblir som det är (`docs/andringar/2026-12-26-elva-beslut.md`). Kvar efter arbetet med
nattens larm på grenen `larm-362` (2026-12-29; underlaget står under *Utreda*):

- **Grenen `larm-362` till main?** Sviten är grön i Actions (6 682 tester, körningen 52584938785) och provköraren ger 19 nya larm på 778 spel
  mot 30 på den utlagda `e2f73192` (frö 363, samma ställe); alla 19 finns också på den utlagda. En push till main lägger ut spelet, och
  ändringsloggen byggs då in (`docs/andringar/bygg.py`). `kontroll.py` sade "som baslinjen" vid `11a37450`; den är inte körd om efter `d3c50e87`.
- **Radions råd vid eko, radar eller nära fartyg:** ska radion tiga med "djup 40, fart 3" för det stympade telegrammet också då, när inget annat
  råd står fast? Förslag: nej tills det syns i ett spel till (posten *Stympat telegram med en fara som inget spärrar*).
- **Lyssningen akterut frågar inte vem som ligger där:** i fyndets spel (frö 363) lade sonars vanliga lyssning (`clear_baffles`) samma jagare ur
  sektorn fyra minuter efter den gir som nu uteblir. Ska den också låta bli när den som ligger akterut är en som haft oss? Den spärras i dag bara
  300 s efter jakten, och finns i alla scenarier (posten om sonar och jägaren, punkt 5).
- **Väntläget två minuter efter smygmotorn** (medbåten i Clyde, 13 av de 19 larmen varje natt): pröva duellens spärr mot turbin strax efter
  smygmotor (`duel.py`), eller föra in följden i `skytt.KNOWN`?
- **"Fler skador" högst tre gånger i minuten:** en läcka efter den tredje raden kan vänta 47 s (mot 13–14 förut), och under ihållande
  beskjutning blir rytmen tre rader och sedan 44 s tystnad. Granskaren föreslog ett jämnare tak (20–25 s mellan raderna efter den andra). Behålla
  eller byta?
- **Grenarna på GitHub:** dagens tre molngrenar (`claude/beautiful-thompson-eh7wx6`, `claude/busy-brown-1ygf6i`, `claude/exciting-gauss-3qwidg`)
  och deras tre testgrenar (`test/claude-…`) kan tas bort när `larm-362` är i main. Omkring 40 äldre `claude/…`-grenar och fem `test/utl…`-grenar
  är inte genomgångna: ta bort dem också?
- **Inte utrett av de 19 kvarvarande larmen:** sonars fart efter lyssningen akterut följd av duellens sökråd (`sonar.baffles.clear` ⇒
  `off.suggest.duel_search`, OWN38, 1 larm) och medbåtens uppdrag som är för kort (29 minuter dit, 25 kvar, 3 larm). Utreda nu eller låta stå?

## Små brister i bilden

- Starpom i befälet säger "Trim föreslår trimma. Verkställ." fyra gånger på 43 s (`xo.accept`, Norska havet, OWN40 i `sparprov.py --fran f03f9bb6`, 2026-12-26). Ofarligt; inte utrett.
- Instrumentbandet: batteriets "80 % urladdning" (reaktorn stoppad) och backens fart på engelska ("BK 2.4 ▸ BK 4") klipps i sina spalter från 1440
  punkter. Så var det också före SM1. Länsmätaren blev synligt mindre av SM1: dess spalt är 89 punkter vid 1440, mot 123 när alla var lika breda.
