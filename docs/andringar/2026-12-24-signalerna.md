## 2026-12-24 – KM3: färdiga signaler och signallampan

- **I spel:** en annan kapten i samma hav nås med åtta färdiga signaler, aldrig fri text. Med radio (`signal B-59 jagad`) är det en vanlig
  sändning med pejlrisk, framme vid mottagarens nästa sambandstid med läget då, högst en var tionde minut till samma båt. Mottagaren kan
  stänga av en båt (`signal B-59 av`). Möts två båtar i ytläge föreslår vakthavande signallampan (`signalera S-3`): båda får varandras
  namn, plottet heter sedan "S-3, B-59", och signalerna är framme på fem sekunder utan radio. På natten kan en jagare se blinket. Ligger
  stabens läge för en av våra båtar nära en ubåt i plottet säger plottet det en gång, och torpedrummet frågar före skottet.
- **Var:** `sim/signaler.py`, `sim/stations/radio/signals.py`, `sim/stations/lamp.py`, `Knowledge.maybe_comrade`, `DestroyerAI._emissions`.
  Testerna i `tests/test_signaler.py`.
- **Mätt:** utan andra båtar är spelet oförändrat (fingeravtrycket).
