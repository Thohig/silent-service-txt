## 2026-12-25 – Rapporten till staben väntar tills det varit lugnt i tio minuter efter en jakt (UT10 punkt 3)

- **I spel:** radion föreslår inte längre periskopdjup för rapporten om ett fartyg några minuter efter att vi skakat av dem, för att strax avbrytas av vakthavande. Efter jakt, stark radar
  eller flyg nära ska det ha varit lugnt i tio minuter (förut tre; efter en jakt i praktiken fem). Har staben frågat efter en bekräftelse med ett klockslag gäller klockslaget. Pingar håller den
  inte, som förut. Bara i världens hav: scenarierna är oförändrade.
- **Var:** `REPORT_CALM_S` i `sim/advice.py`, vald i `Game.advice_wait`. Ingen migrering.
- **Mätningen** (Karibien krig och kris, Norska havet krig och kris, Clyde krig, frön 201–212, ja-kapten, 4 h, bestämt i förväg; samma 60 spel före och efter):

  | | förlorade | tid som jagad | råd om rapporten | sända rapporter med kontakter |
  |---|---|---|---|---|
  | före | 0 | 4 616 min | 39 | 17 |
  | efter | 0 | 4 613 min | 35 | 17 |

  Kravet (inte fler förlorade, mindre tid som jagad) är uppfyllt till bokstaven, men **vinsten är tre minuter i ett enda spel och går inte att skilja från slump**. Bara två av 60 spel ändrades:
  före gavs fem råd i dem, och efter vart och ett togs vi ned igen inom tre minuter utan att ha hunnit sända; nu gavs ett. Ingen rapport gick förlorad.
  Därför är ändringen kvar.
- **Tester:** `tests/test_advice.py`.
