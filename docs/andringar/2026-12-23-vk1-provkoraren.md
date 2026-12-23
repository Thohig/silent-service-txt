## 2026-12-23 – VK1: provköraren för haven

- **I spel:** ingenting ändrat. För den som bygger: botar spelar världens fyra hav och passen i fred, kris och krig, och larmar när spelet gör
  sådant granskarna förut fick hitta för hand (stilla under färd, råd som vänds, råd som inte går att följa, uppdraget oense, fiende vid
  inträdet, fara utan råd, sanningens id …).
- **Så körs den:** `skytt.py haven`, eller `matning_ci.py haven` i Actions (~3 min). `mot=<commit>` spelar en äldre commit med dagens regler,
  `uppdrag=<slag>` jämför förlusterna med uppdraget och utan. `provkorare.yml` kör den på pull requests som rör `sim/` och fullt på natten.
- **Beviset:** stilla under isen 25 larm i 8 av 9 spel före rättelsen av 9.5, 0 efter; ubåten vid inträdet i 22 av 32 spel före rättelsen av
  9.6, 0 efter; duellen i krig förlorade 13 av 24 mot 0 av 24 utan uppdraget före, 0 av 24 efter.
- **Nya larm** på 180 spel med frön som reglerna inte ställts in på: 23 på 648 speltimmar, 0,71 per 20 h.
- **Kända fynd räknas för sig** (`skytt.KNOWN`) och ger inte felkod. Dit hör alla larm om råd som drar åt var sitt håll, tills rådens ordning är
  inne: provköraren säger dem i rapporten men stoppar inte på nya sådana förrän raderna är strukna (`docs/TODO.md`).
- **Var:** `kalibrering/orakel.py` (`HavsOrakel`), `skytt.py`, `varldsorakel.py`, `matning_ci.py`. **Tester:** `tests/test_orakel.py`,
  `tests/test_varld_matning.py`.
