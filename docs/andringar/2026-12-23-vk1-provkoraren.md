## 2026-12-23 – VK1: provköraren för haven

- **I spel:** ingenting ändrat. För den som bygger: botar spelar världens fyra hav och passen i fred, kris och krig, och larmar när spelet gör
  sådant granskarna förut fick hitta för hand (stilla under färd, råd som vänds, råd som inte går att följa, uppdraget oense, fiende vid
  inträdet, fara utan råd, sanningens id …).
- **Så körs den:** `skytt.py haven`, eller `matning_ci.py haven` i Actions (~3 min). `mot=<commit>` spelar en äldre commit med dagens regler,
  `uppdrag=<slag>` jämför förlusterna med uppdraget och utan. `provkorare.yml` kör den på pull requests som rör `sim/` och fullt på natten.
- **Beviset:** stilla under isen 25 larm i 8 av 9 spel före rättelsen av 9.5, 0 efter; ubåten vid inträdet i 22 av 32 spel före rättelsen av
  9.6, 0 efter; duellen i krig förlorade 13 av 24 mot 0 av 24 utan uppdraget före, 0 av 24 efter.
- **Nya larm** på 180 spel av version 6 med frön som reglerna inte ställts in på (91–92): 19 på 648 speltimmar, 0,59 per 20 h, äkta och falska.
  Med de kända rådkrockarna inräknade 0,96.
- **Rådens ordning märks:** råd åt var sitt håll 123 på 648 speltimmar före den, 23 efter (olika frön). De som är kvar står i `docs/TODO.md`.
- **Kända fynd räknas för sig** (`skytt.KNOWN`) och ger inte felkod. Råd som krockar står par för par; ett nytt par larmar.
- **Var:** `kalibrering/orakel.py` (`HavsOrakel`), `skytt.py`, `varldsorakel.py`, `matning_ci.py`. **Tester:** `tests/test_orakel.py`,
  `tests/test_varld_matning.py`.
