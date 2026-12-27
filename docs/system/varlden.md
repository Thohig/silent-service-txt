# Världen: var delarna bor och reglerna för dem

Flyttat ur CLAUDE.md (2026-12-24). Hur systemen fungerar i spel och deras siffror står i `scenarier.md`, servern i `docs/SERVER.md`.
Planerna den byggdes efter ligger i `docs/historik/`. Uppdatera här när en del flyttar eller får en ny regel.

## Besluten som gäller
Tagna av kaptenen när världen planerades (2026-12-17 till 2026-12-22); skälen står i `docs/historik/` (`PLAN_VARLDEN_D3.md` § 2, `PLAN_EN_VARLD.md`).
- **Båten sparas, men inga meriter:** skrovet, läget, skadorna, torpederna och den pågående patrullen. Ingen topplista och ingen karriär.
- **Ingen egen värld utan server.** Högst 10× när flera båtar är i havet (`SHARED_SCALE_CAP`).
- **Scenarierna är parkerade och oförändrade:** kalibreringen vilar på dem. Varje slags möte ska kunna hända i världen, med världens egna spridare och aldrig
  med scenariernas manus.
- **Ett hav byggs om på världens dag** bara när ingen varit där på 8 h och det ligger minst 12 h efter.
- **Världskartan i menyn** är öppen för alla: båtarnas namn och hav, aldrig läget.
- **Ett pass spelas** när kaptenen själv begärt resan; skickar staben båten räknas det ut, så att ett pass aldrig blir en påtvingad förlust.

## Skådeplatsen, havsområdena och epoken
- **Krigsskådeplatsen** (`sim/theatre.py`, sanning, krigspatrullen `krig`): en spawner som lägger ut en
  uppgift i taget (`anfall`, `spaning`, `foto`) och skriver stabens telegram när radion tar emot det
  (`Scenario.theatre`, `radiogram.RadioMessage`). Flaggan `tasks` byter `Knowledge.order_tasks` under spelet
  (`TasksOrdered`); utvägen gäller först efter hemkallelsen (`Scenario.escape_task`, `Game.recalled`,
  `EscapeGoal.requires_flag`); `World.open_ended` håller spelet igång när allt är sänkt. Ny uppgiftstyp = ny
  gren i `Theatre` (läggs ut, telegram, avgörande); `Game` ändras inte.
- **Världen, lokalt** (M3, `docs/historik/PLAN_VARLDEN_D3.md`, scenariot `karibien`): havsområdet är en klass (`sim/area.py`:
  `AreaDef` med plats, hav, trafik och flyg; `Calendar`, det som rör sig, dragen ur fröet en gång; `Readiness`,
  fiendens beredskap). `sim/campaign.py` (`WorldTheatre`, underklass till `Theatre`) lägger ut konvojer, styrkor och
  ankarplatsens fartyg efter kalendern, ger varje båt order för sig (`Assignment`) och låter beredskapen styra
  patrullerna, flyget och jaktgrupperna. Flera båtar: `scenario.varld.world_patrol_room` (servern
  öppnar haven med den, `server/omrade.py`; den står inte i `ROOMS`).
  `krig` bygger sitt hav ur `area.KARIBIEN_KRIG`. Firth of Clyde är ett område (`area.CLYDE`, 7.1: fast kort, i fred,
  Polarisbåtarna i kalendern) som scenarierna `clyde` och världen `clyde-varld` (`varld.WORLD_SCENARIOS`, för mätningarna; på servern och i menyn heter havet `clyde`)
  bygger sitt hav ur. Barents (7.2) är två områden: `area.KOLA` (Kolafjorden, `ovning`) och `area.NORD3` (packisen,
  `arktis`, `duell`, och världen `barents-varld`: under isen styr beredskapen jaktubåtarna, inga jagare eller flyg).
  Norska havet (7.4) är `area.NORSKA` (världen `norska-varld`, i krig), med svansens hav (`area.NORSKA_SVANSEN`) i mitten.
