## 2026-12-26 – Bjud in en kamrat, efter provet: ordern gäller, loggen följer med och orden stämmer (BK3)

Provet med två riktiga klienter, 136 spel med botar och en granskning av koden och integriteten. Siffrorna: `kalibrering/README.md`, *Två som valt att segla ihop*.

- **Den gemensamma ordern skrevs över.** Kom den samtidigt som stabens svar på det förra uppdraget ("fortsätt patrullera") läste besättningen svaret sist och glömde posten. Det
  hände i 5 av 8 spel där det första uppdraget togs. Svaret läses nu först (`paret._order_first`).
- **Seglar ni ihop med en kamrat erbjuds ni inte det första uppdraget:** det sköt upp den gemensamma ordern, som längst till 109 min. Nu 16–20 på samma frön.
- **Telefonens logg stod still efter ja till rundturen**, så att varken ordern eller frågan efteråt syntes. Rutan över flikarna byttes i samma ögonblick som svaret skrevs, och loggen
  trodde att kaptenen läste bakåt (`vyer/logg.ts`).
- **Är kamraten i ett annat hav** får han ordern att gå dit genast på långvåg, inte vid nästa sambandstid (under isen tog det en kvart vid skärmen), och inbjudan säger att
  resan tar en timme eller mer vid skärmen också i högsta takten.
- **Inbjudan i menyn** säger "har en båt i … men är inte ombord just nu" när kamraten varit inne och loggat ut, i stället för "är på väg".
- **Det servern sparar**, README och `docs/SERVER.md` § 3 säger nu vad den som har koden ser: båtens namn, havet och om kaptenen är ombord, och hur länge. Vad servern gör är detsamma.
- **Den sista platsen** i ett hav kunde lovas två när en inbjudan drogs tillbaka medan samma kamrat löste in en annan kod dit. Och mötet glöms sex timmar efter att koden använts; det kunde bli tio minuter till.
- **Småsaker:** mellanrum efter "Staben frågar" i översikten, och medbåtens "UNDER STABENS BEFÄL" på engelska i radistens fraser.
- **Tester:** `tests/test_paret.py`, `tests/test_inbjudan.py`, `web/client/test/logg-slutet.test.ts`, `e2e/mobil.spec.ts`.
