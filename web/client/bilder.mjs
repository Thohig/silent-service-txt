// Bildjämförelsen (`npm run bilder`, `npm run bilder:uppdatera`) går bara i GitHub Actions: typsnitten ritas olika på varje dator,
// och referensbilderna (bilder/referens/linux/) är tagna där. Någon annanstans säger den hur det går till, och gör inget.
import { spawnSync } from "node:child_process";

const HUR = `Bildjämförelsen körs bara i GitHub Actions. Här jämförs inget och inga bilder görs: typsnitten ritas
olika på varje dator, och referensbilderna (web/client/bilder/referens/linux/) är tagna i Actions.

Jämför (i repots rot):
    uv run python tests/ci.py bilder=1
Rapporten och bilderna hämtas ur körningens artefakt "bilder" till web/client/bilder-ci/.

Nya bilder efter en medveten ändring:
    1. Se igenom rapporten (i web/client):  npx playwright show-report bilder-ci/bilder-rapport
    2. De som flyttat eller saknas ligger i web/client/bilder-ci/nya/ med rätt namn. Se igenom dem en och en.
    3. Kopiera de godkända till web/client/bilder/referens/linux/, committa dem och kör tests/ci.py bilder=1 igen.
`;

if (process.platform !== "linux" || !process.env.GITHUB_ACTIONS) {
  console.log(HUR);
} else {
  const r = spawnSync("npx", ["playwright", "test", "-c", "playwright.bilder.config.ts", ...process.argv.slice(2)], { stdio: "inherit" });
  if (r.error) console.error(r.error);
  process.exit(r.status ?? 1);
}
