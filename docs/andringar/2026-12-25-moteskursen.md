## 2026-12-25 – Navigatören räknar möteskursen

- **I spel:** `kurs mot <plats>` mot ett mål som går (stabens konvoj, styrka eller fartyg) ger kursen till mötet, inte till där målet är nu, som bara
  förde oss in i kölvattnet av allt som går fortare än vi. Svaret säger till exempel "I 8 knop möts vi om 29 minuter", "I 5 knop hinner vi inte fram,
  men kommer som närmast 4,1 sjömil om 95 minuter", eller "målet går ifrån oss".
  Är mötet utanför området eller efter patrulltiden får ni kursen som för oss närmast innan dess, och han säger det. Farten på samma rad räknas ("kurs mot konvoj 1, turbin, fart 8"),
  och ligger vi stilla räknar han på 5 knop och säger det. Ändrar ni farten säger han den nya kursen, om den flyttat minst tre grader eller svaret
  blivit ett annat; finns inget möte i den nya farten säger han det och kursen ligger. Aldrig när vi är framme eller mötet har varit, efter en annan kursorder, under jakt eller med en torped i vattnet. Ingen ny order, och en fast plats är som förut.
- **Inget sökben** på väg till mötet: efter en halvtimmes tystnad föreslog han en gir på 90 grader från kursen han just gett.
- **Förslaget** om stabens uppgift säger bäringen till målet och hur det går i farten vi har.
- **Rättat:** `direktiv posten` jämförde kursen med bäringen, och hade beordrat samma kurs om och om igen mot ett mål vi inte hinner. Går målet ut ur
  området eller ifrån oss följer starpom det inte: han håller kursen och lägger en lapp. Förut gick han ut över kanten och tillbaka om och om igen.
- **Medbåten** räknar inte själv längre: hennes navigatör gör det. Hon håller 8 knop mot ett mål som går och lyssnar i 4 när det är inom 6 sjömil.
  Hon skickas bara mot det hon hinner till inom 2 sjömil från på dess väg.
- **Mätt:** kursen är rätt, men medbåten finner inte fler mål (0 av 16 spel mot 3 innan, 3 av 7 mot 0 med nya frön), och i `krig` med ja-boten
  sändes rapporten om styrkan i 6 av 40 spel mot 4 innan. Skillnaderna kan vara slump. Målen håller inte stabens kurs, och eskorten har oss ofta när vi kommer. Se `kalibrering/README.md`.
- **Var:** `sim/moteskurs.py` (`rendezvous`, `within`; `meeting` och `passing` flyttade dit från `freighter.py`), `navigation/steering.py` (`_steer_to`,
  `course_to`, `_meet_again`, `_room_h`, `_to_meeting`), `Game.rest_of_line`, `directives.py`, `botkapten/uppdrag.py`. Tester: `test_moteskurs.py`, `test_hytten.py`, `test_svaret.py`.
