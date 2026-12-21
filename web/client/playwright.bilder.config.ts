// Bildjämförelsen (steg V4, verktyg för felsökning): skärmbilder av menyn och varje vy i några uppdrag med fast frö i
// workern (utan servern), stilla (?stilla: klockan går bara när provet stegar), i mörka och ljusa färger, 1600×1000,
// mot referensbilderna i bilder/referens/<plattform>/. Bara Chromium. Rapporten (HTML med före, efter och skillnad)
// i bilder-rapport/. `npm run bilder`, och `npm run bilder:uppdatera` efter en medveten ändring (web/README.md).
import { defineConfig, devices } from "@playwright/test";
import { sedd } from "./e2e/sedd";

export const BILD_PORT = 8814;

export default defineConfig({
  testDir: "bilder",
  timeout: 240_000,
  // ett uppdrag per prov, och proven går samtidigt (var sin worker med Pyodide)
  fullyParallel: true,
  workers: process.env.CI ? 3 : undefined,
  retries: 0,
  reporter: [["list"], ["html", { outputFolder: "bilder-rapport", open: "never" }]],
  outputDir: "bilder-resultat",
  // referenserna per plattform: typsnitten ritas olika på macOS och Linux
  snapshotPathTemplate: "bilder/referens/{platform}/{arg}{ext}",
  expect: {
    toHaveScreenshot: {
      // text som skiljer i någon siffra (en sekund, en tiondel) får flytta några hundra bildpunkter; en vy som
      // flyttat, bytt färg eller tappat en panel blir många tusen
      maxDiffPixels: 600,
      threshold: 0.2,
      animations: "disabled",
      caret: "hide",
      scale: "css",
    },
  },
  use: {
    ...devices["Desktop Chrome"],
    baseURL: `http://localhost:${BILD_PORT}`,
    storageState: sedd(BILD_PORT),
    viewport: { width: 1600, height: 1000 },
    deviceScaleFactor: 1,
    locale: "sv-SE",
    timezoneId: "Europe/Stockholm",
    trace: "off",
  },
  projects: [{ name: "chromium" }],
  webServer: {
    command: `node bygg.mjs dist-bilder && uv run python ../sim_paket.py dist-bilder && python3 -m http.server -b 127.0.0.1 -d dist-bilder ${BILD_PORT}`,
    url: `http://127.0.0.1:${BILD_PORT}/`,
    stderr: "ignore",
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
