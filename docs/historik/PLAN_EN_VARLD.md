# En värld: planen för väg A

> **Genomförd: V1–V4 är byggda.** Läget och datumet: `server/varldslaget.py`, `sim/epok.py`, `Area._rebuild` i `server/omrade.py`. Kartan: `sim/world_map.py`,
> `web/client/src/varldskarta.ts`. Passen: `sim/passteatern.py`, `sim/scenario/passen.py`. Hur det fungerar nu: `docs/SERVER.md` § 3 och
> `docs/system/varlden.md`. Ändrat sedan planen: krisen börjar 23.00 UTC den 22 oktober, och löses den 28 (`avtal`) slutar världen ett dygn senare;
> kriget kommer bara om spelarna tippar läget. Talen och filraderna nedan är planens.

Beslutad av kaptenen 2026-12-22. Läst mot `294f41b` och omarbetad efter granskningen samma dag. Stegen V1–V4 här har inget med de äldre V-stegen i `docs/ANDRINGAR.md` att göra: skriv "En värld V1" i loggen.

## Målet för spelaren

I dag är haven fyra skilda världar med varsitt datum och varsin kris. Efter V1–V4 är de en:

- Alla börjar i fred samma ögonblick i oktober 1962. Krisen och kriget kommer för alla samtidigt.
- Skjuter någon skarpt i Norska havet får kaptenerna i Karibien veta det i ett telegram.
- Den som går in i ett hav där ingen varit på länge kommer till världens dag, inte till en gammal.
- En världskarta visar haven, läget och kamraternas båtar så som staben känner dem.
- Björnöpassagen och passet mellan Grönland, Island och Storbritannien (GIUK) smyger kaptenen själv igenom.

## Besluten

| Beslut | Följd |
|---|---|
| Bara hav med båtar i simuleras | En process per öppet hav, som i dag. Inget hav körs i bakgrunden |
| Ett läge och ett datum | Lobbyn äger dem. Haven rapporterar och lyder |
| Klockorna får skilja lite, ingen bromsar alla | Ett hav med kaptener i hoppar aldrig och väntar aldrig. Det hinner ikapp när det öppnas på nytt |
| Läget tippar aldrig på ett enda skott | Två kaptener, eller tre händelser, inom 24 h. Nu räknat över alla hav |
| Ny vy för världskartan | Bara i webbklienten. `ui/` får den inte |
| Kärnladdningen är förbjuden | Gäller också i passen. Vad som händer om någon ändå skjuter: se frågorna |
| 12 kaptener, 8 båtar per hav, 1,5 GB (1 GB före 2026-12-23), 150 % processor | `BOATS` höjs inte |
| Världarna får börja om, efter en fråga | V1 och V2 läggs ut tillsammans, med **en** omstart |

**Ordningen:** V1 → V2 → 9.2 → utläggning med omstart → 9.3–9.6 → V3 → V4.

- Utläggning 3 gjordes 2026-12-22 kl. 17.03 (`2ce4b13`). Läggs något annat ut före 9.2 får V1 och V2 inte följa med: lägg då ut en commit före dem.
- V1 och V2 byggs före 9.2, som beslutat, men läggs ut **med** 9.2. Freden har få tillåtna mål, och det är 9.2 som ska ge den takt.

## Arkitekturen

### Lobbyn äger världen

Ny modul `server/varldslaget.py` med filen `<datamapp>/varldslaget.json` (0600, fsync och `os.replace`, som `server/overfarter.py`). Lobbyn är enda skrivare. Den lever när haven är stängda och har redan rören till dem. Haven talar aldrig med varandra.

Filen har: version, världens nummer, kodens `EPOCH`, löpnummer (`rev`), världstiden, läget med tid och orsak, stegen, händelserna, kaptensnumren (ägarens SHA-256 till nummer), varje havs senaste världstid, mottagna händelse-id:n, hur förra världen slutade, och vilka ägare som inte fått veta det (`former`).

### Världstiden

**W är sekunder sedan världens start.** Varje hav har `Epoch.base_s`, världstiden när havets klocka var 0. Havets världstid är `base_s + world.time`. Datum och lokalt klockslag räknas en gång, när havet byggs, ur W och områdets UTC-skillnad. Starten är en konstant.

| Händelse | UTC | W med förslaget (start 21 okt 19.00) | W med start 20 okt 20.30 |
|---|---|---|---|
| Krisen | 22 okt 19.00 | 86 400 (24 h fred) | 167 400 (46,5 h fred) |
| Kriget | 28 okt 06.30 | 559 800 | 640 800 |
| Slutet, senast | 4 nov 06.30 | 1 164 600 (323,5 h) | 1 245 600 (346 h) |

Förslaget är den 21 oktober. Patrullen är 48 h, så med 46,5 h fred kallas båten hem ungefär när krisen kommer. Med 24 h är freden cirka 2,4 verkliga timmar i tid 10, alltså en kväll. Lokala klockan vid starten blir Clyde 20.00, Barents 19.40, Norska havet cirka 19.08 och Karibien cirka 14.16.

**Världens datum är det hav i den här världen som kommit längst.** Det går aldrig bakåt och står still när ingen spelar.

### Hur länge en värld lever

Det hav som ligger längst fram drar hela världen. Med 323,5 h:

| Takt i det främsta havet | Världen varar, i verklig speltid |
|---|---|
| 10× | minst 32 timmar |
| 60× (sömnen, ensam i havet) | 5,4 timmar |

Utan spärr kan en ensam sovande kapten alltså ta hela epoken från fred till slut på en natt, för alla. Regeln i V2 hindrar det.

### Meddelandena

Namnen är förslag. Bokstaven `v` är ledig i dag.

- **Upp, ramen `v`:** världens nummer, havets W och okvitterade händelser. W skickas högst var 5:e verklig sekund. Lobbyn kastar det som bär ett gammalt världsnummer.
- **Ned, ordern `varlden`:** hela läget med `rev`, aldrig en ändring: numret, läget, stegen, nyheterna från andra hav, upptagna namn, och om slutet är nära. Skickas när något av det ändrats och före varje `enter`. Samma eller äldre `rev` görs inget med. Den som ändrar havet skrivs i rummets journal (`Room.record`) och läses i `kalibrering/spela_upp.py`.
- **Ned, ordern `varldstakt`:** bara högsta tillåtna takt. Den har ingen `rev` och skrivs **inte** i journalen: takten står redan där som raden `takt`. Skickas bara när svaret ändras. W för de andra haven skickas aldrig i `varlden`: det hade fyllt journalens 50 000 rader på ungefär ett dygn.
- **En händelse** har slumpat id och revisionsnummer. Havet sparas först, sedan skickas den, och den skickas igen tills den är kvitterad: samma mönster som överfarten.

**Första raden på stdin** är också `varlden`, så att havet från början vet vilken värld och dag som gäller. I dag skapas `Area` före asyncio, och lobbyn skickar `enter` direkt efter starten. Ett vanligt `readline` på stdin sväljer då också `enter`, och kaptenen fastnar. Därför: starta asyncio först, läs `varlden` med **samma** `StreamReader` som sedan läser orderna, skapa `Area`, och fortsätt i `_serve`.

### Hav utan lobby

`Epoch.led` (standard False) säger att världen bestämmer. Utan lobby (testerna, `snabbvarld.py`) avgör `Epoch` själv, som i dag. `World.epoch` är None i scenarierna, och allt nytt villkoras med den: fingeravtrycket ska vara oförändrat.

