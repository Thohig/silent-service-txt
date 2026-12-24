# Uppdrag: snabbare testkörning i Actions (TK1–TK3)

Kaptenen, 2026-12-24: "gör alla tre i molnet". Byggs nu på en egen gren, slås ihop först **efter utläggning 8**.

## Läget, mätt den 24 december
Den gröna sviten på `test/engelskan-av3` tog 26 min från start till slut. Längsta jobbet 985 s (`pytest (6)`), kortaste pytest-jobbet
398 s; i snitt 565 s. Jobben startade utspritt över nästan 14 min. En svit är 14 jobb, och flera sessioner kör samtidigt.
Kontots tak för samtidiga jobb är inte kontrollerat: ta reda på det (GitHubs dokumentation) innan det antas.

## TK1. Jämnare fördelning
- `tests/tider.json` förnyas av sig själv ur nattens körning på main. Den får inte pusha till main (det lägger ut spelet): lägg
  tiderna där körningarna kan läsa dem, till exempel i en cache eller på en egen gren, med filen i repot som reserv.
- Dela de längsta testerna per frö där kraven tål det. Inget krav får bli svagare och inget frö försvinna.
- Mål: längsta pytest-jobbet högst 15 % över snittet.

## TK2. Gemensam testkö
- Ett verktyg som tar flera grenar, slår ihop dem på en `test/*`-gren och kör en svit för alla. Faller den: säg vilken gren som är
  skyldig, genom att dela gruppen och bara köra de tester som föll. Krockar grenarna: säg vilka, och kör dem var för sig.
- En ny körning av samma gren avbryter den gamla. Utläggningens körning går alltid först.
- Fungerar för flera sessioner samtidigt, utan att de vet om varandra. Säg vad som händer om en session dör mitt i.

## TK3. Bara det som behövs
- `tests/ci.py` kan köra om enbart det som föll i en tidigare körning, på en ny commit.
- Hoppa över tester vars kod, data och beroenden är oförändrade sedan de var gröna. Hellre en gång för mycket än en för lite:
  är beroendet oklart körs testet. Skriv alltid ut vad som hoppades över och mot vilken commit.
- **Push till main, natten och utläggningens slutprov kör alltid allt.** Där får inget hoppas över. Ett test ska vakta det.

## Ramar
- Inga hemligheter, inga nya rättigheter utöver dem flödena har i dag, ingen egen dator som körare (repot är offentligt), inget som kostar pengar.
- Rör inte `sim/`, `server/`, `web/client/src`, `docs/KO.md`, `EPOCH` eller `BOATS`. `pages.yml` ska fortsatt bara starta efter gröna tester på main.
- Utläggning 8 har företräde i Actions i dag: högst en egen svit åt gången, och prova mest med korta delar.
- Pröva med ett planterat fel att varje verktyg fångar det: ett fallande test får aldrig bli grönt, överhoppat eller tyst.
- Grenar: din egen, och `test/*`. Aldrig main eller `bygg/varlden`. Slå inte ihop något. Inga frågor till kaptenen, inte om bevakning heller.

## Klart
Alla tre byggda med tester, tiderna mätta före och efter, `CLAUDE.md` (Arbetssätt) och `kalibrering/README.md` eller `tests/` i takt, loggpost som
fil i `docs/andringar/`, och en pull request mot `bygg/varlden` som säger vinsten, valen och vad som inte är provat.
