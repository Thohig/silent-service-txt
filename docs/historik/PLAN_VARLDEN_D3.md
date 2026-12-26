# Plan: den gemensamma världen med en egen webbklient (alternativ 1, 2026-12-17)

> **Genomförd: M0–M9 och M7b är byggda.** Klienten: `web/client/` (`web/README.md`). Servern: `server/` (`docs/SERVER.md`). Världen: `sim/area.py`,
> `campaign.py`, `epok.py`, `uppdrag.py` (`docs/system/varlden.md`). Sparandet: `sim/state.py`. Engelskan: `sim/en/` (`docs/ENGELSKA.md`).
> Besluten i § 2 gäller där inget senare datum säger annat. Stegen är historik: filnamn och tal i dem kan ha ändrats.

Planen väver ihop tre spår som hittills stått i var sin utredning:
- **klienten** (väg D3, `docs/historik/GRAFIK_VAG_D.md`): ett gränssnitt i TypeScript, med en transport mot en worker
  och en mot servern;
- **servern** (`docs/SERVER.md`): steg 1–2 var byggda när planen skrevs, utläggningen återstod;
- **världen** (`docs/historik/VARLDEN.md`): en bestående värld i havsområden som sparas.

Skriven som ett förslag till struktur, godkänd av kaptenen.

## 1. Målet och vägen dit

**Målet:** spelaren öppnar thohig.github.io och väljer *Världen*. Klienten (< 1 MB) ansluter till servern, båten
ligger i hamnen eller där den lämnades, och staben ger order ur världens läge. Andra spelares båtar och
AI-ubåtar finns i samma hav. *Övning* och scenarierna går i en worker i webbläsaren, utan servern.

**Vägen** går genom milstolpar som var och en slutar med något som fungerar. Två kontrollpunkter står inlagda
där det går att stanna eller byta riktning utan att något blir bortkastat:
- **A**, efter att klienten och servern är ute;
- **B**, efter att världen gått att spela lokalt.

```
M0 grunden ─▶ M1 tunn klient + servern ute ─▶ (A) ─┐
                                                    ├─▶ M3 ett område som värld (lokalt) ─▶ (B) ─▶ M4 vyerna i klienten
M2 spara världen (sim/, parallellt med M1) ─────────┘                                            │
                                                                                                  ▼
                                                                        M3b en levande värld (lokalt)
                                                                                                  │
                                                                                                  ▼
                                    M8 bytet ◀── M6 ljudet + ensamspelet ◀── M5 världen på servern
                                       │
                                       ▼
                                    M7 fler områden, hamnen, epoken ─▶ M7b engelskan
```

*Ordningen ändrad 2026-12-20* (`docs/BYTET.md`, beslut 3): bytet (M8) efter M6 och 5.6, före M7 och M7b, så att
områdena och engelskan landar direkt på startsidan. Förut stod M8 sist.

Sammanlagt **~65–75 steg**. Varje steg committas och provas med `tests/valj.py`, och `--slow` körs vid varje
milstolpe. Siffrorna är uppskattningar och står som "steg".

## 2. Beslut som låses före M0

Planen förutsätter följande. Säg till om något ska vara annorlunda.

1. **Riktningen:** den gemensamma världen och D3. Serverns steg 3 (`PushGame` i Pyodide) byggs inte och
   ersätts av M1.
2. **Båten sparas, men inga meriter** (`VARLDEN.md` § 8.1): skrovet, läget, skadorna, torpederna och den pågående
   patrullens loggbok. Ingen topplista och ingen karriär. Tjänstebladet förblir avslaget.
3. **Lokalt:** övningen och scenarierna i workern. Ingen egen värld utan nät (`VARLDEN.md` § 8.3). Reserven med
   `uv` står kvar för utvecklingen.
4. **Verktyg:** TypeScript, esbuild, vitest och Playwright i `web/client/`, och Node i CI.
5. **Tid på servern:** tak 10×. Hytten och sömnen i 60× finns bara lokalt.
6. **Textual efter bytet:** fryst som verkstad. Inga nya vyfunktioner, men det hålls körbart för botarna,
   kalibreringen och felsökningen.
7. **Riktlinjen gäller klienten:** inga nya vyer, ordern är text, förslag med ja och nej, och klienten visar bara
   det `GameView` ger. Ett test vaktar att varje vy i klienten finns i `ui/views.py`.
8. **Datorn och telefonen** (2026-12-22, ersätter "Datorn först" från 2026-12-17: ingen telefonvy och ingen layout för
   pekskärm): alla vyer ska finnas på telefonen, i etapper (MV1–MV3, `docs/historik/skisser/UPPDRAG.md`). Samma rum, order, kontrakt
   och kunskap som på datorn, vars utseende inte ändras av mobilvyn. Orden "beslut 8" i de äldre stegen nedan menar det förra.
9. **Grafiken är C, instrumenten** (2026-12-17): varje vy ser ut som instrumentet den föreställer: sjökortet på
   papper med blyerts, sonaren i grön fosfor, utsikten i periskopets okular, ubåten som varvets ritning, centralen
   med mätare och loggen maskinskriven. Rött ljus av sig självt på natten och vid stridslarm. A och B strukna.
   Skisserna: artefakten "K-114 klientens grafik och scenarierna".
   **Tätt och färgerna** (2026-12-17): det täta läget är standard: rader i stället för kort, text 12–13 px med fast
   minsta storlek (ett litet fönster får färre rader, inte mindre text), ingen glöd och inga rundade skärmar, fler
   skalor. Spelaren väljer **ljusa eller mörka färger** (papperet ljust eller släckt, sjökortet som dag- eller
   nattkort); valet sparas i webbläsaren. Rött ljus ligger ovanpå båda. Materialen och osäkerheten i bilden står
   kvar. Färger, avstånd och storlekar är två uppsättningar värden som vyerna läser, aldrig siffror i en vy.
   Skisserna: artefakten "K-114 tätt läge".
10. **Scenarierna** (2026-12-17): alla *områden* ska in i världen, men inte alla *scenarier*. Ett scenario är en
   plats och en situation; platserna hör hemma i världen, situationerna ofta inte. Världen har en epok i taget
   (Clyde och Guantánamo bygger på fred, konvojen, krigspatrullen, duellen och svansen på krig 28 oktober), och
   dramat i jagad, svansen och duell-torped bygger på att allt händer i rätt ögonblick, vilket en levande värld
   inte kan beställa. Uppdragen är en egen form (utan servern, 15–90 min, samma frö, kalibreringen vilar på dem)
   och blir kvar för gott.
    - **De korta varianterna blir Uppdrag**, och spelas ensam i webbläsaren.
    - **Ett långt scenario tas bort först när världen spelar det bättre**: kuba (patrullen i kvadrat 7), krig
      (krigsepoken med `Theatre` som spridare) och övningens långa variant (första patrullen från hamnen).
      Övriga långa blir kvar under Uppdrag.
    - **Varje slags möte ska kunna hända i världen** (bli jagad, möta en ubåt, se en konvoj), med världens egna
      spridare och inte med scenariernas manus.

    | Scenario | Området i världen | Blir |
    |---|---|---|
    | ovning | Övningsområdet vid Poljarnyj | uppdrag (inträdet) och området där alla börjar |
    | kuba | Kvadrat 7, Karibien | världen; den korta som uppdrag |
    | sundet | Guantánamo, Karibien | båda; foto finns redan som uppgift i `Theatre` |
    | clyde | Firth of Clyde | båda |
    | arktis | Barents och isen | båda |
    | jagad | Karibien | bara uppdrag |
    | konvoj | Karibien (kvadrat 12) | världen i krig och uppdrag |
    | krig | Karibien (kvadrat 14; världspatrullen `karibien`, M3) | världen i krig; den korta som uppdrag |
    | duell | Under isen, Barents | bara uppdrag; i världen kan motståndaren vara en spelare |
    | svansen | Norska havet | bara uppdrag |
    | duell-ovning | – | rum med kod |
11. **En motor** (2026-12-17): ett uppdrag är ett område plus en situation (startplats och tid, fiendens
    placering, målen, ordern, uppvärmningen, sluttexterna); världen är samma område plus spridare och båtar. Byggs i
    M7, ett område i taget: (1) flytta ut området ur scenariot, fingeravtrycket oförändrat; (2) fast kort, en
    medveten ändring som kalibreras och sparas i baslinjen; (3) området i världen. Till dess: när ett scenario
    ändras eller byggs skrivs havet (bevakning, trafik, fiske) och dramat (placering, mål) i skilda funktioner, som
    `clyde.py` redan halvvägs gör (`_short`).
12. **Sonarens brus** (bredbandsvattenfall, ny kunskap i `sim/`): efter M4, som ett eget kalibrerat steg.
13. **Danmarkssundet** inte nu: först de fyra områden som har scenarier (Barents och Kolafjorden, Norska havet,
    Clyde, Karibien).

## 3. Milstolparna

### M0, grunden (4 steg, inget syns för spelaren utom jämnare vyer) *(byggt 2026-12-17)*

Det här behövs oavsett väg. Ingen ändring av spelet: fingeravtrycket ska vara oförändrat.

| steg | vad | var | prov |
|---|---|---|---|
| 0.1 | Sonaren som tillägg: nya punkter i bäringsspåren sedan förra sändningen, hel vy bara vid ny anslutning | `sim/remote.py` (`SonarItems` som `ChartItems`), `PushGame` | konvoj-kort efter 30 min: sändningen < 20 kB; `PushGame` får samma vy som `Game` |
| 0.2 | *Ändrat 2026-12-17:* websocketen komprimerar (permessage-deflate) och Clydes första sjökort är ~210 kB på tråden, inte 4,6 MB. Djupkurvorna skiljer sig mellan frön, så statiska filer per scenario fungerar inte. Steget blev en uttalad komprimering och prov; statiska filer per område flyttas till M7, där områdena är fasta | `server/app.py`, `tests/test_server.py` | förbindelsen har `PerMessageDeflate`; Clyde komprimerad < 300 kB |
| 0.3 | Talets rang i händelsen (`speech_rank` ur `ui/audio.py` till `sim/`, ett fält i `ReportDelivered`) | `sim/phrases.py` eller `sim/reports.py`, `ui/audio.py` | samma val som förut för alla rapporttyper |
| 0.4 | Steg 0 ur `GRAFIK_WEBB.md`: uppdatera inte det som ligger under en vy | `ui/app.py` | `FakeTerm` räknar skrivningarna i utsikten: < 10/s |

### M1, en tunn klient och servern ute (10–12 steg) → kontrollpunkt A

Ersätter serverns steg 3–5. Efter M1 kan två spelare möta varandra i övningsduellen på den riktiga sidan.

