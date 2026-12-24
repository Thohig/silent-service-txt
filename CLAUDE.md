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
  `docs/ENGELSKA_ORDLISTA.md`. `tests/test_engelska.py` faller på det som saknas. Engelskan är avstängd för spelarna
  (`?sprak=en`; `ENGELSKAN_FOR_ALLA` i `web/client/src/sprak.ts`). `tests/test_engelsk_patrull.py` spelar en patrull på engelska och faller på svenska ord. Verkstaden (`ui/`) är bara svensk.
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
uv run pytest -q              # snabba tester, parallellt (~18 s på 4 kärnor)
uv run pytest -q --slow       # alla, även hela spel och statistik (~4 min på 4 kärnor); större steg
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
5. **Besättningen föreslår åtgärder** via `Station.suggest(..., order="…")`;
   kaptenen svarar `ja`/`nej` (`j`/`n`). **Vapenavfyring föreslås aldrig som ja-order** (`Order.WEAPON`, också
   inte som "Menade ni …?", `CommandRegistry.guess`). Frågar en station om kaptenens egen order (`Game.asked()`)
   verkställer `ja` den som en upprepad order (`Game.active_question`); kärnladdningen kräver upprepad order.
   **Råden har en ordning** (`sim/advice.py`, `docs/system/besattning.md`): varje förslag anger sin nivå (`level=Level.SAVE`, `ESCAPE`,
   `MISSION`, `LEARN`, `ROUTINE`; `ORDER` för följdråd på kaptenens egen order; testet kräver det). Lägre väntar medan en fara pågår
   (`Station.concerns`), ett följt råd vänds inte inom 10 min utan skäl (`Game.followed`), och vänds det säger rapporten varför
   (`data["change"]`). Ett råd som väntar förbrukar ingen cooldown: `suggest` ger False och `self.waits` säger varför, så sätt egna
   spärrar först när den gett True. Vägen upp till masterna väntar när fienden nyss kunde se dem (`Station.mast_risks`); är rådet
   nödvändigt: `needed=True`, då säger det risken själv. Under jakt ger vakthavande ett samlat råd (`stations/evasion.py`), inte sonar och maskin var för sig.
   Förslag om sådant kaptenen redan beordrat släpps (`Game.suggestion_redundant`,
   `Order.STANDING`). Ett larmförslag står 30 s mot vanliga förslag (`ALARM_HOLD_S`): ett vanligt
   förslag väntar då i `Game.held` (det nyaste vinner) och kommer när larmet är besvarat, om det inte
   är äldre än 60 s eller någon station säger nej (`vetoes`; `MAST_ORDERS` – sända, periskop, radar,
   foto – föreslås inte när det beordrade djupet är under periskopdjup; vakthavande säger nej till allt
   som tar oss uppåt medan fienden har oss). Vetot prövas också när förslaget levereras, och samma order
   från en annan station (eller samma med ett annat skäl, om det inte gör ett larm av det) inom 30 s släpps
   (`Game._suggestion_stale`); ett förslag att gå ned släpps när det obesvarade redan tar oss minst lika djupt, också ett
   larm, och då blir det som står ett larm (`_deeper_pending`). Ett obesvarat förslag som en station nu säger nej till dras tillbaka med en
   systemrad (`Game._drop_vetoed`, `order.suggestion_dropped`; turbin efter snabbstopp). De första 2 min efter att kaptenen beordrat oss ned föreslår ingen masterna
   (`DOWN_ORDER_HOLD_S`), och smygmotor föreslås inte när de har oss. Ett förslag kommer aldrig före en
   rapport nära det i kön (`ReportQueue`). Gå-ned-förslag tar djupet ur `Station.dive_depth()`. Vid tystnad (10 min) tar vakthavande initiativ ur
   stationernas `idle_proposals()`.
6. Fast tidssteg 1 s. All slump via seedade `random.Random` – inga globala `random.*`. Stationerna
   drar ur sin egen ström `game.rng_for("namn")` (aldrig `game.rng`), så att en ny dragning i en
   station inte flyttar de andra (`tests/test_rng.py`).

## Arkitektur i korthet
- **Sanningslager:** `world.py` (tick-ordning dokumenterad där), `ownship.py`, `damage.py` (skadorna, läckorna, vattnet
  i avdelningarna, belastningen; `OwnSystems.dmg`), `collision.py` (kollision med fartyg; jagaren rammar),
  `fishing.py` (trålarna), `helo.py` (helikoptern), `foxtrot.py` (B-36), `weather.py` (sjögången, regn och dimma), `ice.py`,
  `enemy.py`, `weapons.py`, `environment.py`, `acoustics.py`, `entities.py`, `pilotage.py`
  (lotsen: andra fartyg girar undan land, efter AI:erna).
  Transienter/emissioner som skapas under ett tick blir hörbara nästa tick.
- **Stationer** (`sim/stations/`): en per system, ärver `Station`. Har `COMMANDS`
  (`CommandSpec`), `on_order`, `update`, `say`, `suggest`. Nya system = ny station
  i `DEFAULT_STATIONS`; `Game` ska inte behöva ändras. Krokar `Game` frågar alla stationer:
  `resolve` (gör om en relativ order till en vanlig: navigatörens `babord 30` blir kursen), `intercept` (order medan kaptenen går; `confirm_once` frågar en gång om en order som bryter mot
  uppdraget, aldrig om ett förslag kaptenen sagt ja till eller under uppvärmningen), `on_suggestion` (starpom beslutar), `vetoes` (förslag som
  inte får ges), `order_in_force` (gäller en bestående order fortfarande, innan ett förslag om samma order släpps), `keeps_time_scale` (ett larm som inte ska sänka tidskomprimeringen), `status_fields`
  (stationens fält i `StatusSnapshot`; `Game.status()` hämtar bara egen ubåt själv och känner ingen enskild station),
  `overview_items` (översiktens kontaktrader och lägesrader, `sim/overview.py`, `Game.overview()`), `room_items(at)`
  (det som märks av stationen i rummet där kaptenen är, `sim/rooms.py`, `Game.rooms()`).
- **Avdelningarna** (R1–R6, båten som karta): kaptenens plats är `FirstOfficer.captain_at` (`stations/rooms.py`), rummen och
  deras texter `sim/rooms.py` (`RoomsView`: skenen på båtremsan, rader, sinnen, `Cue` för ljudet). Text och ljud, inga
  bilder av rummen, inga figurer; aldrig bäringar eller sanningen om andra fartyg. Instrumenten finns bara i centralen.
- **Kaptenens hytt** (H1–H4, avdelning 2, `docs/system/besattning.md`): starpom har alltid befälet när kaptenen är där. `stations/cabin.py`
  (tiden till en händelse, lapparna), `cabin_goal.py` (vägen till målet), `stations/directives.py` (direktiven till starpom), skrivbordet i `web/client/src/vyer/skrivbord.ts`. Mät med
  `kalibrering/hytten.py`. Kojen, sömnen, mässen och kortspelet är borta (kaptenens beslut): föreslå dem inte igen.
- **Hjälpen:** `hjälp` visar de vanligaste orderna (`orders.COMMON_ORDERS`), resten står i grupper (`hjälp vapen`): `Station.HELP_GROUP`.
- **Navigatören** är paketet `sim/stations/navigation/`: `station.py` (stationen, bestick, order,
  `update`), `common.py` (konstanter och order), `phrases.py`, och delarna som `NavigationStation` ärver:
  `fixes.py`, `bottom.py`, `ice.py`, `steering.py`, `exit_route.py`, `current.py` (strömmen ur fixarna).
  Pågående fixar är uppdrag
  (`tasks.py`, `NavTask` med `abort` och `step`) i `NavigationStation.tasks` per namn ("fix", "starfix",
  "bfix"), körda med `_run_task` på sina platser i `update`; avbrottet skrivs i uppdraget. Styruppdraget
  är ett i taget, `NavigationStation.steer` (`tasks.Steering`: `Follow`, `Attack`, `Wait`, `Fairway`,
  `Station`), med sitt eget tillstånd och `STEP_S`; `nav.goal` är dess namn (follow, attack, wait,
  fairway, station, circle). Ett steg som slutar sätter `steer = None` där det säger varför; `kurs`
  avbryter (`on_order`).
- **Torpedrummet** är paketet `sim/stations/torpedo_room/`: `station.py` (stationen, order, laddning,
  torpederna i vattnet), `common.py` (konstanter, order, `Tube`, `Running`), `phrases.py`, `firing.py`
  (eldledningen, `FiringMixin`) och `wire.py` (trådstyrningen, `WireMixin`). Växer en station sig stor: dela den så (navigatören, radion, torpedrummet).
