# Granskning av helheten (main `5fc7d149`)

Granskad 2026-12-24 av en molnsession, med lokala servrar och ingen ändring i spelet. Skripten står i `docs/granskning/skript/` och körs
från ett arbetsträd med main: `cd <main>; K114_KOD=$PWD .venv/bin/python <den här grenen>/docs/granskning/skript/<skript>.py …`. Klientens
(`klient_*.mjs`): `K114=<main med byggd web/client/dist> CHROMIUM=<webbläsaren> node …`. Varje fynd är kört minst två gånger om inget
annat står. "Vilande" betyder att följden är bevisad med ett planterat fel, men att inget riktigt fel som utlöser den hittades.

## Kort
- **Ingen order fäller ett hav.** Det som kan stänga eller stanna havet för alla i dag är en klient som inte tar emot (S1), och i
  ett hav som gått flera dygn sparandet (S10). S2–S4 gör
  ett annat fel värre än det behöver bli: rätta dem innan nästa hittas av spelarna.
- **Till utläggning 8, i den här ordningen:** S1, S2 och S4 (dörren), S9 (sidan om vad vi sparar), S5, S6, S7, S8 och gallringen i S10. Små och billiga: L2, L4 och
  nekad lagring i L9. Resten kan vänta till utläggning 9.
- **Epoken går runt** båda vägarna, med omstarter mitt i, till en ny värld.

## Fynden

### S1. En klient som inte tar emot stannar havet för alla (stort)
- **Spelaren märker:** havet och skärmen står still i 2–11 s åt gången för alla kaptener i havet.
- **Återskapa:** `langsam_klient.py clyde` (frö 3, två ärliga kaptener i `tid 5`, sedan en och fyra som gått in men inte läser).
  Mätt två gånger: längsta stillestånd 1,1 s utan den tysta, 4,0 s med en, 6,0 och 11,0 s med fyra.
- **Orsak:** `AreaProcess._read` (`server/omrade.py:1887`) skickar ramarna en i taget och väntar på varje
  (`await self.deliver`), ned till `Server._send` (`server/app.py:306`) som väntar upp till `SEND_TIMEOUT_S` = 2 s på en full
  mottagare. Under tiden läser lobbyn inget annat från havet, så allas sändningar väntar.
- **Rättelse:** en egen sändkö (en uppgift) per anslutning med ett tak i byte; är den full stängs den anslutningen.
- **Utläggning 8:** ja, om den hinner prövas; en telefon på dåligt nät räcker för att utlösa det.

### S2. Ett fel som består gör havet omöjligt att öppna (stort, vilande)
- **Spelaren märker:** "området stängdes" för alla kaptener i havet, varje gång de går in, tills någon lägger tillbaka en kopia för hand.
- **Återskapa:** `planterat_fel.py klockan` (nord3, frö 3; ett planterat fel, jag har inte hittat något i spelet som utlöser det).
- **Orsak:** när klockan faller (`server/omrade.py:1783`) sparas det trasiga läget över huvudfilen (`:1792`), och `Area._open`
  (`:441`) tar bara en äldre kopia när filen inte går att *läsa*.
- **Rättelse:** ett undantag i en båts `Game.tick` ska bara stanna den båten, och ett hav som fallit två gånger i rad inom
  någon spelminut ska öppnas ur kopian före.
- **Utläggning 8:** det andra ledet gärna: det är nätet under alla fel ingen hittat än.

### S3. Ett fel i ett privat rum stannar alla rum, tyst (stort, vilande)
- **Spelaren märker:** övningsduellen fryser utan besked för alla som spelar den, tills servern startas om. Haven går vidare.
- **Återskapa:** `planterat_fel.py rummet` (planterat fel efter 12 s: rummets tid står på 11 för alltid, inget i loggen).
- **Orsak:** `Server.clock` startas med `ensure_future` och ses aldrig efter (`server/app.py:1187`). Detsamma gäller `life_clock`
  (`:1188`), som skickar livstecknen och gallrar loggen.
- **Rättelse:** fånga per rum, skriv i loggen och stäng det rummet.
- **Utläggning 8:** nej, utläggning 9 räcker.

