# K-114 – arbetsregler för Claude

Textbaserad ubåtssimulator i realtid: sovjetisk atomubåt (Projekt 627A-liknande),
oktober 1962. Python 3.12, numpy, uv; spelarnas klient i TypeScript (`web/client/`, i webbläsaren), Textual som
verkstad i terminalen (`ui/`). Användaren kör macOS (Apple Silicon).
Översikt, order och system finns i README.sv.md (svenska) – läs den först. README.md är den engelska
skylten (kortare, för GitHub); håll båda i takt när något för spelaren ändras.

## Språk
- Svara användaren på svenska.
- Allt spelaren ser finns på svenska och engelska: fraser, order, rapporter, menyn och klientens texter. Svenskan skrivs i
  spelet som förut; engelskan i egna filer (`sim/en/`, `docs/ENGELSKA.md`): en ny fras ⇒ `sim/en/fras_*.py`, en ny order ⇒
  `sim/en/order.py` och `ord_order.py`, annan text ⇒ `sim/en/ord_*.py` (sedan `web/exportera.py`), med orden ur
  `docs/ENGELSKA_ORDLISTA.md`. `tests/test_engelska.py` faller på det som saknas. Engelskan är påslagen för alla
  (`ENGELSKAN_FOR_ALLA` i `web/client/src/sprak.ts`): standard utom i svenska, norska och danska webbläsare, och spelaren kan välja. `tests/test_engelsk_patrull.py` spelar en patrull på engelska och faller på svenska ord. Verkstaden (`ui/`) är bara svensk.
- Spelet räknar och minns på svenska; engelskan görs vid gränsen mot spelaren (`net.Seat`, klientens `T()`), så inget i
  `sim/` får bero på språket. Kod, identifierare och kommentarer får vara svenska eller engelska, men följ omgivande fil.
- Decimaltal i spelet med komma (`fmt.nm`, `fmt.kn`), kurser tresiffriga (`fmt_course`).
- Spelarens dokumentation (README.md på engelska, README.sv.md, Spela) leder bara till klienten på GitHub Pages (sedan bytet M8, `docs/BYTET.md`).
  Att ladda ner och köra med `uv` står under "Utveckling" och är ingen reserv för spelare: Textual-versionen är
  verkstaden och saknar världen. Håll det så när README ändras.

## Kommandon
```bash
uv run main.py [--seed N] [--scenario kuba] [--tyst]   # verkstaden: Textual i terminalen (utan --scenario: huvudmenyn)
uv run python -m server [--tcp]; uv run main.py --anslut   # lobbyn (websocket, /k114; världens områden en process var, server/omrade.py) eller ett rum över TCP (sim/net.py)
uv run python web/bygg.py                               # spelet: klienten, ljudet och ensamspelets paket till web/dist, se web/README.md
python3 -m http.server -d web/dist 8000                 # prova startsidan på localhost (servern: python -m server --alla-origin)
cd web/client && npm run check && npm run e2e           # klienten: typer och vitest, Playwright (CI kör dem, tests/ci.py)
uv run python web/spela_in_radio.py                     # Radio Moskva med Milena till ui/radio (efter ändrade BULLETINS)
uv run python kalibrering/matning_ci.py haven [läge=snabbt]   # provköraren: botar i världens hav, larm mot sanningen (skytt.py haven)
uv run python kalibrering/matning_ci.py [riktmärke] [timmar] [botar] [frön]  # varld.py i GitHub Actions, ett frö per jobb
python3 docs/andringar/bygg.py                          # ändringsloggen ur småfilerna, efter en hopslagning (inte på en gren)
uv run python tests/valj.py   # före varje commit: testerna ändringen behöver, valda ur git diff (--visa, --mot REF)
uv run python tests/ci.py [fallna=<körning>|alla=1]   # testerna i Actions: det som ändrats, det som föll, eller utläggningens slutprov
uv run python tests/ko.py [gren …]   # gemensam testkö: flera grenar i en svit, den skyldiga utpekad (visa: kön och svaren)
uv run pytest -q              # snabba tester, parallellt (äldre uppgift ~18 s på 4 kärnor; ~10 min i en molnsession 2026-12-24)
uv run pytest -q --slow       # alla, även hela spel och statistik; större steg, helst i Actions (tests/ci.py)
```

