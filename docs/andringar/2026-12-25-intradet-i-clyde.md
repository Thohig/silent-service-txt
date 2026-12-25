## 2026-12-25 – I Clyde går avståndet till fienden först när en båt går in

- **I spel:** den som går in i Clyde i krig har minst 5 sjömil till närmaste fientliga fartyg, också när havet gått några timmar och är fullt.
  Undantaget är när jagare täcker hela mynningen: då finns ingen sådan plats, och båten tar den som ligger längst bort (4,6 sjömil i ett uppställt läge).
  Förut vägdes gränsen mot avståndet till de andra båtarna, och i ett trångt hav blev det en patrullbåt eller en jagare på 3,5 till 5 sjömil.
- **Så går det till:** gränsen går före avståndet till de andra båtarna. Räcker inte försöken på måfå prövas hela det djupa vattnet kring
  inträdesplatserna, och båten tar platsen längst från de andra. Finns ingen plats alls går patrullbåten i vägen hem i hamn, som när beredskapen
  sjunker, men bara om den varken söker eller har någon, inte är med i ett uppdrag och ingen spelare kan se den, höra den eller ha dess radar på
  radarvarnaren. I krig pingar patrullbåtarna ofta när jagare är ute, och då går de sällan hem. Inget av detta hände i mätningen.
- **Efter en förlust:** två kaptener som förlorat var sin båt i Clyde kunde få exakt samma plats och kollidera, för bara avståndet till den förra
  båtens slut räknades. Nu räknas de andra båtarna också: 26 inträden, under 1 sjömil 14 ⇒ 0 (närmast 0,0 ⇒ 4,5). Slutade båten så långt upp i
  firthen att 30 sjömil går att nå gäller det fortfarande först (24 av 26), men aldrig inom 1,5 sjömil från en annan båt.
- **Mätt**, åtta krigshav med fyra botar, 47 lägen efter 1 till 4 timmar, fyra båtar in efter varandra i varje läge, samma lägen före och efter:
  inträden under 5 sjömil 70 av 188 ⇒ 0 av 188 (närmast 3,5 ⇒ 5,0). Den första in i varje läge: 2 av 47 ⇒ 0.
- **Priset:** i det trängsta kan två båtar börja närmare varandra. Under 3 sjömil 1 ⇒ 13 av 188, närmast 2,9 ⇒ 1,6; medianen 4,8 ⇒ 4,7. Bara när
  minst fyra båtar redan är ute och jaktgrupper ligger i mynningen; för den första in i varje läge är det som minst 4,1 ⇒ 4,6.
- **Oförändrat:** de andra haven och passen (samma platser i 40 hav med fienden utspridd, `entry.FIRM` är bara Clyde) och scenarierna (fingeravtrycket). Hav som
  sparats före ändringen har regeln direkt.
- **Var:** `sim/entry.py` (`place` med `firm`, `_sweep`, `enemy_nm`), `sim/undan.py` (`make_way`, `unnoticed`), `AreaDef.clear_firm`,
  `WorldTheatre.entry_place`. `entry.FLOOR_NM`. Tester: `test_entry.py`.
