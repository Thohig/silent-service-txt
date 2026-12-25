# Kön: det som återstår

Läget 2026-12-25: utläggning 1–9 är gjorda (den senaste `16febe43`), och utläggning 10 är hopslagen: den tydligare översikten (GR1), det första
uppdraget (FU1–FU2), rapporternas följder (RA1–RA5), Kennedys tal (KT1), starpom som håller fast vid uppdraget och fotograferar när ordern kräver det,
navigatörens möteskurs, tidsgränsen som står still under vilan och de kortade arbetsreglerna. Uppdragen till den som bygger står i `docs/uppdrag/`. Varje steg byggs, granskas på
nya frön, rättas och provas med hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här. Tiderna är
uppskattningar.

Main pushas bara på kaptenens ord, ett ja per utläggning. Villkor: hela sviten med bilderna grön på exakt den commit som ska ut,
`kalibrering/sparprov.py` mot den utlagda commiten felkod 0, säkerhetskopia av sparfilerna, och ingen sparad värld börjar om (annars
frågas kaptenen först). `BOATS` förblir 8 per hav. Processorgränsen är 150 % och ändras inte.

## Efter utläggning 10

| Utläggning | Innehåll | Läge |
|---|---|---|
| 11 | starpom ringer före rapporten, går ned efter tio minuter och håller avstånd till eskorten; kalibreringen på sex jobb | godkänd |
| 12 | de kända felen, alla kontrolleras och de bekräftade rättas, SM1–SM5 (`docs/uppdrag/utl12-smafelen.md`); de färdiga delarna av 13: äldre båtars prenumerationer (ST1), snabbkontrollerna (ST3), lokal tid, takten och kaptenen i hytten (UT1, UT2), dokumentationen | godkänd 2026-12-25; felen byggs i tre molnsessioner (`docs/uppdrag/utl12-moln-*.md`) |
| 13 | mindre minne på servern, djurljuden och skiktet över dygnet, arbetslistan, fler anfallsuppdrag i krig, krig av händelser utanför spelarna, radion i råken, inträdet i Clyde, sambandet i duellen, staben väljer havet, musiken (Suliko på Radio Moskva, ett körstycke i menyn), menyn och kriget, lyssna efter kriget, rapporten efter jakten, UT3–UT10 (`docs/uppdrag/utl13.md`); serverns fel med plats i koden, kopian före bytet, siffror per hav, provköraren mot det utlagda, övergångar mitt i uppdrag, ST2 och ST4–ST7 (`docs/uppdrag/utl13-strukturen.md`) | beställd 2026-12-25; ST4, UT3 och UT4 byggs nu, resten efter 12; utläggningen godkänd av kaptenen när den är klar, installationen av ST4 på servern kräver eget ja |
| 14 | bjud in en kamrat med en kod och segla ett gemensamt uppdrag tillsammans, BK1–BK3 (`docs/uppdrag/utl14.md`) | beställd 2026-12-25; byggs när staben väljer havet (UT9) är inne; utläggningen godkänd av kaptenen när den är klar |

Föreslaget men inte beslutat: en provserver bredvid den riktiga, referensbilder bara från Actions, kortare `hjälp`.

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

Står i `docs/ENGELSKA.md`. **E1–E5** är byggda i molnet på en egen gren (avstängda för spelarna) och granskade; de slås ihop sist, när alla
texter är skrivna. Kvar: texterna som kommit till sedan dess, README och Spela. Engelska blir standard utom för svenska, norska och danska
webbläsare. Talet är engelskt till engelsk text; ryska röster finns bara i Radio Moskva (kaptenens beslut 2026-12-23).
**E3** ovan är krisens tidslinje dag för dag 22–28 oktober och det gemensamma telegrammet när epoken avgörs; jämför först med det
som redan finns i `sim/crisis_story.py` och `sim/epok.py`.

## När kön är klar

Ladda upp `docs/bilder/social-preview.png` på GitHub (görs för hand), uppdatera README efter den engelska versionen, och städa
arbetskopior och tillfälliga filer efter att ha frågat.
