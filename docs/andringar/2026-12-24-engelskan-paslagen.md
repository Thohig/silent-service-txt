## 2026-12-24 – Engelskan påslagen för alla

- **För spelaren:** spelet är på engelska, utom i webbläsare med svenska, norska eller danska bland språken: där är det svenska som förut.
  Raden "Språk / Language" i menyn och inställningarna byter, och valet minns.
- **Var:** `ENGELSKAN_FOR_ALLA` i `web/client/src/sprak.ts`. Proven av båda vägarna: `web/client/e2e/engelska.spec.ts`. En egen commit: `git revert` stänger av den igen.
