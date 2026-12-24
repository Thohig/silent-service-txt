## 2026-12-24 – Snabbare testkörning i Actions (TK1–TK3)

- **I spel:** ingenting. Det är verktygen som provar spelet.
- **Jämnare delar (TK1):** testernas tider tas av sig själva ur de senaste körningarnas bevis (en artefakt, nattens på main alltid med), utan
  någon push; `tests/tider.json` är reserven och är förnyad (470 ⇒ 959 tester). De tre längsta testerna saknades i den och räknades som 10 s.
  `test_only_yes_…` (överfarterna) är delat per väg och frö, och krisens frön 1 och 2 är skilda åt: samma frön och samma krav.
- **Gemensam testkö (TK2):** `tests/ko.py <gren> …` slår ihop grenarna som väntar och kör en svit för alla. Faller den delas gruppen och bara
  det som föll körs om, tills den skyldiga grenen är funnen. Krockar sägs, och samma gren igen avbryter den gamla. Dör sessionen som leder tar en annan över.
- **Bara det som behövs (TK3):** `tests/ci.py` hoppar över tester vars kod, data och beroenden är oförändrade sedan de var gröna, och skriver vilka
  och mot vilken commit. `fallna=<körning>` kör bara det som föll. Push till main, pull requests, natten och slutprovet (`alla=1`) kör alltid
  allt: regeln står på ett ställe (`urval.far_valja`), och jobbet `bevis` prövar den en gång till och blir rött om något saknas.
- **Var:** `tests/urval.py`, `tests/beroenden.py`, `tests/ko.py`, `tests/ci.py`, `tests/tider.py`, `tests/conftest.py`, `tester.yml`.
- **Tester:** `tests/test_urval.py`, `tests/test_ko.py`, `tests/test_tider.py`.
- **Mätt i Actions:** längsta pytest-jobbet låg i snitt 57 % över medel före (sex körningar, 714–1037 s) och 34 % efter (fem körningar, 624–746 s).
  Målet, 15 %, nås inte: löparna är 0,7–2 gånger olika snabba, och ett enda test (ett hav i 24 h) tar 5–11 min och går inte att dela utan att
  kravet blir svagare. En hel svit tar 14–17 min (förut omkring 26, men då var kön längre). Oförändrad kod: 235 av 4 464 tester, 6 min. En
  ändring i `sim/` kör i stort sett allt. Det som föll: 2 min.
- **Provat med planterade fel:** ett test, en gren av fyra i kön, och ett fel i `kalibrering/orakel.py`: rött och rätt utpekat varje gång.
- **Rättat efter granskningen:** tester som faller genast kan inte längre stoppa planen (tider räknas bara ur gröna tester, och går de inte att räkna
  på används reserven); beviset kräver alla delar och jobb där allt ska köras, också om planen tappat dem tyst; avbryts kön medan den söker den
  skyldiga stoppas körningarna; `ko` och `ko-…` går inte att använda som namn; en svit viker först när utläggningens jobb står kvar i kö i två
  varv; och två arbetsträd på samma gren avbryter inte varandra.
