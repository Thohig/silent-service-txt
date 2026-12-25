## 2026-12-25 – I Clyde börjar ingen båt inom 5 sjömil från fienden

- **I spel:** den som går in i Clyde i krig har alltid minst 5 sjömil till närmaste fientliga fartyg, också när havet gått några timmar och är fullt.
  Förut vägdes gränsen mot avståndet till de andra båtarna, och i ett trångt hav blev det en patrullbåt eller en jagare på 3,5 till 5 sjömil.
- **Så går det till:** gränsen går före avståndet till de andra båtarna. Räcker inte försöken på måfå prövas hela det djupa vattnet kring
  inträdesplatserna, och båten tar platsen längst från de andra. Finns ingen plats alls går patrullbåten i vägen hem i hamn, som när beredskapen
  sjunker, men bara om den varken söker eller har någon och ingen spelare kan se eller höra den. Annars, när jagare täcker hela mynningen, tas platsen
  längst från fienden. Det hände aldrig i mätningen.
- **Mätt**, åtta krigshav med fyra botar, 47 lägen efter 1 till 4 timmar, fyra båtar in efter varandra i varje läge, samma lägen före och efter:
  inträden under 5 sjömil 70 av 188 ⇒ 0 av 188 (närmast 3,5 ⇒ 5,0). Den första in, alltså den femte båten i havet: 2 av 47 ⇒ 0.
- **Priset:** i det trängsta kan två båtar börja närmare varandra. Under 3 sjömil 1 ⇒ 13 av 188, närmast 2,9 ⇒ 1,6; medianen 4,8 ⇒ 4,7. Bara när
  minst fem båtar redan är ute och jaktgrupper ligger i mynningen; för den första in i varje läge är det som minst 4,1 ⇒ 4,6.
- **Oförändrat:** de andra haven och passen (samma platser i 40 hav med fienden utspridd, `entry.FIRM` är bara Clyde) och scenarierna (fingeravtrycket). Hav som
  sparats före ändringen har regeln direkt.
- **Var:** `sim/entry.py` (`place` med `firm`, `_sweep`, `enemy_nm`), `sim/undan.py` (`make_way`, `unnoticed`), `AreaDef.clear_firm`,
  `WorldTheatre.entry_place`. Tester: `test_entry.py`.
