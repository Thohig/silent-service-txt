# Kön: det som återstår

Läget 2026-12-22 kl. 09.44: K1 är byggt. Stegen byggs i den här ordningen, ett i taget: bygg, granska,
rätta, hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här. De fullständiga
uppdragen till den som bygger står i köns skript (`.claude/workflows/m5-m7.js`, bara på utvecklarens dator); den här filen
ska räcka för att skriva dem på nytt. Tiderna är uppskattningar.

| Ordning | Steg | Tid |
|---|---|---|
| 1 | *Utläggning 2* | |
| 2 | **L1–L3** ljuden | 3 h |
| | *Utläggning 3* | |
| 3 | **B1** Archipov-ögonblicket och patrullrapporten | 1 h |
| 4 | **R1–R6** båten som karta och avdelningarna | 4,5 h |
| 5 | **9.1** scenariots upplägg i världen, **D1** väderomslaget och sonarbojarna | 3 h |
| 6 | **9.2–9.6** takten och uppdragen i de fyra haven | 8 h |
| 7 | **M10.1–M10.3** medbåtarna | 7 h |
| 8 | **E1–E6** engelskan | 7 h |

## Beslutade utläggningar

Main pushas bara på kaptenens ord, ett ja per utläggning. Båda är godkända men inte gjorda:

- **Utläggning 2** efter K1 (ja 2026-12-22): 7.8, G2–G4, A4, U1, U2, S1 och K1.
- **Utläggning 3** efter L3 (ja 2026-12-22).

Villkor: hela sviten grön på exakt den commit som ska ut, `kalibrering/sparprov.py` mot den utlagda commiten felkod 0, och
ingen sparad värld börjar om (annars frågas kaptenen först). `BOATS` förblir 8 per hav.

## L1–L3, ljuden

Bara ljudet ändras; loggen, rapporterna och `sim/` är desamma, och ljudet säger aldrig mer än besättningen vet. Resultatet
visas i siffror, ingen har lyssnat.

- **L1, hur ofta.** Pingarna högst ungefär 3 per minut i snitt när ingen är nära (uppmätt 6–11, som mest 58); en rapport
  släpper fram några pingar från just den källan. Stridslarmet bara vid fara: torped, plask eller laddningar nära, snabb eller
  mycket stark ping nära, kärnladdning (uppmätt 16–26 per timme). Isen 1–2 per minut (uppmätt ~10). Faran gallras aldrig bort.
- **L2, kvaliteten.** Mellanregister (150–800 Hz) i explosionerna, reaktorn och turbinen; tre eller fyra varianter av ping,
  explosion, plask, is, brott och skott; svagt signalöverskott ger dovare ljud med mer eko; propellrarnas takt efter plottets
  skattade fart när den är god eller säker; knak och dropp oregelbundet i stället för i slingan på 6 s. Under ~2,5 MB.
- **L3, det som saknas.** Ljud för helikopterns sänksonar, slammer och omladdning; ett test att inget slag är tyst av
  misstag. Skilda volymer för larm, hydrofon och bakgrund i inställningarna. Namnen i `AVDELNINGSLJUD` hålls stabila för R1–R6.

## B1, berättelsen

- **Archipov-ögonblicket.** Efter lång jakt (t.ex. över 2 h), med övningsladdningar och utan samband länge, tar
  kärnvapenrådet upp frågan, och starpom säger sitt ("De fäller övningsladdningar. Det är ingen attack."). Kaptenen väljer;
  kärnladdningen kräver upprepad order och föreslås aldrig. Båda vägarna får följder i epoken. Högst en gång per patrull, i
  en minoritet av långa jakter, ur kunskapen och utan manus.
- **Patrullrapporten.** Slutrapporten inleds med 3–5 meningar prosa av starpom ur kunskapen och loggboken, aldrig sanningen.

## R1–R6, båten som karta

Kaptenen befinner sig någonstans i båten: 1 torpedrummet, 2 kojerna och mässen, 3 centralen (översikten), 4 radiohytten,
5 maskinrummet, och tornet (utsikten). Ingen avdelning 6.

**Beslutat:** avdelningarna är **text och ljud**, inga bilder av rummen, inga figurer. Bara båtremsan ritas. Ingen ny vy (hyttens
vy med rum), inga personligheter, ingen moral eller trötthet, ingen reaktorpanel. Allt ur båtens tillstånd och kunskapen.
Tiden går fortare utanför centralen tills något händer, och vakthavande kallar vid larm, förslag och telegram.

- **R1** båtremsan i alla vyer (var kaptenen är och var något händer; klick går dit), rörelserna med pilarna på tom orderrad,
  `gå <rum>`, `avdelningarna` (`hytt` kvar), Esc till centralen; platsen sparas med båten; de färdiga rumsljuden kopplas in.
- **R2** torpedrummet: tuberna, omladdningen steg för steg, skottet, trådens trumma.
- **R3** maskinrummet: turbinen, pumparna, skadorna ur skadekontrollen.
- **R4** radiohytten: morsen, femsiffergrupperna, rapporten som sänds, Radio Moskva i ytläge, krisens nyheter.
- **R5** kommandotornet: vattnet, ljuset och sjön uppe; mörker och kondens på djupet.
- **R6** mässens repliker ur det besättningen vet, utan namn, högst var 5:e minut, aldrig mer än loggboken säger.

