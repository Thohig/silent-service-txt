## 2026-12-27 – Sonarens brus syns i vattenfallet

- **I spel:** bakom spåren i vattenfallet ligger nu bruset i lurarna: havets, eller isens, och vårt eget (SB1). I 5 knop är det mörkt, i 13 knop ljusnar hela fallet, och när vi saktar in
  mörknar det igen. Det gäller sonarvyn, instrumentens vattenfall och telefonen, i ljust, mörkt och rött. Ingen ny vy, order eller knapp.
- **Bruset avslöjar inget:** det kommer ur två tal som sonar redan räknar med, och aldrig ur fartygen. En kontakt som sonar inte hör syns inte, inte ens som en aning.
- **Svaga och tappade spår, pingarna och plottets lösning** är starkare än förut och har en mörk kant, annars drunknade de. Det som redan hade full styrka (starka spår, ∅, plask) har
  något lägre kontrast än utan brus, men minst 3:1 mot brusets medelstyrka. Isljud och drivstationen är fortfarande svagast, särskilt i rött ljus.
- **Rutnätet och strecken för våra girar** är ljusare när det brusar. **Döda sektorn** har svagare brus än runt om: där lyssnar vi inte, och en ljusare yta lästes som ett ljud.
- **Spelet är detsamma:** samma fingeravtryck i alla 24 scenarier på 3 frön. Sparfiler läses som förut; i en äldre fil är fallet svart bakåt tills timmen fyllts.
- **Kostar:** omkring 19 byte per sändning av 11–21 kB, 0,2–1,7 kB i sparfilen (högst cirka 9), 1,4 µs var femte spelsekund på servern. Sonarvyn ritas på 1,4 ms mot 1,2 (2,1 när en ny
  rad börjar), på en Mac. I en webbläsare utan fönster, strypt 4 gånger, tar konvojens vattenfall på telefonytan omkring 26 ms med rastreringen, mot 19 utan brus; kanten kostade
  först 18 av dem och kostar nu 2, sedan den blev rektanglar. Ingen riktig telefon är mätt.
- **Var:** `SonarStation._log_noise` i `sim/sonar.py`, `SonarView.noise`, `SonarItems` i `sim/remote.py`, `web/client/src/vyer/brus.ts` och `malaKant` i `sonarritning.ts`; `docs/system/vyer.md`
  (Sonarvyn). **Tester:** `tests/test_sonarbrus.py`, `web/client/test/brus.test.ts`.