### S4. Ett hav som hänger stänger dörren till alla hav (stänger haven för den som vill in, vilande)
- **Spelaren märker:** de som redan är inne i de andra haven spelar vidare, men ingen kommer in någonstans: en ny kapten i ett friskt hav
  får "servern hann inte svara" efter en minut, den efter honom väntar längre än så, och den som bara laddar om sidan i det friska
  havet kommer inte tillbaka. Det går inte över av sig självt.
- **Återskapa:** `hangt_hav.py` (frö 6, nord3:s process stoppas med SIGSTOP) och `hangt_hav.py 80 tillbaka`. Norska havet gick hela
  tiden (längsta lucka 1,0 s); ny kapten dit: nej efter 60 s; Clyde: inget svar på 93 s; Norska havets egen kapten tillbaka: nej efter 60 s.
- **Orsak:** den som går in får först frågan om han har en båt i något annat hav (`Server._elsewhere`), och `Areas._ask`
  (`server/omrade.py`) håller lobbyns enda lås `_lock` medan den väntar upp till `ASK_TIMEOUT_S` = 60 s på svaret. Alla andra
  inträden köar på samma lås. En process som hänger dödas aldrig, fast lobbyn vet det (`AreaProcess.alive`, `ALIVE_S` 8 s).
- **Rättelse:** svara ur läget bredvid filen (`owners`) när `alive` är falskt, ett lås per hav i stället för ett för alla, och döda och
  öppna om en process som inte hörts på en minut.
- **Utläggning 8:** ja, minst det sista ledet.

### S10. Havet står still medan det sparas, längre för varje dygn (stort i ett hav som gått länge)
- **Spelaren märker:** i `tid 10` fryser havet och skärmen omkring 5 s var 35:e sekund på dygn 4,5, för alla i havet, och order som skrivs
  då väntar. I enkel takt sker det var femte minut. Ett nytt hav sparar på en tiondels sekund.
- **Återskapa:** `langt_hav.py hav=karibien dygn=4.6 rad=43200` ger filen (ungefär en timme), sedan `spartid.py fil=<filen> omrade=karibien
  process=80`: tystnader på 5,3 och 4,5 s i områdets egen process. Utan `process`: 3,2–5,3 s per sparning, sex gånger. I det långa provet växte
  tiden i alla tre haven: karibien 0,1 ⇒ 7,4 s (dygn 6, tre prov på maskinen samtidigt), clyde 0,05 ⇒ 3,7 s (dygn 3,5), nord3 0,3 ⇒ 2,4 s (dygn 6,5).
- **Orsak, två delar:** `Area.save` körs rakt i klockan (`server/omrade.py`, `clock` i `_run`), så ingenting annat går under tiden. Och
  filen växer för att `ContactTrack.prune` (`sim/knowledge.py:171`) bara anropas när spåret får en ny bäring (`:687`): ett tappat spår
  behåller sin sista timme för alltid. Av 30 MB text var 18 MB sådana bäringar (55 600 i 304 spår).
- **Rättelse:** gallra också de tappade spåren, till exempel när plottet räknar om. Med `spartid.py … gallra=1` försvann 50 300 bäringar, texten blev
  12 MB och sparandet 1,6–2,3 s. Resten är jämnt fördelat; näst störst är profilens och sonarvyns gamla pingar (`HeardEvent`, `HeardMark`, 4 MB).
  Därefter kan kodningen delas upp på flera varv av klockan, men då måste havet stå still eller kopieras under tiden.
- **Utläggning 8:** gallringen, ja: liten, men den rör `sim/` och behöver fingeravtrycket. Att dela upp sparandet: utläggning 9.

### L1. Tappat nät i ett fullt hav: ut till menyn i stället för tillbaka till båten (litet)
- **Spelaren märker:** alla åtta är inne, en byter nät. Klienten går in igen, får "området är fullt" och ger upp, fast båten är hans.
- **Återskapa:** `tappad_i_fullt_hav.py` (nord3, frö 5): med åtta inne "området är fullt" i minst 48 s, med sju "båten har redan en
  kapten", som klienten försöker igen på. Samma svar i `platserna.py`.
- **Orsak:** `Areas.enter` räknar `aboard` före frågan om vems båten är (`server/omrade.py:2112`), och "området är fullt" står bland
  `SLUTGILTIGA` i `web/client/src/anslutning.ts:32`.
- **Rättelse:** pröva inte taket för den som har en båt i havet; området säger då "båten har redan en kapten".
- **Utläggning 8:** gärna, det är en rad.