## V1: gemensamt läge

### Det spelaren märker

- Alla fyra haven börjar i fred samma ögonblick. K1:s skilda startdagar är borta.
- Krisen och kriget kommer i alla öppna hav på en gång, med stabens telegram.
- Skarpa skott eller en sänkning i ett annat hav ger telegrammet "SKARPA SKOTT HAR FALLIT I NORSKA HAVET", utan båtens namn, och något högre beredskap.
- Staben kallar hem alla båtar innan världen tar slut, också i ett hav vars egen klocka ligger efter.
- Slutrapporten säger varför världen tog slut och vem som tippade läget: "K-114 i Norska havet".

### Det som byggs

- **`sim/epok.py`:** regeln i `tipping` blir en ren funktion som lobbyn, haven och testerna delar. `Epoch` får `led`, `base_s` och `start_clock`. En ledd epok byter läge bara på order från världen, men räknar fortfarande sina egna skott, sitt självförsvar och `peace_shots`.
- **`Epoch.at`, `day`, `_schedule`, `adef`, `_clock`** läser epokens klocka, inte `EPOCH_AREAS[...].start_clock`. Samma sak för `sea_date` och `sea_day` i `server/omrade.py`.
- **`Epoch.horizon` och `sea_end`** räknas ur stegen när kriget börjat: krigets W + 7 dygn, annars kalenderns slut.
- **`sim/area.py`:** `epoch_start` blir samma dag för alla fyra. Rör inte `date`, `start_clock` eller `Calendar.draw`: scenarierna läser dem.
- **`sim/campaign.py`:** `world_state(...)` tar emot läget och anropar `new_phase`, nyheterna och hemkallelsen.
- **`server/varldslaget.py`, `server/omrade.py`, `server/app.py`:** läget, ramen, orderna, kvittenserna och världens slut.
- **Texterna:** `AREA_MENU`, `FROM_PEACE`, `FROM_CRISIS`, `next_start`, `epoch_outcomes` och `nasta` i `web/client/src/meny.ts` säger världen, inte havet.
- **Ett litet fel på vägen:** `kalibrering/sparprov.py:280` läser `rapporter`, men fältet heter `kontakter`.

### Reglerna

- **Tiden för en händelse** är världens datum när lobbyn tog emot den. Annars skulle händelser i ett hav som ligger efter falla utanför 24 h.
- **Samma kapten i två hav är en kapten.** Lobbyn delar ut numret, med `Guard.same` som i dag, och skickar det med `enter`. `Area._captain` används bara utan lobby.
- **Två nya villkor, om kaptenen säger ja (se frågorna):** spelarna kan tippa läget högst ett steg per 24 h världstid, och skott som `_defence` godkänner räknas inte. I dag räknas de. Utan spärren räcker fyra skott från två personer, med en halvtimmes väntan emellan, för att ta världen från fred till krig. Kalendern gäller som vanligt.
- **Händelser i andra hav** ger beredskapen en egen term som aldrig lyfter nivån över 1,4 och inte flyttar tiden för lugnet. Med +0,5 på den vanliga nivån var tredje timme hade den planat ut på cirka 1,7, alltså över gränsen 1,5 där patrullerna börjar pinga och en jagare till skickas. Bara krisen och kriget höjer golvet.
- **Telegram om andra hav:** högst ett per 3 h speltid, i krig per 6 h. Det nyaste ersätter det förra i kön.
- **En båt som går upp på signalerna** (B1) lugnar bara sitt eget hav. Lobbyn stryker det havets tidigare händelser ur räkningen.
- **Medbåtar** (M10) saknar ägare. Deras skott räknas aldrig när läget tippar.
- **Stegen** bär `[hav, båtens namn]`, inte båtens id: före V2 finns samma namn i flera hav.

### Världens slut

1. **24 h före slutet i världstid** säger `varlden` att slutet är nära. Varje hav lägger ÅTERVÄND i kön till alla båtar oavsett sin egen klocka, och menyn säger det. Det är hemkallelse, inte vidare till nästa hav (`ONWARD`).
2. **Vid slutet** höjer lobbyn världens nummer. Stängda hav börjar om när de öppnas.
3. **Ett öppet hav med kaptener** spelar klart tills båtarna är hemma, högst 60 verkliga minuter. Sedan visas slutrapporten i högst en kvart (`RESTART_AFTER_S`), som i dag. Det som händer där påverkar inte den nya världen.
4. **Båtar i stängda hav från den gamla världen finns inte längre.** `lage.json` får världens nummer. `boat_of`, `place_free`, `has_room` och `status` jämför det med lobbyns: är läget äldre finns inga båtar, alla platser är lediga och datumet är världens. Annars får kaptenen frågan om han vill lämna en båt som inte finns.
5. **Ägarna får veta det var de än går in.** Lobbyn läser ägarna ur de stängda havens lägen när numret höjs och skickar skälet med `enter` (`slut`), en gång.

Att alla åtta båtar i ett hav är slut avslutar inte längre något: platserna förnyas.

**Numret** på den första gemensamma världen är ett högre än det högsta epoknumret i något havs fil eller arkiv.

### När något går fel

| Händelse | Följd |
|---|---|
| Ett havs process dör | Inget är sagt som inte är sparat. Okvitterat går igen |
| Lobbyn dör | Filen läses vid start. Haven skickar det okvitterade när de öppnas |
| Filen är borta eller trasig | Den läggs undan. Läget tas ur havens `lage.json`: högsta världsnumret, längst W, skarpaste läget. Världen börjar aldrig om av det |
| `starta-om` från en kopia | Havet får aktuellt läge genast och hinner ikapp datumet enligt V2 |

### Sparfilerna och vägen tillbaka

- Områdesfilen går från version 8 till 9: världens nummer och okvitterade händelser läggs till. Nya fält i `Epoch` får standardvärden.
- `sim.state.EPOCH` går från 1 till 2 **om kaptenen säger ja till omstarten**. Båtar på överfart ligger i `overfarter.json` och kommer fram i den nya världen.
- **Den förra versionen kan bara läggas tillbaka med en kopia.** Provet efter utläggningen (`kalibrering/utlaggningsprov.py`) går själv in i ett hav, och då skrivs version 9. Därför kopierar den nya lobbyn `omraden/` och `overfarter.json` till `fore-varlden/` innan den öppnar något, första gången den startar utan `varldslaget.json`. `docs/SERVER.md` beskriver hur kopian läggs tillbaka.

### Tester

- Två hav med var sin kapten och ett skott var: båda haven går över. Ett skott gör det aldrig. Tre händelser från en kapten gör det.
- Samma person i två hav räknas som en kapten.
- Med de två villkoren: två nycklar som skjuter så fort de får en ny båt når kris men inte krig samma dygn.
- `varlden` och `enter` i samma skrivning till en riktig process: båda läses.
- Processen dödas mellan sparning och kvittens: händelsen räknas en gång. Samma `varlden` två gånger ändrar inget.
- `varldslaget.json` tas bort: världen fortsätter.
- En båt i ett stängt Clyde, världen slutar i Norska havet: kaptenen går in i Karibien utan fråga och får veta att hans värld tog slut.
- Ett hav 40 h efter får hemkallelsen före slutrapporten.
- En händelse utifrån var tredje timme i 24 h ger ingen aktiv ping och ingen extra patrull.
- Slutrapporten namnger skytten i ett annat hav.
- Uppspelningen följer servern över ett lägesbyte utifrån.
- `tests/test_epoken.py` ändras medvetet. Fingeravtrycket är oförändrat.

