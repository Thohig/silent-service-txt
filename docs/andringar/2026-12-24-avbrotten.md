## 2026-12-24 – Avbrotten där något hänt under tiden: resan mellan haven, och världen som börjat om

- **Förbindelsen dog tyst under en överfart** (S7 i helhetsgranskningen): släcktes telefonen eller byttes nätet under resan ringde starpom
  aldrig. Nu går klienten in igen av sig själv, inom några sekunder när sidan vaknar, annars efter 20–25 s, och resan fortsätter där den är.
  Servern ger livstecken också under resan (`server/forbindelse.py` `VOYAGE_LIFE`), så en resa som går som den ska rörs inte. Dröjer
  framkomsten mer än en minut går klienten också in igen. Båten är alltid en: hann den döda förbindelsen ta in den väntar kaptenen tills
  servern märkt det (upp till ungefär en minut), och får sedan ordern för det nya havet utskriven.
- **Världen började om medan förbindelsen var bruten** (S8): skärmen sa bara "Förbindelsen är tillbaka." med den gamla ordern och loggen kvar.
  Nu står det vad som hänt över den nya ordern på fjärrskrivaren och först i en ny logg, på datorn och telefonen
  (`spel.ts` `nyBatEfterAvbrott`, `main.ts`). Tiden vald i hytten, frågor och förslag från den gamla båten följer inte med. Vid ett vanligt
  avbrott är allt som förut, och en slutrapport står kvar.
- Prov: `web/client/test/overfart.test.ts`, `nyvarld.test.ts`, `e2e/avbrott*.spec.ts` (Chromium, Firefox, WebKit och telefonerna),
  `tests/test_overfarter.py`, `tests/test_forbindelse.py`.
