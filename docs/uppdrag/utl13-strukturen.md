# Uppdrag: utläggning 13, strukturen (ST1–ST7; kaptenen: "gör alla förslag till utläggning 13", 2026-12-25)

Förslagen är prövade mot koden vid utläggning 11 (`9dd53a74`). Kontrollera belägget igen innan något byggs. Ordning: ST1, ST3 och ST4 rör inte det som utläggning 12
bygger och kan börja genast; ST2 och ST5 efter att utläggning 12 är hopslagen (samma filer som sparandet), ST6 efter SM3, ST7 efter SM2.

Gemensamt: egen commit och egen granskare per del, test som faller på koden före, loggpost i `docs/andringar/`, dokumentet i `docs/system/`, `docs/SERVER.md` eller
`docs/ARBETSSATT.md` i takt. Spelets rapporter ska vara oförändrade (fingeravtrycket). `EPOCH` och servergränserna rörs inte. Inget om spelare i loggar eller siffror.
**ST4:** skripten byggs och provas här, men att installera dem på servern är ett eget steg som kräver kaptenens ja.

## ST1. Rätta prenumerationerna som saknas i äldre båtar, och vakta sparfilens fält och prenumerationer med ett test

**Problem:** Bussens prenumerationer sparas och läses tillbaka som de var. En båt ur en äldre fil hör därför aldrig en händelse som kom till senare, och inget
fel syns. Fält som läggs till i klasser som inte är dataklasser har samma svaghet: de saknas i äldre filer om ingen gett dem ett klassvärde.

**Belägg:** Bekräftat, och delvis kört: ett spel i Clyde sparades, de två prenumerationerna ströks, filen märktes som version 7 och lästes in av dagens kod.
Efteråt saknades fortfarande SituationReported -> Knowledge._on_situation och ReportDelivered -> PassageStation._on_delivered. Ingen migrering lägger till dem.
Commit 967438b6 (2026-12-23) saknar båda och 16febe43 (utläggning 9) saknar lägesbilden. En båt från före utläggning 10 som lever kvar får alltså inte stabens
lägesbild på kortet, och en från före utläggning 9 hör inte heller starpoms ord efter vändpunkten. Hur många sådana båtar som finns på servern är inte
kontrollerat. Provet visade också att attach() på en tom buss gav exakt det nya spelets prenumerationer och inte ändrade stationerna. sim/state.py, _defaults,
går bara igenom dataklassernas fält, och jag hittade inget test som vaktar resten. Slår ihop förslag 1 och 2 från den första granskaren.

**Gör så:** Steg 1: ett test som fälls i dag, med samma upplägg som provet ovan. Steg 2: efter inläsningen kopplas kunskapen och stationerna på en tom buss, och
det som saknas läggs sist på den riktiga. Loggboken lämnas utanför, för den kopplas på först när kaptenen tar befälet. FORMAT_VERSION behöver inte höjas. Steg
3: ett snabbt test med en incheckad lista över sparade klasser och fält. Ett nytt fält utan klassvärde, standardvärde eller migrering faller med sitt namn. Nya
stationer migreras för hand som i dag. Mät: fingeravtrycket oförändrat, test_state.py grönt, sparprov.py mot den utlagda versionen felkod 0, och ett nytt spel
som sparas och läses har samma prenumerationer i samma ordning.

**Risk:** Liten. Nya spel påverkas inte. I äldre båtar börjar rapporter komma som de borde ha fått förut. Det nya hamnar sist på bussen, som i dagens
migreringar. Fält som sätts på omvägar kan missas av testet, så sparprovet behövs kvar.

## ST2. Servern skriver var i koden ett fel uppstod

**Problem:** När ett havs klocka faller stängs havet för alla ombord, men loggen får bara felets sort och text. Varken fil eller rad syns, och fallet blir ingen
egen händelse.

**Belägg:** Bekräftat. Sökning efter traceback, format_exc, exc_info och print_exc i server/, sim/ och web/ ger noll träffar. Klockans fall i server/omrade.py,
rad 2001, och en order som kastar, runt rad 1478, skriver bara type(e).__name__ och texten. Händelsen aterstalld skrivs först när en äldre kopia öppnats.
area.fell() minns fallet i en fil per hav, men inte platsen i koden. Provköraren skriver redan ut anropen (kalibrering/skytt.py), så mönstret finns i repot.