- **Rapporter** bär `type` + `data`, aldrig färdig text. Texten skapas av
  `phrases.render()` vid leverans, efter rapportfiltren. Varje station registrerar
  sina fraser med `phrases.register({...})` i sin egen modul. Ett svep med många kontakter (periskop, brygga,
  radar, aktiv sonar) blir en rad och en tabell (`stations/sweep.py`, `data["table"]`, `data["spoken"]`).
- **Radion** (paketet `stations/radio/`: `station.py`, `common.py`, `phrases.py`, och `reception.py`
  (mottagningen) och `sending.py` (rapporten, pejlrisken) som `RadioStation` ärver): rapporten byggs ur kunskapen i `dispatch.py` (`SentReport`,
  `ReportTransmitted`); huvudstaben (`headquarters.py`) vet bara vad vi sänt och svarar vid nästa
  sambandstillfälle. Båda är kunskap (importtestet). Radion antecknar sanningen bakom varje rapport
  för slutrapporten (`goals.report_summary`).
- **Uppdragsmål** (`sim/goals.py`, sanning): scenariot lägger `Goal`-objekt i `World.goals`
  (`StrikeGoal`, `PhotoGoal`, `ReportGoal`, `SurfaceNearGoal`, `EscapeGoal`, `TrainingGoal`,
  `GroundingFails`, `NoDiveInFjord`, `RecordGoal`, `ShakeGoal`, `PatrolGoal` (världspatrullen, per båt), `OwnBoatSunk` (skytten som sänkt en annan spelares båt kallas hem), och `PeaceBroken` som `Game` lägger i scenarier utan
  `at_war`: första sänkta fienden avslutar); `World._check_outcome` prövar dem i `RANK`-ordning, efter
  sänkt neutralt/alla fiender och före `patrol_end` (aldrig slut för att båten ligger i ytläge: jagaren skjuter eller följer, `enemy.DestroyerAI._against_surfaced`). `World.goal(cls)` hittar ett mål.
  `World.mission` håller bara det som hänt (sänkt, `best_photo`, `last_report_t`, `grounded_t`,
  räknare). Nytt mål = ny klass i `goals.py`, `World` ändras inte.
- **Importgränser** vaktas av `tests/test_import_boundaries.py`: kunskapsmodulerna når aldrig
  sanningen (importer under `TYPE_CHECKING` räknas inte), `sim/` importerar aldrig Textual.
- **Scenarier** bor i paketet `sim/scenario/`: en modul per scenario med sina korta varianter
  (`kuba`, `arktis`, `duell`, `jagad`, `sundet`, `clyde`, `konvoj`, `krig`, `ovning`, `svansen`, `varld`), det delade i `common` (`Scenario`,
  `Warmup`, platserna, `_crew`, registret). De registreras i `__init__.py` (`register(ScenarioDef(...))`,
  ordningen inom menyns avdelning `section`) och väljs i gränssnittets väljare eller med `--scenario`. Scenariot bär områdesnamn
  och sluttexter; `Game` ska inte känna till enskilda scenarier. Scenarier för flera spelare (en båt var i samma
  värld) står i `ROOMS` (`register_room`, `build_room` ger ett `Scenario` per båt; `sim.sea.open_room`), inte i
  menyn: `duell-ovning` (övningsduellen).
- **Krigsskådeplatsen** (`sim/theatre.py`, sanning, krigspatrullen `krig`): en spawner som lägger ut en
  uppgift i taget (`anfall`, `spaning`, `foto`) och skriver stabens telegram när radion tar emot det
  (`Scenario.theatre`, `radiogram.RadioMessage`). Flaggan `tasks` byter `Knowledge.order_tasks` under spelet
  (`TasksOrdered`); utvägen gäller först efter hemkallelsen (`Scenario.escape_task`, `Game.recalled`,
  `EscapeGoal.requires_flag`); `World.open_ended` håller spelet igång när allt är sänkt. Ny uppgiftstyp = ny
  gren i `Theatre` (läggs ut, telegram, avgörande); `Game` ändras inte.
- **Världen, lokalt** (M3, `docs/PLAN_VARLDEN_D3.md`, scenariot `karibien`): havsområdet är en klass (`sim/area.py`:
  `AreaDef` med plats, hav, trafik och flyg; `Calendar`, det som rör sig, dragen ur fröet en gång; `Readiness`,
  fiendens beredskap). `sim/campaign.py` (`WorldTheatre`, underklass till `Theatre`) lägger ut konvojer, styrkor och
  ankarplatsens fartyg efter kalendern, ger varje båt order för sig (`Assignment`) och låter beredskapen styra
  patrullerna, flyget och jaktgrupperna. Flera båtar: `scenario.varld.world_patrol_room` (inte ett rum än).
  `krig` bygger sitt hav ur `area.KARIBIEN_KRIG`. Firth of Clyde är ett område (`area.CLYDE`, 7.1: fast kort, i fred,
  Polarisbåtarna i kalendern) som scenarierna `clyde` och världen `clyde-varld` (`varld.WORLD_SCENARIOS`, inte i menyn)
  bygger sitt hav ur. Barents (7.2) är två områden: `area.KOLA` (Kolafjorden, `ovning`) och `area.NORD3` (packisen,
  `arktis`, `duell`, och världen `barents-varld`: under isen styr beredskapen jaktubåtarna, inga jagare eller flyg).
  Norska havet (7.4) är `area.NORSKA` (världen `norska-varld`, i krig), med svansens hav (`area.NORSKA_SVANSEN`) i mitten.
- **Epoken** (7.8, `sim/epok.py`, `World.epoch`, bara haven på servern): alla haven börjar när
  världen gör det (W 0: 21 oktober 19.00 UTC, i fred; lokal klocka `local_time`), sedan krisen dag för dag (E3, `sim/krisdagar.py`) till överenskommelsen
  den 28 (läget `avtal`, `LAGEN`), eller kriget, som bara spelarna tippar (`tips`: aldrig på ett enda skott), och slutet (`end_at`). Vändpunkten når alla på en gång (`WorldTheatre.urgent`). `World.epoch` är None i scenarierna: allt nytt i
  epoken villkoras med det. Omstarten av ett slutat hav bor i `server/omrade.py` (`Area._ending`, `RESTART_AFTER_S`).
- **Kamraterna och tiden** (KM1, KM4): `sim/kamrater.py` (stabens nyheter om de andra båtarna, bara det staben kan veta; bara båtnamnen) och
  `sim/taktfragan.py` (`Room.tempo`: varför havet går långsammare, och frågan om fortare tid; orden når rummet, aldrig båten).
- **Slutet** (SF1): `sim/facit.py` (sanning) antecknar vem som fann, sköt på och träffade varje båt (`note`, `found`, i `World.mission["facit"]`) och skriver
  slutrapportens `summary["facit"]` (`build`, bara i `Game._end`; `Knowledge` når det aldrig). Aldrig id:n, bäringar eller var någon annan är nu. Nytt
  vapen, ny sensor eller nytt utfall: anteckna där det händer och ge det ord i `facit.py`. Klienten: `vyer/slutet.ts`. En ny båt efter slutet: `server/nybat.py`.
- **Den gemensamma världen** (V1, `docs/PLAN_EN_VARLD.md`): lobbyn äger läget (`server/varldslaget.py`, `varldslaget.json`), haven rapporterar
  (ramen `v`, `Area.world_up`) och lyder (`varlden`, `Area.world_state` → `Room.world_state` → `WorldTheatre.world_state`). En epok är då
  ledd (`Epoch.led`) och byter aldrig läge själv. Ett datum (V2): ett hav som legat stilla byggs om på världens dag när det
  öppnas (`Area._behind`, `_rebuild`, `inpassering.rebuilt`; nytt som ska följa med båten: `condition` och `fit`), det
  främsta havet går högst 10× (`WorldState.pace`), och varje hav har tolv egna båtnamn (`ownship.home_names`). `Area(world=None)` är ett hav för sig (testerna).
- **Världskartan** (En värld V3, `docs/system/vyer.md`, bara webbklienten): ett blad (`web/client/src/varldskarta.ts`) med två källor som
  aldrig blandas: ombord det staben sagt båten (`sim/world_map.py`, `Knowledge.fleet`, `Game.world_map`), i menyn lobbyns läge
  (`batar`, `pa_vag` i `/k114/omraden`). Bara namn, hav och väg; aldrig läge, ägare, omplacering eller fienden. Passen har sin plats (`data-pass`).
