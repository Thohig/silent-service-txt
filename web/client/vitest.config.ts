import { defineConfig } from "vitest/config";

// vitest tar bara enhetstesterna; e2e/ körs av Playwright (npm run e2e)
// testTimeout: de tyngsta skärmtesterna tar ~1 s men mer än standardens 5 s på en belastad dator
export default defineConfig({ test: { include: ["test/**/*.test.ts"], setupFiles: ["test/konturer.ts"], testTimeout: 30_000 } });
