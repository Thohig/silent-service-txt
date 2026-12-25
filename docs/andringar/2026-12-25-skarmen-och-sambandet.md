## 2026-12-25 – Småfelen på skärmen och i sambandet (utläggning 12, SM1, SM2 och SM5 punkt 1)

- **Lutningen** ryms i instrumentbandet från 1440 punkter och uppåt, på båda språken ("13,2° akterlig", "13.2° stern down"). Telegrafens
  "smygmotor" får också plats, med hela namnet.
- **Namnen i sjökortets kant** hålls inom kortet och skrivs aldrig över skalstrecket, rosen eller rutnätets tal. Två namn i samma hörn får båda plats, också på
  en liggande telefon där kortet är lägre än rosen.
- **"Kaptenen borta, vi väntar"** står på platsraden medan havet väntar in den som nyss försvann. Sedan står det starpom, som förut.
- **Telegrammen efter en omladdad sida:** de 60 senaste mottagna kommer tillbaka i loggen (staben, Radio Moskva, Washington), på spelarens språk. Aldrig
  våra egna rapporter. Det som inte är från i dag har
  dagen ("telegram från staben, 27 oktober"). Inget nytt sparas på servern, och en äldre sida mot en ny server, och tvärtom, går som förut.
- **Sambandet efter vilan:** kaptenen som kommer tillbaka får inga gamla sambandsrader ("Sambandstillfälle kl 20:08", "inga nya meddelanden till oss",
  "vi missade …"), och staben anmärker inte på en lägesrapport från en tid då båten vilade. En tid som ännu är öppen när båten väcks går att använda.
  Prövat i alla fyra haven, i fred och krig: 24 av 55 fall var fel före, inget efter.
- **Kursen på botten:** navigatören säger att vi blir kvar på botten tills vi får fart eller ett nytt djup, också när farten eller djupet på samma rad nekas.
  Nödblåsningen räknas som en väg upp när den verkligen går, och farten prövas mot maskineriet som raden byter till ("smygmotor, fart 12" nekas). Möteskursen räknas
  likadant: "kurs mot konvoj 1, stäng reaktorn, fart 12" gav mötet i 12 knop, fast farten nekades, och vid skadad framdrivning räknades smygmotorn som hel.
- **Radions råd att lämna platsen** gäller bara farten om kaptenen hunnit beordra ett större djup innan rådet sades. Förut tog ett ja båten upp igen.
- **Flytkabeln:** radion ber inte om fart 3 när båten bara passerar kabelns djup, på väg till masten eller ned.
- **Övningsduellen:** stabens startplats för den andra båten stämmer med ordern (avståndet på en sjömil när, och väderstrecket).
- **"Fören ligger an, föreslår back 2"** efter botten var redan rättat i utläggning 8: 18 lättningar i Karibien gav inget sådant råd, utan spärren alla 18.
- **Ordern som inte kom på tre minuter i Safari** (nattens körning på utläggning 10) gick inte att återskapa: 32 starter av 32 i WebKit i Actions, 16 genom
  `flerspel/` och 16 direkt, på cirka 4 s var. Inget är ändrat i spelet. Kommer det igen säger provet vad som stod på sidan och vilka hämtningar som hängde.
- **Mätt på samma frön, före och efter:** provköraren (492 spel, 3139 h) 60 nya larm mot 59 och 8 förlorade båtar mot 8. I sambandet för sig (96 spel, 378 h):
  4 förlorade mot 4, 85 missade sambandstider mot 85, 3455 förslag mot 3456, och bönen om fart 3 för kabeln 7 gånger mot 2.
- **Var:** `sim/telegrammen.py` (ny), `Seat` i `sim/net.py`, `web/client/src/vyer/logg.ts` och `kortritning.ts`, `RadioStation._after_rest` och
  `_deeper_ordered`, `ReceptionMixin._receive`, `NavigationStation._lying`, `sim/scenario/duell_ovning.py`. **Tester:** `tests/test_telegrammen.py`,
  `tests/test_samband_botten.py`, `tests/test_smafelen.py`, `loggbok.test.ts`, `sjokortsgrund.test.ts`, `oversikt.spec.ts`.
