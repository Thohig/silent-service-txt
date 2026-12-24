## 2026-12-24 – Tappat nät i ett fullt hav: tillbaka till båten

- **I spel:** är alla åtta platser tagna och en kapten byter nät kommer han tillbaka till sin båt. Förut fick han "området är fullt" och
  hamnade i menyn, för hans egen döda anslutning räknades mot honom. Nu är svaret "båten har redan en kapten" tills servern märkt att den
  är död, och klienten försöker igen av sig själv. Detsamma när hela världen är full.
- **Var:** `Areas._full`, `AreaProcess.captains` (`server/omrade.py`). Test: `tests/test_overgivna.py`.
- **Mätt** (`tappad_i_fullt_hav.py`, frö 5, nord3, åtta inne): "området är fullt" i 48 s ⇒ "båten har redan en kapten" från första försöket,
  och inne i sin egen båt efter 58 s, när servern släppt den döda anslutningen (samma väntan som i ett hav med sju).
