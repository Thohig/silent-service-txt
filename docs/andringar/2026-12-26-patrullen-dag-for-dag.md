## 2026-12-26 – Patrullen dag för dag i slutrapporten (LB2, LB3)

- **I spelet:** när patrullen är slut, också när båten förlorats, går den att läsa dag för dag sist i slutrapporten: dagen som rubrik, vad vi hörde, vad vi gjorde och vad som kom
  i några meningar, och de rapporter som betydde mest (högst åtta om dagen, fem på en patrull som är längre än fyra dagar), med stabens uppgifter i klartext. "Ur dagens logg" fäller ut
  resten. Allt är ur det besättningen rapporterat; facit står för sig, som förut. Berättelsen ersätter listan "Viktiga händelser".
- **Flera hav:** varje hav har sina egna dagar med havets namn i rubriken ("Den 22 oktober, Firth of Clyde", sedan "Den 21 oktober, Karibien"), i den ordning de var. Haven har var sin klocka,
  så samma datum kan komma två gånger. Slutet står alltid sist, under dagen då patrullen slutade.
- **Slutrapporten öppnas från början** i stället för vid slutet, och knapparna Ny båt och Till menyn står fast nederst medan ni läser.
- **Loggens tak** gallrar nu efter vikt: en lång jakt tränger inte längre ut patrullens första dag.
- **Rättat:** vår egen rapport om ett namngivet sovjetiskt fartyg blev delvis svensk på engelska, och likaså raden i facit om ett sovjetiskt fraktfartyg som uppgift.
- **Var:** `sim/berattelse.py`, `patrullogg.WEIGHT` och `marks`, `Seat._with_story`, klientens `vyer/dagarna.ts`. Byggs när slutet sänds och sparas inte. `EPOCH` är oförändrad.
- **Mätt:** 102–105 kB i slutets sändning vid 400 rader (10–11 kB packat). Fingeravtrycket är oförändrat (24 scenarier, två frön, 60 min).
- **Prov:** `tests/test_berattelse.py`, `test_patrullogg.py`, `test_inbjudan.py` (kamraten läser bara sin egen båts logg), `web/client/test/slutet.test.ts`, `e2e/slutet*.spec.ts`,
  `e2e/mobil.spec.ts` (loggen efter en omladdad sida på telefonen, båda språken).
- **Kvar:** den som var borta när båten slutade får beskedet och facit i menyn, men inte berättelsen (`docs/TODO.md`).
