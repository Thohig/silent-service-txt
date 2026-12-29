# Scenariernas system

Flyttat ur CLAUDE.md (2026-11-18). Arbetsreglerna står kvar där; här är hur systemen
fungerar och deras siffror. Uppdatera här när systemet ändras.

**Scenarierna** bor i `sim/scenario/`, en modul var; hur de registreras och startas står i `arkitektur.md`. Spelarna möter dem inte:
de körs i verkstaden, i klientens utvecklingsläge (`?utveckling=1`) och i mätningarna. Spelarna är i **världen**, som är samma byggstenar i fyra hav:

- *Havet* är en `AreaDef` i `sim/area.py`; `scenario/varld.py` bygger världen i det (`build_world`, `world_patrol_room`), och
  `scenario/varldsupplagg.py` lägger ut scenariernas styrkor där.
- *Skådeplatsen* `WorldTheatre` (`sim/campaign.py`, över `theatre.Theatre`) är fienden och staben: kalendern, beredskapen, jaktgrupperna,
  uppdragen och telegrammen. Passen har `PassTheatre` (`sim/passteatern.py`).
- *Stabens delar* är mixiner i skådeplatsen, en modul var: uppdragen `uppdrag.py` (som ärver `isuppdrag.py`, `forsta.py`, `norska.py`,
  `samarbete.py`, `signaler.py`, `vilan.py` och `svaret.py`), kamraterna `kamrater.py`, lägesbilden `lagesbilden.py` och bevisen `bevis.py`.
- *Läget* (fred, kris, krig) är `World.epoch` (`sim/epok.py`, `krisdagar.py`), på servern lett av `server/varldslaget.py`.

Var resten av världen bor, och reglerna: `varlden.md`.

- **Civil trafik:** `traffic.py` (sanning). `World.spawners` skickar in nya fartyg,
  `MerchantAI` styr dem. Neutrala fartyg (`World.neutral_ships`) är inte fiender; sänks
  ett slutar spelet (`neutral_sunk`). Kunskap: `ContactTrack.civil`/`warship`; civila
  räknas inte som hot men plottas tyst för kortet. Torpedrummet (`torp.neutral`) varnar före ett skott
  med rak torped och i `skjutlösning` när ett känt handelsfartyg ligger inom 0,5 nm från en bana hela
  vägen ut (plottets lösning ≥ osäker), eller utan lösning med bäringen inom 10°; upprepad order inom
  en minut skjuter (varning, inte vägran). Med målsökande torped gäller i stället andra kända fartyg inom
  0,6 nm från målet när torpeden är framme (`_seeker_rivals`): målsökaren tar det den hör bäst. Utan lösning räknas
  bäringen: inom 10° från torpedens kurs, eller en bäring som enligt operatörens drift drar in över kursen under
  gångtiden (`_bearing_crosses`; clyde-in frö 28: en okänd kontakt 12° från banan som drog 5°/min togs efter 8 min). `skjutlösning` utan kontakt tar den enda hållna kontakten, annars hotkontakten
  med bäst lösning (närmast vid lika, `_best_target`). Torpedrummet säger ingen ny skjutlösning (`torp.ready`)
  på ett mål som våra torpeder är på väg mot.
- **Konvoj:** `convoy.py` (sanning). `Convoy` är en spawner med en ledpunkt som sicksackar efter
  `ZIGZAG_PLANS` (medelavdrift ~0) kring baskursen; `ConvoyShipAI` håller platsen (fast i baskursens
  riktning). Nödgir 50° bort från hotet, +3 kn i 15 min (sänkt fartyg, egen torped < 1,5 nm,
  detonation < 4 nm), sedan baskurs och plan igen. Typer `transport` (145 + fart dB) och `tanker` (143).
  Eskort (`EscortAI(DestroyerAI)`, `make_escorts`): skärm 2,5 nm framför och 1,5 nm åt sidorna, fast
  i baskursens riktning; ping var 20:e s; skarpa från start (`roe="lethal"`); koppel 4 nm från
  ledpunkten; en jagar i taget (`Convoy.hunter`), den andra bara om datumet ligger < 1,5 nm från
  konvojen. Konvojens brus skymmer ubåten (`masking_noise(sides=...)`). Ubåt 1 nm från konvojens väg,
  3 kn: hittas i 8 av 8 frön på 50 och 150 m, ~25 min efter start (2–4 nm), ett anfall, sedan går
  konvojen vidare och eskorten släpper. (Siffran är från Beaufort 4; sedan 2026-11-19 går konvojen i 5,
  4–6 med vädret: eskorternas ping −3 dB, deras radar och utkik mot masterna ×0,35, havsbruset +5 dB, och
  periskopdjupet kräver ~6 kn; se `docs/system/hav.md` och `kalibrering/README.md`.)
  Motanfallet (`konvoj-mot`, `_CounterattackWatch`): vaktens salva frågar torpedrummet en gång om målet;
  varnar torpedrummet i stället för ett neutralt fartyg i banan (`_neutral_warned`) byter vakten mål
  (`skip`) i stället för att upprepa (förut neutral sänkt i 2 av 24 frön, 3 och 9 min efter överlämnandet).
  Målet prövas igen efter 90 s (`COUNTER_SKIP_S`; förut aldrig, och frö 3 och 11 lämnade över utan salva).
  Ordern skrivs ut medan vakten går, så vaktjournalen säger inget om salvan; vakthavande säger vid
  överlämnandet att den är skjuten (`off.salvo_away`) eller inte (`off.no_salvo`, när tiden tar slut utan
  salva), i stället för att ordern påstår att torpederna är på väg.
- **Konvoj i plottet** (`zigzag.py`, kunskap): vid varje målmanöver sparar plottet benets sista
  lösning ≥ osäker (`ContactTrack.legs`, `turns`). Baskurs = viktad rak linje genom benlägena
  (σ läge + 0,8 nm sicksack), farten = median av benens fart längs baskursen; kvalitet ur σ och
  tak efter antal ben (2 ben ⇒ högst osäker, 3 ⇒ god). Benlängd = median av gap per kontakt.
  Gruppering: ≥ 2 icke-jagare inom 3 nm, ±30°, ±4 kn; jagare inom 5 nm är eskort. `ConvoyAssessed`
  ⇒ `Knowledge.convoy`. Konvojens girar sägs som `plot.convoy.turn`, inte `plot.maneuver`.
  Innan konvojen är känd räknas fartyg som går i grupp (`Knowledge.grouped`: minst `GROUP_MIN` 2 andra hållna
  fartyg, inte civila, ubåtar eller is, inom `GROUP_DEG` 25° i bäring hörda de senaste 5 min) som sicksackande
  (konvoj, 24 frön: goda grovt fel 28 % ⇒ 21 %). Sonar säger konvojen som en enhet (`SonarRoom._say_convoy`):
  "har tappat konvojen" och "konvojen hörs igen" alltid, "hör N av M fartyg" högst var 10:e min (`CONVOY_SAY_S`);
  fartyg utanför konvojen som förut.
  Konvojfartyg och mål med två märkta girar (`Knowledge.zigzags`) räknas med processbrus q = 30
  (`tma.ZIGZAG_MANEUVER_Q`) i stället för 1: annars blev lösningen god/säker med för litet σ och 1–3 nm
  fel när målet girat inom fönstret.
  *God kräver tio minuter* (2026-12-27, `knowledge.GOOD_MIN_SPAN_S`): bäringarna i fönstret ska spänna över minst 10 min, annars är lösningen högst
  osäker; på kortare tid kan plottet inte pröva om målet girat. Säker kräver 20 min (`SURE_MIN_SPAN_S`). Ett mätt avstånd i fönstret (periskop,
  radar, aktiv sonar) häver båda. Torpedrummets "vi har skjutlösning" (`torp.ready`) kräver god och kommer därför mer sällan; till en del kontakter aldrig.
  I krig säger torpedrummet också till om en osäker lösning på nära håll (`torp.ready_unsure`, `docs/system/besattning.md`).
  Med periskoptitt var 4:e min: baskurs inom 5° och säker efter ~10 ben; bara sonar: grov fart
  (TMA drar avståndet mot 6 nm), kvaliteten dålig/osäker.
- **Anfall** (`anfall S-x`, navigatören, `firecontrol.approach`): kurs till en punkt 1,2 nm vid sidan
  av målets väg (konvojens baskurs om ≥ osäker, annars nuvarande ben eller TMA-lösningen) där målet
  är tvärs 4 min efter att vi är framme; omräkning var 30:e s. Hinns det inte i vår fart föreslås
  lägsta fart som räcker (inom 1,5 h). I skjutläge (tvärs inom 8 min, ≤ 2,5 nm från vägen) föreslås
  fart 3. Passerat (bakom, två gånger i rad, säkert bara med baskurs eller < 3 nm) ⇒ slutar.
  Kommer ordern just när målet är tvärs (förbi tvärs men mindre än 0,3 nm, `ATTACK_PASSED_NM`, och vi ≤ 2,5 nm från vägen)
  är det skjutläget: "vi är i skjutläge, konvojen är tvärs nu" (`abeam`), utan fart 3 ("tyst medan de kommer") men med
  skjutdjupet om vi ligger för djupt, och ingen jakt ikapp i en timme med "Föreslår fart 14" (2026-12-29). Anfallet räknas då som
  pågående (`attack_pending`) i fem minuter från när målet var tvärs, alltså något kortare än efter ett vanligt skjutläge (`docs/TODO.md`).
  Torpedrummet (`_leg_warning`) varnar när gångtiden är längre än det som är kvar av benet. Samma varning
  gäller varje mål med två märkta girar (benet ur girarna, `_turn_rhythm`) och en jagare som jagar oss
  (`Knowledge.hunting`: girar hela tiden, varning vid gångtid över 2 min, `HUNTING_RUN_S`); med en rak torped
  säger den att en målsökande har större chans.
  Fyra provkörningar (periskop var 4:e min): framme i alla, närmaste passage 0,2–3,3 nm.
  Besättningen visar vägen (aldrig avfyring): navigatören (`_convoy_watch`, var 30:e s) föreslår
  `anfall S-x` när plottet har konvojen, eller ett ensamt stort fartyg med färsk lösning ≥ osäker, och
  vi ligger framför (inte jagade, inte inom 20 min efter skjutläge, var 5:e min). Vakthavande föreslår
  `periskopdjup` och sedan `periskop S-x` var 4:e min när konvojen är känd eller sonar hör stora fartyg
  (`is_big_ship`: klassning stort/transport/tank, inte civilt), utom när vi är jagade, en klassad jagare
  är < 3 nm enligt plottet eller radarn varit mycket stark senaste 5 min. Titt före skottet
  (`_fire_look`, 2026-11-18): ett stort fartyg ≤ 3,5 nm enligt plottet (lösning ≥ osäker) ⇒
  `off.suggest.fire_look`, `periskop S-x` när förra titten på det är ≥ 90 s gammal (i stället för de
  vanliga konvojtittarna); en jagare < 3 nm stoppar inte förslaget utan nämns ("masten kan synas"). 8 frön, ja-boten: framme i
  4 (förut ~2); ja-boten som skjuter `salva` när navigatören säger skjutläge sänker 1–2 (förut 0).
- **Övningen** (`ovning`, `training_scenario`): 8 okt 1962, 10:00, ytläge med bryggan bemannad i
  Kolafjorden utanför Poljarnyj, kurs ut, 10 kn. Botten `kola_seabed` (`seabed.Fjord`: land söder om
  kusten utom längs en fjord efter `path` med `half_w`/`depth` per punkt, holmar nära stranden minst
  `ISLAND_CLEAR_NM` från mitten, `in_fjord`); mynningen ~7,7 nm norrut, 260–340 m utanför. Farleden
  (`Scenario.fairway` ur sjökortets fjord ⇒ `Knowledge.fairway`/`fairway_to`, ritas `╌`). Navigatören
  (`farleden`, goal "fairway") styr 0,15 nm till styrbord, gir 0,25 nm före brytpunkten, säger
  `nav.fairway.done` (fritt att dyka) och föreslår `kurs mot övningsområdet`; föreslår `farleden` i
  fjorden (var 10:e min). Landvarningen tiger om landet ligger bortom girpunkten. En dykorder i fjorden
  frågar navigatören om en gång (`confirm_once`); upprepad inom en minut dyker vi och övningen är förlorad. Fix från bryggan
  (`_bridge_bearings`: ytläge, bemannad, land i sikte): ingen mast, ingen fartgräns, var 3:e min av sig
  själv, rättelse < 0,15 nm sägs inte. Trafik in/ut med brytpunkter 0,2 nm till styrbord.
  Övningsområdet 4,5 nm norr om mynningen, 1,5–2,5 nm vid sidan av leden; botten 350–420 m.
  Övningsledaren (`stations/training.py`, `TrainingOfficer`, roll vakthavande, tyst utan
  `Scenario.training`): stegen `dyk` (fart 6, periskopdjup), `svep`, `fix`, `framme` (fart 4), `djup100`,
  `provdjup` (300 m, bara där kortet visar ≥ 340; annars `kurs mot övningsområdet`, inte när vi redan styr dit inom 20°), `smyg`, `lyssna`, `torped`, `pd`, `upp` (bara med en titt
  ≤ 2 min gammal och inget fartyg < 1,0 nm). Varje steg föreslås som ja-order med förklaring, bockas av ur egna
  instrument, navigatörens fix eller periskopbilden; 30 s paus mellan stegen. Stegen `framme`–`lyssna`
  görs i övningsområdet (inom 1,5 nm, kvar tills 3 nm; utanför föreslås kurs dit); inget föreslås förrän kortet visar oss 0,5 nm utanför
  mynningen. Klart ⇒ `train.done` och `TrainingGoal.done_t` (+30 s) ⇒ `training_done`.
  Dykning i fjorden (`Scenario.no_dive_in_fjord`): navigatören varnar (`nav.fjord_dive`), sanningen
  avbryter om djup > 3 m 0,2 nm innanför strandlinjen (`dived_in_fjord`). Grundstötning i mer än 2 kn
  (`mission["grounded_t"]`, sätts alltid) avbryter med målet `GroundingFails` (`grounded`). Ingen kort
  variant än. Passiv kapten går på grund i första böjen (~17 min).
  Lyssningsövningen: bevakningsfartyget SKR-112 (`exercise.py`, typ `guardship`, 132 + 1,25·fart dB,
  `side="neutral"`, ingen radar, `ExerciseShipAI`: raka ben 2,5–4,5 nm i 9–12 kn inom 3 nm från
  området). Klassat "bevakningsfartyg" ⇒ `ContactTrack.friendly` (inget hot: inga förslag om att
  gömma sig, ingen torpedberedskap; plottet räknar ändå på det, men föreslår TMA-girar bara medan
  `Knowledge.listening`, händelsen `ListeningExercise`). Steget `lyssna` (djup 40) klart efter minst
  8 min med lösning ≥ god, eller avbrutet efter 25 min. Sedan undervattenstelefonen
  (`exercise.partner_report`, en sensor, ≤ 5 nm, partnerns läge σ 0,1): kurs, fart och läge mot
  plottets lösning ("stämmer" om kurs < 20°, fart < 4 kn, läge < max(0,5 nm, 30 % av avståndet)).
  Förslagsveto (`Station.vetoes`): navigatören stoppar alla dykförslag där ordern förbjuder dykning;
  i ytläge föreslår maskin ingen smygmotor och navigatören inte botten.
  8 frön, ja-boten: klar i alla på 110–121 min (omkört 2026-11-15; förut angivet 92–106, före
  torpedsteget), ingen grundstötning; lyssningen 7–25 min, avbruten i 1 av 8 (förut 8–16), plottets
  kurs inom 7° i alla, läget 0,1–1,4 nm fel (efter ändrade gränser stämmer fler än 4 av 8).
  Övningstorped (`TORPEDO_TYPES["övning"]`, 53-61 utan stridsspets, 12 m djup): detonerar aldrig,
  noterar närmaste passage per fartyg (`Torpedo.passed`), sätter inte `hostile_act`; torpedrummet
  frågar inte om bekräftelse mot vårt eget fartyg och säger skjutlösning på det bara med
  övningstorped i tuben och medan torpedsteget pågår (`TorpedoExercise` ⇒ `Knowledge.torpedo_exercise`). Övningens beväpning ur `Scenario.armament` (tub 1–2 övningstorped,
  inget att ladda om ⇒ inga omladdningsförslag). Steget `torped` har ingen order: vakthavande går
  igenom (`train.torpedo.brief`, var 5:e min) och kaptenen beordrar själv; klart en minut efter
  beräknad passage, eller hoppas över efter 15 min utan avfyring. Partnern svarar på
  undervattenstelefonen (`exercise.torpedo_report`): träff = under kölen (genom skrovets ellips, `weapons.hull_pass`), annars
  avstånd i meter. 8 frön, bot som skjuter en torped när lösningen är god: klar på 99–121 min,
  träff i 4, bom på 140 m i 1, långt bom (830 m, eller torpeden hördes aldrig) i 2, ingen avfyring i 1
  (omkört 2026-11-15; förut träff i 2, bom 70–90 m i 4).
  Kort variant (`ovning-kort`, 40 min): klockan 11.06 (ute ur fjorden efter ordern), start på periskopdjup 4 kn inom 0,4 nm från
  övningsområdet, vakt 4 min (periskopsvep, fix), stegen från `djup100`, tidsgräns 60 min.
  8 frön: första förslag efter ~67 s; ja-boten klar på 41–53 min i 7, tiden ute i 1 (torpeden hoppas
  över); bot som skjuter klar på 22–52 min, träff i 3 (omkört 2026-11-15; förut 35–51, 25–37 och
  träff i 1); passiv kapten: tiden ute.
- **Jagarkaptenerna** (`enemy.py`, `Temperament`, J1–J2): varje `DestroyerAI` (och eskort) har ett
  temperament ur en egen ström (`draw_temperament`, drar inte ur jagarens): metodisk (som förut), envis
  (söker i 10 kn, girar var 90:e s, håller ett gammalt datum 30 min i stället för 15) eller ivrig (stänger i
  27 kn, söker i 16, pingar var 0,8:e gång, går in redan när datumet är 0,5 nm, ger upp efter 10 min).
  Hamnens patrullbåtar är alla metodiska (`DRAW_TEMPERAMENT`). Spelaren märker det genom plottet
  (`PlotTeam._hunter_watch`, kunskap): efter 10 min jakt säger plottet jagarens fart (lösning ≥ osäker, färsk)
  och pingtakt (mediangapet mellan hans pingar de senaste 5 min: tätt ≤ 10 s, glest ≥ 20 s), och efter 25 min
  att han inte ger upp. Under jakt är lösningen oftast för dålig för farten; pingtakten finns nästan alltid.
- **Båten i ytläge** (`DestroyerAI._against_surfaced`, 2026-12-22): inget uppdrag slutar för att vi ligger uppe, varken
  nära eller långt från fienden; `forced` finns bara i äldre sparfiler. En jagare som själv ser båten (`_masts_of`,
  `sight_id`, färsk 60 s) går mot den. *Skarpa regler:* kanonerna från 4,5 nm (`GUN_NM`, aldrig längre än sikten; patrullbåten 2 nm
  och 0,4 av verkan), en salva var 10:e s. De första 90 s träffar ingen (`GUN_RANGING_S`), sedan växer sannolikheten i 5 min till
  högst 0,3 per salva, mindre med avståndet, sjögången (> 2) och mörkret (`gun_hit_probability`); ny inskjutning efter 5 min
  tystnad, när båten varit nere och för varje ny båt (`guns_at`).
  En träff tar 8 % av skrovet, en komponent och ibland en läcka (`damage.shell_hit`); skrovet slut är `lost`, "sänkt av
  jagarens kanoner". Den rammar som förut när den kommer nära. Slumpen är egen (`guns_rng`). *Signalregler:* den följer båten på
  0,4 nm (`FOLLOW_NM`, åt det håll den redan ligger och räknat 60 s framåt, så att den aldrig korsar båten: `_follow`) och signalerar med lampan var 3:e min (`Emission` "lamp", riktad: `target`), utan att skjuta eller fälla, så länge vi ligger uppe.
  Dyker vi jagas vi som förut. Också en jagare som brutit jakten (`gave_up_t`) skjuter eller följer medan den ser båten uppe,
  och går hem igen när den dyker. Bryggan varnar (`docs/system/utkik.md`), och navigatören frågar före ytläge med en
  fiende i plottet (`docs/system/besattning.md`).
- **Flyg:** `air.py` (sanning). `AirPatrol` (en spawner) skickar ett plan i taget;
  `AircraftAI` söker med radar, bojar och MAD och ger jagaren datum (`DestroyerAI._set_datum`).
  Plan och bojar är `Vessel` som inte är fartyg (`is_ship` falskt, tysta). Besättningen
  märker flyget via radarvarnaren, periskopet och transienterna `buoy`/`buoy_ping`.
  Radarvarnaren (vakthavande, var 10:e s på periskopdjup) publicerar `AirRadarHeard` med starkaste
  flygradarn eller None ⇒ `Knowledge.air_radar`, `air_close_t` (stark/mycket stark, `AIR_CLOSE`).
  Vakthavande föreslår `djup 60` så länge flygradarn är nära (larm, spärr 2 min), och ingen titt på konvojen
  (`convoy_up`) de första `AIR_HOLD_S` (15 min) efter att den var nära (krig-kort frö 18: upp, flyget, ned och upp
  igen fyra gånger på 19 min). Radion föreslår inte
  `sänd rapport` medan senaste svepet hörde flyget nära, och inte periskopdjup inom `AIR_QUIET_S` (2 min)
  efter; drev flyget ned oss under fönstret föreslår den periskopdjup igen efter 2 min
  (`radio.suggest.air_clear`), om minst `AIR_LEFT_S` (2½ min) av fönstret är kvar.
  Sjöklotter (`environment.radar_clutter_f`): radarns räckvidd mot masterna ×0,5 vid Beaufort 4, ×0,25 vid 6;
  mot ett torn som brutit ytan (`OwnShip.broached`) som mot en ubåt i ytläge.
