# Arkitekturen: lagren, stationerna, nätet och sparandet

Flyttat ur CLAUDE.md (2026-12-24). Kartan och de korta reglerna står kvar där; här står hur koden är delad och var nytt läggs.
Uppdatera här när det ändras.

## Helheten
Servern räknar allt; klienten visar det den får och skickar order som text. Samma `sim/` går på servern, i verkstaden, i
testerna och (i utvecklingsläget) i webbläsaren.

### Delarna
| Del | Vad den är |
|---|---|
| `sim/` | spelet: sanningen (`world.py` och det den äger), kunskapen (`knowledge.py`), stationerna (`stations/`), scenarierna (`scenario/`), botkaptenen (`botkapten/`), engelskan (`en/`), och rummet och nätet (`net.py`, `remote.py`, `wire.py`) |
| `server/` | lobbyn (`app.py`), ett hav i en egen process (`omrade.py`), världens läge (`varldslaget.py`), sparfilerna (`sparande.py`), sändningarna (`utskick.py`), gränserna, spärrarna och statistiken |
| `web/client/` | spelarnas klient i TypeScript: `spel.ts` (det servern sänt), `wire.ts` och `tabeller.ts` (avkodningen), `skarm.ts` (`Spelskarm`), `vyer/`, `mobil/`, `ljud/`, `meny.ts` |
| `web/` | byggskripten i Python: kontraktet mot klienten, korten, ljudet, ensamspelets paket (`web/README.md`) |
| `ui/`, `main.py` | verkstaden: Textual i terminalen, fryst |
| `tests/` | pytest, och skripten som väljer och kör testerna (`valj.py`, `ci.py`, `ko.py`; `docs/ARBETSSATT.md`) |
| `kalibrering/` | botarna, mätningarna, fingeravtrycket, provköraren och sparprovet |
| `deploy/`, `.github/workflows/` | servern som tjänst och utläggningen (`docs/SERVER.md` § 5); testerna, mätningarna och Pages |

### Från sanningen till skärmen
1. **Sanningen:** `World` flyttar allt och räknar ljud och träffar.
2. **Sensorerna:** stationer med `REACHES_WORLD` (sonar, periskop, brygga, radar …) läser `World` och publicerar händelser på båtens
   buss (`events.EventBus`).
3. **Kunskapen:** `Knowledge` byggs bara ur händelserna. Navigatören, plottet, starpom och de andra stationerna arbetar med den.
4. **Rapporterna:** en station säger något (`say`, `suggest`) ⇒ `Report` med `type` och `data` i `ReportQueue` ⇒ texten av
   `phrases.render` vid leverans ⇒ `ReportDelivered`.
5. **Vyerna:** `Game.chart()`, `profile()`, `sonar()`, `systems()`, `overview()` och `rooms()` byggs ur kunskapen och stationernas krokar, en gång per läge.
6. **Nätet:** `GameHost` samlar händelserna och vyerna, `Seat.push` översätter för den som valt engelska (`sim/en/`, `Tolk`), packar om vyerna till
   tillägg och gör JSON (`wire.py`). Havets process ⇒ lobbyn ⇒ websocket.
7. **Klienten:** `Spel` tar emot, `Spelskarm` och vyerna ritar.

Tillbaka går bara text: `{"op": "command", "a": ["kurs 090"]}` ⇒ lobbyn ⇒ havet ⇒ `Seat.handle` ⇒ `Game.command` ⇒
`CommandRegistry.parse` ⇒ stationernas `resolve` och `intercept` ⇒ `OrderIssued` på bussen ⇒ `Station.on_order`.

### Ett tick
Klockan (`net.Clock`) går 20 gånger i sekunden och räknar verklig tid till spelsekunder (`Room.advance`, takten i `Room.scale`).
En spelsekund:
1. Varje båt i havet ber om den (`Game.tick` ⇒ `Sea.request`); när alla bett går `Sea.step`.
2. `World.tick`: ljuden från förra sekunden blir hörbara, vädret, alla fartyg och strömmen, isen, botten och kollisioner, båtarnas system,
   vapnen, `spawners` (trafiken, krigsskådeplatsen), fiendens AI, lotsen, och sist utfallet.
