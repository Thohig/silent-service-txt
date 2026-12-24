# Uppdrag: kända fel och krockande råd, till utläggning 8 (kaptenens beslut 2026-12-24)

Källan med hav, skede, bot, frö och klockslag: docs/TODO.md, "Köra om" och "Utreda" (Provkörarens fynd).

## De fem som kan kosta båten eller uppdraget
1. `nav.suggest.unstick` ("Fören ligger an, föreslår back 2") när vi just lättat från botten: inte medan vi stiger från botten, aldrig under jakt.
2. Fart 0 mitt i uppgiften: `kurs mot fyrplatsen` med fart 0 (clyde krig ja 91 22.05, fred/kris/krig ja 92, kris borta 91, krig ja 83).
   Dessutom clyde krig 88: stopp för fastnade djuproder, ingen föreslår fart när handstyrningen fungerar.
3. Bombad i smygfart eller stilla i fem minuter utan råd (clyde krig ja 1, 22.15–22.20).
4. Starpom lämnar befälet åt en utloggad kapten (`Seat.hand_over`, `_wake` ⇒ `_arrive`): ringer bara den som är ombord. Kontrollera först om hytten ändrat det.
5. Radion rapporterar fel fartyg i spaningen (4–6 av ~70 spel).

## De vanligaste krockarna (raderna i skytt.KNOWN; stryk raden när den är rättad)
Fixen strax före Polarisbåten; sökbenet/plottets ben strax före lastens kurs; ned för radarn, upp för bandet; sonars två girar för döda
sektorn; fart 4 fram och tillbaka; radion upp i för smal råk/under is; två girar för grundet; undanmanövern djupare än botten.
Tjat: titten i 0,3 nm sikt var femte minut; `kurs mot vrak` om igen; `off.suggest.shake` fyra gånger till den som säger nej.

## Provköraren
Lägg till en bot som ibland felstavar order (också i hytten med starpom i befälet): ett undantag i klockan är ett larm.

## Krav
Test per fel, före och efter på nya frön, rådens ordning och förlusterna får inte bli sämre, fingeravtryck och kontroll.py, sparprov felkod 0,
provköraren på alla hav, granskning på egna frön.


## Tillägg (kaptenen: ja, 2026-12-24)
- Under `direktiv håll undan` säger starpom nej till besättningens råd om väntläget (han säger varför). Rådet om botten följer han som i dag:
  att lätta därifrån gjorde att båten tog i botten i alla sex provade spel. Test, och mät Clyde i kris och krig före och efter.

Mindre fel från slutgranskningen av utläggning 7, om tiden räcker: en skottorder mot en kontakt som inte finns kvitteras när båten lutar och nekas först när
den är rak (`TorpedoRoom.on_order`, `_await_level`); `direktiv normal` ändrar farten flera gånger under en dykning (`_care_order` räknar mot djupet nu);
en förlorad båts namn står två gånger i båtraden när namnet är i bruk igen; telegrafen och "5 meddelanden" klipps i centralen i 1440×900.

## Ramar
- Utgångsläge: `bygg/varlden` (utläggning 7, samma kod som main). Läs `CLAUDE.md` först. Rör inte `docs/KO.md`.
- Andra molnsessioner arbetar samtidigt: `claude/passen-full-fart` (passen, `sim/passteatern.py`, maskins råd om fart i passen),
  `claude/cool-rubin-nsnlc3` (gemensamma uppdrag och signaler) och `claude/jolly-keller-p19n38` (engelskan). Håll ändringarna små och
  samlade där de hör hemma, så att hopslagningen blir lätt. Nya eller ändrade spelartexter i en lista i pull requesten, åt engelskan.
- Loggposter som filer i `docs/andringar/`; bygg inte loggen. Stryk det som blir gjort i `docs/TODO.md`.
- Pusha bara din egen gren, `test/*` och `matning/*`. Pull request mot `bygg/varlden`, aldrig main. Slå inte ihop något, radera inga grenar.
- Hela sviten i Actions får köras en gång när allt är klart (`tests/ci.py`, `alla=1 bilder=1`), högst en mätning i taget.
- Inga frågor till kaptenen: välj det bästa och skriv valet och skälet i pull requesten.
- `EPOCH` och `BOATS` rörs aldrig; `kalibrering/sparprov.py` felkod 0, också med `--egen`. Startsidan högst 1 000 000 byte.

## Klart
De fem felen rättade med test och mätning före och efter, så många av krockarna som går utan att råden blir sämre (rader kvar i `KNOWN` sägs), provköraren
med felstavningar, siffrorna i `kalibrering/README.md`, och en pull request som säger vad som inte är provat.
