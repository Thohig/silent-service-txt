import { defineConfig } from "vitest/config";

// vitest tar bara enhetstesterna; e2e/ körs av Playwright (npm run e2e)
export default defineConfig({ test: { include: ["test/**/*.test.ts"], setupFiles: ["test/konturer.ts"] } });
