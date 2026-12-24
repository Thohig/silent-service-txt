## 2026-12-24 – Lägesbilden och bevisen: rapporterna betyder något

- **Lägesbilden (RA3):** har minst två båtar rapporterat ur samma område inom fyra timmar får alla i havet en sammanfattning från staben vid nästa
  sambandstillfälle, och området ritas på sjökortet: en ring med vad och när, som bleknar i tre steg och är borta efter fyra timmar. Den ersätter de
  enskilda rapporterna. Staben säger hur många båtar, aldrig vilka eller var de är. Dator och telefon.
- **Bilder och bevis (RA4):** ett foto av en ankarplats eller ett fraktfartyg lugnar krisen lite, ett band med en Polarisbåt skärper den. Det följer med nästa
  rapport, och staben svarar. Pekar flera åt samma håll samma dag hörs det på Radio Moskva, med inslag som redan fanns. Kriget tippas bara av
  skotten: bilderna kan skjuta upp det, högst ett skott per dygn och bara i krisen, aldrig orsaka eller tidigarelägga det.
- **Efter granskningen:** staben säger inte samma sak två gånger (en oläst lägesbild tar in de nyare rapporterna, och samma område kräver nya rapporter från
  två båtar för att sägas igen), högst tre områden på kortet, och ett fraktfartyg är förbrukat som bevis först när det räknats.
- **Högst en följd per rapport:** `sim/foljder.py`, gemensam för alla delar.
- **Var:** `sim/lagesbilden.py`, `sim/lagesomrade.py`, `sim/bevis.py`, `Readiness.ease`, `Epoch.counting`, `krisdagar.moscow`, `WorldState._evidence`,
  `kortritning.ts`. Tester: `test_lagesbilden.py`, `test_bevis.py`, `test_foljder.py`.
- **Mätt:** `kalibrering/krislaget.py`. Kriget kommer inte oftare eller tidigare i någon värld, frö för frö (200 världar per rad), och förlusterna är oförändrade
  inom slumpen. Lägesbilden är sällsynt med botar: 11 på 768 timmar hav, ingen i Barents och Clyde. Scenarierna är oförändrade (fingeravtrycket).
