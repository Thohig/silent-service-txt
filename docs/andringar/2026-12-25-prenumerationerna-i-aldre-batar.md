## 2026-12-25 – Äldre båtar hör det som kommit till, och sparfilens fält vaktas (ST1)

- **I spel:** en båt som sparats före utläggning 10 får nu stabens lägesbild på kortet, och en från före utläggning 9 hör också starpoms ord efter
  vändpunkten. Bussens prenumerationer sparades och lästes som de var, så det som kommit till senare hördes aldrig ombord, utan att något fel syntes.
  Nya spel är oförändrade (fingeravtrycket detsamma).
- **Inläsningen** kopplar kunskapen, stationerna och en medbåts botkapten på en tom buss, och lägger det som saknas sist på den riktiga. Loggboken
  lämnas utanför: den kopplas på när kaptenen tar befälet. Har en klass fått en egen version av en metod sedan filen skrevs gäller dagens, inte båda.
  Sparformatet är detsamma.
- **Vakthavandes tystnadsfilter** låg i `attach` och hade lagts till en gång till vid varje inläsning. Det läggs nu när stationen skapas.
- **Fälten:** ett nytt fält i en klass som redan sparas, utan värde i klassen, standardvärde eller migrering, faller nu i testet med sitt namn.
- **Prövat** med hav sparade av den gamla koden (sparformat 5, 7 och 8, med starpom i befälet och en medbåt): de två prenumerationerna kom till, ingen
  dubblerades, och en ny sparning ger samma ordning.
- **Var:** `Game._couple` och `_recouple`, `EventBus.add_missing`, `Botkapten.attach`; `tests/sparfalt.py` med listan `sparfalt.json`. Tester:
  `test_state.py`, `test_sparfalt.py`.