| steg | vad | var |
|---|---|---|
| 1.1 | *(byggt)* Projektet: `web/client/` med TypeScript, esbuild och vitest; `pages.yml` bygger klienten till `dist/flerspel/` | `web/client/`, `.github/workflows/` |
| 1.2 | *(byggt)* Kontraktet: typerna ur dataklasserna (`web/typer.py`), fixturerna ur riktiga sändningar (`web/fixturer.py`), `wire.ts` och sjökortets och sonarens tabeller; test i CI att typerna stämmer | `web/`, `tests/test_klientkontrakt.py` |
| 1.3 | *(byggt, `anslutning.ts`)* Transporten över websocket: hälsningen, sändningarna, ordern, platsens nyckel i `localStorage`, återanslutning | `web/client/src/` |
| 1.4 | *(byggt; djupmätaren också)* Huvudskärmen: huvudraden, översikten och loggremsan, i grafiken C (beslut 9) med rött ljus | `web/client/src/views/` |
| 1.5 | *(byggt; `j`/`n` skrivs som order, inga snabbtangenter: bokstäver är aldrig tangenter)* Orderraden: `<input>`, klientens egna ord (exporterade ur registren), förslaget med ja och nej, `j`/`n` | `web/client/src/`, `web/exportera.py` |
| 1.6 | *(byggt)* Flerspelsmenyn: starta rum, gå med med kod, platserna (kapten, starpom, borta), utfallet | `web/client/src/` |
| 1.7 | *(byggt)* Talet med `speechSynthesis` efter rangen (0.3), ryska och svenska | `web/client/src/` |
| 1.8 | *(byggt, `web/client/e2e/`)* Playwright i `tester.yml`: servern med `--alla-origin`, två klienter, kod, order, `Jest`, utfallet | `tests/e2e/`, `.github/workflows/tester.yml` |
| 1.9 | *(byggt)* Utläggningen (`SERVER.md` § 5): `deploy/`, tjänsten, `installera.sh`, `k114-deploy` och jobbet i Actions; mätningen (§ 6) | `deploy/`, `.github/workflows/` |
| 1.10 | Serverrepot: port 8802, `/k114*`, trafikvakten och hälsan. **Det gör du**, eller jag steg för steg på din order, eftersom det kräver din SSH och dina hemligheter *(byggt 2026-12-17, på servern)* | `thohig-server-hetzner` |
| 1.11 | *(byggt)* Länken från huvudmenyn i Textual-versionen till `flerspel/`, och README | `ui/menu.py`, `README.md` |

**Kontrollpunkt A:** flerspelet fungerar på riktigt, och vi vet hur servern och klienten beter sig: last, data,
väntetid. Här går det att stanna med en färdig flerspelsdel, eller gå vidare. *(Passerad 2026-12-17: två kaptener på den riktiga sidan
fungerade; mätningen på servern i `docs/SERVER.md` § 6.)*

### M2, spara världen (4–6 steg, parallellt med M1) *(byggt 2026-12-17)*

`VARLDEN.md` § 9, det svåraste och det som måste vara bra. Det rör bara `sim/` och krockar inte med M1:s filer,
så det kan gå i en egen session samtidigt.

| steg | vad |
|---|---|
| 2.1 | Formen: `to_state()`/`from_state()` med versionsnummer, slumpströmmarnas tillstånd och ett test som sparar mitt i ett spel och kräver **samma rapporter framåt** (som `fingeravtryck.py`) |
| 2.2 | Världen: fartygen, AI:erna, vädret, isen, torpederna och spawnerna |
| 2.3 | Båten: kunskapen, TMA-spåren och rapportkön |
| 2.4 | Stationerna: navigatörens uppdrag, torpedrummet, radion och starpom |
| 2.5 | Alla scenarier i testet, sparade vid tre tidpunkter; en migrering och ett test av den |

**Formen (2.1, 2026-12-17).** En JSON-dict som går att läsa och söka i för hand, inte `pickle`
(`sim/state.py`):

```
{"format": "k114", "version": 2, "root": {"$r": 0},
 "objects": [{"c": "sim.sea:Sea", "s": {"world": {"$r": 1}, "games": [{"$r": 2}], …}},
             {"c": "random:Random", "random": {"v": 3, "mt": "…base64…", "g": null}},
             {"c": "numpy:ndarray", "dtype": "<f8", "shape": [400, 400], "z": true, "b64": "…"}, …]}
```

- **En tabell med objekten**, var och ett en gång, med klassen som namn (`modul:klass`) och fälten som JSON;
  pekare är `{"$r": n}`. Delade objekt (båten i `World.boats` och i stationernas `own`, kontakterna i AI:erna)
  förblir delade och cykler fungerar. Listor och dictar som flera objekt delar står också i tabellen.
- **Fälten sparas av sig själva** (`__dict__`), också nya. Det klassen inte vill spara står i `SAVE_SKIP`
  (cachar, sanningsloggen, orderregistret som byggs ur stationerna); `functools.cached_property` sparas
  aldrig. En klass med en egen form har `_save_state`/`_load_state` (bussen: bara spelets egna
  prenumerationer; stationerna: `Station.save_state`). Generiskt och inte en handskriven form per klass,
  eftersom det är ~150 klasser och ett glömt fält ger ett annat spel framåt: testet "samma rapporter framåt"
  hittar det, men bara om det händer i provet.
- **Typerna består:** tuple, mängd, dict med talnycklar, `deque`, `Counter`, uppräkningar, numpys skalärer
  (`np.float64` blir inte `float`), `inf`. Dictarnas ordning är densamma; mängder av strängar och tal sparas sorterade (spelet beror inte på deras ordning, som skiftar med `PYTHONHASHSEED`), så att samma läge blir samma fil.
- **Slumpen:** varje `random.Random` med hela sitt tillstånd (`getstate`), också `Game._rngs` (strömmarna ur
  `rng_for`); numpy används bara lokalt (isens generator) och har inget tillstånd att spara.
- **Klasser, funktioner och metoder som namn** (`$c`, `$fn`, `$bm`). Lambdor och lokala funktioner går inte
  att spara: de blir metoder eller små klasser (bussens prenumerationer, fiskebåtarnas vatten `DepthBand`).
  Objekt på modulnivå (`$g`) sparas som namn, så att identiteten består.
- **Inläsningen** skapar bara klasser och funktioner i `sim/` (och några i standardbiblioteket och numpy):
  en sparfil kör ingen godtycklig kod.
- **Versionen:** `FORMAT_VERSION`; `MIGRATIONS[n]` skriver om dicten från version n till n + 1, en i taget.
  En omdöpt klass eller ett omdöpt fält är en migrering på några rader. Går det inte: epoken avslutas
  (`VARLDEN.md` § 9).
- **Sanning och kunskap:** kunskapens del av grafen (`Knowledge`) pekar aldrig på världens objekt
  (testas i 2.3).
- **API:** `Game.to_state()` (hela havet: världen och alla båtar), `Game.from_state(state, number)`,
  `Sea.to_state()`/`Sea.from_state(state)`. Gränssnittets och provskriptens prenumerationer följer inte med;
  de prenumererar igen efter inläsningen.

**Byggt (2.1–2.5).** `tests/test_state.py`: varje scenario sparat vid tre tidpunkter (1 min in, den sista med minst
5 min kvar och en mitt emellan; frö 2) och övningsduellen med två båtar (1, 10 och 25 min) ger samma rapporter, vyer
och samma sparfil minut för minut i 10 min framåt eller till samma slut; likaså mitt i en fix, en sändning, ett
anfall, när navigatören följer med en torped i vattnet, med sjunkbomber i vattnet och med starpom som har befälet.
Inläsningen nämner bara klasser i `sim/` och några behållare (`_ALLOWED`, `_FOREIGN`) och kör ingen kod. Version 2
(slumpen som base64) med migreringen från 1, provad med en riktig fil i version 1. Storleken efter 10 min med
ja-boten (frö 1):

| | JSON | gzip | objekt |
|---|---|---|---|
| kuba | 135 kB | 77 kB | 197 |
| kuba-kort | 296 kB | 111 kB | 622 |
| konvoj-kort | 627 kB | 161 kB | 1 743 |
| krig-kort | 617 kB | 153 kB | 1 708 |
| clyde-in | 178 kB | 82 kB | 288 |
| arktis | 4,0 MB | 3,0 MB | 224 |
| duell-ovning (två båtar) | 124 kB | 64 kB | 148 |

Isen (fyra fält 400 × 400 i `float64`) är nästan allt i Arktis; två av dem ändras aldrig och kan dras igen ur fröet
när området blir fast (M7). Det som återstår till M5: när servern sparar och vad en sparfil gör vid en
driftsättning som inte går att migrera (epoken).

### M3, ett område som värld, lokalt (5–6 steg) → kontrollpunkt B *(byggt 2026-12-17)*

`VARLDEN.md` § 11 steg 4. Spelas i Textual-verkstaden, där botarna och kalibreringen redan finns. Det är det
snabbaste sättet att få veta om världen är roligare än scenarierna.

| steg | vad |
|---|---|
| 3.1 | *(byggt, `sim/area.py`)* Området som klass: Karibien ur `krig` (krig ligger norr om Kuba; planen sa först Norska havet, rättat 2026-12-17), med kalendern och ett frö |
| 3.2 | *(byggt, `sim/campaign.py`, scenariot `karibien`)* Krigsskådeplatsen som motor för allt som rör sig: konvojerna efter kalendern, inte för en viss båt |
| 3.3 | *(byggt, `area.Readiness`)* Beredskapen per område: stiger när vi syns, sjunker med tiden och styr patrullerna och jaktgrupperna |
| 3.4 | *(byggt, `campaign.Assignment`, `goals.PatrolGoal`)* Stabens order per båt ur läget (`order_tasks`), och målen per båt och order |
| 3.5 | *(byggt, `kalibrering/varld.py`, `tests/test_state.py`)* Spara och fortsätta: en lång patrull som går att avbryta. Botarna och riktmärkena: hur fort beredskapen stiger med ja-boten |
| 3.6 | *(byggt, `kalibrering/varld_last.py`)* Lasten per område: 1, 2, 4 och 8 båtar (botar) i samma område, i tid 1 och tid 10; minne och processor per båt och spelsekund, som `server_matning.py` för rummen. Siffrorna i rapporten till kontrollpunkt B, mätta igen efter gallringen (3.7). Målet: högst 8 båtar per område i tid ≤ 10, och 8 sammanlagt på servern (256 MB och 100 %), ett område med 8 eller två med 4, bredvid lobbyns rum |

**Rapporten till kontrollpunkt B (2026-12-17).** Byggt: scenariot `karibien` ("Världspatrullen norr om Kuba",
krigsavdelningen i menyn), två dygns patrull i ett område på 60 × 60 nm där konvojer, styrkor och en ankarplats går
efter en kalender ur fröet, staben väljer per båt vid sambandstillfällena, och fiendens beredskap minns det vi gjort
(`docs/system/scenarier.md`, Världspatrullen). Botarna, 8 frön, 24 h (`kalibrering/README.md`, Världspatrullen):

- **Tempot:** staben ger ~3 uppgifter per dygn (krig: 3 på 10 h). Första kontakten efter 1,5–3 h (median). Det är glesare än krigspatrullen, där den första konvojen står i ordern
  och nästa läggs ut för oss: i världen går mycket förbi utom räckhåll.
- **Beredskapen** med ja-boten: ~0,2 per timme de första tre timmarna, sedan kring 0,5 (median), över 1,5 i hälften
  av spelen under dygnet, högst 3,5. Verktygsboten, som visar sig mer, ligger på 1–1,8 mitt på dagen. Fler patruller
  (högst 3 av 4) och tätare flyg märks alltså i ungefär hälften av spelen, och "ökad ubåtsjaktverksamhet" kommer
  som telegram. Utan spärren (en gång i timmen) drev den till taket på tre timmar.
- **Farligheten:** passiv och ja-boten överlever dygnet (8 av 8); verktygsboten förloras i 3 av 8 (krig: 1 av 8 på
  14 h). Världens patruller är det nya hotet; i lugn lyssnar de bara.
- **Uppgifterna:** botarna missar nästan allt, i världen som i krig (anfall missad 8 av 8 i krig, 28 av 29 i världen
  med ja och verktyg). Botarna kan inte föra ett anfall, så frågan om världen är roligare går inte att avgöra med
  dem: den kräver att du spelar `karibien` några timmar och jämför med `krig`.
