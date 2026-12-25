# Bryggan och periskopet

Flyttat ur CLAUDE.md (2026-11-18). Arbetsreglerna står kvar där; här är hur systemen
fungerar och deras siffror. Uppdatera här när systemet ändras.

Utkiken är en sensor i `sim/` (`stations/bridge.py`, `stations/periscope.py`, det gemensamma i `stations/lookout.py`) som ger en
`PeriscopePicture` (`sim/periscope.py`); vyerna ritar bara den. **Klienten:** `web/client/src/vyer/utsikt.ts` (vyn och tangenterna),
`utkik.ts` (vinklar, rubrik, datarad), `utsiktritning.ts` (SVG) och `siluett.ts` (fartygen), med måtten ur `ord.json` (`web/exportera.py`).
**Verkstaden:** `ui/lookout.py` med `ui/bridge*.py`, `ui/periscope*.py` och `ui/silhouettes.py`.

- **Bryggan** (`stations/bridge.py`, `BridgeWatch`, roll vakthavande): tornluckan är sanning
  (`OwnSystems.bridge`: shut → manning 20 s i ytläge → manned → clearing 20 s vid order att dyka → shut);
  `OwnShip.bridge_open` håller djupet (depth_rate 0). Utkiken är en sensor: varannan sekund medan bryggan
  är bemannad `BridgeSighted` med en `PeriscopePicture` (eye "brygga", 8 m, ingen sektor) ⇒
  `Knowledge.bridge` (None vid utrymning). Fartyg i kikaren (7×50, `BINOC_POWER`): syns om `detectable` (se
  Periskopbilden), avstånd σ 12 % + 0,03 nm (strecksskalan, sämre än stadimetern); land och händelser med ögat 15 % + 0,05. Bäring σ 1°, kurs `AOB_SIGMA`,
  fart σ 3 kn; felen dras om var 60:e s per föremål (bilden fladdrar inte), och då får plottet en
  observation (`source="brygga"`). Egen slumpström (`game.rng_for("bridge")`).
  Ropar ut nytt eller > 5 min ur sikte; flyg i sikte eller jagare < 3 nm ⇒ förslag `djup 60`.
  Ett örlogsfartyg rakt mot oss i ≥ 12 knop: `bridge.closing` och förslaget. Jagarens granater (`Emission` "shell" inom 0,5 nm):
  `bridge.shells`, larm med nedslagets avstånd högst en gång i minuten, `HuntSigns` "guns" och förslag att dyka. Signallampan
  (`bridge.lamp`, `LampSeen`, bara när den riktas mot oss): den följer oss utan att skjuta, och då föreslår ingen dyk, sprint
  eller skenmål för dess skull på 10 min (`Knowledge.followed`), om inte någon skjuter.
  Sjögången (2026-11-19): vågtopparna (`WAVE_M`) skymmer fartyg (`detectable`, `visible_part`) och händelser,
  avståndets och kursens σ × `sea_sigma_f` (+10 % per steg över Beaufort 3); utkiken säger `bridge.sea` när
  vädret ändrat sjön (se `docs/system/hav.md`). Händelserna ses med `stations/lookout.visible_events`, som
  periskopet delar, och ger plottet `EventSighted` (blyertsmärke där det syntes).
  Sonar skriver inte över en bättre klassning (utkikens GOD) med sämre.
  Vyn i verkstaden (utsikten, `ui/lookout.py`, med bryggan bemannad och periskopet nere; `ui/bridge.py` `BridgePane`,
  `ui/bridge_render.py`, `utsikt`/`brygga`): 120° synfält åt `view_rel` relativt fören (← → 15°,
  mellanslag förut; `+` kikaren: periskopets okular med 7° mot blicken, `-` ögat igen), himmel (moln/stjärnor), horisont, sjö med vågor fasta i världen som driver med tiden,
  fördäck förut och kölvatten akterut, räcket nederst (land, vågkammar, moln, reling och kölvatten i braille i
  `_Grid.dots`, som periskopet delar); föremål ritas med periskopets `_draw_object`
  (siluett, lanternor, flyg, is), längre bort än 8 nm bara ett tecken. Bäringsskala, 360°-remsa
  (`render_strip(window=...)`) och datarad om föremålet närmast blickens mitt (±12°). Utan bild säger
  vyn varför ur `StatusSnapshot.bridge` och djupet.
  Utkiken ser också land (`LandBearing` var 3:e grad, `seabed.shore_ranges`: strålar mot `seabed.depths` ≤ 0 ut till sikten,
  även på natten, då sikten är kortare; avståndet ×(1 + σ 15 %) per minut), händelser bland `world.transients` varje tick
  (`EVENT_KINDS`: `splash` i dagsljus, `column` = sjunkbomb, `hit` = torpedens explosion, natt bara
  blixt/eld inom 12 nm; synliga 6/10/60 s) och spår (`wake`) efter ångtorpeder (inte SET-53) inom 1,5 nm i
  dagsljus. Ropar ut land (en gång per 5 min), vattenpelare (övning eller skarpt) och träffar.
