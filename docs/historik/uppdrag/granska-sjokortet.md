# Uppdrag: granska och putsa sjökortet (SK1–SK3, utläggning 9)

Kaptenen, 2026-12-24: ja till en molnsession nu. Slås ihop först efter utläggning 8.

Grenen är `origin/claude/youthful-gauss-e4a4pv` (pull request 26), uppdraget `docs/historik/uppdrag/sjokortet.md`. Lägg din gren på den. Du har inte byggt den: leta
fel först, rätta sedan. Bilder: `node mat_kortet.mjs --bild <mapp> --omraden … --farger ljusa,morka` i `web/client` (kommentaren överst säger hur).

## Sett på bilderna, att rätta
- **Clyde:** Arran och Bute sitter ihop med fastlandet i spelets förenklade kust, och det syns nu bredvid den riktiga. Botten och kusten i havet får inte ändras
  (`sim/` är orört, uppdragen är mätta på den): lös det i ritningen, eller skriv varför det inte går. Kortet får aldrig visa vatten där båten går på grund.
- **Namn på varandra:** Campbeltown över ramen; på telefonen gradtalen mot ledens namn, "Irländska sjön" över land, kompassrosen över kanten.
- **Karibien nära:** öster om ramen är det tomt. Några djupsiffror utanför ramen, ur samma källa som djupkurvorna där.
- **Telefonen:** knapparna överlappade i mätskriptets bild. Kolla i den riktiga klienten.

## Att granska
- Alla sex haven och passen, ljust och mörkt, dator och telefon stående och liggande, alla zoomlägen, och övergången till världskartan fram och tillbaka.
- Kunskapen: inget på kortet eller i filerna får säga något om fiender, andra båtar eller den sanna botten.
- Farten i ritningen med lång historia, och startsidans storlek. Kortet utan filerna, med gamla filer, och med en ny sida mot en gammal server.
- Djupsiffrorna mot det besättningen säger och där båten går på grund.
- `docs/ENGELSKA.md`: alla nya texter ska ha engelska. Engelskan finns i `origin/test/utl8`: slå in den i din gren när utläggning 8 är ute, inte före.

## Ramar
- **Utläggning 8 har företräde i Actions i dag.** Kör bara korta delar och lokala tester tills main har fått utläggning 8 (`git log origin/main`), sedan en hel svit
  (`tests/ci.py`, `alla=1 bilder=1`).
- Ett test per rättelse som faller utan den. Berörda snabba och långsamma tester, `npm run check`, fingeravtrycket oförändrat, `sparprov.py` felkod 0.
- Rör inte `docs/KO.md`, `EPOCH` eller `BOATS`. Nya texter i en lista åt engelskan i pull requesten, eller översatta i `sim/en/` om den finns i din gren.
- Aldrig den riktiga servern. Pusha bara din egen gren och `test/*`, aldrig main eller `bygg/varlden`. Slå inte ihop något. Inga frågor till kaptenen, inte om bevakning.

## Klart
Rättat, provat, loggpost som fil i `docs/andringar/`, dokumentationen i takt, och en pull request mot `bygg/varlden` som säger vad som är rättat, valen och vad som inte är provat.
