## 2026-12-24 – Sänder vi igen från samma plats söker de där (RA5)

- **I spel** (bara i världens hav):
  - **Långa eller täta sändningar från samma plats** visar fienden att någon håller till där. Pejlingarna läggs ihop till en skarpare,
    och jagarna söker i en tätare ring kring platsen, och längre. Vid tre sändningar på två timmar, eller två minuter i luften,
    kommer en andra grupp. Under isen gör ubåtarna likadant.
  - **En kort rapport och sedan bort** är som förut. Den som gått åtta sjömil är på en ny plats.
  - **Radiomannen varnar före:** i sitt eget förslag, och med en fråga en gång per plats när kaptenen själv beordrar sändningen.
    `ja` sänder ändå.
  - **Efteråt säger han varför de kom:** "troligen" när de har oss, "kanske" när en ny jagare hörs nära platsen. Om de pejlat oss
    vet han aldrig, och en enda kort sändning får inte skulden.
- **Var:** `sim/pejlplatsen.py` (regeln, delad), `campaign.py` (`_spot`, `_search`, `_second`), `stations/radio/spot.py` (varningen,
  frågan, förklaringen).
- **Kalibrering:** SIFFROR
- **Prov:** `tests/test_pejlplatsen.py`; `kalibrering/sandningar.py` (i Actions: `matning_ci.py sändningar`).