- **Det som talar för världen:** inget i havet är lagt ut för dig, staben säger vad den ser, och fienden minns (fler
  pingar, flyg och patruller efter en sändning eller en sänkning, och lugnare igen efter några timmar). Sparad efter
  6 h fortsätter den lika (`varld.py spara`; testat i `tests/test_state.py` efter 6 h och med två båtar).
- **Det som talar emot:** långa tomma stunder (tidskomprimeringen bär dem), uppgifter som går förbi utom räckhåll,
  och sparfilen på ~2,6 MB efter 6 h (båtens kunskap gallrades inte efter TMA-fönstret; bäringarna gallras nu till
  den senaste timmen, 1,5 MB, 3.7), och lasten som växte med patrullen (3.6; efter gallringen växer minnet inte längre,
  8 båtar efter 6 h 283 ⇒ 105 MB).
- **Inte gjort:** ingen rad "Fortsätt" i menyn (det kräver `ui/app.py`); flera båtar finns bara i testerna (inte ett
  rum på servern); inga AI-ubåtar (B-36) i världen.

**Lasten per område (3.6, mätt igen efter gallringen i 3.7)**, för målet för hur många båtar ett område och servern
ska klara. `kalibrering/varld_last.py`, 1–8 båtar med ja-boten i samma värld, vyerna byggda och packade som servern gör;
2 h speltid, de två sista 6 h (frö 1). Före: M3.6 (omräknad med djupprofilen packad som servern gör, `ProfileItems`);
efter: 3.7, med sonarns, profilens och sjökortets tabeller som glömmer och kunskapens bäringar gallrade.

| båtar | tid | ms per båt och spelsekund (varav vyerna), före ⇒ efter | andel av en kärna | minne (topp) | sparfil |
|---|---|---|---|---|---|
| 1 | 1 | 1,9 (1,6) ⇒ 2,2 (1,8) | 0,2 % ⇒ 0,2 % | 64 ⇒ 57 MB | 0,8 ⇒ 0,8 MB |
| 2 | 1 | 2,8 (2,1) ⇒ 3,1 (2,3) | 0,6 % ⇒ 0,6 % | 86 ⇒ 62 MB | 1,9 ⇒ 1,9 MB |
| 4 | 1 | 2,6 (2,2) ⇒ 3,0 (2,4) | 1,1 % ⇒ 1,2 % | 109 ⇒ 70 MB | 3,0 ⇒ 3,1 MB |
| 8 | 1 | 3,8 (3,1) ⇒ 3,2 (2,5) | 3,0 % ⇒ 2,5 % | 176 ⇒ 88 MB | 6,3 ⇒ 6,4 MB |
| 1 | 10 | 1,3 (0,8) ⇒ 1,3 (0,9) | 1,3 % ⇒ 1,3 % | 59 ⇒ 57 MB | 0,8 ⇒ 0,8 MB |
| 2 | 10 | 1,9 (1,0) ⇒ 1,8 (0,9) | 3,8 % ⇒ 3,5 % | 69 ⇒ 61 MB | 1,9 ⇒ 1,9 MB |
| 4 | 10 | 1,6 (1,0) ⇒ 1,4 (0,9) | 6,2 % ⇒ 5,5 % | 82 ⇒ 68 MB | 3,0 ⇒ 3,1 MB |
| 8 | 10 | 2,0 (1,3) ⇒ 1,7 (1,1) | 16 % ⇒ 14 % | 112 ⇒ 84 MB | 6,3 ⇒ 6,4 MB |
| 1 | 10, 6 h | 2,4 (1,3) ⇒ 2,7 (1,4) | 2,4 % ⇒ 2,7 % | 80 ⇒ 61 MB | 2,3 ⇒ 1,5 MB |
| 8 | 10, 6 h | 3,1 (2,0) ⇒ 2,7 (1,7) | 25 % ⇒ 22 % | 283 ⇒ 105 MB | 10,9 ⇒ 10,9 MB |

- **Minnet växer inte längre med patrullen.** Processen börjar på 43 MB; varje båt utöver den första lägger till ~4 MB
  efter 2 h och ~6 MB efter 6 h (före: 8 och 29 MB). 8 båtar i tid 10 efter 6 h 283 ⇒ 105 MB. Sjökortets tabell hos
  servern är 1,0–1,3 MB per spelare efter 2 h och 1,2 MB efter 6 h (före 7,7 och 15,8 MB för en båt).
- **Processorn är densamma inom bruset** (±15 % mellan körningar): havet är billigt (0,4–1 ms per båt och spelsekund),
  vyerna är 60–80 %. Det som fortfarande växer från 2 h till 6 h (8 båtar i tid 10: 1,7 ⇒ 2,7 ms) är att området fylls
  efter kalendern (41 ⇒ 75 fartyg) och att fler kontakter står i vyerna, inte historiken.
- **Sparfilen** är ~0,8 MB per båt efter 2 h och 1,4–1,5 MB efter 6 h. Bäringarna var hälften av den med en båt (2,3 ⇒
  1,5 MB), men med 8 båtar hör var och en mindre och har färre bäringar (150–1 800), och filen är djupprofilens hörda ljud
  (3,9 MB, 3 h, mest patrullernas pingar) och vattenfallets märken (2,0 MB, 1 h). Båda har fasta fönster, så filen
  följer aktiviteten och inte patrullens längd (en båt efter 24 h: 3,1 MB). Att packa den (gzip) är M5.5:s sak.
- **Målet.** Ett område: **högst 8 båtar, i tid ≤ 10** (taket i M5.4). Det är ~¼ kärna och ~110 MB på Macen efter 6 h;
  på servern (Hetzners kärnor ~2,5 gånger långsammare per båt och spelsekund, `docs/SERVER.md` § 6) ~½ kärna. Servern
  (256 MB och 100 % i tjänsten): **8 båtar sammanlagt i världen**, ett område med 8 eller två med 4 (två processer à
  ~45 MB i botten och ~6 MB per båt, ~150 MB), bredvid lobbyns 20 övningsrum (72 MB, upp till ~½ kärna i tid 10 på
  servern). Fler båtar kräver större `CPUQuota` eller en starkare server; det mäts på servern i M5.6. Rummens trafik per
  spelare (`server_matning.py`) mäts inte här.

**Kontrollpunkt B:** är en världspatrull roligare än scenarierna? Om inte stannar världen här, och klienten
(M1, sedan M4 och M6) gäller ändå scenarierna och flerspelet. Inget i M0–M3 blir bortkastat.
*(Avgjord 2026-12-17: världen ska vidare, och scenarierna finns kvar bredvid den i klienten. Det som talade emot,
långa tomma stunder och uppgifter utom räckhåll, blir M3b före M5.)*

### M3b, en levande värld, lokalt (7–8 steg)

Världen ska ha något värt kaptenens uppmärksamhet ofta, utan att något läggs ut för just den båten och utan slumpade
kriser: livet kommer ur havet, staben och fienden, efter kalendern och området. Allt i `sim/` och i Textual-verkstaden,
där botarna mäter det, så att M5 tar en värld som redan är levande till servern. Fingeravtrycket för de gamla
scenarierna ska stå; det som ändras, ändras i världspatrullen.

