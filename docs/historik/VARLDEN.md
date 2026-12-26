# Utredning: en bestående gemensam värld (2026-12-16)

> **Byggd och ute.** Världen är spelet: fyra hav (`sim/area.py`), staben och det som rör sig (`sim/campaign.py`, `sim/uppdrag.py`), läget
> (`sim/epok.py`, gemensamt i `server/varldslaget.py`), överfarten och de spelade passen (`sim/overfart.py`, `sim/passteatern.py`), en process per hav
> (`server/omrade.py`). Reglerna som gäller: `docs/system/varlden.md` och `docs/SERVER.md`. Texten nedan är utredningen, med det byggda inlagt.

Fortsättning på `docs/historik/FLERSPEL.md` och `docs/historik/FLERA_UBATAR.md`. Frågan: i stället för scenarier, en enda
värld som servern sparar och som spelarna går in i och ut ur. Uppdrag förekommer i världen; scenarierna
parkeras. Världen behöver inte gå när ingen är ansluten. Den här utredningen ändrar ingen kod; den
beskriver formen, vad som finns att bygga på, vad som krockar med reglerna och en ordning. Inget ska byggas
innan kaptenen sagt ja till en väg.

## 1. Kort svar

Det går, och det mesta finns redan i delar: krigsskådeplatsen (`sim/theatre.py`) lägger ut uppgifter och
skickar jaktgrupper som svar på det vi gör, starpom kan ha befälet medan kaptenen är i hytten, och
utredningarna om flera båtar (`Sea`, båten som argument, servern) gäller oförändrade. Det nya är tre saker:

1. **Världens klocka går bara när någon är ombord.** Ensam i världen spelar man som i dag.
2. **Uppdragen kommer ur världens läge**, inte ur ett scenario: staben ser vad som rör sig och skickar order.
3. **Världen sparas** mellan körningar, också över nya versioner av koden. Det är den verkliga kostnaden,
   större än nätet.

## 2. Världens klocka

- **Kalendern** börjar hösten 1962 (byggt: den 21 oktober) och flyttas fram bara av speltid. Krisen går i
  världens takt, inte efter verklighetens datum. En epok (se avsnitt 6) är några veckor speltid.
- **Ingen ombord: världen står still.** Inget räknas, inget händer. Servern sparar och väntar. Det tar bort
  behovet av en grov bakgrundssimulering och oron att båten sänks medan man sover.
- **En ombord: som i dag.** Tidskomprimeringen (1–60×) och sömnen i hytten fungerar, eftersom bara en
  människa bestämmer takten.
- **Flera ombord i samma område:** rummets lägsta önskan och larm sänker till 1× för alla
  (`docs/historik/FLERA_UBATAR.md` §7). `tid` blir en önskan; huvudraden visar båda (havets takt, och önskan efter pilen).
  På servern högst 10× när mer än en båt är i havet (M5.4).
- **Flera ombord i olika områden:** se avsnitt 3. Områden utan båtar står still, var för sig.

## 3. Områdena

Världen är flera havsområden, var och en en egen `World` (akustik, väder, is, botten, trafik):

| Område | Bygger på | Vad där finns |
|---|---|---|
| Barents hav / Kolafjorden | `arktis`, `ovning`, `duell`, fjorden | baser, övningsområden, isen |
| Norska havet | `svansen` | konvojrutter, NATO:s styrkor mot Nordnorge, B-94, skuggare (`norska-varld`, 7.4) |
| Firth of Clyde | `clyde` | Polarisbåten, Holy Loch, fyrarna |
| Karibien / Sargassohavet | `kuba`, `jagad`, `sundet` (Guantánamo), `konvoj`, `krig` (världspatrullen `karibien`, M3) | karantänlinjen, jagargrupper, konvojrutter i krig |
| Björnöpassagen (`bjorno`) och Färö-Islandspassagen (`giuk`) | inget scenario | pass mellan haven, spelade sedan V4 (`sim/passteatern.py`); inga hav att välja |

Vilka scenarier som går upp i världen och vilka som blir kvar som uppdrag: `PLAN_VARLDEN_D3.md` beslut 10.

