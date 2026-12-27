## 2026-12-27 – Larmen som fanns kvar i utläggning 18 (utläggning 19)

- **I spel:**
  - Det första uppdraget: ligger båten redan strax över språngskiktet ber starpom inte om "djup 60" och två till fyra minuter senare om vägen upp igen. Han går aldrig ned genom skiktet för att lyssna
    efter ett handelsfartyg.
  - Starpom tar inte en kontakt som pingar för fartyget staben frågat om (fyra tittar på fyra minuter mot en jagare).
  - Under isen väntar navigatörens "djup 60, sök råk" medan radion lyssnar på antenndjup på sitt eget råd. Förut avbröts lyssningen, och radion bad om samma sak en gång till.
- **Mätt**, samma frön före och efter: första uppdraget 19 larm ⇒ 1 på 40 övergångar, genomgången klar 31 ⇒ 33 och bilden tagen i 20 ⇒ 24; isen 60 spel, avbruten lyssning 1 ⇒ 0, lika många lösta uppdrag.
  Ingen båt förlorad före eller efter. Siffrorna i `kalibrering/README.md`, Larmen i utläggning 18.
- **Oraklet** larmar inte längre för: tittar mot fraktfartyget som ger nytt avstånd, kursen undan skuggaren efter giren som hämtade fram den, bomber när båten redan går i högsta tysta fart (en halv knop över
  räknas som det), anfallsråd i krig mot ett annat fartyg än det indragna uppdragets, och starpom som just kallat kaptenen till centralen. Varje undantag har ett test åt båda hållen.
- **Inte ändrat**, i `docs/TODO.md` med belägg: jagaren inom tre sjömil som plottet inte har avståndet till, råden nära grund i följningen, väntläget efter radions "vi lämnar platsen" (prövat på 24 spel utan vinst), "djup 25" i grov sjö (`skytt.KNOWN`), och båten som ligger
  kvar på 28 m när kaptenen inte svarar på "ytläge".
- **Var:** `sim/stations/first_mission.py` (`_listen_deeper`, `_find`), `sim/stations/radio/listen.py` (`listening`), `sim/stations/navigation/ice_task.py`, `kalibrering/orakel.py`, `overgangar.py`.
  Tester: `tests/test_utl19_larmen.py`, `test_orakel.py`, `test_overgangar.py`.