- **Signallampan** (KM3b, 2026-12-24; `stations/lamp.py`, `LampMixin` i `BridgeWatch`; bara i världen): ser utkiken en sovjetisk atomubåt i
  ytläge föreslår vakthavande `signalera S-3`; ser den bara lanternor föreslår han det när stabens läge för en av våra ligger inom 4 nm
  (`_near_ours`) och säger att det kan vara hon, aldrig typen. Ordern går också mot okända lanternor utan råd; mot en amerikansk ubåt säger bryggan det. En gång per möte (nivå 4; aldrig i övningsduellen eller under jakt). Båda ska ligga i
  ytläge med bemannad brygga inom lampans räckvidd (`signaler.lamp_nm`): 0,3 av sikten på dagen (~3 nm), 2,4 av den på natten (~6 nm),
  i dimma dimmans sikt, på natten hälften till. Ett anrop, ett svar eller en signal tar 5 s. Den andras utkik svarar själv, och båda får
  namnet: plottet heter sedan "S-3, B-59", också när båten dykt (`ClassificationChanged.name`, `ContactTrack.comrade`). Därefter går de
  färdiga signalerna (`signal B-59 tack` eller `signalera S-3 tack`) utan radio och pejlrisk; en signal i anropet sänds när svaret
  kommit. Inget svar på 30 s: utkiken säger det. Dyker en av dem, eller kommer de för långt isär, är det slut. På natten i klart väder ser
  en jagare inom 8 nm med fri sikt blinket och går dit (`Emission("lamp")`, `DestroyerAI._emissions`; facit säger det).
