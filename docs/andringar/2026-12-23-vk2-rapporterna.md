## 2026-12-23 – VK2: rapporterna ur Actions kommer med git

- **I spel:** ingenting. För den som bygger: en molnsession når inte artefakterna i GitHub Actions, och fick förut inga mätrapporter.
- **Mätningarna** (`matning_ci.py`) och **testerna** (`tests/ci.py`) lägger rapporten som en commit överst på sin egen gren (`matning/…`, `test/…`) och
  skriver den i loggen. Startaren hämtar den med git; artefakten är reserven. Aldrig på main eller någon annan gren.
- **De fallna testerna** kommer kort: jobben, testernas namn och slutet av loggen (jobbet `rapport` i `tester.yml`).
- **`kontroll.py` i Actions** på det egna arbetsträdet: `matning_ci.py kontroll [scenarier=…] [frön=N]`.
- **`behåll=1`** låter grenen ligga kvar, och `matning_ci.py hämta <namn>` tar rapporten senare.
- **Rättat:** `passet.py` läste ett jobbs `frö=9` som fröna 1–9, så i Actions räknades låga frön flera gånger. Siffrorna för passen som mätts i Actions
  är vägda mot de låga fröna (`docs/TODO.md`).
- **Var:** `kalibrering/ci_rapport.py` (ny), `matning.yml`, `tester.yml`, `kalibrering.yml`. **Tester:** `tests/test_ci_rapport.py`.
- **Provat:** en mätning av passen och en kontroll, startade och hämtade från molnet.
