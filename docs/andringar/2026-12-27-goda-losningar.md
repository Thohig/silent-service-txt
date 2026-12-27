## 2026-12-27 – "God lösning" sägs senare, och är sällan fel (förslag, väntar på kaptenens ja)

- **I spelet:** plottet säger "god" först efter tio minuters bäringar, om inget avstånd mätts med periskop, radar eller aktiv sonar. Till dess är lösningen högst osäker. Förut kunde en jagare på 4,2 sjömil sägas ligga
  på 0,6 (god) några minuter efter vår gir, och torpedrummet sa "vi har skjutlösning" direkt efteråt. Det beskedet kommer nu ungefär 40 procent färre gånger. Du kan fortfarande skjuta på en osäker lösning.
- **Svårare eller lättare:** svårare i krig för den som väntar på "vi har skjutlösning". En bot som bara skjuter då sänkte 33 fartyg i stället för 45 (122 par spel). Ungefär hälften av beskeden som försvann var rätta, och också
  skott på fel avstånd träffade ofta. Vill du skjuta tidigt gör du det på en osäker lösning, eller mäter avståndet först. I gengäld är "god" sällan grovt fel.
- **Första uppdraget:** benet är för kort för en god lösning. Starpom berömmer det nu också när plottet vet mer än före giren.
- **Orsaken:** girade målet strax efter att vi själva girat tog plottet dess rörelse för vår parallax, och avståndet blev för kort. På så kort tid kan plottet inte pröva om målet girat. Dessutom räknades osäkerheten på
  korta fönster ur ett annat, längre avstånd än det plottet sa, och blev för liten.
- **Mätt** (ja-boten, sex hav, 121 spel på nya frön): goda lösningar grovt fel 22 ⇒ 7 procent, för nära 42 ⇒ 5 stycken, i Norska havet 30 av 57 ⇒ 3 av 30. I samma spel blev de rätta goda lösningarna 10 procent färre (225 ⇒ 202).
  440 anfall: genomförda 48 ⇒ 46, förlorade båtar 3 ⇒ 2, en skillnad som kan vara slump. Scenarierna: samma utfall.
- **Var:** `GOOD_MIN_SPAN_S` i `sim/knowledge.py` (`_settled`), kovariansen i `sim/tma.py` (`_fit`). Siffrorna: `kalibrering/README.md` (Goda lösningar som var för nära). `EPOCH` är oförändrad, ingen migrering.
