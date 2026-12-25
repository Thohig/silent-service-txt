## 2026-12-25 – Servern skriver var i koden ett fel uppstod (ST2)

- **Vad det betyder:** faller klockan i ett hav stängs det för alla ombord, och loggen sade bara felets sort och text. Nu står filen, raden och de sista sex
  anropen där, så att felet går att rätta efter första gången. Inget i spelet ändras.
- **Fallet är en händelse:** raden `fallen` i händelseloggen (havet, havets tid, felets sort och platsen), och `k114-admin statistik` räknar dem per hav.
- **Aldrig spelarnas text:** felets egen text skrivs inte längre alls. Den kunde bära något ur en order (`invalid literal for int(): '…'`). Kvar är systemets ord om en fil
  och sparandets ord om en klass, ett fält eller en version. Pythons egen spårning när en process dör, och asyncios och websockets varningar, går samma väg: de
  hade annars skrivit texten.
- **Inte med:** fel i spelarnas webbläsare. Det kräver ett eget beslut (`docs/SERVER.md` § 3).
- **Var:** `server/felplats.py` (ny), där klockan faller, en order kastar, sparandet misslyckas och i lobbyn (`_oops`, `_close_broken`). **Tester:** `tests/test_felplats.py`,
  med planterade fel i klockan, i en order, i sparandet och vid starten av havets process.
- **Efter granskningen:** en trasig byte i händelseloggen fäller inte längre havets klocka, och fallet minns innan det skrivs i loggen. Också fel i `__del__`, avbrott med ett fel bakom sig,
  Pythons varningar och en skadad `varldslaget.json` skrivs utan sin text.