3. `Game._after_world` för varje båt: `update` i alla stationer i ordningen i `DEFAULT_STATIONS`, råden som väntat, rapporterna som är
   mogna levereras, och `Tick` på bussen.
4. `Room.step_bots`: botkaptenerna i medbåtarna.

All slump är seedad: stationerna och vädret drar ur egna strömmar (`game.rng_for`), så att samma frö ger samma spel (`tests/test_rng.py`).

### Processerna på servern
- **Lobbyn** (`python -m server`, `server/app.py`) håller spelarnas websocket, gränserna och spärrarna, och räknar inget av världens hav. Den äger det som är gemensamt
  för haven: världens läge och båtarna på väg mellan haven. Bara rummen med kod (`lobby.py`, utvecklingsläget) räknas i lobbyns egen process.
- **Ett hav, en process** (`python -m server.omrade`, `Area`), startad av lobbyn när någon går in (`Areas`, `AreaProcess`): fyra hav och två pass.
  Lobbyn skickar JSON-rader på stdin och får ramar på stdout (en bokstav säger slaget, listan i `omrade.py`). Havet sparar sig självt under spelet, när en
  kapten går och när det stängs. Ett hav som faller tar inte de andra med sig, och ett som hänger sig stängs av lobbyn (`HUNG_S`).
- Resten står i `docs/SERVER.md`; hur haven hänger ihop i `varlden.md`.

### Var nytt läggs
| Nytt | Var |
|---|---|
| system ombord | en station i `sim/stations/`, först i `DEFAULT_STATIONS`, och en migrering som ger den åt sparade spel (`state._add_station`, som `_v7_to_v8`) |
| rapport | `say`/`suggest` i stationen, frasen i dess modul, engelskan i `sim/en/fras_*.py`, ryskan om den talas |
| order | `COMMANDS` i stationen, engelskan i `sim/en/order.py` och `ord_order.py` |
| något som rör sig eller kommer in i havet | sanningen: en modul i `sim/`, stegad av `World` eller som `spawner` |
| uppdrag i världen | `sim/uppdrag.py` eller en egen del som `TaskingMixin` ärver (`varlden.md`); mål i `goals.py` |
| scenario, upplägg | `sim/scenario/` (`register`), `varldsupplagg.py` (`SETUPS`) |
| något i en vy | stationens krok (`chart_items` …); ny vy: `GameView`, `NAMES`, `GameHost`, `remote.VIEWS`, sedan `web/typer.py` och klientens `vyer/` |
| något servern minns | `docs/SERVER.md` § 3 först |

## Spelet
- **Sanningslager:** `world.py` (tick-ordning dokumenterad där), `ownship.py`, `damage.py` (skadorna, läckorna, vattnet
  i avdelningarna, belastningen; `OwnSystems.dmg`), `collision.py` (kollision med fartyg; jagaren rammar),
  `fishing.py` (trålarna), `helo.py` (helikoptern), `foxtrot.py` (B-36), `weather.py` (sjögången, regn och dimma), `ice.py`,
  `enemy.py`, `weapons.py`, `environment.py`, `acoustics.py`, `entities.py`, `pilotage.py`
  (lotsen: andra fartyg girar undan land, efter AI:erna), `sonar.py`, `trim.py`, `seabed.py`, trafiken och flyget (`traffic.py`, `convoy.py`,
  `air.py`, `subpatrol.py`, `harbor.py`, `buoys.py`), och världens (`theatre.py`, `campaign.py`, `epok.py`, `varlden.md`).
  Transienter/emissioner som skapas under ett tick blir hörbara nästa tick.
- **Kunskapslager:** `knowledge.py`, `tma.py`, `dispatch.py`, `headquarters.py`, råden (`advice.py`) och vyerna (`chart.py`, `profile.py`,
  `sonar_view.py`, `systems.py`, `overview.py`, `rooms.py`, `periscope.py`). Hela listan: `KNOWLEDGE` i `tests/test_import_boundaries.py`.