- **Sjökortets omgivning och detaljer** (SK1–SK4, `docs/system/vyer.md`, bara webbklienten): statiska filer (`web/sjokortsfiler.py` ⇒ `sjokort/`) ur Natural Earth,
  `web/kortnamn.json` och sjökortet (kunskapen), aldrig ur den sanna botten eller `World`. Servern och kortfilernas nummer är orörda. Ändras ett områdes kust:
  kör om `web/omgivning.py`. Det fasta på kortet ritas en gång (`fastlager.ts`): lägg inget som rör sig där.
- **Haven öppnas direkt** (H2): en ny båt börjar i det hav spelaren väljer (`server/omrade.py` `WORLD_AREAS`: karibien, clyde, nord3,
  norska), en båt per spelare i hela världen (`app.Server._elsewhere`, `lamna`). Hamnen (`kola`, 7.6) och provturen är verkstad:
  kola öppnas bara med `K114_HAMNEN=1` på en lokal server (aldrig på den riktiga), menyn visar den bara med `?utveckling=1` mot en
  sådan. Ingen övning och inget ensamspel i menyn. Rundturen (`stations/harbor_officer.py`), manöverprovet
  (`stations/maneuver_trial.py`) och det första uppdraget erbjuds av starpom ombord, en gång per spelare (klienten minns, `erbjud`).
- **Spelarnas text** (SP1, `docs/SERVER.md` § 3): journalen har orderna bara så långt bak som den äldsta kopian (`Area._forget_text`), arkivet
  har ingen text (`sparande.without_text`), händelseloggen gallras efter 30 dygn. Inget nytt som en kapten skriver sparas utan att det står där.
- **Staben väljer havet** (IN1, `server/intradet.py`: alla regler och konstanter): menyns "Gå in i världen". Menyn visar, `Server._staff_sends`
  avgör. Ett nytt skäl att stänga ett hav för en spelare: in i `Server._shut` och klientens `stangdaHav` (`meny.ts`), bara där.
- **Platserna i världen** (7.10): åtta båtar per område (`omrade.BOATS`, står i sparfilerna: höj aldrig utan migrering, då börjar
  världen om) och tolv kaptener inne på servern (`MAX_WORLD_BOATS`, räknar anslutna kaptener, inte båtar;
  åtta om tjänsten har under 1 GB minne, `Areas.max_boats`). Är ett område fullt tar
  den som vill in, också från en överfart, platsen vars kapten varit borta längst, minst `ABANDONED_S` (24 h verklig tid;
  `Area._abandoned`, `_evict`), aldrig en ansluten och aldrig när det finns plats. Beskedet: `server/overgivna.py`, `borta` i felet.
- **Omplaceringen** (A4, `docs/SERVER.md` § 3): kaptenerna röstar om att en annan spelares båt flyttas till ett grannområde.
  Reglerna i `server/omplacering.py` (`Area.moves`), orden i `stations/radio/moves.py`, vägen dit genom rummets journal
  (`Room.move_rule`, `staff_question`, `move_out`). Den utpekade får aldrig veta om omröstningen.
- **Inträdet** (7.9, `sim/entry.py`): var en båt börjar i ett område (`AreaDef.entries`, `apart_nm`, `start_clear_nm`; `Leg.entries`
  på en överfart). Väljs när havet skapas och igen när båten går in (`Sea.wake(fresh=True)`, `WorldTheatre.entry_place`).
- **Uppläggen** (9.1, `sim/scenario/varldsupplagg.py`): ett scenarios styrkor runt en båt i världen, med scenariernas byggare
  (ändra dem inte utan fingeravtrycket): `possible`, `refusal`, `lay_out`. En rörelse med `Task.setup` och `Task.boat`, som staben
  bara ger den båten. Nytt upplägg = ny `Setup` i `SETUPS`.
- **Stabens uppdrag** (9.2, `sim/uppdrag.py`, `TaskingMixin` i `WorldTheatre`, bara med `World.epoch`): `_pick` väljer (kalendern,
  ett upplägg, "följ", "bevakning"), aldrig samma mål åt två; ordern vid inträdet, `begär uppdrag` och takten (`_pace`: trafik mot
  den som inget hör). Mät med `varld.py takt`. Vilar båten står fristen still för uppdrag som bara gäller henne, annars är målet borta när
  hon väcks (`sim/vilan.py`, `PAUSED`): ett nytt slag av uppdrag väljer sida där.
  Karibiens egna (9.3): `frakt`, `linjen`, `jagad`; ombord `stations/freighter.py`, mät med `kalibrering/karibiens_uppdrag.py`.
  Clydes egna (9.4): `inspelning`, `fyrar`; ombord `stations/navigation/staff_tasks.py` (väntläget), mät med `kalibrering/clydes_uppdrag.py`.
  Barents eget (9.5): `råken` (`sim/isuppdrag.py`); ombord `stations/navigation/ice_task.py` (`sök råk`), mät med `kalibrering/barents_uppdrag.py`.
  Norska havets egna (9.6, `sim/norska.py`): `svansen`, `duell`, `övningsduell` (två kaptener, `Task.rival`, övningstorpeder: `torpedo_room/drill.py`); ombord `stations/tail.py`,
  `stations/duel.py`; rätt ubåt avgörs ombord och hos staben av samma funktion (`sim/duellen.py`), mät med `kalibrering/norska_uppdrag.py`.
- **Det första uppdraget** (FU1, `sim/forsta.py`; ombord `stations/first_mission.py`): ett ensamt fartyg (under isen råken) åt en ny kapten, med
  starpom som säger varför i varje steg. Bara på kaptenens ja eller ordet `första uppdraget`. Mät med `kalibrering/forsta_uppdraget.py`.
- **Medbåtarna** (M10.2, `sim/medbatar.py`, `server/medbatar.py`): datorstyrda båtar (`sim/botkapten/`) när kaptenerna är få. `World.mission["staff_boats"]`
  säger vilka (`is_staff`, `players`): kod som räknar eller väljer bland spelarnas båtar tar `players(world)`, aldrig `world.boats`. De är aldrig
  kaptener i menyn, hälsan eller statistiken, och har egna platser efter kaptenernas `BOATS` (`omrade.staff_place`, `Area.captains_seats`: det som väljer plats åt en kapten går bara där). `K114_MEDBATAR=0` stänger av dem. Mät med
  `varld.py takt … medbatar=0,3` (`kalibrering/medbatar.py`).
- **Gemensamma uppdrag** (KM2, `sim/samarbete.py`, `CoopMixin`; ombord `stations/radio/coop.py`): staben frågar två båtar (`staben ja|nej`), rollerna,
  och vad som händer när en går bort. Bara här får två båtar ha samma mål (`mates`). Mät med `kalibrering/samarbete.py`.
- **Vad en rapport leder till** (RA1, RA2, `sim/svaret.py`, `AnswerMixin`; ombord `stations/radio/confirm.py`): en annan båt skickas, eller staben ber om
  bekräftelse. Bara ur det som sänts (`Task.origin`), aldrig ur sanningen. Högst en följd per rapport: allt som svarar på en rapport frågar `sim/foljder.py`. Mät med `kalibrering/rapporterna.py`.
- **Rapporternas följder** (RA3, RA4): högst en per rapport (`sim/foljder.py`, `taken` och `note`: allt nytt som svarar på en rapport frågar där).
  `sim/lagesbilden.py` (flera båtars rapporter blir ett område på allas sjökort, `lagesomrade.py`), `sim/bevis.py` (bilder och band rör beredskapen och
  Radio Moskva; de tippar aldrig kriget, bara skjuter upp det). Mät med `kalibrering/krislaget.py`.
- **Pejlplatsen** (RA5, `sim/pejlplatsen.py`: regeln, delad): sändningar från samma plats. Fienden räknar sina fix (`WorldTheatre._spot`),
  radiomannen våra sändningar (`stations/radio/spot.py`: varningen, frågan, varför de kom); de två möts aldrig. Mät med `kalibrering/sandningar.py`.
- **Signalerna** (KM3, `sim/signaler.py`: orden, staben `SignalsMixin`, lampans räckvidd; ombord `stations/radio/signals.py` och bryggans lampa
  `stations/lamp.py`): färdiga ord, aldrig fri text mellan spelare. Lampans namn ligger i `ContactTrack.comrade`. Knapparna: `vyer/signalknappar.ts`.
- **Överfarten** (7.7, `docs/system/scenarier.md`): vägen mellan världens områden står i `sim/overfart.py` (`LEGS`), stabens order i
  `campaign.WorldTheatre` (`Assignment.transfer`), order och frågan i passet i `stations/passage.py`, packningen (rena
  JSON-värden) i `scenario/inpassering.py`, och båtarna på väg i `server/overfarter.py`. Bara i `World.separate`. Nytt som ska
  följa med båten: `pack` och `fit`.