| steg | vad |
|---|---|
| 3.7 | *(byggt 2026-12-17)* Gallringen: djupprofilen, serverns sjökortstabell och kunskapens bäringar växer inte längre med patrullen (djuploggen var redan kapad till 3 h; sonar behåller ett ljud per sekund och sonarns, profilens och sjökortets tabeller glömmer det som fallit ur vyn, sjökortets långa spår i block, 61 000 ⇒ 3 400 delar efter 6 h; kunskapens bäringar gallras till den senaste timmen per spår; spelet oförändrat). Lasten mätt igen: 8 båtar i tid 10 efter 6 h 283 ⇒ 105 MB, processorn densamma; målet 8 båtar per område och 8 sammanlagt på servern (3.6, Lasten per område) |
| 3.8 | *(byggt 2026-12-18, `campaign.WorldTheatre._reach`, `Intel`)* Staben ger bara det du hinner: uppgiften väljs ur det båten kan nå i sin fart före målet (förhåll, tid till skärning, nästa sambandstillfälle). Det som går förbi utom räckhåll blir en underrättelse i telegrammet ("konvoj 40 nm N, kurs 090, utom räckhåll för er") i stället för en missad uppgift. Staben räknar från sin bild av vårt läge (där den satte båten, sedan senaste rapporten), inte sanningen. Riktmärket, ja-boten: telegram 4 ⇒ 7 per dygn, luckor > 30 min 74 ⇒ 73 %, vägd 83 ⇒ 70 min; verktyg 68 ⇒ 75 %, 76 ⇒ 119 min (botarna missar fortfarande nästan alla uppgifter och verktygsboten missar tillfällena under anfallet; siffrorna i `kalibrering/README.md`). *Rättat 2026-12-18:* en uppgift som inte nått båten avgörs inte mot sanningen (förut valdes den om och drogs tillbaka var 10:e s tills tillfället gått förlorat); ja-boten 71 %, vägd 68 min, verktyg 73 %, 99 min |
| 3.9 | *(byggt 2026-12-18, `area.Ground`, `fishing.FishingFleet`, `TrafficDef.remove_out_nm`)* Havet är aldrig tyst: fisket, handelslederna, trålarna och lotsbåtarna (finns i `sim/`) läggs ut efter kalendern och området, fiskelägen på bankerna och handel i lederna. Sonar har nästan alltid något att klassa, plottet något att räkna på och besättningen något att föreslå, och de riktiga målen gömmer sig bland dem. Byggt: fyra fiskelägen i kalendern (nattfiskare ut kl 17 och hem kl 06, dagbåtar tvärtom), sju leder (Gamla Bahamakanalen, Floridaleden, fraktfartygen mot Kuba, hälften sovjetiska), och det som gått ut ur området tas bort; 10–20 handelsfartyg och 5–10 fiskebåtar dygnet runt. Lotsbåtar finns inte i `sim/` (`pilotage.py` är lotsen som styr fartygen undan land) och behövs inte på djupt vatten. Riktmärket (16 frön): verktygsboten, som tittar i periskopet, 72 ⇒ 63 %, vägd 86 ⇒ 55 min; ja-boten, djupt, 69 ⇒ 72 %, 63 ⇒ 80 min (spridningen: i sjögång 4 hörs ett handelsfartyg bara 2–3 nm på 80 m, en fiskebåt 0,5 nm). Det civila havet syns när båten kommer upp, vilket 3.10 ska ge. Lasten 8 båtar i tid 10: 10 ⇒ 14 % av en kärna (2 h), målet håller. *Rättad samma dag:* hemma ligger fiskebåtarna förtöjda och stilla, högst två per hamn (förut körde de i cirklar vid hamnen och flottan växte medan en båt låg nära); verktygsboten då 68 %, 74 min (en del av vinsten var felet), ja-boten oförändrad |
| 3.10 | *(byggt 2026-12-19, `Scenario.report_windows`, `campaign.Rhythm`, `Headquarters.schedule_missed`)* Sambandstiderna som dygnets rytm: upp till antenndjup på fasta tider, telegrammen in och rapporten ut, med pejlnätets och flygets svar och beredskapen som stiger. Ett återkommande beslut med risk, och något att planera mot mellan tillfällena. Byggt: lägesrapport var 6:e timme (eller vid ett tillfälle före), radiomannens förvarning, rundblick, kort rapport och förslag att lämna platsen; stabens fråga när den saknas; fienden som pejlat oss vid två sambandstider i rad skickar flyget dit före nästa och staben varnar. Riktmärket i Actions (16 frön): ja 73 ⇒ 75 %, vägd 80 ⇒ 80 min; verktyg 68 ⇒ 72 %, 74 ⇒ 127 min; 60–65 % av speltiden i långa luckor är jakt (`jagade`), som inte ger något nytt att räkna: det är 3.11:s sak. *Rättat samma dag:* periskopet uppe räknas som rundblicken, och den korta lägesrapporten släcker inte spaningens rapport (hela rapporten föreslås vid sambandstiden); ja 78 %, 124 min, förlorade 7 ⇒ 4, verktyg oförändrad |
| 3.11 | *(byggt 2026-12-19, `campaign.WorldTheatre._search`, `enemy.RingSearch`)* Fienden söker: efter en sändning eller en sänkning går en jaktgrupp till den pejlade platsen och söker utåt i en växande ring, så att det märks att någon letar, och ger upp efter beredskapens tid. Byggt: jaktgruppen till fiendens bild av platsen (pejlfixet med dess fel, eller där fartyget sjönk), först kring punkten, sedan utåt i en ring som växer med 4 kn, åt var sitt håll med långsam pingtakt; en tappad kontakt börjar ringen om där; en ny pejling flyttar sökningen; de ger upp efter 90 min + 60 min per steg i beredskapen (högst 6 h). Sonar: en pingare som jagade oss och hörs svagt tre gånger i rad har inte oss längre (förut höll en avlägsen eskort båten "jagad" i timmar; fingeravtrycket skiljer bara i sundet-in, `kontroll.py` som baslinjen). Det mesta av den jagade tiden är en jagare i 15 kn som följer en ubåt i 13–15 kn på djupet utan att komma ikapp; att låta den gå in fortare (`overtake_kn`) tog dötiden till 54–56 % men 15 av 16 spel gick förlorade, så den är av och ett beslut. Riktmärket i Actions (16 frön): ja 78 ⇒ 69 %, vägd 124 ⇒ 66 min, förlorade 4 ⇒ 9; verktyg 72 ⇒ 70 %, 127 ⇒ 85 min, förlorade 8 ⇒ 10. *Rättat samma dag:* sonar släpper jakten efter tre svaga pingar bara om pingarna aldrig varit säkert nära, annars efter 30 min utan en nära ping (patrullbåten i sundet-in på 0,3 nm hörs lika svagt som jagaren på 8 nm); fingeravtrycket som före 3.11 i alla scenarier; ja 67 %, 54 min, förlorade 10, verktyg 69 %, 73 min, förlorade 10 |
| 3.12 | *(byggt 2026-12-19, `sim/subpatrol.py`, `area.SubPatrol`)* Andra ubåtar i området: B-36 (`foxtrot.py`) och en amerikansk jaktubåt på egen patrull, de svåraste och mest levande kontakterna; de andra spelarnas båtar kommer i M5.4. Byggt: båda efter kalendern, en åt gången var, i området större delen av tiden (B-36 i öster, jaktubåten i norr där konvojerna kommer in); B-36 snorklar in och ut, staben meddelar när den gått in, och en patrullerande jagare (eller flyget) som ser snorkeln håller den nere med övningsladdningar i 90 min, som i oktober 1962, och staben säger det; jaktubåten följer och dokumenterar oss högst 90 min och skjuter bara med skäl (i krig när vi sänkt något, och när den hört oss skjuta; stark beredskap räckte inte, då sänkte den 2 av 16 botar utan att någon hört den). Ubåtarna hörs nästan aldrig (sonar gav dem en beteckning 4 gånger på 32 spel); det som når kaptenen är telegrammen och jagarna som pingar på B-36 i fjärran. Riktmärket i Actions (16 frön): ja 67 ⇒ 61 %, vägd 54 ⇒ 50 min, förlorade 10 ⇒ 8; verktyg 69 ⇒ 64 %, 73 ⇒ 52 min, förlorade 10 ⇒ 12 (andra frön; 20 ⇒ 20 för båda). *(Rättad 2026-12-19: jagaren som håller B-36 har inte oss på datumet på B-36, staben får veta efter 10 min, `at_war` ur scenariot; ja 64 %, 56 min, verktyg oförändrat)* |
| 3.13 | *(byggt 2026-12-19, `area.Crisis`, `campaign.WorldTheatre._crisis`)* Krisens kalender i området: historiska händelser på fasta dagar (karantänlinjen dras, fartyg vänder, beredskapen höjs). Epoken i M7 bygger vidare på samma kalender. Byggt, i spelets historia (kriget från den 28): 28 okt 08.00 blockadlinjen tvärs över lederna mot Kuba med två jagare som stoppar fraktfartygen, 12.00 Moskva beordrar de sovjetiska fraktfartygen att vända (de som är på väg girar hem, inga fler går; en sovjetisk led mot Kuba, 0,5 i timmen, tills dess), 18.00 beredskapen höjs till minst 1,5 och sjunker inte under det, 29 okt 00.30 huvudstyrkan går mot Kuba, 12.00 linjen flyttas närmare Kuba; staben telegraferar varje händelse, Radio Moskva sänder igen från den 29. Samma i alla frön, aldrig för en båt. Hittat på vägen: en ny avgång längs en rutt föll bort i 15 % av fallen (rättat för sig, commit 8ba1eee). Riktmärket i Actions (16 frön, före med rättningen): ja 62 ⇒ 64 %, vägd 51 ⇒ 53 min, förlorade 8 ⇒ 12; verktyg 63 ⇒ 72 %, 50 ⇒ 89 min, förlorade 11 ⇒ 8. Krisen ger 1–2 telegram per dygn och något att höra och räkna (fartyg som vänder, jagarna på linjen), men dötiden är fortfarande jakten (48 och 66 % av speltiden), mest av områdets patruller |
| 3.14 | *(3.14a byggt 2026-12-17: mätningen, `varld.py riktmärke`, och utgångsläget; slutmätningen byggd 2026-12-20, rapporten nedan)* Riktmärket: något värt kaptenens uppmärksamhet (en ny kontakt, ett telegram, ett förslag från besättningen), mätt med botarna i `varld.py` före och efter 3.8–3.13; siffrorna i `kalibrering/README.md`. **Målet** (ändrat 2026-12-17 efter utgångsläget): dötiden, för ja- och verktygsboten högst 30 % av speltiden i luckor över 30 min och väntan från ett slumpvis ögonblick (vägd median) högst 20–30 min; den passiva boten redovisas men är inget mål. **Utgångsläget** (8 frön, karibien 24 h; krig 14 h inom parentes): lucka median passiv 17 (5), ja 7 (6), verktyg 6 (5) min; p90 134 (188), 58 (35), 45 (24) min; speltid i luckor över 30 min 92 (90), 74 (52), 68 (46) %; vägd efter tid (luckan en slumpvis sekund ligger i) 669 (290), 83 (32), 76 (25) min. Medianen av luckorna är redan under 20 min, för att stunderna kommer i klungor; det som skiljer världen från krig och som stegen ska flytta är andelen i långa luckor och den vägda medianen (målet ovan). **Efter 3.8–3.13** (8 frön, i Actions): ja 74 ⇒ 62 %, 83 ⇒ 49 min; verktyg 68 ⇒ 80 %, 76 ⇒ 135 min; passiv 92 ⇒ 94 %, 669 ⇒ 340 min; krig som förut (ja 50 %, 30 min; verktyg 48 %, 27 min). Målet är inte nått: nästan all dötid är jakt (ja 47 av 62 %, verktyg 76 av 80 %) |

**Rapporten efter M3b (2026-12-20, 3.14).** Byggt: staben ger det båten hinner och berättar resten (3.8), havet med
fisket och lederna efter kalendern (3.9), sambandstiderna som dygnets rytm (3.10), fienden som söker i en växande ring
(3.11), B-36 och den amerikanska jaktubåten (3.12) och krisens kalender (3.13). Allt ur kalendern, området, staben och
fienden, samma för alla båtar; de gamla scenarierna har fingeravtrycket kvar och
`kontroll.py` som baslinjen. Siffrorna i `kalibrering/README.md` (3.14).
- **Riktmärket** (8 frön, 24 h; utgångsläget ⇒ efter): ja i luckor > 30 min 74 ⇒ 62 %, vägd median 83 ⇒ 49 min, per
  dygn kontakter / telegram / förslag 19 / 4 / 57 ⇒ 27 / 14 / 88; verktyg 68 ⇒ 80 %, 76 ⇒ 135 min. Krig 14 h som
  referens: ja 50 %, 30 min, verktyg 48 %, 27 min. **Målet (30 %, 20–30 min) är inte nått.**
- **Det som är tomt är jakten:** ja 47 och verktyg 76 procentenheter av den långa dötiden är tid då fienden har oss;
  utanför jakten är det 15 och 4. Beredskapen stiger till "stark" (median > 3 från 10–12 h, utgångsläget 0,5–0,9) av
  rapporterna var 6:e timme (6 av 8 pejlade), periskopet som ses och krisens golv, och patrulljagarna följer båten i
  timmar utan att något nytt hörs. Natten (00–06) är tommast: ja 70–90 %, verktyg 93–97 % av timmarna i långa luckor;
  morgonen (06–09) 44–52 %.
- **Farligheten** har vuxit: ja förlorad 0 ⇒ 5 av 8, verktyg 3 ⇒ 3; botarna sänder vid varje sambandstid och gör inget
  åt en jakt.
- **Lasten** (8 båtar, tid 10, 6 h): 22 ⇒ 29 % av en kärna och 105 ⇒ 120 MB (fartygen 75 ⇒ 99); inom servern (256 MB,
  100 %) men över målet från 3.7 (~¼ kärna, ~110 MB), ~¾ kärna på servern. Mäts där i M5.6.