### Klar när

Testerna är gröna i Actions, uppspelningen stämmer, och två lokala hav byter läge inom 10 verkliga sekunder från varandra. V1 läggs inte ut ensam.

## V2: gemensamt datum

### Det spelaren märker

- Den som öppnar ett hav som legat stilla länge kommer till världens dag. Starpom säger: "Staben har flyttat oss medan ni var borta. Det är den 27 oktober."
- Båten, namnet, skrovet, torpederna och återstående patrulltid är kvar. Plotten, loggboken och den pågående uppgiften börjar om.
- En kaffepaus eller en middag ändrar inget: båten ligger där den låg.
- Båtens namn finns bara en gång i världen.

### Ombyggnad, inte ikappkörning

| Väg | Bedömning |
|---|---|
| Simulera ikapp | Uteslutet: minst 3–5 minuter per dygn på servern i Karibien och Clyde |
| Ställ fram klockan och städa havet | Billigt att köra, men många pekare att städa: uppgifter, jagare som håller B-36, uppläggen från 9.1 |
| **Bygg ett nytt hav på världens dag och flytta in båtarna** | **Vald.** Återanvänder bygget (0,01–0,2 s), `pack` och `fit` från överfarten och journalraden för en ny båt |

**När:** i `Area._open`, alltså bara när processen startar och ingen är inne. Alla tre villkoren ska gälla:

- havet ligger minst **12 h** efter världens datum
- den siste kaptenen har varit borta minst **8 timmar** verklig tid (se frågorna)
- ingen spelares skarpa torped är i vattnet, så att det avgörs vem som träffade vad

Under tiden är läget ändå gemensamt. Bara almanackan ligger efter. `IDLE_LEFT` och texten vid utloggningen säger när staben flyttar båten.

**Hur, i den här ordningen:**

1. Läs den gamla filen. Packa varje levande båt som har en ägare. En båt som brutit freden avslutas i stället, med samma slutrapport som annars. Släpp det gamla havet ur minnet: packningarna är små.
2. Bygg det nya havet med W, läget och stegen som start.
3. Lägg in båtarna med `renew_boat(room, n, bag)`, på platsen med samma namn när den finns, på områdets vanliga inträdesplatser.
4. Länka den gamla filen till arkivet som `ombyggd` (de tre senaste behålls). Skriv sedan det nya havet med `Store.save`: till en temporär fil, fsync och `os.replace`. **Säkerhetskopiorna rörs inte.** Dör processen före bytet gäller den gamla filen, och ombyggnaden görs om.

`end_epoch` får inte användas: den flyttar bort filen och alla kopior innan något nytt är sparat.

**Det som följer med:**

| Från | Vad |
|---|---|
| Området | världens nummer, `owners`, `seen` **oförändrad**, `former`, `fransagna`, `posts`, `arrived`, `public`, kaptensnumren, omplaceringarnas tider |
| Båten | skick, last, namn, patrulltid, det längre målet (`bound`), och en order om överfart eller omplacering, som ges igen |
| Inte | journalen (börjar om från det nya havet), plotten, loggboken, uppgiften |

`seen` är viktig: `renew_boat` följs i dag av att den nollas, och då räknas en frånvarande aldrig som borta i 24 h. Ett fullt hav kunde låsas för gott.

**Det som måste ändras för det:**

- `phase_on` och `Epoch.begin` ska kunna börja i krig, också mitt i kriget.
- `Epoch.open` och `_begin` delar uträkningen: `_schedule` får lägets början som argument. Det som infaller före W går till `already`, resten till `due`. Annars får ett krig som spelarna tippat den 23 fel slut och fel dagar i ett ombyggt hav.
- `WorldTheatre.already` ska klara alla slag. Linjen läggs på plats och beredskapens golv höjs. `vänd` och `styrka` som redan passerat hoppas över.
- `inpassering.pack` delas: båtens skick för sig, resan för sig.
- **Använd patrulltid** får ett eget fält, `mission["used_s"][båt]`, som `boat_patrol_end`, `_recall_at` och packningens `sea_h` räknar med. `boarded_t` är som i dag när båten gick in i det här havet. Ett negativt värde hade tystat sonars rad efter inträdet och gett loggboken fel början.
- `stations/passage.py` får en egen rad för ombyggnaden: ingen överfart har skett.

Kanterna är konstanter i `server/varldslaget.py`.

### Takten

**Det hav som ligger främst går högst 10× när någon annan har en levande båt i världen** och varit inne de senaste 24 timmarna, i vilket hav som helst. Ett hav som ligger efter får gå i 60× tills det är ikapp. Den som är ensam i världen har 60× som i dag.

- Främst betyder mindre än 1 h efter världens datum. Taket hävs när havet ligger mer än 2 h efter.
- Regeln beror inte på om en annan kapten är långsam. Ingen långsam kapten bromsar någon.
- Priset: 6 h vila tar 36 verkliga minuter i stället för 6, för den som ligger främst. Platsraden säger varför: "högst 10×: ni ligger främst i världen".
- Lobbyn räknar ut svaret och skickar `varldstakt`. Taket läggs i `Room.scale`.

Ett hav i 1× kan halka efter ett i 10× med 9 h per verklig timme. Det godtas: läget är gemensamt, havet får gå fort ikapp, och slutet kommer med förvarning. Skriv skillnaden i händelseloggen så att den går att mäta.

### Överfartens dygn

Clyde–Karibien sägs ta 9 dygn men tar någon minut, och hela epoken är knappt 14 dygn. Båten kommer fram på världens datum. Förslag (se frågorna): hytten och starpom säger vägen och passet men inga dygn. Reparationerna på vägen räknas som förut.

### Namn och datum

- **`BOAT_NAMES`** (`sim/ownship.py`) förlängs från 12 till 48 namn. Nya namn läggs **sist**: båtens id följer av platsen i listan. Namnen får inte krocka med `AreaDef.subs` (`tests/test_spelarbatar.py`).
- **Varje hav har tolv egna namn.** `varlden` bär också namnen som är upptagna i andra hav och på väg, och `free_name` väljer bland de lediga.
- **Almanackan** skriver "33 oktober" i november (`avdelningar.ts`, `order_day` i `broadcasts.py`). Skicka färdig datumtext från spelet.
- **Menyn** får `varlden: {datum, lage, nummer}` i `/k114/omraden`. Beredskapsraden och fjärrskrivaren följer servern när den svarar. Ett stängt havs gamla datum visas inte.

### Minnet vid en omstart

Värsta omstarten är 866 MB av 1 GB, men 757 MB fem minuter senare: toppen är hav som laddas samtidigt. Låt lobbyn vänta tills ett hav säger att det är laddat innan den startar nästa. Hur mycket det ger är inte mätt.

### Tester

