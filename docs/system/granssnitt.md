# Huvudmenyn och ljudet

Flyttat ur CLAUDE.md (2026-11-18). Arbetsreglerna står kvar där; här är hur systemen
fungerar och deras siffror. Uppdatera här när systemet ändras.

**Klienten och verkstaden** (sedan bytet M8, 2026-12-20, `docs/BYTET.md`): spelarnas meny och ljud är klientens
(`web/client/src/meny.ts`, `src/ljud/`, `tal.ts`), på startsidan. Textual-menyn (`ui/menu.py`) och ljudet i `ui/` är
verkstaden och förlagan: menyns texter exporteras därifrån till `ord.json` (`web/exportera.py`), och klientens ljud
förrenderas ur samma syntes (`web/ljud.py`). Ändras menyn eller ljudet för spelarna: ändra förlagan om texten eller
syntesen bor där, och klienten annars; Textual-versionen får inga nya funktioner (planens beslut 6).

- **Klientens startmeny** (`web/client/src/meny.ts`, sedan UT9, 2026-12-25): ingen väljer hav. ER BÅT överst när spelaren har en ute
  ("Fortsätt i Karibien", markerad), annars **Gå in i världen** (IN1, markerad): staben väljer havet, och beskrivningen säger vilket och varför
  (`gaInText`, ur `staben` i `/k114/omraden`; reglerna står i `server/intradet.py`, och servern väljer på nytt vid inträdet, `docs/SERVER.md` § 3).
  Under den **Världskartan** (V3, `menykarta.ts`: båtarnas namn och hav, bara till att titta på; `docs/system/vyer.md`). De fyra haven på egna rader (`omraden` i
  `ord.json`, kaptenerna i högra kolumnen) finns bara i utvecklingsläget, för proven och en server med `--valj-hav`. `minbat.ts` minns senaste båten (`k114.hamn`:
  havet, namnet, klockan, slutrapportens mening) och vad starpom erbjudit (`k114.erbjudet`), per server och bara i webbläsaren.
  **Bjud in en kamrat** (BK1, `kamrat.ts`) står under "Fortsätt i …" och ombord bredvid "Till menyn" (på telefonen i Hytten), som en ruta över spelet: koden, länken
  och att dra tillbaka den. Den öppna sidan frågar igen var 20:e s: koden är använd, kamraten är inne och väntar (i menyn med knappen Gå ombord), eller den gäller inte längre.
  **Jag har en kod** står under "Gå in i världen". Länken `#kamrat=…` öppnar samma sida av sig själv, efter inledningen för den som är ny,
  och koden tas bort ur adressen när spelaren är ombord eller säger nej. Raderna syns bara när servern säger att den kan (`inbjudan` i läget).
  Väntar båten vid ett fullt hav (`lamnas`) står **Lämna B-59** under "Fortsätt i …", och menyn frågar en gång (`LamnaBaten` i `sidor.ts`: vänta, lämna den,
  tillbaka); staben ger då en ny i ett annat hav. Menyn frågar servern om läget
  var 30:e sekund, och var 10:e när
  den inte svarar (`FRAGA_S`, `FRAGA_NERE_S`); då står `SERVERN_NERE` under sidhuvudet, och inget ensamspel erbjuds.
  **Kriget döljs** (UT10, UT11, `utanKriget` i `meny.ts`): har spelaren en båt ute som inte hört om något krig säger menyn bara världens datum ("Världen (epok 3):
  den 27 oktober."), vilket läge det än är: kris, krig och avtal ser exakt likadana ut, så inte heller det som fattas röjer kriget. Beredskapen följer då fjärrskrivarens
  meddelanden i stället för läget, meddelandena går högst till krisens, världskartans rubrik är datumet, och menyn säger inte att världen snart är slut. Läget filtreras på ett
  ställe, i `nyttLage`: nytt i menyn läser `this.lage`, aldrig serverns svar, och skriver läget bara om `varlden.dold` inte är satt. Klienten minns världen där båten hört
  om kriget (`k114.hort`, ur `world_map.phase` ombord). Hör båten om det medan starpom har befälet visar menyn det först när kaptenen varit ombord. Den som inte har en båt,
  eller vars båt slutat, ser läget genast.
  Raden om havets dygn säger aldrig "av M" i den gemensamma världen, i något läge: sista dygnet (`dygn_av`) följer utbrottet.
  **Det datumet säger står kvar:** en värld med avtal slutar ett dygn efter den 28 oktober kl. 14.00 UTC (`epok.AGREEMENT_W`), så ett senare datum finns bara i en värld i krig.
  Raden **Det servern sparar** (SP1, `sparas.ts`) säger vad servern sparar om spelaren och hur länge, också när servern är nere.
  Sidan är en egen fil (`sparas.js`, `bygg.mjs`) som hämtas när raden öppnas.
  Hör ett havs platser till frånvarande kaptener säger menyn "fullt" och när nästa tidigast blir ledig (SP3, `nastaPlats`), först i beskrivningen.
  **Utvecklingsläget** (`?utveckling=1`) lägger till uppdragen med sina korta varianter, rummen, att gå med med kod, och hamnen när
  servern har den öppen (`K114_HAMNEN`);
  inget i menyn pekar dit. **Inledningen** (`sidor.ts`, texten `PROLOGUE` i `ui/menutext.py`) visas första gången
  (`k114.inledning`) och ur menyn. Sidhuvudets fält är `BANNER`, dovt, och ingen stjärna ritas.
- **Huvudmenyn i verkstaden** (`ui/menu.py`, `MenuScreen`): uppdragen grupperade (`mission_groups`: kort variants nyckel
  = lång nyckel + "-x", titeln "Rubrik – variant, datum", det långa först; ett uppdrag kan vara bara kort) i
  avdelningar (`SECTIONS`, `ScenarioDef.section`): ÖVNING, KRISEN (fred, förbli oupptäckt), KRIGET (vapen fria),
  i den ordningen och inom avdelningen i registreringsordning; beskrivningen säger avdelningen. Rubriker och
  avdelningsrader är avstängda alternativ, beskrivningen (`brief`) bredvid, sist Inställningar, Order och
  ordlista, Avsluta. Inställningar (`ui/settings.py`): ljud, talets språk, uppläsning (talnivån, Enter växlar
  viktigt → larm → av → allt; se Talnivån nedan), slumpfrö (`SubApp.sound_wanted`, `language`, `speech_level`, `fixed_seed`; `--seed`/`--tyst` sätter startvärdena, fröet gäller alla uppdrag tills det
  ändras). Order och ordlista (`ui/manual.py`) hämtar orderna ur stationernas `COMMANDS` per roll. Nytt scenario hamnar
  i menyn av sig självt om nyckel och titel följer mönstret (avdelningen `section`, standard krisen). Stämningen (`ui/menutext.py`): sidhuvud som
  hemlig handling på ett dovt fält (`BANNER`; rött före 7.6; ryska med svensk översättning), stämpel per uppdrag (det ordern säger, och efter datumet; i världens hav alltid "strängt hemligt")
  (`stamp_for`: övningarna ДСП, `duell-ovning` och `provtur` СЕКРЕТНО, allt annat före den 27 okt, titlar utan dag och världens hav СОВЕРШЕННО СЕКРЕТНО, från den 27 i scenarierna ОСОБОЙ ВАЖНОСТИ), fjärrskrivarremsa
  (`DISPATCHES`, `ticker_at(t)`: kalendern 1–28 okt, 24 tecken/s, börjar om) och stridsberedskapen i
  sidhuvudet efter meddelandet (ständig, höjd, krigsfara, full; de två sista blinkar). Den 28 okt följer
  spelets historia: kriget har börjat. Färger ockra/flaggrött (`BG`, `INK`, `RED` …), även inställningar och
  ordlista. Ljud (`ui/menu_audio.py`, `MenuSound`, bara med ljudet på): egen musik (kör i d-moll, hjärtslag
  i basen, klocka, horn andra varvet; 64 s), hamnen (vind, vågor, mistlur, knarr; 40 s) och fjärrskrivaren
  medan remsan skriver; slingorna är cirkulära (efterklangen viks runt). Syntesen (~2 s) i en tråd,
  `lru_cache`. `MenuMixer` (en `Ambience` med `extra`-kroken) lägger enstaka ljud ovanpå. Uppdrag valt ⇒
  `depart()`: telegrafklockan, musiken tonar bort, fjärrskrivaren låter medan ordern skrivs ut; stängs när
  kaptenen tar befälet. `ctrl+t` (`ctrl+l`, som webben visar) och Inställningar slår av och på (`SubApp.menu_sound_sync`).
  Radio Moskva (`BULLETINS`, `radio_at(t)`): påhittade sändningar efter 25 s och sedan var 95:e s, allt
  mer olycksbådande (den sista upprepas); remsan visar översättningen. Ljud: ratten (`synth_tuning`),
  kortvågsbrus, musiken sänks; rösten är Milena genom `radio_voice` (smalt band, fading). Sändningarna är
  inspelade i `ui/radio/` (`web/spela_in_radio.py`, 11 025 Hz, filnamnet är textens kontrollsumma), så
  rösten hörs också i webbklienten (`web/ljud.py`) och utan Milena; en text utan inspelning renderas med talsyntesen
  (`voices.backend().render`), och utan Milena är det bara brus. Ändras `BULLETINS`: kör skriptet på en Mac
  och committa (`test_every_bulletin_has_a_recording` säger till). Syntesen och sändningen går i en tråd
  (`MenuSound(run=…, sleep=…)`; testerna kör dem direkt; vägen utan tråd för Pyodide är borta sedan M8.3). Bilden (`ui/menu_scene.py`, `render_scene(cols, rows, t)`): К-114 vid kaj i
  braille under beskrivningen (10 rader, bara när fönstret är ≥ 34 rader): stjärnor, fjällen, kajen med kran
  och lampa, ubåten med röd lanterna (stjärnan borta sedan 7.6), glitter på vattnet, snö i vinden; ingen slump (`_hash`). Flödet: menyn → spelet (`GameScreen` i `ui/app.py`, vyerna ovanpå) →
  huvudmenyn. `SubApp` håller spelet, ljudet och inställningarna (ljud, talets språk, uppläsning) över uppdragen;
  widgetarna nås med `app.gs().query_one(...)` (`app.query_one` ser bara standardskärmen). Efter
  slutrapporten går vyerna att titta på; Enter med tom orderrad (även i en vy) ⇒ `return_to_menu()`:
  timern stoppas, ljud och sanningslogg stängs, `game = None`, menyn markerar scenariot. Nytt uppdrag =
  nytt `Game`, ny buss, nytt frö om inget är inställt, logg `truth-<tid>-<frö>.log`.
  Den hemliga ordern (`ui/telegram.py`) visas som chiffertelegram: `order_header` (ШИФРОГРАММА, mottagningsnr
  ur fröet, uppdragets stämpel, avsändaren ur orderns `FRÅN:`-rad via `staff_of`) och `order_signature` under
  texten när den är utskriven (`Teletype.header`/`signature`/`style`, ockra papper). Slutrapporten börjar med
  `report_header` (ДОНЕСЕНИЕ till samma stab, stämpeln; `ReportLog.add_ending(summary, header=...)`).
  Webbklienten (`web/client/src/meny.ts`, 6.3; startsidan sedan M8.2, `flerspel/` skickar vidare dit; på telefon fäller
  ett tryck ut raden med sin knapp, `Startmeny` med `telefon`) har samma stämning ur `ord.json` (`meny`, `web/exportera.py`): sidhuvudet,
  beredskapen, remsan och radion (`menytext.ts`) och bilden (`menybild.ts`, samma räkning som `render_scene`, provad mot
  `test/fixturer/meny.json`). Uppdragen med `brief()` som [text, stil] och stämplarna, och flerspelet (ett rum per `ROOMS`, gå med
  med kod), finns bara i utvecklingsläget (`?utveckling=1`, `byggUtveckling`); en sparad plats i ett rum ger ändå *Fortsätt i rum …*. *Haven* (5.6; H2) är en rad per
  område (`server/omrade.py` `AREA_MENU`, `ord.json` `meny.omraden`): beskrivningen och läget som
  menyn frågar servern om när den visas (`/k114/omraden`, `Areas.status`, ur `omraden/<nyckel>.lage.json` bredvid
  sparfilen): epoken och havets dygn och datum, att världen börjar om när nästa kapten går in (havets tid slut, eller
  en driftsättning som inte gick att migrera), kaptenerna inne och ett fullt område eller en full värld; och ur
  webbläsaren (`k114.epoker`, epoken per server och område från senaste hälsningen) om spelarens förra värld har
  slutat. Dygnet räknar servern som datumet (`sea_day`, efter klockan, inte ur havets sekunder); klienten visar bara.
  Är havet slut med kaptener kvar säger raden att de som har en båt där ser slutet och att världen börjar om först för en
  kapten utan båt där eller när den siste gått (`Area.enter`). Har spelaren en nyckel men ingen sparad epok (in före
  5.6, eller ett läge utan epok) lovar raden ingen ledig båt: har han en båt väntar den. Enter går in (`Klient.varlden`); ett nej markerar raden igen. Svarar servern inte säger raden det, och Enter
  försöker ändå. Ljudet (`src/ljud/menyljud.ts`, `MenuSound`) är
  detsamma, förrenderat (`web/ljud.py`): musiken, hamnen, fjärrskrivaren, Radio Moskva och avfärden; ett uppdrag öppnas
  när telegrafklockan ringt (`AVFARD_S`), i ett rum stängs menyns ljud när ordern stängs. Ändras menyns texter:
  `uv run python web/exportera.py`; ändras remsans tider eller bilden: `web/fixturer.py` (`MENUS`).
  `avbryt uppdraget`/`avsluta` ⇒ vakthavande frågar (`off.confirm_quit`, förslag `avbryt uppdraget
  bekräftat`), `ja` ⇒ utfallet `quit`.
- **Ljud** (`ui/audio.py`): `SoundBoard` lyssnar bara på bussen – `ReportDelivered` ger tal (`spoken`: inte
  systemrader eller rapporter med tabell, utom de som säger `data["spoken"]`, svepets rad; och bara det
  talnivån släpper fram, se nedan)
  (rösterna i `ui/voices.py`, takt per roll) och larm (`CUE_BY_TYPE`); `SoundHeard` (med sensorns `se`) ger
  hydrofonljud panorerade efter relativ bäring (`TRANSIENT_SOUND`); `OwnSoundMade` ger egna
  ljud (ping, avfyring, skenmål, nödblåsning). Syntetiserade wav. Av som standard i `SubApp`.
  Spelaren (`make_soundboard`): `MixPlayer` när ljudströmmen går och talsyntesen finns i processen
  (`voices.MacSynth`), annars `MacPlayer` (`say`/`afplay`). Webbläsarens väg (`WebPlayer`, `voices.WebSpeech`,
  `ambience.OUTPUT`) togs bort med den gamla webben i M8.3; i webbläsaren spelar klienten, se nedan.
  `sound_available()` säger om ljud finns (macOS). `MixPlayer` lägger allt i mixern som enstaka ljud
  (`Ambience.oneshot`, märkt `("tal", n)` för repliken): talet renderas i en egen tråd (30–70 ms till ljud,
  rösterna värms vid start) och kan få effekt (`speech_effect`): `phone` för stationerna utanför centralen
  (`REMOTE_ROLES`: sonar, torped, maskin, radio) och starpom i hyttens telefon, `muffled` för centralen hörd
  från hytten (låg prioritet, släpps efter 4 s), `hushed` i tystnaden (`Report.data["hushed"]`, vakthavandes
  rapportfilter: lågt, det skarpa bortfiltrerat, förstärkning 0,5; i loggboken kursivt grått; larm ropas ändå).
  Bakgrundsljud (`ui/ambience.py`): `ambient_targets(status, tracks)` ur `StatusSnapshot`
  (inkl. `sea_noise`, `fire`, `smoke`, `ventilating`) och hållna kontaktspår; `Ambience`
  mixar sömlösa slingor i en sounddevice-ström (`AmbientOut`). Kontaktljudet följer klassificeringen.
  Centralen: `aircon` (alltid med reaktorn, svagare vid tyst gång), `crew` (mummel bakom skotten; tyst vid
  smygmotor eller jagade), `dread` (lågt sväv: jagade 0,11, hållen klassad örlogskontakt med se > 10 0,05).
  Skeppsklockan slår glasen (`bells_for`, 1–8 per fyratimmarsvakt) vid varje halvtimme på spelklockan,
  inte vid tyst gång eller jakt (`SoundBoard._ship_bell`). Vid överlämnandet läser vakthavande ett utrop i
  högtalaren (`crew_announcement` i `ui/telegram.py`: övning, operation eller krig efter stämpeln;
  `SoundBoard.announce`, ryska med Milena annars svenska; översättningen i loggen).
- **Talet i webbklienten** (`web/client/src/tal.ts`, 2026-12-23): besättningen talar svenska; det ryska talet ovan finns bara i
  verkstaden. `BESATTNINGEN` är rösten (Alva, annars en annan svensk, annars webbläsarens standard med `sv-SE`).
  `ryska.ts` `utanRyska` tar bort de ryska formlerna ur det som läses, med skiljetecknet som hörde till, och läser
  ordlistans betydelse när hela repliken är rysk ("Jest." ⇒ "Uppfattat."). `tal ryska` och `tal svenska` ger bara beskedet
  "Besättningen talar svenska.", och ett sparat `sprak` i inställningarna läses förbi. Radio Moskva: menyns sändningar är
  inspelade. Radiohyttens (`krisdagar.SPOKEN`, också krisens dagar, alla inspelade 2026-12-24) spelas ur sin inspelning när den finns (`ljud/moskva.ts`, `Moskva`; `ord.json` `ljud.moskva.inslag` säger vilka):
  ur högtalaren när kaptenen sitter där, och när radiomannen fått in dem (`radio.moscow`). Annars står de som text, och rapporten läses av webbläsarens
  ryska röst eller i översättning. Nya filer: `web/spela_in_radio.py` på en Mac, sedan `web/exportera.py`.
  *Bandet med Kennedys tal* (KT1; `data.clip` i rapporten, `radio/kennedy`): hans egen röst, i verklig tid hur fort havet än går. Det hörs på talnivåerna `allt`,
  `viktigt` och `lugnt` när radiomannen lägger på det, på `larm` bara när kaptenen begär bandet och aldrig på `av`. Medan det går läses bara larm, förslag
  och svaret på nästa order upp. Larm, jakt, `tal av` och ljudet av stannar det; det börjar inte om av sig självt. Är filen inte hämtad börjar det när den kommit, inom 20 s; föll hämtningen görs den om nästa gång.
  *Suliko* (SU1, `web/suliko.py`, `radio/suliko`, hämtas när den ska spelas): bara ombord; i startmenyn togs den bort 2026-12-26 (kaptenen). Under ungefär var femte nyhet i radiohytten ligger början av den svagt bakom rösten (SU2, `suliko.bed`, `radio/suliko_matta`, `Moskva.lagMattan`); aldrig under nyheter om strid, från den 27 oktober, i jakt eller vid larm. I radiohytten på raden `radio.music` (`Moskva`): en gång per
  inslag, till slut och utan brus också när havet går fort (`musikenGar`; medan den hämtas, när den bryts och när den är slut hörs bruset); larm, jakt, sambandet, Kennedys band och att kaptenen går tystar den. Bryts den börjar
  varken musiken om eller nyheten tala i samma inslag. Föll hämtningen görs den om vid nästa tillfälle. Verkstaden har den inte.
- **Ljudet i webbklienten** (`web/client/src/ljud/`, M6.2): samma ljud förrenderade (`web/ljud.py`, MP3 i
  `ljud/` bredvid sidan) och samma regler i TypeScript: `mal.ts` (`ambient_targets`, provad mot `ljudmal.json`),
  `mixer.ts` (`Ambience` med Web Audio: slingorna loopar exakt slingan inne i det vikta, glidningen med
  `setTargetAtTime`, tanh sist), `ljudbord.ts` (`SoundBoard` utom talet; talet är `tal.ts` och väntar på larmet).
  Tabellerna (larm per typ, hydrofonen, volymerna) ur `ord.json` (`ljud`). Ändras `ambient_targets`: ändra `mal.ts`
  och kör `web/fixturer.py`. `ljud`/`ctrl+t`/`ctrl+l` slår av och på allt; `k114ljud` i konsolen för felsökning.
- **Pingarna i webbklienten** (`web/client/src/ljud/pingar.ts`, `Pinggles`, 2026-12-20, L1 2026-12-22): alla pingar
  behöver inte höras. Bara ljudet ändras: loggen, vattenfallet och spelet är desamma. Tiderna är verkliga (ljudklockan).
  `ljud ping viktiga` (standard), när ingen är nära: varje källa (`ping` och bojarnas `buoy_ping`) högst var 20:e sekund
  (`GLES_S`), svaga under 65 dB signalöverskott (`SVAG_SE`) inte alls, och högst 3 i minuten för alla källor tillsammans
  (`TAK_VANLIGT`). En rapport om en pingare (`SLAPPER`: `sonar.ping.first`, `.stronger`, `.fast_far`, `.close`,
  `sonar.buoy_ping`) släpper fram tre pingar från just den, också svaga (`SLAPP`, 4 s emellan, inom 60 s), och högst 5 i
  minuten med dem (`TAK_RAPPORT`). Nära: från 75 dB (`STARK_SE`, sonarrummets gräns för "mycket starka pingar"; mottagen
  nivå skickas inte) och efter `sonar.ping.fast` (snabb takt; sonar säger det bara om starka pingar, en gång per jakt) hörs
  källan tätt: i 60 s, och sedan från 65 dB så länge vi är jagade (`StatusSnapshot.hunted`, `Pinggles.jakt`) och sonar inte
  sagt `sonar.ping.slow` om den. Tätt är högst varannan sekund (`TATAST_S`: i tid 1 varje ping), före båda taken
  och mixerns `max_ljud`. Källan är
  beteckningen i `SoundHeard`, annars bäringen (10°, 25° för den snabba, som följs i bäring; glömd efter 120 s). Pingar
  som hoppas över, eller som mixern inte spelade (ljudet inte hämtat, taket), flyttar inga gränser: `prova` väljer och
  `spelad` räknar, som `Transientgles.prova` och `spelat`. `ljud ping alla` spelar varje ping, `ljud ping av` ingen,
  `ljud ping` säger vad som gäller. Orden är bara klientens (`PINGORD`, inte i `ord.json`), svaret står i loggen ("Pingarna: …"), valet sparas i
  inställningarna (`installning.ts`, `ping`; raden Pingar i menyns inställningar) och orden står i Order och ordlista.
- **När larmen ljuder i webbklienten** (`src/ljud/larm.ts`, `Larmgles`, L1): det långa larmet (`general`) betyder fara:
  torped, kärnladdning, plask eller skarp laddning nära, snabb pingtakt, en nära eller mycket stark pingare, helikopterns
  sonar nära (`faraI`, ur rapportens `near`, `far` och `practice`). En avlägsen ping eller ett avlägset plask får det korta
  larmet lågt (`LAG_STYRKA`; plasket starkt när vi är jagade). Medan samma fara pågår ljuder det långa högst var 5:e minut
  (`SAMMA_FARA_S`) och däremellan det korta: en fara som larmade förut är aldrig tyst. En ny fara ljuder alltid långt, och
  varje ny torped (i en salva det korta medan larmet ännu ljuder, `LJUDER_S`). Faran går före mixerns tak, och larmen hämtas när
  ljudet är på, inte när de behövs (hydrofonens och de egna ljuden också, `FORLADDA`).
  De korta larmen som upprepas (`RUTINLARM`: ny kontakt, plottets manöver, telegram,
  bojar …) hörs en gång per kontakt och 2 min, tonen för samma föreslagna order en gång i minuten; allt annat (grund,
  torpedens bäring, haverierna, isen vi stöter i) varje gång. Tabellen `CUE_BY_TYPE` är oförändrad, och verkstaden låter som förut.
- **Det andra hydrofonen hör** (`src/ljud/transienter.ts`, `Transientgles`, L1): isen en gång per 30–50 s, slumpat, i den
  styrka den hörs; undervattenstelefonen och avlägsna signalladdningar en i minuten, avlägsna skarpa var 15:e sekund, plask
  och bojar var 30:e, och genast det som är 10 dB starkare än det förra. Nära (sonarrummets gränser: 110 dB för
  detonationer, 45 för plask), avfyringar och brytningsljud hörs alltid, och alla skarpa detonationer i 15 min efter vårt
  eget skott (det kan vara vår träff). Mätningen: `kalibrering/README.md`, Hur ofta ljuden hörs.
- **Ljudens klang i webbklienten** (L2, 2026-12-22; ingen har lyssnat, bara mätt):
  - *Mellanregister:* `ambience._with_mid` lägger 150–800 Hz till det som annars bara är bas (reaktorn, turbinen, `turbin_*`,
    explosionen, kärnladdningen, avfyringen, `dan`), utan högre RMS eller topp. Gäller också verkstaden, som delar syntesen.
  - *Varianter* (`web/ljud.py` `VARIANTER`, filerna `hydrofon/ping_2` …): `Mixer.spela` väljer en annan än den förra. Vilken är
    slump i klienten (`Mixer.slump`), filerna är desamma varje gång. De hämtas första gången ljudet spelas.
  - *Händelser* (`HANDELSER`, mappen `handelser/`): knak, droppar, slag, grepp, repliker och tickande rör ligger inte i slingan
    utan strös ut av mixern med oregelbundna mellanrum så länge lagret hörs, genom lagrets styrka och panorering. Rummens ljud
    får dem på köpet (sorlet, torpedrummets droppar, kondensen, ångan): `AVDELNINGSLJUD` är oförändrad. Verkstaden har dem kvar i slingan.
  - *Svagt hört* (`src/ljud/klang.ts`): lågpass och efterklang efter signalöverskottet, för hydrofonens ljud (`hydrofonklang`;
    en ping är klar från 90 dB, bojens från 60, annat vid full volym) och för kontakternas propellrar (`Mal.klarhet`). Det är hur väl vi hör, inte
    ett avstånd, och visas inte.
  - *Propellrarnas takt* (`mal.ts` `propellertakt`): plottets fart mot den fart ljudet är gjort för (handelsfartyg och okänd 12 kn, örlog
    18, ubåt 8), 0,65–1,5, bara när kontakten hålls och lösningen är god eller säker (`plottetsFarter`, ur översiktens `ContactRow`).
  - *Skarven:* `skarva` tonar slingans sista 20 ms över i det som står före dess början, så att kodningens fel inte blir ett klick.
  Mätningen: `kalibrering/README.md`, Hur ljuden låter i siffror.
- **Ljuden som saknades** (L3, 2026-12-22): helikopterns sänksonar (`dip_ping`, `audio.synth_dip_ping`) är en ping som de andra i
  `pingar.ts` (`PINGSLAG`; `sonar.dip` släpper fram tre). Våra egna ljud ur avdelningarna står i `src/ljud/egna.ts` (`RUMSLJUD`):
  omladdningen (`reload`: kättingen, sedan bakluckan, `Omladdningar` parar slammren efter tiden emellan, `omladdning_mellan_s` ur
  torpedrummet), slammer (`clatter`) och kollisionen (`dan`). Genom skotten är de lågpassade vid 900 Hz (`GENOM_SKOTT`), högst var
  10:e och 30:e sekund (`RUMSGLES_S`), halva styrkan när minören laddar försiktigt och svagare i hytten. Det som är tyst med flit
  står med skälet i `TYSTA_HORDA` och `TYSTA_EGNA`; `test/ljudslag.test.ts` läser alla slag ur `sim/` och kräver ett ljud eller en rad där.
- **Volymerna** (`src/ljud/volym.ts`, L3): larm, hydrofon och bakgrund i procent av blandningen (100 standard, kvadraten som styrka),
  en nod per grupp i mixern (`Mixer.volymer`, `ljudgrupp`). Kontakternas propellrar hör till hydrofonen, skeppsklockan och
  slammer till bakgrunden, menyns musik till ingen. Larmen lägst 50 % (−12 dB, `VOLYM_LAGST`). Talet har ingen egen volym. Sparas i
  inställningarna (`volym`); Enter eller ← → ändrar och `Ljudprov` spelar ett kort prov. Orden (`volymord`) är bara klientens.
- **Hyttens ljud i webbklienten** (M6.7–6.8, 2026-12-20): båten dämpad genom skottet (`mal.ts` `dampat`, som
  `ambience.muffled`), snabbtelefonen och ordonnansens knackning som larmen till `xo.ring` och `xo.orderly`
  (`ljud.larm_per_typ`). Rösten där kaptenen är (`ljudbord.ts` `talEffekt`, som `audio.speech_effect`): talsyntesen går
  inte genom mixern, så telefonen (starpom i hytten, stationerna utanför centralen) och tystnaden i båten blir en lägre
  röst (`ord.json` `tal_effekt` ur `audio.EFFECT_GAIN`: 0,9 och 0,5), och centralen genom skottet hörs inte alls
  (`franCentralen`): en dämpad talsyntes skulle ändå säga orden, och hytten ska inte veta mer än en hytt.
- **Avdelningarnas ljud** (2026-12-20, till båten som karta, rummen R1–R6): förrenderade av `web/ljud.py` i
  `avdelning/` (`synth_avdelning`: slingor på 6 s med `ambience`s byggstenar; `synth_avdelning1`: engångsljud) och
  kända med namn i klienten (`src/ljud/avdelning.ts`, `AVDELNINGSLJUD`: filen, slinga eller inte, rummen;
  `rummetsLjud`, `avdelningsmal` ⇒ `Mixer.satt`, `spelaAvdelningsljud`, `forladda`). När de hörs: Rumsljuden,
  nedan. Nya: torpedrummets bakgrund (hydraulik, droppar), kättingen och vinschen (4 s), bakluckan
  (1,6 s), skottet inifrån (3,2 s), trådtrumman; turbinen nära i tre farter att blanda (`turbin_lag`/`halv`/`full`),
  ånga och värme; morse som tas emot (en femsiffergrupp, takten med lagrets `takt`) och sändarens sidoton med relä;
  vinden och sjön vid luckan, vattnet som rinner av (6 s), kondensdroppar; muggen som glider (1,2 s); sjunkbomben inifrån (`dan`, 3,8 s). Gamla under nya namn:
  smygmotorn (`ombord/electric`), reaktorpumparna (`reactor`), läckan (`flooding`), reparationen (`repair`,
  `repair_quiet`), länspumpen (`pumps`), sjön (`waves`), skrovknak och stön (`creak`, `groan`), ventilationen
  (`aircon`), kortvågsbruset (`meny/static`) och ratten (`larm/shortwave`). ~0,5 MB, hämtat
  först när ett rum ber om det (alla ljud tillsammans högst 2,5 MB, `test_webbljud.py`; radiohyttens sändningar, högst 1 MB, hämtas en i taget). Klientens prov (`test/avdelningsljud.test.ts`) läser namnen ur
  `test/fixturer/ljudnamn.json`: ändras ljuden, kör `uv run python web/ljud.py --namn` och committa.
- **Rumsljuden** (R1–R6, 2026-12-22, `src/ljud/rum.ts`): det som hörs i avdelningen kaptenen är i, ur `RoomsView.cues`. Blandningen
  (styrkan, vad i bakgrunden ljudet ersätter) står i `src/ljud/rumsmix.json`, som `ljudmat.py --rum` läser. Allt hör till volymen bakgrund.
  - *Centralen* låter exakt som i L3, vad rummets läge än säger. *Tornet* hör ihop med centralen och får sjön, vinden och kondensen
    ovanpå. I *de andra* är båten dämpad av skotten som i hytten, och hydrofonens kontakter tysta; pingarna hörs i samma takt, men mitt i.
  - *Inget dubbelt:* rummets maskin ersätter bakgrundens (`ersatter`). I torpedrummet låter rummet omladdningen och skottet, inte
    `egna.ts` (`egetIRummet`). En detonation hörs inifrån (`dan`) i stället för i hydrofonen, i samma takt och i hydrofonens volym. I
    radiohytten vrids ratten när han börjar leta, inte igen när rapporten kommer. Slammer är odämpat i avdelning 2.
  - *Engångsljuden* spelas en gång per händelse (`Cue.t`), inte det som hände innan kaptenen kom (för gammalt mätt i
    havets takt, `room_scale`, eller redan i läget vid rumsbytet; minnet töms när speltiden går bakåt), och räknas inte mot mixerns tak: de
    tränger aldrig undan ett larm.
  - *Nytt ljud:* `Cue` i stationen, raden i `AVDELNINGSLJUD` och i `rumsmix.json`, eller skälet i `ANNANSTANS`. `tests/test_avdelningarna.py`
    kräver att varje namn finns på båda sidor, och ett okänt namn sägs i webbläsarens konsol.
- **Ljudet ombord och skadekontrollen** (`ui/ambience.py`, `ambient_targets`, 2026-11-25): statusraden bär
  `pumps` (bilge/trim), `leak_rate`, `repairing` (loud/quiet) och `hushed`. En läcka sprutar (`flooding`, efter
  inflödet), vatten utan läcka droppar och skvalpar i kölsvinet (`drip`), pumparna dunkar (`pumps`, länspumpen
  djupare än trimpumpen), reparationen slår mot stål (`repair`) eller filar tyst (`repair_quiet`), och i tystnad i
  båten står fläktarna (inget `aircon`). Alla hörs dämpade i hytten. Styrkorna är vägda mot varandra i L3 (`ljudmat.py --ombord`).
- **Talnivån i klienten** (`web/client/src/tal.ts`, 2026-12-24): `tal lugnt` är standard: larm, förslag, och svaren på kaptenens order (rang 1
  inom `SVAR_S` 15 s efter ordern, högst `SVAR_MAX` 3, aldrig en ny kontakt). Ett sparat `viktigt` från före nivån räknas som den gamla standarden
  (`installning.ts`, `v`). Orden står i `web/exportera.py` (`speech_levels`); de andra nivåerna är verkstadens:
- **Talnivån** (`ui/audio.py`, `SoundBoard.level`, `wanted`, 2026-11-24): `tal viktigt` (standard), `tal allt`, `tal larm`,
  `tal av`; i inställningarna "Uppläsning" (`SubApp.speech_level`, gäller över uppdragen). Loggen har alltid allt, och
  larmljuden går oavsett nivå. `speech_rank`: 2 larm (`alarm`) och förslag, 0 rutin (`kind == "done"` utom
  `NOT_ROUTINE_TYPES`, och `ROUTINE_TYPES`: sonarens bäringar, "hörs igen", dagsljuset, trimmen klar, konvojens
  sicksack …, och det stationen märker `data["routine"]`: plottets bättre lösning utom säker och klassningens
  mellansteg, utom när de gäller ett fartyg som kan jaga oss, `knowledge.hunter_class`), annars 1. Plottets manöver
  (`plot.maneuver`) är larm bara för jagare, patrullbåtar och ubåtar i undervattensläge (handprovet 2026-12-20).
  `allt` läser 0–2, `viktigt` 1–2, `larm` 2, `av` inget (inte heller högtalarutropen). Utom med `allt`: kvittenserna
  läses bara "Есть" (`SHORT_ACK_RU`; svenskt tal "Jest", i klienten "Uppfattat"), och samma typ från samma roll om samma kontakt
  (`data["designation"]`) läses inte igen inom 3 min speltid (`REPEAT_S`) om inte kvaliteten ändrats; larm och förslag
  upprepas alltid. Tidskomprimering: från ×2 (`COMPRESSED_SCALE`) tystnar rutinen, från ×8 (`FAST_SCALE`) allt utom
  larm och förslag. Mätningen i `kalibrering/README.md` (Siffrorna): viktigt läser upp 42 % mindre än allt (loggen oförändrad).

## Ryskan och talet: reglerna (flyttade ur CLAUDE.md 2026-12-24)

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
- **Talet i webbklienten** (`web/client/src/tal.ts`, webbläsarens talsyntes): besättningen talar svenska (engelska till engelsk text),
  med och utan rysk röst i webbläsaren. `BESATTNINGEN` och `BESATTNINGEN_EN` är enda platsen för röstens språk. De ryska formlerna i texten läses inte upp (`ryska.ts`
  `utanRyska`; är hela repliken rysk läses betydelsen, kvittensen "Uppfattat"). `Report.speech` används inte. Rysk text står kvar
  överallt. Bara Radio Moskva hörs på ryska: inspelad, i menyn och i radiohytten (`krisdagar.SPOKEN`; en ny sändning: `web/spela_in_radio.py` på en Mac).
