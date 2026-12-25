## 2026-12-25 – Radion föreslår att gå upp och lyssna när vi kan ha missat att det blivit krig (UT10 punkt 2)

- **I spel:** kriget sägs genast för den som har antennen eller flytkabeln uppe. Den som jagats ned hör det först vid en sambandstid han hinner med. Nu föreslår radion
  antenndjup när faran är över, och säger varför: "De har skjutit skarpt på oss, och staben har inte sagt att det är krig: läget kan ha ändrats utan att vi hört det", eller
  "Vi missade sambandstiden kl 12:20, och läget i krisen kan ha ändrats sedan dess". Kommer inget nytt säger han det och föreslår det gamla djupet igen.
- **Vad han vet:** bara det båten själv märkt. Orden är desamma vare sig kriget kommit eller inte.
- **Inget tjat, ingen fara:** en gång per skäl, inte igen efter ett nej. Aldrig under jakt eller med ett örlogsfartyg eller flyg nära, och först efter fem lugna minuter. Inte strax
  före en sambandstid, inte i passen och inte under isen. Gäller bara i världens hav.
- **Var:** `sim/stations/radio/listen.py` (`ListenMixin`), fraserna `radio.suggest.listen` och `radio.listened`. Nya fält har klassvärden: ingen migrering.
- **Mätningen** (tre ja-kaptener per hav, 2,5 h före utbrottet och 3 h efter, samma frön före och efter, bestämda i förväg):

  | | okunniga 3 h efter | hörde det först efter 90 min | median | förlorade | jagade efter utbrottet |
  |---|---|---|---|---|---|
  | kravets 12 båtar, före | 0 | 4 | 22 min | 0 | 499 min |
  | kravets 12 båtar, efter | 0 | 2 | 21 min | 0 | 507 min |
  | 48 båtar till (frön 11–14), före | 3 | 9 | 13 min | 1 | 2 279 min |
  | 48 båtar till, efter | 2 | 8 | 10 min | 1 | 2 253 min |

  Kravet (färre än 4 av 12 okunniga, inte fler förlorade) är uppfyllt, men **det var det redan före ändringen**: UT7 mätte 4 av 12, och ändringarna
  sedan dess hade tagit det till 0. Rådet självt gör alltså en liten skillnad: det gavs 18 gånger på 60 båtar, fjorton båtar hörde kriget tidigare och fyra senare (den som gått
  upp på rådet kan ligga djupt när kriget kommer). De som ändå inget hört var jagade eller hade ett örlogsfartyg nära nästan hela tiden, och då ska ingen gå upp.
- **Tester:** `tests/test_lyssna.py`.
