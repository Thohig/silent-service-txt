## 2026-12-25 – Fler anfallsuppdrag i krig

- **I spel:** i krig ger staben oftare ordern att anfalla en konvoj i Karibien och Norska havet. Den som går in får som förut något annat först, sedan är ett
  anfall på tur, och därefter vart fjärde uppdrag. Når båten ingen av kalenderns konvojer läggs en ut runt henne, som mest ett upplägg var tredje timme.
  Aldrig två anfall i rad om något annat går att ge, och aldrig till en båt vars torpeder eller skrov tar henne hem. En kapten som var i havet när kriget bröt ut kan
  få anfallet som nästa uppdrag.
- **Inget anfall som inte går att hinna:** har båten missat sambandstillfället och staben inte längre vet var den är (mer än 5 nm osäkert) dras ett
  ohört anfall tillbaka, för konvojen kan redan vara förbi. Något nytt anfall kommer inte förrän båten hört staben igen. De sista två
  timmarna före hemkallelsen får ingen ett anfall på tur. Begär kaptenen själv ett anfall prövas det som förut.
- **Oförändrat:** i fred och kris inget anfall. Clyde och Barents har ingen konvoj och får inget anfallsuppdrag, som förut. Medbåtarna får bara det som
  blir över ur kalendern. Vapnen är fortfarande kaptenens sak. Äldre sparfiler går att läsa (ett nytt fält med standardvärde).
- **Mätt** (hela pass på 9 h i krig, frön 1–6 i de två haven, före ⇒ efter, 36 spel var): anfall 8 av 96 uppdrag ⇒ 20 av 96 (8 ⇒ 21 %). Ja-boten 0 av 29 ⇒ 4 av 30,
  verktygsboten 4 av 35 ⇒ 7 av 32, starpom i befälet 4 av 32 ⇒ 9 av 34. Två anfall i rad 1 ⇒ 0. Tiden som jagad: ja 32 ⇒ 29 %,
  verktyg 45 ⇒ 43 %, starpom 17 ⇒ 18 %. Tiden i luckor över 30 min: ja 27 ⇒ 29 %, verktyg 13 ⇒ 14 %, starpom 39 ⇒ 42 %.
- **Valda men inte hörda:** staben valde 33 anfall, och 20 nådde båten. Resten missades vid sambandstillfället eller valdes sist i passet. Konvojen
  som lagts ut går då kvar i havet.
- **Förlusterna är inte mätta för en kapten som skjuter:** botarna här förlorade 1 ⇒ 0 båtar, men de genomförde inget anfall, så talet säger inget om
  risken och är inget skäl för hur stark eskorten är. Granskningens grova bot som går in för att skjuta (24 försök, 16 sköt) förlorade 2 båtar, båda i Karibien. Eskorten
  och andelen ska inte ändras förrän en skjutande bot mätts i Actions, minst 50 anfall per hav.
- **Var:** `sim/uppdrag.py` (`_attack_turn`, `_attack_task`, `ATTACK_FIRST`, `ATTACK_EVERY`, `ATTACK_LEFT_S`), `sim/campaign.py` (`_staff`, `Assignment.unheard`), mätningen `kalibrering/anfall_i_krig.py`. **Tester:** `tests/test_uppdrag.py`.
