## 2026-12-25 – Vakthavande säger till när en jagare närmar sig medan Svansen håller oss över skiktet (UT10 punkt 4)

- **I spel:** i uppdraget att skaka av ubåten akterut smyger vi på 50 meter, över språngskiktet, och då föreslår ingen att vi går under det när en jagare kommer. Det är med
  avsikt, men ingen sa det. Nu säger vakthavande till: "Jagaren S-4 pingar starkt, den är troligen inom 5 sjömil. Vi ligger kvar över språngskiktet för uppgiftens
  skull", och vad det kostar att gå ned: där når jagaren oss sämre, men ubåten hör oss bättre och kan bli svårare att bli av med.
- **En gång per jagare**, och inget förslag: valet är kaptenens. Har de oss gäller jaktens råd som förut. Finns inget djup under skiktet där vi är sägs inget.
  Tappar plottet jagaren och finner den igen under en ny beteckning, inom en kvart och åt samma håll, sägs den inte en gång till, inte heller efter en lång jakt. Orden om att ubåten akterut hör oss sämst
  sägs bara när vi smyger på 50 meter: på 28 meter, eller på turbinen, stämmer de inte.
- **När:** plottet räknar jagaren som på väg mot oss (samma regel som beredskapen, med lösningens kvalitet i ordet), eller dess pingar är så starka att den troligen är inom fem sjömil.
  Bara i världens hav.
- **Var:** `TailMixin._tail_destroyer` i `sim/stations/tail.py`, `SonarRoom.pingers_within`, frasen `off.tail_destroyer`. Ingen migrering.
- **Mätningen** (uppdraget i Norska havet, krig och kris, frön 1–12, ja-kapten, tre timmar, bestämt i förväg): det sades i 3 av 24 spel, fyra gånger, för fyra olika
  jagare. I krig frö 7 kom det 11 och 3 minuter före stridslarmet, med jagarna 2,8 och 4,1 sjömil bort. I frö 12 (krig och kris) trodde plottet på en
  osäker lösning att jagaren var 0,6 och 1,3 sjömil bort, när den var 11: därför står lösningens kvalitet i orden, som i stridslarmet strax före. Utfallet var detsamma med och utan i alla
  24 spelen: 23 klarade uppdraget, 1 förlorades. Boten följer bara förslag, så vad en kapten vinner på att veta det säger mätningen inget om.
- **Tester:** `tests/test_norska_uppdrag.py`.
