# Uppdrag: utläggning 15 (kaptenen: ja till alla förslagen, 2026-12-26)

Bygger på `0f741c17` (utläggning 14). Utläggningen själv kräver kaptenens ord. Världarna börjar inte om; nytt fält som sparas ⇒ migrering.

## AN1. Råden hjälper kaptenen ända fram till skottet

Utredningen (25 anfall): undanmanövern avbryter anfallet och tar båten till 200–280 m när eskorten pingar, också när stora fartyg är 3–5 nm bort.
Därifrån går det inte att skjuta (högst 100 m och 12 knop), och konvojen passerar sedan nära.

- Har kaptenen en anfallsorder, eller själv valt ett mål, och skottet är nära (mätbart: avstånd, lösning, tid), stöder råden anfallet: djup där
  det går att skjuta, tyst fart, kurs som stänger avståndet, och "skjut först, vik undan sedan" när det är klokare. Rapporten säger varför.
- Bevara båten går fortfarande först: sjunkbomber, en torped i vattnet eller en jagare på anfallskurs nära ger undanmanöver som i dag.
- Vapenavfyring föreslås aldrig som ja-order (CLAUDE.md, princip 5). Rådens ordning och regeln om 10 minuter gäller.
- Krav: fler skott och fler lösta anfall för en bot som följer råden, parat på samma frön (minst 30 anfall på nya frön), och förlusterna inte
  tydligt högre. Stiger de: bygg det mildare, eller lämna det och skriv varför.

## AN2. Sonarens "pingtakten har ökat kraftigt" när ingen har kontakt

Troligen slås två eskorter i nästan samma bäring ihop till en. Visa det först (Norska havet frö 5, 11, 14 i utredningen). Rätta så att larmet
bygger på en och samma sändare, eller säger osäkerheten. Sonaren får inte veta mer än den hör. Krav: färre falska larm, och inget sant larm som
kommer tydligt senare.

## AN3. Marginalen under skiktet i djupråden

Råden lägger båten 6–10 m under skiktet. Skiktet rör sig över dygnet och mätningen åldras. Mät först (flera hav, natt och dag, krig, parade frön):
hur ofta hamnar båten över skiktet efter ett följt råd, och vad ger 10, 15 och 20 m i jagad tid och förluster? Ändra bara om mätningen visar en
vinst. Skjutdjupet och bottnen går före.

## LA1. De riktiga felen bland nattens larm

Provkörningen 2026-12-26 (36 larm på 3 558 speltimmar). Utredningen säger vilka som är fel; de rättas här, falsklarmen rättas i oraklet eller skrivs i `KNOWN`.

## ST4. Kopian före varje byte, på servern

Skripten är byggda och granskade (`deploy/k114-byt`, `k114-backa`, `k114-gemensamt`). De installeras för hand, efter utläggning 14 och före 15
(`docs/SERVER.md` § 5), när ingen spelar.

## HE1. Rapporten väntar medan en helikopter pingar nära (kaptenen: ja, 2026-12-26)

I karibien krig ja 212 gick båten upp för rapporten medan en helikopter letade i närheten, och ned igen 80 s senare. Besättningen ska vänta med rådet om
rapporten så länge en pingande helikopter hörs nära (bara det sonaren hör). Mät först, parat: rapporterna ska ändå komma fram i tid, uppdrag med
sluttid och spaningen får inte missas oftare, och väntan har en övre gräns. Kommer rapporterna inte fram: bygg det inte, och skriv varför.
Byggs efter AN1 (samma råd). Tre lugna minuter efter en jakt ändras inte.

## DO1. Dokumentationen städas (kaptenen: ja, 2026-12-26)

- Avslutade planer och uppdrag flyttas med `git mv` till `docs/historik/` (en kort README där säger vad som är vad). Inget raderas. Det som
  `CLAUDE.md` pekar på ligger kvar: den ändras inte. Alla hänvisningar i kod, tester och dokument följer med, och trasiga rättas eller märks som historia.
  Står något i en avslutad plan som fortfarande gäller och inte finns i systemdokumenten, flyttas det dit först.
- `docs/KO.md`: det som gjorts stryks; utläggning 13 och 14 är ute.
- Kalibreringen delas sist, när de andra delarna är inslagna: `kalibrering/README.md` har gällande värden och varför, `kalibrering/HISTORIK.md` de äldre mätningarna.

## SU2. Suliko bort (kaptenen, 2026-12-26)

Klart: Suliko är borttagen ur startmenyn, radiohytten, klienten och ljudfilerna. Radio Moskva läser bara nyheter.