## Designprinciper (får inte brytas)
1. **Spelaren räknar aldrig själv.** Besättningen räknar och rapporterar.
2. **Varje bedömning har kvalitet** (`Quality`: dålig, osäker, god, säker) som
   härleds ur datan, t.ex. TMA-kovarians. Slumpa aldrig fram kvalitet.
3. **Sanning och kunskap hålls isär.** Bara sensorer (`sim/sonar.py`, och
   periskop/radar/aktiv sonar i stationerna) läser `World`. `Knowledge` byggs
   enbart från händelser på bussen och har ingen referens till världen.
   Stationerna når världen bara genom `Station` (`sim/stations/base.py`): `own` och
   `masts_free` (egna instrument), `area_nm`/`patrol_end` (ordern) och `world`, som bara
   finns i stationer med `REACHES_WORLD = True` (sensorer och vapen, med skälet bredvid).
   `tests/test_import_boundaries.py` vaktar det.
   Rapporter får aldrig avslöja sanningens id:n (`DD1`, `T1` …).
4. **`sim/` importerar aldrig Textual.** Gränssnittet bor i `ui/`.
5. **Besättningen föreslår åtgärder** via `Station.suggest(..., order="…")`; kaptenen svarar `ja`/`nej` (`j`/`n`).
   **Vapenavfyring föreslås aldrig som ja-order** (`Order.WEAPON`, också inte som "Menade ni …?"). Frågar en station om kaptenens egen
   order (`Game.asked()`) verkställer `ja` den; kärnladdningen kräver upprepad order.
   **Råden har en ordning** (`sim/advice.py`): varje förslag anger sin nivå (`level=Level.SAVE`, `ESCAPE`, `MISSION`, `LEARN`, `ROUTINE`;
   `ORDER` för följdråd på kaptenens egen order; testet kräver det). Lägre väntar medan en fara pågår (`Station.concerns`), och ett följt råd
   vänds inte inom 10 min utan skäl, som rapporten då säger (`data["change"]`). Ett råd som väntar förbrukar ingen cooldown: `suggest` ger
   False, så sätt egna spärrar först när den gett True. Masterna väntar när fienden nyss kunde se dem (`Station.mast_risks`; `needed=True`
   om rådet är nödvändigt). Under jakt ger vakthavande ett samlat råd (`stations/evasion.py`), inte sonar och maskin var för sig.
   Gå-ned-förslag tar djupet ur `Station.dive_depth()`. Vad som släpps, väntar, dras tillbaka och får veto: läs *Rådens ordning* och
   *Förslagens regler* i `docs/system/besattning.md` innan du ändrar ett förslag.
6. Fast tidssteg 1 s. All slump via seedade `random.Random` – inga globala `random.*`. Stationerna
   drar ur sin egen ström `game.rng_for("namn")` (aldrig `game.rng`), så att en ny dragning i en
   station inte flyttar de andra (`tests/test_rng.py`).

## Karta: var systemen bor
**Läs filen för det system du ändrar innan du ändrar det, och uppdatera den där.** Här står bara var det bor och det som lätt bryts.

