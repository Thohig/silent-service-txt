## 2026-12-25 – Menyn röjer inte kriget för den som har en båt ute

- **I spel:** kriget når en båt på djupet först vid nästa sambandstid, men menyn sade det genast. Har du en båt ute visar menyn nu kris tills båten själv hört om
  kriget: stridsberedskapen, fjärrskrivaren, raderna om havet och världskartan, på dator och telefon och på båda språken. Inget säger att något fattas. Det gäller också när
  du vilar eller har lämnat befälet till starpom, och när båten är på väg mellan två hav.
- **Den som inte har en båt ute,** eller vars båt har slutat, ser kriget genast.
- **Också slutet:** menyn säger inte heller att världen snart är slut, för det räknas från utbrottet, och spelar båten klart en gammal värld säger den inte att den slutade i krig.
  Raden om havet säger "dygn 7", inte längre "dygn 7 av 14": havets längd ändras när kriget bryter ut.
- **Gränsen:** servern vet inte vem som frågar efter läget, så klienten avgör på det den sett ombord. Hör båten om kriget medan du är borta säger menyn det
  först när du varit ombord igen. I en annan webbläsare, där spelet inte känner till båten, syns kriget. En båt från före ändringen räknas som ovetande tills du går ombord.
  Efter den 28 oktober, när krisen annars är löst, går det att räkna ut: "kris, den 30 oktober" finns bara i krig.
- **Rättat på vägen:** havens beskrivning sade att bara kaptenerna kan skjuta krisen till krig. Sedan UT7 kan kriget komma av sig självt.
- **Var:** `utanKriget` i `web/client/src/meny.ts` (allt i menyn läser läget efter den), `k114.hort` i `minbat.ts`, `Klient.minnsKriget` i `main.ts`. Servern är orörd.
  **Tester:** `web/client/test/kriget_i_menyn.test.ts`.
