# Uppdrag: gemensamma uppdrag, signaler, signallampan och övningstorpeder (KM2, KM3, KM3b, ÖT)

Underlag: `docs/historik/uppdrag/kamraterna.md` (KM2, KM3, KM3b och beskjutning av misstag; KM1 och KM4 är redan byggda). Medbåtarna finns
(`docs/historik/uppdrag/medbatarna.md`, `server/medbat.py`, `sim/botkapten`), liksom kaptenens hytt, rådens ordning och stridslarmet.
Bygg i ordning, en commit per steg med tester:

1. **ÖT, övningstorpeder** i övningsduellen i Norska havet (`sim/norska.py`, `sim/duellen.py`, `stations/duel.py`), som i rummet `duell-ovning`:
   en träff avgör övningen, ingen skada, och att först rapportera den andra räknas fortfarande. En skarp torped får aldrig kunna gå mot kamraten
   av misstag i övningen: torpedrummet laddar och skjuter övningstorpeder mot övningens mål, frågar en gång om en skarp, och båten i övningen
   räknas aldrig som sänkt. Pröva också att övningen avbryts mitt i, och att en fiende dyker upp under den.
2. **KM2, gemensamma uppdrag.** Staben frågar båda; ett nej ger ett vanligt uppdrag. Undantaget från "aldrig samma mål åt två" gäller bara här.
   En medbåt tar den andra rollen när spelare saknas, och skjuter bara på det hon själv har order om. Målet byter ägare eller en kapten går bort mitt i:
   pröva det särskilt, det har gett fel förut. Mät hur ofta uppdraget löses av ja+ja, ja+medbåt och ja+frånvarande, på nya frön.
3. **KM3, färdiga signaler**, och **KM3b, signallampan**.
4. Knapparna i radiohytten, på kontakterna och i mobilvyn. Titta på bilder av dem i båda storlekarna.

Principer som inte får brytas: kunskap och sanning hålls isär (kamratens läge är stabens ord med dess osäkerhet), aldrig sanningens id:n i text,
varje bedömning har kvalitet, rädda båten går före samarbetet i råden, vapenavfyring föreslås aldrig som ja-order, och ingen fri text mellan spelare.
Utan andra kaptener eller medbåtar ska spelet vara oförändrat (`kalibrering/fingeravtryck.py`).
Nya svenska texter för spelaren samlas i pull requesten i en lista, så att engelskan kan översätta dem efteråt.
Mät med två och tre botar i samma hav, fred och krig: förluster, råd per timme och tid under jakt mot utgångsläget.

## Ramar
- Utgångsläge: `bygg/varlden`, som är hopslagningen till utläggning 7. Den granskas nu och kan få rättelser: hämta `origin/bygg/varlden` på nytt
  innan du lämnar ifrån dig arbetet, och när den ändrats.
- Läs `CLAUDE.md` först. Rör inte `docs/KO.md`. Loggposter läggs som filer i `docs/andringar/`; bygg inte loggen.
- Kör inte hela sviten i Actions förrän den lokala sessionen säger att utläggning 7 är ute (kön). Snabba tester, `npm run check`, berörda långsamma
  tester och mätningar kör du själv. Behöver du mäta i Actions: högst en mätning i taget.
- Pusha bara till din egen gren. Öppna en pull request mot `bygg/varlden`, aldrig mot main. Slå inte ihop något och radera inga grenar.
- Ställ inga frågor till kaptenen: välj det bästa, och skriv valet och skälet i pull requesten.
- Nytt i det som sparas: migrering från sparformatet på `bygg/varlden`. `EPOCH` och `BOATS` rörs aldrig; `kalibrering/sparprov.py` ska ge felkod 0
  (också med `--egen`), så att världarna inte börjar om.
- Startsidan högst 1 000 000 byte.

## Klart
Alla steg byggda med tester, mätningarna i `kalibrering/README.md`, `docs/system/`, README på båda språken, och pull requesten säger vad som
inte är provat.