- **Bojfältet** (D1 2026-12-22, `sim/buoys.py`, `BuoySearch` i `campaign.WorldTheatre`; bara i världens områden med flyg,
  Karibien och Norska havet): ringen bojar ovan fälls när flyget har ett läge; bojfältet fälls medan det söker, ett per
  flygning. Finns ett tecken på en ubåt yngre än 3 h (en pejling eller en sänkning; fiendens bild,
  aldrig vårt sanna läge) blir det en ring på sex bojar, 2–7 nm från platsen (σ + 4 kn sedan dess), en gång per tecken; annars, när
  beredskapen är ≥ 1,5, en linje med 2 nm mellan bojarna på en slumpvis plats. I lugn utan tecken inget fält, och inget medan en jagare har ett
  läge på en ubåt: fältet är sökandet före jakten. Från 300 m
  slår bojen i med 155 dB (ringens 135, lågt fälld, hörs ~1 nm). Bojarna lyssnar i 2 h så länge planet är uppe, svagare
  än ringens (`FIELD_DT` 12 dB, tre lyssningar i rad); en kontakt ger planet ett läge vid bojen, σ 1 nm, som går till
  jagarna, högst var 20:e min. Sonar hör skillnad på ett tungt plask
  från hög höjd (fältet, `Transient.high`) och ett lätt från låg (ringen). Tungt: `sonar.buoy` med förslaget om smygmotor, vid
  tredje på 20 min `sonar.buoy.field` med bäringarna, sedan tyst. Lätt: `sonar.buoy.ring`, som alltid larmar, med egen spärr
  och eget förslag; av ringens bojar hörs oftast bara en. Egen slump ur kalendern.
- **Helikoptern** (`sim/helo.py`, `HeloPatrol`, `HelicopterAI`; 2026-11-25): HSS-1 med doppingsonar från
  hangarfartyget i kuba och jagad (långa) och krig (lång, efter 1–2 h), bara när en jagare har ett färskt läge
  (`only_cued`), egen slump ur fröet (dragen sist ur bottens ström). Flyger 85 kn till doppunkten (jagarens läge, eller nästa punkt i sökmönstret 3 nm bort),
  hovrar, firar ned sonaren (60 s), pingar var 15:e s i 3 min från 45 m (212 dB, `Transient("dip_ping")`) och hissar.
  Ett eko ger bäring och avstånd (σ 5 % av avståndet, minst 0,05 nm) till jagarna som en fix; nästa doppunkt då 1 nm
  mot läget. Den kan fälla en Mk 44 (30 kn, 3 nm) med skarpa regler (`HeloDef.torpedo`), men det är av överallt: i jagad
  sänkte den oss (frö 102), i krig förlorade ja-boten 6 av 8 (förut 1), 2,5 min från doppet till träffen. Sonar: `sonar.dip` (en rad per ny punkt; larm med hela förklaringen bara vid första doppet, när den flyttat > 15° i
  bäring, `DIP_NEW_DEG`, eller blivit mycket stark, och efter 15 min utan dopp, `DIP_FRESH_S`; annars en kort rad som är rutin för talet,
  "Helikoptern doppar igen, bäring …", handprovet 2026-12-20: 7–10 larm per helikopter), undanmanöver; periskopet: "Helikopter, hovrar";
  radarvarnaren hör den inte.
- **B-36** (`sim/foxtrot.py`, kuba lång; 2026-11-25): en sovjetisk Foxtrot (Projekt 641) i östra delen. Smyger på
  batteriet på 100 m i 3 kn (106 dB) och snorklar var 80–120:e min i 30–50 min på 10 m i 6 kn (140 dB). Första
  radiogrammet säger att B-36 patrullerar östra delen (läget på kortet, σ 3 nm) och att vi inte ska skjuta på
  oidentifierade ubåtar. Sonar klassar den "trolig ubåt, diesel" (ett hot: kan vara amerikansk) och säkert
  "sovjetisk (Projekt 641)" (vänlig). Sänks den är det ett neutralt fartyg. Kuba-kort har den inte.
  När den snorklar ser periskopet, bryggan och radarn snorkeln på kort håll, utan att se vems den är (G3, `docs/system/utkik.md`).
  Läget, kursen och stabens fel kommer ur fröet (egen ström, dragen sist; förut samma i alla spel).
- **Sundet** (`sundet`, `sundet-in`, `sundet-ut`, `scenario/sundet.py`, `sim/harbor.py`): 25 okt 1962, inloppet till Guantánamo. `HarborDefense`
  (sanning, en spawner) håller ihop hydrofonlinjen (`HydrophoneLine`), nätet med grinden (`Net`: öppnas när ett fartyg ska igenom; korsar vi
  nätlinjen utanför en öppen grind fastnar vi) och patrullbåten (`PatrolBoatAI`, som eskorterar fartyg in till grinden och då lämnar sin skärm).
  Målet är ett foto av ankarplatsen (`PhotoGoal`) och vägen ut. Hydrofonlinjen är också Clydes och passens.
- **Övningsduellen i ett rum** (`duell-ovning`, `scenario/duell_ovning.py`, `goals.DuelGoal`): K-114 och K-119, två spelare i samma hav med
  övningstorpeder, 50 min; den första torpeden under den andras skrov avgör. Startas med en kod (`ROOMS`, `server/lobby.py`), bara i utvecklingsläget.
- **Fiendens torpeder** (`weapons.py`, D1): `launch_enemy_torpedo` skjuter en Mk 37 (`MK37`: 26 kn, 5 nm,
  145 dB) med side "enemy". Den söker mot oss och våra skenmål (`_seek_enemy`): passivt mot det som låter
  mest i konen (40°), aktivt inom 0,4 nm och ±50 m i höjd (`ACTIVE_DEPTH_M`), där skrovet ekar 15 dB och
  skenmålets bubbelmoln 18 dB. Låsningen hålls (+6 dB, `RELOCK_DB`), ett passerat skenmål bortses från.
  Träff bara på rätt djup (±20 m) och då är vi förlorade (`TORPEDO_HIT_HULL`). `lead_course` siktar med
  förhållning. Sonar (`sonar.py` `IncomingTorpedo`, `stations/incoming.py`) hör den genast, ropar Torped
  i vattnet (larm, stridslarm i ljudet) och föreslår undanmanöver i en order: svag signal (långt bort)
  skenmål, kurs bort, turbin, högsta fart och nytt djup; stark (`CLOSE_SE` 8 dB, ~2,5–3 nm under isen)
  skenmål, smygmotor, tvärs och nytt djup. Djupet räknas från där vi var när torpeden hördes (där den
  söker), 80 m därifrån, och gäller tills nästa torped. Sedan bäringen och dess drift var 20:e s (står
  den still kommer den mot oss, förslaget upprepas om inget väntar). Den torped som hörs starkast styr.
  Nedräkning (T1, `eta_estimate`): när bäringen står still räknar sonar tiden tills torpeden är framme ur
  hur fort den mottagna nivån stiger (`IncomingTorpedo.level`, avläst med σ 0,7 dB): τ = 8,7 dB / (dB/s),
  minsta kvadrat över 40 s, oberoende av farten vid sfärisk spridning. Kvaliteten ur lutningens σ med ett
  modellfel på 20 % (`ETA_MODEL_REL`; torpeden går inte rakt mot oss), 10/25/50 %; över 2 min högst
  osäker, över 4 min sägs ingen tid. Under 90 s ropas den var 10:e s. Mot sanningen (kuba/arktis, 8 frön,
  4 lägen): god inom 30 % eller 10 s i 83–92 %, osäker i 59–79 %.
  `Knowledge.torpedo_alarm` och `doors_t` håller maskinens sprint- och kavitationsförslag borta.
  Tappad i döda sektorn (2026-11-23): springer vi ifrån torpeden hamnar den rakt akterut och tystnar för sonar.
  Tystnar den inom sektorn + 10° (`ASTERN_MARGIN_DEG`) säger sonar att den ligger i döda sektorn och troligen går
  kvar, "håll farten" (larm), och torpedlarmet gäller till 12 min efter första bäringen (`TORPEDO_RUN_S`,
  besättningens tumregel, inte torpedens sanna gångtid; `TorpedoInWater` kind "astern" med `until`,
  `Knowledge.torpedo_astern_until`). Tystnar den där vi hör innan den gått 75 % av den tiden (`RUNNING_FRACTION`,
  2026-11-26) går den också troligen kvar: samma larm och "håll farten" (`data["running"]`); duell-kort frö 202
  tystnade den tvärs 80 s efter skottet, larmet släpptes, maskin föreslog 13 knop och torpeden hann ikapp. Först
  senare är den borta. Under tiden inget
  kavitationsförslag och ingen lyssningsgir. Förut släppte larmet efter 5 min och maskin föreslog lägre fart med
  torpeden bakom oss (Svansen-kort frö 31: 0,2 nm). Duell-kort, ja-boten, 16 frön: förlorade 13 ⇒ 6.
  Hörs samma torped igen (`IncomingTorpedo` kind "regained", samma nummer) säger sonar genast bäringen,
  "Torpeden hörs igen" (larm), men ropar inte Torped i vattnet på nytt, väljer inget nytt undandjup och föreslår
  inte skenmål igen (förut blev den en ny torped).
- **US-ubåten i krig** (`arctic.py`, `SubmarineAI.roe = "attack"`, D2): håller 2,5 nm (`ATTACK_NM`) i 8 kn,
  medlar pejlingarna senaste minuten (σ/√n), räknar vår kurs och fart ur dem, öppnar torpedrören
  (transient `doors`, 150 dB; sonar larmar och föreslår kurs tvärs och nytt djup) och skjuter 30 s senare
  med förhållning, högst var 8:e min, 3 torpeder. Tappar den oss söker den där vi hördes sist i 6 kn
  (`_search`); den har oss bara med en pejling ≤ 5 min gammal (`AWARE_S`), annars kommer vi undan.
- **Duellen under isen** (`duell`, `duell-kort`, `duell-torped`, `scenario/duell.py`, D3): krig 28 okt 1962, Nord-3. En
  amerikansk Skate-ubåt (bas 129 dB, högst 18 kn) skyddar isön T-3 och har order att sänka oss. Sänk den
  (`sank`) eller lämna området utan att den har oss (`escaped`, marginal 1 nm); 4 h. Kort variant: den har
  pejlat oss och är 3–4 nm bort, vakten 3 min på smygmotor, vi nära södra kanten, 40 min. Torpeden i vattnet
  (`duell-torped`): som den korta men 3–3,5 nm, vakten 2 min, och ubåten har sin lösning (`SubmarineAI.opening_shot_t`):
  luckorna 8 s efter överlämnandet, Mk 37 i vattnet 30 s senare, nästa skott efter `FIRE_EVERY_S`; 20 min. För att skjuta
  måste vi upp till ≤ 100 m. En rak torped går på 5 m och träffar bara inom 20 m i djup, så mot ubåten på
  djupet duger bara målsökarna (SET-53, 53-62T), som styr i djup mot den. Siffrorna i `kalibrering/README.md` (`kalibrering/duell.py`).

- **Clyde** (`clyde`, `clyde-in`, `scenario/clyde.py`, `sim/clyde.py`, N2–N6): 20 okt 1962, brittisk
  sommartid. Lång: 21:30 öster om Pladda på 60 m; Polarisbåten (`TransitAI`, kind `ssbn`, 130 + 2·fart dB i
  ytläge, alltså ~150 dB i 10 kn) lämnar depåfartyget i Holy Loch 00:30 ± 30 min, går 5 kn förbi Dunoon och
  sedan 10 kn ned genom västra rännan (`POLARIS_ROUTE`) och ut förbi Pladda. Inspelningen (`RecordGoal`,
  sonarrummets bandspelare `stations/recording.py`): 10 min med SE ≥ 8 dB över tröskeln ur sonarens egna
  bäringar (över skiktet ≲ 1,8 nm, under skiktet hälften), bara när ordern kräver `inspelning`. Sonar säger
  när bandet går, halvvägs, när ljudet blir för svagt och när det är klart, och föreslår djup 40 (över
  skiktet) eller kurs mot kontakten i 5 kn. Har plottet en lösning (≥ osäker, målet går) föreslås i stället
  kurs med förhåll i lägsta fart som minskar avståndet ≥ 1 kn (5 kn, sedan strax under kavitationsfarten;
  `_intercept`); kommer målet mot oss men korsar för fort, kurs 60° mot dess väg (`MEET_LEAD_DEG`); går det
  ifrån oss fortare än vi tyst kan gå säger sonar det (`sonar.record.outrun`, högst var 15:e min) utan förslag
  (2026-11-26; förut jagade "kurs mot den, fart 5" en Polarisbåt i 10 kn). Har bandet gått de senaste 60 s
  säger förslaget "ligger på gränsen för bandet", och outrun sägs inte (`marginal`). Efter outrun föreslår sonar ingen
  förföljelse mot bäringen (också inte akterut) så länge plottet saknar en lösning ≥ osäker, i 15 min
  (`OUTRUN_REPEAT_S`); med en lösning räknar avskärningen som förut (handprovet 2026-12-20: 8 förslag "kurs mot den,
  fart 5" i 3 av 16 clyde-in-spel medan avståndet växte). Medan bandet går (gott ljud de senaste 60 s, högst 10 min från
  att det började, `RecordingMixin._taping`) säger sonar nej till förslag om periskopdjup och fix (`vetoes`): navigatören
  föreslår bottenfix eller väntar (handprovet: fixen på periskopdjup vid 22 min i 11 av 16 spel, radarn drev oss under
  skiktet och bandet tappade ljudet). Väntläget vid farleden i hela Clyde hör till Clydes uppdrag i världen (planens
  9.4). Plottet föreslår inga nya ben på
  målet medan bandet inte är klart (`PlotTeam._recording_target`). Navigatören föreslår inte att lägga sig på botten och sonar inte
  att gå under skiktet medan vi ska lyssna och inte är jagade. Klar inspelning ⇒ `RecordingMade` ⇒
  `Knowledge.recorded` (vägen ut är det som återstår) och `mission["recorded"]`. Sedan ut söder om y = 2
  (`EscapeGoal(requires_record="SSBN")`) före 07:30; Polarisbåten söder om y = −3 utan band ⇒
  `record_missed`; grundstötning ⇒ `grounded`. Bevakningen: hydrofonlinje tvärs västra rännan norr om
  Little Cumbrae (y = 19,3) och två patrullbåtar (metodiska), en där och en vid Toward–Dunoon;
  Largs-rännan obevakad. Ingen minering (fred). Tre fiskebåtar (`FishingAI`, 128 + 1,5·fart dB) trålar
  mellan Arran och Ayrshire; handelsfartyg till och från Greenock och färjan Wemyss Bay–Rothesay till 21:45
  (`ClydeTraffic`). Tidvattnet sätter 355° (floden), 1,0–1,4 kn vid 60 m, starkare i grunda sund (upp till
  ×1,5). Kort (`clyde-in`): 01:20, vakten 8 min på smygmotor norrut på 50 m (över skiktet), 1,9–2,6 nm
  vid sidan av Polarisbåtens väg söder om Little Cumbrae, besticket σ 1,0 nm (`Scenario.start_fix_sigma`, felet
  dras ur en egen ström), Polarisbåten 3–4 nm norr om oss, tidvattnet vänder 5–15 min efter
  överlämnandet; målet är bara bandet (`recorded`), 40 min.
- **Krigspatrullen** (`krig`, `krig-kort`, `scenario/krig.py`, `sim/theatre.py`, 2026-11-20): krig 28 okt
  1962, 06:30, kvadrat 14 (30 nm) norr om Kuba, Beaufort 4 (3–5), handelstrafik öster–väster och flyg. Ingen
  fast plan: **krigsskådeplatsen** (`Theatre`, sanning, en spawner först i `World.spawners`) lägger ut en
  uppgift i taget och skriver stabens telegram om den. Uppgifterna: `anfall` (konvoj med 3 transporter och
  en tanker, 10–12 kn, 2 eskorter), `spaning` (landstigningsstyrka, 2 transporter i 13–15 kn och 2 eskorter:
  rapportera kurs och fart, `report_requested`) och `foto` (3 fartyg till ankars, `moored`, och en vaktjagare
  som lyssnar i patrull i en ruta ±2,5 nm, skarpa regler). Den första, en konvoj 16–22 nm bort, står i ordern
  (`known_positions` med kurs och fart och flaggan uppgift); sedan `foto`, `spaning`, `anfall` i tur
  (`TheatreDef.kinds`), 12–16 nm bort (ankarplatsen 6–9 nm). Nästa uppgift läggs ut 5 min före nästa
  sambandstillfälle (07.30, sedan var 90:e min). Telegrammet skrivs när radion tar emot det (`deliver`):
  läget med stabens fel (σ 2 / 2,5 / 0,8 nm), kurs avrundad till 10°, fart i hela knop; missar vi
  tillfället sänds det igen med nytt läge. Det bär `tasks` ⇒ `TasksOrdered` ⇒ `Knowledge.order_tasks` (och
  `order_tasks_t`, `task_place`), och positionen med `motion` ⇒ `Waypoint.at(t)` räknar fram läget (σ växer
  2 kn). Navigatören föreslår `kurs mot <plats>` när uppgiften kommer och igen var 15:e min om vi gått mer
  än 30° ifrån den (tills vi är 3 nm från platsen eller plottet har ett hot); till en fast plats > 6 nm bort
  med marschfart (`turbin, fart 8`).
  **Möteskursen** (2026-12-25, `sim/moteskurs.py` `rendezvous`, `SteeringMixin._steer_to`): går platsen (`motion`, minst `MOVES_KN`) ger
  `kurs mot <plats>` kursen till mötet, ur besticket, stabens kurs och fart och vår fart. Svaret `nav.steer` säger ett av fyra: vi möts om N
  minuter; vi hinner inte fram men kommer som närmast N sjömil om M minuter (kursen som ger det); vi kommer närmare men det tar mer än tolv
  timmar (`LATE`); eller målet går ifrån oss (då bäringen, som förut; för den oss till havets kant inom en halvtimme, `AWAY_ROOM_H`, föreslår navigatören den inte). Ligger mötet utanför området eller efter patrulltiden (`within`, `edge`) ger
  han kursen som för oss närmast innan dess och säger det ("inom kvadrat 7", "innan patrullen är slut"); kanten är där han ändå ber oss vända
  (`EDGE_NM`), och gäller inte hemkallade eller på väg till nästa hav. `course` är kursen vi styr och `bearing` var målet är. Farten är den beordrade, eller den som står efter på samma rad
  (`Game.rest_of_line`, "kurs mot konvoj 1, turbin, fart 8"), prövad mot maskineriet raden byter till (`_engine_after`, `_speed_taken`, samma som bottenbeskedet); ligger vi stilla räknar han på 5 knop (`STILL_KN`) och säger det. Ändrar kaptenen
  farten medan vi håller kursen räknar navigatören om den (`_meet_again`) och säger den nya (`nav.steer.speed`) om den flyttat minst
  `MEET_TOLD_DEG` (3°) eller svaret blivit ett annat, annars händer inget. Finns inget möte i den nya farten säger han det och vi håller kursen (`held`). Aldrig när vi
  är framme (`THERE_NM`, 1 nm) eller mötet har varit: då lyssnar kaptenen i låg fart. Aldrig efter en annan kursorder, under jakt eller torpedlarm, eller
  när något annat styr. Ett läge som gäller senare (Polarisbåten "passerar klockan …") är en plats tills dess, och en fast plats är som förut.
  Medan mötet är framför oss föreslår han inget sökben (`_to_meeting`). Han räknar inte med land på vägen: där varnar han som vanligt. Radion föreslår rapporten under en spaningsuppgift när plottet har en
  lösning ≥ osäker på en kontakt som kommit efter uppgiften, eller hade en för högst en timme sedan (inte jagade, inget örlogsfartyg
  inom 3 nm; `docs/system/besattning.md`, Spaningen).
  Vakthavande föreslår periskopdjup och svep inom 3,5 nm (+ σ) från ankarplatsen; fotot föreslås efter
  svepet som förut. **Avgörandet** (sanning, var 10:e s): `sänkt` (minst ett mål sänkt och 10 min sedan
  utan jägare, eller allt sänkt), `rapporterad` (en rapport efter telegrammet med något av styrkans fartyg,
  eskorten räknas: `mission["report_truth"]` har sanningens id), `fotograferad` (ett foto ≥ osäker efter
  telegrammet, `mission["photos"]`), `missad` (förbi oss och > 10 nm bort, eller 5 h / foto 6 h),
  `inställd` (hemkallelsen kom). `mission["war_tasks"]` och `war_sunk` (tonnage: transport 12 000,
  tanker 16 000, jagare 2 400 ton) ⇒ slutrapporten (`task_summary`, `ui/widgets.war_rows`). Avgjorda
  uppgifter > 15 nm bort tas bort ur världen. **Hemkallelsen** efter 3 uppgifter, ≤ 4 konventionella
  torpeder kvar (16 från start), skrovet < 50 % eller kl 16.30: ÅTERVÄND (`tasks` = ut, `recalled`); då
  gäller `EscapeGoal(requires_flag="recalled")` (2 nm utanför kanten, ingen jägare) ⇒ `patrol_done`, och
  `Scenario.escape_task = "ut"` gör att `Game.escape_nm` och navigatörens väg ut gäller först nu (med
  marschfart om vägen är > 6 nm och inget hot; under isen och grundare än kölarna på 60 m, `exit_depth`, 7.2), och att
  plottet inte föreslår TMA-ben (`Game.recalled`).
  Tiden är ute 20.30 (`patrol_end`). `World.open_ended`: alla fiender sänkta avslutar inte. **Följderna**
  (`TheatreDef.hunt`): pejlar nätet en sändning (samma regel som jagarna, `enemy.df_probability`/`df_sigma`,
  `mission["war_df"]`) går flyget dit 15–30 min senare (`Theatre.air_cue`, flygets datum) och, högst en
  gång i timmen, en jaktgrupp med två jagare (skarpa, `start_hunt` mot fixet, söker i en ruta ±5 nm med
  koppel 4 nm, går hem efter 3 h); en sänkning drar flyget till platsen. Kort (`krig-kort`): kvadraten
  20 nm, vi 3–4 nm innanför nordkanten på kurs 090/270, konvojen 11–13 nm norrifrån (kurs 180–230; den går
  10–12 kn, så 5–9 nm vid överlämnandet som i konvoj-kort), vakten 35 min som i konvoj-kort, bara den
  uppgiften (missad redan 6 nm förbi), sambandstillfälle var 30:e min från 07.35, hemkallelsen senast
  08.05, tiden ute 09.25. En ny uppgift utan rapport häver stabens väntan på en (`Headquarters.
  cancel_report_request`: påminnelserna i kö stryks). Hemkallade föreslår navigatören inte botten (om vi
  inte är jagade) och föreslår fart 4 ut om vi ligger still med hot i plottet. Siffrorna i `kalibrering/README.md` (`kalibrering/krig.py`).