### L2. En siffra ur ett annat alfabet kopplar bort kaptenen (litet)
- **Spelaren märker:** `eld s-٣` (en arabisk siffra) ger "felaktigt meddelande", och han är ute i menyn. Bara han.
- **Återskapa:** `orderfuzz.py` (flera hav och lägen, `ValueError: invalid literal for int()`).
- **Orsak:** `\d` i orderna tar alla skrifters siffror, `desig` (`sim/orders.py:121`) bara 0–9, och `int("")` kastar.
- **Rättelse:** `[0-9]` i `desig`s motsvarighet i orderna, eller `NFKC` och samma teckenklass på båda ställena.
- **Utläggning 8:** gärna, en rad.

### S5. På botten före vilan, svävande efteråt (stort)
- **Spelaren märker:** han lägger båten på botten och loggar ut. Tillbaka säger starpom "Jag har flyttat båten 1,0 sjömil i kurs 045,
  undan från andra fartyg", fast det närmaste var 14 sjömil bort. Båten räknas som på botten men hänger på 169 m över 199 m vatten,
  och behåller skyddet mot aktiv sonar.
- **Återskapa:** `delar_vila.py fall=botten vila=1200 hav=karibien fro=3 skede=fred` (och `fro=1` i krig): ordern `botten`, 20 min vila.
- **Orsak:** `Sea._clear` (`sim/sea.py:251`) kräver vatten under kölen, så en båt på botten flyttas vid varje väckning; `wake`
  (`sim/sea.py:163`) nollställer inte `on_bottom`, och `sim/seabed.py:775` prövar då inte botten igen. Skälet i
  `stations/starpom.py:299` sägs också när bara djupet var orsaken.
- **Rättelse:** inget djupkrav när `on_bottom` är sant; måste båten flyttas för ett fartyg, nollställ `on_bottom`, `bottom_contact` och `settle`.
- **Utläggning 8:** ja.

### S6. "Bara fara" i hytten: kriget ringer inte (stort)
- **Spelaren märker:** med `direktiv ring fara` och tiden på 60× bryter kriget ut, och det blir en lampa och en lapp. Tiden går vidare
  i 60×. Efter avtalet avslår starpom kursen hem gång på gång om ett mål är valt i `tid till målet`.
- **Återskapa:** `delar_vandning.py lage=fara hav=karibien fro=1` (och `hav=norska fro=2`): takten är 60 efter 1 884 s i spelet, telefonen
  `lamp`. Avtalet: `delar_vandning.py till=avtal lage=målfara s=1500 fro=1` (och 2). I passen: `delar_passkrig.py`.
- **Orsak:** `ALWAYS_RINGS` (`sim/stations/directives.py:89`) har bara `time` och `window`; avslaget kommer ur `_steers_against`.
- **Rättelse:** vändpunkten (`WorldTheatre.urgent`) och hemkallelsen ringer alltid, och hemkallelsen avslutar `tid till målet`.
- **Utläggning 8:** ja.

### L3. Uppdraget räknas som löst när en annan båt sänkte målet (litet, nära stort)
- **Spelaren märker:** han har inte skjutit, men slutrapporten säger "konvoj 1: sänkt" (4 fartyg, 52 000 ton) bredvid "sänkt: 0", och de
  andra haven får veta att hans båt "löste ett uppdrag".
- **Återskapa:** `delar_kredit.py fro=1` (och 2), karibien i krig: B-130 sänker konvojen 12 sjömil från B-59.
- **Orsak:** `_judge_for` och `_resolve_for` (`sim/campaign.py:1247`, `:1295`) läser `v.sunk`, inte `mission["sunk_by"]`.
- **Rättelse:** "sänkt" bara med minst en egen träff, annars ett neutralt utfall utan nyhet; räkna bara egna ton. Utläggning 9.

### L4. "Oupptäckta" fast facit säger att vi hittades (litet)
- **Återskapa:** `delar_slutet.py fall=hem_funnen hav=norska fro=3 skede=kris` (och karibien frö 2 i fred): "…i undervattensläge
  oupptäckta", och raden under "En jagare fick eko på B-98 med sin sonar, på 1,2 sjömil".
- **Orsak:** texten i `sim/scenario/varld.py:254`; `PatrolGoal` (`sim/goals.py:374`) kräver bara att ingen har oss just då.
- **Rättelse:** stryk ordet; facit säger "Fienden fann er aldrig" när det är sant. En textändring, gärna i utläggning 8.

