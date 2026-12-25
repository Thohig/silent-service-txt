# Kön: det som återstår

Läget 2026-12-24 kl. 16: utläggning 1–8 är gjorda (den senaste `8ccd67bb`), och utläggning 9 är hopslagen och slutgranskad: sjökortet (SK1–SK3),
småfelen, hängda hav, råden i passen och på vägen hem, 28 knop i passen (17 % förlorade i krig) och snabbare testkörning (TK1–TK3). Uppdragen till den som bygger står i `docs/uppdrag/`. Varje steg byggs, granskas på
nya frön, rättas och provas med hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här. Tiderna är
uppskattningar.

Main pushas bara på kaptenens ord, ett ja per utläggning. Villkor: hela sviten med bilderna grön på exakt den commit som ska ut,
`kalibrering/sparprov.py` mot den utlagda commiten felkod 0, säkerhetskopia av sparfilerna, och ingen sparad värld börjar om (annars
frågas kaptenen först). `BOATS` förblir 8 per hav. Processorgränsen är 150 % och ändras inte.

## Efter utläggning 9

| Ordning | Steg | Uppdrag | Tid |
|---|---|---|---|
| 1 | **GR1** en tydligare översikt (lokalt, byggs) | `uppdrag/oversikten.md` | 3–5 h |
| 2 | **FU1–FU2** "Första kontakten": ett första uppdrag för nya kaptener, starpom leder i sex steg (lokalt, efter utläggning 9) | `uppdrag/forsta-uppdraget.md` | 5–8 h |
| 3 | **RA1–RA5** vad rapporterna leder till: en annan båt skickas, följdfrågan, lägesbilden, krisen, fienden (lokalt, efter FU) | `uppdrag/rapporterna.md` | 10–15 h |
| utl. 10 | **KT1** Kennedys tal till nationen och krisens början 23.00 UTC (byggt 2026-12-24; kaptenen lyssnar på klippet före utläggningen) | `uppdrag/kennedy.md` | |
| klart i utläggning 10 | Starpom och uppdraget: ett pågående steg i ordern står fast mot råd av lägre rang (`andringar/2026-12-24-starpom-och-uppdraget.md`) | | |
| för sig | `CLAUDE.md` kortas: kalibreringshistoriken till `kalibrering/README.md`, lärdomarna av arbetssättet in | | 1 h |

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
