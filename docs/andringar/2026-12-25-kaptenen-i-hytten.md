## 2026-12-25 – Kaptenen i hytten är inte borta

- **Kvar i hytten:** har ni lämnat över till starpom och gått till hytten tas ni inte längre till menyn efter 20 minuter utan order, så telefonen kan
  ringa er. Efter en timme utan en tangent gäller det också er: i tid 10 är det tio timmar i havet, mer än det längsta mellan två lägesrapporter.
  Är havet eller världen full av kaptener är det 20 minuter som förut. Starpom har befälet hela tiden, och båten är er.
- **När högtalaren ropar** får ni befälet, och har minst två minuter på er innan starpom tar det tillbaka och ni kommer till menyn.
- **Takten:** den som sovit i hytten i 20 minuter håller inte havet nere för de andra, och räknas inte heller som någon som vill gå fortare.
- **Övergivna båtar och omplaceringen:** en båt vars kapten är i hytten är aldrig övergiven; dygnet räknas från när han gått. Han kan omplaceras och
  frågas som de andra, och svarar han inte räknas han inte.
- **Var:** `Seat.gone_idle`, `Seat.dozing` och `Room._live` i `sim/net.py`, `Area._idle` och ordern `fullt` i `server/omrade.py`. Inget nytt sparas.
  **Tester:** `tests/test_i_hytten.py`.