- **De spelade passen** (V4, `sim/passteatern.py`, `scenario/passen.py`): `bjorno` och `giuk` är områden på vägen, aldrig mål (`overfart.PASS_LEGS`,
  `PASS_AREAS`; `LEGS`, `next_step` och `ONWARD` känner dem inte). Passet spelas när kaptenen begärt resan (`Assignment.requested`), annars, och när det
  är fullt, räknas det ut (`resolve`, `past`). Servern har två listor: `omrade.all_areas()` (allt lobbyn kan öppna) och `world_areas()` (det som går
  att välja); `boats_of(key)` är 4 i passen. Nytt som letar efter en spelares båt tar `all_areas`. Mät med `kalibrering/passet.py`, minnet med `pass_minne.py`.
- **Korta varianter** (`Scenario.warmup`, `Warmup(seconds, pilot)`): `Game` kör vakten före kaptenen
  med en fast plan (`pilot(game, t)` ger order via `game.command`) innan spelaren tar befälet, så att
  plott, sonar och bestick byggs av sensorerna (aldrig inskrivet). Rapporterna syns inte: gränssnittet
  skapar `Game(..., warm_up=False)`, kör `game.warm_up()` i en tråd medan ordern skrivs ut och
  prenumererar först efteråt. Loggboken börjar vid överlämnandet. `Handover` ⇒ vakthavande säger
  `off.briefing` (konvoj, kontakter, besticket ur kunskapen). Tidsgränsen är `World.patrol_end`
  (uppvärmning + speltid). Piloten kan lämna över tidigare genom att returnera True (`seconds` är
  då ett tak). `ScenarioDef.minutes` visas i väljaren. Kort variant = egen nyckel
  (`konvoj-kort`) som bygger på det långa scenariot. Alla scenarier har en kort variant (`-kort`, `-mot`,
  `-in`, `-ut`, `-torped`); Svansen är bara kort; världspatrullen (`karibien`) har ingen, den är världen och inget uppdrag. Ny kort variant: provkör 8 frön med passiv bot, ja-boten och en bot med besättningens
  verktyg; riktmärken: första förslag eller kontakt inom 3 min, ja-boten ~2–4 av 8 (utom där följandet
  är kaptenens sak), viktiga lösningar ≥ osäker vid överlämnandet. Siffrorna i `kalibrering/README.md`.
- **Order i alla vyer** (`ui/viewbase.py`): vyerna ärver `ViewScreen` (rapportraden, `Esc`, orderrad
  `OrderLine` som visar väntande förslag). Vyns tangenter står i `EMPTY_KEYS` och gäller bara när
  orderraden är tom (Input tar annars alla utskrivbara tecken); bokstäver är aldrig vytangenter.
  Översikten är huvudskärmen (`GameScreen`, loggremsan under) i alla fönster. Loggboken är ingen vy utan ett
  lager över den vy som är öppen (`ui/logdrawer.py`: PageUp ned och bakåt, PageDown framåt och upp förbi
  slutet, `Esc` upp; `logg`, `telegram`). Utsikten (`ui/lookout.py`) är bryggans panorama eller
  periskopbilden efter läget (`BridgePane`, `PeriscopePane`; `EMPTY_KEYS` är där en egenskap).
- **Vyregistret** (`ui/views.py`): varje helskärmsvy är en `ViewDef` (skärmen, orden, namnet i handboken,
  när den står i Tab-ordningen; `screen` None: bara ett ord med `word_action`, som `översikt` och `logg`).
  Registrets ordning är Tab-ordningen (central → sjökort → sonar → ubåten → utsikten); `SubApp` och handboken
  läser därifrån.
- **Tangenter:** `Tab` växlar vy, `Esc` tillbaka, `PageUp`/`PageDown` loggboken, `ctrl+t` ljud (också `ctrl+l`, som webben visar: `ui/keys.py`). Undvik F-tangenter
  (medietangenter på Mac) och ctrl-tangenter som orderraden (`Input`) redan använder.
- **Ryska** (`sim/russian.py`): fasta fraser i `WORDS` (translitterering, kyrilliska, svensk
  betydelse). Skriv dem med `ru("Jest")` i fraserna; betydelsen ska framgå av svensk text bredvid,
  aldrig siffror eller bedömningar på ryska. `segments()` delar texten; verkstadens tal läser ryskan med
  `RU_VOICE` (Milena) och resten med Alva (klienten läser inte upp ryskan, se nedan). Ordlistan visas i `hjälp ryska`. Beredskap (`off.ready`, lugn rapport)
  och stridslarm (`off.battle_stations`, revun) i två steg ur plottet och hörseln (`stations/alert.py`, samma steg igen efter 30 min lugn; mät med
  `kalibrering/stridslarm.py`; snabb pingtakt räknas bara med starka pingar,
  ≥ 142 dB mottaget, ~8 nm: `PING_NEAR_RL`; svagare ger `sonar.ping.fast_far` utan larm); avdelningarna rapporterar (`eng.inspected`)
  60 s efter haverilarm eller kraftig tryckvåg.
- **Ryskt tal** (bara verkstaden sedan 2026-12-23; replikerna ska städas, `docs/TODO.md`): varje station registrerar `RU_PHRASES` med `phrases.register_ru()` ur samma `data`;
  `render()` fyller `Report.speech` (kyrilliskt), annars `russian.fallback()` (vem som rapporterar).
  Vad som läses upp avgör talnivån i `ui/audio.py` (`tal viktigt` standard, i klienten `tal lugnt`: larm, förslag, svar på order, `allt`, `larm`, `av`) efter rapportens
  rang, som `phrases.render` fyller i (`Report.rank` ur `phrases.speech_rank`, `ROUTINE_TYPES`; `Report.spoken`), så att
  den följer med över nätet: ny rapport som är rutin ⇒ lägg typen i `sim/phrases.py`; larm och förslag läses alltid.
  Hjälp i `russian.py`: `course` (siffra för siffra), `count`/`dec`/`mmss` med rätt böjning (kasus efter preposition: `"gen"` efter около/от/до, `"prep"` efter в, `"acc"` för tid och efter через/на; `CASES`), `contact`
  (S-1 → цель 1), `CLASS_RU`. Inget latinskt i talet (testas). `SoundBoard.language` ("ru" som
  standard, `tal ryska`/`tal svenska`); utan Milena svenskt tal. Ny fras ⇒ lägg till rysk fras (testet kräver det för alla utom `phrases.NO_SPEECH`, det som aldrig
  läses upp: systemrader och tabeller). Svensk fritext i `data` (t.ex. `reason`) läses inte på ryska:
  lägg en nyckel bredvid (`why`) eller säg det allmänt ("Выполнить не могу").
  Talsyntesen i terminalen bor bara i `ui/voices.py` (`backend()`, `MacSay`: röst per språk, `start`, `render`); `say`
  utanför den filen fångas av `tests/test_voices.py`.
- **Talet i webbklienten** (`web/client/src/tal.ts`, webbläsarens talsyntes): besättningen talar svenska, med och utan rysk röst i
  webbläsaren. `BESATTNINGEN` är enda platsen för röstens språk. De ryska formlerna i texten läses inte upp (`ryska.ts`
  `utanRyska`; är hela repliken rysk läses betydelsen, kvittensen "Uppfattat"). `Report.speech` används inte. Rysk text står kvar
  överallt. Bara Radio Moskva hörs på ryska: inspelad, i menyn och i radiohytten (`krisdagar.SPOKEN`; en ny sändning: `web/spela_in_radio.py` på en Mac).
- **Webbversionen** (`web/`, GitHub Pages; sedan bytet M8, `docs/BYTET.md`) är webbklienten `web/client/` (TypeScript,
  esbuild): menyn, Världen och Flerspel mot servern, och uppdragen i en Web Worker (`src/worker.ts`, `ensam.ts`) som kör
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
  `workflow_dispatch`, utan att vänta på testerna). `web/README.md`.
- **Mobilvyn** (MV1–MV3, `web/client/src/mobil/`): på en telefon gör `main.ts` `Mobilskarm` (ärver `Spelskarm`) med flikar i stället för
  datorns vyer; samma rum, order och kunskap. En ändring i `Spelskarm` eller en vy gäller båda: kör också
  `e2e/mobil.spec.ts`. Datorns utseende ändras aldrig av mobilvyn. Fliken Centralen öppnar
  vyerna (`UNDER`); alla datorns vyer finns, och en ny vy behöver sin mobila form där (`VYFLIK`).