- Ett hav 30 h efter, med ägaren borta i 9 timmar: datum, läge, ägare, namn, skrov, torpeder och patrulltid stämmer. Alla fyra haven, över krisen, över kriget och mitt i kriget.
- Borta 20 minuter, 2 h och 7 h: havet är orört, också om världen gått 40 h.
- **Processen dödas i varje led av ombyggnaden:** båtarna, ägarna och numret finns alltid kvar.
- Kriget tippat den 23, ombyggnad den 25: samma sluttid och samma händelsedagar som i ett hav som låg främst och var öppet hela tiden.
- Ägaren borta i 25 h, ombyggnad efter 10 h, fullt hav: platsen går till nästa kapten, och ägaren får veta det.
- Ombyggnad, inträde, sparning och läsning: rätt tid till hemkallelsen, sonars rad efter inträdet och rätt början på loggboken.
- En order om omplacering överlever ombyggnaden. En skarp torped i vattnet skjuter upp den.
- Spara, läs, och 24 h framåt utan fel. Uppspelningen följer.
- Två båtar i samma hav, båda flyttade, minst områdets vanliga avstånd emellan.
- Alla namn i världen är olika efter överfarter åt alla håll.
- Det främsta havet sänks till 10× när någon annan har en levande båt, ett hav som ligger efter gör det inte, och den som är ensam i världen inte heller.
- Datumtexten 31 oktober till 4 november.

### Mätning

- `kalibrering/omraden_last.py` med tolv kaptener i fyra hav: under 900 MB i värsta omstarten, processorn inte märkbart högre än förut. **Skriv ner siffran: den sätter gränsen för passen i V4.**
- Minnestoppen vid ombyggnaden av Clyde, det tyngsta havet.
- Världens längd i verklig tid med botar i flera hav.
- `snabbvarld.py` och `varld.py`: haven i fred. Siffrorna är utgångsläget för 9.2.

### Klar när

Testerna och mätningen håller, och `sparprov.py` känner världens nummer och `varldslaget.json`. `docs/SERVER.md`, `docs/historik/VARLDEN.md` och `docs/system/scenarier.md` är uppdaterade.

**Före utläggningen** ska dötiden i fred nå 9.2:s riktmärke i alla fyra haven (median högst cirka 5 min, 95:e percentilen högst cirka 15 min, väggtid i tid 10). Sedan frågan till kaptenen om omstarten.

## V3: världskartan

### Vyn

En egen vy i webbklienten, `världskarta`. Den är undantaget från regeln om inga nya vyer. Verkstaden `ui/` får den inte.

| Hur den öppnas | |
|---|---|
| Ord ombord | `världskarta`, `världskartan` eller `världen`, från vilken plats som helst. `karta` är redan sjökortet och förblir det |
| Från hytten | En rad, "Världskartan ligger på skrivbordet", som går att klicka. Också under en överfart |
| Från menyn | Egen rad överst under VÄRLDEN. Den öppnar samma ritning som en menysida |
| Tab-ordningen | **Nej.** Tab förstorar centralens instrument, och kartan är inget instrument |
| Stänga | `Esc` eller samma ord: tillbaka till vyn kaptenen kom från. `Tab` till översikten |
| Tangenter | ← → väljer hav när orderraden är tom. I menyn går Enter tillbaka till listan med markören på havet |

Kaptenen byter inte plats i båten när han öppnar kartan. Den ger ingen order till båten, och servern får inte veta att den är öppen.

### Det den visar

- De fyra haven, vägarna mellan dem och de två passen med namn, över en grov egen kustlinje. Den är märkt "ej i skala".
- Överst världens datum och läge: "26 oktober 1962 · kris".
- Den egna båten, i sitt hav eller på väg. Under en överfart flyttas markeringen med restiden.
- Kamraternas båtar vid namn i det hav staben skickat dem till, eller på vägen mellan två.
- Vid det valda havet, som text: namnen, läget och hur gammal uppgiften är. Texten räcker också för en skärmläsare.

**Aldrig:** fiendens lägen, beredskapens siffra, jakter, att en båt blivit upptäckt, exakta lägen (x, y), eller att en båt blivit omplacerad: den syns som en vanlig överfart.

### Två källor som hålls isär

**I menyn** står kaptenen utanför båten och ser stabens läge nu. `/k114/omraden` får `batar: [{namn, slag}]` per hav och `pa_vag: [{namn, fran, till}]`. De tas ur havens lägesfiler och `Crossings.posts`, så inget stängt hav öppnas, och ett läge från en äldre värld räknas inte. `pa_vag` vinner om en båt finns på båda ställena. En båt vars kapten varit borta visas dämpad i ett dygn och sedan inte alls. `slag` skiljer spelare från medbåtar.

**Ombord** visar kartan bara det båten hört:

- Läget står i ordern när kaptenen går ombord.
- Sedan kommer ändringar i telegram vid nästa sambandstillfälle: "B-130 HAR GÅTT TILL NORSKA HAVET." Staben samlar dem till högst ett telegram per tillfälle.
- `Knowledge` minns det med tiden, och kartan skriver "enligt staben den 26, kl. 14.00". En båt som ligger djupt har alltså en gammal karta. Menyns data får aldrig användas ombord.

### Det som byggs

- **`web/client/src/varldskarta.ts`:** ritningen som en ren funktion till SVG, som sjökortet. **`vyer/varldskarta.ts`:** vyn. **`sidor.ts`** och **`meny.ts`:** menysidan. Orden i `vyord.ts`, handboken och `ord.json`.
- **`web/exportera.py`:** haven, vägarna och passen ur `sim/overfart.py`, så att de står på ett ställe. Passen är punkter redan nu, inför V4.
- **`sim/knowledge.py`, `sim/campaign.py`:** stabens uppgifter om andra hav, som händelse på bussen och telegram.
- **Kontraktet:** en ny liten vy i `GameView`, `NAMES`, `GameHost` och `remote.VIEWS`, och i `web/typer.py`. Den skickas bara när den ändrats. Fältet är valfritt, så `PROTOCOL` höjs inte.
- **Lobbyn** lägger båtarnas namn och hav i `varlden`.

Utan världen (uppdragen i webbläsaren) svarar ordet att kartan bara finns i världen.

### Sparfiler

Nya fält med standardvärden, ingen omstart. Prova mot de sparade världarna med `sparprov.py`.

### Tester

- `/k114/omraden` läcker varken nyckel, hash, id, läge eller omplacering.
- En båt utan mottagning ser inget nytt. Efter telegrammet gör den det.
- Importgränserna gäller: kunskapen når aldrig sanningen. `tests/test_protocol.py` och `test_klientkontrakt.py` följer med.
- Vitest på ritningen: tomt, tolv båtar i olika hav, åtta i ett, på väg, dämpade. E2e: ordet, klicket, Esc och menyn. Nya referensbilder, ljust och mörkt.

### Mätning

Sändningens storlek per båt före och efter, och att menyn med tolv kaptener inte öppnar något stängt hav.

### Klar när

Kartan går att öppna på de tre sätten, visar rätt sak ur rätt källa, och testerna är gröna. Undantaget (en ny vy för kartan, kaptenens ja 2026-12-22) skrivs in i `CLAUDE.md` i samma steg.

## V4: spelbara pass

### Det spelaren märker

Halva vägen går i hytten, sedan väcker starpom: "Kapten, vi är vid Björnöpassagen." Kaptenen för båten ungefär 21 nm förbi hydrofoner, flyg och ett bevakningsfartyg. På andra sidan går resten i hytten. Djupt och långsamt är säkrast, fort är snabbast, och ett handelsfartyg över linjen är en lucka som navigatören föreslår.

I tid 10 tar passet 10–30 minuter. Barents till Clyde går genom båda passen, alltså 20–60 minuter. I dag tar varje resa högst två.

