## 2026-12-24 – Sänder vi igen från samma plats söker de där (RA5)

- **I spel** (bara i världens hav):
  - **Långa eller täta sändningar från samma plats** visar fienden att någon håller till där. Pejlingarna läggs ihop till en skarpare,
    och jagarna söker i en tätare ring kring platsen, och längre. Vid tre sändningar på två timmar, eller två minuter i luften,
    kommer en andra grupp, i kris och krig, tidigast 20 minuter efter den första. Under isen gör ubåtarna likadant. En annan båts jakt
    blir inte längre av era sändningar, och i passen räknas ingen plats.
  - **En kort rapport och sedan bort** är som förut. Den som gått åtta sjömil är på en ny plats.
  - **Radiomannen varnar före:** i sitt eget förslag, och med en fråga en gång per plats när kaptenen själv beordrar sändningen.
    `ja` sänder ändå.
  - **Efteråt säger han varför de kom:** "troligen" när de har oss, "kanske" när en ny jagare hörs nära platsen. Om de pejlat oss
    vet han aldrig, och en enda kort sändning får inte skulden. Har ni skjutit eller pingat strax före, eller var jagaren där redan, säger
    han inget eller bara "kanske".
  - **Uppgiftens rapport hålls kort:** blir hela rapporten 60 s eller mer föreslår radion bara kontakten staben frågat om (34 s),
    och spaningens rapport om styrkan får högst tre kontakter (58 s).
- **Var:** `sim/pejlplatsen.py` (regeln, delad), `campaign.py` (`_spot`, `_search`, `_second`), `stations/radio/spot.py` (varningen,
  frågan, förklaringen).
- **Kalibrering:** 1 152 spel, alla fyra hav, kris och krig. Den som sänder normalt märker inget (förluster 3 ⇒ 3 av 192). Den som sänder tätt
  från samma plats får fler grupper efter sig (1,6 ⇒ 2,1 per spel, förluster 27 ⇒ 25 av 192). Under isen kommer då en andra ubåt (ubåtsminuterna nära båten +36 %); i de
  öppna haven gör de extra grupperna ingen mätbar skillnad i hur länge jagarna är nära. `kalibrering/README.md`, Sändningarna och jagarna.
- **Prov:** `tests/test_pejlplatsen.py`; `kalibrering/sandningar.py` (i Actions: `matning_ci.py sändningar`); boten `sänder` i provköraren för haven
  (`skytt.py haven bot=sänder`), som också sänder i passen.