- **Varför delade världar:** akustiken är lokal (båtar 500 nm isär hör aldrig varandra), varje område
  kan stå still för sig, och ett område är precis det `World` redan är. Ett område har sin egen klocka
  som går när någon är där; kalendern (avsnitt 2) är en per epok och visar det senaste datumet.
- **Att gå mellan områden** är navigatörens utväg mot en kant (`exit_route`) och en överfart som inte
  spelas: båten tas ur det ena området och läggs vid kanten av det andra, med tiden överfarten tar
  framräknad i kalendern för båten. Ingen sover veckor till Kuba. *(Byggt i 7.7: `sim/overfart.py`. Sedan V4 spelas de två passen på vägen när kaptenen själv begärt resan.)*
- **Hamnen** (Poljarnyj eller Gadzjijevo) är där en båt börjar och dit den går hem för torpeder och
  reparation. Ingen ny vy: hamnen är en rad i huvudmenyn med båtens läge och stabens order.
  *(Byggt i 7.6: Poljarnyj, med provturen som första order. Att gå hem för torpeder och reparation är inte byggt: vägen går bara ut. Ersatt i H2, 2026-12-21: en ny båt börjar direkt i det hav spelaren väljer, och hamnen är verkstad.)*

## 4. Uppdragen ur världen

Krigsskådeplatsen blir världens motor. I dag lägger den ut en uppgift i taget för en båt och skickar
jaktgrupper och flyg när nätet pejlar oss (`_hunt_consequences`, `_send_hunters`). I världen:

- **Det som rör sig finns oavsett spelarna:** konvojer längs rutter, landstigningsstyrkor, fartyg till
  ankars, Polarisbåten som lämnar Holy Loch, NATO-övningar, isens kant. Det är sanning och läggs ut av
  områdets motor efter kalendern och läget, inte för en viss båt.
- **Staben ger order till varje båt utifrån det den vet**, vid båtens sambandstillfälle: "spana kvadrat 8",
  "fotografera ankarplatsen", "ta upp bandet på missilbåten", "anfall konvojen" (bara i krig). Ordern är
  `Knowledge.order_tasks` som i krigspatrullen (`TasksOrdered`). Två båtar kan få samma konvoj; staben
  säger då att en egen båt opererar i området, med samma osäkerhet som allt annat den säger.
- **Avgörandet** läser sanningen som i dag (`_judge`): sänkt, rapporterat, fotograferat. Utfallet skrivs i
  båtens loggbok och i stabens bild av läget, inte i någon meritlista (avsnitt 8).
- **Målen** (`goals.py`) blir per båt och per order i stället för per scenario. `GroundingFails`,
  `NoDiveInFjord` och `ShakeGoal` är regler i områden, inte scenariomål.
- **Scenarierna parkeras som meny men inte som kod.** Deras platser, fartyg, sluttexter och korta
  varianters uppvärmning är byggstenarna i områdena. `ovning` kan stå kvar som enda inträde för den som
  aldrig spelat.

## 5. Fienden minns: beredskapen

Det här är vad en bestående värld ger som scenarierna inte kan:

- **Beredskap per område** (en siffra, sanning): stiger när någon båt blir sedd, pejlad, hörd av en
  jagare eller sänker något; sjunker långsamt med speltid. Den styr hur många jagare som patrullerar, hur
  ofta flyget går och hur snabbt en jaktgrupp kommer. Den ersätter scenariernas fasta svårighet.
- **Följden når andra spelare.** Den som avslöjar sig vid Clyde gör Clyde svårare för nästa båt, i timmar
  speltid. Det är samarbetet och tävlingen i samma mekanism, och det är fiendens svar på det vi gjort, inte
  en slumpad kris.
- **Besättningen får veta det på vanliga vägar:** staben ("ökad ubåtsjaktverksamhet i kvadrat 12"),
  radarvarnaren, fler pingar. Aldrig siffran.
- **AI-ubåtar finns i samma hav** (B-36 och andra sovjetiska). Sonar skiljer dem inte från spelarnas
  båtar. Världen känns befolkad även med två spelare, och ingen vet vem som är människa.

## 6. Fred, kris och krig: epoken