- **Båtarna och havet** (`sim/sea.py`, `World.boats`): `Sea` äger världen och ett `Game` per båt; `Game.boat` är
  båtens `OwnShip` och `Station.own`. `sim/` tar båten som argument (`boat=`) och går aldrig genom `world.own`
  (bara tester och verktyg; `tests/test_boats.py` vaktar). Med flera båtar är `Game.tick()` en begäran och världen
  går när alla bett om nästa sekund (`Sea.request`).
- **Snittet mot gränssnittet** (`sim/protocol.py`, `GameView`): `ui/` når spelet bara genom de namnen
  (`tests/test_protocol.py` läser `ui/` och vaktar det); kunskapen når gränssnittet genom `Game.bridge_picture`,
  `periscope_picture`, `periscope_blocked` och `heard_contacts()`. `sim/wire.py` gör dataklasserna till JSON och
  tillbaka, `sim/remote.py` har `GameHost` och `RemoteGame` (`SubApp(game_factory=local_remote_game)`). Behöver
  gränssnittet något nytt ur spelet: lägg det i `GameView`, `NAMES` och `GameHost` (och `remote.VIEWS` om det är en vy).
  Över nätet äger rummet klockan (`sim/net.py`, `Room.advance`, lägsta takten bland anslutna kaptener, går så snart en kapten kommit; starpom för de lediga båtarna)
  och skickar (`Seat.push`: händelserna direkt, vyerna högst 4/s, sjökortets delar en gång som nummer i sträckor,
  långa spår i block om 32 punkter; sjökortets, sonarns och profilens tabeller glömmer delar som fallit ur vyn,
  `pruned`, och numren återanvänds aldrig);
  klienten är `remote.PushGame`, som bara skickar order och läser i `poll()` (gränssnittet varje bildruta).
- **Händelsebussen** (`events.py`) är synkron. `Knowledge` registreras före
  stationerna så att stationer alltid ser uppdaterad kunskap.
- **Att spara** (`sim/state.py`, M2): `Game.to_state()`/`Game.from_state()` (hela havet, `Sea`) som JSON med
  versionsnummer och migreringar (`MIGRATIONS`), inte `pickle`. Fälten sparas av sig själva; cachar står i
  `SAVE_SKIP` (stationerna: `Station.save_state`/`load_state`). Ett nytt fält med standardvärde i en dataklass fylls i
  av sig självt när en äldre sparfil läses; ett nytt fält i en annan klass, eller en omdöpt klass eller ett omdöpt
  fält, kräver en migrering när världar väl sparas (M5). `tests/test_state.py`: sparat mitt i ⇒
  samma rapporter och samma tillstånd framåt, alla scenarier.
- **Utbyggnadskrokar:** rapportfilter (`ReportQueue.filters`, ändrar `data`); `CrewMember.effective_skill()` för all
  prestationspåverkan; prenumeration på `ReportDelivered` för det som ska reagera på rapporterna (talet: klienten
  läser upp i `web/client/src/tal.ts`, verkstaden med `say` i `ui/voices.py`). Trötthet, lojalitet och besättningen som
  människor är avslagna (se nedan).

Systemen i detalj (läs filen för det system du ändrar, och uppdatera den där):
- `docs/system/scenarier.md`: Civil trafik, Konvoj, Konvoj i plottet, Anfall, Övningen, Jagarkaptenerna,
  Flyg, Helikoptern, B-36, Fiendens torpeder (med nedräkningen), Clyde, Krigspatrullen, Världspatrullen, Botkaptenen (medbåtarna), Svansen (döda sektorn är beskriven där)
- `docs/system/hav.md`: Regn och dimma, Vrak, Fisket, Land skymmer, Ljuset, Molnen, Fyrarna, Firth of Clyde, Is, Havsbotten, Strömmen,
  Sjögången, Vädret
- `docs/system/utkik.md`: Bryggan, Periskopet, Periskopbilden (båda i utsikten)
- `docs/system/besattning.md`: Skadekontrollen (läckor, avdelningar, länspumpar, reparation, belastning), Radion och telegrammen, Rapporten till staben, Huvudstaben,
  Slutrapportens samband, Radiospaning, Kärnvapenrådet, Starpom, Kaptenens hytt (tiden, direktiven, skrivbordet), Hytten som utloggning och vilan, Trim och flytkraft, Lutningen (stampvinkeln), Back i maskin,
  Trimmaren, Besättningen under jakt, Fråga en gång
- `docs/system/vyer.md`: Huvudskärmen, Loggboken, Loggen, Översikten, Sjökortet, Sonarvyn, Huvudraden och sjögången, Ubåten, Djupprofilen, Centralen, Hytten i webbklienten, Världskartan, Systemtavlan
- `docs/system/granssnitt.md`: Huvudmenyn, Ljud

Avslagna förslag (föreslå inte igen): tal på Linux (piper/espeak-ng), animering på sjökortet, bilder i
terminalen (Kitty/sixel), besättningsfigurer i centralen, reaktorpanel i centralen,
däckskanon, fler vyer utöver översikten (t.ex. plottbord, eldledning, besättningslista, hydrologi: det nya ska synas i
de vyer som finns), vakter och trötthet som system, besättningen som människor (personligheter,
moral; starpom räcker), scenarierna Haveri (K-19), Räddningen, Spaningen och Avhopp, slumpade
kriser, svårighet via besättningens kunskap, ljuskulor, undervattenstelefon i fler scenarier,
primärkrets och strålningsdos, nödutrymning, tjänsteblad (spelade uppdrag sparade mellan körningar), luften som system (syre, regenereringspatroner), huvudbarlast och hydraulik som system, tröghets- och
radionavigering i Arktis. Riktlinje: realismen ligger hos besättningen (rapporter, förslag, fel som
märks), högst en ny order per system, inga nya vyer (undantagen: översikten, 2026-11-24, som samlar
de andra, se `docs/IDEER.md`, och världskartan i webbklienten, kaptenens ja 2026-12-22; `ui/` får den inte).

Idéer som inte är beställda: `docs/IDEER.md`. Konkreta öppna uppgifter (köra om, prova för hand,
utreda, beslut som väntar): `docs/TODO.md`. Stryk det som blir gjort där. Det som gjorts står i
`docs/ANDRINGAR.md` (nyast först: vad det betyder i spel, var det bor, vad kalibreringen visade);
varje färdigt steg är en egen fil, `docs/andringar/ÅÅÅÅ-MM-DD-namn.md` med rubriken `## ÅÅÅÅ-MM-DD – …`. En gren rör
aldrig `ANDRINGAR.md`; den som slår ihop bygger in filerna med `python3 docs/andringar/bygg.py` (`tests/test_andringar.py`
vaktar, en pull request mot main ska ha dem inbyggda). De äldre posterna står kvar i filen och rörs inte.

## Kalibrering (ändra medvetet, kör sedan provspel)
- Språngskikt 60 m, 7 dB (`Thermocline` i `environment.py`). Arktis (`ArcticProfile`):
  inget skikt, sfäriskt till 1 nm sedan cylindriskt, isstudsar 2,4 dB/nm som halveras
  vid 150 m medeldjup. Kavitationsfart `6 + djup/25` kn.
- Jagare: källnivå `137 + 1,25·fart`, under 3 kn linjärt ned till 12 dB lägre vid stopp (alla fartyg:
  `IDLE_KN`, `IDLE_DB`, bara hjälpmaskinerna); ping 230 dB; aktiv räckvidd ~4,4 nm över
  skiktet, ~2 nm under. Passivt hör den oss sällan om vi inte kaviterar.
- Egen ubåt: turbin 128 dB, smygmotor 112, reaktorpumpar 120 (går alltid när
  reaktorn är i drift). Vi hör jagaren på ~5–6 nm under skiktet i 5 kn.
