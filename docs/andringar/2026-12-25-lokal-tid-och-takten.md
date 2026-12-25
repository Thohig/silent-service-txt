## 2026-12-25 – Tiden i er egen klocka, och varför havet går fortare

- **Egen klocka:** är ni spärrad eller hemkallad står tiden då ni får komma tillbaka i webbläsarens tid, på svenska och engelska, inte i UTC. Den som är
  omplacerad, eller vars hav är stängt en stund efter slutet, såg redan sin egen tid.
- **Takten:** går ett delat hav fortare än ni valt står skälet på raden om takten, på datorn och på telefonen (fliken Läget): ni har ensamma hållit tiden
  under 5× i tio minuter, eller inte gett någon order på fem. Raden står så länge det gäller, säger hur ni ändrar det och nämner ingen annan. Förut
  stod bara varför havet gick långsammare.
- **Äldre sidor och servrar:** svaret har `kod`, `till` och `mall` bredvid texten. En äldre sida visar texten i UTC som förut, och den nya sidan gör det mot en
  äldre server. Texten i UTC visas också i timmen som upprepas när sommartiden slutar, där klockslaget annars kunde betyda två tider.
- **`staben ja` och `staben nej`** fanns redan i omplaceringen och de gemensamma uppdragen: frågan är struken ur `docs/TODO.md`.
- **Var:** `server/app.py` (`Until`), `web/client/src/besked.ts` (ny), `sim/taktfragan.py` (`Tempo.faster`), `vyer/takt.ts`. **Tester:**
  `tests/test_nej_med_tid.py`, `tests/test_taktfragan.py`, klientens `test/besked.test.ts` och `test/takt.test.ts`.
