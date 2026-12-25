## 2026-12-25 – Provköraren prövar hytten, utloggningen, vilan och sparandet mitt i varje uppdrag (ST7)

- **Vad:** ett uppdrag spelas till ett bestämt skede (ordern kommen, första rådet, framme, väntar på svar). Där går kaptenen till hytten, loggar ut, låter båten
  vila eller får havet sparat och inläst, var och en på sin egen kopia av havet. Förut skedde övergångarna när fröet sade det, och sällan mitt i ett uppdrag.
- **Larmen:** en rad som är för gammal när den sägs, ett ord om en sambandstid som är förbi, ett råd om ett uppdrag som är slut, staben och besättningen oense om
  uppdraget, fel befäl, samma telegram igen, en klocka som står, och ett inläst hav som går en annan väg än det som aldrig sparades. Ett uppdrag där ingen övergång
  gick att pröva är rött. Ett nytt slag av uppdrag måste stå i listan (`tests/test_overgangar.py`).
- **Provat bakåt:** på koden före `861e4a21` hittar provet de gamla sambandsraderna efter vilan (7 larm i 5 spel), som rättades där.
- **Provat på utläggning 13:** alla 17 uppdragen, frön 1–6, 397 övergångar på 779 speltimmar, och på frö 1 alla fyra sätten i varje skede (259 övergångar).
  Sparat och inläst gick alltid samma väg. Vilan släppte igenom gamla rader (rättat, se posten om orden efter vilan). Resten är råd som krockar och faror utan råd,
  och de flesta kommer lika vilket sätt kaptenen än är borta på: `docs/TODO.md`.
- **Var:** `kalibrering/overgangar.py`, `skytt.py haven övergång=alla`, `kalibrering/README.md`. Natten kör det med ett nytt frö varje dygn. Spelet är orört.
- **Prövas inte:** serverns egen omstart (`server/omrade.py`), och uppdrag som följer av en annan båts rapport för sig.