- TMA: svaga antaganden (fart σ 30 kn, avstånd log-normal kring 6 nm), 30 min
  fönster, kvalitet ur σ_r/r (10/25/50 %), fart > 35 kn ⇒ dålig. Målmanöver vid
  chi² > 4 eller brytpunktstest > 15 (två raka ben före/efter 5 eller 10 min mot ett;
  raka mål ger median 2, max ~12). Plottlaget säger manöver högst var 5:e min per kontakt.
  Två ben i sicksack ska normalt ge god/säker lösning på ~20 min.
  Ärlig kvalitet (`tma.py`): processbrus för målets manöver q = 1 kn²/h (3 gav ofta bara osäker på
  två ben); utan nya bäringar sannolikheten τ/(τ + 10 min) att målet girat, σ 90° (en 10 min gammal
  lösning blir osäker); jagare som pingar medan vi är jagade q = 400 (inte i lugn patrull: då
  tappade plottet patrulljagaren och radion gick upp för tidigt); mål som plottet vet sicksackar
  (konvojfartyg eller två märkta girar, `Knowledge.zigzags`) q = 30 (med q = 1 var konvojlösningar
  god/säker med σ 0,02–0,1 nm men 1–3 nm fel, för låg fart); kursens σ ≥ 15/30/60° ⇒ högst
  god/osäker/dålig när målet kan gå (fart + 2σ ≥ 3 kn; med bara farten ≥ 3 kn kallades ett mål
  i 6 kn skattat till 2 kn god med okänd kurs). Brytpunktstestet räknar utan brus. Mot sanningen (ja-boten,
  övning/kuba/konvoj-kort/sundet, 8 frön): grova fel (avstånd > 50 % eller kurs > 90°) bland god/säker
  11 % ⇒ 9 %, fel > 3σ 18 % ⇒ 11 %; säkra lösningar med kurs > 90° fel 6 % ⇒ ~1 %. Efter slumpen per
  station och q för sicksack (2026-11-18): grova 6,9 % ⇒ 4,8 %, > 3σ 10,4 % ⇒ 7,9 % (konvoj-kort god
  grova 18 % ⇒ 8 %). Avståndets σ har ett golv på 0,05 nm (`RANGE_SIGMA_FLOOR_NM`, ~båtens längd): utan det
  kollapsade lösningar på patrullbåten i sundet mot oss med σ ≈ 0 och kallades säkra (sundet säker grova
  18 % ⇒ 0); alla scenarier grova 4,8 % ⇒ 3,9 %, > 3σ 7,9 % ⇒ 6,0 %. Kurstaket när målet kan gå (2026-11-21, övning/kuba/konvoj-kort/sundet/krig-kort): god grova
  6,5 % ⇒ 5,3 %, säker grova 2,5 % ⇒ 1,7 %, säker > 3σ 9,5 % ⇒ 5,1 %. Det som är kvar är mest girar de senaste minuterna som plottet inte hunnit se. Därför (2026-11-22): mål som girar ofta (q ≥ 30, sicksack eller jagare som jagar) kan ha girat
  osett de senaste 3 min (`RECENT_TURN_S`, kortat till tiden sedan senaste titt med kurs): sannolikheten lag/(lag + 7,5 min), gir 50° (1σ);
  säker bara med en färsk titt. Säkra lösningar på sicksackande mål med kurs > 3σ 28 % ⇒ 6 %; alla säkra grova 1,7 % ⇒ 1,1 %, > 3σ 5,1 % ⇒ 5,7 %.
  En lösning som inte satt sig (2026-11-23, `Knowledge._settled`) är ett steg lägre (god ⇒ osäker, säker ⇒ god): hopp > 1σ
  (`JUMP_SIGMA`, mot lösningen minst 20 s före, i deras sammanlagda σ) de senaste 2 min, eller en lucka > 3 min (`GAP_S`) i
  bäringarna som slutade för < 5 min sedan. Säkra grova 1,1 % ⇒ 0,5 % (frön 9–16: 2,4 % ⇒ 0,2 %), goda 5,8 % ⇒ 2,8 %
  (6,5 % ⇒ 4,7 %), ~10 % färre säkra.
  Ubåtar i undervattensläge (`submerged_submarine`, sonars klassning) och konvojens eskort räknas som
  sicksackande, q = 30 (2026-11-23; fartyg i grupp innan konvojen är känd, `Knowledge.grouped`, sedan 2026-11-24:
  konvoj goda grovt fel 28 % ⇒ 21 %, 24 frön; övningens bevakningsfartyg q = 10, `PATROL_MANEUVER_Q`: goda grovt fel
  3,2 % ⇒ 2,6 %, säkra 0,4 % ⇒ 0,2 %, med 30 blev torpedövningens lösning för sällan god): duell-kort goda lösningar på ubåten grovt fel 69 % ⇒ 50 %, kurs > 90° fel
  56 % ⇒ 17 %; konvojernas säkra men grovt fel lösningar på jagarna 7 ⇒ 3 (32 spel).
  Säker kräver bäringar över minst 20 min (`SURE_MIN_SPAN_S`) om inget avstånd mätts i fönstret (2026-11-24): konvojens
  fartyg kallades säkra på 0,7–1,2 nm efter 6–10 min (sant 2,8–3,7); säkra grovt fel 2,9 % ⇒ 0,4 %, > 3σ 3,6 % ⇒ 0,4 %,
  16 % färre säkra. Luckan som sänker ett steg är > 3 min (`GAP_S`, förut 10): goda grovt fel 5,2 % ⇒ 3,2 %.
  En jagare som pingar utan att jaga oss (patrull, eskort) q = 10 (`PINGER_MANEUVER_Q`, 2026-11-25): goda grovt fel
  4,7 % ⇒ 4,1 %, konvojens 10,3 % ⇒ 5,3 %; säkra 232 ⇒ 242, grovt fel 0,4 % som förut. Täckningskrav före säker gav inget.
  Varmstart (T1, 2026-12-21): plottet börjar Levenberg–Marquardt från spårets förra lösning på samma ben (framräknad
  till t_ref; inte efter en omstart, `tma_from_t`) och söker från alla sju startavstånd bara när den inte konvergerar,
  passar sämre än normaliserad chi² 2 (`WARM_MAX_FIT`) eller hamnar orimligt; brytpunktstestet börjar från lösningen.
  Ja-boten, övning/kuba/konvoj-kort/sundet/krig-kort, 16 frön: goda grovt fel 4,8 % ⇒ 4,7 %, > 3σ 5,6 % ⇒ 5,6 %; säkra
  430 ⇒ 435, grovt fel 0,7 % som förut; TMA i konvoj-kort 1,7× fortare. Plottet räknar om var 30:e s (`PLOT_INTERVAL`)
  och brytpunktstestet går med omräkningen (~9 % av TMA efter varmstarten): glesare gav för lite för att vara värt det.
  Mätskripten: `kalibrering/tma_kvalitet.py` (`GAP_S`, `SURE_MIN_SPAN_S`, `TMA_Q`, `PINGER_Q` ur miljön), `kalibrering/skott_saker.py`.
- Radion: rapporten 6 s + 4 s per femsiffergrupp (kort ~22 s); fiendens pejlnät pejlar aldrig under
  10 s, alltid över 25 s, σ = 1,5 nm · √(30 s / längd), 0,7–3 nm (`DF_*` i `enemy.py`). Radion väntar på
  djupet för ett hot inom 5 nm (`RADIO_SAFE_NM`; spaningens rapport 3 nm, `SCOUT_SAFE_NM`, där det närmaste avståndet gäller i 5 min, `SCOUT_NEAR_S`, och starka pingar räknas, `PING_RANGE_DB`; jagare och ubåtar också på dålig lösning, avståndet − 1σ, högst
  30 %, `POOR_NEAR_F`) eller en jagare/ubåt tappad de senaste 15 min (`LOST_RECENT_S`), och säger 5 min före
  stängning om rapporten ordern kräver inte är sänd (`CLOSING_WARN_S`, `radio.closing`).
- Back i maskin: broms 0,15 kn/s mot farten, backfart 8 kn (turbin) / 3 kn (smygmotor), gir ⅓ och
  djuproder 30 % akterut, omkastning 120 + 2,5·fart dB från ≥ 2 kn, kavitation akterut vid halva farten.
- Sjögången (Beaufort, `docs/system/hav.md`): havsbrus +2,5 dB per steg från 3, jagarens ping −3 dB per
  steg från 5, mastradar ×0,5 vid 4 och ×0,25 vid 6, sikt ×0,6 vid 6; sjön suger från 4 (2,4 m per meter
  våghöjd i ≤ 2 kn), tornet bryter ytan med kölen grundare än 13 m. Kuba 3, konvoj 5, övning/sundet 2.
- Provdjup 300 m, krossdjup 450 m, periskopdjup ≤ 18 m, antenndjup ≤ 30 m, torpedavfyring ≤ 100 m, ≤ 12 kn och ≤ 7° lutning
  (en skottorder i lutning väntar tills båten är rak, högst 2 min, `LEVEL_WAIT_S`). Målsökande torped: varning för
  kontakter utan lösning inom 10° från kursen eller vars bäring drar in över den under gångtiden (`_bearing_crosses`).