| Fil | Innehåll |
|---|---|
| `docs/system/arkitektur.md` | sanningslagret, stationerna och krokarna, paketen (navigatören, torpedrummet, radion), rapporterna, uppdragsmålen, scenarierna och korta varianter, båtarna och havet, snittet mot gränssnittet och nätet, sparandet, webbversionen |
| `docs/system/varlden.md` | var världens delar bor och deras regler: krigsskådeplatsen, havsområdena, epoken, slutet, lobbyn, platserna, inträdet, uppdragen, medbåtarna, signalerna, överfarten, passen |
| `docs/system/scenarier.md` | hur de fungerar i spel: trafik, konvoj, anfall, övningen, jagarna, flyg, helikoptern, B-36, fiendens torpeder, Clyde, krigs- och världspatrullen, uppdragen, botkaptenen, Svansen (döda sektorn) |
| `docs/system/hav.md` | regn, dimma, vrak, fiske, land, ljuset, molnen, fyrarna, Firth of Clyde, is, botten, strömmen, sjögången, vädret |
| `docs/system/utkik.md` | bryggan, signallampan, periskopet, periskopbilden |
| `docs/system/besattning.md` | radion, staben, kärnvapenrådet, starpom, hytten, avdelningarna, trim, lutning, back, skadekontrollen, råden och förslagen, stridslarm, jakten, fråga en gång |
| `docs/system/vyer.md` | vyerna, vyregistret, tangenterna, loggboken, sjökortet, världskartan, mobilvyn |
| `docs/system/granssnitt.md` | huvudmenyn, ljudet, talet, ryskan |
| `docs/SERVER.md`, `web/README.md` | servern (rum, områden, spelarnas text, omplaceringen, utläggningen); klientens och webbens filer |

### Kärnan
- **Sanning:** `world.py` (tick-ordningen står där), `ownship.py`, `damage.py`, `enemy.py`, `weapons.py`, `environment.py`, `acoustics.py`,
  `goals.py` m.fl. Transienter/emissioner som skapas under ett tick hörs nästa tick. **Kunskap:** `knowledge.py`, `tma.py`, `dispatch.py`,
  `headquarters.py`. Händelsebussen (`events.py`) är synkron, och `Knowledge` registreras före stationerna.
- **Importgränser** vaktas av `tests/test_import_boundaries.py`: kunskapsmodulerna når aldrig sanningen (importer under `TYPE_CHECKING`
  räknas inte), `sim/` importerar aldrig Textual, och `ui/` når spelet bara genom `sim/protocol.py` (`tests/test_protocol.py`).
- **Nytt läggs där det hör hemma, och `Game` och `World` ändras inte:** nytt system = ny station i `DEFAULT_STATIONS` (`sim/stations/`; kroken i
  `Station`), nytt mål = ny klass i `goals.py`, ny uppgiftstyp = ny gren i `theatre.py`, nytt upplägg = ny `Setup` i `SETUPS`, nytt scenario = ny
  modul i `sim/scenario/` (`register(ScenarioDef(...))`). `Game` känner inga enskilda scenarier eller stationer. Växer en station: dela den i ett paket.
- **Rapporter** bär `type` + `data`, aldrig färdig text; fraserna registreras i stationens egen modul (`phrases.register`). Ny fras ⇒ också
  engelsk fras (testet kräver det för alla) och rysk (för alla utom `phrases.NO_SPEECH`); är den rutin ⇒ typen i `ROUTINE_TYPES`. På ryska aldrig siffror eller
  bedömningar i texten (`ru("Jest")`), och betydelsen framgår av svensk text bredvid.
- **Båten** tas som argument (`boat=`), aldrig genom `world.own` i `sim/` (`tests/test_boats.py`).
- **Att spara** (`sim/state.py`): JSON med versionsnummer, inte `pickle`; cachar i `SAVE_SKIP`. Nytt fält med standardvärde i en dataklass går av sig
  självt; nytt fält i en annan klass, eller ett omdöpt fält eller en omdöpt klass, kräver en migrering (`MIGRATIONS`).
- **Behöver gränssnittet något nytt:** `GameView`, `NAMES` och `GameHost` (och `remote.VIEWS` om det är en vy).

### Världen (haven på servern)
- Skådeplatsen `sim/campaign.py`, områdena `sim/area.py`, epoken `sim/epok.py`, uppdragen `sim/uppdrag.py`; lobbyn `server/varldslaget.py`, haven
  `server/omrade.py`. `World.epoch` är None i scenarierna: allt nytt i epoken villkoras med det.
- **Allt nytt som svarar på en rapport frågar `sim/foljder.py`** (högst en följd per rapport), och svaret bygger bara på det som sänts.
- **Räkna spelarnas båtar med `players(world)`**, aldrig `world.boats` (medbåtarna, `sim/medbatar.py`); en kaptens plats väljs bara ur
  `Area.captains_seats`, och en spelares båt letas i `omrade.all_areas()` (passen är med där, inte i `world_areas()`).
