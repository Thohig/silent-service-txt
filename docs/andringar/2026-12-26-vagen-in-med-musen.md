## 2026-12-26 – Vägen in: ett klick räcker, och orden en ny kapten möter (FT4)

- **Menyn på datorn:** ett klick på raden som redan är vald går vidare, som Enter. "Gå in i världen" är vald från början, så en ny kapten går ombord med ett klick; förut hände
  ingenting utan dubbelklick. Ett klick på en annan rad väljer den. Ett dubbelklick går vidare en gång, och dess andra klick gör ingenting med det som hann komma under pekaren
  (en sida, "Tillbaka till menyn"). Raden längst ned och beskrivningen säger det. På telefonen är det som förut: raden väljer, knappen startar, och ett dubbeltryck startar en gång.
- **Slutbladet över menyn** (båten slutade medan kaptenen var borta): ett dubbelklick på det stängde bladet och gick ombord i en ny båt, om raden "Gå in i världen" låg under
  pekaren. Felet är äldre än FT4. Nu räknas inget dubbelklick som började före menyn; ett eget klick på raden går in som vanligt.
- **Ordern på fjärrskrivaren:** ett klick skriver klart ordern, nästa tar befälet, och foten säger det. Klick den första halvsekunden räknas inte (de hör till menyn), inte heller ett
  dubbelklick eller ett klick just när ordern blev klar, och den som drar för att markera text klickar inte. Telefonens knapp har samma spärr.
- **"Flera båtar i samma hav …"** står i loggen i världen bara när en annan kapten är inne när ni tar befälet. Förut fick alla raden, också den som var ensam: klienten räknade havets
  platser. I ett rum för två (utvecklingsläget) står den alltid, för där väntar tiden på den andra. Uppgiften fanns redan i platsraden, så kontraktet är orört.
- **På engelska** stod tre saker på svenska: "INGEN KAPTEN ÄR DÄR NU" sist i ordern, steget "lyssna" i uppdragsrutan och "avd" över telefonens ubåt. De är nu "NO CAPTAIN IS THERE NOW",
  "listen" och "compts". Provet av ordboken hoppar över ord utan stor bokstav (de ser ut som nycklar) och ser inte versalerna i skälet; de prövas nu för sig.
- **Var:** `meny.ts` (`klicketGick`), `skarm.ts` (`fjarrklick`, `befalet`), `mobil/skarm.ts`, `main.ts` (`vanta`), `sim/en/ord_klient.py`, `ord_overfart.py`, `ord_sidorna.py`.
  **Prov:** `test/klicken.test.ts`, `e2e/klicken.spec.ts`, `e2e/klicken.mobil.spec.ts`, `e2e/slutet.spec.ts`, `test_a_new_captains_first_minutes_are_english`.
- **Bilderna:** `meny-morka` och `meny-ljusa` ändras (raden längst ned och beskrivningen) och görs om i Actions.