- **Epoken** (7.8, `sim/epok.py`, `World.epoch`, bara haven på servern): alla haven börjar när
  världen gör det (W 0: 21 oktober 19.00 UTC, i fred; lokal klocka `local_time`), sedan krisen dag för dag (E3, `sim/krisdagar.py`) till överenskommelsen
  den 28 (läget `avtal`, `LAGEN`), eller kriget, som spelarna tippar (`tips`: aldrig på ett enda skott) eller som kommer av en händelse ingen av dem styr (UT7, `sim/utbrottet.py`: ödet `plan` ur världens nummer och `WorldState.secret`, som aldrig får gå ut, `WAR_ODDS` per dag, varningarna), och slutet (`end_at`). Överenskommelsen når alla på en gång, kriget den som har antennen eller flytkabeln uppe, de andra nästa sambandstid (`WorldTheatre.urgent`). `World.epoch` är None i scenarierna: allt nytt i
  epoken villkoras med det. Omstarten av ett slutat hav bor i `server/omrade.py` (`Area._ending`, `RESTART_AFTER_S`).
- **Kamraterna och tiden** (KM1, KM4): `sim/kamrater.py` (stabens nyheter om de andra båtarna, bara det staben kan veta; bara båtnamnen) och
  `sim/taktfragan.py` (`Room.tempo`: varför havet går långsammare eller fortare än kaptenen valt, och frågan om fortare tid; orden når rummet, aldrig båten).
- **Slutet** (SF1): `sim/facit.py` (sanning) antecknar vem som fann, sköt på och träffade varje båt (`note`, `found`, i `World.mission["facit"]`) och skriver
  slutrapportens `summary["facit"]` (`build`, bara i `Game._end`; `Knowledge` når det aldrig). Aldrig id:n, bäringar eller var någon annan är nu. Nytt
  vapen, ny sensor eller nytt utfall: anteckna där det händer och ge det ord i `facit.py`. Klienten: `vyer/slutet.ts`. En ny båt efter slutet: `server/nybat.py`. Den som var borta får slutet i menyn, också när
  hela världen slutade (VS1, `Area._world_ends`, `docs/SERVER.md`).
- **Den gemensamma världen** (V1, `docs/historik/PLAN_EN_VARLD.md`): lobbyn äger läget (`server/varldslaget.py`, `varldslaget.json`), haven rapporterar
  (ramen `v`, `Area.world_up`) och lyder (`varlden`, `Area.world_state` → `Room.world_state` → `WorldTheatre.world_state`). En epok är då
  ledd (`Epoch.led`) och byter aldrig läge själv. Ett datum (V2): ett hav som legat stilla byggs om på världens dag när det
  öppnas, om det är minst 12 h efter och ingen kapten varit där på 8 h (`Area._behind`, `_rebuild`, `inpassering.rebuilt`; nytt som ska följa med båten: `condition` och `fit`), det
  främsta havet går högst 10× när minst två spelare är med i världen (`WorldState.pace`), och varje hav har tolv egna båtnamn (`ownship.home_names`). `Area(world=None)` är ett hav för sig (testerna).

## Servern och platserna
- **Haven öppnas direkt** (H2): en ny båt börjar i det hav staben väljer (UT9; `server/omrade.py` `WORLD_AREAS`: karibien, clyde, nord3,
  norska), en båt per spelare i hela världen (`app.Server._elsewhere`, `lamna`). Hamnen (`kola`, 7.6) och provturen är verkstad:
  kola öppnas bara med `K114_HAMNEN=1` på en lokal server (aldrig på den riktiga), menyn visar den bara med `?utveckling=1` mot en
  sådan. Ingen övning och inget ensamspel i menyn. Rundturen (`stations/harbor_officer.py`), manöverprovet
  (`stations/maneuver_trial.py`) och det första uppdraget erbjuds av starpom ombord, en gång per spelare (klienten minns, `erbjud`).
- **Spelarnas text** (SP1, `docs/SERVER.md` § 3): journalen har orderna bara så långt bak som den äldsta kopian (`Area._forget_text`), arkivet
  har ingen text (`sparande.without_text`), händelseloggen gallras efter 30 dygn. Inget nytt som en kapten skriver sparas utan att det står där.
