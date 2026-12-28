## 2026-12-28 – Haverilarmet ropas inte om för varje skada i samma anfall

- **I spelet:** under ett sjunkbombsanfall ropar maskin "Avarijnaja trevoga!" en gång, vid den första skadan. Skadorna som följer medan anfallet
  pågår sägs som "Fler skador!" (avdelningarna, komponenterna, läckan, den svåraste graden): första gången 10 sekunder efter haverilarmet, sedan högst
  var 30:e sekund, en svår skada redan 10 sekunder efter raden före. Först när en minut gått utan en ny skada är nästa skada ett nytt haverilarm.
  Ingen skada blir osagd, och ingen ny fras: det är raden som redan fanns.
- **Felet:** fönstret för "samma serie" (10 s) var förankrat i seriens första skada och gled inte. En skada 13 sekunder efter den första började
  därför en ny serie med nytt haverilarm, och i ett anfall som varade en minut kom larmet fyra gånger (21:48:58, 21:49:11, 21:49:46, 21:49:58) med två
  "Fler skador" emellan.
- **Var:** `EngineeringStation.update` (`sim/stations/engineering.py`): serien räknas från den senaste skadan (`damage_last_t`, `DAMAGE_SERIES_S` 60),
  raden sägs `DAMAGE_MERGE_S` (10) efter larmet och sedan var `DAMAGE_MORE_S` (30; svåra skador 10), `damage_more_t`. `tests/test_damage.py` (två nya
  tester). Regeln står i `docs/system/besattning.md`. `Game` och `World` är orörda; inspektionen av avdelningarna, provdjupet och det maskin känner av
  laddningen följer varje skada som förut.
- **Fyndet:** provköraren 2026-12-28, Clyde i krig, två båtar, frö 1: `upprepar` (damage 4 gånger på 60 s).
- **Mätt** (`varldsorakel.run`, två båtar, ja-boten, 3 h, två spel åt gången, samma frön före och efter): samma spel utan larmet, inga nya; haverilarmen
  5 ⇒ 2 och "Fler skador" 2 ⇒ 4 (21:49:08, 21:49:17 den svåra skadan i fjärde, 21:49:49, 21:50:17), alla åtta skadorna sagda. Tjugo andra spel
  (Clyde krig frö 2–17, Karibien krig frö 1–4): utfallen, oraklets larm (fyra, samma som före), svaren på förslag (1 027) och antalet rapporter av
  varje annan typ är lika i alla; tre båtar förlorade före och efter (Clyde frö 4, 5 och 14). I fem av dem (Clyde 3–7) blev ett haverilarm 12–43 s
  efter det förra ett "Fler skador". Över alla 21 spelen: haverilarm 49 ⇒ 41, "Fler skador" 18 ⇒ 25, skador sagda 74 ⇒ 74, provdjupet 44 ⇒ 44,
  inspektionerna 70 ⇒ 70. I Karibien kom ingen skada i de fyra spelen.
