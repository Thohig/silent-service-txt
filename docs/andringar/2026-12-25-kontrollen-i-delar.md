## 2026-12-25 – Kalibreringskontrollen på sex jobb i stället för ett

- **I spel:** ingenting. Kontrollen före en utläggning tog en timme i Actions, och testsviten bredvid 20 minuter, så utläggningen väntade på den.
- **Var:** `kalibrering/kontroll.py` (`parts` delar spelen efter väntad längd ur baslinjen, `merge` slår ihop dem), `matning_ci.py kontroll [delar=6]`
  och `matning.yml` (samma jobb som de andra mätningarna, eget jobb borta). Saknas ett spel, eller finns ett två gånger, ger `ihop` inget omdöme
  (felkod 2). Söndagarnas `kalibrering.yml` är som förut, ett jobb.
- **Provat:** samma siffror i tre delar som i en körning (`tests/test_kontroll_delar.py` och tre korta scenarier).
