# Uppdrag: patrullens loggbok (LB1–LB3; kaptenen, 2026-12-26: "lägg patrullens loggbok i kön efter 17", sedan ihopslagen med 17)

I dag bor loggen i webbsidan. Laddas den om kommer bara ordern och de senaste telegrammen tillbaka (`sim/telegrammen.py`, SM1), och när patrullen är
slut finns bara starpoms korta rapport och några händelser (`sim/logbook.py`, `sim/patrol_report.py`). Loggboken ska följa med båten och gå att läsa
som patrullens berättelse.

## LB1. Loggen kommer tillbaka
- Det besättningen rapporterat sparas med båten, så att loggen finns kvar efter en omladdad sida, en ny inloggning och en omstart av servern.
- Bara det rapporterade (`ReportDelivered`), aldrig sanningen eller dess id:n. **Inget som en kapten själv skrivit sparas**: en order sparas högst som
  sin tolkade form i spelets egna ord. Går det inte för en order utelämnas texten. `docs/SERVER.md` § 3 uppdateras.
- Med ett tak per båt, det viktiga kvar längst. Mät sparfilens storlek, tiden att spara och minnet med åtta båtar per hav, före och efter.
- Sparas på svenska och görs om vid gränsen (`net.Seat`). Efter en omladdning på engelska ska inga svenska rader synas.

## LB2. Patrullen som berättelse
- När patrullen är slut, också när båten förlorats, går den att läsa i slutrapporten dag för dag: vad ni hörde, vad ni gjorde, hur det gick.
- Ur det besättningen visste. Facit (`sim/facit.py`) står för sig, som i dag. I loggbokens vy och slutrapporten som finns: inga nya vyer, högst en ny order.

## LB3. Vägen runt
- Loggen följer med över till ett annat hav och genom passen (`pack` och `fit`), och börjar om med en ny båt. En inbjuden kamrat ser bara sin egen båts logg.
- Äldre sparfiler läses utan loggbok och utan fel: standardvärde eller migrering, aldrig en ny `EPOCH`.
- Båda språken, dator och telefon.

## Klart
Tester för sparandet, omladdningen, överfarten och språken, `kalibrering/sparprov.py` mot det utlagda, oförändrat fingeravtryck för spelet, dokumenten och
loggpost som fil. Raden om loggboken i `docs/TODO.md` stryks. Granskas av någon annan än byggaren. Läggs ut med utläggning 17 (kaptenen, samma kväll: "slå ihop 18 med 17").