- **Förslagen, beslutade och byggda 2026-12-20** (kaptenen: "att vara jagad är inte dötid, och det ska vara möjligt att
  undkomma"; `docs/ANDRINGAR.md`, förlusterna): (1) riktmärket räknar inte tiden som jagad i luckorna, den jagade tiden
  står på en egen rad; (2) områdets jagare bryter en jakt de inte kommer någon vart med (30 min utan att komma in och
  fälla, eller sex skarpa fällningar) och går hem, och beredskapen sjunker fortare efter 3 lugna timmar (och maskin
  föreslår omstart igen efter ett andra snabbstopp); (3) mätboten
  `undvik` (under skiktet på smygmotorn): den förloras oftast, för att jagaren med kontakt fäller på en långsam båt, så
  besättningens råd (djupt och fort) står kvar; (4) natten behövdes inte för målet och är inte byggd. I Actions (16 frön,
  24 h) före ⇒ efter: ja förlorad 12 ⇒ 3, jakterna undan 59 ⇒ 97 %, i luckor > 30 min 25 % och vägd 21 min (med jakten i
  luckorna 64 ⇒ 44 %, 53 ⇒ 25 min); verktyg förlorad 8 ⇒ 1, undan 67 ⇒ 99 %, 17 % och 14 min (72 ⇒ 36 %, 89 ⇒ 19 min).
  **Målet (30 %, 20–30 min) är nått** för båda.

### M4, vyerna i klienten (10–14 steg)

| steg | vad |
|---|---|
| 4.0 | Värdena för färger, avstånd och storlekar; huvudskärmen i tätt läge (byggt 2026-12-17) |
| 4.1–4.3 | Sjökortet: linjer, kurvor, djupkurvor, ellipserna för osäkerheten, fria etiketter, zoom och mitt med vyns tangenter, plottets blyerts (byggt 2026-12-17: vyramen, ritningen i SVG, teckenförklaringen) |
| 4.4–4.5 | Sonaren: bäring och tid i full upplösning, plottets lösning ovanpå, ljusstyrkan efter styrka (byggt 2026-12-17: canvas med ritlista, SVG för text, kontaktraderna, teckenförklaringen; sändningen kapar punkten för just nu) |
| 4.6–4.7 | Ubåten: profilen och systemtavlan (byggt 2026-12-17: profilen och genomskärningen i SVG, tavlan i HTML med terminalens fällning; profilen som tillägg över nätet) |
| 4.8–4.9 | Centralen och instrumenten (byggt 2026-12-17: mätarna i SVG med visarnas tröghet, julgranen och snabbtelefonen, periskopet och luckan, raderna i ett litet fönster; granskningens rättelser samma dag) |
| 4.10–4.13 | Utsikten: bryggan och periskopet, siluetterna som ytor, ljuset, sjögången och sikten. Bilden ska visa utkikens osäkerhet (dis, oskärpa) och inte mer än utkiken vet (byggt 2026-12-17: okularet, panoramat och remsan i SVG, siluetterna ur `PROFILES`, molnen och regnet i bilden, periskopets tangenter som kaptenens hand) |
| 4.14 | Loggboken som lager, telegrammen och fjärrskrivaren (byggt 2026-12-17: lagret som samma logg i ett annat läge, remsorna ur `Report.data`, ordern på fjärrskrivaren, slutrapporten som донесение sist i loggen) |

Varje vy provas med vitest mot fixturerna i ljusa och mörka färger, och Playwright tabbar igenom alla i båda. Värdena för
färger, avstånd och storlekar (beslut 9) läggs först, före sjökortet.

### M5, världen på servern (5–6 steg)

| steg | vad |
|---|---|
| 5.1 | *(byggt 2026-12-20, `server/omrade.py`)* En process per aktivt område. Lobbyn startar området när en båt går in, och sparar och stänger det när den sista går (`VARLDEN.md` § 10). Byggt: `{"op": "enter", "area": "karibien"}` i lobbyn startar `python -m server.omrade` (världspatrullen med en båt), som läser `omraden/karibien.json` i datamappen om den finns (`Sea.from_state`) och annars bygger området ur ett frö; orderna och sändningarna går genom processens stdin och stdout. När den sista anslutningen gått sparar processen (atomärt, med platsernas nycklar) och slutar; nästa båt startar en ny process som går vidare där världen stod. En patrull som slutat sparas som `.slut.json` och området börjar om. Lobbyn stänger (SIGTERM, Ctrl+C) och en lobby som dör (stdin tar slut) sparar också. ~63 MB och 0,3 s att öppna per område på Macen. Vem som äger en båt är 5.2: utan nyckel tar en ny kapten båten om ingen har den (med en ny nyckel). Rättat efter granskningen: skräp från klienten stänger bara den anslutningen, området sparas också när en kapten går och var 5:e spelminut, och hälsningen bär inte havets frö |
| 5.2 | *(byggt 2026-12-20, `server/spelare.py`)* Spelaren och båten: en anonym nyckel i `localStorage`, ingen inloggning och inga personuppgifter. Byggt: klienten skapar nyckeln och sparar den (`k114.spelare`, en per server) innan den första gången går in, och går in med den (`{"op": "enter", "area": …, "player": …}`); servern skapar aldrig nyckeln (rättat efter granskningen: en båt bunden till en nyckel som aldrig nådde webbläsaren). Båten hör till nyckeln: samma båt tillbaka, ingen annan nyckel får den; en ny spelare får en båt som ingen äger eller "området är fullt". Servern sparar bara nyckelns SHA-256 och när båten senast hade sin kapten. Ett nytt hav (patrullen slut) ger samma nyckel en ny båt. Öppet: hur länge en båt hör till en nyckel som inte kommer tillbaka (en båt per område tills 5.4) |
| 5.3 | *(byggt 2026-12-20, rättat efter granskningen samma dag: besticket följer med ur vilan, vilande båtar räknas i målen, tyst överlämning vid utloggningen, mässen i rummets takt; `sim/net.py`, `sim/sea.py`, `sim/durak.py`, `sim/stations/mess.py`, `web/client/src/vyer/hytt.ts`)* Hytten, som utloggning och som svaret på dötiden. Kaptenen lägger sig och tiden går i 60× medan starpom har befälet; starpom väcker vid kontakt, telegram eller stigande beredskap. Loggar kaptenen ut har starpom befälet i ~15 min, sedan går båten till vila och tas ur havet. Tillbaka med lägesrapporten. *Tillägg 2026-12-19 (idé, `docs/IDEER.md`):* mässen som ett andra läge i hytten, inte en ny vy: kaptenen spelar kort (durak) medan tiden går fort, och telefonen, sonar och larmet avbryter; regeln mot besättningsfigurer står kvar (kaptenen 2026-12-19: bara korten och mässen syns). Byggt: hytten i klienten (scenen i SVG, telefonen, beslutet, Enter svarar; öppnas och stängs med befälet, i Tab-ordningen bara då), samma vy i workern och mot servern. Starpoms väckning fanns (`stations/starpom.py`); stigande beredskap når besättningen som stabens telegram, och telegram väcker. Utloggningen (`docs/historik/VARLDEN.md` § 7): ensam i området tar starpom befälet genast och havet står still (området sparas och stängs); spelar andra för starpom båten efter `GRACE_S` och i `REST_AFTER_S` = 900 spelsekunder, sedan vilar den utanför havet (`Sea.rest`, `World.resting`) tills kaptenen kommer tillbaka, där den låg eller på närmaste säkra plats (inget fientligt fartyg eller annan båt inom 4 nm), och starpom lämnar över med lägesrapporten. Med en båt per område (till 5.4) syns vilan bara i rum med flera båtar (testerna, TCP-rummen). Mässen: `mässen`, `lägg 3`, `slå 3`, `ta upp`, `klar`, `ny giv`, `spela vidare`, `lämna mässen`; podkidnoj durak mot två platser som bara är baksidor på bordet, slumpen ur `rng_for("mässen")`, 60× tills något avbryter (i mässen också sonar och lampan). Tiden: ensam i området går sömnen och mässen i 60× också på servern (`VARLDEN.md` § 2, en ombord: som i dag); taket 10× med flera båtar kommer i 5.4 (beslut 5 säger "60× bara lokalt": att bekräfta) |
| 5.4 | *(byggt 2026-12-20, `server/omrade.py`, `sim/net.py`, `World.separate`, `Sea.retire`, `events.Boarded`)* Två båtar i samma område. Takten är den lägsta önskan, med taket 10×. Högst 8 båtar per område, och 8 sammanlagt på servern (12 sedan 7.10) (256 MB och 100 %; 3.6, Lasten per område): lobbyn säger nej till den nionde. Byggt: ett område har 8 båtar; de som ingen haft väntar i vila utanför havet och kostar inget, och den som går in tar en (patrullen börjar då: inga missade sambandstider, besticket från inträdet). Takten är den lägsta önskan och högst 10× med mer än en båt i havet (`SHARED_SCALE_CAP`, också lobbyns övningsrum); ensam i havet 60× i sömnen och mässen som i 5.3. Huvudraden visar havets takt och önskan efter pilen. Varje båt slutar för sig (sänkt, avbruten, tvingad upp, civilt fartyg sänkt med egen torped, hemma): båten tas ur havet och nyckeln får en ny ledig båt i samma hav; havet börjar om när världen slutar. Lobbyn: "området är fullt" vid 8 i området, "världen är full" vid 8 sammanlagt. Platsraden i klienten visar inte de lediga båtarna. *Rättat efter granskningen samma dag:* en båt som slutat ersätts av en ny ledig båt (8 i havet samtidigt, inte under havets livstid), slutrapporten är båtens egen, och patrullen räknas från inträdet (hemkallelsen 48 h, tiden ute 60 h; havets egen tid 7 dygn). Öppet: hur länge en levande båt hör till en nyckel som inte kommer tillbaka, och havets tid (`TODO.md`) |
| 5.5 | *(byggt 2026-12-20, `server/sparande.py`, `server/omrade.py`, `sim.state.EPOCH`)* Sparandet på servern: var 5:e minut speltid och vid utloggning. Säkerhetskopia, och epoken avslutas vid en driftsättning som inte går att migrera. Byggt: sparningen var 5:e spelminut och vid utloggningen fanns från 5.1; filen är nu packad (`.json.gz`, ~5 gånger mindre, 0,03 s för 8 båtar efter en timme) och skrivs med `fsync`. Säkerhetskopior i `omraden/kopior/`: när området öppnas och högst en i timmen när det sparas, som hårda länkar, de 12 senaste; en fil som inte går att läsa ger den senaste kopia som går. Epoken: varje område har ett epoknummer; världen börjar om när havets tid är slut (förut `.slut.json`) eller vid en driftsättning som inte går att migrera, det vill säga filens epok är lägre än kodens `EPOCH` (höjs för hand när en ändring i `sim/` inte går att migrera) eller varken filen eller kopiorna går att läsa (förut `.olasbar.json`, `.farre.json`). Den gamla världen med kopiorna läggs i `omraden/arkiv/` (3 epoker kvar), och kaptenerna som hade en båt där får en gång en rad i loggen (`epoch_end` i hälsningen). Menyns rad om epoken är 5.6. Rättat efter granskningen: en fil med fel form ger kopian, kopian när det sparas är en riktig kopia, en kapten borta i flera epoker får veta det, och världen börjar om när en ny spelare vill in i ett hav som är slut medan någon ser slutet |
| 5.6 | *(byggt 2026-12-20 lokalt, `web/client/src/meny.ts`, `/k114/omraden`, `kalibrering/omraden_last.py`; driftsättningen och mätningen på servern är ett eget steg)* *Världen* i klientens meny, och mätningen av lasten med flera områden på servern, mot målet från 3.7 (8 båtar i tid 10 ~½ kärna och ~110 MB efter 6 h). Byggt: raden "Världen – norr om Kuba" först i flerspelet, med läget som menyn frågar servern om (`Areas.status` ur `omraden/<nyckel>.lage.json`: epoken, havets dygn och datum, att världen börjar om, kaptenerna inne, fullt) och om spelarens förra värld har slutat (`k114.epoker`). Lasten på en lokalt startad server (6 h, tid 10, Macen): sparandet byggde hela havet som dict (halva minnet) och kodar nu ett objekt i taget; 8 båtar i ett område 222 ⇒ 151 MB och ~⅓ kärna, 4 + 4 i två 286 ⇒ 197 MB och ~⅓ kärna, med lobbyn 193 och 246 MB. Målet (~¼ kärna och ~110 MB här) är inte nått men ryms i 256 MB och 100 %; att öppna ett område med 8 båtar efter 6 h tar ~215 MB (`docs/ANDRINGAR.md`, `docs/TODO.md`). Rättat efter granskningen: menyn säger att den som har en båt i ett hav som är slut ser slutet medan kaptener är kvar, dygnet räknas i servern som datumet, en spelare med nyckel men utan sparad epok får ingen ledig båt utlovad, och ingen halv `.tmp` blir kvar |

Verktyg för felsökningen vid sidan av kön (kaptenen 2026-12-20): världsoraklet (`kalibrering/varldsorakel.py`),
lägesbyggaren (`kalibrering/lage.py`) och **V3** *(byggt 2026-12-20, granskat och rättat samma dag, `kalibrering/spela_upp.py`, `Room.journal`,
`Room.note`)*, att spela upp en spelares värld lokalt ur områdets sparfil: kaptenens `fel <text>` antecknas i filen
(med en kopia av läget i `omraden/fel/`), och verktyget spelar upp rummets journal från filens tid eller från en
markering, med rapporterna per båt, sanningsloggen och oraklet.
**V4** *(byggt 2026-12-20, rättat samma dag, `web/client/bilder/`, `playwright.bilder.config.ts`, `?stilla`)*, bildjämförelsen av
klienten: menyn och varje vy (översikt, central, sjökort i båda färgerna, sonar, ubåten, utsikten, loggboken, hytten,
mässen) i kuba-kort, konvoj-kort (periskopet) och övningen i ytläge (bryggan), med fast frö i workern, i mörka och ljusa
färger (kuba-kort bara i mörka: rött ljus), 1600×1000, mot referensbilderna per plattform; rapporten med före, efter och skillnad (`npm run bilder`,
`npm run bilder:uppdatera`; `tests/valj.py` när klientens utseende eller spelet ändrats, `tests/ci.py bilder=1` i Actions).
**V6** *(byggt 2026-12-20, `kalibrering/anslutningsprov.py`)*, anslutningsprovet mot en lokalt startad server: 4–8
botar i Karibien över websocketen som tappar anslutningen (kortare och längre än `GRACE_S`, också till vilan), loggar
ut, går in igen med samma och med en ny nyckel, och går alla (området sparas, stängs och öppnas likadant), i tid 10;
larm i oraklets form när en regel bryts (samma båt, starpom efter `GRACE_S`, vilan efter `REST_AFTER_S`,
lägesrapporten, ingen båt utan befäl, området, serverns logg, minnet). Loppen (6 botar 2 h, 8 botar 1 h): serverns logg
tom, minnet högst 211 MB, och ett fel i `sim/`: starpom lämnar befälet åt en utloggad kapten när ett larm kallar honom
(`docs/TODO.md`).
**A1** *(byggt 2026-12-20, `server/granser.py`, `kalibrering/fuzzprov.py`)*, gränserna på servern mot en spelare som
medvetet saboterar för andra (kaptenens beslut 2026-12-20): adressen bara som saltad hash (saltet i serverns tillstånd),
order 10/s med en hink per anslutning, 4 KiB och bara en order per meddelande (trasigt stänger anslutningen i lobbyn
och når aldrig områdets process; `wire.decode` på klientens meddelande borta), 10 anslutningar i minuten, 3 nya
spelarnycklar och 5 `fel` i timmen och 2 båtar samtidigt per adress, och havet väntar på en försvunnen kapten bara
efter minst 60 s ombord och en gång i 10 min per adress (fuzzprovet: korta besök höll annars havet stilla). Fuzzprovet
mot en lokalt startad server: inga larm, alla angrepp stoppade, de ärliga kaptenerna märkte inget, ingen sanning i
trafiken. Öppet: ett botnät kan ta områdets båtar, och tid 1 från en kapten håller havet (`docs/TODO.md`).
*Rättat efter granskningen samma dag:* en adress (eller ett IPv6-nät /48) räknar högst 3 nycklar, alltså båtar, i
världen under en vecka (förut tog den alla 8 på 2 h 40 min med tre nya nycklar i timmen); väntan räknas per nyckel och
bara när den ges; klientens taktgräns (15 i en följd, 5/s) är strängare än serverns hink.
**A2** *(byggt 2026-12-20, rättat efter granskningen 2026-12-21, `server/handelser.py`, `server/sparrar.py`, `server/admin.py`, `deploy/k114-admin`)*,
händelseloggen, spärrlistan och `k114-admin` mot missbruk: en logg per område och en för lobbyn (JSON-rader i
tillståndet, roterade vid 2 MB, fem kvar) med in och ut, skarpa skott, sänkningar, hemkallelser, krisens steg, spärrar
och `fel`, med spelarnyckelns och adressens hash (aldrig nyckeln, adressen eller texten); spärrlistan för en spelare
eller en adress med utgångstid i `sparrar.json`, som överlever en omstart; verktyget talar med lobbyn genom en
unix-socket i tillståndet (aldrig över nätet) och listar båtarna, sparkar ut (båten till starpom), spärrar och häver,
startar om ett område från en säkerhetskopia och visar loggen. Provat lokalt (`tests/test_admin.py`), aldrig mot
servern; hur det körs över ssh står i `docs/SERVER.md`.
**A3** *(byggt 2026-12-21, rättat efter granskningen samma dag: den som tiger räknas mot den som håller havet, spärren kortas aldrig, bara overksamheten utan väntan; `server/hemkallade.py`, `sim/net.py` `Room.scale`, `server/omrade.py` `Area._idle`,
`tests/test_mot_sabotage.py`)*, mekaniken mot sabotage i spelet (kaptenens beslut 2026-12-20): den som kallats hem för att
ha sänkt en egen båt (7.0) väntar 30 min i verklig tid innan han går in igen (en ny båt), och andra gången på ett dygn
spärras spelarnyckeln ett dygn i spärrlistan, med beskedet i menyn; en kapten utan order på 5 min räknas inte i havets
takt, och ingen ensam håller havet under tid 5 i mer än 10 min när de andra vill högre; en kapten som inte rört något
(order, `fel` eller klientens närvaro vid en tangent eller ett klick) på 20 min lämnar befälet åt starpom som vid en
utloggning, och platsen blir ledig. Krisen som inte tippar på ett skott byggdes i 7.8 (nedan). Fingeravtrycket orört (bara rummet och servern).
**A4** *(byggt 2026-12-22, `server/omplacering.py`, `sim/stations/radio/moves.py`, `tests/test_omplacering.py`)*, omplacering
genom omröstning (kaptenens beslut 2026-12-20): `begär omplacering B-130` går med radion när minst tre kaptener är i
området, staben frågar de andra (`staben ja`, `staben nej`, 10 min), och med minst två ja, från två olika nätadresser (beslutat 2026-12-22), och två tredjedelar av svaren för
starpom båten till ett grannområde med 7.7:s överfart; kaptenen spärras från området i en timme (A2:s spärrlista, per
område). Skydden, loggen och det som återstår står i `docs/SERVER.md` § 3.
**U2** *(byggt 2026-12-22, `kalibrering/utlaggningsprov.py`, jobbet `prov` i `pages.yml`, `tests/test_utlaggningsprov.py`)*, provet
efter utläggningen (kaptenens beslut 2026-12-21): sidan, serverns hälsa och områden, och en bot i världen i ~30 s, över
spelarnas väg och utan ssh. Hälsan säger om servern sparar (`tillstand`, `las`). Kört på riktigt först vid nästa
utläggning. Rättat efter granskningen samma dag (fel version av sidan, den förra servern, frånvarande kapteners hav).
`docs/SERVER.md` § 5.
**S1** *(byggt 2026-12-22, `server/statistik.py`, `server/dotid.py`, `handelser.Stay`, `tests/test_statistik.py`)*, statistik ur
händelseloggen (kaptenens beslut 2026-12-21): `k114-admin statistik [område] [--dygn N] [--json]` med spelare,
sessionslängd, var och när man slutar, dötiden per område, sänkningar, förluster, omplaceringar och spärrar, bara antal
och tider. Världsoraklets ja-bot svarade aldrig ja (den fick inga rapporter): rättat. `docs/SERVER.md` § 3.
**T1** *(byggt 2026-12-21, `sim/tma.py` `_warm_fit`, `Knowledge.resolve`; siffrorna i `kalibrering/README.md`, Profilering)*,
plottet snabbare på ärliga sätt (kaptenen 2026-12-20): varmstart från spårets förra lösning på samma ben, med fall
tillbaka till de sju startavstånden; plottet ser aldrig sanningen och kvaliteten härleds som förut. Plottet mot sanningen
oförändrat (goda grovt fel 4,8 ⇒ 4,7 %, säkra 0,7 % som förut), TMA i konvoj-kort 1,7× fortare. Glesare omräkning och
brytpunktstestet vid behov behövdes inte: plottet räknar redan om var 30:e s och testet går med omräkningen.

### M6, ljudet och ensamspelet i klienten (8–10 steg)

| steg | vad |
|---|---|
| 6.1 | *(byggt 2026-12-19, `web/ljud.py`)* Slingorna och engångsljuden förrenderas i `web/bygg.py`: MP3 ur samma syntes som Textual-versionen, ~2 MB, med slingorna vikta runt i ändarna så att avkodarens fördröjning inte ger skarv; Pages kör bygget med `uv` |
| 6.2 | *(byggt 2026-12-19, `web/client/src/ljud/`)* `ambient_targets` och mixern i TypeScript, med Web Audio: `mal.ts` (bakgrundsljudet, provat mot Pythons mål i fixturen `ljudmal.json`), `mixer.ts` (slingor med glidande volym, panorering och takt, enstaka ljud, tanh som i `Ambience`), `ljudbord.ts` (larmen, hydrofonen, de egna ljuden och skeppsklockan som `SoundBoard`; talet väntar på larmet), `ctrl+t`/`ctrl+l` och `ljud` slår av och på allt. Inte med: högtalarutropet vid överlämnandet (kommer med uppvärmningen, 6.5) och talets effekter (webbläsarens talsyntes går inte genom mixern) |
| 6.3 | *(byggt 2026-12-19: bilden, remsan, texterna och flerspelets rader i `web/client/src/meny.ts`; ljudet samma dag i `src/ljud/menyljud.ts`: musiken, hamnen, fjärrskrivaren, telegrafklockan vid avfärd och Radio Moskvas inspelade röst)* Startmenyn som i Textual-versionen (`ui/menu.py`, `menutext.py`, `menu_scene.py`, `menu_audio.py`; `docs/system/granssnitt.md`, Huvudmenyn), återskapad i klienten (beställt 2026-12-19: "mycket stämningsfull"): sidhuvudet som hemlig handling på rött fält, stämpeln per uppdrag efter datumet, fjärrskrivarremsan med kalendern 1–28 okt, stridsberedskapen som blinkar, К-114 vid kaj i braille, färgerna ockra och flaggrött; ljudet (musiken, hamnen, fjärrskrivaren, telegrafklockan vid avfärd) och Radio Moskva med de inspelade sändningarna i `ui/radio/`. Texterna exporteras ur Python (som `ord.json`), inte skrivna två gånger. Flerspelets rum och *Världen* (5.6) blir rader i samma meny |
| 6.4 | *(byggt 2026-12-19: `web/worker.py`, `web/sim_paket.py`, `web/client/src/worker.ts` och `ensam.ts`)* Workern: Pyodide, `sim/`, ett lokalt `Room` med en båt (`Room.scenario`) och klockan på `setTimeout` (`sim.net.Clock`, utlyft ur `server/app.py` och delad med servern), utan Textual; `?scenario=` i klientens adress |
| 6.5 | *(byggt 2026-12-19, `web/client/src/main.ts` `Klient.ensam`, `skarm.ts`)* Scenarioväljaren, uppvärmningen och ordern som skrivs ut: menyns uppdrag går ensamma i workern (telegrafklockan först); ordern skrivs ut medan vakten går ("Vakthavande gör klart vakten …", sedan "Tryck Enter för att ta befälet."); klockan börjar när kaptenen tar befälet, med raderna och vakthavandes utrop i högtalaren som i Textual (`ui/app.py` `_start`, texterna i `ord.json` `befal`); "Till menyn" och sidan frågar under ett uppdrag |
| 6.6 | *(byggt 2026-12-19, `web/client/src/sidor.ts`, `installning.ts`)* Handboken och inställningarna ur exporterad JSON (`ord.json` `handbok`, `installningar`; texterna som konstanter i `ui/manual.py`, `ui/settings.py`, `ui/menu.py`): menyns rader Inställningar (ljud, tal, uppläsning, slumpfrö, sparade i `localStorage`) och Order och ordlista, som sidor i menyns mitt medan musiken och remsan går vidare. `hjälp` i spelet är `sim/`:s svar som förut |
| 6.7–6.8 | *(byggt 2026-12-20, `web/client/src/tal.ts`, `ljud/ljudbord.ts` `talEffekt`, `tests/test_webbworker.py`, e2e `ensam.spec.ts`)* Hytten i scenarierna lokalt, med väckningen, telefonen och sömnen i 60× (världens hytt kommer i 5.3; vyn `hytt` och mässen finns sedan 5.3 i klienten och går i workern som mot servern: kvar är att prova scenarierna och hyttens ljud, `ambience.muffled`, telefonen och knackningen). Byggt: allt fanns utom rösten; provat i alla scenarier i workern (CPython, `test_webbworker.py` ett fall per scenario: ringer, lämnar tillbaka befälet eller sover kvar; rättat efter granskningen: ett larmförslag starpom själv verkställer tänder lampan och sänker inte tiden) och i Chromium med Pyodide: 57× i sömnen, ringer, Enter svarar, `jag har befälet` stänger hytten. Rösten följer `audio.speech_effect` som volym (telefonen 0,9, tystnaden 0,5); centralen genom skottet hörs inte, som förut) |

