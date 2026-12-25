## 2026-12-24 – Lägesbilden och bevisen: rapporterna betyder något

- **Lägesbilden (RA3):** har minst två båtar rapporterat ur samma område inom fyra timmar får alla i havet en sammanfattning från staben vid nästa
  sambandstillfälle, och området ritas på sjökortet: en ring med vad och när, som bleknar i tre steg och är borta efter fyra timmar. Den ersätter de
  enskilda rapporterna. Telegrammet säger hur många båtar, aldrig vilka eller var de är; kortet
  märker de rapporter vars båt kaptenen redan hört om med dess namn. Dator och telefon.
- **Bilder och bevis (RA4):** ett foto av en ankarplats eller ett fraktfartyg lugnar krisen lite, ett band med en Polarisbåt skärper den. Det följer med nästa
  rapport, och staben svarar. Pekar flera åt samma håll samma dag hörs det på Radio Moskva, med inslag som redan fanns. Kriget tippas bara av
  skotten: bilderna kan skjuta upp det, högst ett skott per dygn, aldrig orsaka det.
- **Högst en följd per rapport:** `sim/foljder.py`, gemensam för alla delar.
- **Var:** `sim/lagesbilden.py`, `sim/lagesomrade.py`, `sim/bevis.py`, `Readiness.ease`, `Epoch.counting`, `krisdagar.moscow`, `WorldState._evidence`,
  `kortritning.ts`. Tester: `test_lagesbilden.py`, `test_bevis.py`, `test_foljder.py`.
- **Granskat och rättat innan det kom ut:** staben upprepar inte samma område för varje rapport, och bilden kommer inte ihop med rapporterna den bygger på. En
  konvoj som går vidare är samma område. En medbåts bild tar inte fraktfartyget från spelarna. Radio Moskva växlar inte fram och tillbaka. Lugnande bilder i
  fred kunde ge ett tidigare krig: nu stryker de skott bara i krisen, aldrig ett som pågår, och växer ett struket räknas det igen. Kortet har högst tre områden,
  och klockslaget får plats på telefonen.
- **Mätt:** `kalibrering/krislaget.py`. Kriget kommer inte oftare eller tidigare i någon av raderna (200 världar var, också frö mot frö), och förlusterna är
  oförändrade inom slumpen. Lägesbilden är sällsynt med botar: 15 på 1 152 timmar hav med sex kaptener och 10 på 768 med en kapten och tre medbåtar,
  ingen i Barents och Clyde. Det beror mest på att få rapporter har en fiende med. Scenarierna är oförändrade (fingeravtrycket).