- **Staben väljer havet, aldrig spelaren** (IN1 och UT9, `server/intradet.py`: alla regler och konstanter): menyns "Gå in i världen". Menyn visar,
  `Server._staff_sends` avgör, och det klienten ber om (`area`, `forslag`) ger bara beskedet `bytt`. Lika bra hav turas om efter hur många uppdrag staben har där
  (`Turns`, `turordning.json`). Den som har en båt ute kommer till den. Proven väljer hav med `--valj-hav` (`Server(choose_sea=True)`), aldrig på den riktiga
  servern. Ny regel eller ändrat antal uppdrag: kör `kalibrering/intradet_fordelning.py`. Ett nytt skäl att stänga ett hav för en spelare: in i `Server._shut` och klientens `stangdaHav` (`meny.ts`), bara där.
  Det enda undantaget är koden från en kamrat (BK1, nedan).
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
  I Clyde (`entry.FIRM`) går `start_clear_nm` före avståndet till de andra båtarna, och en patrullbåt som ingen kan märka eller har i uppdrag får gå hem (`undan.make_way`).

## Uppdragen och båtarna i dem
- **Uppläggen** (9.1, `sim/scenario/varldsupplagg.py`): ett scenarios styrkor runt en båt i världen, med scenariernas byggare
  (ändra dem inte utan fingeravtrycket): `possible`, `refusal`, `lay_out`. En rörelse med `Task.setup` och `Task.boat`, som staben
  bara ger den båten. Nytt upplägg = ny `Setup` i `SETUPS`.
- **Stabens uppdrag** (9.2, `sim/uppdrag.py`, `TaskingMixin` i `WorldTheatre`, bara med `World.epoch`): `_pick` väljer (kalendern,
  ett upplägg, "följ", "bevakning"), aldrig samma mål åt två; inget anfall ur kalendern, på en annan båts rapport eller som huvudroll i ett
  gemensamt uppdrag när staben inte vet var båten är (`OWN_KNOWN_NM`, `_astray`), och en gammal order i kön
  byts när den hörs (`WorldTheatre._stale`, `_order_due`); ordern vid inträdet, `begär uppdrag` och takten (`_pace`: trafik mot
  den som inget hör). Mät med `varld.py takt`. Vilar båten står fristen still för uppdrag som bara gäller henne, annars är målet borta när
  hon väcks (`sim/vilan.py`, `PAUSED`): ett nytt slag av uppdrag väljer sida där.
  Posten (`bevakning`) och avledningen är klara när besättningen säger det (radions `_note_post`, `mission["posts_done"]`, `uppdrag.post_done`): staben räknar
  aldrig på båtens sanna läge där, för då var de oense i upp till 20 minuter.
  Karibiens egna (9.3): `frakt`, `linjen`, `jagad`; ombord `stations/freighter.py`, mät med `kalibrering/karibiens_uppdrag.py`.
  Clydes egna (9.4): `inspelning`, `fyrar`; ombord `stations/navigation/staff_tasks.py` (väntläget), mät med `kalibrering/clydes_uppdrag.py`.
  Barents eget (9.5): `råken` (`sim/isuppdrag.py`); ombord `stations/navigation/ice_task.py` (`sök råk`), mät med `kalibrering/barents_uppdrag.py`.
  Norska havets egna (9.6, `sim/norska.py`): `svansen`, `duell`, `övningsduell` (två kaptener, `Task.rival`, övningstorpeder: `torpedo_room/drill.py`); ombord `stations/tail.py`,
  `stations/duel.py`; rätt ubåt avgörs ombord och hos staben av samma funktion (`sim/duellen.py`), mät med `kalibrering/norska_uppdrag.py`.
