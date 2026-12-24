## 2026-12-24 – Inträdet, krisen, stridslarmet och medbåtarna ihop

- **Staben och slutet:** har er båt nyss slutat i ett litet hav skickar staben er aldrig dit, menyn och ordern säger varför, och i de stora haven går
  den nya båten in minst 30 nm därifrån. Ingen blir utelåst: är det havet det enda med plats är det öppet. Beskedet, det stängda havet och platsen
  att undvika följer med när båten flyttas till en annan webbläsare.
- **Medbåtarna är aldrig kaptener:** de står varken bland nyheterna om kamraterna eller i världens slutrapport, räknas inte i stabens val av hav eller i
  takten för flera båtar, och i facit står "(under stabens befäl)". Har en spelares båt fått en förlorad medbåts namn säger staben inte att den
  tystnat, och tvärtom.
- **Var:** `Server._shut`, `_closed_until` och `_lost`, `stangdaHav` i `meny.ts`, `ComradesMixin` (`_staff_after`), `_staff_boats_message`,
  `Tempo._cap`. Ett test per söm: `tests/test_somnar.py`.
- **Mätt:** fingeravtrycket mot version 6: bara stridslarmet flyttar scenarierna. Sparfilerna från version 6 går att läsa (`sparprov.py`).
