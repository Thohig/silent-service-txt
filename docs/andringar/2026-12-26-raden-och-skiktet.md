## 2026-12-26 – Råden och skiktet, anfallet som inte tog slut, och annat mellan delarna i utläggning 13

- **Ned undan radarn och flyget:** på natten ligger språngskiktet djupare än 60 meter, och rådet "djup 60" lade båten ovanför det, där hon hörs. I världen går råden nu
  under skiktet som sonar mätt det, och 20 meter under det när 60 inte räcker, om botten tillåter: oftast 90 meter på natten och 60 på dagen. Starpoms väg ned efter en obesvarad rapport också, när båten inte
  har något djup att gå tillbaka till. Mätt i Norska havet i krig, natt, 36 frön à 4 timmar: 10 förlorade på 60 meter, 1 på 90 (3 i versionen som ligger ute, på 60).
  Tiden som jagad är inte tillbaka: 31 procent ute, 43 på 60 meter och 41 på 90. Den som själv håller 60 meter mot sonars råd hörs på natten, som tänkt.
- **Anfallet tar slut:** en konvoj som bara setts i periskopet räknades fram för alltid. Navigatören styrde mot den i timmar, radion väntade på skottet, och vakthavande bad om samma
  titt tio gånger. Nu slutar navigatören efter 30 minuter utan att någon sett eller hört den (60 när plottet har baskursen och periskopet håller konvojen; en som sonar tappat stryker plottet efter 30) och säger det, och tre tomma titter i rad räcker.
- **Utanför havets kant** ber sonar och plottet bara om kurser nära vägen in, och navigatören säger inte "på väg ut" när vi redan går inåt.
- **Botten** föreslås inte medan ordern är att följa ett fartyg, söka upp ubåten eller hitta jagarna vid linjen, under ett anfall eller strax efter rådet om kursen mot ett uppdrag, om ingen jagar oss.
- **Under isen** säger radion att vi behöver öppet vatten i stället för "sänd rapport, så går den", och navigatören föreslår ingen fix när periskopet inte kommer upp. Fixen gäller också scenarierna.
- **Kursen mot ett mål som går ifrån oss** föreslår navigatören inte när den för oss ut ur havet: han bad oss vända in strax före och strax efter.
- **Anfall efter en missad sambandstid:** en båt som inte hört staben får ingen konvoj ur kalendern när staben inte vet var hon är, men väl en som läggs ut runt henne. En spärr mot
  alla anfall prövades och togs bort: 3 hörda anfall med den och 6 utan (32 spel à 5 timmar i krig, Karibien och Norska havet), inga strukna inom tio minuter och inga förluster i någondera.
- **Skiktet som stigit förbi oss** ger inte längre ett onödigt djupt råd (100 meter där 80 räcker).
- **Krigsutbrottet på långvåg** räknas som att båten hört staben: den som missat en order i krisen kan få ett anfall som första uppdrag i kriget.
- **Ny båt efter slutet, och Lämna båten:** klienten hämtar kortet för havet staben lär välja, så att servern slipper skicka det.
- **Provköraren:** upp för att lyssna och ned igen är inget vänt råd, och titter som inget visar räknas som tjat.
- **Scenarierna** är som förut (fingeravtrycket, alla lika). Sparfiler påverkas inte.
- **Var:** `hiding_depth` i `sim/stations/base.py`, `below` i `layer.py`, `_attack_target` i `navigation/steering.py`, `_looked_in_vain` i `officer.py`, `inside` och `_settle_proposal` i
  `navigation/bottom.py`, `_suggest_task_course` i `navigation/station.py`, `urgent` i `sim/campaign.py`, `nyFranStaben` i `web/client/src/main.ts`. **Tester:** `tests/test_utl13_helheten.py`, `test_orakel.py`, `kortfil.test.ts`.
