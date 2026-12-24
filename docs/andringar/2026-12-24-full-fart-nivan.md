## 2026-12-24 – Full fart genom passen: nivån tillbaka på 17 %, och granskningens sex fynd

- **I spel:** 28 knop hela vägen genom ett pass i krig kostar båten i ungefär vart sjätte pass. Med rättelserna i utläggning 8 hade det sjunkit till vart
  elfte. Mattan mot en snabb båt är nu fyra gånger så lång (`CARPET_F`). Den som saktar när jakten märks, följer råden eller smyger klarar sig som förut.
- **Rättelserna som redan är ute (utläggning 8):** besättningens råd i ett pass är aldrig fortare än 10 knop, så den som följer dem tas inte för en snabb
  båt; en uppmätt fart gäller i fem minuter från att den mättes; två täta ekon ger ingen fart; regeln gäller bara i krig; linjens fel växer med
  avståndet och krymper medan båten hörs; och starpom säger en gång att det troligen var farten de hörde.
- **Var:** `sim/passteatern.py`, `sim/stations/passage.py` (`PASS_RUN_KN`, `_speed_heard`). **Tester:** `tests/test_passet.py`.
- **Mätt:** 65 av 384 förlorade på frön som inte valt nivån; `kalibrering/README.md`, "Full fart".
- **Mätverktyget:** `matning_ci.py passet` tar också botarna `rusa` och `ångra`.