- **`sim.state.EPOCH` höjs bara på kaptenens ja:** då börjar alla hav om. Gör en migrering (`MIGRATIONS`) i stället.
- **`omrade.BOATS` (8) höjs aldrig utan migrering:** då börjar världen om. Nytt som ska följa med båten till ett annat hav: `pack` och `fit`
  (`scenario/inpassering.py`), och över en ombyggnad `condition` och `fit`.
- **Avslöja aldrig:** världskartan har bara namn, hav och väg (aldrig läge, ägare, omplacering eller fienden); stabens nyheter om kamraterna bara det staben kan
  veta, och bara båtnamnen; slutrapportens facit aldrig id:n, bäringar eller var någon annan är nu; mellan spelare bara färdiga ord (`sim/signaler.py`), aldrig
  fri text. Den utpekade i en omplacering får aldrig veta om omröstningen.
- **Spelarnas text:** inget nytt som en kapten skriver sparas utan att det står i `docs/SERVER.md` § 3.
- Aldrig samma mål åt två båtar, utom i gemensamma uppdrag (`sim/samarbete.py`). Nytt slag av uppdrag väljer sida i `sim/vilan.py` (`PAUSED`). Nytt vapen, ny
  sensor eller nytt utfall antecknas i `sim/facit.py`. Nytt skäl att stänga ett hav: `Server._shut` och klientens `stangdaHav`, bara där.
- Uppläggen (`scenario/varldsupplagg.py`) använder scenariernas byggare: ändra dem inte utan fingeravtrycket. Ändras ett områdes kust: kör om `web/omgivning.py`.
- Hamnen (`kola`) och provturen är verkstad: `K114_HAMNEN=1` bara på en lokal server, aldrig på den riktiga. Ingen övning och inget ensamspel i menyn.

### Klienten och verkstaden
- **Klienten** (`web/client/src/`) är spelet: vyerna `vyer/`, telefonen `mobil/`, menyn `meny.ts`, talet `tal.ts`. Kontraktet görs av `web/typer.py`, `fixturer.py` och
  `exportera.py`. En ändring i `Spelskarm` eller en vy gäller också telefonen: kör `e2e/mobil.spec.ts`, och ge en ny vy sin mobila form (`VYFLIK`).
  Datorns utseende ändras aldrig av mobilvyn. Lägg inget som rör sig i sjökortets fasta lager (`fastlager.ts`), och rita inte kortet ur den sanna botten.
- **Talet:** besättningen talar svenska (engelska till engelsk text) i klienten; bara Radio Moskva hörs på ryska.
- **Rummen ombord** (`sim/rooms.py`): text och ljud, aldrig bäringar eller sanningen om andra fartyg; instrumenten finns bara i centralen. Starpom har alltid
  befälet när kaptenen är i hytten.
- **Verkstaden** (`ui/`) är fryst: inga nya vyfunktioner där, men den ska gå att köra och dess tester står kvar. Den känner aldrig `web/`. `say` anropas bara i
  `ui/voices.py` (`tests/test_voices.py`).
- **Tangenter:** `Tab`, `Esc`, `PageUp`/`PageDown`, `ctrl+t`/`ctrl+l`. Undvik F-tangenter (medietangenter på Mac) och ctrl-tangenter som orderraden använder;
  bokstäver är aldrig vytangenter.

