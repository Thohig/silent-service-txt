// E2e (M1.8): den riktiga servern (`python -m server --alla-origin`) och den byggda klienten, två kaptener i
// var sin webbläsare. Egna portar, så att en server som redan går på 8802 inte stör; klienten får servern
// med ?server=. Kontrollpunkt C (8.1, docs/BYTET.md § 4): uppdragen i workern och startsidan utan servern i alla
// tre webbläsarna (projekten; `--project=firefox`), servern och rummen bara i Chromium.
import { defineConfig, devices } from "@playwright/test";
import { sedd } from "./e2e/sedd";

/** Proven som går i alla tre webbläsarna: allt som bara behöver klienten och workern. */
const ALLA_TRE = /(uppdrag|start|ensam|flytt)\.spec\.ts$/;

export const SERVER_PORT = 8812;
export const KLIENT_PORT = 8813;

export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  // Pyodide i en worker per prov: i Actions tre åt gången (fyra kärnor), lokalt halva kärnorna
  workers: process.env.CI ? 3 : undefined,
  use: { baseURL: `http://localhost:${KLIENT_PORT}`, trace: "retain-on-failure",
    storageState: sedd(KLIENT_PORT) },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] }, testMatch: ALLA_TRE },
    { name: "webkit", use: { ...devices["Desktop Safari"] }, testMatch: ALLA_TRE },
  ],
  webServer: [
    {
      // världens områden sparas i en tillfällig mapp, aldrig i utvecklarens (~/.local/state/k114)
      command: `uv run python -m server --alla-origin --seed 1 --port ${SERVER_PORT} --data "$(mktemp -d)"`,
      cwd: "../..",
      url: `http://127.0.0.1:${SERVER_PORT}/k114/halsa`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `node bygg.mjs dist-e2e && uv run python ../sim_paket.py dist-e2e && uv run python ../kortfiler.py dist-e2e && python3 -m http.server -b 127.0.0.1 -d dist-e2e ${KLIENT_PORT}`,
      url: `http://127.0.0.1:${KLIENT_PORT}/`,
      stderr: "ignore",                       // http.server skriver varje hämtning
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
