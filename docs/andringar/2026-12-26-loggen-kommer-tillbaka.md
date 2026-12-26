## 2026-12-26 – Loggen finns kvar när kaptenen kommer tillbaka (LB1, LB3)

- **I spelet:** laddas sidan om, loggar kaptenen in igen eller startar servern om står det besättningen sagt kvar i loggen, på spelarens språk, med datumet när den har flera dygn. Den följer
  med båten till ett annat hav, genom passen och när staben byggt om havet, och börjar om med en ny båt. Förut kom bara ordern och de senaste telegrammen tillbaka. Kaptenens egna order
  sparas inte och kommer inte tillbaka; kvittenserna säger vad som gjordes. Efter ett avbrott skrivs bara det som missades. Efter en överfart
  står klockslagen som de var när det sades, också när det nya havets klocka går efter; då backar klockan i loggen vid överfarten, ibland
  över midnatt. Har båten varit i flera hav står därför havets namn efter datumet ("21 oktober, Karibien"), och raderna i den ordning de sades.
- **Tak:** 400 rader per båt: de 150 senaste, och av de äldre telegrammen och de viktiga händelserna längst.
- **Var:** `sim/patrullogg.py`, `Logbook.log`, `Seat.connect` och `Seat.push`, `scenario/inpassering.py` (`bring_log`), klientens `Logg.tidigare`. `docs/SERVER.md` § 3 och menyns sida Det servern sparar
  säger det. Äldre sparfiler läses utan logg, och `EPOCH` är oförändrad.
- **Mätt** (Karibien i krig, 8 båtar, 3 h): sparandet 384 ⇒ 393 ms, filen 1,80 ⇒ 1,91 MB packad, 0,9 MB mer minne per hav. Fingeravtrycket är oförändrat (24 scenarier, två frön, 60 min).
- **Prov:** `tests/test_patrullogg.py`, `web/client/test/loggbok.test.ts`.
