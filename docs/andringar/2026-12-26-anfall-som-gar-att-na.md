## 2026-12-26 – Inga anfall på en konvoj som redan är borta (UT6)

- **I spel:** staben gav ibland order att anfalla en konvoj ur kalendern efter ett läge på båten som var timmar gammalt. Konvojen var då redan förbi, och uppgiften ströks
  som missad nästan samtidigt som ordern hördes. Nu ger staben inget anfall ur kalendern när den inte vet var båten är på 5 sjömil när. Den lägger i stället upp en konvoj
  runt båten, som när kalendern är tom, eller ger ett annat uppdrag. Det gäller också när kaptenen själv begär ett anfall, och medbåtarna och de gemensamma uppdragen.
- **Vår egen rapport:** ett mål som redan gått ifrån oss blir inte längre en order att anfalla det. Båten ska kunna komma inom 2 sjömil, tidigast 10 minuter efter rapporten.
- **En order som blivit gammal i kön** prövas igen när båten hör den. Når båten inte målet från det läge staben har, byts ordern mot en ny i samma sändning, eller mot att
  fortsätta patrullera. En konvoj som lagts ut runt båten den senaste halvtimmen prövas inte: den är där. Ordern i ett pågående gemensamt uppdrag byts aldrig för den ena.
- **Oförändrat:** aldrig ett anfall i fred och kris, aldrig samma mål åt två, högst ett nytt upplägg per båt var tredje timme och ett i taget,
  och scenarierna utanför världen. Inga nya fält i sparfilerna; hav sparade med utläggning 12 och med grenen går att läsa och spela vidare, också med en gammal order i kön. Staben räknar bara med lägen som båten rapporterat.
- **Mätt** (verktygsboten, 9 h i krig, frön 1–12 i Karibien och Norska havet, 24 spel var, före ⇒ efter): anfall som ströks inom 10 minuter från att ordern hördes 3 av 15 ⇒ 0 av 13.
  Före kom 3 av de 15 ur kalendern (alla tre ströks, efter 0, 0 och 4 minuter), ett ur vår egen rapport (missat efter tre timmar) och 11 var utlagda runt båten; efter var alla 13 utlagda.
  Andelen anfall 15 av 74 ⇒ 13 av 73 uppdrag (20 ⇒ 18 %), förlorade båtar 0 ⇒ 0, tiden som jagad 45 ⇒ 45 %, luckor över 30 min 13 ⇒ 13 %.
- **Säger inget om svårigheten:** verktygsboten löste inget anfall, varken före eller efter. Sju av de 13 pågick ännu när passet på 9 timmar tog slut.
- **Var:** `sim/campaign.py` (`_choose`, `_stale`, `_order_due`, `FRESH_S`), `sim/svaret.py` (`_meet_own`, `SHOT_NM`, `SHOT_AFTER_S`), mätningen `kalibrering/anfall_i_krig.py`
  (varje anfall för sig, `ut=`). **Tester:** `tests/test_uppdrag.py`, `tests/test_svaret.py`.
