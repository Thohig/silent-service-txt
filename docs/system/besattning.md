# Radion, starpom, trimmaren och skadekontrollen

Flyttat ur CLAUDE.md (2026-11-18). Arbetsreglerna står kvar där; här är hur systemen
fungerar och deras siffror. Uppdatera här när systemet ändras. Filer i `ui/` är verkstadens; spelarnas motsvarighet är
`web/client/src/vyer/` (remsorna `remsor.ts`, loggboken `loggbok.ts`, slutrapporten `slutet.ts`, hytten `skrivbord.ts`).

- **Radion och telegrammen:** allt radion tar emot publiceras som `TelegramReceived` (text, `kind`
  telegram/broadcast, mottagningsnummer ombord) ⇒ `Knowledge.telegrams`. Radiomannen säger bara att det
  kommit (`radio.message`, `radio.moscow`: `data["telegram"]` = numret, texten i `data["text"]` och
  `read_aloud`, som svenskt tal läser efter raden; `ReportQueue` levererar telegrammen i nummerordning
  även när fraserna fördröjs olika länge); loggboken skriver remsan under raden
  (`ui/strips.py`, `TelegramStrip`, bryts efter loggens bredd, högst `MAX_W`). Ordern är loggens första
  remsa (`SubApp._log_order`, kind "order"). `telegram` fäller ned loggboken (lagret, `ui/logdrawer.py`)
  med bara remsorna; `logg` växlar till hela loggen. Radio Moskva (`sim/broadcasts.py`): `radio moskva` på antenndjup
  (masten fri, radion hel) ⇒ efter `LISTEN_S` (20 s) säger radiomannen en sändning för dagen nu (orderns datum,
  `order_day` ur `DATUM:`-raden, och midnätterna sedan start, `day_now`, `broadcasts_for`; 3.13); bara stämning,
  aldrig information. Den 28 okt bara bärvåg; från den 29 sänder Moskva igen (regeringens förklaring om angreppet på
  Kuba, fartygen som återvänder hem; världspatrullen går över midnatt). Ljudet `shortwave` (menyns ratt och brus) före rösten.
  `radio` (`RadioStatus`, `_status_data`): ett sambandstillfälle som pågår och inte är avklarat ("pågår,
  från 09:00 till 09:20"), annars nästa som inte börjat, och hur många telegram som kommit (rätt böjt).
- **Sambandstillfällena och långvågen** (L1–L4, 2026-11-19; `stations/radio/`): staben sänder vid
  scenariots sambandstillfällen (`Scenario.radio_windows`, 20 min, kuba-kort 15). Det vi missar sänds om
  vid nästa (`radio.missed` säger när: `_next_window_clock`); efter sista tillfället når det oss inte.
  Mottagning (`_receive`): på antenndjup (≤ 30 m) med masten på 60 s (`RECEIVE_S`), eller på djupet på
  långvåg med flytkabeln, ≤ 50 m (`VLF_DEPTH`) och ≤ 5 kn (`VLF_SPEED`), på 300 s (`VLF_RECEIVE_S`).
  Radiomannen sköter kabeln själv (`radio.cable.out`, `RadioStation.cable`); fortare dras den under och
  mottagningen står still (`radio.cable.fast`, förslag `fart 3`), men passerar vi bara djupet på väg till masten eller ned
  under 50 m sägs inget och kabeln går inte ut (det beordrade djupet avgör); under is flyter den inte (`radio.ice`).
  I världen räknas en öppning vi bara går förbi som is (`ice_passing`: i fart, med tjock is lodad de senaste 5 minuterna, `PASSING_S`, eller på väg till en råk):
  radion ber då om råken eller tiger, aldrig om periskopdjup (`_masts_shut`, `_ice_route`). Förr var öppningen förbi innan masterna var uppe. Går vi just då under
  en öppning säger radion "stoppa här" (`radio.opening_now`, `_over_opening`), och med masterna redan uppe räknas ingen is.
  Förvarningen `radio.prewarn_vlf` föreslår `djup 40` och/eller `fart 3` (det som behövs, `_up_order`) i
  stället för antenndjup (i världen väntar den, som under en mätning av råken, i två minuter medan navigatörens "ytläge" ur öppningen står: `UP_ASKED_S`,
  `_measuring_lead`; där uppe hör radion staben också; rådet om att lyssna efter en missad sambandstid väntar likadant, `_listen_calm`, och efter lyssningen under
  råken i ordern föreslås inget djup); går vi beordrat fortare än 5 kn (följer, anfaller) föreslås antenndjup, eftersom
  masten tar emot i vilken fart som helst; kräver ordern en rapport (`report_required`) föreslås
  periskopdjup, eftersom rapporten ska sändas (`radio.prewarn` med `send`; antenndjup gav bara mottagningen, 2026-11-25).
  Sambandstiderna (`Scenario.report_windows`, världspatrullen, M3b 3.10): bara de tillfällena väntar en lägesrapport,
  och en rapport sedan förra sambandstiden räcker (`RadioStation._report_due`, `_report_pending`); då gäller allt ovan om
  rapporten (periskopdjup, rundblicken först, `radio.suggest.look`, `_look_first`; sedan `radio.suggest.report` med
  `position`: den korta rapporten, `radio.closing`), förvarningen försöks igen om ett veto (2 min efter en order nedåt)
  stoppade den, och den
  säger vad som kom efter förra sändningen (`after`), en sänd rapport ⇒ förslaget att lämna platsen
  (`radio.suggest.leave`, `LEAVE_DEPTH` eller så djupt kortet tillåter, `LEAVE_KN`; beordrar kaptenen ett större djup innan rådet hunnit sägas är det bara farten, `_deeper_ordered`), och missad sambandstid ⇒ `Headquarters.schedule_missed`. `up_depth()` säger hur grunt radion behöver oss (30 eller 50 m); sonar föreslår inte
  skiktet och starpom säger nej till djupare under tiden. Långvågens kvalitet (`_vlf_quality`, fasta
  regler): mörker, fart ≤ 3 kn och djup ≤ 40 m ger var sitt plus, två ⇒ hel; annars stympad: remsan
  med nummer "?" och oläsbara grupper (`garble`, 45 % ░, `rng_for("radio")`), `radio.garbled` en gång per
  fönster med skälen och förslag om djup och fart; radion lyssnar vidare och tar emot hela vid nästa
  försök (masten på antenndjup alltid hel). Rådet prövas först som andra råd (`Game.advice_wait` utan `ANY`,
  reglerna a, c och g): skulle det få vänta, på jakten, på ett råd kaptenen nyss följt (också när ingen fara är registrerad just den sekunden) eller på ett råd åt ett annat håll
  minuten innan, sägs bara beskedet, utan förslag (`_garbled_yields`): det sägs en gång per fönster och kan inte vänta. Annars går det alltid fram (`ANY`), också med en fara som
  inget spärrar (ekot, radarn, ett nära fartyg) när inget råd står fast. Stympat verkställs inte (flaggor, positioner). Vyerna:
  djupprofilen visar flytkabelns djup (nivån `┄ flytkabel`) medan ett tillfälle väntar och kabeln (`╎`,
  `profile.Cable`) när den är ute; systemtavlan "kabeln ute, n min kvar"; loggen "på långvåg".
- **Rapporten till staben** (`sim/dispatch.py`, kunskap; R1–R2 2026-11-19): `sänd rapport` (allt),
  `sänd kort rapport` (eget läge och det som hänt), `sänd rapport S-3` (en kontakt). Radiomannen sätter
  ihop `SentReport` ur kunskapen: bestick med σ, kontakter med lösning ≥ osäker (hot först, högst 5;
  isljud och drivstation utelämnas), konvojens baskurs, händelser sedan förra rapporten (foto, hört
  brytningsljud efter ett fartyg som sjunker (`ContactSunk`; en detonation utan det räknas inte), jagade). Längden i femsiffergrupper (anrop 2, läge 2, kontakt 3, konvoj 2, händelse 1)
  ger sändningstiden i morse: 6 s + 4 s per grupp (kort rapport ~22 s, två kontakter ~46 s).
  `radio.sending` säger grupper, sekunder och pejlrisken (`RadioStation.risk`: stor vid ≥ 45 s eller
  hot i plottet ≤ 8 nm, måttlig vid ≥ 25 s eller ≤ 15 nm, kvalitet ur hotets lösning). Förslaget
  `radio.suggest.report` gäller kort rapport när hela vore stor risk men den korta inte. Sänd rapport ⇒
  `ReportTransmitted` (också avbruten, `complete=False`), `mission["reports"]`, och remsan ДОНЕСЕНИЕ i
  loggen (`telegram_kind` "outgoing"). Pejlnätet (`enemy.py`, `DF_*`): kortvågen sänds ut med sin längd
  (`Emission.duration`) när sändningen slutar eller avbryts; under 10 s pejlas den aldrig, över 25 s
  alltid, däremellan linjärt; datumets σ = 1,5 nm · √(30 s / längd), 0,7–3 nm.
  **Pejlplatsen** (RA5, `stations/radio/spot.py`, bara i världens hav): radiomannen minns varifrån vi sänt (bestickets läge, också
  avbrutna sändningar från 10 s). Blir platsen tydlig för dem med nästa sändning (andra gången inom 5 nm och 2 h, eller 60 s) säger
  han det i sitt eget förslag, och frågar en gång per plats när kaptenen själv beordrar den (`radio.spot_confirm`: gå minst 8 sjömil
  först, eller sänd kort; `ja` sänder ändå; inte medan de har oss). Kommer de sedan, 10 min–2 h efter, säger han varför
  (`radio.spot_came`, högst en gång på 2 h): "troligen" när de har oss, "kanske" när en ny jagare hörs inom 10 nm från platsen, eller när de har oss men ett
  örlogsfartyg vi redan hade kan ha hittat oss. Har vi själva skjutit, pingat eller setts i ytläge timmen före, eller är det en kontakt från före
  sändningen som pingar (också om sonar hunnit släppa beteckningen på den), säger han inget. "Nästa gång kort" lovar han bara när kaptenen själv beordrade en lång sändning, och rådet att gå
  8 sjömil ges inte när ordern säger var vi ska vara (posten, fyrarna, råken, inspelningen). Blir hela rapporten till en uppgift 60 s eller mer
  föreslår han bara kontakten uppgiften gäller (`sänd rapport om S-x`, 34 s): staben räknar en kontakt. Spaningens rapport
  om styrkan får i stället de kontakter som ryms under 60 s (tre, 58 s; `_under_long`): plottet vet inte säkert vilken som är styrkan. I passen gäller inget av detta. Om
  nätet pejlat oss vet han aldrig, och en enda kort sändning får aldrig skulden. Avledningens rapport (KM2) räknas inte ombord.
  Före fönstret väntar radion på djupet (`radio.wait`, inget förslag att gå upp, inte heller vakthavandes påminnelse
  vid tystnad) när plottet har ett hot inom 5 nm (`RADIO_SAFE_NM`; jagare och ubåtar också på dålig lösning, då
  avståndet minus 1σ, högst 30 %, `POOR_NEAR_F`), eller har tappat en jagare eller ubåt de senaste 15 min som inte
  säkert var längre bort (`radio.wait_lost`, `LOST_RECENT_S`); `radio.clear` när det gått över (2026-11-25).
  Medan navigatören anfaller, och 5 min efter att målet skulle vara tvärs (`NavigationStation.attack_pending`,
  `ATTACK_SHOT_S`), väntar radion också (`radio.wait_attack`; inga påminnelser, sänd- eller spaningsförslag,
  `radio.closing` säger "vi anfaller", `radio.clear` "Anfallet är över"; 2026-11-26).
  När ordern kräver en rapport och fönstret stänger om 5 min (högst halva fönstret, `CLOSING_WARN_S`) utan att
  den sänts säger radion det, en gång per fönster, med skälet (`radio.closing`: jagade, hot nära, flyget, djupet,
  isen, eller "sänd rapport, så går den"; 2026-11-25). Är det enda skälet en dålig lösning (`_only_poor_holds`: inte jagade,
  inget anfall eller flyg, inget hot med lösning ≥ osäker inom 5 nm, inget örlogsfartyg tappat nyss utan lösning eller
  med en som duger; ett som tappats med bara en dålig lösning räknas som den dåliga lösningen) är `radio.closing` ett förslag
  om periskopdjup, och uppe föreslår radion sändningen trots den dåliga lösningen (handprovet 2026-12-20, kuba-kort: 3
  av 16 rapporter missades på en jagare som plottet kallade "kanske 4,7–5,6 nm" och som var 8–9 nm bort). `radio.clear`
  sägs en gång till efter 2 min (`CLEAR_REPEAT_S`, "Jag föreslår igen") om det inte besvarats: ett annat förslag tog
  dess plats eller kaptenen teg (`_clear_watch`; kuba-kort frö 3: plottets ben kom samma sekund och radions förslag
  försvann). Får stängningsförslaget inte ges (en station säger nej, t.ex. 2 min efter kaptenens order nedåt, eller det
  står redan) försöker radion igen varje sekund så länge mer än 1 min är kvar (`CLOSING_RETRY_LEFT_S`), och säger sedan
  "vi behöver periskopdjup och sedan sänd rapport" (`held`); "vi är uppe" bara när vi är det.
  En station som frågar om kaptenens egen order visas som FRÅGA i huvudraden ("ja upprepar") och "Fråga: ja =
  … igen" i vyernas orderrad (`StatusSnapshot.question`), förslag som förut (2026-11-26).
- **Begäran om ett uppdrag** (9.2, 2026-12-23; bara i världen): `begär uppdrag`, eller med ett slag (`begär uppdrag spaning`, foto,
  anfall, bevakning), sänds som en kort rapport på periskopdjup med samma pejlrisk. Staben svarar om en minut om antennen är uppe,
  annars vid nästa sambandstillfälle. Den säger ja till en kapten som är ensam i havet; är flera inne fördelar staben. Nej
  också till anfall i fred och kris, när en uppgift redan gäller (en bevakning får bytas) och efter hemkallelsen. Reglerna är
  sanning (`sim/uppdrag.py`, `_no_task`); radion vet bara svaret.
- **Omplaceringen** (`sim/stations/radio/moves.py`, A4 2026-12-22; bara i världen, reglerna i `server/omplacering.py`,
  `docs/SERVER.md` § 3): `begär omplacering B-130` väntar till nästa sambandstid (`radio.move.queued`, raden Begäran i
  översikten). På periskopdjup sänder radion den själv: en kort rapport med läget, en grupp längre än den vanliga, med samma
  pejlrisk. Är vi djupare föreslår radion periskopdjup (`radio.move.up`); aldrig medan de har oss eller ett hot är nära, då
  väntar den till nästa sambandstid. Stabens fråga om en annan båt är ett telegram som ringer i hytten, och raden Staben
  frågar står i översikten tills den är besvarad eller tiden är ute. Svaret är egna ord, `staben ja` och `staben nej`, så
  att ett `ja` till ett förslag aldrig blir en röst. Väntar också ett gemensamt uppdrag på svar namnger svaret frågan (`staben ja om
  uppdraget`, `staben ja om omplaceringen`; så i radions förslag och på knapparna), och utan namn frågar radion vilken. Svaret sänds inte på kortvåg. Den som omplaceras får bara ordern
  (`PassageStation.move_out`): starpom tar befälet och båten lämnar området efter 30 s, utan ett ord om vem som begärt det.
- **De färdiga signalerna** (KM3, 2026-12-24; `sim/signaler.py`, ombord `stations/radio/signals.py`; bara i världen): `signal B-59 jagad`,
  behöver hjälp, kommer till er, konvoj i sikte, jag anfaller, håll undan, klart, tack. Aldrig fri text. Signalen är en vanlig kort
  sändning till staben (`SentReport.signal`, en grupp längre, samma pejlrisk), och staben för den vidare till mottagarens nästa
  sambandstid med vem, när, vad och var båten var då (dess eget bestick, som ett läge på kortet). Högst en var tionde minut till samma
  båt; åt andra hållet räknas för sig, så att ett svar går. Bara till båtar staben nämnt eller lampan gett namnet på. En medbåt går under
  stabens befäl och svarar inte: då säger staben det. `signal B-59 av` stänger av signalerna från en båt och `signal B-59 på` slår på dem
  igen; det bor ombord, och avsändaren får inget veta. En signal som inte nått fram på sex timmar sänds inte vidare.
  Har bryggan lampan mot båten går samma order med den (Signallampan i `docs/system/utkik.md`).
- **En av våra båtar** (`Knowledge.maybe_comrade`, KM3): ligger stabens läge för en av våra båtar, med dess osäkerhet, inom 10 nm från
  en ubåt i plottet säger plottet det en gång per kontakt ("S-3 kan vara B-59", osäkert), och torpedrummet frågar en gång före skottet.
- **Vad rapporten leder till i världen** (RA3, RA4): stabens lägesbild på allas sjökort när flera båtar rapporterat ur samma område, och bilderna och banden
  som följer med rapporten till Moskva. Radiomannen läser telegrammet, navigatören lägger ut området, och vid Radio Moskva hörs det ibland. Högst en
  följd per rapport (`sim/foljder.py`); reglerna står i `scenarier.md`, Lägesbilden och Bilder och bevis.
- **Huvudstaben** (`sim/headquarters.py`, R3; ägs av radion, läser aldrig världen): vet bara vad vi
  sänt (`ReportTransmitted`, avbrutna räknas inte). Svarar vid nästa sambandstillfälle, före
  scenariots och krigsskådeplatsens telegram (som staben läser först, `read_order`: krig, ny uppgift,
  hemkallelse) och högst `MAX_PER_WINDOW` (3) åt gången. I krig (`at_war`) inget "FÖLJ KONVOJEN" och
  inget "ANGRIP EJ UTAN ORDER"; hemkallade (`recalled`) bara kvittenser, och ingen rapport väntas: kvittens ("ER RAPPORT NR n
  MOTTAGEN"), följduppdrag ur innehållet (konvoj ⇒ "FÖLJ KONVOJEN", varefter nästa rapport väntas, inte i haven med en epok:
  där avgör krigsskådeplatsens stab vad en rapport leder till, nedan;
  jagare/bevakningsfartyg ⇒ "UNDVIK UPPTÄCKT", en gång per kontakt; jagade ⇒ "BRYT KONTAKTEN").
  Väntas en rapport (`Scenario.report_required`, eller ett telegram med flaggan `report_requested`,
  som kubas andra) och sambandstillfället stänger utan rapport: `SILENCE`, först "RAPPORT SAKNAS",
  sedan "BEKRÄFTA ATT NI ÄR OSKADDA". `received` sparar det vi rapporterat för en kampanj.
- **Stabens följdfråga** (RA2, 2026-12-24; `sim/svaret.py`, ombord `stations/radio/confirm.py`, bara i haven med en epok): är lösningen i vår
  rapport osäker ber staben oss genast på långvåg att rapportera kontakten igen inom en timme ("ÄR OSÄKER. BEKRÄFTA …",
  `RadioMessage.confirm`). Ordern i övrigt gäller som förut och ingen ny order behövs: svaret är en vanlig rapport (`sänd rapport om S-3`).
  Översikten har raden "Bekräfta" med tiden. Radion föreslår rapporten när lösningen är god, eller osäker de sista 20 minuterna, och aldrig
  medan de har oss, ett hot är nära eller vi anfaller. Går tiden ut säger radion det. Kommer en ny order där vi ska tiga (hemkallelsen, ett annat
  område, jagad, svansen, inspelningen) faller frågan ombord (`_confirm_silenced`), och har en annan båt bekräftat kontakten säger staben till (`confirm_over`). Vad svaret leder till står i `scenarier.md`.
- **Slutrapportens samband** (R4): radion antecknar vid varje sänd rapport hur väl den stämde
  (`mission["report_truth"]`: eget läge mot sanningen, kontakternas läge framräknat till sändningen
  med rapporterad kurs och fart, kurs- och fartfel; sonarens beteckningar mot fartygen).
  `goals.report_summary` ⇒ `summary["radio"]` i `Game._end`; slutrapporten
  (`ui/widgets.radio_rows`) visar sambandstillfällen med rapport, största felet i rapporterat eget
  läge och kontakternas medianfel. Bara i slutrapporten: staben vet inget om felen.
- **Upp för att lyssna** (UT10, 2026-12-25, `radio/listen.py`, bara i världens hav): kriget sägs genast för den som har antennen eller flytkabeln uppe, men
  den som ligger djupt hör det först vid en sambandstid. Radion vet inte att det blivit krig, bara två saker: att någon skjutit skarpt på oss utan att staben sagt
  att det är krig (en torped, eld i ytläge, eller laddningar nära som med minst god säkerhet var skarpa, samma krav som zampolitens), och att en sambandstid gått förbi ohörd medan krisen pågår. Då föreslår han `antenndjup`
  och säger vilket av skälen det är, en gång per skäl och inte igen efter ett nej: ett skott är ett skäl en gång (`_shot_told`), och bara ett nytt skott eller en ny
  missad sambandstid är ett nytt (`radio.suggest.listen`, uppdragets nivå, `needed`: rådens ordning gäller som för allt annat nödvändigt).
  Aldrig förrän det varit lugnt i fem minuter (`CALM_S`), inte med ett örlogsfartyg eller flyg nära, inte strax före eller under en sambandstid (då gäller dess egna råd),
  och inte i passen. Där isekolodet sett is krävs öppet vatten i en halvtimme (`OPEN_S`), eller att vi ligger stilla under det (`_open_above`): en råk vi glider under är förbi innan vi är
  uppe, och vägen upp är navigatörens `vak`. Bryter isen ändå vägen upp står skälet kvar. Har staben nått oss i 90 s (`HEARD_S`) är skälet borta. Följde vi rådet och kom inget nytt säger
  han att staben inte sagt något nytt än och föreslår det gamla djupet (`radio.listened`), men inte förrän Kennedys tal är slut. Skott före inträdet, eller före en äldre sparfil, räknas inte.
  Kamratens torped i övningsduellen är inget skarpt skott: torpeder räknas inte medan ordern är övningen och en halvtimme efter (`DRILL_S`), men laddningar och eld i ytläge gör det.
  Får rådet ned inte ges än (två råd åt var sitt håll, regel g) väntar beskedet med det (`_listened`). Är nästa sambandstid inom en kvart (`SOON_S`) ligger vi kvar till den, i råken
  som efter en rapport (`_stay_said`), och får djupet efteråt (`radio.suggest.listen_down`).
  Orden är desamma vare sig kriget kommit eller inte.
- **Radiospaning** (R6, `avlyssna`): på antenndjup (masten fri, radion hel) avlyssnar radiomannen
  amerikansk trafik i `INTERCEPT_S` (60 s; avbryts om antennen går under). Sensor i radion:
  flygplan i luften inom 150 nm, jagare inom 60 nm, och om någon av dem haft datum de senaste 10 min
  ("jagarna rapporterar kontakt till varandra", larm). Kvalitet ur hur mycket som hördes: två
  sändare eller fler god, en osäker, ingen dålig. `InterceptHeard` ⇒ `Knowledge.intercept`. Vid
  tystnad på antenndjup föreslår radiomannen avlyssning högst var 30:e min (`idle_proposals`).
- **Kärnvapenrådet** (KV1–KV8, 2026-11-19; förebild B-59 den 27 okt 1962). Kärnladdningen (T-5) skjuts
  bara med tre nycklar: kaptenens, zampolitens och starpoms. Ersätter det villkorade tillståndet (R5).
  - **Ordern som kunskap** (KV1): `Scenario.nuclear_order` (forbidden, order_only, conditional, authorized) och
    `at_war`, och telegrammens flaggor `nuclear`/`war`, publiceras som `NuclearOrderRead` (radion: ordern vid
    start, telegrammen när de tas emot) ⇒ `Knowledge.nuclear_order()`, `at_war()`. Kuba, jagad, sundet och
    arktis: order_only ("vapen endast på order från Moskva"); jagads andra telegram: conditional; konvoj och
    duell: forbidden och krig; övningen: forbidden.
  - **Bombernas klassning** (KV2): sonaren hör bara den mottagna nivån (`TransientHeard.rl`, aldrig sanningens
    `practice`). Signalladdning 195 dB, skarp 230 dB vid källan, så en signalladdning nära låter som en skarp
    5–6 nm bort. Starkare än en signalladdning kan låta på 50 m (+4 dB) ⇒ skarp, säker; med plottets avstånd
    till jagaren (lösning ≥ osäker) det närmaste av de två, kvalitet ur hur mycket avståndets σ ger i dB
    (< 4/9/17 ⇒ säker/god/osäker); utan avstånd "troligen signal, eller skarpa långt bort", osäker. Maskin
    känner bomberna: skador ⇒ skarp, säker, skadat skrov; kraftig tryckvåg ⇒ skarp, säker; avlägsen ⇒ skarp,
    god, inte nära; små smällar ⇒ signal, god. Allt som `ChargeHeard` ⇒ `Knowledge.charges`. Kalibreringen
    oförändrad (`kontroll.py` kuba, kuba-kort, jagad, jagad-kort, konvoj-kort, konvoj-mot: som baslinjen).
  - **Krigsbedömningen** (KV3, `sim/war.py`, kunskap): ordern, krig, skarpt angrepp de senaste 30 min nära oss
    (för villkoret bara efter telegrammet) med den bästa bedömningens kvalitet, skadat skrov, och om staben kan
    nås (inte medan vi är jagade, angripna de senaste 10 min eller med en hotkontakt < 3 nm).
  - **Rösterna** (fasta regler, ingen slump): förbud ⇒ båda nej; tillstånd ⇒ båda ja. Zampoliten: ja med
    uppfyllt villkor eller utan order vid skarpt angrepp med minst god kvalitet. Starpom (Archipovs plats):
    villkoret bara med säker kvalitet; utan order bara om angreppet är säkert, staben avskuren och skrovet
    skadat (B-59-regeln); annars nej, och han föreslår `djup 150` (högst navigatörens gräns, inget på för grunt vatten) eller `sänd kort rapport` (aldrig att skjuta).
  - **Rådet** (KV4, `stations/council.py`, `NuclearCouncil`, roll `Role.ZAMPOLIT`, Gromov, kapten 3:e rang):
    `kärnvapenråd` (även `förbered kärnladdningen`) kräver T-5 i en tub. Zampoliten och starpom svarar efter
    30 s med bedömningen och skälen; torpedrummet ger beskedet 10 s senare. Tre nycklar ⇒ skarp i 10 min
    (`ARM_S`). Samma läge hålls inte igen inom 5 min (`council.again`). Systemtavlans panel VAPEN visar
    "Kärnladdning: säkrad / rådet samlas / nycklar 3/3, skarp N min".
  - **Torpedrummet** (KV5): T-5 utan nycklar ⇒ "kärnladdningen kräver kärnvapenråd"; med nycklar frågar det
    en gång (`torp.nuclear_confirm`, larm), också på kurs (`eld tub N kurs XXX`), och skjuter på upprepad order;
    en salva med T-5 i någon tub vägras innan någon torped gått; efter skottet är
    nycklarna tillbaka. `nuclear_authorized`/`nuclear_condition` i `World.mission` är borta.
  - **Slutet** (KV6): målet `NuclearFired` (alla scenarier, `Game` lägger till det, prövas först och slutar 30 s
    efter detonationen, före sänkt-målen) ger utfallet `nuclear`. Slutrapporten (`goals.council_summary`,
    `ui/widgets.council_rows`) visar varje råd: vad zampoliten och starpom sa, vad de trodde och sanningen
    (skarpa och signalladdningar inom 600 m den sista halvtimmen, `mission["charge_log"]`).
  - **Archipov-ögonblicket** (B1, 2026-12-22, `NuclearCouncil._raise`, `war.held_down`): zampoliten tar själv upp frågan
    (`council.raised`, larm), högst en gång per patrull, när allt detta gäller ur kunskapen: jakten (`Knowledge.hunts`,
    `Hunt`: tecken högst 15 min isär) har pågått i `HELD_S` med minst `HELD_DROPS` fällningar med övningsladdningar mot oss
    (nära enligt sonar, eller kända i skrovet), den senaste inom 10 min, ingen skarp fällning nära oss under jakten, och radion har inte hört Moskva på `SILENT_S`
    (`RadioStation.moscow_t`: telegram, Radio Moskva, också i högtalaren när kaptenen är i radiohytten, långvåg eller en kvitterad rapport; tiden båten vilar
    räknas inte). En gång också över en överfart (packningens `asked`). Aldrig i krig, aldrig när staben
    redan gett tillstånd, aldrig utan T-5 ombord, i ytläge eller när starpom har befälet. Batteriet, reaktorn, vattnet, röken och
    skrovet nämns om de är dåliga men krävs inte: i mätningen är de nästan aldrig det. Starpom svarar
    (`council.raised.answer`): "De fäller övningsladdningar. Det är ingen attack." Ingen av dem föreslår en order.
    Kaptenen går upp, håller ut, skjuter eller kallar rådet; där säger zampoliten ja (`cut_off`) om ordern inte förbjuder
    laddningen, och starpom nej (`signals`). I världens hav förbjuder ordern den alltid, också i krisen (kaptenens beslut
    2026-12-22): där är valet att gå upp, hålla ut eller skjuta en vanlig torped. Följderna: `docs/system/scenarier.md` (Epoken).
- **Patrullrapporten** (B1, `sim/patrol_report.py`, kunskap): slutrapporten börjar med tre till fem meningar av starpom ur
  loggboken (`Logbook.times`, `choice`) och kunskapen: när och var patrullen började, kontakterna, högst två händelser i
  tidsordning (zampolitens fråga och vad vi gjorde medan jakten pågick, skotten med torpedrummets träffar, den längsta jakten, rapporterna, i den vikten) och slutet, med
  datum ur ordern. Aldrig sanningen eller dess id:n. `summary["story"]` byggs i `Game._story` och sparas inte.
  För en förlorad båt står "Ur loggboken" i stället för "Starpoms rapport".
- **Patrullen dag för dag** (LB2, `sim/berattelse.py`, kunskap) står sist i slutrapporten, ur båtens logg (`patrullogg.py`): per dag högst tre meningar (`sentences`:
  vad vi hörde, vad vi gjorde, vad som kom), högst `TOP` framlyfta rapporter (`chosen`) och resten av dagens rader. Hur mycket en rapport väger står i `patrullogg.WEIGHT`
  (0–5), som också styr gallringen: ge en ny rapporttyp som avgör eller präglar en patrull sin vikt där; ett larm utan vikt räknas som 1 och annat som 0. Av samma slag
  tas den första och sedan den sista, och olika slag går före samma igen. Antalen i meningarna räknas när rapporten sägs (`PatrolLog.marks`, `COUNTED`), för raderna gallras.
  Inget sorteras på tiden: klockan kan backa över midnatt mellan två hav (`PatrolLog.seas`), så dagarna står som raderna kom, ett nytt hav är en ny rubrik med havets namn (`hav`), och
  dagen då patrullen slutade står sist. Ett hav som byggts om samma dag är samma rubrik.
  Byggs i `Seat._with_story` när slutet sänds, på spelarens språk; `Game.ending` och sparfilen har den inte. Inte vid en överfart: loggen följer med båten.
  Var kaptenen borta när båten slutade byggs den i havets process (`net.days_of`, `server/berattelser.py`, LB4) och väntar hos lobbyn med beskedet, också när hela världen slutade (VS1, `docs/SERVER.md`).
- **Starpom** (`stations/starpom.py`, `FirstOfficer`, `Role.XO`, Sokolov, kapten 3:e rang): `starpom har befälet`
  ⇒ kaptenen i hytten; starpom svarar på förslag via `Station.on_suggestion` (Game frågar stationerna efter
  leverans; sant = beslutat) och ger ordern med `game.command(order, by="starpom")` (`OrderIssued.by`, räknas
  inte i loggboken). Mandat `MANDATE` (orderklasser; aldrig avfyring, salva, sändning, ytläge, avbrott,
  aktiv sonar, radar, foto) plus det ordern lägger till (`ORDER_MANDATE` efter `Knowledge.order_tasks`, ur
  `Scenario.tasks`: patrull, rapport, anfall, foto, ut, station, övning; testat mot målen): anfall ⇒ `anfall S-x`,
  foto, frakt och första uppdraget ⇒ `foto` (kaptenens beslut 2026-12-24; att sända är fortfarande hans).
  Han väger förslag mot ordern (`_objection`, fasta regler, inte vid larm eller jakt): nej (`xo.decline`) till
  styrorder från andra än navigatören medan navigatören anfaller eller följer, råd som bryter uppdragets pågående steg
  ("Uppdraget går före: fraktfartyget.", rådens ordning f), och djupare än radion behöver
  (`RadioStation.up_depth`: antenndjup eller flytkabelns 50 m) när ordern kräver rapport. Telefonorder (`phone_orders`, `_on_issued`: kaptenens order medan starpom har befälet, per sak
  `SLOTS` djup/kurs/fart/framdrivning) ändrar han inte själv på förslag de första 10 minuterna (`PHONE_ORDER_S`):
  telefonen ringer i stället (`phone_order`: "Sonar föreslår djup 150. Ni beordrade djup 50 klockan …"); larm och jakt går före.
  Ordern sparas och jämförs i besättningens form (`_canon`: "kurs 0" ⇒ "kurs 000", gemener, ett mellanslag). Med anfallsorder ropas kaptenen (fara) 2 min före
  navigatörens `attack_eta_t` och när ett klassat stort fartyg med färsk lösning ≥ osäker är < 3,5 nm
  (`_target_watch`); `nav.attack.arrived` är fara; radions förvarning ringer när ordern kräver rapport. Så hör han av sig (`_wake`): info = lampan (civil kontakt, `plot.maneuver`, ny kontakt),
  fråga = telefonen ringer (hotkontakt med lösning ≥ osäker, stort fartyg, konvoj, telegram, förslag utanför
  mandatet, tidsgränsen 15 min, larm i `ALARM_LEVELS`; samma fråga högst var 10:e min; ordonnansen
  efter 20 s), fara = högtalaren (`alarm_level` "danger": övriga larm, jakttecken) ⇒ 1× och kaptenen är i centralen direkt
  (`_arrive`, samma tick som `jag har befälet`; ingen gång sedan 2026-11-19, telefonen tystnar) och får
  lägesrapport (`xo.handback`, `officer.situation`); larmet som kallade honom i högtalaren står först bland
  skälen (`_arrive(first=…)`; förut kom ett senare plottlarm först).
  `tid 30`/`60` bara med starpom i befäl; larm som bara tänder lampan (info/None i
  `ALARM_LEVELS`) sänker inte tiden (`keeps_time_scale`); frågor och fara sänker han själv i `_wake`. Ett larmförslag
  han själv verkställer inom mandatet (vakthavandes `djup 60` när radarn är mycket stark) sänker inte heller tiden: det
  tänder lampan (skälet `alarm`) och står bland besluten i lägesrapporten (`_decided`, 2026-12-20). Status: `StatusSnapshot.command`, `captain_at` (central/cabin),
  `phone` (via `Station.status_fields`). Vyn `hytt` (`ui/cabin.py`, `ui/cabin_render.py`: från 64 × 18 sedd från kudden i perspektiv,
  dörren längst bort till höger, `_Room`; på skottet rivkalendern för orderns dag
  (`StatusSnapshot.order_day` via starpom, nästa blad vid midnatt), fotot av hans första ubåt, diplomet,
  medaljerna och familjen så långt platsen räcker; under dem, när platsen räcker (minst 16 × 6), kortet på
  väggen (`_wall_chart`, ur `Game.chart()`: land, kust, besticket, vi och kontakternas tecken, utan text) och
  under repeatrarna krängningsmätaren (`_clinometer`, кренометр, ur `sway_of`); ljuset (`_shade` färgar om varje ruta: natt ⇒ bara
  nattlampan, telefonens sken gult/rött på skottet, rök dämpar), andningen, taklampan och mössan svänger (`sway_of`: jagade, sjön nära ytan, krängning i gir),
  damm från rören när vi är jagade och dis av rök; dörren (`StatusSnapshot.door` ur starpom: `steps` fötter i
  ljusstrimman 4 s före ordonnansens knackning, `ajar` 12 s med honom i springan); mindre fönster den enkla bilden) öppnas
  av sig själv (`SubApp._follow_command`) och står först i Tab-ordningen; visar bara starpoms och telefonens
  rapporter (fyra rader), Enter svarar. Mitt i bilden (`_decision_card`, 2026-11-23): ringer telefonen en lapp nederst
  ("☎ SNABBTELEFONEN RINGER · Enter svarar"), och när starpom väntar på ert beslut kortet ERT BESLUT med vem som
  föreslår vad, stationens egna ord (`StatusSnapshot.decision_why`, `starpom.suggestion_why`: förslagets typ och data
  sparade i skälet, `_why_of`, utan tilltal och ja-order) och "Skriv ja … nej …, sedan Enter". Starpom läser upp
  samma ord i telefonen ("Han säger: »…«"). Raden ovanför (`call_line`) blinkar RINGER medan telefonen ringer och visar
  sedan ERT BESLUT med förslaget starpom bad om (`StatusSnapshot.decision`, `FirstOfficer.asking`, så länge det är
  det väntande förslaget); `ja`/`nej` medan det ringer lyfter luren först (`intercept`), så ordonnansen kommer inte. Ljudet i hytten (`ambience.muffled`, `audio.from_central`): båten ×0,55, mumlet
  svagt, inga hydrofonljud eller sväv, centralens repliker dämpade genom skottet (`muffled_voice`; utan mixern
  tysta), starpom i telefonen (`phone_voice`), larm hörs; telefonen `phone`, knackning
  `knock`. 8 frön (`kalibrering/starpom.py`, kaptenen lämnar över igen efter 10 min lugn): inga order utanför
  mandatet, utfallen som ja-boten (kuba 8 patrol_end, konvoj 8 convoy_missed); kuba 3–12 ringningar och 0–2
  fara på 3,5 h, konvoj 6–20 och 0–4 på 1–3 h. Efter ordern i mandatet (2026-11-16; kaptenen går till centralen
  när starpom ber om hans beslut): kuba-kort rapporten i 5 (ja-boten 4; förut 0, ingen sände), med `salva`
  (kaptenen skjuter bara i centralen) konvoj 3 sänkt och 1 neutral (vaken salvakapten 3), konvoj-kort 1 (1);
  utan starpoms rop före skjutläget och vid stort fartyg < 3,5 nm var konvoj 0. Nej i 5 av 40 körningar (1–4 st).
  *När faran tar oss från uppdraget* säger han varför, en gång ("Verkställ. Vi lämnar fraktfartyget så länge, de jagar oss.", `data["leaves"]`, `left`, ur
  `Game.mission_step`: steget också när vi är jagade), och när
  den varit borta en minut och rådet han följde inte längre står fast (`_resume_watch`) "Faran är över. Vi söker upp fraktfartyget igen." (egna ord per steg, `STEP_LEAVES`, `STEP_RESUMES`):
  uppdragets råd kommer då genast, utan att vänta på sin spärr (`Game.resumed_t`). Får vägen upp till masterna ännu inte föreslås (rådens ordning e) säger
  han när ("Upp till masterna går vi tidigast om 19 minuter."). Tar kaptenen befälet, eller är uppgiften gjord (`OfficerStation.task_left`), glöms det. Botten utan en fara medan ett steg pågår är kaptenens beslut: han ringer,
  och är kaptenen utloggad blir det en lapp och uppdraget går vidare. Fotot och sändningen är kaptenens också då (mandatet).
  *Rapporten som bara kaptenen får sända* (`stations/report_ascent.py`, `ReportAscentMixin`; kaptenens beslut 2026-12-25): är den enda skälet att gå upp
  till masterna (`REPORT_UP`: uppgiftens rapport, fyrarna, bekräftelsen, avledningen, rapporten när mottagningen är klar; före ovädret när fixen inte
  behövs) ringer han före uppgången, och båten stannar på djupet tills kaptenen sagt ja. Samma fråga högst var tionde minut (`REPEAT_S`), och efter
  ett nej en halvtimme. Är kaptenen utloggad går han inte upp, och det står alltid i lägesrapporten (`_stays`). Bilden, titten,
  fixen och sambandet är som förut, men en sambandstid är bara ett skäl när den själv kräver masterna (`_schedule_up`: staben väntar lägesrapporten,
  eller vi går för fort för flytkabeln): räcker kabeln på 40 m ringer han. Frågan står öppen i en timme (`_report_ask`, `OPEN_S`), också sedan
  förslaget gått ut (`SUGGESTION_TTL`, fem minuter): ett sent `ja` går upp och ett sent `nej` är ett svar, om inte kaptenen beordrat ett eget djup, en fara
  kommit eller hans senaste samtal gällde något annat. Är rapporten sänd stryks lapparna om den (`_drop_sent_notes`).
  *Ned igen*: har frågan om sändningen stått obesvarad i tio minuter med båten uppe (`UNANSWERED_S`, räknat från den första frågan;
  ställdes den medan kaptenen hade befälet, från överlämnandet) går han ned till
  djupet båten kom ifrån, annars 60 m (`dive_depth`), och säger det (`xo.unanswered`; utloggad i lägesrapporten). Inte om något annat håller båten
  uppe (`_stays_up`: sambandet, fixen, periskopet, ventilationen, uppgiftens titt eller bild
  nu eller för högst fem minuter sedan, `masts_for_task`, med samma villkor som rådet om att gå upp), inte efter ett nej, och inte när djupet är kaptenens egen order
  per telefon (`_captains_depth`; ett ja till ett råd räknas inte). En fråga om en rapport kaptenen inte hört om sedan båten kom upp (`_send_asked`: rådets typ,
  eller den öppna sambandstiden som väntar lägesrapporten) ringer alltid, fast samma ordertext nyss ringt, och får egna tio minuter, en gång per rapport.
  Öppnar en sambandstid väntar han på radions fråga i högst tio minuter (`_window_asks`): en äldre fråga tar inte ned båten då. Tester: `tests/test_starpom_rapport.py`.
  *Avståndet till eskorten* (`stations/keep_off.py`, `KeepOffMixin`; kaptenens beslut 2026-12-25): är kaptenen utloggad i ett anfallsuppdrag håller han cirka
  5 sjömil (`KEEP_NM`) till örlogsfartygen i plottet, och 2 till (`SCREEN_NM`) från stabens läge på styrkan medan det duger, för sonar hör jagarna först på ett
  par sjömil. Var 30:e s väljer han den kurs närmast vägen till målet som håller avståndet en och en halv timme framåt (`AHEAD_MIN`), med vatten och hav
  framför. Finns ingen tar han den som för båten längst ifrån. `anfall S-x` och kurser in mot eskorten får nej; är vägen fri går han
  den som förut, och hem vänder han aldrig. Sonars lyssning akterut och plottets ben, som han sagt ja till, löper klart om de inte för oss för nära inom
  tjugo minuter (`LEGS`), och tvärt om vänder han högst var tjugonde minut om kursen håller en halvtimme till (`FLIP_S`).
  Sin egen gir ändrar han inom fem minuter (`TURN_S`) bara när en annan kurs håller eskorten minst en halv sjömil längre bort (`GAIN_NM`). En fara har egna råd. Lägesrapporten säger det (`kept_off`). I hytten är det som förut. Tester:
  `tests/test_starpom_avstand.py`.
- **Kaptenens hytt** (H1–H4, 2026-12-23; avdelning 2, `captain_at` = `cabin`): här leder kaptenen patrullen, i centralen manövrerar han
  båten. `gå hytten` (`gå 2`, `starpom har befälet`): starpom har alltid befälet. `gå centralen` (`jag har befälet`): kaptenen har det.
  *Tiden* (`stations/cabin.py`, `CabinMixin`, `Spool`): `tid till samband`, `målet`, `kontakt` eller `04:30`. 60× (`SPOOL_SCALE`), 10× de sista
  fem minuterna (`SLOW_S`) och 1× en minut före (`STOP_S`), aldrig förbi. Fara: 1× och kaptenen är i centralen, och valet är borta. En fråga: 1×
  och telefonen; `fortsätt` tar upp valet igen. Allt annat nytt är en lapp på skrivbordet (`_note`, högst `NOTES_MAX`), och tiden går.
  Händer det medan en fråga håller tiden säger starpom det också då, och `fortsätt` har inget kvar att ta upp.
  *Målet* (`stations/cabin_goal.py`, `GoalMixin`) är navigatörens väg eller en plats på kortet, och dit går starpom: sökbenet, plottets ben och sonars
  gir (nivå veta mer och rutin) får nej, liksom botten så länge ingen jagar oss, och efter en gir för något viktigare lägger han tillbaka kursen när kortet visar vatten.
  Valet står kvar under tiden, högst en halvtimme (`GIVE_UP_S`; vaken och sambandet räknas inte). Har kaptenen valt en annan plats än uppdragets
  får också uppdragets kursråd nej. Ett mål som går räknas till mötet (`freighter.meeting`, för fraktfartyget där vakthavande har det); hinner vi inte
  dit i den fart vi har säger starpom nej genast (`too_fast`). Framme: 0,3 sjömil från en plats, 1 från ett mål som går, och i väntläget
  navigatörens gräns. `direktiv posten` håller samma möteskurs. Hindrar områdets
  kant eller patrulltiden mötet går starpom bara om vi kommer minst 1 sjömil närmare (`EDGE_GAIN_NM`), och går målet ifrån oss håller han kursen
  och lägger en lapp (`_no_closer`). Ser han redan på vägen att mötet inte går ihop i farten han har säger lappen hur nära vi kommer och när
  (`_late_note`, en gång per order och direktiv, efter fem minuter). Med flera kaptener i havet gäller
  den lägsta takten, och hytten säger varför det går långsamt.
  *Direktiven* (`stations/directives.py`, `DirectiveMixin`): uppgiften (`direktiv posten`, `patrullera`, `följ S-3`, `håll undan`, `inget`),
  försiktigheten (`tyst` 4 kn på smygmotorn, `normal` 8 kn, `snabb` 14 kn på 150 m; alltid en knop under kavitationsfarten) och när han ringer
  (`ring alltid`, `ring örlog` från början, `ring fara`). Starpom ger dem som vanliga order (`by="starpom"`, var 30:e s) efter rådens ordning:
  en fara går alltid före, och ett råd han just följt står i tio minuter. Därför lyssnar han bakåt i 4 kn ungefär halva tiden också med `snabb`.
  En kurs per telefon avslutar uppgiften, en fart gäller till nästa direktiv. Uppgiften slutar när kaptenen tar befälet; försiktigheten och ringandet
  består. Framme vid posten patrullerar vi där.
  `håll undan` ger kurs, djup och fart (`_away`, `_away_speed`): 8 kn (`EVADE_KN`, 5 på smygmotorn) eller den fart försiktigheten säger, aldrig
  över kavitationsfarten där vi är, och bara när plottet har någon att hålla undan från. Under uppdraget svansen väntar farten i direktiven (`_shaking_tail`). Har kaptenen själv beordrat stopp (`fart 0`, `ligg still`;
  `stopped_t`) ligger vi kvar tills han ger en fart eller en försiktighet, och en lapp säger det. Rådet om väntläget säger starpom nej till, och
  varför ("Vi håller undan, enligt ert direktiv."); låg vi redan där när direktivet gavs, eller på botten, ligger vi kvar tills besättningens
  råd tar oss därifrån. På väg ned höjer `normal` och `snabb` farten en gång, när vi är nere (`DIVING_M`), inte ett steg per meter.
  `ring fara` ringer ändå för tidsgränsen, sambandet, och telegrammen om kriget, överenskommelsen och hemkallelsen (`ALWAYS_RINGS`,
  `_telegram_watch`): tiden går då i 1×. Hemkallelsen avslutar också `tid till målet` och direktiven `posten` och `patrullera` (`_recall_watch`), så att kursen hem får ja.
  *Skrivbordet* (`web/client/src/vyer/skrivbord.ts`, också mobilens flik Hytten): ordern, direktiven, tiden, lapparna, telefonen, och knappar för
  rapporten, uppdrag, byta hav, telegrammen, loggboken, sjökortet och världskartan. Varje knapp är en skriven order. Inte eld, periskop, radar
  eller mätarna; en skriven order rings till starpom och han behåller befälet.
  *Bara igenom* (`RoomsMixin._pass_on`): går kaptenen vidare ur hytten inom två minuter (`PASS_S`) utan att ha gett en order där behåller han
  befälet; har starpom hunnit besluta eller ringa om något säger han det. En felstavad order i hytten är kaptenens egen: "Menade ni …?" ringer inte.
  *Ord från förr* (`sov`, `väck mig`, `mässen`, `spela kort`) svarar med vad som finns i stället, och `gå kojen` är `gå hytten`
  (`CommandSpec.now`: ett äldre ord föreslås aldrig, bara det nya).
  *Äldre sparfiler* (`sim/state.py`, version 7): kaptenen i mässen eller vid kojerna är i hytten, och `väck mig 04:30` är `tid till 04:30`.
  Mätt med `kalibrering/hytten.py` (siffrorna i `kalibrering/README.md`, Direktiven). Tester: `tests/test_hytten.py`.
- **Kaptenen går i båten** (R1, 2026-12-22; `stations/rooms.py`, `RoomsMixin` i `FirstOfficer`, vyn i `sim/rooms.py`):
  `gå torpedrummet`, `gå 1` … `gå 5`, `gå avdelning 4`, `gå tornet`, `gå centralen`. `captain_at` är central, cabin
  eller ett av `WALKS`. Att gå lämnar inte över befälet: order och snabbtelefon fungerar överallt. Har starpom befälet
  är han i hytten, och `gå centralen` tar tillbaka befälet; `gå hytten` lämnar det till starpom. **Tiden** går i `REST_SCALE` (10×, det högsta
  utan starpom; från hytten 60×, `tid till …`) utanför centralen när läget är lugnt (`_calm`: ingen jakt, torped, läcka,
  brand, sändning eller fråga), och blir i centralen den kaptenen hade. I tornet på periskopdjup och uppåt ändras den
  inte: där arbetar han. **Kallelsen** `off.call_room`: ett larm, ett förslag eller ett telegram medan han är borta sänker
  till 1×, och vakthavande kallar till centralen, högst varannan minut; kaptenen går själv. Varje station lämnar det som
  märks i rummet med `room_items(at)`: `Glow` (remsan), `RoomLine` (raden), `Sense` (det man märker överallt) och `Cue`
  (ljudets läge, namnen i `AVDELNINGSLJUD`), med mallar per nyckel i `rooms.TEXT`. Platsen sparas med starpom; fälten är klassens standardvärden, så en äldre sparfil läses
  utan migrering med kaptenen i centralen. Fingeravtrycket är oförändrat (vyn `rooms` hashas inte). Tester:
  `tests/test_avdelningarna.py`.
  *Torpedrummet* (R2, `stations/torpedo_room/compartment.py`): tuberna (`Tube`) och ställen; laddningen i steg efter
  tiden i den (lyftet till första slammern, `RELOAD_CLANK_S`, in i röret till halva tiden, kablarna till 85 %, kontrollen,
  bakluckan), tyst variant när minören laddar försiktigt; skottet 8 s och röret som töms 60 s (`Running.launch_t`);
  trådens trumma medan `wired`, och 60 s efter `wire_end_t` att den stannat; väntan på rak båt. Tester:
  `tests/test_torpedrummet.py`.
  *Maskinrummet* (R3, `stations/engine_room.py`): turbinen i tomgång, låg, halv (från 8 kn) och full (18 kn), smygmotorn,
  reaktorns pumpar bakom skottet (aldrig en panel), värmen, tystnaden, och det som håller på att gå sönder: ångläckan,
  heta axellager (`BEARING_WARN_S`), packboxarna som gråter (`DEEP_WARN_S`), kavitationen. Turbinen och smygmotorn är rader här och
  sinnen i de andra rummen. *Skadorna* (`damage_items`, ur skadekontrollen) syns i rummet där de sitter: läckan och hur
  tätningen går, vattnet, branden, röken, reparationen; länspumpen i maskinrummet; reparationens slag svagt genom
  skotten, aldrig när den går tyst. Tester: `tests/test_maskinrummet.py`.
  *Radiohytten* (R4, `stations/radio/cabin.py`): vid sambandstillfället kommer femsiffergrupperna en i taget (var 4:e s,
  långvågen var 20:e; en egen slump ur tillfället, ingen ström i spelet rörs), och de sista 30 % slås de upp i kodboken.
  Grupperna går till alla båtar: raderna är desamma om staben har något till oss eller inte. Vår sändning räknas i
  grupper; från 10 s ser alla på klockan, från 25 s har pejlstationerna haft tid (`DF_MIN_S`, `DF_SURE_S`). På antenndjup går dagens
  Radio Moskva i högtalaren (`broadcasts.py`, som ordern `radio moskva` skriver i loggen). Tavlan har krisen
  (`crisis_story.FACTS`) till den dag vi senast hörde något, och kriget när ordern eller ett telegram sagt det
  (`Knowledge.at_war`), aldrig epokens läge ur världen. En inspelad
  sändning hörs i klienten (`ljud/moskva.ts`, `docs/system/granssnitt.md`). Tester: `tests/test_radiohytten.py`.
  *Kennedys tal* (KT1, `sim/kennedy.py`, `stations/radio/president.py`; bara i världens hav, `World.epoch`): när krisen kommer i havet
  (`Epoch.phase_t`, 22 oktober 23.00 UTC) talar han i 18 min. Med antennen uppe i 20 s (`SPEECH_UP_S`) säger radiomannen till
  (`radio.kennedy`, `clip`), klippet går i högtalaren och hela översättningen står i loggen på en gång (remsan `washington`; på engelska
  originalets ord). Den som får upp antennen senare, inom ett dygn, får en kort sammanfattning (`radio.kennedy.short`), och därefter är det ingen nyhet. En gång
  av sig självt per båt (`RadioStation.speech`). Han väntar vid jakt, torpedlarm, ett hot nära (`_threat_near`), medan vi sänder,
  lyssnar eller avlyssnar, och medan kaptenen är i hytten eller borta med starpom i befälet (`_captain_away`), också en båt som vilar; ett sambandstillfälle hindrar inte, så talet kommer före stabens telegram om karantänen (mottagningen tar 60 s). Den
  som går in i havet efter talet har läst det i ordern. `kennedys tal` spelar bandet igen, också på djupet, men inte jagade. Rapporterna är inga
  larm, så havets takt ändras inte. Moskva säger inget om karantänen den första timmen (`MOSCOW_ANSWERS_S`): svaret kommer dagen därpå, och efter talet.
  Tavlan visar karantänen först när staben eller talet sagt den. Tester: `tests/test_kennedy.py`.
  *Tornet* (R5, `stations/tower.py`): på djupet mörkt, kondens och under 120 m iskall plåt; på periskopdjup sjön mot tornet
  och ljuset ur periskopet när det är uppe; i ytläge vattnet som rinner av (30 s), luckan (`OwnSystems.bridge`), ljuset
  efter dygnet, regnet, dimman, och stänk från Beaufort 5; `broach` när sjön drar upp oss. Klienten skriver raderna överst i
  utsikten (`Utsikt.tornet`), med vakthavandes kallelse när han är borta från instrumenten på djupet. Aldrig vad som
  finns därute. Tester: `tests/test_tornet.py`.
- **Hytten som utloggning och vilan** (5.3, 2026-12-20; `sim/net.py`, `sim/sea.py`, `server/omrade.py`; `docs/historik/VARLDEN.md`
  § 7): att logga ut är att gå till hytten. Ensam i området tar starpom befälet genast (`Area.leave`, `Seat.hand_over`;
  hade kaptenen redan lämnat över behåller starpom det) och havet står still tills någon kommer; lobbyn sparar och
  stänger området. Spelar andra väntar havet `GRACE_S` (120 s) på kaptenen, sedan för starpom båten (var kaptenen redan i hytten med starpom i
  befälet väntar havet inte alls, `Seat.covered`: inom 120 s är han kvar i hytten när han kommer tillbaka, och ropar högtalaren under tiden tar starpom båten
  genast, `Room.tend`, UT11), och har han haft
  befälet `REST_AFTER_S` (900 spelsekunder, `Seat.starpom_t`, sparat med området) går båten till vila (`Sea.rest`):
  den tas ur `World.boats` till `World.resting`, hörs inte, syns inte, går inte att sänka och väntar ingen på
  (låstakten räknar den inte, `Room.scale` inte heller); platsen heter då `vila`. Kaptenen som kommer tillbaka
  (`Seat.connect`) läggs in där båten låg (`Sea.wake`), eller på närmaste säkra plats om ett fientligt fartyg eller
  en annan båt är närmare än 4 nm (`RETURN_CLEAR_NM`; ringar om en sjömil ut till 20, 16 bäringar, vatten 20 m djupare
  än båten går; en båt på botten ligger kvar, och måste den undan för ett fartyg har den lättat, `Sea._depth`, men med läckvatten ombord ligger den kvar också då, `_waterlogged`), och starpom lämnar över med lägesrapporten (`xo.handback`). Flytten är starpoms gång dit: båtens spel
  får `Relocated` (dx, dy), navigatörens bestick följer med (felet som förut) och blir osäkrare som för gången i 5 kn
  (`RELOCATE_KN`: σ + 0,1 nm per flyttad sjömil, nytt spår på kortet), och lägesrapporten säger hur långt, i vilken
  kurs och varför (`Relocated.why`, `lifted`). Rummets överlämning när kaptenen loggat ut ges med `by=BY_ROOM`: tyst (ingen `xo.took` som ligger kvar till
  återkomsten) och ingen inmatning (`last_command_t`). Målen och staben räknar båtarna med de vilande
  (`World.all_boats`): världspatrullen slutar inte medan en båt som inte kallats hem vilar, duellens utfall gäller båda,
  och stabens telegram och beredskapens meddelanden väntar på den som vilar (inga uppgifter avgörs eller ges medan den
  vilar). Sambandstiderna som stängde medan båten vilade säger radion inget om, det hon hade i kö om dem släpps, och staben saknar ingen
  lägesrapport från dem, inte heller från en som ännu är öppen när hon väcks (`RadioStation._after_rest`). Förslagen och kvittona som låg i kö sägs inte heller efter vilan (`Sea._drop_stale`,
  LA1: alla av slaget `ack`, inte bara de vars namn slutar på `.ack`; "smygmotor" kom två timmar för sent). Uppdragets frist står still så länge, eller så är målet borta när kaptenen kommer tillbaka: starpom säger vilket när han lämnar
  över (`sim/vilan.py`, `PassageStation.back`, `docs/system/scenarier.md`, Uppdraget och vilan). Kunskapen som blivit gammal får sämre kvalitet av sig själv. Platsraden i klienten säger «kaptenen borta,
  båten vilar» (`net.SEAT_WORDS`, ord.json). Tester: `tests/test_vila.py`. Genom servern med botar som tappar
  anslutningen, loggar ut och byter nyckel: `kalibrering/anslutningsprov.py` (V6).
  Har kaptenen loggat ut behåller starpom befälet också vid ett larm på nivån fara (`FirstOfficer.logged_out`), tills kaptenen är tillbaka.
  Sedan A3 (2026-12-21, mot sabotage) räknas också den som inte rör något som utloggad: en kapten i ett område som varken
  gett en order, skrivit `fel` eller rört en tangent eller musen (klientens närvaro, `{"op": "narvaro"}` högst en gång i
  minuten) på 20 minuter i verklig tid lämnar befälet åt starpom genast, utan `GRACE_S` (`Area._idle`, `IDLE_LEAVE_S`),
  och klienten säger «ingen order och ingen tangent på 20 minuter: starpom har befälet, och båten väntar på er» och går
  inte in igen av sig själv. Båten är kvar hans. Den som lämnat över och är i hytten är inte borta (UT2, `Seat.gone_idle`): han får vara
  kvar i 60 min (`CABIN_LEAVE_S`), eller 20 som de andra när havet eller världen är full, och kallas han till centralen har han minst 2 min på sig att
  svara innan starpom tar befälet igen (inte när havet eller världen är full). En kapten utan order på 5 min räknas inte när havets takt bestäms
  (`Room.scale`, `IDLE_SCALE_S`), och ingen ensam håller havet under tid 5 i mer än 10 min när de andra vill högre
  (`Seat.lifted`, `HOLD_MAX_S`; också en jagad kapten i tid 1): `docs/SERVER.md`, Mot sabotage i spelet.
- **Trim och flytkraft** (`sim/trim.py`, sanning; `TrimState` i `own.sys.trim`): båten är trimmad för
  startdjupet (`TrimState.start`). Vikten ändras av djupet (skrovet trycks ihop, `COMPRESS_T_PER_100M` 1 t),
  språngskiktet (under det bär kallare vatten `LAYER_LIFT_T` 3 t, över `LAYER_BAND_M`), smältvatten under isen
  (`MELT_T` 1 t ovanför 25 m), torpeder och skenmål (`TORPEDO_T` 2 t, ersättningstanken tar `REPLACE_SHARE`
  70 %, resten saknas förut) och läckvatten. Djuprodren bär `plane_capacity` = 0,8·v² ton (högst 10, gånger
  rodrens hälsa); det de inte bär (`free_t`) driver båten 0,03 m/s per ton när den håller djupet, och tar bort
  djupstyrningen helt vid `CONTROL_LOST_T` 2 t. Så länge styrningen orkar hålls djupet exakt (annars tror
  navigatören att vi byter djup). Barlasten bär och trimmen spelar ingen roll (`ballast_carries`): på väg upp
  till ytan (huvudbarlasten blåses, från 40 m) och vid en ny djuporder i högst 2 kn tills djupet är nått
  (lodrätt, t.ex. genom en öppning i isen). Utjämningstanken −25 … +15 t (läckgränsen `TRIM_RESERVE_T` är
  dess 25 t) pumpas 1 t/min, för–akter 0,5 t/min (±8 t); pumparna hörs (`PUMP_LEVEL` 121 dB, ~+1,7 dB på
  smygmotorn, inget bredvid turbinen). Lutningen 0,6° per ton framåtlast. Står tanken vid gränsen när båten är
  ur trim pumpar trimmaren inget utan säger det en gång (`trim.limit`, "farten och rodren får bära det"; i fara
  förslaget om fart), också när en trimning tar slut mot gränsen (inte `trim.done`). För–akter flyttar han då
  tyst (inte på smygmotorn); han säger det igen först när tanken går att pumpa eller båten varit trimmad.
- **Lutningen (stampvinkeln)** (2026-11-24; sanning i `sim/ownship.py`, `OwnShip.pitch`, `_pitch_step`): båten lutar
  när rodren byter djup. Vinkeln är den mellan farten framåt och den del av djupändringen rodren gör (`BALLAST_MPS`
  0,25 m/s gör barlasten utan lutning), högst 30°, och ändras högst 3°/s; under 2 kn, i ytläge och på botten ingen;
  vid nödblåsning fören 20° upp (`BLOW_PITCH_DEG`). Trimmens lutning (0,6° per ton framåtlast) läggs ovanpå.
  Ett vanligt djupbyte i 12 kn lutar ~13°. Navigatören väljer brant vinkel (`own.sys.steep`,
  `NavigationStation._steep`) när fienden har oss eller en torped är i vattnet: djupbytet går 1,4× fortare
  (`STEEP_RATE_F`, högst 2,8 m/s), ~19° i 12 kn, och kvittensen säger "Brant vinkel"; bara ned (undan): uppåt mot
  periskopdjupet med fienden nära slamrade det (konvoj-mot frö 0: salvan kom aldrig iväg). Över 15° (`CLATTER_DEG`)
  far lösa föremål i durken: maskin säger det och varför (`hull.clatter`: den branta vinkeln, eller trimmens lutning
  från 2°), det hörs i vattnet (`Transient("clatter")`,
  135 dB, `CLATTER_LEVEL`; jagare pejlar det som knaket, men i praktiken nästan aldrig: jagaren som har oss anfaller
  i full fart och är döv av sitt eget brus, handprovet 2026-12-20: 1 av 233 slammer med en lyssnande jagare hördes,
  median −20 dB på 1,4 nm, skrovknaket 0 av 1134) och blyertsen och sonarvyn får märket ≡; igen först när
  båten varit nästan rak (< 5°). Torpedrummet skjuter inte med mer än 7° lutning (`MAX_LAUNCH_PITCH`): en skottorder
  (eld, salva, eld mot) medan båten lutar väntar (`torp.wait_level`, "Vi skjuter när den är rak") och verkställs när
  lutningen är inom gränsen, högst 2 min (`LEVEL_WAIT_S`, sedan `torp.refused`); en ny skottorder ersätter den. Lutningen syns på centralens lutningsmätare och libell, panelen TRIM (varning från
  15°) och i statusraden (`StatusSnapshot.pitch` är `OwnShip.pitch`). Tester: `tests/test_pitch.py`.
- **Back i maskin** (2026-11-19; sanning i `sim/ship.py` och `sim/ownship.py`, order hos navigatören):
  `back N`, `back`/`sakta back` (2 kn), `halv back` (halva backfarten), `full back`; `fart N` går framåt
  igen och `stopp` stoppar. `ShipState.speed` är alltid farten genom vattnet (≥ 0) och `astern` riktningen,
  så allt som läser farten som belopp (buller, rodrens last, skador) fungerar som förut; `track` är
  riktningen båten rör sig i (kursen + 180° akterut) och används av rörelsen, besticket, egna fartvektorn och
  navigatörens blick framåt (`chart_ahead`). Maskinen slår om via stopp: mot farten bromsar den
  `BRAKE_KN_PER_S` 0,15 kn/s (stopp 0,05), sedan accelererar den åt andra hållet (`reversing`, `prop_astern`).
  Backfart `max_astern_speed`: 8 kn på turbinen, 3 på smygmotorn, gånger framdrivningens hälsa. Akterut girar
  båten med en tredjedel (`ASTERN_TURN`) och djuprodren bär 30 % (`ASTERN_PLANES`), så djupet hålls mest med
  trimmen. Omkastning från ≥ 2 kn är en transient (`Transient("astern")`, `acoustics.astern_level` 120 +
  2,5·fart dB: 12 kn ≈ en torpedutskjutning) som jagare pejlar till ett datum (σ 0,3 nm) som en ping,
  amerikanska ubåten och hamnens hydrofoner hör som annat eget ljud. Propellern kaviterar akterut vid halva
  farten (`cavitation_speed(djup, astern)`), och maskin föreslår då `back N`. Navigatören säger "Omkastningen
  hörs långt" från ≥ 8 kn och publicerar `OwnSoundMade("astern")` (plottets blyertsmärke ◂, sonarvyns märke).
  Går vi akterut in i is eller botten tar propellern och akterrodren skadan (`hull_stop` = (t, akterut, vad)).
  Efter ett tvärstopp mot en isvägg, eller när vi står fast mot land, föreslår navigatören att gå loss åt
  andra hållet (`back 2` om fören tog i, `fart 2` om aktern) och efter 90 s back en kurs bort med fart 5
  (`nav.suggest.unstuck`, kursen med djupast vatten på kortet). Efter en grundstötning föreslås ingen back:
  båten lyfts från botten och kommer loss själv (med back gick ett frö i jagad förlorat);
  backar vi mot grunt vatten föreslår han stopp i stället för en gir (`nav.suggest.land_astern`). Fingeravtrycket
  är oförändrat så länge ingen backar. Tester: `tests/test_astern.py`.
- **Trimmaren** (`stations/trim.py`, `TrimStation`, `Role.TRIM`, Zajtsev, mitjman, vid trimposten i centralen,
  трюмный): bedömningen `est` ± σ ur det han vet (pumpat och skjutet exakt, läckan ±10 %, kompressionen,
  0,02 t²/m för okänt djupberoende, 0,0005 t²/s åldring) och rodret och driften var 10:e s (Kalman,
  σ = (0,2 + 0,03·rodrens last)·(1,6 − skicklighet)); kvalitet ur σ (0,4/0,8/1,6 t). Trimmar bort ≥ 1 t
  (0,3 t när vi ligger still) själv på turbinen; på smygmotorn ber han först (`trim.suggest`, `trimma`), men
  inte medan ett annat förslag väntar eller ligger i kön (det skulle ta dess plats); i fara (obalans > rodren
  + 2 t) pumpar han alltid och säger varför, och föreslår den lägsta fart där rodren bär vikten medan pumparna
  arbetar (`_speed_advice`, `trim.suggest.speed`, larmförslag, högst var 5:e min, `CARRY_EVERY_S`; inte när vi
  ligger still eller backar; 2026-11-25 efter jagad frö 63: vatteninträngning i 1 kn och båten sjönk gång på gång). Order: `trimma`, `trim stopp` (inga pumpar utom i fara),
  `trim` (rapport med kvalitet), `ligg still` (fart 0, kräver σ ≤ 0,6 och ≤ 1 t, annars ber han att få trimma;
  slutar vid order om fart). Starpom får besluta om alla fyra. Panelen TRIM (vikt ± σ, lutning,
  utjämningstank, pumpar), `TrimTanks` till genomskärningen (tankarna i I, III och IX med vattennivå) och
  `pitch`/`plane_load` till statusraden: centralens djuproder står ute med lasten (`PLANE_HOLD_DEG` 15° vid
  full last, tung ⇒ uppåt) och libellen visar lutningen (`PITCH_SPAN_DEG` 5°). Ett lutande skrov i
  genomskärningen provades men blev svårläst med rak text.
  Sjön suger (`_heave_advice`, V3 2026-11-19): trimmaren ser djupmätaren slå i takt med sjön
  (`OwnShip.heave_amp_m`, egna instrument) och räknar om utslaget till det beordrade djupet på väg upp
  (`heave_depth_f`). Blir marginalen mellan kölen och 13 m (`BROACH_DEPTH_M`, tornet i ytan) under 1 m föreslår
  han minsta fart upp till 7 kn som räcker utan att propellern kaviterar (`heave_speed_f`; 6 kn på 17 m), annars `djup 25`, på för
  grunt vatten högsta farten utan kavitation, som då bara hjälper rodren något (`partly`; `trim.heave`, larmförslag, god,
  spärr 10 min; inte på väg upp till beordrat ytläge). Panelen TRIM visar "Sjön suger: djupet slår N m" från
  0,5 m, varning när tornet är nära ytan. Bryter tornet ändå ytan larmar centralen (`broach`, via maskins larmkö;
  inte på väg upp till ytläge, men tornet syns).
- **Skadekontrollen** (2026-11-25; sanning i `sim/damage.py`, stationen `stations/damage_control.py`,
  `DamageControlStation`, maskins folk, `Role.ENGINEER`; `tests/test_damage.py`):
  - *Var skadan sitter:* `apply_explosion(..., src=(x, y))` projicerar detonationen på kölen (`frac_of`, 0 fören, 1
    aktern, skrovet 107 m) ⇒ avdelningen (`compartment_at`) och de närmaste komponenterna (`nearest_components`;
    tuber och sonar i I, periskop och radio i III, framdrivning i VI, rodren i IX). Svår skada (< 25 m): två
    komponenter −0,7, den närmaste kan inte lagas bättre än 0,75 till sjöss (`SEVERE_CAP`), spricka eller svetsfog.
    Lätt (< 60 m): en komponent −0,4, hälften läcker (rörgenomföring eller packbox). Grundstötning och is: läcka i I
    (fören) eller IX (backat). Varje tryckvåg och skada ger belastning (`stress`, se nedan).
  - *Läckor* (`Leak`, `LEAK_KINDS`): inflödet `k · √(1 + djup/10)` ton/min (packbox 0,08, rör 0,18, svetsfog 0,30,
    spricka 0,50 vid ytan; på 150 m fyra gånger så mycket). Avdelningens folk tätar (120/200/360/600 s, gånger
    1 + djup/400); inflödet faller med arbetet; sprickan blir kvar på 30 % (`dc.leak_held`). Läckan tätar sig aldrig
    själv. `OwnSystems.flooding`/`leak_rate` är summorna; sätts de direkt (äldre tester) läggs skillnaden i V.
  - *Avdelningarna:* vattnet ligger där läckan är, högst `CAP_T` (25–40 t). Vid en läcka stängs skotten; halvfull
    (`EVAC_FRAC`) lämnas avdelningen (`dc.evacuated`): ingen tätar och inget lagas där, komponenterna står under vatten
    (hälsa ≤ 0,25, lagas till högst 0,6); under 20 % går folket in igen. Inga läckor och < 1 t: skotten öppnas
    (`dc.bulkheads_open`). Vattnet ger framåtlast `vatten · (1 − 2·läge) · 0,5` (`fore_load`, trimmen och lutningen).
    Över 3 t i II: saltvatten i batteriet, kortslutning och brand i andra avdelningen (`fire_room` 2; turbinen går,
    30 % av laddningen förlorad). Förlorad vid 120 t (`FLOOD_LOSS_T`) som förut.
  - *Länspumparna* (`bilge_capacity`): 1 t/min vid ytan, linjärt mot 0 vid 500 m men minst 25 %; hörs (124 dB,
    `BILGE_LEVEL`); på batteriet drar de 5 %/h. Standard: på; tystnad i båten stänger av dem tills 8 t (maskin säger
    det, `dc.bilge.hushed`, och ber att få länsa när vattnet stiger från 3 t); `länsa` kör dem tills båten är torr,
    `läns stopp` stänger av dem tills 15 t. När faran startat dem går de tills vattnet är nere under 6 t i tystnad
    (`BILGE_HUSH_RESUME_T`) och 13 t efter `läns stopp` (`BILGE_HOLD_RESUME_T`), och `dc.bilge.danger` sägs en gång per
    tillfälle (handprovet 2026-12-20: utan hysteres slogs pumparna av och på kring 8 t och larmet kom var 2–4:e s,
    206 gånger på 10 min i jagad med en kapten som sa nej till länsningen).
  - *Reparationen:* en komponent i taget (`REPAIR_S` 1200 s från noll), i maskins ordning (rodren, framdrivning,
    sonar, tuber, periskop, radio; jagade framdrivningen först; rodren först när de fastnat eller båten är tung och
    de inte bär) eller kaptenens (`reparera X`; maskin föreslår `reparera roder` om vi sjunker). Hörbar: ett slag var
    40:e s (130 dB, `Transient("repair")`, jagaren pejlar det, blyerts och vattenfall "h"); i tystnad tyst i halva
    takten. `dc.repair.start` säger vad, hur länge och vad som kommer sedan. "Hel" böjs efter komponenten
    (`damage_control._agree`): sonaren är hel, periskopet är helt, rodren är hela.
  - *Provdjupet* sjunker med skrovet: `TEST_DEPTH · min(1, 0,5 + 0,5·skrov)` (`OwnShip.test_depth`; 250 m vid 67 %).
    Maskin säger det (`dc.test_depth`, när det sjunkit 10 m, högst var 90:e s om inte 30 m, och först 15 s efter
    seriens senaste skada, `TEST_DEPTH_QUIET_S`: en gång med det sista provdjupet); navigatören och alla
    gå-ned-förslag håller sig 20 m ovanför (`Station.hull_depth`, `dive_depth`, maskins sprint). Skrovet nöts bara
    under det konstruerade provdjupet (300 m, `TEST_DEPTH`), inte det sänkta: det gav en ond cirkel (jagad frö 63, en
    träff sänkte provdjupet under oss, skrovet nöttes, provdjupet sjönk och skrovet brast).
  - *Skadorna ur ett anfall med sjunkbomber* (`EngineeringStation`, 2026-12-21, serien 2026-12-28): den första sägs genast
    (`damage`, haverilarmet), de som kommer efter den samlas och sägs på en rad (`damage.more`, "Fler skador!": den
    svåraste graden, avdelningarna, komponenterna, läckan), första gången 10 s efter haverilarmet (`DAMAGE_MERGE_S`) och
    sedan högst var 30:e s (`DAMAGE_MORE_S`; en svår skada eller en läcka 10 s efter raden före, också när graden är lätt): ingen skada väntar längre än så, utom när båten sänks innan raden hunnit sägas, och utom den fjärde raden i minuten: efter tre rader väntar nästa tills den tredje sista är 65 s gammal (`DAMAGE_MORE_N`, `DAMAGE_MORE_PER_S`, 2026-12-29), också med en läcka, och bär då allt som kommit (värst 47 s från skadan till raden). Fönstret där en skada blir osagd för att båten sänks är därmed också längre för den fjärde raden: upp till 47 s mot cirka 13 s förut (`docs/TODO.md`). Serien varar tills 60 s gått utan en ny
    skada (`DAMAGE_SERIES_S`, räknat från den senaste skadan, inte den första): först då är nästa skada ett nytt
    haverilarm. Handprovet 2026-12-20 (jagad): 2–7 skadelarm ur samma mönster, 12 larm på en minut i jagad frö 3;
    provköraren 2026-12-28 (Clyde krig frö 1): fyra haverilarm på 60 s medan fönstret satt fast i den första skadan.
    Slutrapportens rad Skador räknar skadorna, också de på raden (`Logbook`, `data["count"]`).
  - *Fastnat djuproder* (`maybe_jam`, `jam_step`): en skada som tar rodren under 0,35 medan de står ute låser dem
    (dykläge om vi var på väg ned); båten går 0,05 m/s per knop ned (upp), back vänder det, i 90 s tills de kopplats
    om till handstyrning (`dc.planes_manual`). Maskin föreslår `back 5` (dykläge) eller `stopp` (larmförslag; stigläge,
    eller dykläge när vi redan går back och rodren drar oss uppåt). Medan de sitter fast skriver trimmen inte över kaptenens beordrade djup (`OwnShip._trim_step`): båten går
    tillbaka dit när de är loss (LA1), om den inte då är tyngre än rodren orkar hålla: då följer det beordrade djupet med ned som förut.
  - *Läckan mot djupet:* läcker det kvar (kilad spricka, utrymd avdelning) mer än pumparna tar föreslår maskin det djup
    där de tar det (inte grundare än 40 m, inte medan fienden har oss; `dc.suggest.leak_up`).
  - *Skadad framdrivning* (< 0,7) hörs, +3 dB (`PROP_RATTLE_DB`).
  - *Fel av belastning* (`wear_step`, aldrig ur det blå, maskin varnar först): snabbstopp och ångläcka är 1 + 4·stress
    resp. 1 + 3·stress gånger vanligare (en tryckvåg < 60 m ger 1, < 150 m 0,5; halveras på en timme). Full fart
    (≥ 24 kn på turbinen) i 20 min: lagren varma (`wear.bearings_warm`, förslag `fart 20`), 30 min: lagret skär
    (framdrivningen −0,35, högst 0,8 till sjöss). Kavitation 15 min sammanlagt: varning; 30 min: propellern gröpt
    (framdrivningen 0,1 sämre till sjöss, +1 dB, högst +3). Djupare än 95 % av provdjupet i 10 min: packboxarna
    gråter (förslag grundare), 20 min: akteraxelns packbox släpper (läcka i IX).
  - *Kollision med fartyg* (`sim/collision.py`, `ship_contact` i `World.tick` efter bottenkontrollen;
    `tests/test_collision.py`): på höjden når ett ytfartyg från ytan till sitt djupgående (`DRAFT_M`: jagare 5,5 m,
    handel 8, transport 9, tanker 11), en ubåt från tornets topp (kölen − 13 m) till kölen; vårt skrov går från
    kölen − 8 m till kölen (i ytläge kölen 7 m) och tornet står förut, 22–34 % av längden. I sidled: avståndet mellan
    skrovens axlar (`weapons.HULL_M`) mot de halva bredderna. På periskopdjup når bara tornet upp: en köl som går över
    mittskeppet missar det. Tornet uppifrån: periskopet och radion −0,3 − 0,05/kn, liten läcka i III, båten trycks
    ned 2 m. Skrovet: −0,02 per knop relativ fart, 1–2 komponenter vid kontaktpunkten, läcka efter farten (rör från
    3 kn, svetsfog från 6, spricka från 12, `REL_*`), snabbstopp från 8 kn; "Vi är rammade!" från 12 kn. Smällen hörs
    (165 dB, `Transient("collision")`, X i blyertsen och vattenfallet), fartyget får ett exakt datum och backar ur
    90 s. Samma fartyg igen först när skroven är långt isär. Förlust av skrovet inom 10 s: "rammad".
  - *Ramning* (`DestroyerAI._ram`): med skarpa insatsregler och en färsk (≤ 20 s), skarp (σ ≤ 0,2 nm) fix på oss grundare
    än 12 m (ytläge eller tornet över ytan; med 25 m rammade eskorten i konvoj-mot oss på periskopdjup) inom 2,5 nm går jagaren rakt på i full fart med förhåll (datumets fart) i stället för att fälla. Fredstid
    (signal) rammar ingen.
  - *Stående bäring* (`SonarRoom._collision_watch`): medan kölen är grundare än 30 m ropar sonar när en kontakts
    signal (≥ 28 dB) stigit 3 dB på en minut med bäringen inom 6° ("han kommer rakt över oss") och föreslår
    `djup 40` (larmförslag, en gång per kontakt och 5 min); ett fartyg som passerar vid sidan drar i bäring och ger
    ingen varning. Ubåtar i undervattensläge räknas inte (de hörs inte så).
- **Rådens ordning** (`sim/advice.py`, kaptenens beslut 2026-12-23, `tests/test_advice.py`):
  - *Fem nivåer* (`Level`), angivna vid varje förslag (`suggest(..., level=…)`, `Proposal.level`; ett test kräver det): 1 `SAVE`
    rädda båten, 2 `ESCAPE` undkomma, 3 `MISSION` uppdraget och sambandet, 4 `LEARN` veta mer, 5 `ROUTINE`. Utanför ordningen:
    `ORDER` (följdrådet på kaptenens egen order: `anfall`, omladdningen efter hans skott) och `LESSON` (övningen, rundturen).
    Några beror på läget: kavitationen och skiktet är 2 med ett hot i plottet, annars 4; vägen ut är 2 när vi är jagade.
    *Skiktet som flyttat sig* (`sonar.suggest.layer_moved`, `stations/layer.py`, i världen): ligger vi nu ovanför det föreslår sonar ett djup under
    det (nivå som skiktet; med ett hot 60 m under, annars 20), ligger vi under det ett djup 15 m över, nivå 4 och bara utan hot i plottet: med ett
    hot är vi gömda där vi ligger, och sonar är tyst. Under jakt, när uppdraget vill ha oss uppe eller när det inte finns något djup att föreslå säger
    han bara var skiktet är (`sonar.layer.moved`). Rådet väntar som de andra (`later`), och en ny djuporder tar bort det.
    I världen kommer *ett råd om skiktet i taget* (`_layer_known`): det här, `sonar.suggest.layer` och det lediga förslaget delar en halvtimmes spärr, och
    den som ligger kvar på samma djup får det igen först efter fyra timmar i fred, eller i krig utan hot (`QUIET_S`). Jagade, eller när
    någon pingar nära, kommer det ändå. Djupet 60 m under skiktet är detsamma i alla råd (`_hiding_depth`).
  - *(a) Lägre väntar på högre:* stationerna säger vad som pågår (`Station.concerns`, `Concern`: jakt, flyg, stark radar, torped,
    torpedluckor) och vad det spärrar (`blocks`: jakten allt som rör djup, fart, kurs, motor och master; radarn och flyget bara vägen upp till masterna).
    Råd på nivå 3–5 väntar då, och ett som redan står dras tillbaka (`Game._drop_vetoed`). Bottenfixen rör inget och går fram.
  - *(b) Ett samlat råd under jakt* (`stations/evasion.py`, `off.suggest.shake`): sonar säger bara vad det hörde (`evade_call`),
    maskin räknar farten (`EngineeringStation.sprint`), och vakthavande ger ett råd: maskins djup när vi kan springa, annars sonars.
    Torpedrummets skenmål är med i samma order när det är dags (`TorpedoRoom.decoy_due`, var 20:e min); för sig kommer det bara när
    inget jaktråd står obesvarat. Nytt djup under samma jakt när laddningar faller (`cause="charges"`) och vi är framme på det
    beordrade djupet (`CHARGES_AT_DEPTH_M`), högst varannan minut (`CHARGES_AGAIN_S`); på väg dit är de inte inställda på det.
    Snabbstoppar reaktorn medan rådet står kommer det igen utan turbin. Faller laddningar, eller får de ekot, medan en torped kan
    gå tyst akterut (ohörd i 60 s, `TORPEDO_SILENT_S`) ges ett djup, aldrig en fart. Gavs rådet innan de hade oss (helikoptern
    doppade, en boj pingade) gällde det bara djupet: börjar jakten sedan kommer turbinen genast (`shake_run`, `_shake_ran`).
    Faller laddningar nära i ≤ 6 kn (`SLOW_KN`; språnget räknas först över 6), eller ligger vi kvar i fart 0 efter maskins stopp, kommer rådet om fart genast, också där det är för
    grunt att gå djupare (`_bombed_slow`, `EngineeringStation.slip_away`; i ett bevakat pass aldrig över `PASS_RUN_KN`). Har kaptenen i ett pass saktat sedan
    vi gick fort nog att höras (`PassageStation.was_loud`) gäller rådet bara djupet, tills laddningarna faller nära (`_slowed_down`). Saktade han medan
    rådet låg i kön eller stod obesvarat släpps det (`_slow_holds`, i `OfficerStation.vetoes`) och kommer igen med bara djupet. Är vi redan djupt nog blir rådet en kurs
    bort från den starkaste pingaren (`_away_course`, `SonarRoom.pinger_bearing`), om kortet är djupt nog åt det hållet. Samma order igen utan nya laddningar väntar i 10 min (`_shake_order`).
    **Farten efter skador:** skadorna och snabbstoppet sänker den beordrade farten till den högsta båten orkar, och den höjs aldrig av sig själv. Orkar
    framdrivningen igen, och vi går under 4 knop (`STUCK_KN`) utan jakt sedan 10 min, föreslår maskin den gamla farten på turbinen, eller det elmotorn ger när ett hot
    är i plottet (`EngineeringStation._note_cut`, `_speed_back`). En fart, ett stopp eller smygmotorn på kaptenens order gäller, liksom `ligg still`,
    `väntläget` och vägen till en råk: då är den låga farten hans.
    **Skjut först, vik undan sedan** (`stations/attack_hold.py`, AN1, bara i världens hav, `tests/test_attack_hold.py`): har kaptenen order att anfalla (eller
    är det krig och har han själv valt målet med `anfall S-x`), torpeder i tuberna och skottet nära, väntar undanmanövern när eskorten pingar. Skottet är nära när plottet har ett stort
    fartyg (aldrig ett "ytfartyg" eller en okänd kontakt: det kan vara eskorten; minst osäker lösning) inom 6 nm som är, eller inom 30 min kan vara, 3,5 nm bort. Utan lösning räcker stabens konvoj inom 8 nm (säkrare än 5 nm) om vi hör fartyg åt
    det hållet, eller inom 4 nm när eskorten har oss. Vakthavande säger då varför vi ligger kvar (`off.attack.hold`), föreslår det som fattas för skottet
    (`off.suggest.attack_hold`: djup 90 när vi ligger djupare än tuberna klarar, tyst fart, kursen mot mötet på plottets lösning, aldrig på stabens läge) och högst tre
    egna pingar per jakt när de redan har oss på sin sonar (`off.suggest.attack_ping`). Skottet är kaptenens och föreslås aldrig. En minut efter det kommer
    undanmanövern (`fired`, "Torpederna är ute"), också om ingen hunnit få kontakt.
    *Båten går före* (`_attack_threatened`, `_may_hold`): skarpa laddningar (nära eller inte), en torped, öppnade luckor eller eld mot oss de senaste fem minuterna (`DANGER_S`),
    en läcka, eller en eskort inom 0,8 nm ger undanmanövern som förut. Eskorten räknas på plottets lösning om den inte går ifrån oss, på vårt eget eko och på pingens styrka
    (165 dB, `ping_within`): plottet börjar ofta om lösningen just när jagaren girar in. Så gör också en jakt som pågått i 15 min utan skott, ett nej till rådet (resten av den
    jakten), och starpom med befälet (han får inte skjuta). Har kaptenen redan gått ned under 120 m hålls inget: ingen ber honom upp igen medan de har oss. Inom två minuter från rådet
    undan (`SHAKEN_S`) vänder ingen på det, och det som ligger i kön om att hålla släpps när rådet undan ges eller torpeden går (`_drop_hold`). Medan anfallet hålls får ingen
    annan föreslå ett djup vi inte kan skjuta från (`_below_the_shot`, i `vetoes`; aldrig när något hotar båten: sonars råd undan en torped ges bara en gång), och är vi på väg upp mot masterna säger vakthavande skjutdjupet.
  - *(c) Stå fast:* `Game.followed` minns det följda rådet per axel (`Followed`, också starpoms beslut). Ett råd på samma eller lägre
    nivå som ändrar det mer än 30 m, 3 kn eller 45° väntar i 10 min (`HOLD_S`), om inget viktigt hänt sedan dess (en ny fara, skada,
    laddningar; för uppdraget stabens nya order) och ingen frist stänger (`deadline`, sambandstiden, målet tvärs i skjutläget). För ett
    råd som inte var svaret på jakten ("djup 60" för radarn) är varje nytt jakttecken en nyhet (`Concern.last`, `answers`,
    `EVASIONS`), för svaret bara en ny jakt. Det periskopet och bryggan ser (`Station.note`: flyg, ett fartyg nära) vänder ett
    grundråd som tagit oss upp. Botten räknas som fart 0, så den bryter inte turbinen ur jaktens råd. Farten ur jaktens råd står
    inte fast när vi gått upp till ett djup där den kaviterar; väntar rådet om farten säger maskin ändå att vi kaviterar
    (`eng.cavitating`). Ligger vi på det beordrade djupet säger maskin till hur lite farten än är över gränsen (9 knop på 70 m, gränsen 8,8;
    `_cavitates_steadily`), på väg någonstans först 0,2 knop över. Kaptenens egen order på axeln
    släpper spärren, och `förslag` går förbi den. Nästa steg i samma plan (lyssna akterut och tillbaka, vaken,
    plottets ben och sonars gir om samma kontakt, `hearing`) hindras inte (`follows`, `ANY`).
    Styrorderna har sin plats på kursaxeln (`settings`: "kurs mot linjejagaren 7", väntläget, `anfall S-1`, `vak`): två olika mål, eller ett
    mål och en siffra, är ett byte. Plottets och sonars ben vänder alltså inte vägen mot uppgiften inom 10 min, och vägen säger vilket ben
    den avbryter. Navigatören ber inte om vägen igen medan ett ben, lyssnandet eller fixen i råken gäller (`_task_watch`).
    *Vägen hör till sin order* (`NavigationStation._task_over`, 2026-12-28): kursen mot en plats staben gav med en uppgift föreslås inte när ordern
    den kom med bytts utan en ny plats. Byts ordern så (uppgiften löst, bruten eller ersatt) släpps kursrådet som väntade (`_task_course_again`), och ett
    som redan gjorts men inte sagts, eller står obesvarat, får navigatörens veto (`_task_course_vetoed`). Platsen står kvar på kortet, och kaptenen
    kan själv styra dit: vetot tar inte frågan "Menade ni kurs mot …?" om hans egen felskrivna order (bara kursen ensam, i 300 s efter en order ingen förstod: `_unknown_t`, `GUESS_ASKED_S`).
    Vetot tar varje råd vars order börjar med kursen mot platsen, så den som föreslår något mer än vägen frågar `_task_over` själv: rådet att röra sig
    igen under isen (`_still_watch`, `nav.suggest.still`) ger bara farten när uppgiften är löst (2026-12-29; förut fick det vetot i varje tick och båten låg still).
    Regeln minns bara den senaste platsen (`_task_order`): ersätts uppgiften genast av en ny med en annan plats kan rådet mot den gamla ännu sägas, och
    varje ny order utan plats räknas som att uppgiften är över, också om staben bara sa om samma uppgift (`docs/TODO.md`).
  - *Ett nej* minns besättningen (`Game.declined`): samma råd med samma order på nivå 3–5 kommer inte igen på 30 min (`DECLINED_S`), om inget
    nytt hänt. Inte det som räddar båten eller undkommer, en frist, nästa steg i en plan eller `förslag`.
  - *(e) Minnet* (`masts`, `Game.mast_risks`): stationerna säger när fienden senast kunde se masterna (`Station.mast_risks`, `MastRisk`: jakten,
    stark radar, flyget, en nära ping, ett örlogsfartyg inom 6 nm). Vägen upp från djupet väntar sedan dess: 1 h efter radar, flyg eller jakt,
    2 h och 3 h när de drivit ned oss igen inom tre timmar (`Game.drives`), 30 min efter en nära ping (uppdragets råd 15). Har båten flyttat
    sig 5 nm räcker 30 min. Det nödvändiga (`needed=True`: rapporten ordern kräver, fyrarna, fotot, fixen som inte får vänta) väntar 10 min,
    30 när vi drivits ned. Rapporten om ett fartyg (`about`, `radio.suggest.task_report`) väntar 3 min efter jakt, radar och flyg och inte alls på
    pingar (`SIGN_REPORT_S`): målet är ofta självt ett örlogsfartyg som pingar, och lösningen åldras. Har vi drivits ned härifrån de
    senaste tre timmarna (`Game.driven_lately`) väntar spaningens titt och rapport som det nödvändiga. En sambandstid som stänger (`deadline`) väntar inte. Rådet säger risken själv (`data["mast_risk"]`).
  - *(g) Två minuter isär* (`advice.apart`, `APART_S`, `Game.lately`, bara i världen): ett råd på nivå 3–5 som vänder ett råd givet för mindre än två minuter
    sedan väntar, också när det rådet är obesvarat eller hör till ett annat steg i planen. En fara (nivå 1–2), en frist, `förslag` och `follows=ANY` väntar inte, men
    det gör nästa steg i en plan (`follows` med rådets typ), utom när det är samma slags råd (nästa ben). `FLEETING` ("stanna här" under en öppning i isen) väntar inte,
    och medan en verklig fara pågår (`Game.danger_now`) väntar vägen bort från havets kant (`EDGE`) inte på råden på nivå 3–5, bara på grundet och undanmanövern.
    *Kanten:* sonars lyssningsgir, vägen tillbaka efter den, giren om en tappad kontakt (som aldrig ges för en kontakt sonar sagt har oss, `baffles._astern_lost_watch`, se `scenarier.md` Tappad akterut) och plottets ben går aldrig ut ur havet (`NavigationStation.leg_ok`, `inside`: 1,5 nm kvar
    till linjen där navigatören ber oss vända, bara i världen). Är vi redan utanför går bara en kurs högst 45° från vägen in (`WAY_IN_DEG`), och navigatören ber oss inte
    vända när vi redan går ditåt (`_out_of_area`). Går ingen sida blir det inget råd.
    Under isen på flytkabelns djup, bland kölarna, söker navigatören vidare i 3 knop och föreslår vägen ned när radion är klar (`_search_deeper`).
    Plottets ben: samma kurs kommer inte tillbaka för nästa kontakt sedan kaptenen låtit bli den (`_leg_worn`, 30 min), och högst tre gånger i timmen.
    Pingar någon inom tre sjömil medan vi ligger över skiktet föreslår sonar det igen (`_near_pinger_watch`); flytkabeln får vänta, ett ärende vid masterna inte.
  - *(f) Uppdragets pågående steg* (`Step`, `stations/steps.py`, 2026-12-24): vakthavande säger vilket steg i ordern som pågår och vad det
    behöver: masterna (`up`: fraktfartyget inom 5 nm, eller 7 när vi redan är uppe (`FREIGHT_STAY_NM`, LA1: plottets läge hoppar när det byter beteckning), fotot, fyrarna, rapporten som går att sända), kursen dit (`way`, högst 60° ifrån,
    `WAY_OFF_DEG`) och farten (`speed`, 5 kn), läget navigatören håller (`stay`: väntläget, råken) eller posten (`afloat`: inte till botten).
    Råden på nivå 4–5 tar det inte ifrån oss så länge steget pågår, också nästa steg i en plan; (c) räckte bara tio minuter. Råd som
    hjälper steget får fram (`serves`: plottets ben och sonars gir om fartyget det gäller, lyssnandet akterut; hela beteckningen, S-2 är inte S-21).
    *Platsen hålls tills uppgiften där är gjord* (`task_waits`): vägen gäller vart vi än är på väg just nu, tills vi är framme (1 nm vid ankarplatsen och
    fyrarna, 2,5 vid posten), en styrorder till ett vrak räknas som en annan väg, och navigatören ger inga sökben. Ett mål som går (`spaning`, `anfall`)
    hålls mot mötet så länge stabens läge är säkrare än 6 nm (`PLACE_SIGMA_NM`). Går vi ändå ifrån platsen föreslår navigatören vägen tillbaka
    (`_task_watch`: 2 nm från ankarplatsen, 1,5 från fyrarna, 2,5 från posten; bara en fara hindrar det, inte ett fartyg långt bort), och mot ett mål som
    går bara när starpom har befälet. Fartygen till ankars som ska fotograferas får inga ben (`photo_waits`). Har kaptenen själv styrt bort sedan ordern
    kom (`NavigationStation.captains_course`) finns ingen väg att skydda. Medan radion sänder pågår steget "rapporten": skiktet avbryter inte sändningen.
    Har sonar lyssnat akterut och den gamla kursen går bort från platsen föreslår den bara den gamla farten. Nivå 1–2 går före som förut, och är vi jagade finns inget steg.
    *Försiktighet* (`Station.precaution`): skiktet, botten, vraket, smygmotorn och kavitationen är nivå 2 när plottet har ett hot, men pågår ett steg
    och ingen verklig fara (`Game.danger_now`: jakt, flyg, stark radar, skador, eller ett örlogsfartyg inom 5 nm) är de nivå 4 och väntar.
    Botten och vraket (`_hide_level`) kräver under ett steg en fara som gäller oss: mot ett fartyg som bara är nära räcker djupet. Navigatörens väg runt
    ett grund (`nav.suggest.way`) är nivå 3, så att steget inte stoppar den.
    Örlogsfartyget (`warship_close`) är varje jagare, patrullbåt och ubåt, inte de till ankars: plottets lösning, annars periskopets, radarns eller ekots
    avstånd de senaste 20 minuterna, och är avståndet okänt räknas det som nära. Tappar sonar det räknas det kvar i 20 minuter (`SEEN_S`) på det
    närmaste av där det var och där det skulle vara nu; har ingen hört eller sett det på så länge räknas det inte alls. Börjar plottet om gäller platsen
    ur den förra lösningen en stund (`_keep_near`). En *mycket stark radar* (`radar_near`) är också ett örlogsfartyg nära: 30 minuter, 60 när det hänt
    igen inom tre timmar, eller tills radarvarnaren hör den svagare eller vi gått en bit; navigatörens väg tillbaka på djupet väntar bara 20 (`deep`).
    Medan ett är nära behöver steget inte masterna, så rådet ned får komma. I fotouppdraget gäller gränsen 3 nm också titten efter stora fartyg.
    *Skiktet för det som inte är ett hot väntar ändå* (`SonarRoom._layer_waits`, 2026-12-28): sonars råd om skiktet för en kontakt utan hot (ett
    handelsfartyg, ett fartyg under sovjetisk flagg) eller en avlägsen sökare ges inte medan uppdraget behöver masterna och vi är uppe
    (`Game.mission_step`, steget som det är utan örlogsfartyget), också när ett örlogsfartyg inom 5 nm har tagit masterna ur steget: det fartyget
    är vakthavandes sak ("S-5 är nära. Föreslår djup 60", nivå 2). Rådet väntar som de andra (`later`). Jakten, en nära pingare och en kontakt
    som är ett hot går före som förut.
    Uppe för bilderna är vi inte med ett inom 3 nm (`PHOTO_SAFE_NM`,
    spaningens gräns), längre från ankarplatsen än 3,5 nm inte inom 5: rådet upp väntar, och är vi uppe (också på 25 m) föreslår vakthavande vägen ned.
    *Väntar vägen upp* vid ankarplatsen eller fraktfartyget säger vakthavande varför, högst en gång i halvtimmen (`off.mast.waits`). *Grov sjö:* behöver
    steget periskopet och är ingen fara nära väntar trimmarens "djup 25" fyra minuter (`ROUGH_LOOK_S`, `trim.rough`).
    *Fraktfartyget som går ifrån oss* (`freighter.py`): kurs ikapp på turbinen, högst 14 kn och utan att kavitera, om vi är framme inom en timme och
    ingen fara pågår. Kursen dit väntar fem minuter på plottets ben när kaptenen sagt ja till det (`LEG_S`), och när lyssningen akterut är klar och rådet är på tur säger
    sonar bara att det är tomt (`_freight_next`): farten och kursen är vakthavandes. Uteblir hans råd påminner sonar om farten efter 10 minuter. Är fartyget utom räckhåll (`freight_out`) ber sonar om fart 5, inte den gamla. Annars `off.freight.gone` efter 5 minuter och råd om lägre fart; är stabens läge för gammalt `off.freight.lost`.
    Gäller lika för en kapten med befälet: felet låg i rådet.
  - *Spaningen* (`RadioStation.scouting`: `rapport` i ordern och inget sänt): eskorten pingar hela tiden, så titten mot styrkan (`convoy_up`)
    väntar som rapporten om den, inte på pingarna i sig, men bara när vi inte har ett örlogsfartyg inom 5 nm (`warship_near`; inte heller
    plottets eget "nära", 6 nm). Rapporten går med eskorten ned till 3 nm (`SCOUT_SAFE_NM`); transporterna själva räknas inte som hot.
    *Hur nära är han?* Börjar plottets lösning om, eller tappas han, gäller det närmaste vi haft honom på i 5 min (`SCOUT_NEAR_S`,
    `_keep_ranges`), tills en ny lösning som duger säger något annat. En ping som är så stark att pingaren är inom 3 eller 5 nm
    räknas lika länge, vad plottet än säger (`SonarRoom.ping_within`, `PING_RANGE_DB`). Rådet säger risken med lösningens kvalitet
    (`escort_word`, `stations/escort_words.py`): "Obs, S-2 på kanske 5,1 sjömil, lösningen är dålig och den kan vara närmare", eller
    att plottet tappat honom och för hur länge sedan. Stark
    radar, flyget och jakten stänger som förut. Radion antecknar lösningarna (`_keep_force`) och sänder dem upp till en timme senare
    (`SCOUT_KEPT_S`, "12 minuter gammal"); telegrammet säger åldern ("FÖR 12 MINUTER SEDAN", `dispatch.AGED_S`). Anfall föreslås först när rapporten är sänd, som ordern säger (`_report_first`).
  - *Fixen som inte får vänta* (`fix_must`): σ ≥ 1,2 nm med vatten under 21 m inom räckhåll de närmaste 45 min, eller σ ≥ 3 nm var som helst.
    Den tas före fartygsradarn (`fix_first`: på väg upp, högst 7 min, medan fixen tas, och 60 s uppe så att den hinner börja, `FIX_ASK_S`);
    `nav.suggest.fix_now` är då nivå 3 och kursen mot uppgiften väntar på fixen. Flyget, en ping och jakten avbryter den.
  - *Ärendet uppe* (`SonarRoom.mast_errand`): medan fixen, titten eller sambandet pågår är en ny kontakt inget skäl att gå ned, och botten
    föreslås inte. Stabens svar håller oss uppe (`RadioStation.concerns`, "answer").
  - *Väntan i råken* (`RadioStation.stays`, 2026-12-25): är vi uppe i en råk när rapporten är sänd (eller stabens svar kommit) och nästa sambandstid börjar inom 15 min
    (`ICE_STAY_S`) eller pågår, säger radion att vi ligger kvar tills vi tagit emot (`radio.stay`). Det är ett besked, inte ett råd att svara på: det nämner djupet för den som
    vill ned nu, kommer en gång per sambandstid och räknas som förvarningen. Under tiden väntar råden på nivå 4–5 om djupet nedåt, kursen och farten, och navigatörens väg till
    nästa plats (`_radio_stays`). Väntan är bara en spärr (`Concern.waits`): inget skäl att vända på ett följt råd (c), och den häver inget nej.
    *Den tar slut* när vi tagit emot eller tiden stängt, när kaptenen går ned, eller när en fara kommer (`_stay_danger`): jakt, flyg, radar, torped, eller ett örlogsfartyg eller
    en okänd ubåt inom radions 5 nm eller nyss tappad. Finns faran redan från början blir det ingen väntan. Också en trasig radio och is över antennen bryter den. Är vi då kvar
    uppe kommer "djup 100" (`_leave_after_radio`, prövas i upp till två timmar, `ICE_LEAVE_S`); under jakt, flyg och torped är rådet ned vakthavandes, och radions väntar tills
    det är över. Är tiden fortfarande nära när faran gått över fortsätter väntan, utan nytt besked.
  - *Duellen och Svansen:* sökbenen väntar på sambandet, fixen och plottets ben (10 min); ubåten som ska rapporteras är inget hot för
    radion förrän den är rapporterad (`_sought`); under Svansen föreslår sonar inte skiktet om vi inte är jagade (`_layer_unwanted`), men vakthavande säger en gång per
    jagare att den är på väg, varför vi ligger kvar på 50 m (bara när vi smyger där) och vad det kostar att gå ned. En ny beteckning inom en kvart åt samma håll är
    samma jagare (`off.tail_destroyer`, `TailMixin._tail_destroyer`, `_renamed`, UT10; bara i världen, inget förslag; minnet av jagaren hålls också under en jakt, `_tail_held`).
  - *(d) Säg varför:* bryts ett följt råd bär rapporten `data["change"]`, och `phrases.render` lägger till vad som avbryts och skälet.
    Ett råd som är steget efter det följda (`follows`) bryter inget och säger inget: vakthavandes kurs mot fraktfartyget följer också på sonars gir för
    att lyssna akterut (`freighter.ASTERN`), för den ges aldrig medan sonar lyssnar (`_sonar_listens`), och giren står kvar bland de följda råden i tio
    minuter efter "Akterut är tomt". Detsamma gäller sonars gir mot en kontakt som tappats akterut (`ASTERN_LOST`): kursen mot fraktfartyget väntar tills
    sonar sagt att kontakten hörs igen (inte bara hört den: raden samlas i tjugo sekunder, `SonarRoom.regain_unsaid`), högst de tio minuter giren
    står fast (`advice.HOLD_S`), och säger sedan inte att lyssnandet avbryts. Uppdraget går ändå före att veta mer: går fraktfartyget ifrån oss
    (vägen dit är en upphinnare, fortare än `APPROACH_KN[0]`) väntar kursen inte. Då är giren inte steget före utan bryts, och rådet säger varför
    med sitt eget skäl (`data["news"]`, `freighter.AWAY`): "Fraktfartyget går ifrån oss."
  - *Ett råd som väntar* förbrukar ingen cooldown (`Station.waits` säger varför), inte heller ett som släpps i kön för att ett annat
    gick före (`Station.put_back`). De flesta prövas ändå varje sekund; de som bara ges en gång prövas igen med `Station.later`.
    Ett obesvarat råd som dras tillbaka (`_drop_vetoed`) får också komma igen. Radion säger en gång att en sambandstid väntar och
    varför (`radio.wait_advice`, `_advise`), inte när rådet släpper inom 3 min (`WAIT_SOON_S`), och säger till om tiden stängde
    utan att vi kunde gå upp (`radio.wait_over`). Hinner vi inte upp innan tiden stänger föreslår den det inte (`_too_late`). Hördes flyget inte på 2 min och stänger tiden inom 10 föreslår den att gå upp
    (`Concern.eases`). Navigatören säger i skjutläget vad skottet behöver och varför det får vänta (`nav.attack.arrived`, `waits`).
    Väntläget i sundet föreslås först när jakten varit tyst i 10 min, som smygmotorn.
  - *Mät* med `kalibrering/radbyten.py`.
- **Förslagens regler** (designprincip 5 i CLAUDE.md, flyttade därifrån 2026-12-24): besättningen föreslår åtgärder via `Station.suggest(..., order="…")`;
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
  rapport nära det i kön (`ReportQueue`). Gå-ned-förslag tar djupet ur `Station.dive_depth()`;
  de som gäller radarn, flyget och ett nära fartyg (`down_depth`) i världen ur `hiding_depth`: 60 meter om det är minst 3 meter under språngskiktet som sonar mätt det, annars 20 under skiktet (större marginal gav ingen vinst i Norska havet och Karibien, i Clyde mäts det om, AN3 i `kalibrering/README.md`). Vid tystnad (10 min) tar vakthavande initiativ ur
  stationernas `idle_proposals()`.
- **Beredskap och stridslarm** (SL1, `stations/alert.py`, `AlertMixin` i vakthavandes station, `tests/test_stridslarm.py`): två steg ur kunskapen.
  - *Beredskap* (`off.ready`): lugn rapport utan larmljud med skälet; tiden går till 1×, som för en ny fientlig kontakt (inte för
    kaptenens egen `anfall`). Jagare eller patrullbåt högst `READY_MIN` (10) minuter från `NEAR_NM` (1,5 nm), ubåt inom `SUB_NM` (4 nm),
    stark flygradar eller bojar nära, `anfall` beordrat.
  - *Stridslarm* (`off.battle_stations`, revun): samma fartyg högst `BATTLE_MIN` (5) minuter bort, patrullbåt inom 1,5 nm, i skjutläge, och genast
    på torped, luckor, plask, skarpa laddningar nära, eld och snabba nära pingar (`_alert_sign`).
  - *På väg mot oss:* fartygets egen fart för det närmare och närmandet är över `CLOSING_KN` (4 kn), två prövningar i rad (`STEP_S` 10 s). Lösningen
    ska vara minst osäker; blir den sämre räknas den senaste användbara fram i högst `SOLUTION_S` (10 min, `_usable`), och är då högst osäker.
  - *Minuterna* sägs bara ur en minst god och färsk lösning (`FRESH_S`), som ett spann ur 1σ i avstånd, fart och kurs (`_span`)
    och med kvaliteten: "8 till 11 minuter (god lösning)", eller "tidigast om 4 minuter" när det senaste är över `SPAN_MAX_MIN` (20). På en osäker kommer larmet
    lika tidigt, men orden är "kanske här inom några minuter (osäker lösning)". Rapporten bär kvaliteten (`Report.quality`).
  - *Ubåten* heter "fientlig" bara i krig när sonar är säker på att den inte är vår (`knowledge.foreign_submarine`), annars "okänd ubåt", och
    "Den kan vara en av våra" när staben meddelat någon egen båt, var den än sägs vara. "Möjlig undervattenskontakt" ger inget, och inte heller båten vi
    övar mot (`Scenario.drill`, `övningsduell`). I krig räknas en ubåt som hållits i `SUB_HELD_S` (3 min) också på en dålig lösning,
    med avståndet minus 1σ (högst 30 %), och orden säger att avståndet är osäkert: den säkert fientliga, och "trolig ubåt" med minst god klass.
    En diesel med bara god klass väntar på lösningen: den är oftare en av våra.
  - *Samma steg* igen först när hotet varit borta i `CALM_S` (30 min); beredskapen räknar luften, vårt eget anfall och fartygen var för sig
    (`KINDS`). Tecken på att de har oss eller skjuter räknas för sig: de blåser revun också efter ett stridslarm ur plottet eller i skjutläget, om det
    inte blåstes för mindre än `JUST_SAID_S` (5 min) sedan. Ett tecken äldre än `SIGN_FRESH_S` larmar aldrig. Höjningen kommer när som helst; efter ett stridslarm är beredskap ingen nyhet.
    Vid överlämnandet nollställs stegen (`_alert_handover`): det som gick under vakten före hörde kaptenen aldrig.
  - *Undantag:* civila, sovjetiska och båtar staben meddelat (`FRIEND_NM`), ubåten under `inspelning`, fartyget navigatören följer eller anfaller,
    övningens mål och eget fartyg (också i skjutläget), och i fred en jagare som bara följer oss med lampan (`_shadowed`).
  - *Starpom i befälet:* beredskap ringer telefonen (`ALARM_LEVELS`), stridslarmet kallar till centralen. Är kaptenen i en annan avdelning kallar vakthavande
    honom för båda (`rooms._call_to_central`), inte för hans eget anfall.
  - Det är rapporter: råden följer sina egna nivåer (`sim/advice.py`).
- **Besättningen under jakt** (rättelser efter provspelet 2026-11-21, `tests/test_playtest_fixes.py`):
  - *Djupt och fort:* maskins sprint (`EngineeringStation.sprint`, i det samlade rådet ovan) siktar på `SPRINT_DEPTH` 220 m men
    godtar ett beordrat djup från 180 m ned till `SPRINT_DEEPEST` 290 m (eller navigatörens djupgräns) och
    räknar kavitationsfarten där; så drar den inte upp båten igen efter sonars undanmanöver (förut pendlade
    ja-boten 220 ↔ 280 m med skrovknak). Smygmotor (`eng.suggest.creep`) föreslås först
    `CREEP_AFTER_HUNT_S` (10 min) efter senaste jakttecknet (`_hunt_quiet`, `_hunted_t`).
  - *Sonars undanmanöver* (`SonarRoom.evasive_target`, `_call_evade(cause)`): "laddningarna inställda på fel djup" bara
    efter plask (`cause="charges"`), annars "så att de tappar ekot" (pingtakt, aktiv sonoboj); uppåt bara
    till skiktet + 60 m.
  - *Glesare upprepningar:* undervattenstelefonen 2, 4, 8 … högst 30 min emellan (`UWT_*`, "De sänder
    fortfarande" efter första gången, ny omgång efter 30 min tystnad); "pingarna är mycket starka" per
    pingare på samma sätt (`CLOSE_*`); skenmål högst var `DECOY_SUGGEST_S` (20 min), med antalet kvar när
    två eller färre återstår.
  - *Jakten över när pingarna blir svaga* (M3b 3.11, rättad samma dag): har pingarna i jakten aldrig varit säkert nära
    (ett skikt över `PING_NEAR_RL`, `_ping_near`) ger pingaren jakttecken (`HuntSigns`) bara för starka pingar, och efter
    `HUNT_FAR_PINGS` (3) svaga i rad är dess jakt över. Har de varit säkert nära är också de svaga pingarna jakttecken,
    och jakten är över först efter `HUNT_FAR_SURE_S` (30 min) utan en nära ping: hamnens patrullbåt (196 dB) hörs lika
    svagt på 0,3 nm som jagaren på 8 nm, och tre svaga i rad släppte jakten mitt i dess anfall (sundet-in). Förut räckte
    det att takten aldrig blev långsam: en eskort som pingade var 16–19 s 10–20 nm bort höll båten "jagad" i
    timmar (radion väntade, inga master, ingen smygmotor). I världspatrullen 60–80 % av speltiden i långa luckor
    i vissa frön; i de andra scenarierna är fingeravtrycket detsamma som före 3.11.
  - *Samma pingare:* starka pingar (≥ `PING_NEAR_RL`) får flytta sig `PING_DRIFT_NEAR_DEG_PER_S` (1,5°/s),
    högst `PING_SAME_MAX_NEAR_DEG` (60°), och räknas ändå som samma pingare (en patrullbåt som passerar).
  - *Sjunkna kontakter:* brytningsljud från en känd kontakt ⇒ `ContactSunk`; `Knowledge` sätter
    `ContactTrack.sunk_t` (inte hållen, inget hot), sonar glömmer pingaren (andras pingar får inte dess
    namn) och säger inte "Har tappat", torpedrummet säger `torp.time.sunk` i stället för "Tid för torpeden".
  - *Periskopdjup under stark radar:* vakthavande säger nej till förslag om periskopdjup och fix i periskopet medan
    en radar varit mycket stark de senaste `ESM_STRONG_S` (`OfficerStation._radar_sees_masts`); navigatören föreslår
    då bottenfixen om den hjälper (`_periscope_vetoed`), och hans två fixförslag (tystnaden och det löpande) har
    samma spärr. Förut gick förslagen fram och tillbaka (Clyde-in: periskopdjup, "radarn mycket stark, djup 50", …).
  - *Kortet framåt:* navigatören tittar så långt framåt som farten kräver plus bestickets osäkerhet (`chart_ahead`);
    förut bara åt sidorna, och ja-boten i Clyde gick på grund mot en brant strand 0,25 nm från besticket.
  - *Flera tappade:* kontakter som tappas inom `LOST_BATCH_S` (20 s, t.ex. när vi går under skiktet) sägs på en
    rad (`sonar.lost.many`: "Har tappat S-3 (060), S-5 (072) och S-6."); en som hörs igen inom tiden nämns inte.
  - *Botten under anfall:* navigatören föreslår inte `botten` när de har oss (`Knowledge.hunted`, 2026-12-22): båten saktade in till en
    knop under jagaren och lättade igen när bomberna föll (Karibien: förlorad 9 av 30 gånger inom 4 h med ja, 0 med nej). Vid ett
    vrak (`wreck_settle`) föreslås det än, men inte när skarpa laddningar fallit nära de senaste
    5 min (`Knowledge.charged_close`). Kaptenens egen `botten` gäller alltid. Ligger vi på botten och de bombar oss där föreslår maskin att lätta
    (`eng.suggest.lift`, larm: turbin och sprintfart, `sprint(lift=True)`). I världen också medan vi lägger oss, och där vattnet är för grunt för språnget (Clyde, under 100 m, men så djupt att vi kommer under 50 m, `HUNTED_UP_DEPTH`):
    så djupt kortet tillåter och så fort det går utan kavitation (`_shallow_lift`). Där föreslås heller varken botten eller vraket medan de har oss och skarpa laddningar
    fallit de senaste fem minuterna, också en bit bort (`CHARGED_LATELY_S`).
    Har de bombat oss på botten föreslås den inte igen under jakten på `SETTLE_AFTER_BOMBED_S` (30 min;
    jagad frö 61 la sig igen 9 min efter lyftet och sänktes där).
  - *För nära för att skjuta:* träffpunkten närmare än `ARM_DISTANCE_NM` + `TOO_CLOSE_MARGIN_NM` (0,25 +
    0,15 nm) ⇒ torpedrummet frågar en gång (`torp.too_close`, `_too_close`; också före en salva, inte
    kärnladdningen). En salva med bara en rak tub blir ett vanligt skott (`torp.salvo_single`).
  - *Målsökaren och handelsfartyg:* utöver fartyg nära målet (`RIVAL_NM`) varnar torpedrummet för kända
    handelsfartyg inom `SEEKER_LANE_NM` (1 nm) från den målsökandes bana hela vägen ut (`_lane_ships`): missar den
    söker den vidare. Varningen räknas som frågan om målet, så den säger också vad målet självt är när det inte är
    säkert örlogsfartyg (`target_class`).
  - *Långt skott:* en rak torped med gångtid över `LONG_RUN_S` (5 min) frågar torpedrummet om en gång per mål
    (`torp.long_shot`, `_long_shot`, också salva; inte målsökare, övning eller kärnladdning) och föreslår
    `anfall S-x` (`torp.suggest.close`) när navigatören hinner till skjutläget (`_can_close`: `firecontrol.approach`
    i högsta fart inom `ATTACK_MAX_H`) och de inte har oss; upprepad order inom en minut skjuter, utan
    `torp.leg_warning` efteråt. Framme i skjutläget djupare än torpedrummets `MAX_LAUNCH_DEPTH` föreslår navigatören
    skjutdjup med farten (`nav.suggest.attack_slow`: `fart 3, djup 90`). Utan känd girrytm varnar torpedrummet annars för gångtid över 5 min (`torp.leg_warning`
    kind long, målsökarna). Ett köat `torp.ready` eller `torp.ready_unsure` mot målet släpps när vi skjuter på det (`ReportQueue.drop`).
  - *Den osäkra lösningen* (`torp.ready_unsure`, `_say_unsure`): bara i krig, om ett klassat örlogsfartyg som plottet har inom `UNSURE_NEAR_NM` (3 nm), en gång per kontakt och utan ja-order. Orden säger vad plottet
    tror och att avståndet kan vara helt fel (hälften av beskeden är grovt fel), och namnger tuben `eld S-x` skjuter (`_pick_tube`). Beskedet väntar medan en fara på nivå 1–2 pågår (`Game.concerns`), och medan ett känt
    neutralt fartyg kan ta torpeden (`_neutral_at_risk`: i banan, eller inom 45° från den och hört den senaste timmen). Egen nyckel i `suggest`: det får aldrig tysta `torp.ready` när lösningen blir god. Mätt i krig, 240 spel:
    sänkta 98 före tiominutersregeln, 67 med den, 117 med det osäkra beskedet; slut med ett sänkt neutralt fartyg 3, 3 och 2 (`kalibrering/README.md`, Goda lösningar som var för nära).
  - *Omladdning:* en tub vi skjutit tom föreslås laddad `RELOAD_SUGGEST_S` (60 s) efter skottet, inte medan
    de har oss, igen efter `RELOAD_COOLDOWN_S` (10 min); nekas ett skott för att ingen tub kan (`eld`, `salva`)
    föreslås omladdningen genast, också under jakt (högst var 2:e min). Tystnadens förslag som förut. Vad
    minören föreslår (`_reload_offer`): en 53-62T om ingen tub har eller laddar en (en i taget står redo),
    annars det vi har mest av av SET-53 och 53-61, och 53-61 när en salva nekats.
  - *Tråden* (2026-11-26): medan en 53-62T går på tråd säger torpedrummet nej (`vetoes`, `WireMixin._wire_vetoes`)
    till förslag om gir över 90° från skjutkursen, fart över 12 knop och anfall, så att ingen station sliter tråden;
    inte när de har oss eller en torped kommer. Inget `torp.suggest.close` mot ett mål som vår torped redan går mot.
  - *Okänt mål:* `anfall S-7` utan någon S-7 i plottet: navigatören säger "Kapten, vi har ingen S-7 i plottet."
    (`nav.attack.none`; förut "ingen lösning på S-7", som lät som att kontakten fanns). `eld S-7`: torpedrummet
    "vi har ingen kontakt S-7".
- **Förslag som krockade** (provspelet 2026-11-23, alla scenarier; `tests/test_suggestion_sense.py`,
  `test_playtest_fixes.py`):
  - *Samma order:* `Game._suggestion_stale` släpper samma order som står obesvarad sedan < 30 s, också från samma
    station med ett annat skäl (vakthavande: flygradar, 11 s senare "radarn mycket stark", båda djup 60); ett larm
    släpps ändå fram om det som står inte är ett. Ett förslag som bara går ned släpps när det obesvarade redan tar
    oss minst lika djupt (`_deeper_pending`; maskins sprint till 220 m skrevs över av "djup 60").
  - *Ned betyder ned:* de första `DOWN_ORDER_HOLD_S` (2 min) efter att kaptenen beordrat oss djupare än antenndjup
    säger navigatören nej till förslag om antenndjup eller grundare och fix i periskopet (`down_ordered_t`,
    `_goes_to_masts`).
  - *Jagade:* maskin säger nej till ett rent `smygmotor` när de har oss (maskin uppdateras före sonar, och förslaget
    gjordes samma sekund som jakten började); sonars `fart 4` (lyssna) ges inte på begäran under jakt, och
    vakthavande säger "läget är lugnt" bara när det är det (`calm`). Maskins sprint föreslås inte igen när vi redan
    går på turbinen i minst `SPRINT_RUNNING_KN` (10 kn); kavitationsrådet räknar farten på djupet vi är på väg
    till. `nav.suggest.attack_slow` säger risken när de har oss ("uppe på skjutdjupet är vi lättare att höra").
  - *Navigatören styr:* plottet föreslår inget nytt ben medan navigatören styr eller går till en öppning
    (`PlotTeam._navigator_steers`; plottets ben avbröt anfallet, som föreslogs tre gånger), navigatören föreslår
    inte vägen ut under vaken, och sonars lyssningsgir kommer inte medan vi håller `kurs mot …`
    (`NavigationStation.heading_for`: platsen och kursen, som mot ett mål som går är möteskursen och inte bäringen; `course_to` säger
    vilken kurs ordern ger nu). Anfallet styr på lösningen `ATTACK_UNHELD_S` (5 min) efter tappad kontakt och
    säger varför det slutar (`why`: tappad, för osäker, för gammal). I världen slutar det också mot en konvoj som ingen sett eller hört på 30 min (`ATTACK_BLIND_S`;
    60 med känd baskurs, om periskopet håller den; en som sonar tappat stryker plottet efter 30, `plot.FORGET_S`): den räknas annars fram för alltid när bara periskopet haft den. Efter tre tomma titter i rad ber vakthavande inte om fler (`_looked_in_vain`).
  - *Ytläge:* sonar föreslår inte skiktet i ytläge med bryggan bemannad; trimmaren föreslår aldrig mer fart än
    maskinen har (på smygmotorn `djup 30` i stället för `fart 6`).
  - *Läget ändrades* (provspelet 2026-11-24, `tests/test_suggestion_withdrawn.py`): ett obesvarat förslag som en
    station nu säger nej till dras tillbaka med systemraden "Förslaget gäller inte längre" (`Game._drop_vetoed`).
    Maskin säger nej till `turbin` när reaktorn inte är i drift (jagad frö 61: lätta från botten med turbinen,
    snabbstopp 10 s senare, och ja gav "turbinen kan inte köras"). Maskins sprint går aldrig fortare än turbinen
    orkar med skadorna (`OwnShip.turbine_max_speed`; krig-kort frö 20: fart 11, högsta 9,8). Snabbstoppar reaktorn
    igen under uppstarten gäller kaptenens `starta reaktorn` inte längre, och maskin föreslår omstart igen
    (`EngineeringStation.order_in_force`, 2026-12-20; förut stod ordern kvar och en båt i världspatrullen smög på
    batteriet i 6 h). Navigatören föreslår
    ingen bottenfix på väg ned mot botten eller under 2 kn (den nekas ändå). Samma anmärkningar som förra
    inspektionen inom `INSPECT_SAME_S` (15 min): "Avdelningarna inspekterade, inget nytt" (jagad frö 3: samma
    långa rad sex gånger på 20 min).
  - *Skjutdjupet efter jakten* (`NavigationStation._fire_depth_watch`): framme i skjutläget men djupare än 100 m
    (kaptenen valde sprinten samma sekund, krig-kort frö 12) föreslår navigatören `djup 90` när jakten lugnat sig
    och målet ännu inte är tvärs (`nav.suggest.attack_depth`, spärr 10 min).
- **Torpeden i döda sektorn och kring skenmålet** (`stations/incoming.py`, 2026-11-23): se Fiendens torpeder i
  `scenarier.md`. Tappad akterut ⇒ larmet gäller `TORPEDO_RUN_S`; stilla bäring men nivån stiger inte över
  `HOLDING_WINDOW_S` (90 s) två rop i rad ⇒ "den kommer inte närmare", inget larm, ingen ny undanmanöver
  (`level_slope`, `_Heard.flat_n`). En salva säger sina tuber på en rad (`TorpedoRoom._say_tube`, `TUBE_BATCH_S`).
- **Okända pingare** (`SonarRoom._on_sound`): grinden för samma pingare räknar med pingarens egen bäringsdrift
  (`rate`, `PING_RATE_GAIN`, högst `PING_RATE_MAX` 2°/s) och `PING_DRIFT_DEG_PER_S` 0,4°/s; sundet: ett nära fartyg
  som drog 0,8°/s gav fem "Någon söker" och fem stridslarm på två minuter. Driften räknas fram högst
  `PING_RATE_HORIZON_S` (30 s); efter ett längre uppehåll börjar pingarens bäring om från den nya pingen (en nära
  passages −1,7°/s framräknad över 91 s gav 55° fel). Två pingare i grinden skiljs på styrkan (`rl`, utjämnad;
  `PING_LEVEL_DEG_PER_DB` 3° per dB): jagad-kort frö 51 slog ihop två jagare i nästan samma bäring, och den som
  passerade över oss blev "Någon söker" igen (2026-11-24). Två pingar tätare än `PING_MIN_GAP_S` (6 s) är samma
  pingare bara på samma nivå (±`PING_DOUBLE_DB` 2 dB) och inom `PING_SAME_DEG` (jagarens dubbelping vid ett nytt
  datum), och driften räknas inte ur dem: krig-kort frö 17 hade två jagare 5° och 4 dB isär som pingade med en
  sekunds mellanrum; de blev en pingare i "snabb takt" med 2°/s drift, och "Någon söker" 15 gånger på 10 min.
- **Beteckningen på en pingare vars maskiner inte hörs** (utläggning 20, `SonarRoom._forget_names`): en ping utan beteckning räknas till en känd, nyss tappad pingare i samma
  bäring, så att den inte blir "Någon söker" igen vid varje kort tystnad, men bara i `PING_KNOWN_S` (15 min) efter den senaste pingen då också maskinerna hördes (`known`). Sedan
  säger bäringen ensam inte vem det är, och sonar släpper beteckningen ("Aktiv sonar i bäring 004. Någon söker."). Pingaren är annars densamma: takten, styrkan, jakten och
  jakttecknen går vidare och inget sägs på nytt. Sonar minns vem den var (`was`) men säger det aldrig: radion frågar (`hunting_pingers`, för hela jakten, också när takten gått ned), så att en jägare som var
  känd före vår sändning inte blir en ny (`radio.spot_came`), och sedan 2026-12-29 giren mot en kontakt som tappats akterut (`baffles._astern_lost_watch`). Minnet släpps när kontakten hörs igen eller pingaren tystnat i 15 min. Hörs maskinerna igen får den tillbaka beteckningen. Hörs maskinerna på den kända kontakten just nu
  (`SonarStation.holds`) är en ping utan beteckning någon annans. Förut förnyade varje ping i bäringen tiden: Karibien i fred frö 3 kallade en annan pingare S-4 25 minuter
  efter att S-4 lämnat havet. Siffrorna: `kalibrering/README.md`, Pingarens beteckning.
- **Avlägsna pingar i världen** (P1, 2026-12-21, `SonarRoom._entry_check`, `_entry_summary`, `_far_ping`): bara för en
  båt som gått in i ett av världens områden (`mission["boarded_t"]`, `Sea.wake`); scenarierna är som förut. Områdets
  eskorter pingar jämt, 12–40 nm bort, och en ny kapten fick 4–9 pingrapporter den första halvminuten, alla "Svaga
  pingar, långt bort", och ofta "De jagar något långt bort" (två eskorter i samma bäring, var och en var 15–30:e s, gav
  korta mellanrum som såg ut som en jagare i anfall).
  - *Lyssnandet:* efter inträdet (en ny båt, en båt från ett annat område, kaptenen tillbaka ur vilan:
    `mission["woke_t"]`) lyssnar sonar 110 s efter inträdet (`BOARD_LISTEN_S`, tills stabens första order kommit), 60 s efter vilan (`ENTRY_LISTEN_S`), och säger sedan de avlägsna pingarna på en rad
    (`sonar.ping.summary`): bäringarna (samlade inom `FAR_SAME_DEG`, 20°), att de är svaga och långt bort (kvaliteten ur
    styrkans marginal, som `_ping_near`), och "de söker, troligen inte efter oss". Inga beteckningar och inget om vad de
    är. Raden kommer efter starpoms genomgång (5 s efter inträdet). Hörs inga pingar sägs inget.
  - *Sedan* sägs en avlägsen ping bara i en ny riktning (mer än 20° från de sagda; en riktning som inte hörts på
    `FAR_TOLD_S`, 30 min, är glömd), när den blivit `FAR_STRONGER_DB` (6 dB) starkare (`sonar.ping.stronger`), eller när
    en pingare som hörts avlägsen kommer nära (samma rad med `near`, larm; högst en gång på 30 min per pingare, och inte när
    den redan jagar oss: då larmar `sonar.ping.fast`). Riktningens bäring står kvar: pingar strax
    utanför drog den annars med sig, och samma eskort blev ny igen. En svag ping från en pingare som jagar oss (vi har gått
    under skiktet, den drar sig undan) är ingen ny avlägsen sökare: jaktens regler gäller som i uppdragen (`hunted` i
    `_far_ping`). En ping i sekunden då lyssnandet slutar hör till sammanfattningen (världens tick går före `update`).
  - *Takten:* avlägsna pingar räknas inte som en ökad pingtakt i världen (`short` i `_on_sound`): takten och styrkan
    skiljer inte flera fartyg i samma bäring från ett. Nära pingar (≥ `PING_NEAR_RL`) larmar, ökar takten och ger
    stridslarm och undanmanöver precis som förut, också medan sonar lyssnar.
  - *En och samma sändare* (`_pace_up`): takten räknas bara mellan pingar av samma styrka (med skiktets avdrag), och en ping i den lugna takt som redan hördes
    väntar in nästa. Tre täta pingar i rad som stiger eller faller hela vägen räcker också (hamnens patrullbåt är svag men nära). Två lika starka eskorter i samma
    bäring går inte att skilja. Siffrorna: `kalibrering/README.md`, Pingtakten och en och samma sändare.
  - *Mätt* (en kapten in, båten stilla, frön 1–20): pingrapporter de första 2 minuterna Karibien 127 ⇒ 20, Norska havet
    131 ⇒ 20 (fler än en i 20 av 20 hav ⇒ 0); första timmen Karibien 177 ⇒ 81, Norska havet 185 ⇒ 86 (de flesta nya riktningar och starkare pingar när eskorterna rör sig). En jagare som
    flyttas till 4 nm och pingar larmar på samma sekund som förut i 38 av 40 hav, och i de två andra där den förut inte
    larmade alls (den hade hörts avlägsen, och utan ökad takt sades inget). `tests/test_world_pings.py`.
- **Tappade och åter hörda** (`SonarRoom._say_lost`, `_say_regained`): samlas på en rad tills ingen ny kommit på
  `LOST_BATCH_S` (20 s), högst `LOST_BATCH_MAX_S` (60 s); en kontakt som hörs igen eller tappas igen innan raden
  sagts nämns inte (konvojen vid hörgränsen i krig-kort: en tredjedel färre rader).
- **Fråga en gång** (`Station.confirm_once`, anropas i `intercept`; `CONFIRM_S` 60 s): en order som bryter
  mot uppdraget eller saknar skäl stoppas första gången med skälet, och samma order inom en minut
  verkställs. Navigatören: dykning i fjorden (`nav.fjord_dive`, övningen) och ytläge när plottet har en
  fiende inom `SURFACE_THREAT_NM` (6 nm, lösning ≥ osäker, eller ett örlogsfartyg utan avstånd;
  `nav.surface_confirm`). Torpedrummet: skarpt skott eller salva i fredstid, när `Knowledge.at_war` inte
  säger krig och `war.assess` inte ser att vi angrips skarpt (`torp.weapons_hold`, i `_fire`/`_salvo`, inte
  övningstorpeden; kärnladdningen har kärnvapenrådet). Första sänkta fienden i fredstid avslutar (`PeaceBroken`,
  `peace_broken`). Maskin: nödblåsning utan vatten i båten (> 0,5 t eller läcka), skrovskada eller
  djupfara (`eng.blow_confirm`). Ett förslag kaptenen sagt ja till (`Game.accepting`) och vakten före
  överlämnandet (`Game.warmup_running`) frågas aldrig; starpoms order går inte genom `intercept`.
  Kaptenen svarar `ja` (eller `j`) på en fråga i stället för att upprepa ordern (2026-11-24): stationen anropar
  `Game.asked()` när den frågar (`confirm_once`, och torpedrummets `torp.confirm`, `torp.neutral`, `torp.too_close`,
  `torp.long_shot`), och `ja` inom `QUESTION_S` (60 s) verkställer den ordern om frågan är nyare än ett väntande
  förslag (`Game.active_question`, syns i orderraden); `nej` släpper den. Fraserna säger "Svara ja om …".
  Kärnladdningen (`torp.nuclear_confirm`) kräver fortfarande upprepad order.
  Sedda i ytläge slutar inte uppdraget: jagaren skjuter eller följer oss (`docs/system/scenarier.md`, Båten i ytläge).

- **Rundturen och manöverprovet till sjöss** (H2, 2026-12-21; `stations/harbor_officer.py`, `stations/maneuver_trial.py`):
  den som går in i ett hav första gången får genomgången (`brief.patrol`) och 20 s efter inträdet (`OFFER_SEA_S`) den första
  frågan: det första uppdraget, sedan rundturen, sedan manöverprovet (`OFFERS`; under isen uppdraget sist, `OFFERS_ICE`). Nästa fråga kommer
  15 s efter ett nej eller när rundturen är slut (`TRIAL_OFFER_S`), och tidigast en minut efter uppdragets slutord (`AFTER_FIRST_S`): aldrig mitt i det
  (`FirstMissionOfficer.under_way`: också när genomgången stannat, av ett nej till ett steg, ett larm eller starpoms befäl, medan ordern är yngre än 20 min, eller rapporten sänds (`RadioStation.sending`) eller väntar på svar;
  inte när kaptenen sagt nej till själva genomgången, också på påminnelsen `first.still`, eller när den gett upp, `first.lost`: `declined`). Rundturen väntar också medan sonar hör ett klassat
  örlogsfartyg (`_warship_heard`), för den erbjuds bara en gång; har den väntat i 15 min (`TOUR_WAITS_S`) frågas manöverprovet före den, och rundturen efteråt (FT5). I ytläge går de andra
  frågorna före uppdraget. Ordningen är serverns, vad klienten än räknar upp. Klienten säger vad som inte erbjudits (`Room.offer`, `HarborOfficer.welcome`); inget erbjuds inom 5 min
  från ett larm, medan starpom har befälet eller ett annat förslag väntar. Går ett annat förslag före innan kaptenen hunnit
  svara ställs frågan om (`_answered`: inom en minut; frågan om det första uppdraget när som helst medan kaptenen tiger, för i `tid 5` ska den stå i 300 s). Till sjöss provar rundturen frågor som inte rör båten (`Stop.at_sea`), och
  `trouble` avbryter den (`tour.interrupted`). `rundtur` går i alla scenarier.
  **Manöverprovet** (`STEPS`): farten, en gir, stopp, back, framåt och nytt djup, tyst gång, periskopdjup, en fix, och
  tillbaka till farten, kursen, djupet och maskinen vi hade. Under isen (`ICE_STEPS`: området har is, eller isekolodet ser
  den) är det isekolodet i stället för periskopdjup och fix. Varje moment är ett förslag med ordern, bockas av ur egna
  instrument, och hoppas över med `nej`, när en station säger nej för länge eller när kortet inte tillåter det (`course_safe`,
  `dive_depth`). Hör sonar ett klassat örlogsfartyg hoppas periskopdjupet och fixen över (`warship_heard`): däruppe syns masterna. Aldrig vapen, radio eller radar. Det slutar med "Vi tar provet en annan gång" av ett larm, jakten, en torped,
  ett hot inom 4 nm (plottets lösning, minst osäker), en egen order som inte hör till momentet, eller när starpom tar befälet;
  frågor stör inte. Är det för grunt för ett nytt djup är det momentet bara `fart 5` (`_speed_only`). Provet och rundturen pågår
  aldrig samtidigt: `manöverprov` avslutar rundturen, `rundtur` får nej under provet. Inget mål och inget i utfallet. Bot som svarar efter 5 s, 5 frön per hav: 7–12 min i tid 1.
- **Det första uppdraget** (FU1–FU2, 2026-12-24; `stations/first_mission.py`, sanningen i `sim/forsta.py`, se Scenarierna): det
  första erbjudandet (FT1, 2026-12-26; `first.offer`, `HarborOfficer.OFFERS`; under isen det sista), bara om staben inte redan gett
  en vanlig uppgift och har ett lugnt uppdrag här nu (`PassageStation.first_ready`; annars den vanliga ordern genast, och frågan nästa gång).
  Stabens första uppgift väntar så länge frågan står obesvarad (`HarborOfficer._answered`, högst 5 min), och frågan dras tillbaka när ett ja skulle ge
  nej (`vetoes`, till exempel ett larm) och ställs igen när det är lugnt (`put_back`). `ja`, eller `första uppdraget` när som helst, sätter `wanted`, och `PassageStation._first_mission` hämtar ordern:
  åtta sekunder senare (`FIRST_ORDERS_S`; under isen som förut), också medan rundturen är kvar att erbjuda, och uppgiften är det första telegrammet (efter ett om kriget).
  Genomgången börjar 10 s efter telegrammet.
  *Den som inte svarar* (FT3, 2026-12-26; `HarborOfficer._no_answer`): har frågan stått i 60 s på kaptenens klocka (`UNANSWERED_S`; varje sekund räknas i den takt den gick, `_silence`, så minuten är densamma om takten ändras medan frågan står) utan att kaptenen sagt ett ord, och kan staben
  (`offer`), ger den det lugna uppdraget i stället för den vanliga första uppgiften. Frågan tas bort utan ett ord, och `first.start` säger att staben gett det, att vi håller kurs och
  fart, och hur man slipper (`första uppdraget slut`). Bara ordern: inget råd följs utan kaptenens ja. Varje egen inmatning efter frågan stoppar det, utom en order som bara ändrar klockans takt (TK1, 2026-12-27; `Game.last_word_t`:
  också `tid 30` som får nej, men inte `tid 3`, som ingen förstår, eller `tid 5, kurs 090`). I `tid 10` går ett förslag ut efter 30 verkliga sekunder (`SUGGESTION_TTL`): den här frågan
  står kvar minuten ut (`_silence`), så att ett svar alltid gäller den. Tränger ett annat råd undan frågan börjar minuten om med den nya. Takten är den kaptenen valt, inte havets: håller en annan
  kapten eller ett tak havet långsammare än så tar det längre än en minut. Kortare blir det för den som tigit i `tid 1` i över fem minuter innan frågan kommer (den har väntat på ett larm) medan
  en annan kör `tid 10`: han räknas inte när havets takt bestäms (`IDLE_SCALE_S`), och uppdraget kommer efter omkring 6 verkliga sekunder.
  En omladdad sida är inget svar: rummets `jag har befälet` (`Seat.connect`) räknas inte som kaptenens ord, och minuten går vidare. Drogs frågan tillbaka medan starpom hade båten kommer den en
  gång till (`welcome`; inte under isen). Ett larm börjar om minuten med
  en ny fråga, och under isen, med starpom i befälet och för den som seglar ihop med någon gäller det aldrig. Ett `ja` eller `nej` som kommer just när frågan tagits bort
  räknas ändå (`_late_answer`; `first.declined`); har ordern redan kommit gäller uppgiften, och ett nej avstår bara genomgången. Detsamma gäller mellan
  starpoms första mening och det första rådet, vem som än bad om uppdraget (`opening`, `first.go`). Fältet är `FirstMissionOfficer.unasked`.
  *Stegen* (`STEPS`): lyssna (sakta, och upp över språngskiktet: under det hörs ett handelsfartyg först på ~2 nm; ligger vi grunt ned till 60 m, men aldrig genom skiktet, `_listen_deeper`), kontakten (den
  som ligger åt stabens håll och aldrig har pingat: pingar den senare börjar han om vid kontakten, `_drop_pinger`; "bäringen säger riktningen, inte avståndet", och frågan `S-1`, när plottet har en lösning), benet (fartyget 55° från fören på
  andra bogen; klart när lösningen är osäker efter drygt två minuter, eller genast god, annars efter två och en halv: `LEG_S`, `LEG_MOST_S`; oftast tar tiden slut medan lösningen ännu är dålig, 45 av 60 provspel, och god är mycket ovanligt, för den kräver tio minuters bäringar eller ett mätt avstånd, `GOOD_MIN_SPAN_S`), närma (möta det till 2,9 nm, aldrig
  över kavitationsfarten; "nära nog" säger starpom bara när lösningen är minst osäker och avståndet högst 3,3 nm, annars att plottet inte vet, `_unsure`), bilden (upp, titt, foto; i mörker räcker titten; såg periskopet inget men plottet har en lösning att rapportera går vi vidare 45 s efter den
  första titten, `UNSEEN_S`, annars tre tittar) och rapporten. Uppdraget tar omkring tio minuter (FT2; tiderna gäller fartyget, inte råken). Under isen (`ICE_STEPS`) föreslår navigatören
  och radion orderna som alltid, och starpom säger varför. Varje steg är en mening och ett förslag (`Level.LEARN`, `follows=ANY`), bockas av
  ur egna instrument och plottet, hoppas över med `nej`, och kaptenen kan ge ordern själv. Botten föreslås inte (`_settle_proposal`). Under isen avslutar ett nej
  till `sök råk` genomgången efter 2,5 min, och en halvtimme utan väg mot råken också (`_idle`). Samma råd kommer igen efter 2,5 min, högst tre gånger,
  och en sådan påminnelse vänder inte ett råd en annan station gav och kaptenen just följt (`_turns_followed`, LA1). Rådens övriga väntan gäller inte genomgången (`ANY`).
  *En sak i taget:* de andras `LEARN` och `ROUTINE` väntar (`concerns`), och tuberna laddas efteråt (`vetoes`).
  *Fara:* ett larm (utom telegrammet, nya kontakter, isen som driver in (också när vi stöter i den), sjöns sug och navigatörens grundråd: `NO_DANGER`), jakten, en torped, ett klassat örlogsfartyg inom 4 nm (`trouble(but=, sure=)`),
  eller vapen avslutar genast (`first.another_time`). Uppdraget gäller ändå. Kommer faran efter rapporten är uppdraget gjort:
  slutet väntar tills det varit lugnt i 5 min, men att uppdraget är löst sägs så snart staben svarat, också under jakten (`first.solved`).
  Går *fartyget självt* rakt över oss (`sonar.collision_course`) är det ingen fara i den meningen: ned under det, 4 min, och vidare.
  Tar *starpom befälet* (hytten, utloggad) stannar genomgången tyst, och när kaptenen är tillbaka frågar starpom en gång om vi ska fortsätta (`first.still`).
  *Slutet* (`first.done`): stabens svar, och en sak som gick bra och en att göra bättre ur det som hände (`_good`, `_better`). Benet får beröm när lösningen blev god, och också när den blev
  bättre än före giren (`ben_mer`, `leg_before`): då säger han bara att plottet visste mer om avståndet än förut.
  Rådet om en bättre bild sägs bara när staben inte godtagit rapporten: avståndet till bilden valde starpom.
- **Starpom vid kajen** (7.6, verkstad sedan H2): stationen gör det här när båten är förtöjd
  (`OwnSystems.moored`), och genomgången också när en ny patrull börjar i världen (`Boarded`). **Rundturen** (`STOPS`: vyn, vilka som
  presenterar sig, ordern att prova) erbjuds 5 s efter att kaptenen kommit ombord. Varje steg: starpoms rad, stationerna, ett
  förslag om ordern, och när den är besvarad (`answer_s`), avböjd eller inte provad på 2 min förslaget `vidare`. Vyn går
  till klienten som `StatusSnapshot.tour`; den byter vy en gång per steg, så att Tab är fri däremellan, och `Esc` är
  `vidare`. Den sista raden i rundturen tar tillbaka till översikten. **Genomgången** (`brief.quay`) kommer efter rundturen,
  efter ett nej, eller 3 min efter ett obesvarat erbjudande; 25 s senare föreslås `farleden, fart 8`. Har kaptenen bara
  beordrat farleden föreslås `fart 8`. Det som sägs om krisen står i `sim/crisis_story.py` med dagen det blev känt: bara
  det som hänt till och med dagens datum (`facts_for`, de två senaste), ur ordern och kalendern, aldrig ur havet.
  Medan båten är förtöjd säger stationen nej till de andras förslag (`vetoes`, utom "Menade ni …?") och tar hand om
  order som kräver vatten under kölen (`intercept`). Den är tyst när starpom har befälet.

## Avdelningarna och hytten: var de bor och reglerna (flyttade ur CLAUDE.md 2026-12-24)

- **Avdelningarna** (R1–R6, båten som karta): kaptenens plats är `FirstOfficer.captain_at` (`stations/starpom.py`; gången mellan rummen `stations/rooms.py`), rummen och
  deras texter `sim/rooms.py` (`RoomsView`: skenen på båtremsan, rader, sinnen, `Cue` för ljudet). Text och ljud, inga
  bilder av rummen, inga figurer; aldrig bäringar eller sanningen om andra fartyg. Instrumenten finns bara i centralen.
- **Kaptenens hytt** (H1–H4, avdelning 2, `docs/system/besattning.md`): starpom har alltid befälet när kaptenen är där. `stations/cabin.py`
  (tiden till en händelse, lapparna), `cabin_goal.py` (vägen till målet), `stations/directives.py` (direktiven till starpom), skrivbordet i `web/client/src/vyer/skrivbord.ts`. Mät med
  `kalibrering/hytten.py`. Kojen, sömnen, mässen och kortspelet är borta (kaptenens beslut): föreslå dem inte igen.
