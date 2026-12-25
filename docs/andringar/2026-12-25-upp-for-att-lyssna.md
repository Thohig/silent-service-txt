## 2026-12-25 – Radion föreslår att gå upp och lyssna när vi kan ha missat att det blivit krig (UT10 punkt 2)

- **I spel:** kriget sägs genast för den som har antennen eller flytkabeln uppe. Den som jagats ned hör det först vid en sambandstid han hinner med. Nu föreslår radion
  antenndjup när faran är över, och säger varför: "De har skjutit skarpt på oss, och staben har inte sagt att det är krig: läget kan ha ändrats utan att vi hört det", eller
  "Vi missade sambandstiden kl 12:20, och läget i krisen kan ha ändrats sedan dess". Har staben inte sagt något nytt än säger han det och föreslår det gamla djupet igen, om rådet följdes, och aldrig mitt i Kennedys tal.
- **Vad han vet:** bara det båten själv märkt. Orden är desamma vare sig kriget kommit eller inte.
- **Inget tjat, ingen fara:** en gång per skäl, inte igen efter ett nej, och samma skott är ett skäl bara en gång. Aldrig under jakt eller med ett örlogsfartyg eller flyg nära, och först efter fem lugna minuter. Inte strax
  före en sambandstid, inte i passen. I ett hav med is bara i öppet vatten som varat en halvtimme, eller när vi ligger stilla under det. Gäller bara i världens hav.
- **Var:** `sim/stations/radio/listen.py` (`ListenMixin`), fraserna `radio.suggest.listen` och `radio.listened`. Nya fält har klassvärden: ingen migrering.
- **Mätningen** (tre ja-kaptener per hav, 2,5 h före utbrottet och 3 h efter, samma frön före och efter, bestämda i förväg; omräknad på slutkoden efter granskningen, med granskarens
  nya frön till):

  | | okunniga 3 h efter | hörde det efter mer än 90 min | median | förlorade | jagade efter utbrottet | råd |
  |---|---|---|---|---|---|---|
  | kravets 12 båtar, före | 0 | 4 | 22 min | 0 | 499 min | |
  | kravets 12 båtar, efter | 0 | 2 | 22 min | 0 | 507 min | 3 |
  | 48 båtar till (alla fyra haven, frön 11–14), före | 3 | 6 | 8 min | 1 | 2 279 min | |
  | 48 båtar till, efter | 2 | 6 | 10 min | 1 | 2 253 min | 10 |
  | 27 båtar till (Karibien, Norska havet, Barents, frön 21–23), före | 4 | 6 | 9 min | 0 | 1 378 min | |
  | 27 båtar till, efter | 4 | 5 | 9 min | 0 | 1 393 min | 6 |

  Kravet (färre än 4 av 12 okunniga, inte fler förlorade) är uppfyllt, men **det var det redan före ändringen**: UT7 mätte 4 av 12, och ändringarna sedan dess hade tagit det till 0.
  Rådet gör en liten skillnad för helheten: femton båtar hörde kriget tidigare och fyra senare, eller inte alls inom tre timmar (den som gått upp på rådet kan ligga djupt när
  kriget kommer). De som ändå inget hört var oftast jagade eller hade ett örlogsfartyg nära, och då ska ingen gå upp.
- **Isen:** i den första versionen bröt isen vägen upp i 10 av 12 råd i Barents, för rådet kom under en råk som båten gled förbi. Nu gavs 3 råd på samma frön, och alla tre hann lyssna.
- **Efter slutgranskningen:** kamratens övningstorped i övningsduellen gav "De har skjutit skarpt på oss" i fred, både efter en träff och efter en miss; nu räknas den inte. Laddningar räknas bara
  när sonar med minst god säkerhet bedömt dem som skarpa. Från ungefär 60 meter kom aldrig rådet ned igen efter lyssnandet, och båten blev kvar på antenndjup, också med starpom i befälet: nu väntar
  radion de två minuterna och föreslår det gamla djupet. Är nästa sambandstid inom en kvart säger han att vi ligger kvar till den, i stället för ned och genast upp igen, och föreslår djupet efteråt.
  Mätningen ovan är gjord före de här rättelserna.
- **Tester:** `tests/test_lyssna.py`.
