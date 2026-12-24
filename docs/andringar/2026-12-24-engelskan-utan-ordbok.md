## 2026-12-24 – Går engelskan inte att hämta säger menyn det

- **För spelaren:** kom ordboken inte fram fick en engelsk spelare hela spelet på svenska utan ett ord. Nu försöker sidan tre gånger, och går
  det inte (eller tar det mer än 12 s) kommer menyn på svenska med raden "English could not be loaded. Reload the page.". Raden Språk
  väljer då engelskan igen; förut valde den svenska.
- **Var:** `hamtaOrdboken` i `web/client/src/main.ts`, `UTAN_ENGELSKA` i `meny.ts`. Test: `web/client/e2e/engelska.spec.ts`.