### L5. En kollision kallas "rammad", och tiden ute kallas "går hem" (litet)
- **Återskapa:** `delar_slutet.py fall=krock hav=clyde fro=1` (en trålare: orsaken "rammad", raden "kolliderade med en fiskebåt") och
  `fall=tid hav=clyde fro=1` ("Staben stryker båten ur sina planer" under rubriken "B-2 går hem").
- **Orsak:** `sim/ownship.py:656` och `STRUCK["kollision"]`, respektive `HEAD["patrol_end"]`, i `sim/facit.py`.
- **Rättelse:** "kollision" när ingen fiende rammade; rubriken "Patrulltiden är ute". Utläggning 9.

### L6. Rundturen går vidare när kriget bryter ut (litet)
- **Återskapa:** `delar_vandning.py hav=nord3 fro=3 lage=rundtur,manöverprov s=420 allt=1 n=60`: "Det är krig …", och 97 s senare "Ska vi gå
  vidare till sjökortet, kapten?".
- **Orsak:** `trouble` (`sim/stations/maneuver_trial.py:135`) känner inte till vändpunkten. **Rättelse:** räkna den dit. Utläggning 9.

### L7. Skottet före angreppet räknas som självförsvar (litet)
- **Återskapa:** `delar_tippning.py` (karibien frö 1) och `hav=norska fro=2`, raden "skottet FÖRE angreppet".
- **Orsak:** `_defence` (`sim/epok.py`) prövar `launch_t - hit <= DEFENCE_S`, som är sant också när skillnaden är negativ.
- **Rättelse:** `0 <= …`. Sällsynt: skott och angrepp inom samma steg (10 s). Utläggning 9.

### L8. Uppdragets tidsgräns löper under vilan (litet, kan vara meningen)
- **Återskapa:** `delar_kredit.py slag=foto skede=fred vila=22000 fro=2` (och 3): "missad" 30 s efter väckningen.
- **Orsak:** `sim/campaign.py:1291` räknar från `told_t`. **Rättelse:** skjut fram `told_t` med vilan, eller låt starpom säga det.

### S7. Förbindelsen dör tyst under en överfart, och ingen märker det (stort)
- **Spelaren märker:** "Starpom har befälet och ringer när vi är framme." Det ringer aldrig. Vanligt på telefon: skärmen släcks eller
  nätet byts under resan. En omladdning hjälper, men ingenting säger det.
- **Återskapa:** `klient_fryst_overfart.mjs overfart 110`: resan tog 20 s, och på 110 s (och 75 s vid omkörningen) kom ingen ny
  förbindelse, trots `online` och `visibilitychange`. Kontrollen `… havet`: tillbaka efter 4 s.
- **Orsak:** `web/client/src/anslutning.ts:444`: `hors` är falskt när `spel.overfart` är satt, så `vakta` och `vakna` gör inget, och
  servern skickar inget livstecken under resan (`Server._cross`).
- **Rättelse:** gå in igen när sidan vaknar under en överfart och när `resa_s` gått ut med marginal; helst livstecken också där.
- **Utläggning 8:** ja.

### S8. Världen började om under avbrottet, och skärmen säger det inte (stort)
- **Spelaren märker:** fliken står öppen när en ny version börjar en ny värld (det händer vid utläggningen). Loggen säger bara
  "Förbindelsen är tillbaka." Den gamla ordern och loggen står kvar, men båten, uppdraget och datumet är nya.
- **Återskapa:** `klient_ny_varld.mjs` (och `… telefon`): servern stoppas, `kod` i `varldslaget.json` sänks, servern startas. Hälsningen
  har `new_boat: true, epoch: 2, epoch_end: "driftsattning"`. Bild: `bilder/klient_ny_varld.png`.
- **Orsak:** `web/client/src/skarm.ts:388`: slutraden, `bytt` och ordern visas bara vid den första hälsningen (`if (forst)`).
- **Rättelse:** visa dem också när `new_boat` är sant eller epoken är en annan än förra hälsningens, och börja loggen om.
- **Utläggning 8:** ja, om utläggningen börjar om världen; annars vid nästa slut.

