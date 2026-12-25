## 2026-12-25 – Starpom ringer innan han går upp för en rapport

- **Ring först:** är en rapport det enda skälet att gå upp till periskopdjup ringer starpom kaptenen före uppgången, och båten stannar på djupet tills
  kaptenen sagt ja. Förut gick han upp på eget beslut och frågade där om sändningen, som bara kaptenen får besluta om. Säger kaptenen nej eller svarar han
  inte händer ingenting, och samma fråga kommer högst var tionde minut. Är kaptenen utloggad stannar båten nere, och det står i lägesrapporten när han
  är tillbaka. Bilden, titten, fixen och sambandstiderna är som förut.
- **Ned igen:** har frågan om sändningen stått obesvarad i tio minuter med båten uppe går starpom ned igen och säger det. Upp för samma rapport går han
  bara när kaptenen sagt ja. Han stannar uppe om något annat kräver det, eller om kaptenen själv beordrat djupet per telefon.
- **Var:** `sim/stations/report_ascent.py` (ny) och `FirstOfficer.on_suggestion` i `starpom.py`, `masts_for_task` i
  `steps.py`. **Tester:** `tests/test_starpom_rapport.py`.