## Avslagna förslag (föreslå inte igen)
Tal på Linux (piper/espeak-ng), animering på sjökortet, bilder i
terminalen (Kitty/sixel), besättningsfigurer i centralen, reaktorpanel i centralen,
däckskanon, fler vyer utöver översikten (t.ex. plottbord, eldledning, besättningslista, hydrologi: det nya ska synas i
de vyer som finns), vakter och trötthet som system, besättningen som människor (personligheter,
moral; starpom räcker), scenarierna Haveri (K-19), Räddningen, Spaningen och Avhopp, slumpade
kriser, svårighet via besättningens kunskap, ljuskulor, undervattenstelefon i fler scenarier,
kojen, sömnen, mässen och kortspelet i hytten, bilder och figurer i avdelningarna, primärkrets och strålningsdos, nödutrymning, tjänsteblad (spelade uppdrag sparade mellan körningar), luften som system (syre, regenereringspatroner), huvudbarlast och hydraulik som system, tröghets- och
radionavigering i Arktis. Riktlinje: realismen ligger hos besättningen (rapporter, förslag, fel som
märks), högst en ny order per system, inga nya vyer (undantagen: översikten, 2026-11-24, som samlar
de andra, se `docs/IDEER.md`, och världskartan i webbklienten, kaptenens ja 2026-12-22; `ui/` får den inte).

## Dokumentationen
Idéer som inte är beställda: `docs/IDEER.md`. Konkreta öppna uppgifter (köra om, prova för hand,
utreda, beslut som väntar): `docs/TODO.md`. Stryk det som blir gjort där. Det som gjorts står i
`docs/ANDRINGAR.md` (nyast först: vad det betyder i spel, var det bor, vad kalibreringen visade);
varje färdigt steg är en egen fil, `docs/andringar/ÅÅÅÅ-MM-DD-namn.md` med rubriken `## ÅÅÅÅ-MM-DD – …`. En gren rör
aldrig `ANDRINGAR.md`; den som slår ihop bygger in filerna med `python3 docs/andringar/bygg.py` (`tests/test_andringar.py`
vaktar, en pull request mot main ska ha dem inbyggda). De äldre posterna står kvar i filen och rörs inte.

## Kalibrering
Värdena, varför de är som de är och vad mätningarna visade står i `kalibrering/README.md` (Kalibreringen; botarnas utfall under
Siffrorna). **Ändra dem medvetet, kör sedan provspel, och uppdatera där.** Läs avsnittet innan du rör ljudnivåer, TMA, råd, torpeder,
skador, trim eller jakten. `uv run python kalibrering/kontroll.py` jämför passiva boten och ja-boten med `kalibrering/baslinje.json`
(`--spara` efter en medveten ändring); `kalibrering/fingeravtryck.py` visar att en omstrukturering inte ändrar spelet (samma frö ⇒ samma
rapporter). Tester av torpedernas geometri och rapporter stänger av slumpfelen med fixturen `perfect_torpedoes`. Ny kort variant av ett scenario:
provkör 8 frön med tre botar mot riktmärkena (`docs/system/arkitektur.md`, Korta varianter).

## Arbetssätt
- Bygg i steg och **committa efter varje steg** (användaren vill det). Vid större
  nya delar: föreslå struktur och invänta ok.
- Nytt system ⇒ tester i `tests/`. Statistiska påståenden (TMA, sonar) testas över
  flera seeds, inte ett enda lyckat frö.
- Ett test som tar mer än ~1 s (hela spel, flera frön, uppvärmning, gränssnitt) märks `@pytest.mark.slow` och körs bara med `--slow`;
  dela tester över ~2 min per frö om kraven går att dela. Testerna går parallellt (`-n0` för seriellt).
- **Före varje commit:** `uv run python tests/valj.py` (väljer testerna ur git diff, med fingeravtrycket när `sim/` ändrats) och
  `uv run python tests/ci.py` gröna; bara dokumentation kör inget. **Testerna i Actions så mycket som möjligt** (beslutat 2026-12-19): de långsamma och klientens går där;
  lokalt bara fingeravtrycket, de snabba och `kontroll.py`. `fallna=<körning>` är ingen hel svit. `--slow` före större steg.
- **Allt körs alltid** vid push till main, på pull requests, på natten och i slutprovet (`alla=1`). Regeln bor i `urval.far_valja`: ändra den aldrig
  utan `tests/test_urval.py`. Utläggningen går först i kön (20 jobb samtidigt på kontot, en hel svit är 14); flera grenar: `tests/ko.py`.
