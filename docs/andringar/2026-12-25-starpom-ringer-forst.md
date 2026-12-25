## 2026-12-25 – Starpom ringer innan han går upp för en rapport

- **Ring först:** är en rapport det enda skälet att gå upp till periskopdjup ringer starpom kaptenen före uppgången, och båten stannar på djupet tills
  kaptenen sagt ja. Förut gick han upp på eget beslut och frågade där om sändningen, som bara kaptenen får besluta om. Säger kaptenen nej eller svarar han
  inte händer ingenting, och samma fråga kommer högst var tionde minut. Är kaptenen utloggad stannar båten nere, och det står i lägesrapporten när han
  är tillbaka. Bilden, titten och fixen är som förut, och sambandstiderna när de kräver masterna; räcker flytkabeln på 40 m ringer han.
  Kaptenens ja eller nej gäller i en timme, fast förslaget annars går ut efter fem minuter.
- **Ned igen:** har frågan om sändningen stått obesvarad i tio minuter med båten uppe går starpom ned igen och säger det. Upp för samma rapport går han
  bara när kaptenen sagt ja. Han stannar uppe om något annat kräver det, eller om kaptenen själv beordrat djupet per telefon,
  och när fraktfartyget eller ankarplatsen är nära tar han bilden först. Loggar kaptenen ut med frågan obesvarad räknas de tio minuterna från dess.
  Varje rapport får egna tio minuter: öppnar en sambandstid medan en äldre fråga står obesvarad ligger båten kvar för lägesrapporten, och säger kaptenen
  ja till vägen upp ringer telefonen alltid om själva sändningen där uppe. Säger kaptenen nej ringer han inte om samma
  rapport vid varje påminnelse från radion.
- **Avståndet till eskorten:** är kaptenen utloggad i ett anfall går starpom inte rakt in mot konvojen. Han håller cirka 5 sjömil till eskorten, så långt plottet
  och stabens läge räcker, annars så nära vägen till målet det går, och säger nej till att gå till skjutläget. Uppdraget ger han inte upp. Lägesrapporten
  säger det när kaptenen är tillbaka. Lyssningen akterut och plottets mätben får löpa klart, och han vänder inte fram och tillbaka: sin egen gir ändrar han inom fem minuter bara om det ger minst en halv sjömil. I hytten är det som förut.
- **Var:** `sim/stations/report_ascent.py` (ny) och `FirstOfficer.on_suggestion` i `starpom.py`, `masts_for_task` i
  `steps.py`, `sim/stations/keep_off.py` (ny). **Tester:** `tests/test_starpom_rapport.py`, `tests/test_starpom_avstand.py`.