### L9. Klientens små fel
Alla omkörda av mig i Chromium mot den byggda klienten.
- **Lagringen nekad** (webbläsaren blockerar kakor): "K-114 laddar …" för alltid. `klient_lagring.mjs`; `main.ts:467` läser `localStorage` utan
  `try`. Rättelse: `try` till en tom förvaring; beskedet finns redan. Bra att ha med i utläggning 8, en rad.
- **Ja, Nej och "Be om fortare tid" förblir grå** om man trycker medan förbindelsen är nere. `klient_taktknapp.mjs`; `vyer/takt.ts`
  (`Taktrad`) spärrar vid klicket och ritar inte om med samma `nyckel`. Rättelse: nolla `nyckel` vid hälsningen.
- **Talet tiger i en ny värld**: en sort som redan lästs upp är tyst tills den nya klockan passerat den gamla (i provet sju dygn; larm hörs).
  `klient_talet_tiger.mjs` (klassen `Tal` direkt, inte avlyssnad); `tal.ts:85`, `t - forra[0]` blir negativt. Rättelse: töm `sagt` vid ny hälsning.
- **Varje vända till menyn lämnar en spelskärm i minnet**: 15 vändor ger 4,9 ⇒ 13,4 MB och 2 900 ⇒ 21 000 noder. `klient_minnet_i_menyn.mjs`
  `dator`; `dom.ts:38` (`vidUpplosning`) och `mobil/yta.ts` (`foljYtan`) tas aldrig bort. Rättelse: ta bort dem i `stoppa()`.
- **Loggen fylls när båten tagits i en annan flik**: en rad var åttonde sekund (9 på 48 s), så loggens 2 000 rader är borta efter drygt fyra
  timmar. `klient_loggen_fylls.mjs dator`. Rättelse: skriv om samma rad och glesa ut försöken.
- **Ett meddelande sidan inte kan läsa ger en ny anslutning i sekunden utan slut** (13 på 15 s). Kan hända efter en ny version med gammal
  flik. `klient_okand_klass.mjs`; `anslutning.ts:290` nollar `forsok` vid varje hälsning. Rättelse: nolla efter en läst sändning, och be
  spelaren ladda om sidan efter några försök.

### S9. Kaptenens egna ord blir kvar i arkivet (stort som löfte, osynligt i spelet)
- **Vad som händer:** `kurs mott <ord>` ger "Menade ni …?", och ordet ligger sedan kvar i havets fil, i kopiorna och i arkivet när världen är
  slut. Detsamma gäller en rätt skriven `kurs mot <ord>` per telefon till starpom. `docs/SERVER.md` § 3 och menysidan "Det servern
  sparar" lovar att det inte är så.
- **Återskapa:** `orden_blir_kvar.py` (en order, en sparning: ordet står kvar efter `without_text`) och `kunskap_text.py hav=karibien
  skede=kris frö=1` (och norska, krig, frö 2: 86 orderslag i sex lägen, bara de här blir kvar).
- **Orsak:** `sim/game.py:472` (`suggested_at` har ordern som nyckel) och `sim/stations/starpom.py:422` (`phone_orders`), och frågan själv
  medan den är obesvarad. `sparande.without_text` stryker bara journalen och `fel`.
- **Rättelse:** spara nyckeln och texten utan det fria ordet, som `Order.remembered` gör; låt `without_text` stryka fälten i de filer som
  finns; ett fall i `tests/test_spelarnas_text.py`.
- **Utläggning 8:** ja: det är sidan om vad vi sparar som inte stämmer.

### L10. "Patrullen slut" röjer en förlorad båt före staben (litet)
- **Spelaren märker:** de andra i havet ser "B-130: patrullen slut" sekunden efter att den förlorade kaptenen gått, men staben tiger i fyra
  timmar. Slut utan telegram betyder alltså förlorad.
- **Återskapa:** `kunskap_tyst.py karibien 1` (och `norska 2`). **Orsak:** `Seat.who` (`sim/net.py:183`), raden i `skarm.ts:554`.
- **Rättelse:** `borta` till de andra så länge båten är i `_unheard`. Utläggning 9.

### L11. Två sanna tal når kaptenen (litet, men bryter principen)
- **Aktiv sonar:** ekot lägger en linje på sjökortet i den sanna bäringen (37,0646°, sant 37,0646°) medan rapporten säger 036.
  `sim/stations/sonar_room.py:714` skickar `world.true_bearing` i `ContactDetected`. Rättelse: dra mätfelet först och använd det i båda.
