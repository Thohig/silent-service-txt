## 2026-12-25 – Menyn säger bara datumet, och havet väntar inte på den som tappar nätet i hytten

- **Menyn när kriget döljs:** har ni en båt ute som inte hört om något krig säger menyn bara världens datum, "Världen (epok 3): den 27 oktober.", och
  inget om läget. Så är det i fred, kris, krig och avtal, så det tomma säger inget heller. Förut stod det "kris", och efter den 28 oktober gick det att räkna ut
  att det var krig. Fjärrskrivaren, beredskapen och världskartan följer samma regel. Har båten hört om kriget, eller har ni ingen båt ute, står läget som förut.
- **Det datumet säger:** en värld utan krig slutar ett dygn efter överenskommelsen den 28. Står det den 30 oktober är det alltså krig, också när bara datumet syns.
- **Var:** `utanKriget` och `varldsrad` i `web/client/src/meny.ts`, `menykarta.ts`. Servern är orörd. **Tester:** `web/client/test/kriget_i_menyn.test.ts`.
