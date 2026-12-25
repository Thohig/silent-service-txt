## 2026-12-25 – Kriget kan bryta ut av händelser som ingen spelare styr

- **Oftare krig:** i ungefär sex världar av tio bryter kriget ut av sig självt under krisen: den 24 i 15 %, den 25 i 10 %, den 26 i 10 % och den 27 i 25 %.
  Resten löses den 28 som förut. Händelserna är spelets påhitt: ett lastfartyg som sänks vid karantänlinjen, eld mot ett tankfartyg, strid på
  Atlanten, ett anfall mot luftvärnet eller en luftstrid över Kuba. Spelarnas skott kan fortfarande tippa läget tidigare, med samma regel.
- **Bestämt från början:** utfallet dras ur världens nummer och ett hemligt tal på servern (det går inte att räkna ut i förväg), är detsamma i alla hav och efter en omstart, och påverkas inte av spelare eller medbåtar. Världen som
  går på servern fortsätter; bara det i dess öde som ligger framför den kommer. Andelarna står på ett ställe (`WAR_ODDS`).
- **Radion varnar:** två till fem timmar före hårdnar läget i stabens telegram och på Radio Moskva, men lika ofta de dagar det inte blir krig: hälften av varningarna stämmer.
  Varningen och dagens telegram tar inte bort varandra ur kön.
- **Den som ligger djupt vet inget:** telegrammet om kriget, med orsaken och att fiendens fartyg får angripas, når den som har antennen uppe eller flytkabeln vid ytan genast,
  och den som ligger djupare vid nästa sambandstid eller så fort den kommer upp. Det gäller också ett krig som spelarna tippat; förut nådde det alla på en gång på alla djup.
  Översiktens "Tiden ut" avslöjar det inte heller. I passen, som inte har några sambandstider, kommer det genast. Moskva tiger i en timme och säger sedan varför.
- **Slutrapporten** säger vad som utlöste kriget, och att krisen i verkligheten löstes den 28 oktober.
- **Mätt:** 1 000 världar utan spel gav krig i 60,2 %. Siffrorna och genomspelningarna: `kalibrering/README.md`, Kriget som ingen spelare styr.
- **Rösten saknas:** de tio nya sändningarna är text tills de spelats in på Macen (`web/spela_in_radio.py`, `docs/TODO.md`).
- **Var:** `sim/utbrottet.py` (ny), `epok.py`, `krisdagar.py`, `server/varldslaget.py`, `WorldTheatre.urgent`, `RadioStation.hears_staff`. **Tester:** `tests/test_utbrottet.py`.
  **Mätning:** `kalibrering/utbrottet.py`.