- Stampvinkeln (`docs/system/besattning.md`, Lutningen): rodrens del av djupändringen mot farten, ~13° i 12 kn;
  brant vinkel (jagade, torped i vattnet) 1,4× fortare djupbyte, ~19°; över 15° slammer 135 dB som en lyssnande
  jagare kan pejla, men i praktiken nästan aldrig gör: jagaren som har oss anfaller i full fart och är döv av sitt
  eget brus (handprovet 2026-12-20: 1 av 233 slammer med en lyssnande jagare hördes, median −20 dB på 1,4 nm;
  skrovknaket 0 av 1134; +10 dB hade gett 19 av 233, alla av jagare som redan anföll). Stämning, inte en risk;
  nivåerna är oförändrade.
- Egna torpeder (`weapons.py`): gyrofel σ 0,4°, 5 % blindgångare, 2 % förtidsdetonationer (inte övning eller
  kärnladdning); träff när banan går genom skrovets ellips (`HULL_M`, halva längden och bredden + 10 m). Tester
  av geometri och rapporter stänger av felen med fixturen `perfect_torpedoes`. Träff bara inom 20 m i djup
  (`DEPTH_HIT_M`: den raka går på 5 m över en ubåt på djupet, målsökarna styr i djup); alla torpeder går på grund
  mot botten > 1 m grundare än de själva (`GROUND_MARGIN_M`), armerade detonerar där. Detonation mer än 30 s och
  en fjärdedel av gångtiden före beräknad tid: torpedrummet säger `torp.run.early`, inte träff.
  Provskjutningen: `ytskott.py` (ytläge, stilla mål), `skott_saker.py` (säkra lösningar i scenarierna).
  Långvåg med flytkabeln ≤ 50 m och ≤ 5 kn, 5 min; hel med två av mörker, ≤ 3 kn och ≤ 40 m.
- Vaken (`docs/system/hav.md`, Is): `vak` i fart (> 1,8 kn) saktar till 1,5 kn över råken (`VAK_MEASURE_KN`), back 2 kn
  till mitten när isekolodet ser slutet (`VAK_BACK_KN`, omkastningen under 2 kn); > 250 m stopp där vi är; nyis kortare
  än båten (120 m) inte värd att backa till; kaptenens back under mätningen behåller vaken.
- Clyde: Polarisbåten 130 + 2·fart dB i ytläge; bandet 10 min med SE ≥ 8 dB (`stations/recording.py`; sonar skär
  av målet med förhåll ur plottets lösning i 5 kn eller strax under kavitationsfarten, `_intercept`; plottet föreslår
  inga ben på bandets mål; clyde-in ja-boten 9 ⇒ 12 av 16);
  fyrfix σ 0,1 (två) / 0,2 (en); moln ≥ 0,6 stänger stjärnfixen. Firth-bottnen i ett rutnät 0,05 nm.
- Omladdning: två slammer à 145 dB (torpeden in, bakluckan stängs); på smygmotorn eller jagade laddar
  minören försiktigt, 8 min i stället för 5 och −12 dB. Jagaren hör slammret ~1,5 nm över skiktet i 5 kn.
- Jakten (`docs/system/besattning.md`): maskins sprint 220 m, godtar beordrat 180–290 m; smygmotor tidigast
  10 min efter senaste jakttecknet; sonars undanmanöver uppåt bara till skiktet + 60 m; undervattenstelefonen
  och "mycket starka" 2, 4, 8 … högst 30 min emellan; skenmål högst var 20:e min; nära pingare (≥ 142 dB)
  1,5°/s, högst 60°, okända 0,4°/s plus pingarens egen skattade drift (`rate`, framräknad högst 30 s), två pingare i grinden skiljs på styrkan; ingen botten föreslås när de har oss (`_settle_proposal`, 2026-12-22), utom vid ett vrak: inte där när skarpa laddningar fallit nära de senaste 5 min, och inte igen under jakten på 30 min efter att de bombat oss på botten (`SETTLE_AFTER_BOMBED_S`). Radarvarnaren
  upprepar en fartygsradar efter 30 min (eller ny styrka, > 15° i bäring). Ytläge sedda i krig: kanoner från 4,5 nm, de första 90 s
  missar (`GUN_*` i `enemy.py`).
- Tystnad i båten: jagade och på smygmotorn eller ≤ 6 kn (`OfficerStation._hush_watch`, hävs efter 60 s).
  Skrovknak 132 dB var 25:e m vid djupändring > 1 m/s under 80 m (rodren i ≳ 6 kn); maskin säger det under jakt.
- Trådstyrd 53-62T (försök): 35 kn, 7 nm, tråd 5,5 nm; styrs var 20:e s, målsökaren släpps 0,6 nm från
  målet; tråden av efter 15 s över 12 kn, gir > 90° från kursen vid skottet, ~1 %/min av sig själv. Medan tråden
  lever säger torpedrummet nej till förslag om gir > 90°, fart > 12 kn och anfall (inte jagade eller torpedlarm).
- Torpedrummets frågor (`docs/system/besattning.md`, 2026-11-23): fredstid (ordern säger inte krig, inte angripna
  skarpt) ⇒ en fråga före skarpt skott, och första sänkta fienden avslutar (`PeaceBroken`); rak torped med gångtid
  > 5 min (`LONG_RUN_S`) ⇒ en fråga och förslag om `anfall S-x` (inte under jakt); träffpunkt innanför
  armeringssträckan ⇒ en fråga, också salva. Omladdning föreslås 60 s efter skottet (inte under jakt) och genast
  när ett skott nekas; minören föreslår en 53-62T när ingen tub har en. Framme i skjutläget djupare än 100 m ⇒
  navigatören föreslår `fart 3, djup 90`.
- Döda sektorn (alla scenarier sedan 2026-11-23, `OwnShip.baffle_deg` 30°): 12 dB + 1,5 dB/kn över 4 kn, högst 25; sonar
  föreslår `kurs ±60°, fart 4` efter 10 min rakt i ≥ 6 kn (20, 40 efter tomma lyssningar; inte när navigatören styr, vid "kurs mot …" eller mot kortets land), och en gir
  som lägger en nyss tappad kontakt tvärs när den ligger akterut (`sonar.suggest.astern_lost`, en gång per tappning). Skuggaren 1,6–1,9 nm akterut, märker vår fart med 90 s
  eftersläpning, anfaller 12–16 min efter överlämnandet.
- Fiendens torped Mk 37: 26 kn, 5 nm, 145 dB, söker passivt i 40° och aktivt inom 0,4 nm och ±50 m i höjd;
  skenmålet 135 dB och bubbelekot starkare än skrovet; en träff är förlusten. Vi går 28 kn på turbinen.
  Tappad i döda sektorn gäller torpedlarmet 12 min från första bäringen (`TORPEDO_RUN_S`); tystnad där vi hör
  också, om det var före 75 % av den tiden (`RUNNING_FRACTION`, duell-kort ja-boten förlorade 5 ⇒ 3).
- Skadekontrollen (`sim/damage.py`, `docs/system/besattning.md`): läcka k·√(1 + djup/10) t/min (packbox 0,08, rör 0,18,
  svetsfog 0,30, spricka 0,50 och 30 % kvar), tätas på 120–600 s · (1 + djup/400); avdelning 25–40 t, utrymd halvfull;
  länspumpar 1 t/min vid ytan, linjärt mot 0 vid 500 m (minst 25 %), 124 dB, står i tystnad till 8 t; reparation
  1200 s, slag var 40:e s 130 dB, tyst halva takten; provdjup 300·min(1, 0,5 + 0,5·skrov); fastnat roder < 0,35, 90 s;
  lager 20/30 min i ≥ 24 kn, kavitation 15/30 min, packbox 10/20 min under 95 % av provdjupet.
- Trim (`sim/trim.py`): kompression 1 t/100 m, skiktet bär 3 t, smältvatten 1 t, torped netto 0,6 t förut,
  rodren 0,8·v² t (högst 10), drift 0,03 m/s per ton, styrningen borta vid 2 t, pumpar 1 t/min och 121 dB.
  Ny djuporder i ≤ 2 kn och uppstigning till ytan görs med barlasten (trimmen spelar ingen roll).
- Scenariernas och systemens siffror (botar, frön, utfall) står i `kalibrering/README.md` under
  Siffrorna. `uv run python kalibrering/kontroll.py` jämför passiva boten och ja-boten med
  `kalibrering/baslinje.json` (8 frön, 16 i Clyde, Clyde-in, konvoj, konvoj-kort och krig-kort; utfall per frö
  och baslinjens commit, `--spara` efter en medveten ändring); `kalibrering/fingeravtryck.py` visar att en
  omstrukturering inte ändrar spelet (samma frö ⇒ samma rapporter).