**Att bli hörd ska främst kosta en jakt** och höjd beredskap i nästa hav, som `detected` gör i dag, inte båten. Staben skickar själv båtarna den här vägen när patrulltiden är ute, så passet får inte bli en förlust som kaptenen inte valt.

### Haven

| | Björnöpassagen (`bjorno`) | GIUK (`giuk`) |
|---|---|---|
| Storlek | 24 × 24 nm | 24 × 24 nm |
| Från norr | in från Barents i öster | in från Norska havet i norr |
| Till | Norska havet, ut i väster | Clyde, ut i söder |
| Hydrofonlinjen | nord–syd | öst–väst |
| Botten | bank i norr, ränna i söder | rygg med en ränna |
| Trafik | fiske, gles led | fiske, handelsled |

Åt andra hållet byter kanterna plats. Korten är spelets, inte sjökortens. Kontrollera uppgifterna om bevakningen i oktober 1962 innan texterna skrivs.

### Det som byggs

- **`sim/harbor.py`:** hydrofonlinje åt valfritt håll, eget djup (standard 40 m) och larm per båt. Dagens beteende är standard, och ingen ny slump dras i sundet eller Clyde.
- **`sim/passteatern.py`:** `PassTheatre(WorldTheatre)` utan konvojkalender, uppgifter, patrulltid, vanlig hemkallelse och omplacering. Den tar larmen, styr ett flygplan i taget och högst två bevakningsfartyg, och följer världens läge. Ordern gäller från första sekunden.
- **`sim/overfart.py`:** passets halvor i en egen tabell, `PASS_LEGS`. `LEGS`, `next_step`, `ONWARD` och `begär` ändras inte: passen är mellansteg, aldrig mål. Packningen får `final`.
- **`stations/passage.py`:** starpom säger bara det besättningen märkt. Dagens rad "Sonar hörde pingar" när `detected` är sant vore i ett spelat pass sanning som läcker.
- **`server/omrade.py`, `app.py`:** `boats_of(key)` ger 8 i haven och **4 i passen**. Ett pass tar bara emot överfarter eller den som redan har sin båt där.
- **Klienten:** "Fortsätt i Björnöpassagen", och kartan visar båten i passet.

**Två listor i servern, inte en:**

| Lista | Vem läser |
|---|---|
| Alla processer lobbyn känner: hav och pass | `Area`, `Areas.enter`, `boat_of`, `_elsewhere`, `_lost_place`, `restart`, admin och sparprov |
| Haven som går att välja | `status`, menyn, omplaceringens mål och utläggningsprovet |

När båten gått in i passet stryks överfarten hos lobbyn. Går `_elsewhere` då bara igenom haven syns båten ingenstans, och kaptenen kan få en andra.

**Passet är inte bestående.** När den sista båten lämnat det kastas havet. Nästa överfart bygger ett nytt på världens datum, med ny trafik men samma kort. Ligger en båt kvar utan kapten finns passet kvar och byggs om som ett hav (V2), med båten vid inträdeskanten. Skott i passet räknas i världens läge, och passet följer världens slut.

**Dagens uträknade pass finns kvar** (`resolve`): när staben omplacerar båten, när passet är fullt eller minnet knappt, för en medbåt, för båtar som redan var på väg vid utläggningen, och enligt kaptenens svar när starpom får ta passet.

### Minnet avgör formen

Med dagens siffror ryms inte två passprocesser: 866 MB av 900 ger 17 MB var, och en tom process är cirka 50. Gränsen per pass är **(900 − värsta omstarten efter V2) / 2**. Prova den i delsteg b, med båtar i passen när servern startar om. Håller den inte, i tur och ordning:

1. båda passen i en process
2. högst ett pass öppet i taget, annars det uträknade
3. en fråga till kaptenen om mer minne

### Delstegen

| | Vad | Klart när |
|---|---|---|
| a | Hydrofonlinjen | Fingeravtrycket oförändrat |
| b | `bjorno` lokalt med `PassTheatre`, mätskriptet och minnesprovet med en attrapp för servern | Målen och minnesgränsen nås. **Annars stannar steget här** |
| c | Delad resa och packning, det uträknade passet, starpoms rader | Ingen båt dubblas eller försvinner |
| d | Servern och klienten | Sparprov och e2e gröna |
| e | `giuk` på samma grund, och hela vägen med två pass | Målen för hela vägen |
| f | Lasten med fyra hav och två pass | Inom gränserna |

### Sparfiler

Passen får egna filer. Haven ska inte behöva börja om: prova mot riktiga sparfiler. Reparationer räknas bara för den tid varje halva tar, så att passet inte ger gratis lagning.

### Tester

- Processen och lobbyn dödas i varje led av resan: alltid exakt en båt.
- Båt i Björnöpassagen, välj Karibien i menyn: frågan om att lämna båten kommer.
- Spara mitt i passet ger samma fortsättning.
- Det kommer aldrig uppgifter eller konvojer i ett pass.
- Kriget bryter ut mitt i passet: insatsreglerna ändras genast, och kaptenen får veta det utan att behöva gå upp med masten under flyget.
- Fullt pass, full värld efter första halvan, och en gammal klientsida.

### Mätning

Nytt skript `kalibrering/passet.py`: 16 frön, båda hållen, i fred, kris och krig. Botar: passiv, ja, smyg (5 kn på 200 m), fort (16 kn på turbin) och verktyg. Körs i Actions.

| Mått | Mål |
|---|---|
| Hörd av linjen, smyg | 5–20 % |
| Hörd av linjen, fort | minst 60 % |
| Verktygsboten förlorad i krig, hela vägen med två pass | högst 1 av 16 |
| Ja-boten förlorad i krig, hela vägen med två pass | högst 2 av 16 |
| Ja-boten förlorad i krig, ett pass (delsteg b) | högst 1 av 16 |
| Förlorade i fred, alla botar | 0 |
| Grundstötningar | 0 |
| Första händelsen i tid 10 | inom 10 verkliga minuter |
| Ett pass i tid 10 | 10–30 minuter |
| Minne, värsta omstarten | under 900 MB |
| Processor, tolv kaptener i tid 10 | under 1,2 kärnor på servern |

Sexton frön skiljer dåligt på en och två förluster: kör 32 om resultatet ligger på gränsen. Ett litet räkneprov utan trafik talar för 40 m djup och 2–3 nm mellan hydrofonerna: smyg 5 kn hördes i 8–14 %, turbin 16 kn i 100 %. Det är en startpunkt, ingen kalibrering. Mät också en skadad båt.

### Klar när

Båda passen når målen, lasten ryms, och kaptenen har fått siffrorna inför frågan om utläggning.

## Det 9.2–9.6 och M10 måste veta

**9.2–9.6**

- Alla hav börjar i fred, i 24 h speltid med förslaget. Karibien och Norska havet börjar inte längre i kris: konvojer är inga mål då. **Takten måste bära också i fred**, och riktmärket mäts i fred, kris och krig. Clyde och Barents har i dag inga uppgifter alls under patrullen.
- 9.2 läggs ut med V1 och V2.
- Uppläggen måste gå att lägga ut efter det gemensamma läget: `possible` ska säga nej till ett anfall i fred.
- Havet kan byggas om när kaptenen varit borta länge. Ett pågående uppdrag försvinner då, och staben ger ett nytt. Spara inget om uppdraget utanför havet.
- Begäran om uppdrag "när man är ensam" gäller ensam i havet, inte i världen.
- Tid läses ur `Epoch`, aldrig ur områdets `date` eller `start_clock`.