- **Kön efter vilan** (`Sea._drop_stale`, `STALE_WORDS` i `sim/sea.py`): det som låg i rapportkön mer än en minut när båten väcks sägs inte, om det är ett råd, ett
  kvitto eller något om världen utanför (allt från sonar, plottet, bryggan, periskopet och radarvarnaren). Kvar är det som är sant också efteråt: telegrammen, det som sägs en gång
  (också brytningsljudet) och båtens eget ("tub 7 laddad"), för båten stod still i tiden. Rådet läggs tillbaka (`Game._put_back`). Sägs något av det bara en
  gång och är sant också efteråt: lägg typen i `STILL_TRUE`. `kalibrering/overgangar.py` larmar annars (`gammal_rad`; dess `ONCE` är undantagen).
- **Det första uppdraget** (FU1, `sim/forsta.py`; ombord `stations/first_mission.py`): ett ensamt fartyg (under isen råken) åt en ny kapten, med
  starpom som säger varför i varje steg. På kaptenens ja, ordet `första uppdraget`, eller när han inte svarat på en minut (FT3, inte under isen); frågan kommer före rundturen (under isen sist),
  och ordern åtta sekunder efter ja (`passage.FIRST_ORDERS_S`), som första telegram. Mät med `kalibrering/forsta_uppdraget.py`.
- **Medbåtarna** (M10.2, `sim/medbatar.py`, `server/medbatar.py`): datorstyrda båtar (`sim/botkapten/`) när kaptenerna är få. `World.mission["staff_boats"]`
  säger vilka (`is_staff`, `players`): kod som räknar eller väljer bland spelarnas båtar tar `players(world)`, aldrig `world.boats`. De är aldrig
  kaptener i menyn, hälsan eller statistiken, och har egna platser efter kaptenernas `BOATS` (`omrade.staff_place`, `Area.captains_seats`: det som väljer plats åt en kapten går bara där). `K114_MEDBATAR=0` stänger av dem. Mät med
  `varld.py takt … medbatar=0,3` (`kalibrering/medbatar.py`).
- **Gemensamma uppdrag** (KM2, `sim/samarbete.py`, `CoopMixin`; ombord `stations/radio/coop.py`): staben frågar två båtar (`staben ja|nej`), rollerna,
  och vad som händer när en går bort. Bara här får två båtar ha samma mål (`mates`). Mät med `kalibrering/samarbete.py`.
- **Bjud in en kamrat** (BK1, `server/inbjudan.py`: koden, tiderna, platsen som hålls, mötet; klienten `kamrat.ts`; `docs/SERVER.md` *Bjud in en kamrat*). I havet är det fyra
  saker, alla i journalen (`kalibrering/spela_upp.py` spelar upp dem): `Room.beside` (den nya båten går in bredvid den som bjöd in: `entry.place_beside`, `BESIDE_NM` 8–15
  sjömil), `Room.pair` (de två är ett par) och `Room.ask_area` (kamraten i ett annat hav begär ordern hit)
  och `Room.comrade_word` (stabens ord till kamraten genast på långvåg, `paret.COMRADE_WORDS`: den som bjöd in är inte klar än, kommer inte, eller väntar i sitt hav). Kraven vid inträdet går före närheten: fienden, jaktubåtarna, de
  andra båtarna, djupet och platsen där hans förra båt slutade; mot den som bjöd in gäller 8 sjömil i stället för havets `apart_nm`. I Clyde och Barents, där båtarna ligger
  tätare än så, bara kring inträdesplatserna. Platsen säger kamraten aldrig: menyn har båtens namn och havet, ordern namnet, och läget kommer med stabens första ord till paret.
