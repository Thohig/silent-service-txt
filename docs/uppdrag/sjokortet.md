# Uppdrag: sjökortet visar mer av världen, med fler detaljer (SK1–SK3, till utläggning 9; kaptenens beslut 2026-12-24)

Kaptenens ord: sjökorten ska visa en större del av världen, oavsett spelbar yta, och gärna ha mer detaljer.

I dag är korten 20–60 sjömil breda (karibien och norska 60, clyde 40, bjorno och giuk 24, nord3 20) och slutar vid havets kant. Läs `web/client/src/vyer/sjokort.ts`,
`web/client/src/varldskarta.ts`, `sim/chart.py`, `sim/chartfile.py`, `web/kortfiler.py` och `docs/system/vyer.md` (Sjökortet, Världskartan) först.

## SK1, omgivningen
- Kortet fortsätter ungefär 300 sjömil åt varje håll från havets mitt, med kuster, öar och namn på rätt plats (`AreaDef.place` är mitten). Havets gräns
  står kvar som en tydlig ram, och kortet utanför är blekare. **Den spelbara ytan ändras inte**, och inget i `World` eller på servern.
- Zoomas det ut hela vägen övergår kortet i världskartans blad, med grannhaven och vägarna dit (`sim/overfart.py`). Ingen ny vy.
- Kustlinjen: en källa som är fri att använda, till exempel Natural Earth (public domain). Skriv källa, version och licens i `web/README.md`, spara det
  förenklade utdraget och skriptet som gör det i repot. Statiska filer på Pages som hämtas vid behov, inte i startsidans storlek.
- Clyde har redan riktig kust i spelet: skarven mot omgivningen ska stämma. Där spelets land och den riktiga kusten skiljer gäller spelets inne i ramen.

## SK2, detaljerna
- Djupsiffror mellan kurvorna och svaga toner efter djup. I havet ur spelets egen botten, så att de stämmer när båten går på grund;
  utanför bara grova djup om det finns en fri källa, annars inga.
- Namn på uddar, öar, bankar och sund; bottens slag; kompassros; skalstock; kanter med latitud och longitud; farleder; noteringar i 1962 års stil.
- Detaljerna kommer efter zoomen, så att kortet inte blir plottrigt. Clyde har redan över 30 000 delar: lägg till minst där. Båda färgerna (ljust, mörkt).

## SK3, telefonen och farten
- Samma kort i mobilvyn, med nyp och drag. Mät ritningen före och efter på dator och telefon (Clyde är värst); den får inte bli märkbart trögare.

## Regler som inte får brytas
- Kortet visar bara det som stod på ett sjökort 1962 och det besättningen vet. Aldrig sanningen: inga fartyg, minfält, hydrofonlinjer, patruller eller
  andra spelares båtar som inte staben eller sensorerna berättat om. Bottens och djupens siffror får inte avslöja mer än kortet i spelet redan gör.
- Ingen ny vy och inget nytt i `ui/`. Fingeravtrycket ska vara oförändrat. Nya fasta delar får inte ändra numreringen i kortfilerna så att sparade hav eller äldre
  sidor slutar fungera: pröva en gammal sida mot en ny server och tvärtom, och `kalibrering/sparprov.py` (felkod 0).
- Startsidan högst 1 000 000 byte. Text i den enkla formen som resten av kortet; alla nya texter och namn i en lista i pull requesten, åt engelskan.

## Ramar
- Utgångsläge: `bygg/varlden` (utläggning 7 plus uppdragen). Läs `CLAUDE.md`. Rör inte `docs/KO.md`. Loggposter som filer i `docs/andringar/`.
- Andra molnsessioner blir klara till utläggning 8 och har företräde: `claude/cool-rubin-nsnlc3` (knappar på kontakterna), `claude/jolly-keller-p19n38` (engelskan, rör
  många av klientens texter), kända fel och passen. Håll det nya i egna filer, och ta in `bygg/varlden` igen när utläggning 8 är hopslagen.
- Kör klientens tester och de snabba testerna själv. Hela sviten i Actions först när allt är klart, och bara en gång: de andra väntar på samma kö.
- Pusha bara din egen gren och `test/*`. Pull request mot `bygg/varlden`, aldrig main. Slå inte ihop något, radera inga grenar.
- Inga frågor till kaptenen: välj det bästa och skriv valet och skälet i pull requesten.

## Klart
SK1–SK3 byggda med tester, bilder av alla sex haven i tre zoomlägen på dator och två på telefon (sedda av dig), mätningen av farten, dokumentationen, README på båda
språken om något för spelaren ändras, och en pull request som säger vad som inte är provat.