- **Svansen** (`svansen-kort`, `scenario/svansen.py`, 2026-11-23): krig 28 okt 1962, Norska havet 02:43, bara kort
  variant (~20 min). Vi går på turbinen i 10 kn på 100 m (under skiktet, Beaufort 3) mot patrullområdet. En
  Skate-ubåt (131 dB + 1,5·fart, högst 18 kn) skuggar oss 1,6–1,9 nm rakt akterut. **Döda sektorn**
  (`OwnShip.baffle_deg` = 30°, i alla scenarier sedan 2026-11-23; `sim/sonar.py` `baffle_loss`): ±30° akterut hör sonar sämre, 12 dB
  (skrovet) + 1,5 dB per knop över 4 kn, högst 25 dB, kanten tonar över 10°; gäller kontakter, transienter och
  fiendens torpeder. I marschfart hörs ubåten ändå inte ens på sidan (vårt eget brus): 1,7 nm, båda i 10 kn,
  SE −6 dB; vi i 4 kn och den i 10 kn +4 dB. **Lyssna akterut** (`sim/stations/baffles.py`, `BafflesMixin`
  i sonarrummet): har vi gått rakt (±20°) i 10 min i ≥ 6 kn föreslår sonar `kurs ±60°,
  fart 4` (inte medan de har oss, när navigatören styr, `steer`/`vak`, eller mot kortets land, `course_safe`); ligger vi 2 min på den kursen utan ny kontakt säger sonar att det är tomt och föreslår kursen och
  farten tillbaka (`sonar.baffles.clear`; står kursen mot fraktfartyget på tur bara att det är tomt, och vakthavandes råd om den kursen säger då inte att lyssnandet avbryts: det är gjort), aldrig så fort att propellern kaviterar, och inte farten om ett annat råd om den följts under
  tiden (`_back_speed`). Går kaptenen annanstans glöms giren. Svarar han inte och ligger kvar i
  lyssningsfarten påminner sonar en gång om farten efter 10 min (`_back_again`), inte efter ett nej. Med flytkabeln ute (i världen) ber sonar inte om farten: den påminner när radion är klar. Kaptenens ja till sonars eget "kurs 306 och fart 4 igen" är då inget annat råd om farten, och radions lägre fart för kabeln (stympat: "fart 3", `CABLE_SPEED`) räknas som lyssningsfarten (`_still_slow`): också från den ber sonar om den gamla farten, eller den högsta utan kavitation på djupet. I scenarierna väntar sonar inte på radion, och där är radions "fart 3" ett annat råd om farten som förut: sonar ber om kursen tillbaka och farten som den är, så att kabeln inte dras under mitt i sambandet. Kaptenens egen lägre fart och andra råd om farten stryker påminnelsen som förut. Sonar ber om en gir i taget (`ONE_TURN_S`, 2 min).
  Sonar ber inte om giren medan ett annat råd om kursen står eller är på väg (`_course_asked`).
  Navigatören väntar med vägen ut medan sonar lyssnar akterut, och en minut efter att den bett om den gamla kursen (`listening_astern`, `BACK_HOLD_S`; inte under jakt).
  Hemkallade (`Game.recalled`) föreslår sonar varken `fart 4` för att höra bättre eller en gir mot en tappad kontakt, vakthavande vill inte upp för en titt på stora fartyg, och vägen ut går i 8 knop men aldrig så fort att propellern kaviterar på djupet (`exit_order`; på 18 meter 6, också den som går i 5 får rådet). **Tappad akterut**
  (`_astern_lost_watch`): en kontakt sonar tappat de senaste 30 min som enligt plottet (annars sista bäringen) ligger
  i sektorn + 10° ger en gir som lägger den tvärs (`sonar.suggest.astern_lost`), en gång per tappning, med samma skydd. Inte för handel, is eller en
  jägare: en som är klassad jagare, eskort, patrullbåt eller ubåt i undervattensläge (`_dangerous`), eller en som sonar sagt har oss ("Pingtakten från S-5
  har ökat kraftigt. De har troligen kontakt med oss!", `SonarRoom.hunting_pingers` utan nedre gräns, 2026-12-29: också pingaren som hade oss innan maskinerna hördes och den fick namnet), vad den än hunnit klassas som
  och utan tidsfönster, så länge sonar minns vem pingaren var (har den släppt beteckningen och pingarna sedan tigit i över 15 minuter stryks minnet
  vid nästa ping, och giren ges igen: `docs/TODO.md`). Det går på det sonar sagt om just den kontakten: en pingare som aldrig fick namn, doppsonar och bojar tystar ingenting,
  och sonars vanliga lyssning akterut (`clear_baffles`) frågar inte vem som ligger där (`docs/TODO.md`). Med
  fraktfartyget i ordern väntar vakthavandes kurs dit medan den giren pågår: tills sonar sagt att kontakten hörs igen, högst tio minuter (`freighter._sonar_listens`),
  men inte när fraktfartyget går ifrån oss ("så hinner vi ikapp det"): då kommer kursen genast, med "Fraktfartyget går ifrån oss."
  Plottets nästa ben får lägga kontakten akterut: att hålla skuggaren utanför döda sektorn (prövat 2026-11-26) gav
  svansen-kort med ja-boten skakad av 4 ⇒ 0 av 8, för giren bort är det som skakar av den.
  Utan den gick övningens lyssning med bevakningsfartyget akterut i 25 min (ovning-kort 8 ⇒ 3 klara). **Skuggningen**
  (`SubmarineAI.state = "shadow"`): styr mot sin medlade pejling (förföljaren hamnar akterut) med vår fart ur
  varvtalet, som den märker med 90 s tidskonstant (`SHADOW_REACT_S`), så när vi saktar in och girar kommer den
  närmare och ut ur sektorn. Anfaller (`trail`, som i duellen) vid `shadow_until` (12–16 min efter
  överlämnandet), när den hör oss pinga eller skjuta, när en torped går mot den, eller när vi kommer inom 1 nm.
  Mål: sänk den (`sank`) eller skaka av den (`ShakeGoal`: ingen jägare har haft oss på 10 min räknat från
  överlämnandet, `shaken`); 25 min. Siffrorna i `kalibrering/README.md` (`kalibrering/duell.py`).

- **Världspatrullen** (`karibien`, `scenario/varld.py`, `sim/area.py`, `sim/campaign.py`, M3 2026-12-17): krig 28 okt
  1962, kvadraterna norr om Kuba (60 × 60 nm, `area.KARIBIEN`), två dygn, sedan hemkallelsen och ut i
  undervattensläge (`goals.PatrolGoal`, per båt; tiden ute 12 h senare). Ordern säger bara patrullera.
  **Kalendern** (`area.Calendar`, dragen en gång ur fröet): konvojer (4 fartyg, 2 eskorter, 10–12 kn) längs två
  rutter från nordost och norr var 3–6 och 4–8 timme, landstigningsstyrkor (2 fartyg, 13–15 kn) österifrån var
  5–9 timme, och tre fartyg till ankars vid banken i väster i 6–10 timmar med en vaktjagare, 2–5 timmar emellan.
  Det som var på väg vid start ligger framräknat på sin rutt; båten börjar minst 12 nm från närmaste fiende.
  **Staben** (`campaign.Assignment`, en per båt): 5 min före sambandstillfället (07.30, sedan var 90:e min) det
  båten hinner först fram till och inte haft (M3b 3.8): inom 4 nm från konvojen eller styrkan på dess baskurs,
  medan den är kvar i området, i 8 kn från tillfället och inom 4 timmar (`REACH_KN`, `REACH_NM`, `REACH_S`);
  ankarplatsen med fartygen kvar minst 1 h när båten är framme. Som krigspatrullens telegram med stabens fel i
  läget och numrerat per båt; har båten nyss gjort klart och inget finns: "fortsätt patrullera" (ordern blir
  patrull). Staben räknar från **sin bild av vårt läge** (`Assignment.known`): där den satte båten, sedan läget i
  senaste rapporten vi sänt (bestick och σ, `report_truth["pos"]`), 4 nm osäkrare per timme sedan; aldrig
  sanningen. Är bilden osäkrare än 5 nm säger telegrammet "… SJÖMIL NORR OM ERT LÄGE KL 06.30" i stället för
  "OM ER" (positionen i plottet är densamma). **Underrättelserna** (`campaign.Intel`): det som går förbi utom
  räckhåll och är kvar i området minst 30 min till säger staben en gång per rörelse och båt vid samma tillfälle
  ("UNDERRÄTTELSE. KONVOJ … KURS CIRKA 210, FART 11 KNOP. UTOM RÄCKHÅLL FÖR ER."), med läget i plottet men utan
  uppgift (`kurs mot konvoj 5` går). Missar båten tillfället och hinner sedan inte fram (ur stabens bild) dras
  uppgiften tillbaka utan ett ord och blir en underrättelse. En uppgift som inte nått båten avgörs aldrig mot
  sanningen (att konvojen gått förbi båtens sanna läge): den står kvar till tillfället och dras annars tillbaka bara
  när allt i den är sänkt eller den lämnat området. Delar två båtar
  uppgift säger telegrammet att en egen båt opererar i området. **Beredskapen** (`area.Readiness`, en siffra per
  område, halveras på 6 h, efter 3 lugna timmar på 90 min, högst 5): +0,5 när jägarna får oss (högst en gång i timmen), +0,5 för varje flygplan som
  själv hittar oss, +1 för en pejlad sändning och för varje sänkt fartyg. Den styr patrullerande jagare (1, en till
  per 1,5 steg, högst 4; i lugn lyssnar de bara, från 1,5 pingar de), flyget (i lugn var 2–4 timme, senast 4 h /
  (1 + beredskapen)) och jaktgruppen efter en pejling (spärrtiden 60 min / (1 + 0,5 · beredskapen), 15 % närmare
  per steg). Staben säger "ökad" (≥ 1,5), "stark" (≥ 3) och "har minskat" (hysteres 0,5), aldrig siffran.
  Siffrorna i `kalibrering/README.md` (`kalibrering/varld.py`).
  **Havet är aldrig tyst** (M3b 3.9): **fiskelägena** (`area.Ground`, i kalendern som resor, `fishing.FishingFleet`,
  `fishing.Fisherman`): kubanska nattfiskare med lampor på västra banken (2–4 båtar, och 1–2 om dagen) och kustbanken
  längs Kuba (3–5, och 1–3 om dagen) går ut kl 17 och hem kl 06 (±1,5 h), bahamiska dagbåtar på bankkanten i nordost
  (2–4, och 0–1 om natten) tvärtom, och 1–2 nattfiskare och 1–2 dagbåtar på mittgrundet mitt i området; antalen
  dras per dygn. De går ut i 7–9 kn från hemmahamnen (vid eller utanför
  kanten), trålar på läget med trålen ute (vajern och trålen som i Fisket, `docs/system/hav.md`) och går hem; inom 1 nm
  från hamnen saktar de in och ligger förtöjda, stilla (`Fisherman.moor`, strömmen flyttar dem inte), och tas bort
  när de är minst 15 nm från båtarna. Ligger fler än två förtöjda vid samma hamn går den som kom först in
  (`fishing.PORT_MAX`): annars växte flottan utan gräns medan en båt patrullerade nära hamnen (kustbankens och
  mittgrundets hamn ligger 6 nm söder om kanten, nära Gamla Bahamakanalen), och båtarna körde i cirklar kring hamnen. Det som var ute vid start ligger där resan hunnit. **Handeln**
  (`area.KARIBIEN.traffic`): lederna öster–väster (0,6 fartyg i timmen var), Gamla Bahamakanalen längs Kuba (0,3
  var), Floridaleden mot Windwardpassagen (0,25 var) och fraktfartygen mot Kuba från nordost (0,25, hälften
  sovjetiska: de stoppar när en jagare kommer inom 3 nm och vänder hem) och de sovjetiska fraktfartygen mot Kuba från
  nordost (0,5, alla sovjetiska, tills Moskva beordrar dem att vända, 3.13), 8 på väg vid start. Fartyg 5 nm utanför
  området och 15 nm från alla båtar tas bort (`TrafficDef.remove_out_nm`; scenarierna har kvar sina). Sonar har
  nästan alltid något att klassa och plottet något att räkna på, och konvojerna, styrkorna och ankarplatsens
  vaktjagare gömmer sig bland dem; en sänkt fiskebåt eller ett handelsfartyg är ett neutralt fartyg.
  **Sambandstiderna** (M3b 3.10, `Scenario.report_windows`, `campaign.Rhythm`): var fjärde sambandstillfälle, var 6:e
  timme (01.30, 07.30, 13.30 och 19.30, i ordern), väntar staben en lägesrapport (kort rapport, ~22 s); en rapport vid
  ett tillfälle efter förra sambandstiden räcker. De andra tillfällena tas emot på långvåg som förut. Radiomannen
  föreslår periskopdjup 10 min före ("staben väntar vår lägesrapport", och vad som kom efter förra sändningen: flygradar
  nära eller jagarna efter n minuter, ur kunskapen inom en timme, `RadioStation._watch_answer`), på periskopdjup först en
  rundblick i periskopet (`radio.suggest.look`, flyg och fartyg nära ser vi före sändningen; utan titt kommer
  sändningsförslaget ändå efter 2 min, `LOOK_WAIT_S`; ett periskop som kaptenen håller uppe räknas som titten), sedan den korta rapporten med pejlrisken; han väntar på djupet för hot som vid alla tillfällen (`radio.wait`, jagade, anfall).
  Har staben gett en spaningsuppgift och plottet en lösning föreslår han i stället hela rapporten (`radio.suggest.task_report`),
  som också är lägesrapporten; den korta bär inga kontakter och räknas inte som spaningens rapport (`_task_reported_t`).
  När rapporten gått föreslår han att lämna platsen under skiktet (`radio.suggest.leave`, djup 100, fart 8 på turbinen,
  4 på smygmotorn): pejlade de oss söker flyget och jagarna där först. Djupet går genom `Station.dive_depth()` (30 m över
  kortets botten framåt eller en färsk lodning, och skrovets gräns), och då säger han "så djupt vi kan här"; går det inte att
  komma under periskopdjup föreslår han bara farten, aldrig så att propellern kaviterar (`RadioStation._leave_advice`).
  Har kaptenen redan beordrat djupare föreslår han bara farten, och inget alls när bara farten återstår och vi redan gör den.
  Översikten säger "nästa 09:00, om 1 h; lägesrapport 13:30". Går sambandstiden utan rapport frågar staben vid nästa
  tillfälle ("LÄGESRAPPORTEN KL 07.30 SAKNAS"), andra gången i rad "INGEN LÄGESRAPPORT SEDAN KL … BEKRÄFTA ATT NI ÄR
  OSKADDA" (`Headquarters.schedule_missed`; inte hemkallade). Rapporten ger staben en färsk bild av vårt läge (uppgifterna
  "OM ER" och räknade därifrån), men den pejlas oftast (22 s: 80 %, `enemy.df_probability`): beredskapen +1, flyget till
  pejlplatsen, jaktgruppen. **Fienden lär sig rytmen**: pejlas båten vid två sambandstider i rad (±10/30 min,
  `RHYTHM_N`, `RHYTHM_SPAN_S`) sätts flyget in mot den senaste pejlplatsen (σ 6 nm) 15 min före nästa, och staben varnar
  en gång ("FIENDENS FLYG SÖKER … VID ERA SAMBANDSTIDER. SÄND LÄGESRAPPORTEN VID ETT TIDIGARE TILLFÄLLE."); en
  sambandstid utan pejling glömmer en. Det är ett återkommande beslut: sända och synas, eller tiga och låta stabens
  bild åldras, och när.
  **Fienden söker** (M3b 3.11, `campaign.WorldTheatre._search`, `enemy.RingSearch`): efter en pejlad sändning eller en
  sänkning går en jaktgrupp (två jagare; spärrtiden och avståndet efter beredskapen som förut) till fiendens bild av
  platsen, pejlfixet med dess fel eller där fartyget sjönk, aldrig vårt sanna läge. Där söker de först kring punkten
  (15 min, som förut) och sedan utåt i en ring som växer med 4 kn (en ubåt som smyger undan, högst 20 nm), åt var sitt
  håll i 15 kn med långsam pingtakt: sonar hör någon som söker utan att jaga oss, och ringen går förbi. Får en jagare
  kontakt och tappar den börjar dess ring om kring den platsen. En ny pejling medan gruppen söker flyttar sökningen
  dit. De ger upp efter beredskapens tid: 90 min + 60 min per steg i beredskapen (efter tecknet), högst 6 h, sedan går
  de hem (förut 3 h i en ruta 10 × 10 nm kring fixet). Krigspatrullen och de andra scenarierna har sina jaktgrupper
  som förut. **Pejlplatsen** (RA5, `sim/pejlplatsen.py`, bara med epok): pejlas en spelares båt igen från samma plats (fixen
  inom 5 nm, 2 h), eller sänder den 60 s eller mer därifrån, lägger nätet ihop fixen till ett skarpare (`WorldTheatre._spot`), ringen
  växer med 2 kn och stannar vid 8 nm från platsen (`SPOT_GROW_KN`, `SPOT_RING_NM`), och de söker 1 h längre, 2 h vid tre
  sändningar eller 120 s (`SPOT_LONGER_S`). Nästa grupp kommer dessutom fortare (spärrtiden halverad, en tredjedel vid tre), och
  vid tre kommer en andra grupp till den som söker, tidigast 20 min efter den (`SPOT_SECOND_S`), aldrig en tredje;
  i fred och efter avtalet kommer ingen andra. Under isen räknas de 20 minuterna från att den första ubåten leddes dit (`SubSearch.since`).
  Gruppen minns vilken båt den söker (`HunterGroup.boat`): flyttas den till en annan båts sändning följer den extra tiden inte med. I
  passen räknas ingen pejlplats (`PassTheatre._spot`): där finns bara bevakningsfartygen, och de får varje fix för sig. Får en jagare kontakt och tappar den, eller pejlas båten någon annanstans, är ringen
  den vanliga igen: den som gått därifrån är fortare utanför den. Under isen gäller samma sak jaktubåtarna. En
  kort sändning från en ny plats är precis som förut. Medbåtarnas sändningar räknas inte. Vad det kostar:
  `kalibrering/sandningar.py`. **Jagaren som inte kommer ikapp:** en jagare i anfall går in i 15 kn (`SPEED_ATTACK`) och följer en ubåt i
  13–15 kn på 280 m i timmar strax utanför dödzonen (0,4 nm) utan att fälla; det är mest av den tid botarna är jagade.
  `DestroyerAI.overtake_kn` (efter `OVERTAKE_AFTER_S`, 20 min utan att fälla, 12 kn fortare än ubåten) bryter det men
  är av (`campaign.OVERTAKE_KN = None`): med den gick 7–8 av 8 spel förlorade (`kalibrering/HISTORIK.md`, 3.11).
  **Jakten går att undkomma** (2026-12-20, kaptenen: "att vara jagad är inte dötid, och det ska vara möjligt att
  undkomma"): områdets jagare, patrullerna, jaktgrupperna och blockadlinjens, bryter en jakt de inte kommer någon vart
  med (`DestroyerAI.give_up_s`, `patterns`, `gave_up_t`): har jagaren haft båten 30 min (`campaign.GIVE_UP_S`) utan att
  komma in och fälla (räknat från första anfallet, då den fick kontakt, eller senaste fällningen; en jaktgrupp som
  söker kring en pejling har inte båten), eller fällt sina sex skarpa (`PATTERNS`,
  9 bomber var), tar den inga nya datum och går hem med sin grupp (`WorldTheatre._broken_off`); en patrull ersätts
  när beredskapen vill, från söder och utan att veta var vi är. Blockadlinjens jagare går tillbaka till sin plats och
  tar upp jakter igen efter en timme med fyllt förråd (`PICKET_REST_S`). Förut följde en patrull båten i 15 kn i
  timmar och fällde var 4:e min när den kom ikapp, tills skrovet brast: ja-boten förlorades i 5 av 8 spel, nästan
  alltid så. Besättningens råd under jakt är de gamla: maskin föreslår djupt och fort (sprint), sonar byter djup
  mot laddningarna. Att i stället smyga under skiktet i 3 kn med jagaren på sig är ett misstag: jagaren har den på
  aktiv sonar och fäller tätt (mätboten `undvik` i `varld.py`, 16 frön: förlorad 13, ja-boten 3, verktyg 1; förut 16,
  12 och 8). **Beredskapen** sjunker fortare efter 3 lugna timmar (halveringstiden
  90 min i stället för 6 h, `area.READINESS_QUIET_S`), mot krisens golv. Scenariernas jagare har inga sådana gränser.
  **Andra ubåtar** (M3b 3.12, `sim/subpatrol.py`, `area.SubPatrol`, händelserna "ubåt" i kalendern): B-36 och en
  amerikansk jaktubåt är i området större delen av tiden, en åt gången var, efter kalendern (B-36 12–20 h i östra
  delen, jaktubåten 10–16 h i den norra där konvojerna kommer in, 2–6 h emellan), aldrig lagda ut för en båt. B-36
  (`foxtrot.FoxtrotAI`) snorklar in från kanten i 7 kn och ut igen, smyger på batteriet i sin ruta och snorklar var
  80–120:e min; staben meddelar alla båtar när den gått in ("B-36 (PROJEKT 641) PATRULLERAR … SKJUT EJ PÅ
  OIDENTIFIERADE UBÅTAR", rutans mitt i plottet). Snorklar den inom 8 nm från en patrullerande jagare eller 15 nm från
  flyget kan radarn se snorkeln: jagaren går dit, pingar och fäller övningsladdningar med signalen att gå upp (som
  B-59 och B-36 i oktober 1962) i 90 min, B-36 ligger djupt och snorklar inte på 2 h, och staben säger det vid nästa
  tillfälle när jagaren hållit den 10 min (`HELD_NEWS_S`; "B-36 RAPPORTERAR … HÅLLS NERE AV JAGARE"). Datumet på B-36
  är jagarens `held_datum`: med det har jagaren inte oss (`World._hunting_us`) hur nära B-36 vi än går, och beredskapen
  stiger inte av det; får jagaren själv en av våra båtar (pingar, utkik, pejling) släpper den B-36 och jagar oss
  skarpt där vi är. Jaktubåten (`subpatrol.PatrolSSN`, Skipjack: 125 + 1,5·fart dB, bättre sonar än vår) patrullerar sin ruta
  i 5 kn; hör den oss följer den på 2 nm och dokumenterar högst 90 min, bryter och lyssnar inte efter oss på en
  timme; att den har oss höjer beredskapen som när en jagare har oss. Den skjuter bara med skäl: i krig (scenariots
  `at_war`, som `varld.py` ger skådeplatsen; i fred aldrig utan att vi skjutit först) när vi sänkt
  ett fartyg i området (fria vapen mot ubåtar, `WorldTheatre._ssn_weapons_free`) och alltid när den hört oss skjuta;
  stark beredskap räcker inte (med den sänkte den 2 av 16 botar utan att någon hört den). Sonar och plottet klassar
  dem som i duellen; de är de svåraste kontakterna (i sjögång 4 hörs B-36 som snorklar ~2 nm på 80 m och ~3,5 nm på
  periskopdjup, på batteriet aldrig, jaktubåten i 5 kn ~0,6 nm och i 12 kn ~2 nm). Sänks B-36 är det ett neutralt
  fartyg. Båten börjar där den började utan dem (jaktubåten räknas inte bland fienderna som starten håller 12 nm från,
  `varld._clear_start`).
  **Spelarnas båtar känner igen varandra** (7.0, 2026-12-20; flera båtar i samma område, `World.separate`): staben
  meddelar varje båt när en annan av våra båtar gått in i området (en ledig båt som ingen tagit räknas inte,
  `WorldTheatre.entered`) och när den lämnat det (slutat, sänkt eller ersatt): "B-130 HAR GÅTT IN I
  KVADRATERNA NORR OM KUBA OCH PATRULLERAR CIRKA 19 SJÖMIL ÖSTER OM ER. SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR." och "B-130
  HAR LÄMNAT …" (`campaign.FriendlyBoat`, `FRIEND_BOAT_TEXT`). Läget är stabens bild av den båten (där den satte den,
  sedan dess senaste rapport, 4 nm osäkrare per timme; `_staff_picture`), aldrig dess faktiska läge; det går till plottet
  som en position med båtens namn, och kunskapen håller namnen (`Knowledge.friendly_boats`, `FriendlyBoatReported`;
  läget glöms när den lämnat). Lämnar båten innan telegrammet nått fram stryks det utan ett ord.
  **Det en annan båt rapporterat** förs vidare ("B-130 RAPPORTERAR KL …", `campaign._relay`): konvojen eller den främsta
  kontakten, framräknad till rapportens tid med rapporterad kurs och fart, σ 1,5 nm + 4 nm per timme som lösningen var
  gammal, högst en timme (`FRIEND_CONTACT_MAX_S`). En ubåt som inte är säkert klassad som främmande nämns inte när den kan
  vara en av våra så långt staben vet (`_may_be_ours`: 5 nm eller 2σ från stabens bild av en spelares båt, B-36:s ruta eller
  väg). Namnen följer platsen
  (`ownship.boat_name`: OWN är B-59, OWN2 B-130, OWN3 B-4 … sedan 7.6; en ensam båt är K-114). Sedan V2 finns 48 namn, tolv
  per hav i världen (`home_names`), och ingen ny båt får ett namn som finns i ett annat hav eller på väg (`names_away`). **Sonar** klassar en annan spelares båt som en ubåt ("möjlig
  undervattenskontakt", "trolig ubåt") och känner igen den först i sista steget: "ubåt, atomdriven, sovjetisk (Projekt
  627)" (`sonar._CLASS_STAGES["sub627"]`), och då är den vänlig i plottet som B-36 (inget hot, inga förslag om undanmanöver
  eller anfall). Jaktubåten klassas som förut. **Torpedrummet** frågar en gång (`confirm_once`) före ett skarpt skott mot
  en ubåt (eller okänd kontakt) som inte är klassad som sovjetisk när staben meddelat en av våra båtar inom 10 nm
  (`OWN_BOAT_NM`, och lägets σ, högst lika mycket till) från plottets lösning, eller från bäringslinjen utan lösning:
  "Kapten, torpedrummet. Staben har B-130 i området, nära S-4. Ska vi skjuta ändå?"; upprepad order skjuter, aldrig
  som förslag. En ubåt som sonar klassat som sovjetisk (en annan spelares båt, B-36) frågas likadant, med eller utan
  stabens telegram: "S-4 är klassad som en av våra: … Ska vi skjuta ändå?" (`torp.own_class`; granskningen av 7.0:
  förut gick skottet mot den utan någon fråga alls). **Starpom** säger i lägesrapporten (och när han lämnar tillbaka befälet) hur många av våra andra båtar
  staben meddelat ("Staben har två andra av våra båtar i området."), ingenting utan dem; ingen räknare på skärmen.
  **En egen torped i en annan spelares båt** (`weapons._hit_boat`) är den båtens förlust som fiendens träff: skrovet
  brister, `OwnShip.update` avslutar dess spel (`lost`, orsak "torpederad", med slutrapporten) och båten tas ur havet;
  skyttens patrull slutar för sig 45 s senare (`goals.OwnBoatSunk`, utfallet `own_boat_sunk`: "K-114 har sänkt en egen
  ubåt. Staben har kallat hem B-59 till Poljarnyj; befälhavaren ska stå till svars.", orsak "B-130 sänkt av egen
  torped", raden "Egna ubåtar sänkta" i slutrapporten, inte bland fienderna). En kärnladdning som sänker en annan
  spelares båt inom 0,6 nm räknas likadant (`weapons._boat_torpedoed`: offret "torpederad", "Egna ubåtar sänkta" hos
  skytten), men kärnladdningens eget slut (`NuclearFired`) är skyttens utfall. De andra båtarna går vidare. Förut satte
  träffen bara `sunk`: den sänkta båtens besättning rapporterade och föreslog vidare utan slut (världsoraklets regel 1
  och 2). En vanlig detonation mot det egna skrovet är heller ingen kärnladdning längre för sonar (`TransientHeard.nuclear`
  ur källnivån; förut räckte signalöverskottet > 160 dB).
  **Krisens kalender** (M3b 3.13, `area.Crisis`, händelserna "kris" i kalendern, `WorldTheatre._crisis`): det som
  händer på fasta dagar och klockslag i spelets historia (kriget från morgonen den 28), i alla frön lika, aldrig för en
  båt. 28 okt 08.00 **blockadlinjen**: karantänen blir blockad, och linjen dras tvärs över lederna mot Kuba i norra delen
  (y 46 nm, x 24–60); två jagare kommer in från norr och patrullerar var sin halva (`pickets`, rutor 2 nm på var sida
  om linjen, 12 kn, pingar, skarpa regler, släpper en jakt 6 nm från rutan); fraktfartygen mot Kuba stoppar vid dem
  och vänder. 12.00 **fartygen vänder**: Moskva beordrar de sovjetiska fraktfartygen mot Kuba att vända
  (`traffic.turn_soviet`): de som är på väg girar hem, och den sovjetiska leden skickar inga fler (som den 24 oktober
  1962). 18.00 **beredskapen** höjs till minst 1,5 och sjunker inte under det (`Readiness.floor`): två patruller som
  pingar, flyget oftare, jaktgrupperna fortare (stabens "ökad" sägs av krisens telegram). 29 okt 00.30
  **huvudstyrkan** för landstigningen avgår längs rutten norr (en styrka som de andra, som staben ger eller berättar om).
  12.00 **linjen flyttas** närmare Kuba (y 22 nm): samma jagare går till den nya linjen. Staben telegraferar varje
  händelse till alla båtar (`CrisisNews`, `CRISIS_TEXT`; linjens ändar räknade från stabens bild av vårt läge, och
  linjen i plottet). Radio Moskva sänder igen från den 29 (`sim/broadcasts.py`). Krigspatrullen (`KARIBIEN_KRIG`) har
  ingen kris. En ny avgång längs en rutt går alltid (förut föll 15 % bort när sidledsspridningen la starten strax
  utanför området, `DEPART_RUN_NM`).
  **Epoken** (7.8, `sim/epok.py`, `World.epoch`; bara haven på servern, `world_patrol_room(…, epoch=True)`): alla fyra haven hör
  till en värld (V1, `docs/historik/PLAN_EN_VARLD.md`) som börjar den 21 oktober 1962 kl 19.00 UTC i **fred**. *Världstiden W* är
  sekunderna sedan dess; havets W är `Epoch.base_s + World.time`. **Krisen** kommer vid W 100 800 (22 oktober 23.00 UTC, när Kennedy talade): staben
  telegraferar karantänen, och beredskapen sjunker inte under 1,0; i Karibien dras karantänlinjen den 24 kl 10.00. Sedan följer den
  de verkliga dagarna (nedan), och den 28 oktober 14.00 UTC (`AGREEMENT_W`) är den **löst**: läget blir `avtal`, beredskapen sjunker
  till noll, staben kallar hem alla båtar, och ett dygn senare slutar världen. **Kriget** kommer av spelarna (nedan) eller av
  en händelse som ingen av dem styr (UT7, nedan): staben telegraferar, jagarna fäller skarpt, jaktubåtarna får krigets regler, och
  krisens kalender ovan börjar (Clyde och Barents: högsta beredskap första kvällen). Då slutar världen en vecka efter
  krigsutbrottet, senast den 4 november (`epok.end_at`). I fred och kris är konvojerna örlogsstyrkor som staben vill ha rapporter om, aldrig
  mål. Klockorna i haven är lokala (`epok.local_time`: `AreaDef.utc_offset_h`, annars longituden/15): världen börjar 20.00 i
  Clyde, 19.40 i Barents, 19.08 i Norska havet och 14.16 i Karibien.
  *Krisen dag för dag* (E3, `sim/krisdagar.py`, `DAYS`, världstid): den 23 avvisar Moskva karantänen, den 24 träder den i kraft (i Karibien
  säger linjens telegram det), den 25 är USA i högsta beredskap (golvet 1,5: en jagare till och aktiv ping), den 26 kommer Chrusjtjovs brev,
  och den 27, den svarta lördagen, skjuts ett U-2 ned (golvet 3,0: ännu en jagare, och ordern att gå djupt och tyst). Telegrammen väntar på
  sambandstillfället, och bara den nyaste dagens ligger i kön. Ett hav som öppnas mitt i krisen har dagens beredskap utan telegram
  (`Epoch.days_w`). Ett krig den 27 tar inte med sig den dagens golv: krigets beredskap är dess egen.
  *Kriget som ingen spelare styr* (UT7, 2026-12-25, `sim/utbrottet.py`): i ungefär sex världar av tio bryter kriget ut av sig självt under krisen, den 24 i 15 %, den 25
  i 10 %, den 26 i 10 % och den 27 i 25 % (`WAR_ODDS`), någon gång mellan `HOURS` (UTC); resten löses den 28. Ödet (`plan`) dras ur världens nummer och ett
  hemligt tal per värld (`WorldState.secret`, `odets_tal` i filen: numret syns i menyn och koden är offentlig) med en egen ström: bestämt när världen börjar, samma efter en
  omstart, en backning och en förlorad fil (haven har talet och `odet_fran` i sina lägen), och oberoende av spelare och medbåtar.
  Lobbyn läser det för alla hav (`WorldState._advance`, steget med `orsak`), ett hav utan lobby själv (`Epoch.number`; None: aldrig). En värld som gick före UT7 får bara
  det som ligger framför den (`odet_fran` i `varldslaget.json`). Händelsen (`CAUSES`: ett sänkt lastfartyg vid karantänlinjen, eld mot ett tankfartyg, strid
  på Atlanten, anfall mot luftvärnet eller en luftstrid över Kuba) är spelets påhitt: ingen verklig person, ingen spelares båt, och slutrapporten säger att krisen löstes i verkligheten.
  Tippar spelarna läget i samma stund är det händelsen som står; spelarna kan som förut ta kriget tidigare.
  *Varningen:* två till fem timmar före hårdnar läget i stabens telegram (ett eget slag i kön, `WARNING`: det och dagens telegram tar inte bort varandra, men en ny dag tar bort en varning äldre än fem timmar) och i Radio
  Moskva (`WARNINGS`, dagen ut och minst fem timmar), lika ofta de dagar inget krig
  kommer (`FALSE_WARNINGS`): hälften av varningarna stämmer. Fiendens beredskap rörs inte av dem.
  *Vändpunkten:* överenskommelsen sänds på långvåg till alla båtar i havet i samma stund, vilket djup de än har, med hemkallelsen. Kriget (också det spelarna tippat) når
  den som har antennen uppe eller flytkabeln vid ytan (högst 50 m, 5 knop, `RadioStation.hears_staff`) inom en halv minut; den som ligger djupt får det vid nästa
  sambandstid, först av telegrammen, eller så fort den kommer upp: staben sänder om (UT7). Till dess vet besättningen inget, inte heller genom en inställd övning eller ett gemensamt uppdrag, vars telegram väntar bakom det, och "Tiden ut" i översikten räknar med havets gamla slut (`Station.patrol_end`); men fienden skjuter redan. Menyn, utanför båten, visar läget genast (`docs/SERVER.md`). I passen, som inte har
  några sambandstider, kommer det genast (`WorldTheatre.urgent`, `stations/passage.py`). Starpom säger ett ord när telegrammet är läst. Resten av kön väntar som vanligt.
  *Radio Moskva* följer världens läge (`krisdagar.moscow`; vid ett krig som ingen spelare styr tiger Moskva i en timme och säger sedan varför), och radion hör dagens nyhet av sig själv en gång när antennen varit uppe en minut.
  Före den hörs Kennedys tal, som öppnar krisen (KT1, `docs/system/besattning.md`, Radiohytten); Moskva svarar dagen därpå.
  *Kamraterna* (KM1, `sim/kamrater.py`): staben samlar de andra spelarnas bragder (`Deed`: `sänkt`, `uppdrag`, `tyst`) i ett telegram,
  högst ett per tillfälle och tre per dygn. En sänkning är känd när båten sänt en rapport som nämner den, en förlorad båt när den varit
  tyst i 4 h (`SILENT_S`); dessförinnan säger staben inget om den. Lobbyn för dem vidare (`bragder` i ordern `varlden`): namnet, havet, vad.
  Slutrapporten vid epokens slut har raden per båt (`contributions`), där också det orapporterade i det egna havet räknas.
  *Slutet* (SF1, `sim/facit.py`): sanningslagret antecknar per båt vem som fann den (hur, avstånd, djup, fart, kavitation, mast), sköt på och
  träffade den, provdjupet, grunden och de egna skotten (`note`, högst 80, samma fynd inom 15 min är ett). Bredvid antecknar `Game` vad plottet
  trodde i samma sekund. (Avståndet efter översiktens villkor, `PlotTeam.shown`: en tappad kontakt har inget, och facit säger att den var tappad.) `build` väljer högst fyra händelser efter utfallet: kedjan före en förlust, det egna skottet och målet, eller
  det närmaste fienden kom. Bara vår båts läge, som havets del; en annan spelares båt nämns med båtens namn.
  *Ett läge i alla haven:* på servern bestämmer lobbyn läget (`server/varldslaget.py`), och epoken är *ledd* (`Epoch.led`): den
  byter bara läge på världens order (`WorldTheatre.world_state`, `Epoch.follow`; genom `Room.world_state`, i rummets journal).
  Utan lobby (testerna, `snabbvarld.py --epok`) avgör epoken själv, med samma regel (`epok.tips`).
  *Skott i ett annat hav:* ett telegram utan båtens namn ("SKARPA SKOTT HAR FALLIT I NORSKA HAVET", `ElsewhereNews`), högst
  var tredje timme (i krig var sjätte), och beredskapen stiger något (`Readiness.hear`): för sig, aldrig över 1,4 (`FAR_CAP`), så
  att det ensamt varken ger aktiv ping eller fler patruller, och utan att flytta tiden för lugnet i det egna havet.
  *Ett datum i alla haven* (V2): världens datum är det längst fram. Ett hav som ligger minst 12 h efter, och där ingen kapten
  varit på 8 h verklig tid, byggs om på världens dag när det öppnas (`omrade.Area._behind`, `_rebuild`; kanterna i
  `server/varldslaget.py`). Epoken börjar då mitt i läget (`Epoch.begin(state=…)`, `Epoch.open`): krisens och krigets händelser
  räknas från när läget började, som i ett hav som var öppet då, och det som redan skett är gjort utan telegram
  (`WorldTheatre.already`): linjens jagare på plats, beredskapens golv höjt, styrkor som gått in och fartyg som vänt är borta.
  Båtarna börjar på områdets inträdesplatser med samma namn, skrov, skador, last, timmar till sjöss och använda patrulltid
  (`inpassering.rebuilt`, `World.used_s`; `boat_patrol_end` och `_recall_at` drar av den), och stabens order om ett annat område
  ges igen. Plotten, loggbokens rader, uppgiften och kontakterna börjar om. Starpom säger bara: "Staben har flyttat oss medan
  ni var borta. Det är den 27 oktober." (`passage.rebuilt`). Det skjuts upp medan en spelares skarpa torped går, och medan
  staben är på väg att kalla hem en båt för ett skott eller kärnladdningen.
  *Takten* (V2): det hav som ligger främst (mindre än 1 h efter datumet, tills det är mer än 2 h efter) går högst 10× när en
  annan spelare har en båt i världen och varit inne det senaste dygnet (`WorldState.pace`, `Room.world_cap`).
  *Överfarten* till ett hav med ett annat datum: båten får havets dag, läge, order och två dygns patrull från inträdet, också
  när datumet där är tidigare. Resan berättas med vägen och passet, aldrig i dygn, och dygnen till sjöss räknar bara timmarna i
  haven; ordern i det nya havet säger datumet.
  *Spelarna kan tippa den.* En händelse är en båts skarpa skott och det de sänker; skott tätare än 30 min är samma händelse.
  Händelser från två kaptener, eller tre händelser, inom ett dygn och sedan läget ändrades ger krisen eller kriget i förtid.
  Ett enda skott eller en enda sänkning gör det aldrig, och spelarna tippar högst ett steg per dygn (världstid). Händelserna i
  alla haven räknas ihop: samma spelare i två hav är en kapten, och det är också två nycklar från samma nät. Självförsvar
  räknas inte (`Epoch.defended`; ett skott före angreppet är inget självförsvar, `_defending`), och inte en båt som ingen kapten har haft. Telegrammet säger att skarpa skott fallit, inte vem. Kommer läget i
  förtid flyttas dess händelser tillsammans i hela dygn (`Epoch._schedule`): ordningen, avstånden och klockslagen är kalenderns.
  *Övningsladdningarna* (B1): i fred och kris fäller jagarna bara signaler om att gå upp. En båt som ligger uppe med en jagare
  framme (inom 2 nm, som ser den och inte skjuter; högst en gång per uppstigning) inom en timme efter en sådan nära sig, utan att ha skjutit skarpt det senaste dygnet (inte heller i
  självförsvar) eller nyss blivit skarpt angripen, lugnar läget
  (`Epoch.went_up`, `calms`): beredskapen sjunker till krisens golv, händelserna före räknas inte längre mot nästa läge, och
  staben telegraferar det till de andra båtarna. Båtens egen patrull går vidare. Ett skarpt skott inom samma timme
  (vad det än riktas mot) höjer beredskapen ett steg och väger som två händelser (`HEAVY_WEIGHT`), så att en händelse till från samma kapten
  räcker; ensamt tippar det aldrig (7.8:s regel, behållen av kaptenen 2026-12-22). Uppgången lugnar bara sitt eget hav. Slutrapporten har raden "Läget lugnades".
  *Den som skjuter skarpt i fred eller kris* utan att ha blivit skarpt angripen den senaste timmen kallas hem när torpederna
  gått klart (`goals.PeaceShot`, `peace_shot`; sänkte de något `peace_broken`, `neutral_sunk` eller `own_boat_sunk`), och får
  vänta på en ny båt (`server/hemkallade.py`), också när han lämnar båten medan området är stängt (`Watch.left`). Självförsvar är tillåtet.
  *Kärnladdningen* avslutar bara skyttens patrull, 30 s efter detonationen (`goals.NuclearFired`, `nuclear`), och skytten får
  vänta på en ny båt. Skottet är en händelse med tyngden två (`HEAVY_WEIGHT`), som ensam aldrig tippar läget, också efter ett angrepp: ordern
  förbjuder den även i självförsvar.
  *Slutet:* en vecka efter krigsutbrottet (`epoch_over`), för alla båtar i alla hav. Ett dygn före (världstid) kallar staben hem
  alla båtar, vad deras egen klocka än är (`WorldTheatre._world_ends`). Slutrapporten säger när krisen och kriget kom och vilka båtar som
  utlöste dem, med havet ("K-114 i Norska havet"; raderna "Krisen kom" och "Kriget kom"), eller händelsen som gjorde det (`why`). Sedan börjar en ny värld med nya frön; inget följer med.
  Att alla åtta båtar i ett hav slutat avslutar inte världen: platserna förnyas.
  *Den som går in senare* får en order efter läget med dagens datum (`Sea.wake`, `WorldTheatre.brief`,
  `varld.epoch_order`), och karantänlinjen på kortet där den ligger då (`WorldTheatre.marks`). Kunskapen får epoken bara så och genom telegrammen. Siffrorna är valda, inte
  kalibrerade; `karibien` och de andra världarna utan `epoch` är oförändrade.
  **Riktmärket** (M3b, `varld.py riktmärke`): luckorna mellan nya kontakter, stabens telegram och förslag som inte är
  rutin; målet är dötiden (ja och verktyg högst 30 % av speltiden i luckor över 30 min, vägd median högst 20–30 min).
  Utgångsläget med ja-boten 74 % (krig 52 %), efter 3.8 73 % (rättad 71 %); efter 3.10 i Actions (16 frön) ja
  73 ⇒ 75 %, 80 ⇒ 80 min, verktyg 68 ⇒ 72 %, 74 ⇒ 127 min, och 60–65 % av speltiden i långa luckor medan fienden har
  oss; efter 3.11 (16 frön) ja 78 ⇒ 69 %, 124 ⇒ 66 min, verktyg 72 ⇒ 70 %, 127 ⇒ 85 min, rättad (sonar släpper inte
  en jakt som varit säkert nära efter tre svaga pingar) ja 67 %, 54 min, verktyg 69 %, 73 min; efter 3.12 (andra
  ubåtar) ja 61 %, 50 min, verktyg 64 %, 52 min, rättad (jagaren som håller B-36 har inte oss) ja 64 %, 56 min,
  verktyg som förut; avgångarna rättade ja 62 %, 51 min, verktyg 63 %, 50 min; efter 3.13 (krisens kalender) ja
  64 %, 53 min, verktyg 72 %, 89 min (jakten är kvar som det som står i vägen); slutmätningen efter M3b (3.14, 8 frön
  mot utgångsläget) ja 74 ⇒ 62 %, 83 ⇒ 49 min, verktyg 68 ⇒ 80 %, 76 ⇒ 135 min, målet inte nått (jakten är 47 och 76
  procentenheter av dötiden, natten tommast); siffrorna i `kalibrering/HISTORIK.md`.
  *Flera båtar i området* (M5.4, `World.separate`, `Sea.retire`, `events.Boarded`; servern i `docs/SERVER.md`): med fler
  än en båt (`world_patrol_room(boats > 1)`) slutar varje båt för sig: sänkt, avbruten (`avbryt patrullen`),
  civilt fartyg sänkt med båtens egen torped (`mission["sunk_by"]`) eller hemma (`PatrolGoal`) står i
  `World.boat_outcomes`, båtens spel slutar och båten tas ur havet medan de andra går vidare. Utan epok slutar världen när alla
  båtar är klara, vid havets tid (`sea_end`) eller av kärnladdningen; i den gemensamma världen bara vid dess slut (Epoken ovan). En båt som ingen haft kan
  vänta i vila och gå in senare (`Sea.wake(fresh=True)` ⇒ `Boarded`): sambandstiderna som gått räknas inte som missade,
  besticket räknas från inträdet och tystnaden från nu. Patrullen räknas från inträdet (`mission["boarded_t"]`): staben
  kallar hem 48 h efter det och båtens tid är ute 60 h efter det (`World.boat_patrol_end`), högst till havets egen tid,
  i den gemensamma världen en vecka efter krigsutbrottet (`World.sea_end`, `Epoch.follow`; utan epok 7 dygn, `varld.SEA_S`),
  då havet slutar för alla; stabens kö töms vid inträdet utom blockadlinjens
  läge (`WorldTheatre.boarded`). Slutrapporten är båtens egen (`World.tally`, `mission["by_boat"]`: torpeder, rapporter,
  kontakter, sjunkbomber inom 3 nm, sambandstider från inträdet, råd, uppgifter). En båt som slutat kan ersättas av en
  ny på samma plats (`Sea.renew`, `varld.renewed_boat`: samma namn, ny besättning, eget id). Med en båt (scenariot
  `karibien`, alla scenarier) som förut.

- **Clyde i världen** (`clyde-varld`, 7.1 steg 3, 2026-12-21; `area.CLYDE`, `varld.build_world`, `campaign.WorldTheatre`):
  Firth of Clyde som världens andra område, **i fred** (`AreaDef.at_war` False): ordern är att patrullera i
  mynningen, lyssna efter de amerikanska Polarisbåtarna och rapportera, inte skjuta (`PeaceBroken`, och i världen
  kallas bara skytten hem: `goals.PeaceBroken` med `world.separate`, `world.end(…, boat=)`). På servern är det
  området `clyde` (`omrade.WORLD_AREAS`), med epokens dag och läge; `clyde-varld` är samma hav med en båt och utan epok (`WORLD_SCENARIOS`), för mätningarna. Havet är Clydes (botten och det fasta kortet, tidvattnet, molnen,
  hydrofonlinjen och patrullbåtarna, trålarna, trafiken och färjan, depåfartyget i Holy Loch) och båten börjar i
  mynningen på minst 100 m vatten, söder om bevakningen (Inträdet, nedan).
  **Kalendern** (`area.Transit`, `Calendar` "transit"): en utgående Polarisbåt längs `clyde.POLARIS_ROUTE` första gången
  efter 2–4 h och sedan var 16–30 h, en ingående längs vägen baklänges efter 8–20 h och sedan var 16–30 h, båda 10 kn
  (den utgående 5 kn de två första benen); `TransitAI` som i scenariot. Staben ger dem inte som en vanlig uppgift
  (`campaign.ASSIGNABLE`; inspelningen är ett eget uppdrag, se Clydes uppdrag); de är **underrättelser** oavsett räckhåll, en gång per båt ("AMERIKANSK UBÅT AV TYP POLARIS
  … KURS CIRKA 200, FART 10 KNOP. UTGÅENDE."), med stabens fel 1 nm (`INTEL_SIGMA_NM`). Uppgiften är borta när vägen
  är slut (ute till havs eller inne i Holy Loch); en ingående som börjar utanför området är inte borta för det. Den
  ingående förtöjer vid depåfartyget när vägen är slut (`Transit.moor`, `TransitAI.moor`: fart 0, sorten "moored") och
  tas bort när ingen båt är inom 15 nm; förut gick den vidare i 10 kn, ut ur Holy Loch och ned i firthen.
  **Bevakningen och beredskapen** (`area.PatrolDef`): patrullerna går ut från baserna (Holy Loch och söder om mynningen)
  till rutorna i farleden och mynningen (patrullbåtar eller jagare, 0 i lugn, en till per 1,5 steg, högst 3), och
  jaktgrupperna efter en pejling går ut från basen närmast pejlplatsen. I fred har alla insatsreglerna "signal"
  (övningsladdningar och undervattenstelefonen, `WorldTheatre._roe`). En jagare eller patrullbåt som hör ett skott
  blir skarp (`DestroyerAI`), och går tillbaka till "signal" en timme efter att den sista torpeden var i vattnet om den
  inte har en båt (`PEACE_LETHAL_S`, `_calm_down`): förut var den skarp för gott, och bevakningen fällde skarpt mot de
  andra båtarna långt efter att skytten kallats hem. I krig gäller "lethal" som förut. I lugn lyssnar hamnbevakningens patrullbåtar,
  med beredskap pingar de. En grupp som går hem går till närmaste basen och tas bort när den är framme (`HOME_NM`
  0,6 nm, `_gone_home`), också med en båt nära: i ett litet område låg de annars kvar vid basen hela natten. I fred
  för signalladdningarna inte jakten framåt (`DestroyerAI.practice_counts`): har jagarna hållit båten nere i 2 h
  (`PEACE_GIVE_UP_S`) utan att den gått upp bryter de och går hem; hydrofonlinjens patrullbåtar stannar i sin ruta
  och tar upp nya jakter efter en timme (`PICKET_REST_S`). Förut låg en jaktgrupp över ja-boten på botten i Clyde
  hela natten. **Handeln**: i världen tas fartyg som förtöjt i Greenock bort efter 2 h när ingen båt är inom 15 nm
  (`TrafficDef.moored_gone_s`, `AreaDef.make_traffic(world=True)`); scenariot som förut. Färjan går bara första
  kvällen (`lane_until`). Karibien är oförändrad (krig, `roe` "lethal", jagarnas baser långt utanför området).

- **Barents i världen** (`barents-varld`, 7.2 steg 3, 2026-12-21; `area.NORD3`, `varld.build_world`,
  `campaign.WorldTheatre`): packisen i Nord-3 som världens tredje område, **i fred** (24 oktober; på servern, som
  området `nord3`, epokens dag och läge). Havet är Nord-3:s: det fasta kortet, packisen som driver mot 200° i 0,25 kn, isens ljudprofil och
  polarnatten. Drivstationerna Nord-7 (sovjetisk) och T-3 (den amerikanska isön) driver med isen (`AreaDef.stations`,
  `area.IceCamp`, `arctic.IceCamps`). De börjar uppströms i norr och är kvar i området patrullens 60 timmar (Nord-7 i
  ~72 h); i ett hav med flera båtar (en vecka, `SEA_S`) läggs en station som drivit ut ut igen där den började, och en
  båt som går in senare får dem i ordern där de ligger då (`varld.renewed_boat`). T-3 är en `arctic.ForeignStation`:
  sonar klassar den som "dieselgenerator, främmande isstation", aldrig som drivstationen, så navigatören tar den aldrig
  för Nord-7. Nord-7 är en plats på kortet, inget mål: navigatören föreslår inte att gå dit och inte ytläge vid den,
  om inte kaptenen beordrat `drivstationen` (`NavigationStation.station_task`; Arktis har uppgiften "station"). Båten börjar i
  söder eller väster, utanför jaktubåtens ruta (Inträdet, nedan). Ordern säger: spana under isen, oupptäckt, och sänd bara från vakar och
  råkar.
  **Kalendern:** en amerikansk jaktubåt (`area.SubPatrol` "ssn", `subpatrol.PatrolSSN`) patrullerar kring T-3, 10–16 h
  åt gången med 2–6 h emellan, och kommer in från norr. I fred följer och dokumenterar den, och skjuter bara om den
  hört oss skjuta.
  **Beredskapen under isen** (`WorldTheatre.under_ice`): inga jagare patrullerar (`_patrol`), och det finns inget flyg
  och inga helikoptrar. Efter en pejling eller en sänkning leder fienden den närmaste jaktubåten i området till sin
  bild av platsen (`_sub_search`). Där patrullerar den en ruta, fixets σ + 1 nm åt varje håll, så länge beredskapen
  säger (som jaktgruppernas `SEARCH_*`), och går sedan tillbaka till sin egen ruta (`SubSearch`, `_sub_searches_done`).
  En ny pejling flyttar sökningen. Finns ingen jaktubåt i området kommer en in från områdets ubåtspatrull (spärrtiden
  `HUNT_GAP_S` efter beredskapen, som jaktgrupperna). Stabens telegram om beredskapen talar om ubåtar under isen
  (`ICE_NOTICES`). Att jaktubåten har oss höjer beredskapen som förut (`_seen`).

- **Hamnen och provturen** (`kola` på servern, scenariot `provtur` med en båt, 7.6, 2026-12-21; `sim/scenario/hamnen.py`):
  **verkstad sedan H2**: spelarna börjar i ett av haven, och `kola` öppnas bara på en lokal server med `K114_HAMNEN=1`
  (`docs/SERVER.md`). Kolafjorden (`area.KOLA`, 8 oktober, 10.00), byggt som övningen men utan `WorldTheatre`: fred,
  inga fiender, inga sambandstillfällen, övningstorpeder i tub 1 och 2. `harbor_room` lägger 1–8 båtar vid kajen
  (`berth`: västra stranden, 0,1 nm isär, fören mot farledens första punkt). `OwnSystems.moored`: strömmen tar inte båten,
  `Sea.wake` flyttar den inte (`safe_place`), och en ny båt får samma plats (`renewed_boat`). Fart framåt lossar.
  Är alla åtta platser tagna får en ny spelare platsen efter den förtöjda båt vars kapten varit borta längst
  (`Area._reclaim`); en båt som lagt ut tas först när kaptenen varit borta ett dygn, som i haven (7.10, `docs/SERVER.md`).
  De förtöjda båtarna är inga kontakter för varandra (`boats_in_view`, sonar): annars plottade åtta båtar varandra vid
  kajen, tio gånger dyrare för servern. Den som lägger ut syns och hörs.
  Provturen är övningsledarens steg dyk, fix, framme, provdjup och lyssna (`TRIAL_STEPS`, `stations/training.py`);
  En ensam båt är då klar (den har 12 h på sig); i världen ger staben genast ordern till Norska havet (Överfarten),
  och havets tid gäller.
  Ja-boten (4 frön) gör rundturen och hela provturen på drygt två timmar.
  Rundturen och genomgången: `docs/system/besattning.md`, Starpom vid kajen.

- **Överfarten** (7.7, 2026-12-21; `sim/overfart.py` tabellerna, `stations/passage.py`, `scenario/inpassering.py`,
  `campaign.WorldTheatre`, `server/overfarter.py`): vägen Barents – Norska havet – Firth of Clyde – Karibien, och från verkstadens
  hamn till Norska havet (`HARBOR_LEGS`;
  `LEGS`: dygnen 1, 2 och 9 (bara för väntan, inget spelaren ser), passet, kanten ut och rutan in). Bara i världen med flera båtar (`World.separate`);
  ensamma patruller och scenarier är orörda.
  **Staben** (`Assignment.transfer`): efter provturen (telegrammet kommer genom SKR-112), när patrulltiden i området är ute
  (`ONWARD`; från Karibien, eller med för skadad eller tom båt, hem som förut), eller på kaptenens begäran: `begär clyde`
  sänds som en rapport (pejlrisken också), och svaret kommer vid nästa sambandstillfälle. Längre bort än grannen: ett
  område i taget (`bound`), utan patrull på vägen. `Knowledge.transfer` och ordern `överfart`.
  **Navigatören** föreslår kursen till kanten (`route_to_edge`, var 15:e min), dykning om vi är uppe, och `överfart` när
  besticket är inom 1 nm från kanten. Inte i ytläge, under jakt eller med en torped i vattnet.
  **Passet** (Björnöpassagen; Grönland–Island–Storbritannien): starpom frågar en gång, `ja`/`djupt` eller `nej`/`fort`.
  Djupt hörs i 15 %, fort i 60 % (`DETECT_P`); har någon oss när vi går ut följer de med.
  Räknat ur valet och fröet, inget simuleras. Hörda: beredskapen i målet höjs och en jaktubåt ligger 2–3 nm akterut
  (`SubFleet.shadow`); starpom säger vad som märktes. Mellan Clyde och Karibien finns inget pass.
  **Packningen** (`pack`/`fit`): namnet (nytt nummer om någon i målet har det), skrovet, systemen (reparerade till det de
  går att reparera till), torpederna och skenmålen (tomma tuber laddas på vägen), och timmarna till sjöss i haven (inte resan, V2),
  som loggboken visar som "Dygn till sjöss". Patrullens tid börjar om. Loggen (LB3, `patrullogg.py`)
  följer med som en packad text, med tiderna i kalendern, och går till den nya båtens loggbok (`bring_log`), aldrig till scenariot eller journalen.
  Klockslagen är de som gällde när raderna sades: går målhavets klocka efter (Karibiens gör det mot Clydes) ligger de framför nu, och raderna är märkta med sitt hav (`EARLIER`, `PatrolLog.seas`; `fore` till
  klienten) så att inget jämför dem med klockan här. De stympade telegrammens hela text (`RadioStation.keep_whole`) följer med för engelskan. Båten kommer in vid målets eget datum, vid kanten den kom från.

- **De spelade passen** (V4, 2026-12-23; `sim/passteatern.py`, `scenario/passen.py`, `area.BJORNO` och `area.GIUK`): Björnöpassagen
  och Färö-Islandspassagen är egna områden, 24 × 24 nm, som kaptenen för båten igenom. De är mellansteg på överfarten, aldrig mål:
  `LEGS`, `next_step`, `ONWARD` och `begär` känner dem inte, och resan delas i två halvor (`PASS_LEGS`; packningens `final` är havet båten ska till).
  **När passet spelas** (kaptenens beslut): när han själv begärt resan (`Assignment.requested`). Skickar staben båten vidare på egen hand tar
  starpom den igenom med det uträknade passet, som förut (`resolve`). Så också för omplacerade båtar, ett fullt pass, för lite minne (`overfart.past`)
  och båtar som redan var på väg.
  **Passet:** ordern gäller från första sekunden. Inga uppgifter, konvojer, patrulltid, hemkallelser eller omplaceringar (`PassTheatre`).
  Starpom föreslår smygmotor, 200 meter och 5 knop. Krigsutbrottet kommer på långvåg, utan mast (`urgent`).
  **Linjen** (`PassLine`): en hydrofon var 2,0 nm på 40 m djup tvärs passet. Smygande båt hörs på knappt 0,2 nm, 16 knop på turbinen på drygt 5.
  Bara fartyg inom 2 nm från en hydrofon höjer dess brus (`noise_nm`): med hamnlinjernas 5 nm dövade bevakningsfartygen sin egen linje.
  Hör den oss får fartygen veta det efter 3 min och på nytt var 5:e min, och flyget sätts in dit. Ett bevakningsfartyg i fred och kris, två i krig; ett flygplan i taget.
  Ett fartyg bryter jakten efter tre fällningar med skarpa (`GUARD_PATTERNS`; i haven sex) och vilar fyra timmar (`GUARD_REST_S`; i haven en): att bli hörd ska kosta en jakt, inte båten.
  **Luckan:** går ett handelsfartyg över linjen nära oss drunknar vi i dess buller. Navigatören räknar det ur plottets lösning, föreslår en fart
  (3–7 knop) som tar oss över inom 2 nm från fartyget, eller ber oss hålla farten, och säger hur säker bedömningen är. På djupet hörs fartygen sent, så det blir av i ungefär vart
  femte till tionde pass. Farten är aldrig högre än framdrivningen klarar (smygmotorn 5 knop), och 2 nm förbi linjen föreslår han 5 knop igen om vi saktat.
  **Full fart, bara i krig** (kaptenens beslut 2026-12-23): hörs båten i mer än 12 knop (`FAST_KN`) i en minut räknar landstationen ut kurs och fart (`_velocity`), på nytt varje
  minut. Felet växer med avståndet till hydrofonen och krymper medan båten hörs (`TRACK_ERR_F`), och den räknas som snabb först när deras skattning minus felet är över gränsen. Ett fartygs
  egna ekon ger en fart när de spänner minst 90 s (`ECHO_SPAN_S`), och farten gäller i högst fem minuter från att den mättes (`KEEP_TRACK_S`). Fartygen (`_Ahead`) går i full fart till en plats framför båten, saktar till 10 knop när den är inom 3 nm på väg mot dem, och fäller med
  förhåll för laddningarnas sjunktid. Håller båten kurs, fart och djup väger varje nytt eko mindre och felet krymper; ändrar den något släpar beräkningen.
  Mot en snabb båt är mattan längre (`CARPET_F`), och fem fällningar räknas inte av förrådet (`FAST_FREE`). Under 12 knop, och i fred och kris, gäller allt som förut.
  Besättningens råd i ett pass är aldrig fortare än 10 knop (`stations/passage.PASS_RUN_KN`: sprinten under jakt och starpoms fart på `direktiv snabb`), så att den som
  följer dem aldrig tas för en snabb båt. Går vi redan fortare när jakten börjar föreslår de att vi saktar. Har vi gått minst 12 knop den senaste kvarten säger starpom en gång att det troligen
  var farten de hörde (`_speed_heard`), och det står i lägesrapporten efter passet. Har vi redan saktat säger han "håll farten nere", och under en kvart från det vi senast gick så fort
  (`was_loud`) föreslår vakthavande bara djupet, eller en kurs bort från pingaren när vi redan är djupt nog, inte turbin och fart 10 igen, också när rådet redan låg i kön. Faller laddningarna nära gäller rådet om fart ändå.
  **Besättningens råd i passet:** ingen föreslår en fix (`FIXES`; kaptenen får beordra en). Plottets ben är en plan: tio minuter, inget från sonar emot, sedan
  "Tillbaka på vår väg" från navigatören, och nästa ben tidigast 35 min efter det förra (`on_leg`, `leg_gap`). Inom 3 nm från hydrofonlinjen, eller där kortet är för grunt för djupet, föreslår ingen en gir (`at_line`, `_shoal_near`), och sonar följer samma plan (`hold_course`). Ryggen i Färö-Islandspassagen
  tas i ett steg ur kortet 6 nm framåt, och djupet föreslås igen när den är passerad (`_ridge`).
  **Vad som märks sedan:** har linjen, fartygen eller flyget haft oss är vi väntade i nästa hav (sanning, `detected`). Starpom säger det bara om besättningen
  märkt det (`noticed`).
  **Vad som är historia:** enligt sökträffar (sidorna är inte lästa i sin helhet) kom den norska anläggningen vid Andøya i drift 1963 och
  linjerna mellan Grönland, Island och Storbritannien 1966, från Keflavik; en brittisk station på Shetland nämns från 1955. Att hydrofoner låg tvärs just de här passen i oktober 1962 är **spelets antagande**, liksom
  antalet fartyg, bottnen och trösklarna; därför säger ordern att uppgiften är osäker. Spaningsflyg från Nordnorge (333-skvadronen) och Keflavik 1962 finns i samma sökträffar.

- **Scenariernas upplägg i världen** (9.1, 2026-12-22; `sim/scenario/varldsupplagg.py`, sanning): ett scenarios styrkor läggs
  ut runt en båt i det levande havet med scenariernas egna byggare, som en rörelse bland de andra (`Theatre.tasks`, `Task.setup`,
  `Task.boat`). `refusal` säger varför det inte går nu (område, båten, pågår, krig, natt, fart), `possible` vad som går, och
  `lay_out` lägger ut det eller ger None när det inte ryms; då är världen oförändrad.

  | Upplägg | Scenario | Hav | Kräver | Var |
  |---|---|---|---|---|
  | `konvoj` | konvoj | karibien, norska | krig | kommer från 13–20 nm längs områdets rutter, passerar på 1,5–5 nm |
  | `styrkan` | krig | karibien, norska | | som konvojen, från 12–16 nm |
  | `karantän` | kuba | karibien | | en jagare 12–13 nm bort, patrullerar 20 × 20 nm kring båten |
  | `jagade` | jagad | karibien | | två jagare från 9–11 och 12–14 nm mot en pejling med σ 1 nm |
  | `ankarplatsen` | sundet | karibien | | 3–5 fartyg och en patrullbåt 9–13 nm bort, på det grundaste, i 6 h |
  | `polaris` | clyde | clyde | natt tills den passerat, och 30 min | ut från Holy Loch efter 5–20 min; kalenderns avgång, tidigare |
  | `packisen` | arktis | nord3 | | jaktubåt 9 nm från Nord-7, på väg dit |
  | `duellen` | duell | norska, nord3 | krig | jaktubåt 1,5 nm från T-3 eller en punkt 4–6 nm bort, skjuter |
  | `jakten` | duell | norska | | som `duellen`, men skjuter bara om den hört oss skjuta (9.6) |
  | `svansen` | svansen | norska | minst 5 kn | jaktubåt i den döda sektorn, högst på 280 m; skjuter bara i krig, följer annars |

  Varje ytfartyg, också eskorten och patrullbåten, börjar minst 8 nm från båten och ubåtarna minst 4 (inte svansen), långt från
  andra spelares båtar (`apart_nm`, `start_clear_nm`), 1,5 nm från andra fartyg och i djupt nog vatten;
  uppläggen vrids kring båten tills de får plats. Slumpen är egen. Staben ger uppgiften bara till båten den är till för, så länge den är till sjöss (`WorldTheatre._reserved`); de andra får en underrättelse
  ("EN ANNAN BÅT HAR UPPGIFTEN." i stället för "UTOM RÄCKHÅLL FÖR ER."), också inom räckhåll. Den säger inget om jagarna och
  ubåtarna än (`UNTOLD`). Jagarna är gäster (`guests`): de går hem efter 3 h eller när de bryter jakten; ubåtarna går ut efter
  6 h. Bara en Polarisbåt är på väg i taget: kalenderns utgående som annars gått under tiden blir uppläggets, och skulle en
  ingående komma under tiden läggs inget ut. Staben lägger ut dem som uppdrag sedan 9.2 (nedan), och ett uppdrag för två (`Setup.captains`) bara när så många
  kaptener är inne. Prova med lägesbyggaren.
- **Stabens uppdrag och takten** (9.2, 2026-12-23; `sim/uppdrag.py`, sanning, `TaskingMixin` som `WorldTheatre` ärver; bara i
  hav med en epok, scenarierna är som förut):
  - *Fördelningen* (`_pick`): ett uppdrag i taget per båt, aldrig samma mål åt två båtar till sjöss (`_taken`, också fartygen: följer
    en båt konvojens eskort får ingen annan konvojen); den andra får en
    underrättelse. Vid ett sambandstillfälle får en båt utan uppdrag ett: en av kalenderns rörelser högst en timmes gång bort
    (`PACE_REACH_S`, annars i världen 4 h), eller ett upplägg runt båten (9.1, högst ett per 3 h), eller **följ** (närmaste
    jagare eller patrullbåt inom 12 nm; inte under isen, där ubåten är för tyst och rapporten kräver en öppning) eller **bevakning** (en post vid en led 3–6 nm bort, minst
    15 nm från de andras uppdrag, i små hav en fjärdedel av havet). Inte samma slag två gånger i rad om det går. Inget anfall i
    fred och kris.
  - *Anfallen i krig* (UT6, `_attack_task`): en kapten som haft minst ett uppdrag i havet (`ATTACK_FIRST`, också före kriget), och sedan tre andra sedan det förra
    anfallet (`ATTACK_EVERY`), får härnäst en konvoj: kalenderns om hon når den, annars `konvoj` runt båten (högst ett upplägg per 3 h, som förut). Aldrig två
    anfall i rad om något annat går att ge, aldrig åt en båt som ska hem för torpedernas eller skrovets skull. Ett ohört anfall dras tillbaka när
    tillfället missats och stabens bild av båten är osäkrare än `OWN_KNOWN_NM`, och inget nytt ges förrän båten hört staben (`Assignment.unheard`). En
    missad sambandstid utan väntande order hindrar inget: en osäker bild stänger bara av kalenderns konvojer (`_astray`), och upplägget läggs ut runt båten.
    Inget anfall på tur de sista två timmarna före hemkallelsen (`ATTACK_LEFT_S`); kaptenens egen begäran prövas som förut. Medbåtarna får inga konvojer
    utlagda. Bara Karibien och Norska havet har konvojer. I Clyde och Barents finns inget att ge: trånga vatten med patrullbåtar och Polaris, där ordern är
    inspelningen, och packisen, där jaktubåten är duellens och bevakningens sak. Där får fienden angripas efter de andra ordrarna, som förut.
  - *Följ* är klart när en rapport vi sänt bär fartyget (`rapporterad`), missat efter 3 h. *Bevakning* är klar när vi
    rapporterat ett fartyg från posten eller legat där en timme (`genomförd`, stabens radie 5 nm), missad efter 4 h. Ombord
    räknar radion timmen efter besticket (3,5 nm) och säger till (`radio.post_done`); ordern blir då patrull. Går klockslaget i ordern ut innan dess, också på väg dit, säger
    vakthavande det (`off.task_time_out`), och ordern blir patrull. Har båten vilat gäller den nya fristen ombord (`DeadlineMoved`).
    En rapport som sänts på väg till posten räknas varken ombord eller hos staben (`_post_reported`).
  - *Den som kommer in* får sin order 90 s efter inträdet, när den hemliga ordern är läst (`passage.ORDERS_S`; `_entry_task`, genom `standing_orders`): spaning, foto, följ eller bevakning, aldrig
    ett anfall, också strax före ett sambandstillfälle (`_staff` väljer inget så länge `Assignment.entry` gäller). En ny kapten som får båten visad (rundturen, manöverprovet, frågan om det första uppdraget) får den när det är klart, senast efter 25 min;
    säger han ja till det första uppdraget kommer det genast, vad som än är kvar att visa
    (`PassageStation._shown_around`), och styrkan läggs ut först då: annars avbröt dess pingar manöverprovet. Platsen väljs också långt från de andras uppdrag (`busy_places`).
  - *Begäran* (`begär uppdrag [spaning|foto|anfall|bevakning]`): se Radion i `besattning.md`.
  - *Takten* (`_pace`): en båt utan kontakt och uppdrag i 20 min får ett handelsfartyg mot sig, som börjar 8–10 nm bort och hörs
    inom ungefär 30 (längs en led om en går inom 5 nm, annars förbi på 1–3 nm); under isen ubåten på väg till drivstationen, högst
    en per 4 h. Bevakningen räknas inte som uppdrag här: på posten ska något komma. Sonar skriver när båten hör något
    (`mission["contact_t"]`), och staben i spelet får aldrig veta det. På väg hem lämnas båten ifred.
- **Det första uppdraget** (FU1–FU2, 2026-12-24; `sim/forsta.py`, `FirstTaskMixin`; ombord `stations/first_mission.py`, se
  Besättningen): ett ensamt handelsfartyg 4–5 nm bort (3,5–6,5 i trånga vatten; till FT2 6–8 och 5–9) i 13–15 kn, helst föröver, på väg förbi båten: "ta reda på
  vad det är och rapportera läge, kurs och fart, anfall får inte ske". Under packisen är det `råken` (9.5). Staben ger det när kaptenen
  bett om det, eller inte svarat på frågan på en minut (FT3; inte under isen) (`first_orders`, `Assignment.first`; `first_ready` prövar det utan att lägga ut något), i stället för den första uppgiften eller den båten har; aldrig åt den som är hemkallad, på väg
  till ett annat hav, har ett uppdrag ihop med en annan kapten eller seglar ihop med en kamrat (`no_first`). Inget örlogsfartyg inom 6 nm från båten den närmaste halvtimmen, som
  de går nu, inget inom 10 (6) nm från fartyget, och 5 nm till de andras uppdrag (`busy_places`). Går det inte får båten sin vanliga order. Klart när en rapport bär
  fartyget (`rapporterad`, ett annat handelsfartyg inom 3 nm duger: ombord går de inte att skilja åt); fel fartyg ⇒ staben säger det och
  uppgiften gäller; missat efter 2,5 h. Staben svarar på samma frekvens. Medbåtarna får det aldrig. Mät med
  `kalibrering/forsta_uppdraget.py`.
- **Fristen från telegrammet** (LA1, 2026-12-26): duellen och avledningen lovar tre timmar från telegrammet, men fristen räknades från när staben skrev ordern, och hördes den ett par
  timmar senare var den nästan slut (norska fred: 39 min kvar till en post 57 min bort). `WorldTheatre.deliver` förnyar dem nu när telegrammet hörs, som för jagarna.
- **Uppdraget och vilan** (L8, 2026-12-24; `sim/vilan.py`, `RestTaskMixin` i `TaskingMixin`; bara med `World.epoch`): förut löpte fristen medan båten
  vilade (`Sea.rest`), och ett foto kunde bli "missad" 30 s efter väckningen.
  - *Bara den egna båten* (`foto`, `spaning`, `råken`, `bevakning`, `fyrar`): fristen flyttas lika långt som båten vilar, högst till havets slut
    (`Assignment.rested_s`, `Task.t_done`; `told_t` rörs inte, så det båten gjort före vilan räknas). Platsen hålls inte så länge (`busy_places`
    hoppar över båtar som vilar): annars fick de som spelar inga uppdrag i Barents. Starpom säger den nya fristen när han lämnar över,
    och under isen har navigatören samma. Tiden då starpom för båten räknas som vanligt. Fyrarna gäller bara så länge det är mörkt,
    `råken` bara om det finns en råk kvar vid platsen, och `spaning` bara om styrkan går att nå.
  - *Mål som rör sig* (konvojen, fraktfartyget, `följ`, linjen, jagarna, svansen, duellen, och `inspelning`, vars frist är Polarisbåtens passage): ingen
    paus. Fraktfartygets frist är 2 h utan foto och 3 h med (`_freight_shot`). Går målet inte att nå, eller är mindre än
    30 min kvar, är uppdraget `avbruten` i slutrapporten (aldrig "missad", och aldrig "undkom" för att skuggaren tappade en båt som vilade), eller `borta` om en annan båt sänkte målet. Starpom säger det, och staben ger ett nytt 45 s efter
    (`PassageStation.AGAIN_S`), utom åt den som är hemkallad eller på väg till ett annat hav.
  - *Gemensamma uppdrag och övningsduellen:* som förut, kamraten väntar inte på en vilande båt. Tester: `tests/test_vilouppdrag.py`.
- **Karibiens uppdrag** (9.3, 2026-12-23; `sim/uppdrag.py`, ombord `sim/stations/freighter.py`): tre egna slag utöver 9.2:s, i tur
  och ordning med dem (det som var längst sedan först, `_given_n`).
  - *Fraktfartyget* (`frakt`, fred och kris): ett sovjetiskt fartyg mot Kuba (`traffic.MerchantAI.soviet`), i dagsljus minst 75 min till,
    9–13 nm bort och på väg förbi inom 5 nm; finns inget sådant kommer ett till, från det håll lederna går, så länge Moskva inte
    beordrat dem att vända. Klart (`rapporterad`) när samma båt fotograferat ett sovjetiskt fartyg (minst god bild) **och sedan** sänt en
    rapport med det, vilket av dem det än är; missat efter 2 h utan foto (det har gått förbi), 3 h med, eller om det sänks. Slutrapporten säger namnet och om det var på väg mot
    Kuba, stoppat eller på väg hem. Fotona ligger i `mission["ship_photos"]`, skilda från ankarplatsens.
    **Ombord:** vakthavande föreslår kursen med förhåll, periskopdjup, titten och `foto`. Flaggan syns på 2,2 nm i dagsljus (0,6 i
    mörker), namnet (påhittat, `SOVIET_NAMES`) läses på en säker bild, inom 1,2 nm. Klassningen blir "handelsfartyg, sovjetiskt" (`ContactTrack.freighter`),
    och staben svarar på rapporten ur den kurs vi rapporterat. Ett fartyg med annan flagg sägs en gång.
  - *Linjen* (`linjen`, Kvadrat 7; kris och krig, när linjen finns): en jagare på linjen inom 12 nm, annars läggs `karantän` ut (9.1).
    Klart när en rapport bär en jagare inom 15 nm från stabens läge; missat efter 4 h. Navigatören föreslår kursen utan marschfart: vi ska
    höra dem först. Efter en jakt får jagaren rapporteras i en timme, också på en dålig lösning om läget är känt på 2 nm
    (`dispatch.reportable`; kvaliteten står med i rapporten).
  - *Jagad* (`jagad`; kris och krig, aldrig som första order eller på begäran): `jagade` läggs ut och staben varnar. Klart (`undkom`) när ingen haft
    båten på 20 min, eller 60 om de aldrig fick den (`goals.ShakeGoal`s regel per båt, ytläget räknas inte); missat efter 3 h.
    Tiden räknas från telegrammet, och är en av dem sänkt ska den andra ändå skakas av. Telegrammet ger jagarnas lägen var för sig
    (`RadioMessage.also`), och vakthavande föreslår en väg undan från båda (`_way_out`: 110° från den närmaste i bäring, eller så långt
    det går, aldrig under 60°) och säger till när vi är fria. Till dess väntar ingen en lägesrapport (`RadioStation._report_due`).
  - *Ankarplatsen* är basen Guantánamos i telegrammet, och en ny fotouppgift vill ha nya bilder. *Konvojen* är 9.1:s, bara i krig.
  - Navigatören föreslår inte `anfall S-x` i världens fred och kris, eller medan ordern är ett av stabens andra uppdrag.
- **Clydes uppdrag** (9.4, 2026-12-23; `sim/uppdrag.py`, ombord `sim/stations/navigation/staff_tasks.py` och radion): två egna slag,
  bara i mörker, i fred, kris och krig. De går före de andra när båten inte haft dem.
  - *Inspelningen* (`inspelning`): Polarisbåten på väg ut från Holy Loch. En av kalenderns tas om den passar, annars lägger en ut
    (`polaris`, 9.1), högst en per 6 h i hela havet. Staben väljer platsen på dess väg närmast båten: söder om hydrofonerna och
    båtvakten, i minst 60 m, med djup hela raka vägen dit och 4,5 nm till andra båtar. Tiden sätts så att båten är framme 25 min före i 6 knop
    (`_passage`). För att väntan inte ska bli tre timmar kan den redan ha lagt ut när ordern ges (`TransitAI.under_way`), aldrig så
    att den dyker upp inom 8 nm från någon båt. Når ordern inte båten i tid drar staben tillbaka den (`_too_late`).
    Klart (`inspelad`) när båten själv har ett band på en Polarisbåt sedan ordern (`mission["recordings"]`, vem och när), vilken
    det än är: de ingående går samma väg, och ombord går de inte att skilja åt. Missat en timme efter passagen eller om den
    sänks. Den får ingen underrättelse om samma ubåt. Medan ordern gäller väntar ingen en lägesrapport: den pejlas,
    och i första bygget fällde jaktgrupperna efter den 6 av 16 band i fred.
  - *Väntläget*: telegrammets läge har passagens tid (i framtiden) och kurs. Navigatören föreslår genast `väntläget`, 0,7 nm vid sidan av
    vägen på 50 m, på smygmotorn om vi hinner och annars på turbinen under kavitationen. Framme hålls läget med **fören mot dess
    väg**: med aktern dit låg den i döda sektorn de sista tio minuterna. De sista 25 min föreslår han djup 50 om radarn drivit oss under skiktet
    eller en fix hållit oss uppe, och sonar jagar inte bäringen medan den är på väg hit (`expects_target`). Hörs den inte 45 min efter
    tiden säger han att den gått förbi (`nav.record.gone`), och ordern blir patrull. Scenariernas inspelning har ingen sådan plats
    och är oförändrad.
  - *Fyrarna* (`fyrar`): en plats 2,5–5,5 nm bort där minst två fyrar syns. Navigatören föreslår periskopdjup och `fix`, radion den korta
    rapporten, som då säger vilka fyrar som lyser (`SentReport.lights`). Klart (`rapporterad`) när en rapport med två fyrar är
    sänd inom 4 nm från platsen (och rapportens osäkerhet). Ombord räknas det likadant (`near_lights_place`): fyrarna syns ofta redan där
    ordern kommer, men en fix eller rapport därifrån löser inget. Missat efter klockslaget i ordern, senast i gryningen.
- **Barents uppdrag** (9.5, 2026-12-23; `sim/isuppdrag.py`, ombord `sim/stations/navigation/ice_task.py` och radion): ett eget slag, `råken`,
  i fred, kris och krig, bara i ett hav under isen. Det går före de andra när båten inte haft det.
  - *Ordern*: staben vill veta om ubåtarna kan gå upp genom isen. Platsen ligger 4–6 nm bort, minst `apart_nm` från andra båtar och
    deras uppdrag, där det finns en råk så stor att skrovet ryms hur båten än ligger (0,08 nm åt alla håll, `wide_lead`), räknad dit isen drivit om
    45 min. Når telegrammet båten när den är närmare än 3 eller längre bort än 7 nm från platsen (stabens bild kan vara timmar gammal) väljs
    en ny 4–6 nm från båten, en gång per sambandstillfälle (det stympade telegrammet och det hela har samma plats), på måfå och sedan i ett
    rutnät över hela ringen; finns ingen drar staben tillbaka ordern och ger en annan (`_ice_due`). Ordern gäller fyra timmar. I krig får fiendens ubåtar angripas, annars inte.
  - *Dit och sökandet*: `sök råk`. Navigatören tar båten till platsen på 60 m eller djupare i 6 knop, 5 om det finns ett hot i plottet, rakt genom
    den och sedan i en spiral som når 1,2 nm efter 45 min; då börjar han om från mitten, för isen har drivit. Han
    föreslår att stoppa (`vak`) under öppningar på minst 150 m, eller att gå till en han redan loggat, och ytläge när hela skrovet ryms, som vid
    drivstationen. Håller råken inte går han vidare själv (`nav.lead.resume`); går båten ner ur den eller ligger tio minuter på
    periskopdjup utan att vara klar föreslår han `sök råk` igen. Medan radion lyssnar på antenndjup på sitt eget råd väntar han tills radion sagt vad den hörde (`_radio_listens`). Medan han letar föreslår ingen `vak` under en råk under 150 m, och ligger
    vi i råken föreslår ingen en kurs därifrån (`_lead_vetoes`), utom när fienden har oss: då slutar också sökandet. Säger kaptenen
    nej till ytläge ligger båten kvar, och frågan kommer igen var tionde minut. Larmet om att isen driver in kräver här en tydligt för tjock
    lodning (0,3 m över det vi kan bryta) eller tre i rad: nyisen i råken kan vara 0,8 m, och isekolodet visar fel på ett par decimeter.
  - *Ned först*: på periskopdjup eller i ytläge styr `sök råk` ingen kurs förrän kaptenen tar båten ned, och grundare än 45 m går den i 3 knop;
    båda sägs i kvittensen, och navigatören föreslår djup 60 (`nav.suggest.lead_dive`). Tar kaptenen båten grundare än 45 m under vägen saktar den
    till 3 knop, och det sägs. Ur en råk eller från periskopdjup går båten inte framåt förrän den är under kölarna.
  - *Stöten i isen* (`_keel_watch`, alla hav med is, alla lägen på 0–59 m): båten stoppar, och navigatören föreslår djup 60 som larm
    (`nav.suggest.ice_stop`). Han ger aldrig djupordern själv. Vid ja går det som pågick (`sök råk`, `vak`) vidare under kölarna (`nav.ice.on`). Ett
    nej, ett eget grunt djup eller nödblåsning gäller: han släpper det och säger det (`nav.ice.dropped`), och `sök råk` kommer igen efter
    tio minuter. Har fienden oss, eller tar isen emot en gång till på väg till samma öppning, släpps det också. "back 2" och "fart 5"
    föreslås bara efter en stöt djupare än så, där djup 60 inte hjälper. Trycker isen uppifrån medan båten är beordrad djupare gäller ordern (`ice.ice_contact`).
  - *Vidare ur råken*: kursen till nästa uppgift (`nav.suggest.task_dive`) och att lämna platsen efter rapporten (`radio.suggest.leave`) föreslås
    med djupet först och farten när båten är under kölarna (`ice_first`, `_task_dive_watch`, radions `_leave_deep`). Ett kursförslag från stillaliggande
    har alltid en fart. Ligger båten ändå still under isen i 90 s utan att kaptenen beordrat fart 0 föreslår navigatören fart, mot uppgiften om
    den finns (`_still_watch`, bara i världen); ett nej får stå i en halvtimme. Är uppgiften löst (`_task_over`, platsen står kvar på kortet) föreslås bara farten,
    "fart 5" (eller "fart 3" grundare än 45 m): vägen dit hör till sin order och får navigatörens veto, och med platsen i rådet blev båten liggande utan råd (2026-12-29). Tar kaptenen båten ned ur en råk som stängts går `sök råk` vidare genast.
  - *Fixen och tiden*: Kommer ordern på periskopdjup
    medan besticket är osäkrare än 0,8 nm är fixen först. Hinner båten inte fram i 6 knop, eller i den högre
    fart den har, säger han det en gång med farten som räcker om båten klarar den, och föreslår inte vägen (`nav.lead.short`). En högre
    fart som kaptenen satt behålls av `sök råk` när den krävs. Har kaptenen svarat nej eller stoppat själv kommer `sök råk` tidigast efter tio minuter.
  - *Rapporten*: uppe i ytläge vid platsen föreslår radion den korta rapporten när antennen är fri, som då säger hur isen är (`SentReport.ice`). Klart
    (`rapporterad`) när en sådan rapport är sänd inom 1,5 nm från platsen (och rapportens osäkerhet, högst 0,7) och började sändas före klockslaget.
    Ombord och hos staben prövas samma villkor (`dispatch.at_ice_place`). Visar en fix att vi är utanför föreslår navigatören att
    leta närmare. Lägesrapporten vid sambandstiden väntar medan båten stiger i råken. Efter klockslaget är uppdraget missat, och
    navigatören säger att tiden gått ut. Når ordern båten med mindre än två och en halv timme kvar drar staben tillbaka den (`_too_late`).
  - `sök råk` står inte i handboken: den ligger i klientens `ord.json`, och navigatören föreslår ordern själv.
- **Norska havets uppdrag** (9.6, 2026-12-23; `sim/norska.py`, ombord `sim/stations/tail.py`, `sim/stations/duel.py` och radion): tre
  egna slag. Rätt ubåt avgörs av samma funktion ombord och hos staben (`sim/duellen.is_quarry`), på det som står i rapporten.
  - *Svansen* (`svansen`; fred, kris och krig, aldrig som första order eller på begäran, högst en per 3 h): en amerikansk atomubåt läggs i
    vår döda sektor, om vi går minst 3,5 knop. Vakthavande föreslår en gir på 100° och smygmotorn (djup 50, fart 3), en ny gir efter 10 min, och
    bort från en ubåt vi hör. De 10 minuterna räknas från när ubåten senast hördes (hördes den på den här kursen säger rådet det, inte tiden på kursen), och nästa gir går helst inte åt det håll den hördes den senaste timmen,
    eller, har den inte hörts, mot den nyaste kontakten som sonar hör men inte vet vad det är (`_tail_heard`, `AWAY_DEG`). Klart (`undkom`) när vakthavande säger att vi är fria: tysta i 20 min (35 i krig) utan att höra den eller vara
    jagade, och girat minst 45° sedan ordern. Staben går efter det beskedet (`mission["shaken"]`) och räknar inget själv; missat efter 3 h.
    I krig anfaller den om den har oss 40–50 min efter att ordern nått båten (eller efter krigsutbrottet), i fred och kris aldrig.
    Medan ordern gäller väntar ingen en lägesrapport.
    Närmar sig en jagare medan vi ligger över skiktet (plottet säger att den är på väg mot oss, eller pingarna är så starka att den troligen är inom 5 sjömil) säger
    vakthavande det en gång per jagare, med priset för att gå ned: under skiktet når den oss sämre, men ubåten akterut hör oss bättre. Han föreslår inget.
  - *Duellen* (`duell`; fred, kris och krig, aldrig som första order: den som just gått in ska hinna orientera sig): en amerikansk atomubåt vaktar en ruta på ± 2 nm (scenariots är ± 4: den hörs på ~1,5). Vakthavande
    föreslår vägen dit, sökben runt platsen på smygmotorn under skiktet, och kursen till en ubåt vi tappat; radion föreslår rapporten, också på en
    dålig lösning om läget är känt på 2 nm, och på ett fynd som är högst 2 h gammalt. Klart (`rapporterad`) när rapporten bär en ubåt klassad "atomdriven", inte sovjetisk,
    inom 10 nm från platsen; staben svarar inom en minut, också när det är fel ubåt. Missat efter 3 h. I krig får den sänkas, men den skjuter bara om den hört
    oss skjuta, som områdets andra jaktubåtar.
  - *Övningsduellen* (`övningsduell`; fred och kris, två kaptener inne utan uppdrag och utan stabens fråga om ett gemensamt, `_pair_of`, 6–24 nm isär): båda får ordern vid samma tillfälle, med
    den andras namn och en mötesplats mitt emellan. (Ett undantag från regeln att kamraters lägen aldrig visas ombord, bara för övningsduellen: kaptenens beslut 2026-12-23.) Den som först rapporterar den andra har vunnit. En "trolig ubåt" räcker där, och staben, som vet var
    dess egna båtar är, säger till om det är fel ubåt. Oavgjort efter 4 h; inställd när kriget kommer eller den andra kaptenen varit borta i 15 min.
    **Övningstorpederna** (ÖT, 2026-12-24, `torpedo_room/drill.py`): en övningstorped som går under den andras skrov avgör också övningen
    (som `goals.DuelGoal` i rummet), utan skada, sänkning eller dom. Av ordern sätter torpedrummet övningsspetsar på fyra av våra raka 53-61:
    två i tuber (tomma först, annars de högsta) och två i reserv; de skarpa i de andra tuberna står kvar om en fiende dyker upp. Mot en ubåt
    som kan vara den andra (`duellen.may_be_rival`: allt som inte är klassat som utländskt) väljer `eld` och salvan bara övningstorpeder, och mot
    allt annat aldrig dem. En skarp torped frågas om en gång (`torp.drill_live`), och den frågan räcker; bara ett mål säkert klassat som fiende
    långt från våra båtar slipper den. När övningen är slut byts spetsarna tillbaka, men inte under jakt eller torpedlarm. Avgörandet och
    inställandet går genast på långvåg (`TaskReply.urgent`), så att ingen skjuter i en övning som är slut. Fiendens fartyg hör skotten, men blir
    inte skarpa av dem (`Transient.practice`). Går båten över till ett annat hav är spetsarna skarpa igen (`inpassering.LIVE`).
  - Ordern säger hur länge den gäller (`Knowledge.order_until`). Då säger vakthavande själv att tiden är ute och ordern blir patrull
    (`off.task_time_out`); stabens telegram hörs först vid ett sambandstillfälle.
  - Råd som kaptenen inte följer, med eller utan ett nej, kommer allt glesare (`_suggest_task`, högst 2 h emellan) tills vi gjort som de säger.
  - Staben prövar om båten hinner fram först när ett tillfälle gått förbi (`WorldTheatre._missed`), aldrig för det som läggs ut vid båten, och
    ett försök som aldrig nådde båten räknas inte i takten. Är båten sänkt eller omplacerad är uppdraget slut.
  - När ett uppdrag är avgjort går ubåten hem utan att skjuta och upplägget är slut (`_norska_home`).
- **Inträdet i världens områden** (7.9, 2026-12-21; `sim/entry.py`, `AreaDef.entries`, `Leg.entries`): varje område har
  flera inträdesplatser, var och en med sin kurs in. Platsen kräver minst 100 m vatten också en sjömil runt om,
  `start_clear_nm` till fientliga fartyg (12 nm; till en jaktubåt räcker 4 nm, `RETURN_CLEAR_NM`, men det kravet går före
  de andra) och `apart_nm` till de andra båtarna. En av de lediga väljs på måfå. Går inget av de 150 försöken, den plats som är närmast att uppfylla båda.
  **Målet per område** är vad vattnet rymmer med åtta båtar (kaptenernas platser i ett hav, `omrade.BOATS`):
  - Karibien och Norska havet (60 nm): **15 nm**. Karibien har inga platser: första båten mitt i området som förut, de
    andra var som helst minst 5 nm innanför kanten. Norska havet har nio platser i norra och östra halvan, 17 nm emellan.
  - Nord-3 (20 nm): **5,5 nm**. Åtta platser med 6 nm emellan i söder och väster; resten av rutan är T-3:s och jaktubåtens.
  - Clyde: **4,5 nm**. Det djupa vattnet söder om bevakningen är 14 × 12 nm, och åtta punkter ryms där med högst 5 nm emellan.
    `start_clear_nm` är 5: hydrofonlinjens patrullbåtar är aldrig längre bort än så från hela mynningen.
    Där **går gränsen före allt annat** (`entry.FIRM`, 2026-12-25; den bryts bara när jagare täcker hela mynningen): i krig patrullerar beredskapens båtar samma vatten som inträdesplatserna, och
    en plats inom 5 nm från fienden är sämre än varje annan, också en nära en annan båt (`place`, `firm`); båtarna går i sin tur före
    platserna där deras uppdrag pågår. Räcker inte försöken prövas hela
    vattnet kring platserna i ett rutnät (`_sweep`), och där blir avståndet till de andra så stort det går. Finns ändå ingen plats går patrullbåten
    i vägen hem i hamn, som när beredskapen sjunker (`undan.make_way`): bara en som varken söker eller har någon och inte är med i ett uppdrag,
    längre bort än 6 nm och sikten från varje spelare, vars gång och pingar ingen spelare kan höra och vars radar ingen radarvarnare tar
    (`unnoticed`). Annars tas den plats som ligger längst från fienden (4,6 nm i ett uppställt läge); i krig pingar patrullbåtarna ofta, så då hjälper
    det sällan. Efter en förlust (`avoid`, SF1) går 30 nm från slutplatsen före båtarna där det går att nå, men aldrig inom `FLOOR_NM` (1,5) från en
    annan; annars går båtarna före slutplatsen, som är densamma för alla som förlorat en båt.
    Mätt i 47 begagnade krigslägen: under 5 nm 70 av 188 ⇒ 0; priset är båtar som närmast 1,6 nm från varandra (förut 2,9). Regeln går
    på havets nyckel, så ett hav som sparats före den har den också.
  - Från Clyde till Norska havet: åtta platser i två rader längs södra kanten, nästan 12 nm emellan. Till Karibien: nordost.
  Mätt, åtta båtar, 40 frön, närmaste paret i median (som minst), före ⇒ efter: Karibien 9,4 (5,6) ⇒ 14,8 (13,2), Norska
  havet 5,3 (2,0) ⇒ 15,1 (11,2), Clyde 1,4 (1,2) ⇒ 4,8 (4,6), Nord-3 1,8 (1,5) ⇒ 5,8 (3,4; med
  jaktubåten vid en av de åtta platserna får två båtar dela på resten). Priset i de stora haven: när inget
  prövat uppfyller båda kan ett fartyg vara 9,5 nm bort i stället för 12.
  **Den som går in sent:** servern lägger ut alla åtta båtarna när havet skapas, och de vilar tills någon tar dem. Platsen
  prövas därför om när båten går in (`Sea.wake(fresh=True)`, `WorldTheatre.entry_place`): har en annan båt eller ett
  fientligt fartyg kommit för nära väljs en ny. Förut räckte 4 nm. En båt vars kapten är borta räknas som granne, en ledig
  eller avslutad gör det inte (`neighbours`). Besticket följer med, och ingen rapport säger att platsen byttes.

- **Gemensamma uppdrag** (KM2, 2026-12-24; `sim/samarbete.py`, `CoopMixin` i `WorldTheatre`, bara med `World.epoch`): staben frågar två
  båtar utan uppdrag om de tar ett tillsammans. Aldrig som första order, högst en fråga per båt och 3 h (`EVERY_S`), och bara när båtarna är
  inom 28 nm från varandra i stabens bild (`APART_NM`). En spelare går före en medbåt.
  - **Frågan** kommer vid sambandstiden (`RadioMessage.ask`, `stations/radio/coop.py`) och besvaras med `staben ja` eller `staben nej` inom tio
    minuter; radion föreslår ja på uppdragets nivå, aldrig medan de har oss. Svaret modelleras inte som en sändning (som i omplaceringen).
    Tiden räknas för var och en från när den hörde frågan, som telegrammet säger; har den ena inte hört den alls väntar staben tio minuter
    från den andra. Ett nej, från någon av dem, och tystnad ger var och en ett vanligt uppdrag, och beskedet ("DET BLIR INGET GEMENSAMT
    UPPDRAG", `RadioMessage.ask_over`) avslutar frågan ombord också för den som inte hunnit svara: förslaget dras tillbaka. Säger båda ja kommer orderna genast på långvåg (`Assignment.hurry`).
  - *Konvojen* (bara i krig): spanaren (`Task.kind` "spanaren") söker upp den och rapporterar; anfallaren har den som ett vanligt anfall och får
    varje rapport från spanaren genast på långvåg, som konvojens nya läge på sjökortet. Den som ligger längst fram i konvojens väg anfaller.
  - *Avledningen* (inte under isen): den ena spanar eller fotograferar, den andra ("avledning") går till en plats 8–16 nm från målet och sänder
    en full rapport därifrån, som fienden ska pejla.
    Avledaren går helst högst 10 nm dit, annars högst 15 (`DECOY_REACH_NM`). Går konvojen eller avledningen inte att lägga ut när båda sagt ja
    blir det vakten i stället, och telegrammet säger det (`Pair.instead_of`); styrkan som lagts ut åt dem tas bort (`_unlay`).
  - *Vakten*: två vanliga poster, 0,4–0,65 av områdets `apart_nm` isär.
  - **Medbåten** tar den andra rollen när spelare saknas: spelaren har alltid huvudrollen, telegrammen säger "UNDER STABENS BEFÄL", och hon
    skjuter aldrig på konvojen (`medbatar.weapons_free` gäller bara en egen anfallsorder).
  - **Går en bort**: hemkallad eller på väg till ett annat hav (genast), eller borta i 15 min (`AWAY_S`): den andra får veta det på långvåg och
    har uppgiften ensam. Varje del avgörs för sig. Bara avledaren ställs in, när det inte finns någon att avleda för.
    Är den som är kvar redan klar med sin del avslutas uppdraget efter samma kvart, utan ett ord om den andra, och han får en ny order vid nästa
    sambandstillfälle, eller senast 40 min efter att hans del blev klar (GU1, 2026-12-26; förr stod det som pågående så länge kamraten vilade). Tiden borta räknas därför alltid för båda (`Pair.away`).
  - **Det staben inte vet** (GU2, 2026-12-26; förr bara för två som valt att segla ihop) får den andra inte höra. En förlorad båt har för staben bara tystnat: orden och
    tiden är desamma som när en kapten loggat ut. Förloras den medan staben väntar på svaren är den som en som inte svarar, också om den hunnit
    säga ja, och detsamma gäller den som skadats illa eller skjutit sin sista torped tills den själv hört hemkallelsen (`_coop_secret`). När anfallet på konvojen är avgjort ställs spanarens
    del in, men först när anfallaren rapporterat efter det (`paret._coop_known`), eller efter 20 min utan ett ord om hur det gick (`REPORT_WAIT_S`).
    Anfallaren själv väntar inte på det: hans del är klar, och han får en ny order vid nästa sambandstillfälle (`Pair.let_go`).
  - **Den andra dröjer** (GU3, 2026-12-27; samma gräns och samma ord som för två som valt att segla ihop): den som är klar med sin del får veta på långvåg att den andra har
    sin kvar, aldrig vad den gör, och efter 40 min (`paret.WAIT_S`, `_coop_waited`) ett eget, lugnt uppdrag genast. Den andra behåller sin del, också i vakten (här kommer
    ingen fråga efteråt som avslutar den), får inget veta och får den räknad när den är löst. Blir den andra klar, eller är borta en kvart, medan han väntar gäller de 40 minuterna
    ändå, om inte ett sambandstillfälle gett honom något förut. Seglar han under väntan ihop med en tredje kapten hör han ordet, och efter 40 min är han fri för deras gemensamma
    uppdrag; seglar han ihop med just den han väntar på löper tiden vidare. Ett mål som han själv bekräftat på stabens följdfråga (RA2) går före det lugna, som vid varje order, och
    kan i krig vara ett anfall. Det han nu rapporterar från sitt nya uppdrag flyttar inte
    konvojen i anfallarens order (`_friend_report_message`).
  - Undantaget från "aldrig samma mål åt två" gäller bara de två (`mates`). Utfallet står i `World.mission["coop"]`; mät med
    `kalibrering/samarbete.py`.

- **Paret: två kaptener som valt att segla ihop** (BK2, 2026-12-25; `sim/paret.py`, `CompanyMixin` i `WorldTheatre`, bara med `World.epoch`): samma
  gemensamma uppdrag, men kaptenerna har valt varandra, och koden är jaet. De möts genom koden till en kamrat (BK1, `server/inbjudan.py`); gränssnittet
  står i `docs/system/varlden.md`. **Gäller också stabens egna par** (KM2): konvojen ges
  inte om någon av de två är spärrad från anfall (`samarbete._convoy_barred`), och det staben inte vet om den andra (ovan). I övrigt ändras ingen annans uppdrag.
  - **Ordet genast på långvåg** till båda: att de opererar tillsammans, kamratens namn och ungefärliga läge, och varför uppdraget dröjer om det gör det
    (kamraten gör sig klar, senast ett klockslag; en uppgift gäller först). Sedan kommer uppdraget så snart båda är klara.
  - **Klar** är den som är inne, vars rundtur och manöverprov är över (senast efter 25 min, som förut) och som inte har något som ska göras klart: ett
    anfall, en jakt, en duell, det första uppdraget, ett mål ur en rapport (högst en timme), en bild som väntar på sin rapport eller en inspelning vars ubåt går förbi inom
    en halvtimme. Ett lugnt uppdrag ställs in för det gemensamma, och telegrammet säger det. Medan han väntar på en ny kamrat får den andra
    inget annat uppdrag; väntar han på något annat får han ett lugnt, som går att byta.
  - **Ordern läses sist:** besättningen följer den order den läste senast, så svaret på det förra uppdraget ("fortsätt patrullera") läses före den gemensamma (`_order_first`).
  - **Kriget först:** telegrammet om kriget läses alltid före parets order, och inget läggs ut åt paret förrän båda hört om det (en djup båt hör det vid nästa sambandstid).
  - **Valet:** vakten är alltid det första. Sedan det som var längst sedan av vakten, avledningen och konvojen; går det inte att lägga ut prövas nästa. Huvudrollen växlar.
    **Konvojen** ges bara i krig, och bara när ingen av dem var ny när de möttes: botarna löser den inte (`kalibrering/README.md`). Den och avledningen läggs bara ut när
    huvudrollen hinner fram i 6 knop (`MAIN_KN`) på 75 min, och konvojen aldrig om någon av dem missade sin förra order eller ska hem inom två timmar (`_attack_barred`).
  - **Posten** ligger minst 4,5 nm bort där det går, för inom 3,5 räknas båten som framme. Nästa post är alltid en annan än den förra, helst minst 6 nm från den, och
    räknas från posten om båten höll den, inte från ett timmar gammalt läge. Avbröts hans del vet staben inte om han kom fram: då räknas avståndet och ordern från hans senaste
    rapport, som kan vara timmar gammal (telegrammet säger klockslaget), men den nya posten läggs ändå bort från den avbrutna (`Company.posts`).
  - **Går inget att lägga ut** får båda veta det och ett vanligt, lugnt uppdrag genast, och staben försöker igen vid nästa sambandstillfälle.
  - **Väntan:** den som är klar med sin del får veta att kamraten har sin kvar, och väntar högst 40 min (`WAIT_S`). Då avslutas vakten för båda, och frågan kommer. Är det
    huvudrollen i konvojen eller avledningen som dröjer får den göra klart, och den som väntar får ett eget, lugnt uppdrag genast. När anfallet på konvojen är avgjort ställs
    spanarens del in. Hur det gick sägs först när anfallaren har rapporterat efter det (`_coop_known`); hörs han inte av på 20 min (`REPORT_WAIT_S`) sägs bara att
    rapporten inte behövs, och frågan säger att uppdraget är avslutat, inte löst. Radion ombord säger inget klockslag för nästa order medan paret har ett uppdrag: staben hör av sig på långvåg.
  - **Efteråt** frågar staben båda om de vill fortsätta (`staben ja|nej`, tio minuter från att frågan nått var och en). Ett nej skiljer dem åt. Utan svar fortsätter de.
    **En passiv kamrat** håller aldrig den andra: den som två gånger i rad varken blir klar med sin del eller svarar, eller lät postens fyra timmar gå ut och tiger,
    är inte längre med i paret. Andra gången är väntan en kvart. Telegrammet säger vad tystnad betyder för just den båten,
    och skiljer den dem åt påminner radion en gång också medan fienden har oss: då ges inget förslag, och tystnaden vore annars besättningens.
  - **Slut:** ett nej, en passiv kamrat, brutet, borta i 15 min, förlorad, hemkallad eller på väg till ett annat hav. Den som är kvar får veta att de inte längre
    opererar tillsammans, aldrig varför eller vem som sade nej (och att hans uppgift är inställd, om han inte hört det), och har ett uppdrag: det han hade (samma telegram säger om han har det ensam) eller ett nytt.
  - **Det staben inte vet** får kamraten inte höra: hemkallelsen efter en skada bryter paret först när den skadade båten hört den, och en förlorad båt har bara
    tystnat i 15 min. Loggar en kapten ut medan andra spelar för starpom båten i 15 min innan den vilar (`REST_AFTER_S`): för den som väntar tar det ungefär en halvtimme.
  - Slutrapporten och facit säger vem de seglade med, hur länge och vad de löste (inte om paret bröts inom en halvtimme utan ett uppdrag). Mät med `kalibrering/segla_tillsammans.py`; tester: `tests/test_paret.py`.

- **Vad en rapport leder till** (RA1 och RA2, 2026-12-24; `sim/svaret.py`, `AnswerMixin` i `WorldTheatre`, bara med `World.epoch`): staben
  läser spelarnas fulla rapporter och rapporter om en kontakt var 10:e s. Högst en följd per rapport, delat med de andra delarna genom
  `sim/foljder.py` (`taken`, `note`; `World.mission["foljder"]`). Allt räknas ur det som sänts (`Sighting`): läget framräknat med den
  rapporterade kursen och farten, aldrig ur sanningen. Är rapporten fel blir följden också fel. Medbåtarnas rapporter ger inga följder.
  - **Vad staben bryr sig om:** konvoj, tankfartyg och transportfartyg först, sedan främmande ubåt, jagare och patrullbåt. Inte handelsfartyg, sovjetiska
    båtar eller en ubåt som kan vara en av våra, inte det en båt redan har order om (`_known`), och inte samma mål en gång till inom 3 h.
  - **En annan båt skickas** (god lösning; under isen räcker en osäker): en spelares båt utan uppdrag, annars en medbåt med ett lugnt uppdrag, som når målet
    eller dess väg inom 2 h i 8 knop (`_meet`). Ordern går genast på långvåg. Konvojen och transporterna ska följas, i krig anfallas, jagaren
    följas och ubåtens väg bevakas från en post. Uppgiften är en vanlig `Task` med `origin` (vem, rapportens nummer, målet, läge, kurs, fart, σ,
    tid) och utan mål ur sanningen; `at` flyttas med kursen och farten. Den gäller 3 h, står inte still medan båten vilar, och högst en båt i timmen skickas för samma kaptens rapporter.
    En medbåt skickas bara mot det hon hinner (`_staff_can`): konvojen, tankfartyget, transportfartyget, posten på ubåtens väg, och annat i högst 8 knop
    enligt rapporten. Inte jagare och patrullbåtar i fart: dem får en kapten, eller den som rapporterade.
    Och bara när hon hinner till inom 2 sjömil från målet på dess väg (`STAFF_NEAR_NM`): det som redan gått förbi når hon aldrig. Kursen räknar
    hennes navigatör (`kurs mot`, möteskursen); botkaptenen håller 8 knop mot ett mål som går, och lyssnar i 4 när det är
    inom 6 sjömil (`LYSSNA_NM`).
  - **Den som rapporterade** får genast veta vilken båt som går, och sedan hur det gick: den andra båtens rapport om målet ("DET ÄR KONVOJEN NI
    RAPPORTERADE. BRA ARBETE.", med läget till sjökortet), en sänkning när båten själv rapporterat den, att den inte fann målet, inte söker längre eller inte har svarat (tyst hela tiden: då säger staben bara det).
    Tappar båten målet, till exempel för att den jagas bort, föreslår radion ändå rapporten i 30 min (`confirm._sought_kept`).
    Staben säger aldrig att en båt är förlorad. En sänkning räknas bara om fartyget låg där det rapporterade målet kan vara (`near`); annars är
    uppgiften inte löst, och staben säger att båten sänkte ett annat fartyg. En post som är över utan ubåten: "FANN INTE", om båten hört av sig.
  - **Två lediga kaptener** får inte varandras mål: är den som rapporterade framme minst 20 min före den andra kaptenen får den målet själv
    (`_closest`; en medbåt skickas ändå hellre), och den som själv rapporterat ett mål de senaste 10 min skickas inte till någon annans (`_own_find`).
  - **Når ingen dit** och är båten som rapporterade ledig får den målet själv, inte en ubåt (`_take_it`), med order att
    rapportera det igen om en halvtimme (`RadioMessage.again`). Har den ett uppdrag tas den inte från det:
    staben säger "INGEN ANNAN BÅT I NÄRHETEN KAN GÅ DIT" (`_nobody`), och det är rapportens följd. Beskedet kommer ett steg (10 s) senare och bara
    om rapporten inte fått en annan följd, högst en gång i timmen och en gång om samma mål; målet är inte låst för det, och en följdfråga
    får ställas. Inget besked till den som ska tiga eller vars rapport fått ett eget svar (`QUIET`: duellen, övningsduellen, det första uppdraget;
    `Assignment.quiet_t`), och inte när en båt redan har order om målet, också ett med en plats i ordern (`_place_has`). En rapport läses före valet av nästa uppdrag (`_report_unread`).
  - **Följdfrågan** (osäker lösning): högst en per båt och 90 min, aldrig till den som var jagad eller har order att tiga (`QUIET`), inte under isen. Svaret
    avgör: stämmer det får båten målet som nästa uppgift om den är ledig, annars skickas en annan, annars väntar det en timme på att båten
    blir ledig. Var kontakten något annat, eller läget ett annat, skickas ingen. Inget svar på en timme: frågan faller. En
    framräknad gammal lösning är inget svar: något måste ha hörts efter frågan (`Sighting.heard_t`). Samma beteckning ger ingen ny fråga på 3 h.
    Får båten en order att tiga faller frågan (`_silenced`). En god rapport om samma mål, från en annan kapten eller från båten innan den hört frågan,
    avgör den (`_replaces`): rapporten får sin vanliga följd, och den som hört frågan får veta att svaret inte behövs.
  - Medbåten skjuter på en sådan order bara när inget av en spelares mål är inom skotthåll (`medbatar.weapons_free`), och lämnar anfallet om en
    spelare får order om samma mål. Mät med `varld.py takt … medbatar=0,3` (`kalibrering/rapporterna.py`).

- **Lägesbilden** (RA3, 2026-12-24; `sim/lagesbilden.py`, `PictureMixin` i `WorldTheatre`, bara med `World.epoch`): har minst två båtar inom fyra
  timmar (`TOGETHER_S`) rapporterat något inom 15 nm från varandra (`NEAR_NM`, i de små haven `apart_nm`; allt i rapporten som kan vara fiendens, den äldre rapporten där den var, eller dit den hunnit) skriver
  staben en sammanfattning till alla båtar i havet vid nästa sambandstillfälle: hur många båtar, vad, senast när, mitten och radien (2–20 nm, ur
  rapporternas egna fel). Aldrig vem eller var kamraterna är, och aldrig mer än det som sänts: är rapporterna fel är bilden också fel.
  Medbåtarnas rapporter räknas, så en ensam kapten får också bilder.
  - Bilden **ersätter** de enskilda vidarebefordrade rapporterna ur området (`FriendReport`), utom den från båten man har ett gemensamt uppdrag med;
    plottet får de två senaste lägena som förut, ett per båt. Av varje båt räknas den senaste rapporten, med allt den säger om området. Medan
    telegrammet väntar flyttar nya rapporter området, och de kommer inte bredvid det. Samma område sägs igen när något är nytt (fler båtar än
    någonsin, ett slag som inte sagts om det: `Seen.most`, `kinds`) eller efter en timme (`AGAIN_S`), hur ofta en kapten än rapporterar. Bygger en
    ny bild på samma rapporter är det samma område (en konvoj har gått vidare). Högst tre åt gången, de nyaste, också på kortet (`lagesomrade.MOST`). En båt som går in senare får dem som finns.
  - **Sjökortet:** `RadioMessage.area` ⇒ `events.SituationReported` ⇒ `Knowledge.situations` ⇒ `lagesomrade.chart_items`: en ring och ett märke som
    bleknar i tre steg (75 min, 150 min) och är borta efter fyra timmar (`FADE_S`).
- **Högst en följd per rapport** (`sim/foljder.py`): allt staben gör av en sänd rapport frågar `taken` och skriver `note` (båten och rapportens
  nummer ombord). Lägesbilden heter `lägesbilden`, bevisen `bevis`. Har rapporten redan sin följd väntar beviset på nästa.
- **Bilder och bevis** (RA4, 2026-12-24; `sim/bevis.py`, `EvidenceMixin`, i fred och kris): ett foto av en ankarplats eller ett sovjetiskt
  fraktfartyg (minst osäker) *lugnar*, ett band med en Polarisbåt *skärper*. Staben får det med båtens nästa rapport och svarar med ett telegram.
  Högst ett per båt och sex timmar (`EVERY_S`), varje fartyg en gång (räknat när beviset räknas, inte när bilden tas), aldrig från en medbåt.
  - *Beredskapen* i havet där beviset togs: lugnande sänker det som är över golvet till 85 % (`Readiness.ease`), skärpande höjer den hälften så mycket som skott i ett annat hav
    och aldrig dit patrullerna pingar (`FAR_CAP`).
  - *Kriget* tippas bara av skotten. Två lugnande bevis i världen (`PAIR`) stryker i krisen den äldsta lätta händelsen som inte växt på minst en timme, högst en per dygn (`STRIKE_GAP_S`):
    bilderna kan skjuta upp kriget, aldrig orsaka det. I fred stryks inget: en kris av kalendern har inte dygnets spärr, så kriget kunde komma tidigare. Skärpande bevis rör inte tippningen alls.
  - *Radio Moskva* läser ett av de inspelade inslagen först när bevisen under krisens dag väger minst två åt samma håll (`krisdagar.moscow`), och det gäller den
    dagen tills de väger två åt det andra (`bevis.leaning`); staben säger "lyssna på Radio Moskva" bara till den vars bevis pekade dit:
    "Sovjetunionen vill lösa krisen …" eller "TASS förklarar …".
  - *Haven emellan:* lobbyn för bevisen vidare som bragder (`Deed.what` = `bevis`; inget telegram om dem) och stryker händelsen själv
    (`WorldState._evidence`, `lugna`, `struken` och `strukna` i `varldslaget.json`). Världens tid är det främsta havets, så ett struket skott i ett hav som ligger efter
    kan växa än: då räknas det igen, med sin nya vikt. Bevisen har egna platser bland bragderna (`PROOFS_KEPT`) och tränger aldrig ut en sänkning. Slutrapporten säger hur många bevis varje båt sände.
  - Mät båda med `kalibrering/krislaget.py`.

- **Norska havet i världen** (`norska-varld`, 7.4, 2026-12-21; `area.NORSKA`, `varld.build_world`, `campaign.WorldTheatre`):
  världens fjärde område, 60 × 60 nm, **i krig** 28 oktober 06.30, sjö 4 (3–6). På servern sedan 7.7, och i menyn sedan H2,
  där epoken bestämmer dagen och läget: den börjar i fred, och kalenderns konvojer är då örlogsstyrkor.
  Mitten av det är svansens hav. Båtarna börjar i norra och östra halvan, kurs 225
  (Inträdet, nedan). Ordern: patrullera, konvojer och
  styrkor går mot nordost och öster, skona neutrala och fiskebåtar, lyssna akterut efter jaktubåtar.
  **Kalendern:** konvojer från sydväst (var 3–6 h) och söder (4–8 h) och styrkor från väster (5–9 h) mot Norge; inga
  ankarplatser, alltså inga fotouppgifter. Sillfisket i nordväst och norska båtar i sydost; gles neutral trafik längs
  Norge och till Island. **B-94** (Projekt 641) i väster: namnet kommer ur `SubPatrol.name`. Två amerikanska jaktubåtar,
  en i norr och en i söder, som kan vara inne samtidigt. **Krisen:** beredskapen höjs till minst 1,5 den 28 kl 18, och
  huvudstyrkan går in från söder den 29 kl 00.30, med områdets egen telegramtext (`Crisis.text`; Kubas annars). Ingen
  blockadlinje.
  **Jagarna** (`PatrolDef`): 1–4 efter beredskapen, från baserna i söder och öster (Skottland, Norge) och hem dit. Öppet
  hav: ingen gräns kring rutan (`leash_nm` None), och jaktgruppen efter en pejling är redan till sjöss och kommer från en
  slumpad bäring (`hunt_from_base` falskt), som i Karibien. Den som går hem fortsätter 30 nm förbi basen, som bara är en
  punkt vid kartkanten och ingen hamn (`harbor` falskt), och tas bort först när ingen båt är inom 15 nm. Spaningsflyget kommer från väster; inga helikoptrar.

- **Botkaptenen** (M10.1, 2026-12-22; paketet `sim/botkapten/`): kaptenen som styr medbåtarna, de datorstyrda
  sovjetiska båtarna i världen (nästa punkt). Han använder det en
  spelare har, `GameView` (statusraden, översikten, rapporterna på bussen) och de vanliga orderna, aldrig `World`
  (`tests/test_botkapten.py` vaktar importerna och att han inte håller någon referens till spelet).
  **Tanken** är var 5:e sekund (`TANKE_S`): läget (`lage.las`), stabens order, svaret på ett väntande förslag, annars en
  egen order. **Stabens order** är en klass per uppdrag i `uppdrag.py` (`Patrull`, `Spaning`, `Foto`, `Anfall`, `Hem`,
  `Overfart` och en för varje eget slag i 9.3–9.6 och avledningen), funnen ur översiktens ord (`officer.TASK_TEXT`); ett nytt uppdrag är en klass till i `UPPDRAG`,
  och en order han inte känner igen blir en patrull. Med en plats i ordern håller han kursen dit var 10:e minut, 8 kn på
  turbinen och 60 m utanför 10 sjömil, 4 kn innanför, och säger nej till sökben och småfixar på vägen.
  Är stabens läge på en konvoj osäkrare än 7 sjömil har den gått förbi: då släpper han den. Skjuter han inte på ordern skuggar
  han på 8 sjömil. Han går aldrig marschfart på antenndjup (kavitationen), och stannar uppe för sambandet från 10 min före. **Omdömet**
  (`omdome.py`): grundsvaret är ja, eftersom besättningen redan säger nej till det som inte går ihop. Nej till allt som rör
  kärnladdningen (också som egen order: `tillaten` prövar allt han säger), till anfall utan stabens order, till master medan
  vi är jagade, och till lägesrapporten med en jagare på väg mot oss inom 12 sjömil. **Hot:** en hållen jagare på väg mot oss
  inom 10 sjömil (4 när han har målet framför sig) väjer han för innan den har kontakt: 110° från bäringen, 120 m, smygmotor,
  4 kn (samma hot högst en gång i timmen; också "pingarna är
  mycket starka" från någon utan avstånd). Hans egna djuporder håller 30 m till det grundaste kortet visat de senaste fem
  minuterna, och föreslår någon ett djup närmare än 10 m från det svarar han nej och ger samma order på ett djup som går. Avbryter
  han vägen till botten, eller lättar från den, ger han sitt eget djup med farten; är det för grunt för det går han på ordern
  som den är (också undanmanövern för en torped) och navigatören tar båten till ett säkert djup. I ytläge utan skäl
  dyker han själv (`_fran_ytan`): genast till 120 m när de har oss eller ett hot är inom 5 sjömil, annars till 60 m efter 5 min;
  vatten, eld eller rök i båten, ventilation, reaktorn och sambandet (när ingen är nära) håller honom uppe.
  I jakten följer han besättningens råd, utom att lägga sig på botten. **Anfall:** bara på stabens order, och bara på en del av dem (försiktig 35 %, rak
  60 %; `Stil.anfaller`), högst två torpeder per order, på ett klassat transport- eller tankfartyg med god lösning inom 3 eller
  4 sjömil, sedan bort. Av torpedrummets frågor får bara "är ni säker?" om ett icke-civilt mål ja; efter en fråga väntar han 90 s, och
  varnar det för ett annat fartyg i banan eller en egen båt skjuter han inte mer på det målet på den ordern. `Botkapten.vapen = False` tar ifrån honom vapnen helt.
  **Stilen** (`stil.py`) är försiktig eller rak ur fröet: svarstid, hur ofta han tittar, skottavstånd. Slumpen är hans egen
  ström. Han sparas med havet, eftersom han prenumererar på bussen med vanliga metoder; `botkapten_i(game)` hittar
  honom efter en inläsning (anropa inte `ta_befal` igen då). Han gör ingenting medan starpom har befälet, måste köras i samma process som havet
  (`TasksOrdered` och `PositionReported` går inte över nätet) och läser vyernas svenska ord, så hans vy är alltid svensk. Siffrorna i `kalibrering/README.md`.
- **Medbåtarna i haven** (M10.2, 2026-12-23; `sim/medbatar.py`, `server/medbatar.py`, bara i världen): båtar under stabens befäl med
  botkaptenen, så att havet inte är tomt när det är få kaptener. Spelarnas båtar och medbåtarna är ungefär fyra tillsammans: en
  kapten har tre omkring sig, fyra kaptener ingen. I Clyde är det högst en (`AreaDef.staff_most`): med tre blev jaktgruppen kvar längre i det lilla havet och fick tag i spelaren också. En medbåt är en hel ubåt med eget `Game`; vilka de är står i `World.mission["staff_boats"]`.
  - **Spelarna går före.** Staben räknar medbåtarna som luft när den väljer uppdrag åt en spelare (`medbatar.ranks`) och tar tillbaka uppgiften
    från en medbåt som har samma rörelse eller något av dess fartyg ("UPPGIFT n INSTÄLLD. EN ANNAN BÅT HAR DEN", `give_way`). De får
    det som blir över ur kalendern, "följ" och "bevakning", aldrig ett upplägg eller ett fartyg som läggs ut för deras skull.
  - **De tar inte äran.** De skjuter bara i krig, på en anfallsorder de hört och som ingen spelare har mål i (`weapons_free`), och inte med en
    spelares anfallsmål inom 5 nm. Det prövas varje sekund och vid varje skott (`Botkapten.far_skjuta`), också för en order som väntar på att båten
    blir rak: går målet till en spelare mitt i anfallet går ingen torped.
    De tippar inte krisen, och att de pejlas, jagas eller hittas av flyget höjer inte fiendens beredskap (`AircraftAI.found_boats`).
  - **De är våra båtar.** Torpedrummets fråga, sonars klassning, hemkallelsen av den som sänker en av dem: allt som för en spelares båt.
  - **De sägs vara det de är.** Staben samlar det nya om dem i ett telegram: "UNDER STABENS BEFÄL PATRULLERAR I …", "… HAR LÄMNAT …"
    (`campaign.StaffBoats`), och för vidare deras rapporter med "… UNDER STABENS BEFÄL RAPPORTERAR KL …". En som sänkts sägs först när hon missat två sambandstillfällen: "… HAR INTE SVARAT VID TVÅ
    SAMBANDSTILLFÄLLEN". De har läge i plottet som andra båtar, men står inte på världskartan och inte bland kaptenerna i menyn.
  - **I rutan bredvid.** Staben lägger dem så att havet hörs vara i bruk: av de inträdesplatser som duger tar en medbåt den närmast en
    spelare (minst 1,2 gånger områdets avstånd mellan båtar, `beside`), och hennes poster ligger helst 10 nm från stabens bild av
    närmaste spelare, aldrig under 8 (under isen 7 och 5,5, där drar hon inga jagare dit; `post_beside`). Är hon längre bort än 14 nm får hon en sådan post före något ur kalendern (`far_off`).
  - **Jaktgruppen kommer inte till spelaren för hennes skull.** En medbåts pejlade sändning kallar dit jaktgruppen och flyget bara i de stora
    haven och minst 10 nm från spelarna (`draws_hunters`). I Clyde gjorde den annars att spelaren jagades 47 % av tiden i stället för 20.
  - **Staben säger var hon har sin post** ("NY POST UNDER STABENS BEFÄL: … CIRKA 8 SJÖMIL NORR OM ER."), en gång per post och allt nytt i ett
    telegram vid sambandstillfället (`StaffBoats.posts`, `Assignment.posts_told`). Läget går till plottet.
  - **Egna platser** i havet, efter kaptenernas åtta: ett hav vars kaptener är borta har lika många medbåtar som ett tomt.
  - **In och ut:** inträdesplatserna som för alla; hemkallade går de ut själva och följer aldrig med till ett annat hav. Antalet, platserna
    och lasten är serverns sak (`docs/SERVER.md`, Medbåtarna).
  - **Aldrig en nyhet.** Det en medbåt gör står varken bland nyheterna om kamraterna eller i världens slutrapport (KM1), och hon räknas inte
    i takten för flera båtar (KM4). Båtarna ärver platsens namn, och en levande båt med namnet går före: ersätts en medbåt av en med samma namn, eller bär en spelares båt det, säger staben inget om
    den gamla och kunskapen behåller båten, och får en medbåt en förlorad kaptens namn går den båten av världskartan. I facit står "(under stabens befäl)" efter namnet
    (`tests/test_somnar.py`, sömmarna mellan delarna).
- **Kärnvapenordern per scenario** (`Scenario.nuclear_order`, `at_war`; 2026-11-19): kuba, jagad, sundet och
  arktis "bara på order från Moskva" (rådet kan häva det vid skarpt angrepp, se Kärnvapenrådet i
  `docs/system/besattning.md`); jagads andra telegram villkorat (skarpa sjunkbomber); konvojen, duellen och
  svansen förbjudet och krig; övningen förbjudet. T-5 finns i reserven (2) utom i övningen och måste laddas i en tub.
