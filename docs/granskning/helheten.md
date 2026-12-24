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