### M8, bytet (6 steg, före M7: beslutat 2026-12-20)

Stegen 8.1–8.6 står i `docs/BYTET.md` § 6 (väg A, snittet, beslutat 2026-12-20): klienten tar startsidan och den
gamla webben (Textual i Pyodide) tas bort i samma utläggning.

| steg | vad |
|---|---|
| 8.1 | *(byggt 2026-12-20, mätt i Actions i Chromium, Firefox och WebKit, körning 50634281253, ~12 min per webbläsare)* Kontrollpunkt C mätbar: Playwright per uppdrag i workern i tre webbläsare, startsidan utan server, listan över det spelaren hade och storleken i `web/README.md` |
| 8.2 | *(byggt 2026-12-20; granskningen rättad samma dag: varningen i flödet under orderraden, bygget till Pages provat i e2e-jobbet)* Klienten på startsidan: `bygg.py` och `pages.yml` bygger den till roten, `flerspel/` skickar vidare, titeln "K-114", varningen på telefon, Textual-menyns Flerspel till startsidan. Läggs ut tillsammans med 8.3 |
| 8.3 | *(byggt 2026-12-20)* Den gamla webbens kod bort (sidan, `start.py`, drivrutinen, `web_audio.py`, `tests/test_webb.py`) och Pyodide-vägarna i `ui/`; typsnittet flyttat till `web/client/fonts/` |
| 8.4 | *(byggt 2026-12-20)* Dokumentationen: README och Spela (klienten, Världen och Flerspel i menyn, "Utveckling" i stället för "Spela utan webbläsare"), `web/README.md`, `CLAUDE.md`, `docs/SERVER.md` § 0 och § 4, `docs/system/vyer.md` och `granssnitt.md`, den här planens ordning och `docs/ENGELSKA.md` beslut 2. E6 (README på engelska) kommer efter bytet |
| 8.5 | *(byggt 2026-12-20)* Verkstaden städad: `fonster.py`, `ikon/bygg-app.sh`, `ikon/webb/`, `ikon/K-114.icns`, extran `fonster` (pywebview, textual-serve) och `uv.lock`; `ikon/bygg.py` gör bara webbens png-filer; `say`-talet orört; `docs/TODO.md`:s handprov i terminalen och i den gamla webben strukna |
| 8.6 | *(klienten mätt 2026-12-20: 0,36 MB och 0,1–0,2 s till menyn, ~4,5 s till första uppdraget, `web/client/mat_pages.mjs`; serverns last och trafik en vecka efter står i `docs/TODO.md`, 2026-12-27)* Mätt efter bytet: klientens storlek och starttid på Pages, serverns last och trafik en vecka efter |