- **Periskopet** (`stations/periscope.py`, `PeriscopeWatch`, roll vakthavande) är en sensor i realtid:
  medan masten är uppe läser det varje sekund World inom okularet (±16° kring `train`) och publicerar
  `PeriscopeSighted(live=True)` varannan sekund; svep (`periskop`, runt från förut på 15 s) och titt
  (`periskop 047`/`S-3`, 8 s) slutar med en bild `live=False` (inte om vi kom under periskopdjup).
  Hålläge: `periskop upp` … `periskop ned`, `vrid periskop 047` (tar över ett svep); fälls med
  `off.periscope.lowered` vid djup, fart > 7, is eller skada (`officer.mast_refusal`). Bedömningsfelen
  (`periscope.Judges`, delad med bryggan) dras en gång per hissning och föremål, i hålläge om var 60:e s;
  då får plottet en observation (bäring och avstånd efter förstoringen, `AOB_SIGMA`, fart 2). Nytt i
  okularet ropas ut en gång per hissning. Egen slumpström (`game.rng_for("periscope")`). Övningsledaren räknar bara `live=False`.
  Utropen samlas i ett svep (`stations/sweep.py`, `SweepCalls`, 2026-11-23) tills inget nytt ropats på
  `PERISCOPE_QUIET_S` (6 s): fyra eller fler blir `off.periscope.sweep` (hur många, närmast, örlogsfartygen) med en
  tabell, färre sägs var för sig som förut. Bryggan (en titt, `flush(force=True)`), radarn och den aktiva sonarn
  samlar på samma sätt (`bridge.sweep`, `off.radar.sweep`, `sonar.active.sweep`).
  Radarvarnaren (vakthavande, `OfficerStation`, var 10:e s på periskopdjup) ropar ut en fartygsradar igen
  bara när styrkan ändrats, den flyttat sig mer än `ESM_MOVED_DEG` (15°) eller efter `ESM_REPEAT_S`
  (30 min; `_esm_said`). Känner den bara igen dem när vi kommer upp säger den "samma N radarstationer som
  förut" (`off.esm.same`). När radarn senast hördes (`_esm_last`) läser konvojvakten för "mycket stark".
  "De kan se våra master!" bara med masterna uppe eller tornet över ytan; annars "Sticker vi upp masterna ser
  de dem" (2026-11-26). Periskopet minns sikten vid senaste titten (`PeriscopeWatch.seen_visibility`); inom
  30 min (`FOG_MEMORY_S`) föreslår vakthavande inga konvojtittar eller periskopdjup för dem när närmaste stora
  fartyg enligt plottet (3 nm utan lösning) ligger längre bort än sikten + 0,3 nm (`_fog_hides`).
  Två förstoringar (`periscope.Optic`, `LOW`/`HIGH`): låg 1,5×, ±16°, bäring σ 1°, avstånd 15 % + 0,05 nm, kurs
  σ × 1,5; hög 6×, ±4°, bäring σ 0,5°, avstånd 8 % + 0,03 nm (stadimetern). Svepet söker och mäter i låg;
  titten söker i låg (±16°) och mäter i hög; hålläget i den valda (`förstoring hög`/`låg`, `PeriscopePower`,
  `Order.INSTRUMENT`). `search`/`measure`/`shown_power`; vyn får `StatusSnapshot.periscope_power` och
  bilden `PeriscopePicture.power`. Utropet i hög säger "hög förstoring" och "enligt stadimetern".
  Kikaren (`optic` "kikare", ytläge med bemannad brygga): samma order men ingen mast, ingen fartgräns,
  bilden är bryggans (`Knowledge.bridge`) inom synfältet, inga egna utrop eller plottobservationer
  (`off.binoculars.*`); fälls när bryggan utryms. I ytläge gäller ingen fartgräns för masten.
  I utsikten med bemannad brygga och nere periskop byter ↓ till kikarens okular med bryggans levande bild
  ("KIKARE, bryggan", ← → byter föremål, ↑ tillbaka till panoramat); blickens sanna bäring delas
  (`SubApp.look_bearing`). Utryms bryggan blir dess sista bild
  `Knowledge.periscope` om den är nyare. Samma fartyg utan ändring (kurs < 15°, fart ≤ 3 kn) inom 5 min
  efter förra utropet: `off.periscope.again`. Hålläge > 60 s med ett hot i plottet: vakthavande föreslår
  `periskop ned` (var 3:e min).
  Land (`_observe_land`): samma strålar som bryggan (`seabed.shore_ranges`, ut till sikten, även på natten;
  landet är högre än horisonten, så ögonhöjden spelar ingen roll), mätta när masten hissas och var 30:e s,
  men bara i de riktningar okularet sett under hissningen. Avståndet ×(1 + σ) en gång per hissning, σ efter
  förstoringen (`measure.range_rel`). `off.periscope.land` (närmaste bäring och avstånd) när land syns efter
  10 min utan; landet töms vid varje ny hissning (`_new_raising`).
  Händelser (`_observe_events`, P1–P2 2026-11-19): plask, vattenpelare och träffar i okularet, samma regler
  som bryggan (`stations/lookout.visible_events`, delad): plask bara i dagsljus, explosioner på natten som
  blixt ut till 12 nm, och bara det som når över horisonten plus vågtopparna (`periscope.event_visible`,
  höjder `EVENT_HEIGHT_M`: plask 5 m, pelare 25 m, träff 60 m; vågor `WAVE_M` efter Beaufort). Ögat 1,5 m
  upp ser alltså ett plask på ~6 nm (färre i grov sjö) och en pelare på ~12 nm. Bäring och avstånd med
  förstoringen man mäter med; syns `EVENT_S` (6/10/60 s) i bilden och ritas i okularet (`_draw_event`,
  delad med bryggvyn). `off.periscope.column` (larm om skarpt, högst var 5:e min) och `off.periscope.hit`.
  Både bryggan och periskopet publicerar `EventSighted`; plottet skriver ett blyertsmärke där det syntes
  (✕ plask, ✱ pelare/träff, ○ övning).