- **Stationer** (`sim/stations/`): en per system, ärver `Station`. Har `COMMANDS`
  (`CommandSpec`), `on_order`, `update`, `say`, `suggest`. Nya system = ny station
  i `DEFAULT_STATIONS`; `Game` ska inte behöva ändras. Krokar `Game` frågar alla stationer:
  `resolve` (gör om en relativ order till en vanlig: navigatörens `babord 30` blir kursen), `intercept` (order medan kaptenen går; `confirm_once` frågar en gång om en order som bryter mot
  uppdraget, aldrig om ett förslag kaptenen sagt ja till eller under uppvärmningen), `on_suggestion` (starpom beslutar), `vetoes` (förslag som
  inte får ges), `order_in_force` (gäller en bestående order fortfarande, innan ett förslag om samma order släpps), `keeps_time_scale` (ett larm som inte ska sänka tidskomprimeringen), `status_fields`
  (stationens fält i `StatusSnapshot`; `Game.status()` hämtar bara egen ubåt själv och känner ingen enskild station),
  `overview_items` (översiktens kontaktrader och lägesrader, `sim/overview.py`, `Game.overview()`), `room_items(at)`
  (det som märks av stationen i rummet där kaptenen är, `sim/rooms.py`, `Game.rooms()`), och de andra vyernas `chart_items`, `profile_items`,
  `sonar_items` och `system_items`. Rådens krokar (`concerns`, `mission_step`, `threat_close`, `mast_risks`, `idle_proposals`) står i `besattning.md`.
  Alla krokar med förklaring: `stations/base.py`.
- **Hjälpen:** `hjälp` visar de vanligaste orderna (`orders.COMMON_ORDERS`), resten står i grupper (`hjälp vapen`): `Station.HELP_GROUP`.
- **Navigatören** är paketet `sim/stations/navigation/`: `station.py` (stationen, bestick, order,
  `update`), `common.py` (konstanter och order), `phrases.py`, och delarna som `NavigationStation` ärver:
  `fixes.py`, `bottom.py`, `ice.py`, `steering.py`, `exit_route.py`, `current.py` (strömmen ur fixarna), och för stabens
  uppdrag `staff_tasks.py` och `ice_task.py`.
  Pågående fixar är uppdrag
  (`tasks.py`, `NavTask` med `abort` och `step`) i `NavigationStation.tasks` per namn ("fix", "starfix",
  "bfix"), körda med `_run_task` på sina platser i `update`; avbrottet skrivs i uppdraget. Styruppdraget
  är ett i taget, `NavigationStation.steer` (`tasks.Steering`: `Follow`, `Attack`, `Wait`, `Fairway`,
  `Station`, `Lead`), med sitt eget tillstånd och `STEP_S`; `nav.goal` är dess namn (follow, attack, wait,
  fairway, station, circle, lead). Ett steg som slutar sätter `steer = None` där det säger varför; `kurs`
  avbryter (`on_order`).
- **Torpedrummet** är paketet `sim/stations/torpedo_room/`: `station.py` (stationen, order, laddning,
  torpederna i vattnet), `common.py` (konstanter, order, `Tube`, `Running`), `phrases.py`, `firing.py`
  (eldledningen, `FiringMixin`), `wire.py` (trådstyrningen, `WireMixin`), `drill.py` (övningstorpederna i övningsduellen) och
  `compartment.py` (torpedrummet som avdelning). Växer en station sig stor: dela den så (navigatören, radion, torpedrummet).
- **Rapporter** bär `type` + `data`, aldrig färdig text. Texten skapas av
  `phrases.render()` vid leverans, efter rapportfiltren. Varje station registrerar
  sina fraser med `phrases.register({...})` i sin egen modul. Ett svep med många kontakter (periskop, brygga,
  radar, aktiv sonar) blir en rad och en tabell (`stations/sweep.py`, `data["table"]`, `data["spoken"]`).
- **Radion** (paketet `stations/radio/`: `station.py`, `common.py`, `phrases.py`, och `reception.py`
  (mottagningen) och `sending.py` (rapporten, pejlrisken) som `RadioStation` ärver; också `moves.py` (omplaceringen), `coop.py` (gemensamma uppdrag),
  `signals.py` (signalerna), `confirm.py` (staben ber om bekräftelse), `spot.py` (samma sändningsplats), `president.py` (Kennedys tal) och `cabin.py` (radiohytten)): rapporten byggs ur kunskapen i `dispatch.py` (`SentReport`,
  `ReportTransmitted`); huvudstaben (`headquarters.py`) vet bara vad vi sänt och svarar vid nästa
  sambandstillfälle. Båda är kunskap (importtestet). Radion antecknar sanningen bakom varje rapport
  för slutrapporten (`goals.report_summary`).
