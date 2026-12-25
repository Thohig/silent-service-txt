## 2026-12-25 – Menyn säger bara datumet, havet väntar inte på hytten, och telefonen säger vem vi väntar på

- **Menyn när kriget döljs:** har ni en båt ute som inte hört om något krig säger menyn bara världens datum, "Världen (epok 3): den 27 oktober.", och
  inget om läget. Så är det i fred, kris, krig och avtal, så det tomma säger inget heller. Förut stod det "kris", och efter den 28 oktober gick det att räkna ut
  att det var krig. Fjärrskrivaren, beredskapen och världskartan följer samma regel. Har båten hört om kriget, eller har ni ingen båt ute, står läget som förut.
- **Det datumet säger:** en värld utan krig slutar ett dygn efter överenskommelsen den 28. Står det den 30 oktober är det alltså krig, också när bara datumet syns.
- **Tappat nät i hytten:** har starpom redan befälet när en kapten i hytten tappar nätet går havet vidare för de andra. Förut stod det stilla i upp till två
  minuter. Han kommer tillbaka till sin båt, kvar i hytten om det gick på två minuter. Ropar högtalaren medan han är borta behåller starpom båten, utan att de andra läser att vi väntar, och
  kaptenen är i centralen när han är tillbaka. Den som hade befälet själv väntas in som förut.
- **På telefonen:** medan havet väntar in en kapten som försvann står det "B-59: kaptenen borta, vi väntar" över flikarna, i alla flikar. Förut stod det bara
  på datorn, och på telefonen såg det ut som att spelet hängt sig.
- **Var:** `utanKriget` och `varldsrad` i `web/client/src/meny.ts`, `menykarta.ts`. `Seat.covered`, `Room.manned` och `Room.tend` i `sim/net.py`; inget nytt sparas. `visaVantan` i
  `web/client/src/mobil/skarm.ts`.
  **Tester:** `web/client/test/kriget_i_menyn.test.ts`, `tests/test_i_hytten.py`,
  `web/client/test/mobil.test.ts`, `web/client/e2e/signaler.mobil.spec.ts`.
