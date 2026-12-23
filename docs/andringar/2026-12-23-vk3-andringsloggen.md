## 2026-12-23 – VK3: ändringsloggen i småfiler

- **I spel:** ingenting. Varje steg är en egen fil i `docs/andringar/`, och `docs/andringar/bygg.py` bygger in dem överst i `docs/ANDRINGAR.md`.
- **Ingen krock:** en gren lägger till sin fil och rör inte loggen. Den som slår ihop bygger. Provet i `tests/test_andringar.py` slår ihop två
  grenar med riktig git: småfilerna krockar inte, två poster överst i loggen (som förut) gör det.
- **Testet vaktar** att det byggda är precis vad filerna säger. En post som väntar på hopslagningen är tillåten på en gren men inte i en pull request
  mot main. En post skriven för hand kastas aldrig: skriptet säger att den ska in i en fil.
- **De äldre posterna** (354) står kvar som de var.
- **Var:** `docs/andringar/bygg.py`, `.gitattributes`, `tests/valj.py`, `CLAUDE.md`.
