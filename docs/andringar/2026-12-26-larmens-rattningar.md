## 2026-12-26 – Felen bakom nattens larm är rättade (LA1)

- **I spel:**
  - Radion ber inte längre om periskopdjup medan navigatören mäter öppningen i isen, och inte om masterna när båten ligger stilla under nyis: antennen kommer inte igenom.
    Stänger sambandstiden säger hon varför ("Det är nyis ovanför …", ny fras på svenska, engelska och ryska).
  - Duellen och avledningen får sina tre timmar från det att telegrammet hörs, inte från det att staben skrev det.
  - Det första uppdragets påminnelse vänder inte ett råd från en annan station som kaptenen just följt.
  - Gamla kvitton ("smygmotor") sägs inte när kaptenen kommer tillbaka efter en vila.
  - Medan djuproden sitter fast står kaptenens beordrade djup kvar, och båten går tillbaka dit när de är loss.
  - Är båten redan uppe för fraktfartyget stannar den uppe till sju sjömil (förut fem): plottets läge hoppar när fartyget byter beteckning.
- **Mätt och inte infört:** samma villkor upp som ned nära en trolig jagare, och en längre titt i grov sjö (siffrorna i `kalibrering/README.md`, Larmens rättningar).
- **Oraklet:** starpoms "Verkställ" till olika råd, råd med olika order, den tillfälliga farten, den trånga råken, kursen från grundet och båten som väntar på kaptenens svar larmar inte längre
  i onödan. Varje undantag har ett test åt båda hållen.
- **Var:** `sim/stations/radio/station.py`, `sim/campaign.py` (`deliver`), `sim/stations/first_mission.py` (`_turns_followed`), `sim/sea.py` (`_drop_stale`), `sim/ownship.py` (`_trim_step`),
  `sim/stations/steps.py` (`FREIGHT_STAY_NM`), `kalibrering/orakel.py`, `varldsorakel.py`. Tester: `tests/test_larmens_rattningar.py`.
