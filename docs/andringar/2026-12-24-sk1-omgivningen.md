## 2026-12-24 – Sjökortet: kusterna runt havet (SK1)

- **I spelet:** utanför havets ram visar sjökortet kuster, öar, grova djup, namn, handelsleder och vägarna till grannhaven, 300 sjömil åt varje håll och
  blekare än havet. Längst ut övergår kortet i världskartan. Havet man får gå i är lika stort som förut, och det är det ramen visar.
- **Var:** `web/omgivning.py` (Natural Earth, allmän egendom), `web/omgivning/`, `web/kortnamn.json`, `web/sjokortsfiler.py`; klienten `sjokortsdata.ts`,
  `vyer/kortgrund.ts`, `fastlager.ts`, `projektion.ts`. Servern och kortfilerna är orörda. `tests/test_sjokortsfiler.py`.
