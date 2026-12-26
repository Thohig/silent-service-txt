## 2026-12-26 – Bjud in en kamrat med en kod (BK1)

- **I spelet:** den som har en båt ute kan bjuda in en kamrat, i menyn eller ombord (på telefonen i Hytten). Han får en kod på sex tecken och en länk att
  kopiera. Koden gäller en person i 30 minuter och går att dra tillbaka. Kamraten öppnar länken eller väljer "Jag har en kod", ser båtens namn och havet, och säger
  ja eller nej. Han får en båt i samma hav, och staben ger de två uppdrag ihop (BK2) så snart båda är klara. Inbjudan säger att tiden i havet är gemensam.
- **Den som redan har en båt** behåller den. Är den i samma hav, eller på väg dit, blir de ett par när båda är inne. Är den i ett annat hav får han order dit av staben
  om han säger ja, med den vanliga överfarten. Säger han nej skickas inget.
- **Platsen** hålls i tio minuter från ja och räknas i havets och världens tak, som inte är höjda. Är det fullt får kaptenen veta det innan koden ges, och kan ge en ändå
  åt någon som redan har en båt.
- **Var kamraten går in:** 8–15 sjömil från den som bjöd in, med kursen mot honom. Kraven mot fienden, jaktubåtarna, djupet och de andra båtarna går före, så i Norska
  havet blir det ibland upp till 20. Mätt med åtta frön per hav, i fred och i krig: 60 av 64 inträden blev
  8–15 sjömil, och de fyra andra, alla i Norska havet, 16,7–19,8.
- **Det servern minns:** koden och vilka två som ska mötas, bara i minnet och aldrig i en logg. En omstart glömmer dem; båtarna är kvar, och kaptenen ger en ny
  kod. Tio fel koder i timmen från samma nät, sedan nej. Texterna: `docs/SERVER.md` § 3, "Det servern sparar" och README, skrivna före koden.
- **Gammalt och nytt:** en äldre klient märker inget. En ny klient mot en äldre server visar inga rader i menyn, och ombord säger den att servern inte kan än.
- **Är den andra inte där** får båda veta det. Är kaptenen inte ombord står det på inbjudan, och staben säger till kamraten att han kan börja själv. Kaptenens sida säger när
  kamraten är inne och väntar, med knappen Gå ombord. Kommer kaptenen aldrig (båten förlorad, i ett annat hav, inbjudan tillbakadragen) säger staben det till kamraten, utan skäl. Ska
  kamraten till ett annat hav säger inbjudan att det tar flera timmar och vilken väg, och staben genast att ordern kommer.
- **Efter granskningen:** den som löst in en egen kod kunde gissa andras utan att det räknades; platsen hölls kvar i tio minuter efter en tillbakadragen inbjudan; samma sista plats
  i ett stängt hav kunde lovas två; en kod som drogs tillbaka medan den löstes in gällde ändå; ett fel i ett möte stoppade de andra.
- **Rättat på vägen:** stabens skäl till havet i den hemliga ordern ("VARFÖR HIT") stod på svenska också för den som spelar på engelska.
- **Var:** `server/inbjudan.py`, `server/omrade.py` (`hold`, `_all_held`, `pair`), `sim/entry.py` (`place_beside`), `sim/net.py` (`beside`, `pair`, `ask_area`),
  `web/client/src/kamrat.ts`. **Tester:** `tests/test_inbjudan.py`, `web/client/test/kamrat.test.ts`, `e2e/inbjudan.spec.ts` (två webbläsare mot en riktig server,
  från koden till den gemensamma ordern) och `e2e/inbjudan.mobil.spec.ts`.