**Gör så:** Steg 1: en liten funktion som ger felets sort och de sista anropen som fil, rad och funktion. Använd den där klockan faller, där en order kastar, i
Server._oops, där sparandet misslyckas och i _close_broken. Steg 2: händelsen fallen i händelseloggen med hav, havets tid och plats i koden, och antalet i
statistiken. Fel från spelarnas webbläsare tas inte med nu: det kräver ett eget beslut och en rad i docs/SERVER.md § 3. Mät: planterade fel i klockan och i en
order ger rätt fil och rad, och en order med en påhittad text syns inte i de nya raderna. sim/ rörs inte, så fingeravtrycket är detsamma.

**Risk:** Liten. Felets egen text skrivs redan i dag och kan innehålla något ur en order, så de nya raderna ska bara ha platser i koden, aldrig variablernas värden.

## ST3. Billiga kontroller före varje stor körning i Actions

**Problem:** Ett slutprov kan falla efter 17–25 minuter på något som går att se på några sekunder.

**Belägg:** Bekräftat i två körningar. 51783672938 (utläggning 11, 25 min) hade ett enda fallet test i sin del, ändringsloggens test_the_log_is_in_step.
51692546772 föll på ett odefinierat namn (F821) men också på ett e2e-prov, så där hade kontrollen inte räddat hela körningen. ruff finns i tester.yml, men
varken i tests/ci.py eller tests/valj.py. valj.py kör loggens test bara när loggens egna filer ändrats.

**Gör så:** Steg 1: tests/ci.py kör ruff med F821 och F823 och loggens test innan något pushas, och stannar vid fel. Steg 2: med alla=1 stannar den också om
poster väntar på att byggas in i loggen. Steg 3: samma ruff-steg i tests/valj.py. Versionen av ruff ska stå på ett ställe eller jämföras med tester.yml av ett
test. Mät: kontrollerna tar högst några sekunder, och räkna under två utläggningar hur många slutprov som ändå faller och på vad.

**Risk:** Mycket liten, inget i spelet rörs. Utan nät kan ruff inte hämtas: då ska det bli en varning och inget stopp.

## ST4. Bytet på servern tar själv en kopia av världen, och backningen blir ett skript

**Problem:** En äldre version läser inte nyare sparfiler. Kopian före en utläggning ska därför tas för hand, men bytet sker av sig självt när ingen spelar.
Kopian kan vara gammal eller saknas när den behövs.

**Belägg:** Bekräftat. deploy/k114-byt byter pekaren och startar om tjänsten utan kopia. docs/SERVER.md, Att backa en utläggning, säger att hela mappen ska
kopieras före varje höjning av FORMAT_VERSION, och att kommandona inte är körda på servern. Går den nya versionen i tolv timmar med någon inne är alla kopior i
det nya formatet, och havet börjar om vid backning. Förslagets plats för kopian behöver preciseras: k114-byt.service får bara skriva i /opt/k114 och har två
minuters gräns.

**Gör så:** Steg 1: k114-byt stoppar tjänsten (då sparas haven), packar datamappen till en mapp under /opt/k114 som bara root läser, byter och startar.
Misslyckas kopian startas den gamla versionen igen och skälet skrivs i läget. Steg 2: tre kopior behålls, högst så länge som reglerna för spelarnas text i
docs/SERVER.md § 3 medger. Steg 3: k114-backa gör de dokumenterade stegen i ordning. Steg 4: båda provas i tests/test_deploy.py, som redan har en låtsad
systemctl. Mät: kopian packas upp och havet öppnas av den gamla versionen med samma båtar och ägare, och bytets tid ligger under gränsen. sim/ och sparformatet
rörs inte.

**Risk:** Medel. Skriptet går som root och måste installeras för hand, på kaptenens order. En full disk eller en hängd packning får inte lämna tjänsten stoppad.
Kopiorna innehåller spelarnas text.

## ST5. Siffror per hav: last, minne och tiden att spara

**Problem:** Det syns inte vilket hav som är tungt, hur lång tid sparandet tar eller hur mycket minne processen använder på den riktiga servern.