*Byggt i planens 7.8 (2026-12-22): `docs/system/scenarier.md`, Epoken. Ett enda skott tippar aldrig krisen.
Sedan V1 (`docs/historik/PLAN_EN_VARLD.md`, kaptenens beslut 2026-12-22) har alla haven ett läge: världen börjar den 21 oktober i fred. Sedan V2 har de
också ett datum: ett hav där ingen varit på länge flyttas till världens dag när det öppnas, med sina båtar.*

- **Världens tillstånd** är fred, kris eller krig, inte scenariots. Kalendern för krisen framåt (som
  oktober 1962), och det spelarna gör flyttar den: en sänkt fiende i fred höjer krisen kraftigt för alla;
  en avslöjad båt nära Kuba likaså.
- **Krig** är när staben säger det. Då gäller `anfall`, och fredens fråga före skarpt skott faller bort.
- **Kärnladdningen** avslutar bara skyttens patrull (V1; förut epoken för alla): i en värld med fyra hav skulle en spelare annars
  ta slut på allas. Den räknas som en allvarlig händelse, som aldrig tippar läget ensam.
- **Inte slumpat:** krisens kalender är fast per epok och flyttas bara av vad som händer (riktlinjen mot
  slumpade kriser håller).

## 7. Att gå ut ur världen: hytten

*Byggt i planens 5.3 (2026-12-20): `docs/system/besattning.md`, Hytten som utloggning och vilan.*

- **Logga ut = gå till hytten.** Starpom tar befälet (`FirstOfficer.in_command`) med försiktiga stående
  order: håll djupet, undvik, inget skott.
- **Är man ensam i området** står världen still direkt, och båten ligger kvar där den var.
- **Spelar andra i området** har starpom befälet i ~15 min (spånat), sedan går båten till vila: den tas ur
  havet och sparas. Den kan inte hittas, inte sänkas, inte störa.
- **Tillbaka:** båten läggs in där den låg om det är säkert (ingen jagare eller båt inom några nm),
  annars på närmaste säkra plats i samma område. Vakthavande ger lägesrapporten (`off.briefing`), som efter
  uppvärmningen i de korta varianterna. Kunskapen som blivit gammal får sämre kvalitet av sig själv (TMA:s
  processbrus gör redan det).
- **Väckning:** inloggad men i hytten fungerar som i dag (`starpom`-telefonen, lampan). Ingen e-post eller
  pushnotis: världen går ändå inte när ingen är där.

## 8. Vad som krockade

*Avgjort i `PLAN_VARLDEN_D3.md` § 2 (besluten 2, 3 och 10): båten sparas men inga meriter, och ingen egen värld utan server.*

1. **Tjänstebladet är avslaget** ("spelade uppdrag sparade mellan körningar"). En bestående värld sparar per
   definition. Förslag: **båten sparas** (skrovnummer, läge, skador, torpeder kvar, loggboken för den
   pågående patrullen), men inga meriter, ingen topplista, ingen kaptenskarriär. Sänks båten får man en ny
   i hamnen. Beslut behövs.
2. **Slumpade kriser är avslagna.** Beredskapen och krisens kalender drivs bara av vad som händer (avsnitt
   5–6).
3. **Webben först, `uv` som reserv** (CLAUDE.md). Den gemensamma världen kräver servern. Förslag: samma
   motor lokalt som en egen värld utan nät, i webbläsaren och med `uv`. Då finns reserven kvar och
   ensamspelet med den. Beslut behövs: egen värld, eller bara övningen lokalt.
4. **Princip 1–5 håller:** varje båt har sin besättning och sin kunskap; spelarnas namn syns aldrig i
   rapporter; vapen föreslås aldrig. Torpedrummet frågar en gång före skott mot en oidentifierad ubåt.
5. **Princip 6 (fast tidssteg, seedad slump)** håller, men ett spel går inte längre att spela om från ett
   frö: det kräver sparad värld plus orderlogg (avsnitt 9).
6. **Inga nya vyer, högst en ny order per system:** hamnen och områdena är huvudmenyn; `tid` blir en
   önskan; ingen ny order behövs för att gå mellan områden (utvägen finns).
