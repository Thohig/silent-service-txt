## 2026-12-24 – Havet stannar inte för en enda, och går att öppna efter ett fel

- **I spel:** en telefon på dåligt nät stannar inte längre havet för de andra (förut 2–11 sekunder åt gången), och en långsam telefon kastas
  inte ut så lätt. Ett hav som stängs av ett fel gång på gång öppnas ur kopian före: kaptenerna har kvar sina båtar och förlorar högst tiden
  sedan kopian, vanligen under en timme.
- **Var:** `server/utskick.py` (en sändkö per anslutning), `server/app.py`; `Area.fell`, `_go_back` och `_reconcile` i `server/omrade.py`,
  `server/sparande.py` (`fall.json`, arkivets `fallen`). `docs/SERVER.md`.
- **Mätt** (granskarens skript, lokal server, Clyde): fyra klienter som inte läser stannade havet 10,8 s, nu 1,1 s, som utan dem. Ett planterat
  fel stängde havet vid varje försök; nu går det vidare vid det tredje.
- **Prov:** `tests/test_utskick.py`, `tests/test_fel_som_bestar.py`.
- Kursförslaget i passen ber om en fart motorn gör (på smygmotorn nekades `fart 8` och båten låg kvar), och radion ber inte om en rapport med is på masterna.