- **En push till main lägger ut spelet** (klienten och servern, `pages.yml`) när testerna gått igenom: bara på kaptenens ord (`docs/KO.md`). `test/*` och `matning/*` får pushas för
  skripten; aldrig main därifrån. Repot är offentligt, så allt som pushas syns: aldrig hemligheter.
  **`ci.py` och `matning_ci.py` pushar arbetsträdet som det är, också det ocommittade.** Filtret mot hemligheter gäller bara ospårade filer: ha aldrig
  nycklar, lösenord eller uppgifter om spelare i en spårad fil. Aldrig `git push --force` för hand; skripten gör det bara på sina egna `test/*`-grenar.
  `setup-uv` med exakt version, övriga actions på huvudversion.
- **Mätningar** går i Actions (`kalibrering/matning_ci.py`). Linux och Mac skiljer sig i sista decimalen: jämför bara mätningar gjorda på samma ställe.
- **Efter en ändring av råden, uppdragen eller haven:** provköraren (`matning_ci.py haven`). Rättat fynd: stryk raden i `skytt.KNOWN`.
- **Buggjakt:** `kontroll.py` (vad flyttade, vilka frön), `skillnad.py scenario frö --mot <commit>` (första rapporten som skiljer), `skytt.py ja|skjut|lyssna alla` och
  `sok.py`. Nytt fel hittat för hand ⇒ nytt larm i `orakel.py`.
- **Klientens utseende ändrat:** `uv run python tests/ci.py bilder=1`: bilderna jämförs bara i Actions. Efter en medveten ändring: se igenom
  bilderna i `web/client/bilder-ci/nya/`, lägg dem i `web/client/bilder/referens/linux/` och ta med dem i commiten.
- Verifiera spelkänslan med en huvudlös genomspelning: skapa `Game`, prenumerera
  på `ReportDelivered`, skriv ut rapporter, kör `g.tick()` i en loop (gärna med
  en bot som svarar `ja` på förslag). Tillfälliga skript i scratchpad; botar som ger siffrorna ligger i
  `kalibrering/` (siffrorna i dess README) och uppdateras där.
- Gränssnittet kan provköras med `App.run_test()` och `save_screenshot()`.
- Sanningsloggen (`logs/truth-*.log`) visar exakta positioner, fiendens tillstånd
  och datum – använd den för felsökning.
- Hur testerna väljs, vad Actions gör och vad skripten lovar i detalj: `docs/ARBETSSATT.md`.

## Fallgropar
- `Game.chart()`, `profile()`, `sonar()` och `systems()` byggs en gång per läge (tick, order,
  tidsskala, händelse på bussen) och är bara till läsning. Ändrar ett test en stations tillstånd
  direkt: `g.invalidate_views()` före nästa vy.
- Döp aldrig en metod i en Textual-widget till `_render` (krockar med Textual).
- Inga lambdor, lokala funktioner eller `itertools`-iteratorer i det som sparas (fält, bussens prenumerationer):
  de går inte att spara (`StateError` säger vilket fält). Gör en metod eller en liten klass (`clyde.DepthBand`).
- En vy som har egen `on_mount` ska inte anropa `super().on_mount()`: Textual kör redan
  `ViewScreen.on_mount` (går genom MRO), och då startar timers två gånger.
- `ReportLog` tar aldrig fokus och kommandopaletten är av (`ENABLE_COMMAND_PALETTE`): orderraden ska
  alltid ha fokus. Ny widget som kan ta fokus i en vy: `can_focus = False`.
- Ett tyst uppdrag (navigatörens egen pejling) avbryts tyst: `NavTask.abort` ger en tom typ.
- Timer-callbacks i `ui/app.py` kan köras under nedstängning – skydda mot `NoMatches`.
- Förslag spärras per nyckel med `cooldown`; glöm inte det, annars spammar
  besättningen. Obesvarade förslag glesas ut av sig själva, larm bara med `alarm_backoff=True` (fördubblas från
  sin cooldown, högst 10 min, `ALARM_BACKOFF_MAX_S`; vakthavandes "djup 60").
- TMA antar rak kurs; om målet manövrerar ska plottlaget säga det och börja om
  (`ContactTrack.tma_from_t`), inte rapportera en orimlig lösning.