**Belägg:** Bekräftat. Varje hav skickar redan processortid och eftersläpning i sin puls (Meter, server/medbatar.py), men de används bara till taket för
medbåtarna. Areas.health ger bara antal. Area.save mäter inte sin tid. TODO har en öppen punkt om lasten från den 27 december. SM4 i utläggning 12 ska mäta
sparandets längd och UT3 i utläggning 13 minnet, så siffrorna behövs i båda.

**Gör så:** Steg 1: mät sparandets längd och filens storlek i Area.save, och lägg dem och processens minne i pulsen. Steg 2: k114-admin last visar det senaste
och dygnets högsta per hav. Steg 3: en rad i timmen per öppet hav i händelseloggen, och en varning när ett sparande tar över en sekund. Lägg det gärna i
utläggning 12 tillsammans med mätningen av sparandet. Mät: samma tal lokalt som med systemets egna verktyg, och pulsen kostar inte märkbar processortid. sim/
rörs inte.

**Risk:** Liten. Bara siffror per hav, inget om spelare, och inget öppet på nätet. Minnet läses olika på Linux och Mac: lämna fältet tomt där det inte går.

## ST6. Provköraren jämför med den utlagda versionen före utläggningen

**Problem:** Inför en utläggning är det snabba provet rött för minsta nya larm och går vidare ändå. Det breda provet går först på natten, när spelarna redan har
versionen.

**Belägg:** Delvis bekräftat. De sex körningarna inför utläggning 10 och 11 var röda, och de två jag läste från utläggning 11 hade samma siffra: 2 nya larm på
152 speltimmar. Men påståendet att den alltid är röd stämmer inte: av de elva senaste på pull requests var nio gröna. Felkoden är 1 vid minsta nya larm
(kalibrering/skytt.py, sea_main). mot=<commit> finns redan. Villkoren i docs/KO.md nämner inte provköraren. Nattens körning på utläggning 10 gav 60 larm på 3
138 speltimmar enligt SM5.

**Gör så:** Steg 1: efter att SM3 och SM5 sorterat de 60 larmen, låt ihop ta emot två resultat med samma frön och visa skillnaden per slag. Steg 2: kör fullt
läge på kandidaten och på den utlagda versionen, inte samtidigt med slutprovet. Steg 3: rött bara vid ett nytt slags larm, en ny fara utan råd eller tydligt
fler än den vanliga variationen. Sätt gränsen ur minst tre körningar av samma version med olika frön. Steg 4: skriv in det i villkoren i docs/KO.md, för hand
först. Koppla det inte till pages.yml ännu. Mät: en version mot sig själv ger grönt, och en planterad krock mellan två råd ger rött.

**Risk:** Ingen för spelet. En för snäv gräns ger falskt rött, en för vid gömmer fel. Två fulla körningar tar ungefär en halvtimme av nästan hela kontots kö.

## ST7. Prova övergångarna mitt i varje uppdrag

**Problem:** Nya uppdrag provas med en kapten som sitter kvar. Fel om hytten, utloggning, vila och inläsning mitt i ett uppdrag hittas därför sent, ofta av granskaren.

**Belägg:** Bekräftat i sak, men förslaget underskattar det som finns. kalibrering/varldsorakel.py loggar redan ut och in, låter båtar vila och väcker dem, och
skytt.py läser in sparade spel när den jämför med och utan uppdrag. Det som saknas är att övergången sker i ett bestämt skede av uppdraget: tiderna dras ur
fröet. SM2 i utläggning 12 har ett exempel, gamla sambandsrader efter vilan. Siffran 19 av 45 rättelser är granskarens ordsökning och är inte kontrollerad.

**Gör så:** Steg 1: bygg vidare på de två verktygen, inget nytt. Ett prov ger ett uppdrag, väntar in ett skede (fått ordern, framme, väntar på svar) och gör en
övergång: hytten, ut och in, vila, eller spara och läs in. Steg 2: börja med det första uppdraget och inspelningen. Steg 3: larm för en rad som är för gammal
när den sägs, och ett råd om något som är slut. Steg 4: ett snabbt test kräver att varje nytt slag av uppdrag står i listan. Mät: provet ska hitta minst ett
känt fel på koden före dess rättelse. Vid spara och läs in ska rapporterna efteråt vara desamma som utan.

**Risk:** Ingen för sparfiler eller fingeravtryck, provet ligger utanför sim/. Kombinationerna växer fort: en övergång åt gången, det mesta på natten.

