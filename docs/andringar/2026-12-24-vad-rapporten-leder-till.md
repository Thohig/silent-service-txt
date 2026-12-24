## 2026-12-24 – Vad rapporten leder till: en annan båt skickas, och staben ber om bekräftelse

- **I spel:** rapporterar ni en konvoj, ett transportfartyg, en jagare eller en främmande ubåt med god lösning skickar staben en annan båt dit, en kamrat
  utan uppdrag eller en medbåt. Ni får genast veta vilken, och sedan hur det gick: båtens egen rapport om målet, en sänkning, eller att den inte
  fann det. Når ingen dit och är ni lediga får ni målet själva. Är lösningen osäker ber staben er bekräfta den inom en timme, och svaret avgör:
  målet blir er nästa uppgift, en annan båt skickas, eller ingen.
- **Regler:** högst en följd per rapport. Ingen tas från ett uppdrag han har. Staben räknar bara på det som rapporterats, så en felaktig rapport skickar båten fel,
  och den säger aldrig att en båt är förlorad. Den som är jagad eller har order att tiga får ingen fråga, och får båten en sådan order
  medan frågan är öppen faller den. Inga nya order och inga nya vyer.
- **Rättat på vägen:** konvojens kurs och fart i den sända rapporten var hastighetens öst- och norddel ("BASKURS 353, -13 KNOP"). Det gäller också
  det kamraterna fick vidare av staben.
- **Efter granskningen:** en god rapport om samma mål, från vilken kapten som helst, avgör en öppen fråga, och samma kontakt ger ingen fråga två gånger.
  Två lediga kaptener får inte varandras mål. En sänkning någon annanstans räknas inte som det rapporterade målet. Posten på en ubåts väg slutar med
  "FANN INTE" i stället för "HAR INTE SVARAT". Tankfartyg som klassats till slut räknas nu, också i det kamraterna får veta (tabellen sökte "tanker").
- **Var:** `sim/svaret.py` (`AnswerMixin`), `sim/foljder.py` (regeln, delad av alla delar), `stations/radio/confirm.py`, `Task.origin`,
  `RadioMessage.confirm`. Huvudstabens egen "FÖLJ KONVOJEN" gäller nu bara scenarierna.
- **Mätt** (ja-boten, fyra hav, fred, kris och krig, frön 1–8, ensam och med tre medbåtar, 1529 h i speltid): 81 rapporter, 67 med något staben
  kan vilja veta mer om, 21 av dem (31 %) fick en följd, alla sagda inom en timme; förut ingen. Alla kom i Karibien och Norska havet: i Clyde bar
  rapporterna för gamla lösningar och i Barents var kaptenen ensam under isen. Ordertakten står still (579 ⇒ 581 uppgifter, dötiden som förut).
- **Svagheten:** följderna slutar sällan väl. Ingen av de 15 frågorna besvarades av ja-boten (den jagades eller hörde inget nytt), och ingen av de
  fem skickade båtarna fann målet. Med sanna rapporter om riktiga fartyg fann medbåten målet i 1 av 14: hon går i 8 knop mot jagare i 15, och
  jagas ofta bort när hon hittat dem. Siffrorna i `kalibrering/README.md`, Vad rapporterna leder till.
- **Tester:** `tests/test_svaret.py`. Mätningen: `kalibrering/rapporterna.py`, i `varld.py takt … medbatar=0,3`, och `kalibrering/rapportens_vag.py`.
