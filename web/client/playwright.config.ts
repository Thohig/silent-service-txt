// E2e (M1.8): den riktiga servern (`python -m server --alla-origin`) och den byggda klienten, två kaptener i
// var sin webbläsare. Egna portar, så att en server som redan går på 8802 inte stör; klienten får servern
// med ?server=.
import { defineConfig } from "@playwright/test";

export const SERVER_PORT = 8812;
export const KLIENT_PORT = 8813;

export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: { baseURL: `http://localhost:${KLIENT_PORT}`, trace: "retain-on-failure" },
  webServer: [
    {
      // världens områden sparas i en tillfällig mapp, aldrig i utvecklarens (~/.local/state/k114)
      command: `uv run python -m server --alla-origin --port ${SERVER_PORT} --data "$(mktemp -d)"`,
      cwd: "../..",
      url: `http://127.0.0.1:${SERVER_PORT}/k114/halsa`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `node bygg.mjs dist-e2e && uv run python ../sim_paket.py dist-e2e && python3 -m http.server -b 127.0.0.1 -d dist-e2e ${KLIENT_PORT}`,
      url: `http://127.0.0.1:${KLIENT_PORT}/`,
      stderr: "ignore",                       // http.server skriver varje hämtning
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