- **Periskopbilden** (`sim/periscope.py`): `Knowledge.periscope` håller den senaste bilden.
  Upptäckt (`detectable`): ett fartyg under horisonten (masttoppen, `HEIGHTS`) syns aldrig; annars om dess
  skenbara höjd över horisonten × förstoringen är minst `DETECT_ARCMIN` (1,5′). Med sikten 10 nm (alla
  scenarier i dagsljus) syns stora fartyg i båda förstoringarna; låg tappar patrullbåten bortom ~7 nm och
  jagaren bortom ~12 nm (bara med längre sikt). Titten letar i hög ±4° och i låg ±16° (`_spots`). Synlig del (helt/överbyggnad/mastoppar) ur ögonhöjd (periskop 1,5 m, brygga 8 m)
  och `HEIGHTS`; kursbedömningens σ (`AOB_SIGMA`) följer synlig del, natt = bara lanternor (σ 25°).
  Vinkel på bogen `aob` + styrbord. Fartyg bär plottets beteckning, aldrig sanningens id.
  **Vad som finns ovanför ytan** (G3, 2026-12-22) avgörs på ett ställe för periskopet, bryggan och radarn:
  `periscope.above_water`, som frågar varje kontakt (`Vessel.shows_as`: grundare än 10 m, `ABOVE_WATER_M`) och de andra
  båtarna (`boats_in_view`). En Foxtrot visar hela båten i ytläge, bara snorkeln när den snorklar (`foxtrot_snorkel`) och
  annars ingenting. Bara master (`MAST_KINDS`: snorkeln, och en annan båts periskop och master) är smala: 2,5 m höga, tre
  gånger så stor vinkel för att synas (`MAST_ARCMIN` 4,5′) och aldrig bortom 4 nm (`MAST_SEEN_NM`, som jagarens utkik mot
  våra). I sjögång 3 blir det ~1,2 nm i svepet och ~3,5 nm i en titt mot bäringen; i sjögång 6 syns de inte. De för
  inga lanternor och syns på natten bara som siluett (`lookout.masts_show`). Radarn får ett svagt eko inom 2 nm;
  klassningen "svagt eko (radar)" är dålig, så att periskopet, bryggan och sonar rättar den.
  **Radarns klassning** (G4, 2026-12-22): "ytfartyg (radar)" är osäker, som sonars "ytfartyg": radarn vet att det är ett
  fartyg, inte vilket. Typen går före kvaliteten (`ContactTrack.improves`, `classified_type`): ett ord utan typ ersätter
  aldrig en typ, och en typ ersätter alltid ett ord utan. Annars ersätter den säkrare klassningen, och vid lika kvalitet är
  sonars "möjlig undervattenskontakt" mer än ett "ytfartyg" (torpedrummets fråga om egna båtar läser den). Samma regel för
  utkiken (`lookout.plot_type`), sonar och en återfunnen kontakt. Sonars goda "ytfartyg, stort …" och en transport eller
  tanker sedd i månljus stöder varandra: typen står kvar med god kvalitet, i vilken ordning de än kom
  (`ContactTrack.classified_with`). Likaså står "sovjetisk" kvar när sonar säger samma slag utan nationalitet ("trolig ubåt"
  om båten vi sett i månljus), så att torpedrummet frågar före ett skott mot en av våra. Siluetten i
  dagsljus ger typen med god kvalitet, i månljuset osäker, och ankarljusen räcker för "fartyg till ankars"; bara lanternor
  ändrar inget. Sonars "ytfartyg" efter radarn ger ingen rad, och "trolig jagare" ersätter inte en jagare vi sett: först
  sonars sista steg (säker) gör det. Radarn ändrar aldrig klassningen på ett känt spår, bara avståndet och bäringen.
  Rapporten säger "snorkeln från en ubåt" och plottet "ubåt på snorkeldjup": vems den är vet bara sonar.
  **Typen när bara lanternorna syns** (G3, `lookout.ship_type`): siluetten visar typen; annars står det plottet redan vet
  (`ContactTrack.known_type`): det utkiken sett tidigare (`seen_kind`, `seen_label`, ur bilderna), eller sonars klassning
  med sitt ord ("trolig jagare"). Vet ingen är det "okänt fartyg" och slaget `ship` (`UNKNOWN_SHIP`), i bilden, svepets
  tabell och datat som skickas till klienten. Ankarljusen visar att ett fartyg ligger till ankars. Förslaget att dyka för en
  jagare nära kommer på natten bara när vi vet att det är en jagare.
  Vyn i verkstaden (utsikten under ytan, `ui/lookout.py`; `ui/periscope_render.py`, `ui/periscope.py` `PeriscopePane`): 360°-remsa med fören i mitten, okular (32° i låg och 8° i
  hög förstoring, `POWER_FOV`; i hög stadimeterns strecksskala på siktlinjen och gradering varje grad; rubriken
  säger förstoringen; + och − byter i hålläge; kanten,
  vågkammarna och landet i braille, `draw_land` delas med bryggan);
  masten uppe (`StatusSnapshot.periscope`/`periscope_train`/`periscope_up_s`): okularet står mot
  periskopets bäring, ← → vrider 5° (`vrid periskop`, `Order.INSTRUMENT`: inte i loggboken), mellanslag
  förut, ↓ ned; nere: mot valt föremål (← →), ↑ `periskop upp`; natt bara lanternor, bild äldre än 60 s nedtonad.
  Klienten (`utsikt.ts`, M4.10–4.13) ritar samma bild som ytor i SVG, med osäkerheten som oskärpa och dis: se Utsikten i
  `docs/system/vyer.md`.
  **Fartygen i klienten** (G2, 2026-12-21; `web/client/src/vyer/siluett.ts`) är konturer ur egna modeller i Blender efter
  förebilder från 1962: `web/client/siluetter.json`, gjord av `web/siluetter/` (README där), alla typer i
  `docs/bilder/siluetter.png`. Samma längd, bredd, skrovhöjd och masthöjd som `PROFILES` och `HEIGHTS`, var 5:e grad från
  fören, kropp och master för sig. Klienten tar närmaste vinkel och drar ut den i sidled till bredden mellan grannarna, så
  att fartyget inte hoppar när det girar. Filen hämtas när spelets skärm öppnas (inte på startsidan); tills dess, eller om
  den saknas, ritas enkla block med samma mått. Röken kommer ur skorstenens läge, bogvågen från förstäven i vattenlinjen,
  och lanternorna sitter på masten, bryggans sida mot oss och aktern. Bortom horisonten står det som syns på den
  (`Siluett.sank`). En typ utan profil ritas inte.
  Spaningstrålaren och Foxtrot har sina mått i `web/client/src/siluettmatt.json` (verkstaden ritar dem inte). Klienten ritar
  slaget den får (`siluettTyp`); ett okänt fartyg (`ship`) har bara lanternor, placerade som på ett handelsfartyg.
  Verkstaden har kvar sina siluetter:
  Siluetterna i braille (`ui/silhouettes.py`, SB1–SB3 2026-11-19): varje fartygstyp är en profil i meter
  (skrov med språng och lutande förstäv, överbyggnader, skorstenar, master med rår; höjderna = `HEIGHTS`, testat),
  projicerad efter vinkeln på bogen (längden × |sin|, bredden × |cos|, fören åt höger på styrbordssidan) och
  skuren vid bildens avstånd där horisonten och vågtopparna skymmer (`hidden_height_m` + `WAVE_M`; vattenlinjen
  rör sig med tiden i grov sjö). Skalan är verklig (prickar per grad × vinkelstorleken), men masten är minst
  8 prickar hög i låg förstoring och från bryggan och 20 i hög och kikaren (`MIN_MAST_DOTS`, `MIN_MAST_DOTS_HIGH`): i verklig
  skala är en jagare på 2 nm 18 × 5 prickar i hög och 4 × 1 i låg, alltså nästan osynlig; nära fartyg är
  verkliga och växer med förstoringen. Bogvåg i skum efter bedömd fart (≥ 4 kn), rök ur ångarnas skorstenar
  i dagsljus. Horisontens streck viker undan för skrovet, siktet ligger kvar ovanpå (`put_dots`). Bara
  mastoppar: bara masterna ritas. Vattenpelaren (`column_dots`) stiger på 2 s, sprutar ut upptill och sjunker
  ihop till skum på 10 s, övningsladdning hälften så hög; i okularet och på bryggan.
  Där okularet inte varit under hissningen följer föremål med från bilden före i 10 min (`seen_t`,
  ritas nedtonade); i ett svep eller en titt räknas allt som setts som sett nu.
  Is: `ice.ice_view` (periskopet är en sensor) ger kant och vallar i 16 riktningar ut till 0,6 nm;
  kommer masten inte upp för isen publiceras `PeriscopeBlocked` och vyn säger det.
- **Väder, fiske och flyg i utkiken** (2026-11-25): i dimma (`weather.Showers`) är sikten dimmans (0,2–0,8 nm);
  periskopet säger det när det hissas ("Dimma, sikten cirka …"), bryggan när dimman kommer och lättar och när
  luckan öppnas (dimma eller regn). Fiskebåtarnas lampor syns 6 nm på natten (`fishing.lit_at_night`, inte i
  dimma). En helikopter (`helo.Helicopter`, kind aircraft, `helo`) ses som "Helikopter, hovrar" och ger ingen
  radarvarning.
