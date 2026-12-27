## 2026-12-27 – En jagare får inte en annans beteckning (utläggning 20)

- **I spel:** sonar säger inte längre att det pingar "från S-4" när S-4 är borta och en annan pingar i samma bäring. En tappad kontakt behåller sin beteckning på pingarna i 15 minuter efter
  att maskinerna senast hördes ihop med en ping. Sedan säger sonar bara bäringen: "Aktiv sonar i bäring 004. Någon söker." Hör vi maskinerna på S-4 är en ping som inte är dess heller aldrig "från S-4".
- **Som förut:** pingaren är densamma för sonar när beteckningen släpps, så takten, jakten och råden går vidare och ingen "Någon söker" kommer för det. Hörs maskinerna igen är beteckningen tillbaka.
  Radion, som efteråt säger om de troligen kom för att vi sänt, vet ännu att en jagare som var känd före sändningen inte är ny, fast sonar inte längre säger vem det är. Det gäller hela jakten, också
  när pingarna saktat in, och en jagare som kommer långt in i jakten räknas inte som den som började den.
- **Orsaken:** varje ping i bäringen, vems den än var, förnyade de 15 minuterna. I Karibien i fred (frö 3) hade S-4 lämnat havet 25 minuter tidigare; i krig (frö 6) var S-3 samma fel.
- **Mätt** på samma frön före och efter: pingrapporter med fel beteckning 143 ⇒ 15 (120 spel, fem hav, kris och krig, ja-boten) och 339 ⇒ 59 (48 spel med en kapten som sänder ofta, krig). Förlorade båtar 0 ⇒ 0
  och 14 ⇒ 12 (slump: grenade spel skiljer inte). Alla 189 anfall larmade på samma sekund med båda reglerna. Priset är att sonar oftare inte säger vem det är, också när det förut blev rätt:
  ungefär var tredje pingrapport med beteckning (882 ⇒ 584 på 49 nya spel) har den inte längre. Fel kan den ännu bli inom de 15 minuterna (99 ⇒ 11 i samma spel).
- **Var:** `sim/stations/sonar_room.py` (`_forget_names`, `_on_sound`, `hunting_pingers`), `sim/sonar.py` (`holds`). Tester: `tests/test_utl20_pingens_namn.py`, `tests/test_pejlplatsen.py`. Siffrorna: `kalibrering/README.md`, Pingarens beteckning.