7. **Kalibreringen** med frö och scenario (`kontroll.py`, baslinjen, fingeravtrycket) fungerar för
   områdena om varje område kan startas från ett frö och en kalender, som ett scenario. Beredskapen och
   krisen behöver egna riktmärken: hur fort beredskapen stiger med ja-boten, hur ofta en epok slutar i
   kärnladdning med botar som inte skjuter.

## 9. Att spara världen

Det svåraste, och det som måste göras först och göras bra.

- **Vad som sparas:** varje områdes `World` (fartyg, AI:er, spawners, väder, is, torpeder i vattnet,
  beredskapen, motorns uppgifter), varje båts `Game` (kunskap, stationernas tillstånd, uppdragen, rapportkön,
  loggboken), slumpströmmarnas tillstånd (`random.Random.getstate`) och kalendern.
- **Hur:** inte `pickle` av hela grafen. Den bryts vid varje omdöpt fält och binder sparfilen till koden.
  Hellre en uttalad form per klass (`to_state()`/`from_state()`, JSON eller msgpack) med ett
  versionsnummer, och ett test som sparar mitt i varje område, läser in och kräver **samma rapporter
  framåt** som utan avbrott (samma idé som `fingeravtryck.py`).
- **Ny version av koden:** en migrering per version när det går; annars avslutas epoken vid
  driftsättningen ("staben kallar hem alla båtar") och en ny börjar. Det är ärligt och billigt, och det
  ska stå i menyn.
- **När:** vid utloggning, när ett område somnar, och var 5:e min speltid. Sparfilerna ligger på servern;
  inga personuppgifter, bara båtar och rumskoder (`docs/historik/FLERSPEL.md` §4).
- **Felsökning:** sparad värld + orderlogg (båt, tick, text) ⇒ samma spel. `skillnad.py`, oraklet och
  sanningsloggen fungerar då från en sparad punkt i stället för från början.

## 10. Servern

Som i `docs/historik/FLERA_UBATAR.md` §9, med två skillnader:

- **En process per aktivt område** i stället för per rum. Ett område utan båtar har ingen process, bara
  en sparfil. Lobbyprocessen startar området när en båt går in och sparar och stänger det när den sista går. *(byggt
  2026-12-20, `server/omrade.py`)*
- **Ingen rumskod** för den gemensamma världen; den är en. (Rumskoden kan finnas kvar för en egen värld
  med vänner, avsnitt 8.3.)

Kapacitet som förut: en liten Hetzner-server räcker för ett tiotal aktiva områden.

## 11. Förslag till ordning

Steg 1–2 är desamma som i `docs/historik/FLERA_UBATAR.md` och lönar sig oavsett.

1. **Gränssnittets protokoll** (byggt 2026-12-17) (`RemoteGame`, läckan i `ui/app.py`).
2. **`Sea` och båten som argument, med en båt.** (byggt 2026-12-17) Fingeravtrycket och baslinjen oförändrade.
3. **Spara och läsa in en värld lokalt.** (byggt 2026-12-17, `sim/state.py`) `to_state`/`from_state`, testet "samma rapporter efter
   inläsning" i alla områden. Inget ändras i spelet.
4. **Ett område som värld** (byggt 2026-12-17, M3 i `PLAN_VARLDEN_D3.md`): Karibien ur `krig`, med krigsskådeplatsen som motor för allt som rör sig,
   beredskapen och stabens order per båt. En båt, lokalt, utan nät; spelas som en lång patrull som går att
   avbryta och fortsätta.
5. **Hytten som utloggning och vilan** (byggt 2026-12-20), två båtar lokalt i samma område (`FLERA_UBATAR` steg 3).
6. **Fler områden, hamnen och överfarten.** (byggt 2026-12-21; hamnen är verkstad sedan H2) Clyde och Barents först (byggda och kalibrerade).
7. **Epoken:** krisens kalender, fred/kris/krig, kärnladdningen som slut, ny epok vid driftsättning. (byggt 2026-12-22;
   kärnladdningen avslutar bara skyttens patrull)
8. **Servern hos Hetzner.** (byggt, `docs/SERVER.md`)

Efter steg 4 syns om en världspatrull utan scenario är roligare än scenarierna för en ensam spelare. Det bör
avgöra om resten görs, före nätet.