### M7, fler områden, hamnen och epoken (7–9 steg)

`VARLDEN.md` § 11 steg 6–7: Clyde och Barents först, eftersom de redan är byggda och kalibrerade. Varje område
byggs i de tre stegen i beslut 11 (flytta ut, fast kort, i världen); sedan Karibien (världspatrullen finns från M3) och Norska havet (svansen). Områdenas
fasta kort (land, djupkurvor, fyrar) blir statiska filer som Pages serverar och webbläsaren cachar (flyttat hit
från M0.2). Sedan hamnen
som en rad i menyn, och överfarten mellan områden. Till sist epoken: krisens kalender (som börjar i området i 3.13), fred, kris och krig,
kärnladdningen som slut och en ny epok vid driftsättning.

**7.1, Clyde som område** *(byggt 2026-12-21, i beslut 11:s tre steg)*: (1) havet ur scenariot till `area.CLYDE`,
fingeravtrycket oförändrat; (2) fast kort (`AreaDef.chart_seed`): clyde ja klar 3 ⇒ 2, clyde-in ja inspelad 12 ⇒ 14 av 16,
inom bruset, baslinjen sparad för de två; (3) området i världen (`clyde-varld`, i fred, inte i menyn eller på
servern än): Polarisbåtarna i kalendern som underrättelser, patrullerna och jaktgrupperna från baserna med
signalladdningar, mätt med `varld.py` i Actions (`kalibrering/README.md`).

**7.2, Barents som område** *(byggt 2026-12-21, i beslut 11:s tre steg)*: (1) havet ur scenarierna till två områden,
`area.KOLA` (Kolafjorden, övningen) och `area.NORD3` (packisen, Arktis och duellen), fingeravtrycket oförändrat;
(2) fast kort (`AreaDef.chart_seed`): ovning passiv på grund median 18 ⇒ 16 min, ja klar 122 ⇒ 124 min, Arktis och
duellerna oförändrade, baslinjen sparad för de sju; (3) packisen i världen (`barents-varld`, i fred, inte i menyn eller
på servern än): drivstationerna driver med isen, jaktubåten i kalendern, och under isen styr beredskapen jaktubåtarna
i stället för jagare och flyg; mätt med `varld.py` i Actions (`kalibrering/README.md`). Granskningens fynd rättade
(2026-12-21): T-3 är en främmande isstation för sonar, navigatören föreslår Nord-7 bara när den är målet, och
stationerna läggs ut igen när de driver ut ur ett hav som lever en vecka. Kolafjorden i världen väntar på
hamnen och rundturen vid kajen (7.6).

**7.3, Karibien klart** *(byggt 2026-12-21, beslut 11:s steg (1) och (2) för kuba, konvoj, krig och svansen)*: (1)
havet ur scenarierna till områden, `area.KVADRAT7` (kuba), `area.KVADRAT12` (konvojen), `area.KARIBIEN_KRIG` (kvadrat 14,
krigspatrullen) och `area.NORSKA` (Norska havet, svansen), fingeravtrycket oförändrat; (2) fast kort: Karibiens
(`seabed.karibien_seabed`, världspatrullens 60 × 60 nm) som kvadraterna 7, 12 och 14 är utsnitt ur (`AreaDef.window`),
och Norska havets eget; smala banker (verktygsboten förlorade 2 ⇒ 5 av 8 i världen med breda), kuba-kort ja 6 ⇒ 6 av
16, krig ja förlorad 3 ⇒ 1 av 16, världen som förut; baslinjen sparad för de åtta. Kvadraternas trafik och flyg är
fortfarande deras egna, inte världens lederna i utsnittet (M9.3). Jagad och sundet (Karibien) är orörda.

**7.4, Norska havet som område** *(byggt 2026-12-21; beslut 11:s steg (1) och (2) gjordes i 7.3)*: (3) Norska havet i
världen (`norska-varld`, 60 × 60 nm, i krig, inte i menyn eller på servern än): konvojer och styrkor mot Nordnorge,
jagare från Skottland och Norge, B-94 och två jaktubåtar i kalendern, och krisens telegram om Norge. Svansens hav
(`area.NORSKA_SVANSEN`) är mitten av det, fingeravtrycket oförändrat. Mätt med `varld.py` i Actions: ja och verktyg
förlorade 0 av 8 (`kalibrering/README.md`). Granskningen rättad samma dag: `PatrolDef.harbor`, `varld._clear_start` och
rutternas namn.

**7.5, områdenas fasta kort som statiska filer** *(byggt 2026-12-21, `sim/chartfile.py`, `web/kortfiler.py`,
`web/client/src/kortfil.ts`)*: land, djupkurvor, vrak och fyrar per område i `kort/<område>-<hash>.json` på Pages.
Klienten hämtar filen innan den går in i området och säger namnet; är det havets kort går bara numren över rummet, annars
allt som förut (`PROTOCOL` oförändrat). Första sändningen: Karibien 65 ⇒ 2,4 kB komprimerad, Clyde 213 ⇒ 2,4. Inte för
uppdragen i workern eller övningsduellen (botten ur fröet).

**7.6, hamnen** *(byggt 2026-12-21, `sim/scenario/hamnen.py`, `sim/stations/harbor_officer.py`, `sim/crisis_story.py`,
`web/client/src/{meny,hamn,sidor}.ts`, `tests/test_hamnen.py`)*: Kolafjorden är världens första område. En ny båt ligger
förtöjd i Poljarnyj, starpom erbjuder rundturen (vyerna i Tab-ordningen, en order per station) och håller genomgången, och
stabens första order är provturen (`TrialGoal`, per båt). Båtarna har de historiska namnen, och staben för vidare vad de
andra rapporterat. Startmenyn visar hamnen och världen; scenarierna och rummen står i utvecklingsläget (`?utveckling=1`).
Inledningen första gången, stjärnan borta, sidhuvudet dovt. Överfarten från hamnen är 7.7 (nedan). Rättat efter granskningen samma dag:
lämnade båtar vid kajen spärrar inte hamnen, hav sparade före 7.6 migreras (sparformat 3), och staben för vidare ett framräknat
läge och aldrig en ubåt som kan vara en av våra.

**7.7, överfarten** *(byggt 2026-12-21, `sim/overfart.py`, `sim/stations/passage.py`, `sim/scenario/inpassering.py`,
`server/overfarter.py`, klientens hytt och meny, `tests/test_overfart.py`, `test_overfarter.py`)*: vägen Barents – Norska
havet – Clyde – Karibien. Staben ger ordern (efter provturen, när patrulltiden är ute, eller på kaptenens `begär …`),
navigatören föreslår kursen till kanten och `överfart`, starpom frågar en gång om passet, och båten packas ur det ena
områdets process och in i det andras via lobbyns fil. En till två minuter i hytten. De nya områdena går att nå bara med
båten; att visa dem för alla i menyn är inte beslutat, och ingen väg går tillbaka till hamnen. Rättat efter granskningen samma
dag: hav sparade före 7.7 hör stabens order, en båt till sjöss ges aldrig bort, och ingen fastnar vid ett fullt område.

**7.9, startrutorna** *(byggt 2026-12-21, `sim/entry.py`, `tests/test_entry.py`)*: flera inträdesplatser per område, så att åtta
båtar börjar 15 nm isär i Karibien och Norska havet, 5,5 i Nord-3 och 4,5 i Clyde (vad vattnet rymmer), och platsen väljs när båten
går in, efter var de andra är då (`docs/system/scenarier.md`, Inträdet i världens områden).

