## 2026-12-26 – Bjud in en kamrat, efter slutgranskningen: ordern vidare kommer genast, och loggen följer med igen

- **Telefonens logg** slutade följa med när kaptenen läst bakåt, bytt flik och gått tillbaka till Läget: nya rader hamnade under kanten, också stabens order. Nu följer den
  med igen därifrån (`vyer/logg.ts`, `tillSlutet`).
- **En resa genom två hav** (från Barents hav till Firth of Clyde, till exempel): i havet på vägen kom ordern vidare först efter en till tre timmar, och aldrig till den som inte gick upp
  till periskopdjup. Nu kommer den genast på långvåg, efter den hemliga ordern, och säger att resan fortsätter i stället för att patrullen är slut. Det gäller varje resa
  som kaptenen själv begärt; när staben skickar båten vidare är det som förut.
- **En kamrat som är hemkallad eller på väg åt ett annat håll** fick först höra att den andra väntar på honom och sedan nej. Nu får båda veta att det inte blir av, och kaptenen kan ge en ny
  kod genast. Har båten redan order till havet sägs bara att den andra väntar, och ordern
  kommer genast om den inte är sänd än (förut först vid nästa sambandstid).
- **En kamrat som bara passerar kaptenens hav** på väg längre bort fick höra att de seglar ihop, och sedan hände inget. Nu säger servern att båten är på väg till ett annat hav, och koden
  gäller än. Har en av de två order bort från havet där båda är tar mötet slut, och båda får veta det.
- **Startar servern om under resan** är mötet glömt. Det står nu i inbjudan, och en ny kod går att lösa in också medan båten är på väg till havet före kaptenens.
- **Stabens svar läses före den nya gemensamma ordern**, också avslagen ("tidigare order gäller") och svaren på en rapport.
- **Sparprovet** bygger två par i varje hav, så att nästa utläggning inte kan tappa dem utan att det märks, och en push av utläggning 13:s kod stoppas (`docs/SERVER.md` § 5).
- **Tester:** `tests/test_overfart.py`, `tests/test_inbjudan.py`, `tests/test_paret.py`, `tests/test_sparprov.py`, `web/client/test/logg-slutet.test.ts`, `e2e/mobil.spec.ts`.
