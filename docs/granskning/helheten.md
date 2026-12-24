# Granskning av helheten (main `5fc7d149`)

**Pågår.** Fynden skrivs in när de är bekräftade två gånger. Skripten står i `docs/granskning/skript/`; de körs från ett
arbetsträd med koden som ska prövas: `cd <trädet>; K114_KOD=$PWD .venv/bin/python <den här grenen>/docs/granskning/skript/<skript>.py`.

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
- **Utläggning 8:** nej.
