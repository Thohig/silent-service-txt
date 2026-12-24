## 2026-12-24 – Sjökortet: telefonen och farten (SK3)

- **I spelet:** samma kort på telefonen, med nyp och drag hela vägen ut till världskartan. Kortet ritas fortare än förut.
- **Mätt** (`web/client/mat_kortet.mjs`, en ritning, medianen av åtta): Clyde på datorn i 12 px per sjömil 42 ⇒ 4 ms, på en telefon med fyra gånger långsammare
  processor 118 ⇒ 15 ms, och längst ut 165 ⇒ 17 ms. Karibien på telefonen längst ut 78 ⇒ 7 ms.
- **Var:** land, kust och kurvor görs en gång (`vyer/fastlager.ts`) och flyttas sedan bara; `mobil/karta.ts` (nypet).
