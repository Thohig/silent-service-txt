# Kön: det som återstår

Läget 2026-12-23: utläggning 1–3 är gjorda (den senaste `2ce4b13`, ljuden). Byggt och hopslaget sedan dess, inte utlagt: 9.1, B1,
D1, R1–R6, M10.1, aldrig slut i ytläge, mätarna och knapparna i instrumenten, och tre rättade råd (`docs/ANDRINGAR.md`).
I molnet, på egna grenar från `bygg/varlden`: V1 och V2 i en session, KN2, KN3 och MV1 i en annan.
Stegen byggs i den här ordningen, ett i taget: bygg, granska, rätta, hela testsviten i Actions. Det som blir gjort förs in
i `docs/ANDRINGAR.md` och stryks här. De fullständiga uppdragen till den som bygger står i köns skript
(`.claude/workflows/ko-fran-k1.js`, bara på utvecklarens dator); den här filen ska räcka för att skriva dem på nytt.
Tiderna är uppskattningar.

| Ordning | Steg | Tid |
|---|---|---|
| i molnet | **V1**, **V2** gemensamt läge och datum (`docs/PLAN_EN_VARLD.md`) | 2–4 h |
| i molnet | **KN2**, **KN3** knappar på kontakterna och i avdelningarna, **MV1** mobilvyns första etapp (`docs/skisser/UPPDRAG.md`) | 5–7,5 h |
| 2 | **V3** världskartan, **V4** de spelbara passen | 5–10 h |
| 3 | **MV2**, **MV3** resten av mobilvyn | 5–7 h |
| 4 | ~~**M10.2–M10.3** medbåtarna i haven~~ (byggt 2026-12-23, väntar på hela sviten och sammanslagning) | – |
| 5 | **E1–E6** engelskan | 3–5 h |

## KN2, KN3 och MV1–MV3, knapparna och mobilvyn

Uppdragen står i `docs/skisser/UPPDRAG.md`. Byggs i molnet på en egen gren från `bygg/varlden`. **KN2** (knappar på kontakterna),
**KN3** (knappar i avdelningarna) och **MV1** (mobilvyn, första etappen) är byggda 2026-12-23. Kvar: MV2 och MV3, och MV1 för hand på en riktig telefon (`docs/TODO.md`).

## Beslutade utläggningar

Main pushas bara på kaptenens ord, ett ja per utläggning. Inget är godkänt just nu. När V1, V2 och 9.2 läggs ut tillsammans börjar
världarna om en gång (godkänt 2026-12-22); själva utläggningen frågas för sig.

Villkor: hela sviten grön på exakt den commit som ska ut, `kalibrering/sparprov.py` mot den utlagda commiten felkod 0, och
ingen sparad värld börjar om (annars frågas kaptenen först). `BOATS` förblir 8 per hav.

## 9.1–9.6, scenarierna i världen

Grunden står i `docs/PLAN_VARLDEN_D3.md`, avsnittet M9. Scenarierna är parkerade och oförändrade; staben ger uppdragen, aldrig samma
mål åt två båtar.

- **9.1** är byggt 2026-12-22 (`sim/scenario/varldsupplagg.py`, `docs/ANDRINGAR.md`): `possible` säger vad som kan läggas ut
  runt en båt nu och `lay_out` lägger ut det. Granskad och rättad samma dag.
- **9.2** är byggt 2026-12-23 (`sim/uppdrag.py`, `docs/ANDRINGAR.md`): begäran, fördelningen, ordern för den som kommer in och takten.
  Menyvalet väntar på kaptenen (`docs/TODO.md`).
- **9.3** är byggt 2026-12-23 (`sim/uppdrag.py`, `sim/stations/freighter.py`, `docs/ANDRINGAR.md`): linjen, Guantánamo, konvojen,
  Jagade och fraktfartygen mot Kuba.
- **9.4** är byggt 2026-12-23 (`sim/uppdrag.py`, `sim/stations/navigation/staff_tasks.py`, `docs/ANDRINGAR.md`): inspelningen av
  Polarisbåten med väntläget, och fixen vid fyrarna.
- **9.5** är byggt 2026-12-23 (`sim/isuppdrag.py`, `sim/stations/navigation/ice_task.py`, `docs/ANDRINGAR.md`): under packisen till en plats
  med råkar, upp genom isen och rapport därifrån. Provturen är verkstad och blev inget uppdrag.
- **9.6** är byggt 2026-12-23 (`sim/norska.py`, `sim/stations/tail.py`, `sim/stations/duel.py`, `docs/ANDRINGAR.md`): Svansen, Duellen mot den
  amerikanska ubåten och övningsduellen mellan två kaptener.

## M10.1–M10.3, medbåtarna

Datorstyrda sovjetiska båtar när spelare saknas, som **fulla botar**: en hel ubåt med eget `Game`, styrd av en botkapten. Bara i hav
där minst en riktig kapten är inne. Fyra regler:

1. Spelarna går före. Medbåtar räknas aldrig in i de tolv kaptenerna och tar ingen spelares plats.
2. De tar inte äran: de sänker sällan, och aldrig det mål en spelare har order om.
3. De skyddas som andra spelares båtar när någon skjuter på dem.
4. Ärligt: menyn och statistiken räknar bara riktiga kaptener och visar medbåtarna för sig.

- **M10.1** botkaptenen (byggd 2026-12-22, `sim/botkapten/`, inte inkopplad): bara `GameView` och de vanliga orderna, aldrig `World`; följer stabens order, flyr jakt, anfaller
  sällan, aldrig kärnladdningen. Mål: högst 1 förlust av 8, inga grundstötningar.
- **M10.2** (byggd 2026-12-23, `sim/medbatar.py`, `server/medbatar.py`) medbåtarna i haven: ungefär fyra båtar ute per hav (1 kapten ⇒ 3 medbåtar, 4 ⇒ 0), in och ut som riktiga båtar,
  aldrig bort inom syn- eller hörhåll. Kan stängas av på servern.
- **M10.3** (mätt 2026-12-23, `kalibrering/README.md`, Medbåtarna) lasten och känslan: märks 1–3 gånger i timmen utan att öka spelarens förluster. Räcker inte processorn minskar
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
