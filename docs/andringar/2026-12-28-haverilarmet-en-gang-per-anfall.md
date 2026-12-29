## 2026-12-28 – Haverilarmet ropas inte om för varje skada i samma anfall

- **I spelet:** under ett sjunkbombsanfall ropar maskin "Avarijnaja trevoga!" en gång, vid den första skadan. Skadorna som följer medan anfallet
  pågår sägs som "Fler skador!" (avdelningarna, komponenterna, läckan, den svåraste graden): första gången 10 sekunder efter haverilarmet, sedan högst
  var 30:e sekund, en svår skada eller en läcka redan 10 sekunder efter raden före (sedan 2026-12-29 högst tre rader i minuten: den fjärde väntar). Först när en minut gått utan en ny skada är nästa skada ett nytt haverilarm.
  Ingen skada blir osagd medan båten lever (sänks den hinner de sista inte sägas, som förut), och ingen ny fras: det är raden som redan fanns.
- **Felet:** fönstret för "samma serie" (10 s) var förankrat i seriens första skada och gled inte. En skada 13 sekunder efter den första började
  därför en ny serie med nytt haverilarm, och i ett anfall som varade en minut kom larmet fyra gånger (21:48:58, 21:49:11, 21:49:46, 21:49:58) med två
  "Fler skador" emellan.
- **Var:** `EngineeringStation.update` (`sim/stations/engineering.py`): serien räknas från den senaste skadan (`damage_last_t`, `DAMAGE_SERIES_S` 60),
  raden sägs `DAMAGE_MERGE_S` (10) efter larmet och sedan var `DAMAGE_MORE_S` (30; svåra skador och läckor 10), `damage_more_t`. `tests/test_damage.py` (tre nya
  tester). Regeln står i `docs/system/besattning.md`. `Game` och `World` är orörda; inspektionen av avdelningarna, provdjupet och det maskin känner av
  laddningen följer varje skada som förut.
- **Fyndet:** provköraren 2026-12-28, Clyde i krig, två båtar, frö 1: `upprepar` (damage 4 gånger på 60 s).
- **Mätt** (`varldsorakel.run`, två båtar, ja-boten, 3 h, två spel åt gången, samma frön före och efter): samma spel utan larmet, inga nya; haverilarmen
  5 ⇒ 2 och "Fler skador" 2 ⇒ 4 (21:49:08, 21:49:17 den svåra skadan i fjärde, 21:49:49, 21:50:17), alla åtta skadorna sagda. Tjugo andra spel
  (Clyde krig frö 2–17, Karibien krig frö 1–4): utfallen, oraklets larm (fyra, samma som före), svaren på förslag (1 027) och antalet rapporter av
  varje annan typ är lika i alla; tre båtar förlorade före och efter (Clyde frö 4, 5 och 14). I fem av dem (Clyde 3–7) blev ett haverilarm 12–43 s
  efter det förra ett "Fler skador". Över alla 21 spelen: haverilarm 49 ⇒ 41, "Fler skador" 18 ⇒ 25, skador sagda 74 ⇒ 74, provdjupet 44 ⇒ 44,
  inspektionerna 70 ⇒ 70. I Karibien kom ingen skada i de fyra spelen.
- **Granskningen** (samma dag): en lätt skada med läcka ("Vatteninträngning, skotten stängda") väntade på den långsamma raden, upp till 32 s; före
  rättningen sades den inom 12. Varannan lätt skada har en läcka (`OwnShip.apply_explosion`), så undantaget för svåra skador gäller nu också läckan.
  Omspelat med sanningens skador antecknade (`OwnSystems.alerts`), samma frön före och efter, två spel åt gången: Clyde krig frö 18–31 (två båtar,
  ja-boten, 3 h) längsta väntan för en läcka 26 ⇒ 12 s, haverilarm 29 ⇒ 29, "Fler skador" 25 ⇒ 25, sagda 57 ⇒ 57 av 62 sanna, utfall, svar, larm och
  övriga rapporter lika i alla 14; jagad med nej-boten frö 40–63: 32 ⇒ 13 s, haverilarm 123 ⇒ 123, "Fler skador" 81 ⇒ 83, sagda 231 ⇒ 231 av 270 sanna,
  alla 24 båtarna förlorade före och efter (frö 52: en stöt mer sagd, 20 ⇒ 21). Tätast tre "Fler skador" på 60 s (förut två). De osagda skadorna är
  de som samlats när båten sänks: talen "74 ⇒ 74" ovan jämför sagda med sagda, inte med de sanna. Kvar i `docs/TODO.md`: raden säger inte i vilken
  avdelning läckan är, och skadorna vid förlusten.
