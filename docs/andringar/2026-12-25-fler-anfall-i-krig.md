## 2026-12-25 – Fler anfallsuppdrag i krig

- **I spel:** i krig ger staben oftare ordern att anfalla en konvoj i Karibien och Norska havet. Den som går in får som förut något annat först, sedan är ett
  anfall på tur, och därefter vart fjärde uppdrag. Når båten ingen av kalenderns konvojer läggs en ut runt henne, som mest ett upplägg var tredje timme.
  Aldrig två anfall i rad om något annat går att ge, och aldrig till en båt vars torpeder eller skrov tar henne hem. En kapten som var i havet när kriget bröt ut kan
  få anfallet som nästa uppdrag.
- **Oförändrat:** i fred och kris inget anfall. Clyde och Barents har ingen konvoj och får inget anfallsuppdrag, som förut. Medbåtarna får bara det som
  blir över ur kalendern. Vapnen är fortfarande kaptenens sak. Sparfilerna är oförändrade.
- **Mätt** (hela pass på 9 h i krig, frön 1–6 i de två haven, före ⇒ efter, 36 spel var): anfall 8 av 96 uppdrag ⇒ 24 av 99 (8 ⇒ 24 %). Ja-boten 0 av 29 ⇒ 5 av 31,
  verktygsboten 4 av 35 ⇒ 9 av 34, starpom i befälet 4 av 32 ⇒ 10 av 34. Två anfall i rad 1 ⇒ 0. Förlorade båtar 1 ⇒ 0. Tiden som jagad: ja 32 ⇒ 30 %,
  verktyg 45 ⇒ 47 %, starpom 17 ⇒ 18 %. Tiden i luckor över 30 min: ja 27 ⇒ 28 %, verktyg 13 ⇒ 12 %, starpom 39 ⇒ 42 %.
- **Det mätningen inte säger:** inget av anfallen blev genomfört, varken före eller efter. Ja-boten och starpom skjuter aldrig, och verktygsboten jagas eller tappar
  konvojen. Med ordern direkt vid starten (verktygsboten och botkaptenen, 32 försök) kom båten inom 4 sjömil i 21, men bara tre torpeder sköts och inget sänktes.
  Vad det kostar en kapten som verkligen skjuter är alltså inte mätt.
- **Var:** `sim/uppdrag.py` (`_attack_turn`, `_attack_task`, `ATTACK_FIRST`, `ATTACK_EVERY`), mätningen `kalibrering/anfall_i_krig.py`. **Tester:** `tests/test_uppdrag.py`.
