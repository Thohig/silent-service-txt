## 2026-12-25 – Navigatören räknar möteskursen

- **I spel:** `kurs mot <plats>` mot ett mål som går (stabens konvoj, styrka eller fartyg) ger kursen till mötet, inte till där målet är nu, som bara
  förde oss in i kölvattnet av allt som går fortare än vi. Svaret säger ett av tre: "I 8 knop möts vi om 29 minuter", "I 5 knop hinner vi inte fram,
  men kommer som närmast 4,1 sjömil om 95 minuter", eller "målet går ifrån oss". Farten på samma rad räknas ("kurs mot konvoj 1, turbin, fart 8"),
  och ligger vi stilla räknar han på 5 knop och säger det. Ändrar ni farten säger han den nya kursen, om den flyttat minst tre grader eller svaret
  blivit ett annat. Aldrig efter en annan kursorder, under jakt eller med en torped i vattnet. Ingen ny order, och en fast plats är som förut.
- **Förslaget** om stabens uppgift säger bäringen till målet och hur det går i farten vi har.
- **Rättat:** `direktiv posten` jämförde kursen med bäringen, och hade beordrat samma kurs om och om igen mot ett mål vi inte hinner.
- **Medbåten** räknar inte själv längre: hennes navigatör gör det. Hon håller 8 knop mot ett mål som går och lyssnar i 4 när det är inom 6 sjömil.
  Hon skickas bara mot det hon hinner till inom 2 sjömil från på dess väg.
- **Mätt:** kursen är rätt, men medbåten finner inte fler mål (0 av 16 spel mot 3 innan, 3 av 7 mot 0 med nya frön), och i `krig` med ja-boten sändes
  ingen rapport om styrkan (0 av 40 spel mot 4). Kan vara slump. Målen håller inte stabens kurs, och eskorten har oss ofta när vi kommer. Se `kalibrering/README.md`.
- **Var:** `sim/moteskurs.py` (`rendezvous`; `meeting` och `passing` flyttade dit från `freighter.py`), `navigation/steering.py` (`_steer_to`,
  `course_to`, `_meet_again`), `Game.rest_of_line`, `directives.py`, `botkapten/uppdrag.py`. Tester: `test_moteskurs.py`, `test_hytten.py`, `test_svaret.py`.
