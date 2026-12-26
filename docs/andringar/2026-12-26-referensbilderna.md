## 2026-12-26 – Klientens referensbilder kommer bara från GitHub (RB1)

- **I spel:** inget ändrat.
- **Förut** fanns två uppsättningar av de 72 referensbilderna, en från Macen och en från Linux, och båda skulle göras om vid varje ändring av utseendet. Nu finns bara de från
  Linux, `web/client/bilder/referens/linux/`. Varje bild som togs bort har sin motsvarighet där.
- **Jämförelsen går bara i GitHub Actions** (`uv run python tests/ci.py bilder=1`). `npm run bilder` och `npm run bilder:uppdatera` på en egen dator säger det och hur nya bilder
  hämtas; de gör inga bilder och faller inte. `tests/valj.py` påminner i stället för att köra den.
- **Nya bilder:** artefakten `bilder` har nu också bilderna som flyttat, inte bara de som saknades. `tests/ci.py` lägger båda slagen i `web/client/bilder-ci/nya/` med referensens
  namn, färdiga att se igenom och kopiera.
- **En bild utan referens fäller jobbet.** Förut skrevs den och jobbet blev grönt, fast vyn inte jämförts med något. `tests/valj.py` säger på sista raden när bilderna inte är
  jämförda, och slutprovet för en utläggning körs med `alla=1 bilder=1` (`docs/ARBETSSATT.md`).
- **Var:** `web/client/bilder.mjs` (ny), `playwright.bilder.config.ts`, `tests/ci.py` (`fetch_images`), `tests/valj.py`, `.github/workflows/tester.yml`; beskrivet i `web/README.md`
  (Bildjämförelsen). Tester: `web/client/test/bilder.test.ts`, `tests/test_ci_rapport.py`, `tests/test_valj.py`.
