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
