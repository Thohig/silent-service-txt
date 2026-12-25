## 2026-12-25 – Kaptenen i hytten är inte borta

- **Kvar i hytten:** har ni lämnat över till starpom och gått till hytten tas ni inte längre till menyn efter 20 minuter utan order, så telefonen kan
  ringa er. Efter en timme utan en tangent gäller det också er: i tid 10 är det tio timmar i havet, mer än det längsta mellan två lägesrapporter.
  Är havet eller världen full av kaptener är det 20 minuter som förut. Starpom har befälet hela tiden, och båten är er.
- **När högtalaren ropar** får ni befälet, och har minst två minuter på er innan starpom tar det tillbaka och ni kommer till menyn.
  Är havet eller världen full gäller 20 minuter utan påslag.
- **Takten:** den som sovit i hytten i 20 minuter håller inte havet nere för de andra, och räknas inte heller som någon som vill gå fortare. Ropar
  högtalaren på honom är båten i fara, och havet går i tid 1 tills han svarat eller tagits till menyn, i högst omkring två minuter om han tiger.
- **Övergivna båtar och omplaceringen:** en båt vars kapten är i hytten är aldrig övergiven; dygnet räknas från när han gått. Han kan omplaceras och
  frågas som de andra, och svarar han inte räknas han inte. Efter 20 minuter är han inte heller en av de tre kaptener som krävs för en begäran, så att den som
  begär inte förbrukar sin timme på en fråga som ingen kan svara på.
- **Var:** `Seat.gone_idle`, `Seat.dozing` och `Room._live` i `sim/net.py`, `Area._idle` och ordern `fullt` i `server/omrade.py`. Inget nytt sparas.
  **Tester:** `tests/test_i_hytten.py`.