**M10**

- M10.1 ändras inte: botkaptenen läser bara `GameView`.
- Medbåtar räknas inte som kaptener när läget tippar, i takten, i taket på tolv, eller när lobbyn avgör vem som har en levande båt i världen.
- De får namn ur havets tolv och flyttas inte vid en ombyggnad: nya läggs ut i stället.
- På kartan har de eget `slag`. I passen finns inga medbåtar, och går en mellan hav används det uträknade passet.

**E1–E6:** kartans och passens ord ligger i `ord.json` och i stationernas fraser, så att de går att översätta där.

## Riskerna

1. **Långsam start.** Fred i alla hav kan bli händelselös. Kortare fred och 9.2 i samma utläggning är svaret, och riktmärket i fred är ett krav.
2. **Minnet.** Värsta omstarten är redan 866 MB av 1 GB. V2 mäter och sätter gränsen, V4 b prövar den före servern.
3. **Några få avgör för alla.** Två främlingar i var sitt hav räcker för att tippa läget. De två nya villkoren ger alla tid att uppleva krisen. Mät hur ofta det händer.
4. **Världen tar slut medan någon är borta.** Med 10× i det främsta havet varar den minst 32 timmars spel, men den som är borta en vecka kan komma tillbaka till en ny värld. Han får veta varför.
5. **Hav som ligger efter.** Ett hav i 1× kan ha krig medan dess egen almanacka säger den 26. Den som varit borta under 8 timmar kan också ligga flera dygn efter. Det finns ingen hård gräns utan att någon bromsas eller förlorar sin plott.
6. **Den som varit borta över natten** kan förlora plotten och uppgiften. Starpom och utloggningstexten måste säga det tydligt.
7. **Dubbla eller tappade händelser och båtar.** Slumpade id:n, spara före sändning, det nya havet på disken innan det gamla ersätts, och prov som dödar processerna i varje led.
8. **Uppspelningen.** Varje ny väg in i havet måste stå i journalen, men inget som ändras var femte sekund.
9. **Tillbakagång.** Den förra koden läser inte version 9. Kopian i `fore-varlden/` är enda vägen tillbaka, och det som spelats efter utläggningen går då förlorat.
10. **Passet kan bli tomt, eller för farligt.** V4 b avgör om det bär innan servern byggs.

## Osäkert

- Räkneproven är små: ett frö, en båt eller en rak linje, på en Mac som byggde annat samtidigt.
- Ombyggnaden med flera båtar i samma hav är inte prövad.
- Talen 12 h, 8 timmar, 1,4 i beredskap, 3 h mellan telegrammen och 60 minuter efter slutet är förslag.
- Hur mycket minne det sparar att öppna haven i tur och ordning, och vad ett pass kostar, är uppskattat.
- Hur passen bevakades i oktober 1962 är inte kontrollerat mot källor.

## Kaptenens svar på frågorna

**Besvarade 2026-12-22: alla nio förslagen gäller.** Det som står under "Stoppar" stoppar alltså inget längre, och "om kaptenen säger ja" i planen är ett ja. Världarna får börja om en gång, vid utläggningen av V1, V2 och 9.2 tillsammans. Själva utläggningen kräver ändå hans ord när den är klar.

1. **Får de pågående världarna börja om när V1 och V2 läggs ut tillsammans med 9.2? Kaptenerna förlorar sina båtar och får veta varför. Att gå tillbaka till den förra versionen efteråt kräver kopian som servern tar före bytet, och det som spelats sedan dess går då förlorat.**
   - Förslag: Ja, en enda gång för alla tre. Då börjar alla verkligen i fred samma ögonblick. Alternativet, att ta in dagens hav, kräver mer kod, och ett hav kan då gå från fred till krig över en natt.
   - Stoppar: Utläggningen efter 9.2. V1, V2 och 9.2 kan byggas utan svaret.

2. **Vilken dag börjar världen? Den 20 oktober ger 46,5 h fred (cirka 4,7 verkliga timmar i tid 10), nästan en hel patrull utan tillåtna mål. Den 21 oktober kl. 19.00 UTC ger 24 h (cirka 2,4 timmar).**
   - Förslag: Den 21 oktober: freden räcker en kväll, och samma patrull får uppleva krisen.
   - Stoppar: Inget i bygget: det är en konstant, och V1 byggs med den 21. Svaret behövs före utläggningen.

3. **Får det hav som ligger främst gå högst 10× så snart någon annan har en levande båt i världen? Annars kan en ensam sovande kapten i 60× ta världen från fred till slut på 5,4 verkliga timmar. Med regeln varar den minst 32 timmars spel.**
   - Förslag: Ja. Hav som ligger efter får fortfarande gå i 60×, och den som är ensam i världen också. Priset är att 6 h vila tar 36 verkliga minuter i stället för 6 för den som ligger främst.
   - Stoppar: V2, bara taket för takten.

4. **I dag kan två personer med fyra skott på ungefär en timme ta läget från fred till krig, och skott i självförsvar räknas med. Nu gäller det alla fyra haven. Ska spelarna kunna tippa läget högst ett steg per dygn i världens tid, och ska självförsvar sluta räknas?**
   - Förslag: Ja till båda. Regeln om två kaptener eller tre händelser är kvar, men alla hinner uppleva krisen. Kalendern ändras inte.
   - Stoppar: V1, bara de två villkoren. Utan svar gäller dagens regel.

5. **Kärnladdningen är förbjuden men går att avfyra med upprepad order, och avslutar i dag havets epok. Vad ska hända i den gemensamma världen?**
   - Förslag: Bara skyttens patrull tar slut, och skottet räknas som en vanlig allvarlig händelse som aldrig tippar läget ensam. Annars kan en enda kapten avsluta världen för alla tolv.
   - Stoppar: V1, bara den delen. Utan svar blir dagens beteende kvar.

6. **Hur länge ska en kapten kunna vara borta innan havet flyttas till världens datum? Då är båten kvar, men plotten, loggboken och uppdraget börjar om.**
   - Förslag: 8 timmar i verkligheten, och bara om havet dessutom ligger minst 12 h efter. En paus eller en middag kostar då inget. Nackdelen är att almanackan i havet kan ligga flera dygn efter under tiden; läget är ändå gemensamt.
   - Stoppar: Inget i bygget: det är en konstant, och V2 byggs med 8 timmar.

7. **Överfarten mellan Clyde och Karibien sägs ta 9 dygn, men båten kommer fram på världens datum, nästan samma dag. Ska besättningen sluta säga antalet dygn?**
   - Förslag: Ja. Hytten och starpom säger vägen och passet men inga dygn. Väntan i verkligheten och reparationerna på vägen är som förut.
   - Stoppar: V2, bara texterna om överfarten.

8. **Får världskartan i menyn, som är öppen för alla utan inloggning, visa kamraternas båtnamn per hav?**
   - Förslag: Ja, namn och hav men aldrig läge. Båtar vars kapten är borta visas dämpade i ett dygn och sedan inte alls. Alternativet är bara antalet båtar, som i dag.
   - Stoppar: V3, menyns del av kartan.