- **Fotoförslaget:** "cirka 0,8 sjömil bort" är det sanna avståndet (0,804), när periskopet i samma svep mätte 0,94
  (`sim/stations/officer.py:818`). Rättelse: periskopets avstånd.
- **Återskapa:** `kunskap_exakt.py 1` (och 2), karibien i krig, order `aktiv` och `periskop`. Utläggning 9.

### L12. Full disk när havet börjar om fäller klockan (litet)
- **Spelaren märker:** står havet inför sin omstart och filen inte går att skriva stängs havet, utan slutraden, och nästa öppning är den
  senaste sparade stunden före slutet. Under spelet i övrigt gör en full disk inget.
- **Återskapa:** `full_disk_vid_omstart.py` (felet är planterat i skrivningen): "KLOCKAN FÖLL: OSError". Går disken att skriva igen är allt som förut.
- **Orsak:** `Area._restart` (`server/omrade.py:790`) anropar `self.save()` inne i `frame`, utanför det `try` som skyddar de andra.
- **Rättelse:** fånga felet där och börja om ändå. Utläggning 9.

### L13. Slutrapportens data bär den egna båtens id (obetydligt)
`war.tasks[].boat` är `OWN13` och liknande, bara den egna båtens, och visas inte i klienten (`sim/theatre.py:519`). Sågs i epokkörningen i
karibien, clyde och norska. Rättelse: ta bort fältet i `task_summary`.

### L14. En lång orimlig order kostar 15–20 ms (litet)
`CommandRegistry.guess` (`sim/orders.py:180`) letar med `difflib` utan tak på orden: 15 ms för den värsta raden på 200 tecken mot 0,08 ms
för en vanlig order (`dyra_order.py`). Med tio order i sekunden är det ungefär en femtedels kärna per anslutning, i havets process.
Rättelse: gissa bara på rader med få ord och tecken.

### L15. Dokumentation och död kod (litet)
- **Namn som inte finns:** `fail_grounding` (`docs/system/scenarier.md:94`), `ui/overview.py` (`docs/system/vyer.md:47`), `tests/test_massen.py`
  (`kalibrering/README.md:1929`).
- **Används ingenstans** (vulture, och en sökning efter varje namn): `BACKGROUND_NOISE_DB` (`sim/acoustics.py:14`), `CACHED` (`sim/remote.py:44`),
  `CLYDE_PLACE` (`scenario/clyde.py:29`), `HOLD_MAX_KN` (`stations/periscope.py:73`), `KN_MPS` (`collision.py:30`), `NORWEGIAN_SEA_PLACE`
  (`scenario/svansen.py:44`), `ORDER_TEXT` och `REACH_TEXT` (`stations/council.py:46`, `:90`), `SYNODIC_DAYS` (`sky.py:14`), `WAR_PLACE`
  (`scenario/krig.py:26`), `character` (`seabed.py:933`), `chart_hint` (`harbor.py:296`), `order_age_s` (`war.py:39`), `tide_now` och
  `fix_done_t` (`stations/navigation/station.py:534`, `:929`). Utläggning 9 eller senare.

## Vad som höll
1. **Orderna.** `orderfuzz.py`, 294 körningar och drygt 88 000 order ur registrets egna mönster, en fjärdedel felstavade: sexton lägen (centralen,
   hytten, starpom i befälet, avdelning 1, 4 och 5, tornet, larm i centralen och i hytten, rundturen, manöverprovet, på botten, i ytläge,
   överfarten, efter slutet, omladdat ur filen) i de fyra haven och båda passen, i fred, kris, krig och avtal. Klockan föll aldrig; det enda
   undantaget är L2. Övningsduellen med två kaptener: 900 order utan fel (`rumsfuzz.py`).
2. **Epoken.** `epoken.py`, en riktig lobby med alla fyra haven och slumpande kaptener. Avtalet: från dygn 6,3 till en ny värld, sex kaptener,
   omstart mitt i. Kriget: tippat av två kaptener, till krigsslutet och en ny värld, två gånger (fem och åtta kaptener), den ena med SIGTERM
   och SIGKILL mitt i kriget. Dygn, läge och världens nummer överlevde varje omstart, och alla hav bytte värld. Lobbyn låg på 65–101 MB.