- **Uppdragsmål** (`sim/goals.py`, sanning): scenariot lägger `Goal`-objekt i `World.goals`
  (`StrikeGoal`, `PhotoGoal`, `ReportGoal`, `SurfaceNearGoal`, `EscapeGoal`, `TrainingGoal`,
  `GroundingFails`, `NoDiveInFjord`, `RecordGoal`, `ShakeGoal`, `DuelGoal` (övningsduellen), `TrialGoal` (provturen), `PeaceShot`
  (världen: den som skjuter skarpt i fred kallas hem), `PatrolGoal` (världspatrullen, per båt), `OwnBoatSunk` (skytten som sänkt en annan spelares båt kallas hem), och de två som `Game` lägger själv:
  `NuclearFired` i alla scenarier och `PeaceBroken` i dem utan `at_war`, första sänkta fienden avslutar); `World._check_outcome` prövar dem i `RANK`-ordning, efter
  sänkt neutralt/alla fiender och före `patrol_end` (aldrig slut för att båten ligger i ytläge: jagaren skjuter eller följer, `enemy.DestroyerAI._against_surfaced`). `World.goal(cls)` hittar ett mål.
  `World.mission` håller bara det som hänt (sänkt, `best_photo`, `last_report_t`, `grounded_t`,
  räknare). Nytt mål = ny klass i `goals.py`, `World` ändras inte.
- **Importgränser** vaktas av `tests/test_import_boundaries.py`: kunskapsmodulerna når aldrig
  sanningen (importer under `TYPE_CHECKING` räknas inte), `sim/` importerar aldrig Textual.

## Scenarierna
- **Scenarier** bor i paketet `sim/scenario/`: en modul per scenario med sina korta varianter
  (`kuba`, `arktis`, `duell`, `jagad`, `sundet`, `clyde`, `konvoj`, `krig`, `ovning`, `svansen`, `varld`; utan kort variant
  `duell_ovning`, `hamnen` och `passen`), världens upplägg i `varldsupplagg` och båtens väg in i ett annat hav i `inpassering`, det delade i `common` (`Scenario`,
  `Warmup`, platserna, `_crew`, registret). De registreras i `__init__.py` (`register(ScenarioDef(...))`,
  ordningen inom menyns avdelning `section`) och väljs i gränssnittets väljare eller med `--scenario`. Scenariot bär områdesnamn
  och sluttexter; `Game` ska inte känna till enskilda scenarier. Scenarier för flera spelare (en båt var i samma
  värld) står i `ROOMS` (`register_room`, `build_room` ger ett `Scenario` per båt; `sim.sea.open_room`), inte i
  menyn: `duell-ovning` (övningsduellen; stabens startplats för den andra båten stämmer med ordern, `_staff_place`).
- **Korta varianter** (`Scenario.warmup`, `Warmup(seconds, pilot)`): `Game` kör vakten före kaptenen
  med en fast plan (`pilot(game, t)` ger order via `game.command`) innan spelaren tar befälet, så att
  plott, sonar och bestick byggs av sensorerna (aldrig inskrivet). Rapporterna syns inte: gränssnittet
  skapar `Game(..., warm_up=False)`, kör `game.warm_up()` i en tråd medan ordern skrivs ut och
  prenumererar först efteråt. Loggboken börjar vid överlämnandet. `Handover` ⇒ vakthavande säger
  `off.briefing` (konvoj, kontakter, besticket ur kunskapen). Tidsgränsen är `World.patrol_end`
  (uppvärmning + speltid). Piloten kan lämna över tidigare genom att returnera True (`seconds` är
  då ett tak). `ScenarioDef.minutes` visas i väljaren. Kort variant = egen nyckel
  (`konvoj-kort`) som bygger på det långa scenariot. Alla scenarier har en kort variant (`-kort`, `-mot`,
  `-in`, `-ut`, `-torped`); Svansen är bara kort; världspatrullen (`karibien`) har ingen, den är världen och inget uppdrag, och inte heller provturen
  (`provtur`, verkstad). Ny kort variant: provkör 8 frön med passiv bot, ja-boten och en bot med besättningens
  verktyg; riktmärken: första förslag eller kontakt inom 3 min, ja-boten ~2–4 av 8 (utom där följandet
  är kaptenens sak), viktiga lösningar ≥ osäker vid överlämnandet. Siffrorna i `kalibrering/README.md`.