## 9.1–9.6, scenarierna i världen

Grunden står i `docs/PLAN_VARLDEN_D3.md`, avsnittet M9. Scenarierna är parkerade och oförändrade; staben ger uppdragen, aldrig samma
mål åt två båtar.

- **9.1** ett scenarios styrkor läggs ut runt en båt i den levande världen, i världens tid och väder.
- **9.2** begäran om uppdrag när man är ensam, fördelningen, ordern för den som kommer in, och takten: en båt utan kontakt
  och uppdrag i 30 speltidsminuter får en ny order eller trafik mot sig. Mål i väggtid, tid 10: median ≤ ~5 min mellan
  händelser, 95:e percentilen ≤ ~15 min.
- **9.3** Karibien: Kvadrat 7, Guantánamo, konvojen, Jagade, och fraktfartygen mot Kuba (fotografera och rapportera).
- **9.4** Clyde: inspelningen av Polarisbåten och fixen vid fyrarna, med ett väntläge vid farleden som navigatören föreslår.
- **9.5** Barents: under packisen. Provturen är verkstad och blir inget uppdrag.
- **9.6** Norska havet: Duellen (för två kaptener, annars en amerikansk ubåt) och Svansen. Avslutas med världens riktmärke.

## D1, mot dötiden

- **Väderomslaget.** Barometern faller några timmar före högre sjögång; vakthavande säger det och föreslår att sända eller
  ta en fix innan.
- **Sonarbojarna.** Flyget som söker fäller bojar; sonar hör plasken, och bojarna lyssnar en tid och kan dra dit jagare.
  Förluster och undanflykter ska vara oförändrade inom bruset.

## M10.1–M10.3, medbåtarna

Datorstyrda sovjetiska båtar när spelare saknas, som **fulla botar**: en hel ubåt med eget `Game`, styrd av en botkapten. Bara i hav
där minst en riktig kapten är inne. Fyra regler:

1. Spelarna går före. Medbåtar räknas aldrig in i de tolv kaptenerna och tar ingen spelares plats.
2. De tar inte äran: de sänker sällan, och aldrig det mål en spelare har order om.
3. De skyddas som andra spelares båtar när någon skjuter på dem.
4. Ärligt: menyn och statistiken räknar bara riktiga kaptener och visar medbåtarna för sig.

- **M10.1** botkaptenen (byggd 2026-12-22, `sim/botkapten/`, inte inkopplad): bara `GameView` och de vanliga orderna, aldrig `World`; följer stabens order, flyr jakt, anfaller
  sällan, aldrig kärnladdningen. Mål: högst 1 förlust av 8, inga grundstötningar.
- **M10.2** medbåtarna i haven: ungefär fyra båtar ute per hav (1 kapten ⇒ 3 medbåtar, 4 ⇒ 0), in och ut som riktiga båtar,
  aldrig bort inom syn- eller hörhåll. Kan stängas av på servern.
- **M10.3** lasten och känslan: märks 1–3 gånger i timmen utan att öka spelarens förluster. Räcker inte processorn minskar
  servern själv antalet. Processorgränsen är 150 % sedan 2026-12-22 och höjs inte utan kaptenens ja.

Att veta inför **M10.2** (ur M10.1):

- `Botkapten.ny(frö, båt)`, `ta_befal(game)`, `step(game)` efter varje tick, `lamna(game)`. Efter en inläsning följer han med
  havet: `botkapten_i(game)` hittar honom; anropa inte `ta_befal` igen.
- Han gör ingenting medan starpom har befälet, så en medbåt måste räknas som att en kapten är ombord. Den får däremot inte räknas i
  `MAX_WORLD_BOATS` eller hålla rummets klocka igång.
- Han måste köras i samma process som havet, inte genom `RemoteGame`: stabens nya uppgift hör han som `TasksOrdered` och
  `PositionReported` på båtens buss, och de går inte över nätet (inte i `protocol.UI_EVENTS`).
- Han kan inte veta vilket mål en spelare har order om. Staben får inte ge en medbåt den anfallsordern, eller så sätts
  `kapten.vapen = False`.
- Efter en överfart: `ta_befal` i det nya havet nollställer hans tider. Omröstningen om omplacering svarar han inte på.
- Han läser översiktens och orderradens svenska ord. Översätts de (E1–E6) måste hans vy förbli svensk.

## E1–E6, engelskan

Står i `docs/ENGELSKA.md`: renderingen och klientens val, orderna, fraserna, scenarierna och telegrammen, menyn och handboken,
README och Spela. Engelska som standard utom för svenska, norska och danska webbläsare; ryskan är kvar. Sist, när alla
texter är skrivna. Till **E3** hör också krisens tidslinje dag för dag 22–28 oktober och det gemensamma telegrammet när epoken
avgörs; jämför först med det som redan finns i `sim/crisis_story.py` och `sim/epok.py`.

## När kön är klar

Ladda upp `docs/bilder/social-preview.png` på GitHub (görs för hand), uppdatera README efter den engelska versionen, och städa
arbetskopior och tillfälliga filer efter att ha frågat.