- **Paret** (BK2, `sim/paret.py`, `CompanyMixin`; frågan ombord i `stations/radio/coop.py`): två kaptener som valt att segla ihop. Reglerna står i
  `scenarier.md`. **Gränssnittet**, som servern (BK1) anropar mellan två steg i havet, genom `net.Room`:
  - `paret.sail_together(theatre, world, host, guest, new=())`: para ihop två båtar som är inne i samma hav (id:n; för den som just kommit efter `Sea.wake`).
    `new`: de vars kapten är ny. Svaret är None, eller varför det inte går, och då är inget ändrat: "samma båt", "inte inne", "medbåt",
    "redan i ett par", "på väg bort", "inte i det här havet" (passen, och hamnen som inte har någon stab: `theatre` None) (`REFUSALS`). "På väg bort" kan bero på en
    skada som båten inte sagt något om: visa den andra kaptenen bara att det inte går just nu.
  - `theatre.part_ways(world, boat_id)`: bryt paret. Falskt om båten inte är i något. Ett uppdrag som pågår får de slutföra.
  - `theatre.together(world, boat_id)`: läget som en `dict` (`med`, `skede`, `vantar_pa`, `uppdrag`, `uppdragen`, `losta`, `sedan`, `slut`, `skal`), None om båten aldrig
    varit i ett par. Bara namn och ord, aldrig ett id eller ett läge. `uppdrag` är None tills båten själv hört sin order: konvojen finns bara
    i krig, och den som ligger djupt har kanske inte hört om kriget. `skal` (varför det tog slut) är för servern: visa det aldrig för den andra kaptenen.
  - Paret bor i `WorldTheatre.companies` och sparas med havet. En båt som omplaceras lämnar paret. När havet byggs om på världens dag (bara när ingen är
    inne) följer det inte med.
- **Signalerna** (KM3, `sim/signaler.py`: orden, staben `SignalsMixin`, lampans räckvidd; ombord `stations/radio/signals.py` och bryggans lampa
  `stations/lamp.py`): färdiga ord, aldrig fri text mellan spelare. Lampans namn ligger i `ContactTrack.comrade`. Knapparna: `vyer/signalknappar.ts`.
- **Vad en rapport leder till** (RA1, RA2, `sim/svaret.py`, `AnswerMixin`; ombord `stations/radio/confirm.py`): en annan båt skickas, eller staben ber om
  bekräftelse. Bara ur det som sänts (`Task.origin`), aldrig ur sanningen. Högst en följd per rapport: allt som svarar på en rapport frågar `sim/foljder.py`. Mät med `kalibrering/rapporterna.py`.
- **Rapporternas följder** (RA3, RA4): högst en per rapport (`sim/foljder.py`, `taken` och `note`: allt nytt som svarar på en rapport frågar där).
  `sim/lagesbilden.py` (flera båtars rapporter blir ett område på allas sjökort, `lagesomrade.py`), `sim/bevis.py` (bilder och band rör beredskapen och
  Radio Moskva; de tippar aldrig kriget, bara skjuter upp det). Mät med `kalibrering/krislaget.py`.
- **Pejlplatsen** (RA5, `sim/pejlplatsen.py`: regeln, delad): sändningar från samma plats. Fienden räknar sina fix (`WorldTheatre._spot`),
  radiomannen våra sändningar (`stations/radio/spot.py`: varningen, frågan, varför de kom); de två möts aldrig. Mät med `kalibrering/sandningar.py`.

## Vägen mellan haven
- **Överfarten** (7.7, `docs/system/scenarier.md`): vägen mellan världens områden står i `sim/overfart.py` (`LEGS`), stabens order i
  `campaign.WorldTheatre` (`Assignment.transfer`), order och frågan i passet i `stations/passage.py`, packningen (rena
  JSON-värden) i `scenario/inpassering.py`, och båtarna på väg i `server/overfarter.py`. Bara i `World.separate`. Nytt som ska
  följa med båten: `pack` och `fit`. Patrullens logg går vid sidan om: `bring_log`, `without_log`.
- **De spelade passen** (V4, `sim/passteatern.py`, `scenario/passen.py`): `bjorno` och `giuk` är områden på vägen, aldrig mål (`overfart.PASS_LEGS`,
  `PASS_AREAS`; `LEGS`, `next_step` och `ONWARD` känner dem inte). Passet spelas när kaptenen begärt resan (`Assignment.requested`), annars, och när det
  är fullt, räknas det ut (`resolve`, `past`). Servern har två listor: `omrade.all_areas()` (allt lobbyn kan öppna) och `world_areas()` (det som går
  att välja); `boats_of(key)` är 4 i passen. Nytt som letar efter en spelares båt tar `all_areas`. Mät med `kalibrering/passet.py`, minnet med `pass_minne.py`.
