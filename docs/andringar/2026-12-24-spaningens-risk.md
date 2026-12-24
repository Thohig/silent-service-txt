## 2026-12-24 – Spaningens risk sägs som den är: rättelser efter granskningen

- **I spel:**
  - **En jagare som nyss var nära är nära**, också när plottet börjar om lösningen (1,9 sjömil blev 7,0 ± 6,5 och rådet sade "7,0 sjömil")
    eller sonar tappat honom. Vakthavandes titt och radions rapport väntar fem minuter på det, eller på en ny lösning som duger.
  - **Mycket starka pingar** räknas som en jagare nära, vad plottet än säger: 5 sjömil för titten, 3 för rapporten.
  - **Rådet säger hur säkert avståndet är:** "Obs, S-2 på kanske 5,1 sjömil, lösningen är dålig och den kan vara närmare", eller "plottet
    tappade S-2 för 8 minuter sedan, och vi vet inte var den är". Titten säger inte längre "ett örlogsfartyg nära" när villkoret är att inget är det.
  - **Telegrammet säger åldern** på ett läge som är äldre än tre minuter: "FÖR 55 MINUTER SEDAN".
  - **Kaptenens fart 0 gäller** också när det ges på botten eller före djupet på samma rad.
- **Var:** `RadioStation.warship_near`, `_keep_ranges`, `escort_word`, `SonarRoom.ping_within`, `stations/escort_words.py`, `dispatch.report_text`,
  `BottomMixin._settle_watch`.
- **Mätt** (ja-boten, orörda frön 1000–1039, 480 h): följda råd upp med en jagare inom 3 sjömil 21 ⇒ 4, upp-och-strax-ned 191 ⇒ 174, rapporterade
  15 ⇒ 18 av 73. På granskningens frön 900–939: 20 ⇒ 3, 153 ⇒ 141 och 23 ⇒ 19 av 72. `kalibrering/README.md`, Spaningen.
- **Tester:** `tests/test_spaning.py`.