9. **Får starpom ta båten genom ett pass med dagens uträknade risk, i stället för att kaptenen spelar det? Barents till Clyde går genom båda passen: 20–60 minuter i tid 10 mot några minuter i dag, och i krig en risk att förlora båten (målet är högst 1 av 16 för en skicklig bot på hela vägen).**
   - Förslag: Ja när staben själv skickar båten vidare, men inte när kaptenen begärt resan. Då blir passet aldrig en påtvingad förlust, och den som vill dit får spela det. Omplacerade båtar och fulla pass räknas alltid ut.
   - Stoppar: V4, från delsteg c (den delade resan).

## Uppdragen till byggarna

### V1: Gemensamt läge: en kris och ett krig för hela världen

Läs docs/historik/PLAN_EN_VARLD.md (Arkitekturen och V1), CLAUDE.md, sim/epok.py, sim/campaign.py (new_phase, already, CrisisNews, _recall_due_for, step), sim/area.py (Readiness), server/omrade.py, server/overfarter.py och server/app.py. Bygg på egen gren om utläggning 3 inte är gjord: V1 får inte följa med den.

Bygg:
1. server/varldslaget.py med <datamapp>/varldslaget.json. Lobbyn är enda skrivare. Den håller världens nummer, rev, världstiden W, läget och stegen, händelserna, kaptensnumren, havens W, mottagna id:n, förra slutet och ägarna som inte fått veta det.
2. W är sekunder sedan världens start, en konstant. Förslag: 21 oktober 1962 kl. 19.00 UTC (krisen W 86400, kriget 559800, slutet senast 1164600). Svarar kaptenen den 20 oktober 20.30: 167400, 640800, 1245600. Epoch får base_s, start_clock och led (standard False: avgör själv som i dag). Alla fyra haven börjar i fred. Epoch.at, day, _schedule, adef, _clock samt sea_date och sea_day läser epokens klocka. horizon och sea_end räknas ur krigets W + 7 dygn när kriget börjat.
3. Tippregeln som en ren funktion i sim/epok.py, delad av lobbyn och haven: två kaptener eller tre händelser inom 24 h, aldrig en ensam. Händelsens tid är världens datum vid mottagandet. Lobbyn delar ut kaptensnumren och skickar dem med enter. En uppgång på signaler lugnar bara sitt eget hav. Båtar utan ägare räknas inte. Säger kaptenen ja: högst ett steg per 24 h världstid genom spelarna, och skott i självförsvar (_defence) räknas inte. Finns inget svar: dagens regel, och säg det.
4. Ramen v upp (W högst var 5:e verklig sekund, händelser med id och revision, sparade före sändning, omsända tills de kvitterats) och ordern varlden ned (hela läget med rev, vid ändring och före varje enter, i rummets journal och i kalibrering/spela_upp.py). Andra havs W går aldrig i varlden.
5. Första raden på stdin är varlden. Starta asyncio först, läs den med samma StreamReader som sedan läser orderna, skapa Area och fortsätt i _serve. Ett vanligt sys.stdin.readline sväljer enter. Testa med en riktig process och båda raderna i samma skrivning.
6. Händelser i andra hav: en egen term i beredskapen som aldrig lyfter nivån över 1,4 (NOTICE_AT[0] är 1,5) och inte flyttar Readiness.t. Telegram utan båtnamn högst var 3:e h (6 h i krig), det nyaste ersätter det förra i kön. Stegen bär [hav, båtens namn], och slutrapporten säger dem.
7. Slutet: 24 h före i världstid lägger alla hav ÅTERVÄND i kön oavsett egen klocka (inte ONWARD). Vid slutet höjs numret; öppna hav med kaptener spelar klart i högst 60 verkliga minuter och visar sedan slutrapporten som i dag. lage.json får världens nummer, och boat_of, place_free, has_room och status räknar ett äldre läge som ett tomt hav. Lobbyn skickar skälet till ägarna via enter. Att alla åtta båtar i ett hav är slut avslutar inte längre världen.
8. Kärnladdningen enligt kaptenens svar. Finns inget svar: lämna dagens beteende och säg det.
9. Första starten utan varldslaget.json: kopiera omraden/ och overfarter.json till fore-varlden/ innan något öppnas. Beskriv i docs/SERVER.md hur den läggs tillbaka.
10. Texterna i AREA_MENU, FROM_PEACE, FROM_CRISIS, next_start, epoch_outcomes och klientens nasta. Rätta kalibrering/sparprov.py:280 (rapporter ska vara kontakter).

Områdesfilen version 8 till 9 med migrering. Höj inte sim.state.EPOCH: det väntar på kaptenens ja. Rör inte AreaDef.date, start_clock, Calendar.draw eller make_traffic. Allt nytt i sim/ villkoras med World.epoch.

Tester enligt planens V1. Klar när hela sviten är grön i Actions, fingeravtrycket är oförändrat, uppspelningen stämmer över ett lägesbyte och två lokala hav byter läge inom 10 verkliga sekunder. Uppdatera docs/ANDRINGAR.md, docs/SERVER.md och docs/system/scenarier.md. Committa per delsteg. Pusha inte main och lägg inte ut.

### V2: Gemensamt datum: vilande hav byggs om på världens dag

Kräver V1. Läs docs/historik/PLAN_EN_VARLD.md (V2), server/omrade.py (_open, _resume, _new_epoch, _build, _arrive, _abandoned, renew_boat, IDLE_LEFT), server/sparande.py, server/omplacering.py, server/handelser.py (Watch.shooters), sim/scenario/inpassering.py, sim/scenario/varld.py (world_patrol_room, renewed_boat), sim/world.py (boarded_t, boat_patrol_end), sim/sea.py (wake), sim/net.py (Room.scale) och sim/stations/passage.py.

Bygg:
1. Ombyggnaden i Area._open när havet ligger minst 12 h efter världens datum, den siste kaptenen varit borta minst 8 timmar verklig tid (eller kaptenens svar) och ingen spelares skarpa torped är i vattnet. Ordningen: packa levande båtar med ägare, släpp det gamla havet, bygg nytt med W, läget och stegen, lägg in båtarna med renew_boat på platsen med samma namn när den finns, länka den gamla filen till arkivet som ombyggd (tre behålls) och skriv det nya med Store.save. Säkerhetskopiorna rörs inte och end_epoch används inte. En båt som brutit freden avslutas i stället.
2. Följer med: världens nummer, owners, seen oförändrad, former, fransagna, posts, arrived, public, kaptensnumren, omplaceringarnas tider, båtens bound och en order om överfart eller omplacering, som ges igen.
3. Epoch ska kunna börja i kris, i krig och mitt i kriget. _schedule får lägets början som argument, delad av open och _begin; det som passerat går till already, resten till due. sea_end ur krigets W. already lägger linjen och golvet på plats och hoppar över vänd och styrka som passerat.
4. Dela pack i båtens skick och resan. Använd patrulltid i mission["used_s"][båt], som boat_patrol_end, _recall_at och sea_h räknar med. boarded_t blir aldrig negativ. Egen rad från starpom om ombyggnaden, på svenska och ryska. IDLE_LEFT och utloggningstexten säger när staben flyttar båten.
5. Takten: det främsta havet (mindre än 1 h efter världens datum, hävs över 2 h) går högst 10x när en annan spelare har en levande båt i världen och varit inne de senaste 24 timmarna. Hav som ligger efter, och den som är ensam i världen, får 60x. Lobbyn skickar varldstakt bara när svaret ändras, utan rev och utan journalrad. Platsraden säger skälet. Säger kaptenen nej: ingen spärr, och skriv vad det betyder för världens längd. Logga skillnaden mellan haven.
6. BOAT_NAMES till 48 namn, nya sist, tolv per hav. varlden bär namn som är upptagna i andra hav och på väg; free_name undviker dem.
7. Datum efter 31 oktober rätt i almanackan och order_day. /k114/omraden får varlden {datum, lage, nummer}, menyns beredskapsrad följer servern, och ett stängt havs gamla datum visas inte.
8. Överfartens dygn enligt kaptenens svar. Finns inget svar: lämna texten och säg det.
9. Lobbyn startar nästa havs process först när den förra är laddad. Mät före och efter.
10. sparprov.py ska känna världens nummer och varldslaget.json.

