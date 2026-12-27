## 2026-12-27 – Patrullen dag för dag också för den som var borta (LB4)

- **I spelet:** slutade båten medan du var utloggad, eller laddade du om sidan innan du läst klart slutet, visar menyn nu patrullen dag för dag efter beskedet och facit: samma dagar, samma
  framlyfta rapporter och samma "Ur dagens logg" som i slutrapporten. På svenska eller engelska efter vad du valt när du kommer tillbaka, på dator och telefon. Den ligger kvar tills du stängt den.
- **Ett besked från före utläggningen** har ingen berättelse och slutar med facit, som förut.
- **Var:** `server/berattelser.py` (ny), `Area._end_post`, `overgivna.py`, `Server._told_days`, `net.days_of`, klientens `vyer/slutet.ts` (steget `dagarna`). Havets process bygger den på båda
  språken ur båtens logg, och den ligger i en egen fil per besked hos lobbyn, lika länge som beskedet. Inget kaptenen skrivit följer med (`docs/SERVER.md` § 3, menyns sida Det servern sparar).
  `EPOCH` är oförändrad, och ingen migrering behövs.
- **Mätt:** 14 kB per besked på disken. Med 500 väntande besked 6,9 MB på disken, inget i lobbyns minne, och `overgivna.json` är 0,48 MB som förut.
- **Prov:** `tests/test_berattelser.py`, `web/client/test/slutet.test.ts`, `e2e/slutet*.spec.ts` (båda språken, och det riktiga slutet över servern).
