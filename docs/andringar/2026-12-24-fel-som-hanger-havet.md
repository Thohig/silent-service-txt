## 2026-12-24 – Ett fel som hänger havet ger också en äldre kopia

- **I spel:** ett fel i havets fil som fick klockan att stanna, i stället för att falla, gjorde havet ospelbart: det öppnades ur samma fil och
  hängde igen, varje gång. Nu öppnas det efter andra gången ur kopian från före felet, som när klockan faller. Kaptenerna förlorar
  högst tiden sedan kopian (en i timmen).
- **Var:** `server/omrade.py`: `AreaProcess._note_hang`, `next_fall`, `Area._go_back` (en fil som hänger vid inläsningen läses inte igen). En långsam
  dator eller ett viloläge räknas inte (`_slow`), och en enda långsam inläsning läggs aldrig ihop med ett fall i klockan (`hangt` räknas för sig). `docs/SERVER.md` § 3. Test: `tests/test_fel_som_bestar.py`, `tests/test_hangt_hav.py`.
- **Mätt** (planterad slinga i en riktig server, nord3): förut hängde havet vid samma sekund varje gång; nu två gånger, och sedan går det ur
  kopian.