Tester enligt planen i alla fyra hav, över krisen, över kriget och mitt i kriget, med processen dödad i varje led av ombyggnaden, med spara, läs och 24 h framåt och med uppspelning. Mät lasten med tolv kaptener i fyra hav (under 900 MB i värsta omstarten; skriv ner siffran för V4), minnestoppen när Clyde byggs om, världens längd med botar i flera hav, och haven i fred som utgångsläge för 9.2. Klar när sviten är grön, fingeravtrycket oförändrat och mätningen håller. Höj sim.state.EPOCH till 2 bara om kaptenen sagt ja till omstarten. Lägg inte ut: V1 och V2 går ut tillsammans med 9.2, när dötiden i fred når riktmärket i alla fyra haven, efter en egen fråga.

### V3: Världskartan som egen vy i webbklienten

Byggs efter 9.6 och kräver V1 och V2. Läs docs/historik/PLAN_EN_VARLD.md (V3), web/client/src/vyer/vy.ts, vyord.ts, skarm.ts, avdelningar.ts, meny.ts, sidor.ts, sim/knowledge.py, sim/protocol.py, sim/remote.py och server/omrade.py (Areas.status). Kaptenen har godkänt en ny vy i webbklienten; ui/ får den inte.

Bygg:
1. Vyn världskarta med orden världskarta, världskartan och världen. karta förblir sjökortet. Inte i Tab-ordningen. Esc eller samma ord går tillbaka till förra vyn, Tab till översikten, vänster- och högerpil väljer hav på tom orderrad. Kaptenen byter inte plats i båten. Klickbar rad i hytten, också under en överfart. Egen rad överst under VÄRLDEN i menyn som öppnar samma ritning som en sida; Enter där går tillbaka till listan med markören på havet.
2. Ritningen som en ren funktion till SVG i web/client/src/varldskarta.ts: fyra hav, vägar, två pass, egen grov kustlinje, märkt ej i skala, datum och läge överst, egen båt (flyttas under överfarten), kamraternas båtar per hav eller på väg, och samma uppgifter som text. Hav, vägar och pass exporteras ur sim/overfart.py med web/exportera.py.
3. Menyns källa: batar {namn, slag} per hav och pa_vag {namn, fran, till} i /k114/omraden, ur lägesfilerna och Crossings, utan att öppna något hav och utan båtar från en äldre värld. pa_vag vinner vid dubblett. Borta-båtar dämpade i ett dygn, sedan borta. Följ kaptenens svar om namnen; finns inget svar: visa bara antalet.
4. Källan ombord: bara det som kommit i ordern vid inträdet och i telegram, högst ett samlat telegram per sambandstillfälle, lagrat i Knowledge med tiden och visat som enligt staben. Ny liten vy i GameView, NAMES, GameHost och remote.VIEWS, skickad bara när den ändrats, som valfritt fält så att PROTOCOL inte höjs. Menyns data får aldrig användas ombord. Utan världen svarar ordet att kartan bara finns i världen.

Aldrig fiendens lägen, beredskapens siffror, jakter, exakta lägen, id:n, hashar eller att en båt omplacerats. Tester enligt planen, nya referensbilder, sparprov utan omstart, fingeravtrycket oförändrat. Uppdatera handboken, README på båda språken och docs/system/vyer.md. Föreslå raden om undantaget i CLAUDE.md för kaptenen, ändra den inte utan hans ja.

### V4: Spelbara pass: Björnöpassagen och GIUK

Byggs efter V3. Läs docs/historik/PLAN_EN_VARLD.md (V4), sim/overfart.py, sim/harbor.py, sim/air.py, sim/campaign.py, sim/stations/passage.py, sim/scenario/inpassering.py, sim/scenario/sundet.py, server/overfarter.py, server/omrade.py och server/app.py. Bygg delstegen i ordning och committa efter varje.

a) Hydrofonlinjen: valfritt håll, eget djup (standard 40 m), larm per båt. Dagens beteende är standard och ingen ny slump i sundet eller Clyde; fingeravtrycket oförändrat.
b) Området bjorno (24 x 24 nm, linje nord-syd, fast kort) och PassTheatre i sim/passteatern.py: inga uppgifter, konvojer, patrulltid, vanlig hemkallelse eller omplacering; ett flygplan i taget och högst två bevakningsfartyg efter världens läge. Att bli hörd ger främst jakt och höjd beredskap i nästa hav. Mätskriptet kalibrering/passet.py med 16 frön (32 på gränsen), båda hållen, fred, kris och krig, i Actions; ja-boten högst 1 av 16 förlorad i krig. Minnesprovet: högst (900 MB minus värsta omstarten efter V2) / 2 per pass, prövat med båtar i passen vid en omstart med en attrapp för servern. Håller det inte: pröva båda passen i en process, sedan högst ett pass öppet i taget, sedan en fråga till kaptenen. Nås inte målen: stanna, rapportera siffrorna och bygg inte servern.
c) Resan delas med tabellen PASS_LEGS. LEGS, next_step, ONWARD och begär ändras inte. Packningen får final. Reparation bara för den tid varje halva tar. Starpom säger bara det besättningen märkt. resolve är kvar för omplacerade båtar, fullt pass, knappt minne, medbåtar och äldre överfarter, och enligt kaptenens svar när starpom tar passet.
d) Servern med två listor: alla processer lobbyn känner, hav och pass (Area, Areas.enter, boat_of, _elsewhere, _lost_place, restart, admin, sparprov), och haven som går att välja (status, menyn, omplaceringens mål, utläggningsprovet). boats_of(key) med 4 platser i passen och 8 i haven, inträde bara med överfart eller egen båt där. Passet kastas när sista båten lämnat det och byggs nytt på världens datum. Klienten: Fortsätt i Björnöpassagen, och båten på världskartan. Test: båt i passet, välj Karibien, få frågan om att lämna den.
e) giuk på samma grund, linje öst-väst. Mät hela vägen Barents till Clyde med två pass i krig: verktygsboten högst 1 av 16 förlorad, ja-boten högst 2 av 16.
f) Lasten med fyra hav och två pass: under 900 MB i värsta omstarten, under 1,2 kärnor med tolv kaptener i tid 10.

Tester: döda processen och lobbyn i varje led av resan (alltid exakt en båt), spara mitt i passet, krigsutbrott i passet, full värld efter första halvan, gammal klientsida, och att haven inte behöver börja om. Kontrollera de historiska uppgifterna om passens bevakning innan texterna skrivs. Lägg inte ut utan kaptenens ja.