**H2, haven öppnas direkt** *(byggt 2026-12-21, `server/{omrade,app,hamnen}.py`, `sim/stations/maneuver_trial.py`,
`web/client/src/{meny,minbat,sidor}.ts`, `tests/test_byt_hav.py`, `test_manoverprov.py`; ersätter hamnen som början i 7.6)*:
menyn visar de fyra haven, och en ny båt börjar i det hav spelaren väljer. En båt i världen åt gången: menyn frågar en gång om
den lämnas. Rundturen och ett manöverprov erbjuds av starpom ombord, en gång var. Hamnen och provturen är verkstad
(`K114_HAMNEN`, `?scenario=provtur`), ur serverns områden och överfartens väg.

**7.10, tolv kaptener och övergivna båtar** *(byggt 2026-12-22, `server/{omrade,app,overgivna}.py`, `web/client/src/{main,minbat}.ts`,
`kalibrering/omraden_last.py`, `tests/test_overgivna.py`)*: högst tolv kaptener inne på servern (förut åtta), åtta per område som
förut. Är ett hav fullt får den som vill in, också från en överfart, platsen vars kapten varit borta längst, minst ett dygn i
verklig tid; han får veta det i menyn. Lasten med tolv mätt på Macen (`docs/SERVER.md` § 6): 310–560 MB och
0,3–0,4 kärna, som högst ~870 MB efter en omstart, så `MemoryMax=1G` (kräver `installera.sh`; med mindre minne är taket åtta).
*Rättat efter granskningen samma dag:* beskedet när platsen tas medan ägaren är på väg in, och de som väntar vid kanten.

**7.8, epoken** *(byggt 2026-12-22, `sim/epok.py`, `campaign.WorldTheatre.new_phase` och `brief`, `goals.PeaceShot`,
`server/omrade.py`, `tests/test_epoken.py`)*: varje hav på servern börjar i fred den 20 oktober och följer kalendern
(karantänen den 22, kriget den 28), eller tippas av kaptenerna. Slutet är en vecka efter krigsutbrottet eller en
kärnladdning; sedan en ny epok i fred, senast 15 min efter slutet. Epoken är per hav: haven tippar inte varandra.
*Rättat efter granskningen samma dag:* kärnladdningen nära ett neutralt fartyg, skytten och kaptensnumren när området stängt
emellan, ordningen i ett krig som tippas, och jagaren som håller B-36 nere när kriget kommer.
**K1, havens startdatum** *(byggt 2026-12-22, `AreaDef.epoch_start`, `Epoch.begin` och `open`, `tests/test_epoken.py`)*: efter
kaptenens beslut börjar epoken den 20 oktober i Clyde (fred), den 24 i Barents, den 26 i Karibien och den 27 i Norska havet
(kris). Kriget den 28 och slutet en vecka senare är som förut. Pågående hav behåller sin dag; inga versioner höjda.
**L1, hur ofta ljuden hörs** *(byggt 2026-12-22, `web/client/src/ljud/larm.ts`, `transienter.ts`, `pingar.ts`, `test/larm.test.ts`)*:
bara klientens ljud. Några pingar i minuten när ingen är nära, det långa larmet bara vid fara, isen en till två gånger i
minuten; faran gallras aldrig bort. Mätt med `kalibrering/ljudspel.py` (`kalibrering/README.md`). *Rättat efter granskningen
samma dag:* jägaren hörs tätt så länge jakten pågår, och bara ljud som hörts räknas.
**L2, ljudens kvalitet** *(byggt 2026-12-22, `web/client/src/ljud/klang.ts`, `mixer.ts`, `web/ljud.py`, `test/ljudkvalitet.test.ts`)*:
mellanregister i de dova ljuden, varianter, händelser utanför slingorna, dovare och mer eko när något hörs svagt, propellrarnas
takt efter plottets fart. Mätt med `kalibrering/ljudmat.py`; ingen har lyssnat.
**Regeln mot sabotage** *(skriven i A3, 2026-12-21; byggd i 7.8)*: krisen tippar aldrig på ett enda skott
eller en enda sänkning. Det krävs en följd av händelser (t.ex. flera skarpa skott eller sänkningar under krisen, eller
en avslöjad båt nära Kuba och sedan ett skott) eller flera båtar (händelser från minst två spelare) innan krig kommer
tidigare för alla. Den som skjuter skarpt i fred mot stabens order kallas hem (som `own_boat_sunk`: patrullen slutar för
den båten, världen går vidare), och räknas som hemkallelse i A3:s väntan och spärr (`server/hemkallade.py`). Slutrapporten
och serverns händelselogg (A2, `kris` med båtarna och spelarnas hash) säger vem som tippade krisen.

**7.0** *(byggt 2026-12-20, `campaign.FriendlyBoat`, `goals.OwnBoatSunk`, `weapons._hit_boat`, `tests/test_spelarbatar.py`; granskningen rättad samma dag: `torp.own_class`, kärnladdningen i `weapons._boat_torpedoed`)*
Spelarnas båtar känner igen varandra: staben meddelar var de andra båtarna patrullerar (ur stabens bild) och när de
lämnat, sonar känner igen dem i sista klassningssteget (Projekt 627, vänlig), torpedrummet frågar en gång före ett skott
nära en meddelad båt, och starpoms lägesrapport säger hur många staben meddelat. Felrättningen: en egen torped i en
annan spelares båt är den båtens förlust (`lost`, "torpederad") och skyttens hemkallelse (`own_boat_sunk`). "Byter
område" väntar på fler områden (M7).

### M9, scenarierna i världen (6 steg, beslutat 2026-12-20, efter M7 och före engelskan)

Scenarierna blir stabens uppdrag i den levande världen, var och en i sitt område (Karibien: Kvadrat 7, Guantánamo,
konvojen, Jagade; Clyde: inspelningen; Barents: packisen; Norska havet: Duellen, Svansen). Världen läggs aldrig undan
och inget område spärras. Scenarierna parkeras (kaptenen 2026-12-20): de tas bort ur startmenyn i 7.6, som bara visar världen,
men står kvar i koden för kalibreringen, fingeravtrycket, testerna, terminalens verkstad och adressen `?scenario=…`. Övningen ersätts av en valfri rundtur
i båten vid kajen i Kolafjorden, före provturen: starpom leder genom vyerna och stationerna, och kaptenen provar en order per station (7.6).

- **Upplägget i världen:** scenariots styrkor (konvoj, jagare, Polarisbåten, is, jaktubåten) läggs ut runt båten med
  scenariernas byggare, i världens tid och väder; resten av världen går vidare. Ett uppdrag som kräver natt ges när
  tiden passar.
- **Fördelningen:** ensam i ett område kan kaptenen begära ett av områdets uppdrag (menyn eller radion); med fler
  kaptener ger staben uppdragen, ett i taget per båt och aldrig samma mål åt två. Den som kommer in gör det vid kanten,
  långt från det som pågår, med en order som passar läget (spaning, foto, bevakning, följ och rapportera), aldrig någon
  annans mål. Uppdrag för två (Duellen) bara när två kaptener är i området, båda på en gång.
- **Följderna** är världens: sänkt är sänkt, beredskapen stiger för alla, epoken kan tippa. Ingen återställning.
- **Takten (kaptenen 2026-12-20): ingen ska gå i timmar utan att något händer.** Staben lägger uppdragen inom räckhåll
  (styrkorna högst ~1 timmes gång bort i patrullfart), en båt utan kontakt och utan uppdrag i 30 speltidsminuter får
  en ny order eller trafik som kommer mot den, och överfarter och transporter kortas i väggtid. Mätt med världens
  riktmärke: tiden mellan händelser (kontakt, order, förslag, larm) i väggtid i tid 10, median högst ~5 min och
  95:e percentilen högst ~15 min, för båtar med och utan uppdrag.

| Steg | Innehåll | Tid |
|---|---|---|
| 9.1 | Scenariots upplägg i världen runt en båt, med tester (fingeravtrycket för scenarierna orört). **Byggt 2026-12-22** (`sim/scenario/varldsupplagg.py`) | 3–4 h |
| 9.2 | Begäran när man är ensam, stabens fördelning, ordern för den som kommer in, takten och dess mätning. **Byggt 2026-12-23** (`sim/uppdrag.py`, `varld.py takt`) | 3–4 h |
| 9.3 | Karibiens uppdrag: Kvadrat 7, Guantánamo, konvojen, Jagade, fraktfartygen mot Kuba. **Byggt 2026-12-23** (`sim/uppdrag.py`, `sim/stations/freighter.py`) | 3–5 h |
| 9.4 | Clydes uppdrag: inspelningen, fixen vid fyrarna. **Byggt 2026-12-23** (`sim/uppdrag.py`, `sim/stations/navigation/staff_tasks.py`) | 2–3 h |
| 9.5 | Barents uppdrag: packisen (provturen är verkstad). **Byggt 2026-12-23** (`sim/isuppdrag.py`, `sim/stations/navigation/ice_task.py`) | 2–3 h |
| 9.6 | Norska havets uppdrag: Duellen (två kaptener), Svansen. **Byggt 2026-12-23** (`sim/norska.py`) | 2–4 h |

### M7b, engelskan (6 steg, beslutat 2026-12-19) *(byggt, påslaget för alla 2026-12-24)*

Engelska som standard när webbläsaren inte är svensk, norsk eller dansk; ryskan i spelet står kvar. Steg E1–E6 i
`docs/ENGELSKA.md`: språket i renderingen och klientens val, orderna, fraserna, scenarierna och telegrammen, menyn och
handboken, README.

## 4. Hur arbetet går till

- **Commit efter varje steg** och `tests/valj.py` före varje commit. `valj.py` får två nya regler:
  `web/client/` kör vitest, och `sim/` gör om fixturerna och kör vitest.
- **Fingeravtrycket** ska vara oförändrat genom M0, M1 och M2. M3 är första stället där spelet medvetet ändras,
  och bara i det nya området.
- **Parallellt:** M2 (`sim/`) och M1 (`web/client/`, `deploy/`) rör olika filer och kan gå i var sin session.
  M4 och M3 likaså. Inget annat går parallellt.
- **Dokumentation:** `docs/ANDRINGAR.md` för varje steg. Utredningarna (`GRAFIK_VAG_D.md`, `VARLDEN.md`,
  `SERVER.md`) får "byggt" vid sina steg, som `SERVER.md` har nu.
- **Mätt vid varje milstolpe:** datamängd per spelare och sekund, serverns processortid per båt, klientens
  storlek och starttid, och bilder per sekund i webbläsaren på en dator.

## 5. Riskerna och vad som håller dem nere

| risk | motmedel |
|---|---|
| Klienten visar mer än besättningen vet | klienten läser bara `GameView`; testet för vyregistret; utsikten visar osäkerheten |
| Att spara världen spricker vid varje ändring | uttalad form per klass med version, testet "samma rapporter framåt", epoken som nödutgång |
| Två gränssnitt för länge | M1 först, och sedan M4 och M6 innan något annat i klienten |
| Världen är inte roligare än scenarierna | kontrollpunkt B före servern och vyerna |
| Servern räcker inte | taket 10×, en process per område, mätningen vid varje milstolpe |
| Spelarens bild provas inte | fixturer ur Python, vitest per vy, Playwright i CI |

## Det jag behöver från dig för att börja

1. **Ja till planen**, eller ändringar i besluten i § 2.
2. **Startpunkten:** M0, steg 0.1, sonaren som tillägg. M2 kan startas samtidigt i en egen session om du vill.