3. **Delarna mot varandra.** Tippningen (ett skott, en salva eller en kärnladdning räcker aldrig ensam; två kaptener gör det), medbåtarna (skjuter
   inte utanför krig), krig och avtal inom 15 s i centralen, avdelning 1 och passen, en vilande båt får dem vid väckningen. Slutets text, orsak och facit
   stämde för tolv sätt att sluta utöver L3–L5. Platserna: åtta i ett hav, tolv i världen, en båt per spelare också med två hav på en gång
   (`platserna.py`). Överfarterna, passen på servern och omplaceringen: testerna med `--slow` på main är gröna.
4. **Kunskapen.** Cirka 36 speltimmar och 520 MB sändningar till fyra kaptener genomsökta: inga id:n på fiender eller andra båtar, inga
   nycklar eller frön, inga sanna lägen utöver L11. Menyns läge, hälsan och sju sorters felbesked rena.
5. **Sparfilerna.** 32 lägen sparade, lästa och körda 20 min till med samma order, två frön: 31 lika i rapporter och tillstånd; det
   sista är den öppna omröstningen, som ska strykas.
6. **Klienten.** Inträde, omladdning, två flikar, alla svar vid återanslutning, menyn i sju lägen, 1440×900 och 1920×1080, iPhone 13 stående och liggande, Pixel 7,
   ljust och mörkt: inga konsolfel och ingen sidledes överrinning. 2 400 sändningar i följd: minnet planar ut.
7. **Gränserna.** Många anslutningar, stora och trasiga meddelanden, fält av fel sort i första meddelandet (190 stycken), trasig http: alla
   nekades eller stängdes, och serverns logg fick inga undantag. Det som tog sig igenom är S1 och L14.
8. **Ett hav hela epoken i ett svep** (`langt_hav.py`, två kaptener och en medbåt, ingen omstart): karibien och nord3 till dygn 7,5, clyde till 3,5. Klockan
   föll aldrig. Minnet växer jämnt utan att skena: karibien 70 ⇒ 189 MB, nord3 72 ⇒ 123, clyde 120 ⇒ 261. Tiden per spelsekund följer antalet
   båtar och inte havets ålder (karibien 8–14 ms, nord3 2–3, clyde 15–46). Sändningarna ligger still kring 1 kB (clyde 1–3) per spelsekund
   och kapten. Sparfilen växer till 7,6 MB i karibien och 5,8 i nord3; det är tiden att spara den som blir ett fel (S10).

## Vad som inte är prövat
- **Clyde efter dygn 3,5 i ett svep.** Provet stoppades: det går långsamt med fyra båtar och hade tagit timmar till. Norska havet är inte mätt så.
- **S1 bakom den riktiga serverns proxy.** Den har egna buffertar, så stillestånden kan bli kortare eller komma senare där.
- **Firefox och WebKit** finns inte på maskinen. Telefonen är emulerad i Chromium: tangentbordet, ljudet och ett riktigt nätbyte är inte provade.
- **Epoken utan genvägar.** Avtalskörningen började på dygn 6,3 och krigen på dygn 0,9 och 1,2, kriget varade ett dygn i stället för sju,
  och väntetiderna och gränserna per adress var kortade.
- **Överfart och omplacering mitt i epokkörningen.** Med slumpade order blev det bara enstaka överfarter och ingen omröstning; de är prövade med
  testerna och var för sig.
- **Svansen, duellen, råken, frakten och inspelningen mot hytten och vilan** är prövade med order och sparning, men deras stationer är
  inte granskade för hur de möter varandra. Fiendens Mk 37 och en egen torped mot den egna båten i slutet är inte provade.
- **Gallringen efter 15 och 30 dygn** och `rensa-arkiv` med framflyttad klocka.
- **Död kod i TypeScript.**

## Egna val
- Haven startades med spelets egna klasser i en lokal server, med kortade väntetider där det står. Den riktiga servern och sidan är inte rörda.
- "Stort" är det som kaptenen inte kan ta sig ur eller tror fel om; "litet" är resten. S2–S4 är med trots att felet är planterat: de avgör vad
  nästa okända fel kostar.
- Skripten startar alltid en egen lokal server och tar ingen adress, eftersom repot är offentligt.
- Alla fynd är omkörda av mig efter att de hittats, på minst ett av de två frön som står vid dem; de andra kördes av hjälpgranskarna i samma session.
