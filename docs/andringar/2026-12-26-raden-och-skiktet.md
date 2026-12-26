## 2026-12-26 – Råden och skiktet, anfallet som inte tog slut, och annat mellan delarna i utläggning 13

- **Ned undan radarn och flyget:** på natten ligger språngskiktet djupare än 60 meter, och rådet "djup 60" lade båten ovanför det, där hon hörs. I världen går råden nu
  minst 20 meter under skiktet som sonar mätt det, om botten tillåter: oftast 90 meter på natten och 60 på dagen. Starpoms väg ned efter en obesvarad rapport också, när båten inte
  har något djup att gå tillbaka till. Mätt i Norska havet i krig, natt, 36 frön à 4 timmar: 10 förlorade på 60 meter, 1 på 90 (3 i versionen som ligger ute, på 60).
  Tiden som jagad är inte tillbaka: 31 procent ute, 43 på 60 meter och 41 på 90. Den som själv håller 60 meter mot sonars råd hörs på natten, som tänkt.
- **Anfallet tar slut:** en konvoj som bara setts i periskopet räknades fram för alltid. Navigatören styrde mot den i timmar, radion väntade på skottet, och vakthavande bad om samma
  titt tio gånger. Nu slutar navigatören efter 30 minuter utan att någon sett eller hört den (60 när plottet har baskursen) och säger det, och tre tomma titter i rad räcker.
- **Utanför havets kant** ber sonar och plottet bara om kurser nära vägen in, och navigatören säger inte "på väg ut" när vi redan går inåt.
- **Botten** föreslås inte medan ordern är att följa ett fartyg eller söka upp ubåten, under ett anfall eller strax efter rådet om kursen mot ett uppdrag, om ingen jagar oss.
- **Under isen** säger radion att vi behöver öppet vatten i stället för "sänd rapport, så går den", och navigatören föreslår ingen fix när periskopet inte kommer upp. Fixen gäller också scenarierna.
- **Efter en missad sambandstid i krig** ger staben inget anfall förrän båten hört den igen, också när ingen order väntade. Det ger något färre anfall åt den som missar tiderna (inte mätt).
- **Ny båt efter slutet, och Lämna båten:** klienten hämtar kortet för havet staben lär välja, så att servern slipper skicka det.
- **Provköraren:** upp för att lyssna och ned igen är inget vänt råd, och titter som inget visar räknas som tjat.
- **Scenarierna** är som förut (fingeravtrycket, alla lika). Sparfiler påverkas inte.
- **Var:** `hiding_depth` i `sim/stations/base.py`, `below` i `layer.py`, `_attack_target` i `navigation/steering.py`, `_looked_in_vain` i `officer.py`, `inside` och `_settle_proposal` i
  `navigation/bottom.py`, `window_missed` i `sim/campaign.py`, `nyFranStaben` i `web/client/src/main.ts`. **Tester:** `tests/test_utl13_helheten.py`, `test_orakel.py`, `kortfil.test.ts`.
