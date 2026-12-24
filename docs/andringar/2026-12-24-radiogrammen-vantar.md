## 2026-12-24 – Stabens första radiogram väntar tills ordern är läst

- Kaptenen såg radiogrammen komma samtidigt som, eller före, den hemliga ordern när man går in i världen. De kom 7–8 s efter
  inträdet i alla fyra haven, och ordern tar längre tid än så att skriva ut. Nu kommer de efter 90 s (`passage.ORDERS_S`), och
  starpoms rundtur kan skjuta på dem längre, som förut. Kriget och överenskommelsen väntar också medan ordern läses.
- Också ett sambandstillfälle som är öppet medan kaptenen läser väntar (`PassageStation.reading`, `radio/reception.py`), och stänger det
  under tiden säger ingen att vi missade det. En omplacering kommer som förut genast: den är en order till båten som är ute.
- Sonar samlar de avlägsna pingarna tills ordern kommit (110 s, förut 60): styrkan ordern gäller läggs ut då, och hennes eskort gav annars en rad
  till direkt efteråt (36 av 115 spel, nu 0).
- Klienten: ordern står först i loggen också när kaptenen läser den så länge att radiogrammen hinner före (`Logg.skrivEfter`), med
  klockan från när den kom.
- Prov: `tests/test_intradet.py` (de fyra haven, vändpunkten och ett öppet sambandstillfälle, sparat mitt i), `web/client/test/skarm.test.ts`.
