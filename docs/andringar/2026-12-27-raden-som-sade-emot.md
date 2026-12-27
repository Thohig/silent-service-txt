## 2026-12-27 – Råden som sade emot varandra

Fem fall där besättningen bad om en sak och strax efter om motsatsen är borta, alla bara i världens hav:

- **Under isen** bad radion om periskopdjup när båten gick förbi en öppning, och tjugo sekunder senare kom masterna inte upp. Nu räknas en öppning man bara passerar som is: radion ber om
  vägen till en råk eller väntar, och går båten just då under en öppning föreslår den att stoppa där. Den som ligger stilla under öppningen får rådet som förut.
- **I råken** bad navigatören om ytläge, och i nästa sekund radion om djup 40 för flytkabeln. Radion väntar nu två minuter på kaptenens svar: där uppe hörs staben också. Detsamma gäller
  radions råd om att gå upp och lyssna efter en missad sambandstid: det tog navigatörens råd från kaptenen, och båten gick ned igen och tappade råken.
- **Fraktfartyget:** när sonar lyssnat klart akterut bad den om den gamla farten, och två minuter senare gav vakthavande kursen till fartyget i fem knop. Nu säger sonar bara att det är tomt.
  Hinner vi inte ikapp fartyget ber sonar om fem knop, inte om den gamla farten.
- **Plottets ben** får fem minuter innan kursen till fraktfartyget kommer.
- **Svansen:** "35 minuter, och ingen ubåt hörd" kunde komma fem minuter efter att den hörts, med en gir tillbaka mot den. Minuterna räknas nu från när den senast hördes, och det är det
  vakthavande säger. Giren går inte åt det hållet.

Mätt på 230 spel före och efter: lika många förlorade båtar (2), och lika många lösta uppdrag så när som på slumpen (`kalibrering/README.md`, Råd som säger emot varandra). Provkörarens regler skiljer nu
en ny öppning, och vägen vidare när masterna varit uppe, från ett råd som vänds. De äldre fynd som är rättade eller inte gick att återskapa är strukna i `docs/TODO.md`; de som bara
finns på ett frö står kvar orörda.
`sim/stations/navigation/ice.py` (`ice_passing`, `up_asked`), `radio/sending.py` (`_masts_shut`), `radio/listen.py`, `radio/station.py`, `baffles.py`, `freighter.py`, `tail.py`, `kalibrering/orakel.py`, `tests/test_utl18_raden.py`.
