## 2026-12-25 – Lasten syns per hav på servern (ST5)

- **Vad det betyder:** `k114-admin last` visar för varje hav processorn, eftersläpningen, minnet, hur länge sparandet tog och hur stor filen är, det senaste och dygnets
  högsta. Förut gick bara tjänstens summa att läsa. Inget i spelet ändras, inget om spelarna är med och inget syns på nätet.
- **I händelseloggen:** raden `last` en gång i timmen per öppet hav och när det stänger, och `sparning_lang` när ett sparande höll havet stilla över en sekund (högst en i timmen medan havet är öppet).
- **Kostnaden, mätt:** pulsen var femte sekund tar 14 µs mot 4 förut, ett sparande 1 µs mer av 60–110 ms och timraden 30 µs. Talen stämmer med `ps` och processens egen tid, också
  under systemd. På Mac är minnet tomt: det går inte att läsa på samma sätt.
- **Gränserna är orörda** (minne, processor, platser).
- **Var:** `server/last.py` (ny), pulsen och `Area.save` i `server/omrade.py`, `server/admin.py`, och ett svar på adminsocketen i `server/app.py`. **Tester:** `tests/test_last.py`.