## Havet, nätet och sparandet
- **Båtarna och havet** (`sim/sea.py`, `World.boats`): `Sea` äger världen och ett `Game` per båt; `Game.boat` är
  båtens `OwnShip` och `Station.own`. `sim/` tar båten som argument (`boat=`) och går aldrig genom `world.own`
  (bara tester och verktyg; `tests/test_boats.py` vaktar). Med flera båtar är `Game.tick()` en begäran och världen
  går när alla bett om nästa sekund (`Sea.request`).
- **Snittet mot gränssnittet** (`sim/protocol.py`, `GameView`): `ui/` når spelet bara genom de namnen
  (`tests/test_protocol.py` läser `ui/` och vaktar det); kunskapen når gränssnittet genom `Game.bridge_picture`,
  `periscope_picture`, `periscope_blocked` och `heard_contacts()`. `sim/wire.py` gör dataklasserna till JSON och
  tillbaka, `sim/remote.py` har `GameHost` och `RemoteGame` (`SubApp(game_factory=local_remote_game)`). Behöver
  gränssnittet något nytt ur spelet: lägg det i `GameView`, `NAMES` och `GameHost` (och `remote.VIEWS` om det är en vy).
  Över nätet äger rummet klockan (`sim/net.py`, `Room.advance`, går så snart en kapten kommit; starpom för de lediga båtarna; takten är den lägsta bland anslutna kaptener,
  utan dem som inte gett någon order på 5 min (`IDLE_SCALE_S`), och på servern högst 10× när flera båtar är i havet, medbåtarna oräknade, `SHARED_SCALE_CAP`)
  och skickar (`Seat.push`: händelserna direkt, vyerna högst 4/s, sjökortets delar en gång som nummer i sträckor,
  långa spår i block om 32 punkter; sjökortets, sonarns och profilens tabeller glömmer delar som fallit ur vyn,
  `pruned`, och numren återanvänds aldrig; områdets fasta kort har sina nummer en gång per hav, delade av båtarna och bara till
  läsning, `chartfile.FixedChart`);
  spelarnas klient är `web/client/src/spel.ts` (`Spel`), som bara skickar order. `remote.PushGame` är detsamma i Python, för verkstaden
  (`--anslut`) och botarna: den läser i `poll()` (gränssnittet varje bildruta).
- **Händelsebussen** (`events.py`) är synkron. `Knowledge` registreras före
  stationerna så att stationer alltid ser uppdaterad kunskap.
  `attach` får bara prenumerera, inget annat: den körs om vid varje inläsning (nedan). Ett rapportfilter läggs i `__init__`.
- **Att spara** (`sim/state.py`, M2): `Game.to_state()`/`Game.from_state()` (hela havet, `Sea`) som JSON med
  versionsnummer och migreringar (`MIGRATIONS`), inte `pickle`. Fälten sparas av sig själva; cachar står i
  `SAVE_SKIP` (stationerna: `Station.save_state`/`load_state`). Ett nytt fält med standardvärde i en dataklass fylls i
  av sig självt när en äldre sparfil läses; ett nytt fält i en annan klass, eller en omdöpt klass eller ett omdöpt
  fält, kräver en migrering: världens hav är sparade på servern. `tests/test_state.py`: sparat mitt i ⇒
  samma rapporter och samma tillstånd framåt, alla scenarier.
  **Prenumerationerna** sparas som de var. Efter inläsningen kopplas kunskapen, stationerna och en medbåts botkapten på en tom buss, och det
  som saknas läggs sist på den riktiga (`Game._recouple`, `EventBus.add_missing`): en ny prenumeration i `attach` behöver ingen migrering.
  Loggboken lämnas utanför, för den kopplas på när kaptenen tar befälet. En prenumeration som tagits bort ur `attach` ligger kvar i äldre
  båtar, och en ny station migreras för hand (`_add_station`).
  **Fälten** vaktas av `tests/test_sparfalt.py`: `tests/sparfalt.json` har varje klass och fälten som en fil måste ha. Ett nytt fält i en
  klass som finns faller med sitt namn tills det har ett värde i klassen, ett standardvärde i dataklassen eller en migrering (raden
  `"sim.modul:Klass.falt": version` under `migrerade`). Nya klasser förs in, och det som inte gäller stryks, med `uv run python tests/sparfalt.py`.
  Ett namn som bara står i filen (`save_state` lägger till det, som `packed_sounds`) godtas när klassens `load_state` tar bort det med ett
  standardvärde (`sparfalt.packed`).