## Arbetssätt
- Bygg i steg och **committa efter varje steg** (användaren vill det). Vid större
  nya delar: föreslå struktur och invänta ok.
- Nytt system ⇒ tester i `tests/`. Statistiska påståenden (TMA, sonar) testas över
  flera seeds, inte ett enda lyckat frö.
- Testerna körs parallellt (pytest-xdist, `-n auto` i pyproject; `-n0` för seriellt). Ett test som
  tar mer än ~1 s (hela spel, flera frön, uppvärmning, gränssnitt) märks `@pytest.mark.slow` och körs
  bara med `--slow` (`tests/conftest.py`); ett långsamt test som rör gränssnittet får också markören `ui` (sätts
  av conftest). Kör `uv run python tests/valj.py` före varje commit: de snabba testerna för all kod, de långsamma
  gränssnittstesterna när `ui/`/`web/` ändrats, fingeravtrycket när `sim/` ändrats (mot utgångsläget, räknat en
  gång per commit i `.fingeravtryck/`) och de långsamma spelen bara om det skiljer sig, nätets tester, de ändrade
  testfilerna, och allt vid ändrade beroenden; bara dokumentation kör inget. `--slow` före större steg (nya
  system, kalibrering). Webben publiceras först när CI:s tester gått igenom (`pages.yml` efter `tester.yml`). GitHub Actions (`.github/workflows/tester.yml`) kör alla
  testerna (`--slow`, i sex jobb delade efter uppmätt tid; tiderna förnyas av sig själva ur de senaste körningarnas bevis, nattens
  alltid med, och `tests/tider.json` är reserven; dela
  tester över ~2 min per frö om kraven går att dela) vid push till main, pull request, varje natt (03.00 UTC, main) och manuellt (`workflow_dispatch`); uv:s cache och
  Python cachas (`setup-uv`: `cache-dependency-glob: uv.lock`, `cache-python`); ändringar som
  bara rör `.md` och `docs/` kör inget. `.github/workflows/kalibrering.yml` kör `kontroll.py` mot baslinjen varje
  söndag och för hand och misslyckas när något flyttat (efter en medveten ändring: `--spara` lokalt och committa). Repot är offentligt sedan 2026-11-21 (minuterna är
  gratis). `setup-uv` har inga flyttande huvudtaggar: exakt version (`@v10.3.3`); övriga actions på huvudversion. Scenariotestet hoppar över de korta
  varianternas uppvärmning utan `--slow`.
- Världspatrullens mätning (`kalibrering/varld.py`) kan köras i GitHub Actions: `kalibrering/matning_ci.py` med samma
  argument gör en commit av arbetsträdet som det är (också ocommittat; grenen, indexet och stashen rörs inte), pushar
  den till en gren `matning/<namn>` (`.github/workflows/matning.yml`, ett frö per jobb, `varld.py ihop` slår ihop till
  samma rapport som lokalt), väntar, hämtar
  rapporten med git (jobbet lägger den som en commit överst på mätgrenen, `kalibrering/ci_rapport.py`, och skriver den i loggen: en molnsession når
  inte artefakterna), sparar den i `.matning/` och tar bort grenen (`behåll=1`: den ligger kvar, `hämta <namn>` senare). `matning_ci.py kontroll` kör `kontroll.py` så. Grenarna
  `matning/*` får pushas för det; aldrig main. Commiten blir offentlig: av ospårade filer kommer bara spelets slag i spelets
  kataloger med (`sim/`, `ui/`, `tests/`, `kalibrering/`, `server/`, `web/`; `.py`, `.json`, `.md` …), aldrig sådant som liknar en hemlighet (`.env`, nycklar; `.gitignore` har dem) eller
  inbäddade repon (`matning_ci.split_untracked`). Ctrl-C, SIGTERM och SIGHUP stoppar körningen och tar bort grenen.
  `matning.yml` kör bara mätningarna (testerna har sitt eget flöde, fingeravtrycket körs lokalt):
  Linux och Mac skiljer sig i sista decimalen, så jämför mätningar gjorda på samma ställe.
- **Testerna i Actions så mycket som möjligt** (beslutat 2026-12-19): `uv run python tests/ci.py` gör en
  commit av arbetsträdet på samma sätt, pushar den till `test/<din gren>-<arbetsträdets fyra tecken>` (eller `namn=`), startar `tester.yml`, väntar, skriver vad som
  hoppades över och de jobb och tester som föll (samma väg som mätrapporten, jobbet `rapport`) och tar bort
  grenen (`behåll=1`: den ligger kvar). Samma arbetsträd och gren igen avbryter den gamla körningen. `test/*` får pushas för det; Pages publicerar bara
  efter main. Lokalt körs bara det som måste köras på
  Macen: fingeravtrycket (`kalibrering/fingeravtryck.py` eller `tests/valj.py`, som också kör de snabba testerna)
  och `kontroll.py`; de långsamma testerna och klientens tester går i Actions. Före commit: fingeravtrycket lokalt och
  `tests/ci.py` gröna.
  - **Bara det som behövs** (TK3, `tests/urval.py`): ett test hoppas över när ett bevis från de tre senaste dygnen har det grönt med samma kod,
    data och beroenden (`tests/beroenden.py`: importerna ur källan, filerna det läste när det kördes). Startar det en process är beroendet
    oklart, och då körs det alltid. `hela=1` kör allt. `fallna=<körning>` kör bara det som inte var grönt där och är **ingen hel svit**: kör
    `tests/ci.py` utan den före commiten.
  - **Allt körs alltid** vid push till main, på pull requests, på natten och i utläggningens slutprov (`alla=1`, uppdragen i alla tre
    webbläsarna). `urval.far_valja` är enda platsen för regeln, och jobbet `bevis` prövar den en gång till: rött om något hoppats över där,
    om ett test varken körts eller hoppats över med rätta, eller om en del saknas. Ändra den aldrig utan `tests/test_urval.py`.
  - **Flera grenar** (TK2, `tests/ko.py`): kön på grenen `test/ko` slår ihop grenarna som väntar och kör en svit; faller den delas gruppen och
    bara det som föll körs om, tills den skyldiga är funnen. Vad som händer när en session dör står i filen.
  - **Utläggningen går först:** `ci.py` och `ko.py` väntar på en push till main och ett slutprov, och viker om dess jobb står kvar i kö. Kontot har
    högst 20 jobb samtidigt (GitHubs Free, mätt 2026-12-24), och en hel svit är 14.
- Bildjämförelsen av klienten (`web/client/bilder/`, `web/README.md`): `npm run bilder` i `web/client` (också `tests/valj.py`
  när klientens utseende ändrats) jämför menyn och varje vy med referensbilderna och skriver en rapport med före, efter
  och skillnad; efter en medveten ändring `npm run bilder:uppdatera` och referenserna med i commiten.
- Buggjakt efter en ändring (`kalibrering/README.md`, Buggjakt): `kontroll.py` säger vad som flyttat och vilka
  frön; `skillnad.py scenario frö --mot <commit>` visar första rapporten som skiljer (sparar timmar av spårande);
  `skytt.py ja|skjut|lyssna alla` kör botarna med oraklet (larm mot sanningen: grund utan varning, tjat, låg
  fart kvar, säker men fel …) och skriver JSON-loggar som `sok.py` söker i. Nytt fel hittat för hand ⇒ nytt larm
  i `orakel.py`.
- Provköraren för haven (`skytt.py haven`, VK1): världens hav och passen med epoken, botarna ja, nej, passiv, slump och borta,
  och reglerna i `orakel.HavsOrakel` (råd som vänds eller drar åt var sitt håll, stilla, uppdraget oense, fara utan råd …). Kör den
  efter en ändring av råden, uppdragen eller haven (`matning_ci.py haven`, ~3 min i Actions); `provkorare.yml` kör den på pull
  requests som rör `sim/` och fullt varje natt. Ett rättat fynd: stryk raden i `skytt.KNOWN`. `uppdrag=<slag>` jämför förlusterna med
  uppdraget och utan, `mot=<commit>` spelar en äldre commit med dagens regler.
- Verifiera spelkänslan med en huvudlös genomspelning: skapa `Game`, prenumerera
  på `ReportDelivered`, skriv ut rapporter, kör `g.tick()` i en loop (gärna med
  en bot som svarar `ja` på förslag). Tillfälliga skript i scratchpad; botar som ger siffrorna ligger i
  `kalibrering/` (siffrorna i dess README) och uppdateras där.
- Gränssnittet kan provköras med `App.run_test()` och `save_screenshot()`.
- Sanningsloggen (`logs/truth-*.log`) visar exakta positioner, fiendens tillstånd
  och datum – använd den för felsökning.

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