- **Båtens logg** (`sim/patrullogg.py`, LB1): `Logbook` skriver varje levererad rapport till `Logbook.log`, som en färdig JSON-text med den svenska texten och `data`, så att
  engelskan kan formulera om raden vid gränsen (`Seat._in_english`). Den delar inget med spelet, som aldrig läser den. Högst `MAX_ROWS`: de `RECENT` senaste, och av de äldre
  det tyngsta längst (`weight`, 0–5; samma slags larm högst en gång i kvarten). Det berättelsen räknar (LB2, `berattelse.py`) står för sig i `marks`. Haven båten varit i står i `seas`: tiderna i `rows` och `marks` växer bara inom ett hav, så jämför och sortera aldrig på dem över en överfart. Ett mottaget telegrams text står bara i `Knowledge.telegrams`. `Game.patrol_log()` ger raderna som rapporter.
  En ny rapporttyp behöver inget, om den inte ska lyftas fram i patrullens berättelse (`WEIGHT`). Byter en fras vad den läser ur `data` utelämnas de äldre raderna på engelska; på svenska står de som de sades.
- **Utbyggnadskrokar:** rapportfilter (`ReportQueue.filters`, ändrar `data`); `CrewMember.effective_skill()` för all
  prestationspåverkan; prenumeration på `ReportDelivered` för det som ska reagera på rapporterna (talet: klienten
  läser upp i `web/client/src/tal.ts`, verkstaden med `say` i `ui/voices.py`). Trötthet, lojalitet och besättningen som
  människor är avslagna (CLAUDE.md, Avslagna förslag).

## Webbversionen
- **Webbversionen** (`web/`, GitHub Pages; sedan bytet M8, `docs/BYTET.md`) är webbklienten `web/client/` (TypeScript,
  esbuild): menyn och Världen mot servern, och (bara i utvecklingsläget, `?utveckling=1`) rummen och uppdragen i en Web Worker (`src/worker.ts`, `ensam.ts`) som kör
  `sim/` i Pyodide (`web/worker.py`, `Ensam`: ett rum med en båt, uppvärmningen i steg med `Game.warm_up_steps`, inga
  trådar; `web/sim_paket.py` packar `py/k114-sim.zip`, utan Textual och `ui/`). Områdenas fasta kort är filer på Pages
  (`sim/chartfile.py`, `web/kortfiler.py`, 7.5): klienten i världen hämtar dem och rummet skickar bara numren. Samma sändningar som servern, så
  skärmen är densamma. Kontraktet görs av `web/typer.py`, `fixturer.py` och `exportera.py`; ljudet förrenderas av
  `web/ljud.py` och spelas med Web Audio (`src/ljud/`); typsnittet ligger i `web/client/fonts/` (`web/typsnitt.py`) och
  kopieras av `client/bygg.mjs`. Textual i Pyodide (xterm.js) togs bort i 8.3: `ui/` är bara terminalen, verkstaden,
  och känner aldrig `web/`. Verkstaden är fryst (planens beslut 6): inga nya vyfunktioner där, men den ska gå att köra
  och dess tester står kvar; det nya för spelarna byggs i klienten. Publicerad på
  https://thohig.github.io/silent-service-txt/ av sig själv när testerna för en push till main gått igenom
  (`.github/workflows/pages.yml` startar efter `tester.yml`, `workflow_run`, och bygger den testade commiten; för hand
  `workflow_dispatch`, utan att vänta på testerna). Samma körning lägger ut servern (jobbet `server`, `docs/SERVER.md` § 5), när sparfilerna provats mot den nya koden (jobbet `sparprov`), och provar till sist båda (`prov`). `web/README.md`.
