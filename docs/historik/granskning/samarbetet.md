# Granskning: gemensamma uppdrag, signaler, signallampan och övningstorpeder

2026-12-24. Grenen `claude/cool-rubin-nsnlc3` mot `bygg/varlden` (`c4fdf12`). Huvuddelen är prövad på `56fb8e5`. Byggaren
rättade fynd 1–3 medan granskningen pågick (`82e13a5`); de är omprövade på `0e645e7`.

## Slutsats

Inget undantag, ingen stängd sjö, inget id ur sanningen och inget skott på en kamrat utan fråga hittades. Tre stora fynd: alla
tre är rättade och rättelserna håller, men avledningens lämnar en rest (fynd 4). Kvar är sju fynd, alla små. **Fynd 4, 5 och 6
bör rättas före utläggning 8**: de gör att spelaren får ett besked som inte stämmer, eller fartyg i havet som ingen beställt.
Resten kan vänta.

| | fynd | allvar | läge |
|---|---|---|---|
| 1 | Lampan på natten: rådet röjde sanningen, och ja gick inte att utföra | stor | rättat, omprövat |
| 2 | Ja till uppdraget blev en röst om att flytta en annan kapten | stor | rättat, omprövat |
| 3 | Avledningen blev nästan aldrig av i Norska havet | stor | rättat, rest i fynd 4 |
| 4 | Styrkan ligger kvar när avledningen byts mot vakten | liten | öppet |
| 5 | Svarstiden räknas från den förste som hör frågan | liten | öppet |
| 6 | Frågan ligger kvar ombord när staben redan avslutat den | liten | öppet |
| 7 | En signal, och uppdraget, röjer genast att kamraten är sänkt | liten | öppet, kan vara avsiktligt |
| 8 | "Utkiken ser inte S-5" om en ubåt utkiken just rapporterat | liten | öppet |
| 9 | Kontaktens namn syns inte bredvid signalknapparna i 1440×900 | liten | öppet |
| 10 | "ligger nära None" i torpedrummets varning | liten | fanns före grenen |

Skripten ligger i `skript/`. Kör dem från roten av en kopia av byggarens gren, efter `uv sync`:

```bash
PYTHONHASHSEED=0 PYTHONPATH=<sökväg>/docs/granskning/skript uv run python <sökväg>/docs/granskning/skript/natten.py
```

## Stora fynd (rättade i 82e13a5)

### 1. Lampan på natten: rådet röjde sanningen, och ja gick inte att utföra
- **Spelaren:** i mörkret såg utkiken bara lanternor och plottet sade "ytfartyg", men vakthavande sade "S-2 är en sovjetisk
  atomubåt i ytläge, som vi". `ja` gav "utkiken har ingen ubåt i ytläge i S-2".
- **Återskapas** på `56fb8e5`: `natten.py` (karibien, fred, frö 1, midnatt, 1,5 sjömil; ja efter 12 s, kl 14.16.12).
- **Orsak:** `sim/stations/bridge.py:462` skickade `v.kind` till `_lamp_sighted` (`sim/stations/lamp.py:174`), medan ordern
  prövades mot plottets klass (`lamp.py:103`).
- **Omprövat:** rådet uteblir när bara lanternorna syns. `signalera S-2` går i mörker, och båda får namnet (frö 1 och 2). Ett
  handelsfartyg som anropas svarar inte. Rådet när stabens läge ligger vid lanternorna är bara läst i koden.

### 2. Ja till uppdraget blev en röst om att flytta en annan kapten
- **Spelaren:** radion föreslog vakten med B-130, sedan kom omröstningen om B-75. `ja` gav "Jag svarar staben ja om B-75".
- **Återskapas** på `56fb8e5`: `omrostning.py` (karibien, fred; frågan t=0, omröstningen t=33, `ja` t=63, kl 14.17.03).
- **Orsak:** samma order till båda, och `sim/stations/radio/moves.py:85` tog alltid omröstningen först.
- **Omprövat:** samma skript ger nu ja till uppdraget med B-130, och omröstningen väntar kvar. Knapparna heter "Ja till uppdraget".

### 3. Avledningen blev nästan aldrig av i Norska havet
- **Spelaren:** båda svarade ja och fick 10 s senare "DET BLIR INGET GEMENSAMT UPPDRAG". Nästa fråga kom tidigast efter tre timmar.
- **Återskapas** på `56fb8e5`: `avled2.py` (norska, fred, frö 31 och 35), `blir_det.py 21-26 3`: 23 av 24 frågor i Norska havet
  och 4 av 24 i Karibien gav inget.
- **Orsak:** `_coop_possible` (`sim/samarbete.py`) prövade inte att avledaren fick en plats. Styrkan låg 27–29 sjömil från
  avledaren, och `_decoy_place` nådde högst 26.
- **Omprövat:** `blir_det.py 41-44 2` ger alltid ett uppdrag. Men i Norska havet blir avledningen fortfarande oftast vakten:
  20 av 32 frågor (`kvar.py 61-68`). Det sägs i ordern ("AVLEDNINGEN GÅR INTE NU").

## Små fynd (öppna, radnummer i 0e645e7)

### 4. Styrkan ligger kvar när avledningen byts mot vakten
- **Spelaren:** två båtar får vakten, och fyra till sex örlogs- och trossfartyg finns i havet utan att staben nämnt dem.
- **Återskapas:** `kvar.py 61-68`: Norska havet 8 av 32 frågor (fyra fartyg), Karibien 4 av 32 (fyra eller sex). `avled2.py`, frö
  31, visar uppgiften "styrkan" som ingen har.
- **Orsak:** `_divert_pair` lägger ut upplägget (`_setup_task`) innan `_decoy_place` prövas. När platsen saknas går
  `_coop_begin` (`sim/samarbete.py:222-223`) vidare till vakten utan att ta bort det.
- **Rättelse:** pröva platsen före utläggningen, eller ge huvudbåten styrkan som vanligt uppdrag i stället för vakten.

### 5. Svarstiden räknas från den förste som hör frågan
- **Spelaren:** B hör frågan 9 min efter A. Telegrammet säger "inom 10 minuter" och radion "före kl 14:35". B svarar ja 14.27.03
  och får "Ordern kommer på långvåg", men staben stängde frågan en minut tidigare. Ordern kommer aldrig.
- **Återskapas:** `fraga.py`, G2. I vanligt spel slutade alla tre frågor som ställdes i mätningen nedan med "inget svar". Den
  enda jag spårade (karibien, fred, frö 703) hörde ingen av båtarna på 40 min, så den beror inte på det här felet.
- **Orsak:** `sim/samarbete.py:190`, `min(p.heard.values())`.
- **Rättelse:** räkna från den senaste som hörde (`max`), eller låt telegrammet ange stabens verkliga sluttid.

### 6. Frågan ligger kvar ombord när staben redan avslutat den
- **Spelaren:** den andra säger nej och staben ger oss ett eget uppdrag. Radion har ändå kvar "Staben frågar". `ja` en minut
  senare ger "Ordern kommer på långvåg", vilket inte stämmer. Utan svar säger radion efter 10 min att tiden är ute och att staben ger oss ett eget.
- **Återskapas:** `fraga.py`, G1 (den andra säger nej t=30, vårt ja t=93, kl 14.17.33).
- **Orsak:** `_coop_answered` (`sim/samarbete.py`) meddelar inte radion, och `_coop` i `sim/stations/radio/coop.py` rensas bara av
  svaret eller tiden.
- **Rättelse:** låt stabens nästa order, eller "DET BLIR INGET GEMENSAMT UPPDRAG", rensa `_coop` och dra tillbaka förslaget.

### 7. En signal, och uppdraget, röjer genast att kamraten är sänkt
- **Spelaren:** staben säger annars en förlust först efter fyra timmars tystnad (`sim/kamrater.py:26`). Men en signal till en båt
  som sänktes t=5 ger "B-130 NÅS INTE AV STABEN" t=84, och i ett gemensamt uppdrag kommer "B-130 ÄR INTE LÄNGRE MED" 18 s efter
  att båten sänkts.
- **Återskapas:** `sankt.py` (bara skrovet sätts till 0).
- **Orsak:** `sim/signaler.py:111` och `sim/samarbete.py:340` läser `_at_sea`, som är sanningen.
- **Rättelse:** för en sänkt båt: för fram signalen utan svar, och låt uppdraget vänta minst `AWAY_S` (15 min), som när någon loggar ut.
  Modulens text säger "genast", så det kan vara avsiktligt. Då bör undantaget från regeln stå i `kamrater.py`.

### 8. "Utkiken ser inte S-5" om en ubåt utkiken just rapporterat
- **Spelaren:** bryggan rapporterar en Polarisubåt i ytläge på en sjömil. `signalera S-5` ger "utkiken ser inte S-5".
- **Återskapas:** `polaris.py` (clyde, fred, frö 1, mitt på dagen, kl 20.01.04 på båtens klocka).
- **Orsak:** `sim/stations/lamp.py:182` antecknar bara sovjetiska ubåtar och okända lanternor i `_sights`.
- **Rättelse:** säg skälet: "S-5 är amerikansk".

### 9. Kontaktens namn syns inte bredvid signalknapparna i 1440×900
- **Spelaren:** kontaktpanelen är för låg för de tolv knapparna. När man rullat ned till signalerna syns inte kontaktraden, och
  bara knappens tips säger vem signalen går till. Samma sak i 820×640. Telefonen är bra.
- **Återskapas:** `web/client/e2e/signaler.spec.ts`, "signallampan på kontakten", med fönstret 1440×900 och `BILD=<mapp>`.
- **Orsak:** `web/client/src/vyer/kontaktknappar.ts` lägger åtta signaler under de fyra vanliga i samma rullande yta.
- **Rättelse:** sätt namnet först i signalgruppen, eller visa signalerna i stället för de fyra vanliga när lampan är uppe.

### 10. "ligger nära None" i torpedrummets varning (fanns före grenen)
- **Spelaren:** "Varning: S-1 (fiskebåt …) ligger nära None eller längs den målsökande torpedens bana."
- **Återskapas:** `fuzz.py 3-3 0.6 1` (norska, krig): en målsökande torped skjuts på en kurs utan mål.
- **Orsak:** `sim/stations/torpedo_room/firing.py:500` skickar `target` None, och `phrases.py` skriver ut det. Samma kod finns i
  `bygg/varlden`.
- **Rättelse:** utelämna målet i frasen när det saknas.

Ett litet glapp till, utan åtgärd: de första 30–90 s efter inträdet har kartan namnen på de andra båtarna men inte radion, så en
signal nekas ("staben har inte nämnt någon …").

## Det som höll, punkt för punkt

**1. Rummet och servern.** `python -m server --alla-origin` med fyra kaptener över websocket i alla fyra haven (`servern.py`): ja
och ja, ja och nej, tappad anslutning, hytten, ordrar i rad, och omstart med SIGTERM, SIGKILL och SIGTERM mitt i uppdraget. Inga fel i
loggen eller trafiken. Norska havet är omkört på `0e645e7`. Kaosprovet (`fuzz.py`, fyra båtar, slumpade ordrar, vila, sänkta båtar
och mål, skedesbyte, spara och läs): 55 spel om 0,2–0,6 h på `56fb8e5` och 12 om 0,1 h på `0e645e7`, utan undantag.
Ja och medbåt, och en kamrat som loggar ut, är spelade till slutet i konvojen, avledningen och vakten (`roller.py`).

**2. Skotten.** `eld` och `salva` på en kontakt som är kamraten, i krig: torpedrummet frågar alltid, och bara en upprepad order
skjuter (6 av 6, `pakamrat.py`). Övningen (`ovn.py`): skott som väntar på lutningen, sent ja, blandad salva och torpeder i vattnet när
övningen slutar gav aldrig en skarp torped utan fråga, och ingen skada. Botarna och medbåtarna sköt inte ett enda skott i
18 rollspel, så att de aldrig skjuter på kamratens mål är inte prövat i skarpt läge. `anfall` på kamraten nekades för att
plottet saknade lösning. Enligt koden styr den ordern bara båten, och skottet kräver `eld`, som frågar.

**3. Kunskapen.** Inga id:n ur sanningen eller nycklar i rapporter, vyer (sjökort, sonar, system, profil, översikt, status, rum) eller
serverns trafik. Undantagen är fynd 1 och 7.

**4. Signalerna och lampan.** Alla åtta signaler, felstavade, tomma, långa, i rad, till en själv, till borta, sänkta och medbåtar, i
alla fyra haven och tre skedena: inga undantag. Varje order fick ett svar.

**5. Råden.** `tillsammans.py`, nya frön 701–704, två båtar, 4 h:

| hav och skede | båttimmar per sida | förluster | råd per timme | jagade | gemensamma uppdrag |
|---|---|---|---|---|---|
| Karibien, fred | 32 | 0 ⇒ 0 | 11,8 ⇒ 11,5 | 29,6 ⇒ 32,8 % | en fråga, inget svar |
| Karibien, krig | 32 | 0 ⇒ 0 | 11,0 ⇒ 11,0 | 38,9 ⇒ 38,9 % | ingen fråga avslutad |
| Norska havet, fred | 32 | 0 ⇒ 0 | 9,1 ⇒ 8,8 | 28,7 ⇒ 28,7 % | en fråga, inget svar |
| Norska havet, krig | 32 | 0 ⇒ 0 | 10,4 ⇒ 10,2 | 21,1 ⇒ 22,7 % | en fråga, inget svar |

Utgångsläget ⇒ `56fb8e5`. Skillnaderna är små och går åt båda hållen. Clyde och Barents kördes inte här, men finns i provköraren nedan.

Provköraren på båda sidor, samma frön (`skytt.py haven läge=snabbt frön=71-72`, 60 spel, 216 speltimmar per sida): sju nya larm på
`0e645e7` och samma sju på `bygg/varlden`, med samma utfall. Ett känt fynd till ("bombad i smygfart") på `0e645e7`, ett färre om posten.
Den fulla körningen i Actions på `56fb8e5` (frön 61–62, 372 spel, 2 785 speltimmar) gav 67 nya larm, 0,48 per 20 h. Inget av dem gäller
gemensamma uppdrag, signaler eller lampan. Den har ingen jämförelse: kön i Actions var för lång för utgångsläget. Uppdraget fyrar
förlorade 4 av 24 mot 1 av 24 utan uppdraget (p 0,19), i ett uppdrag som grenen inte rör.

**6. Klienten.** Signalernas e2e-prov går igenom i Chromium på 1600×1000, 1440×900, 1280×720, 820×640 och telefon stående och liggande.
Bilderna är granskade: inget sticker ut och alla knappar går att nå. Se fynd 9.

**7. Sparfilerna.** `sparprov.py --fran 5fc7d14` (main) går igenom med och utan `--egen`: alla sex områdena, lobbyn, 30 kaptener inne
och 10 båtar på väg. Körd på `56fb8e5`; rättelsen lägger bara till ett fält med standardvärde (`Pair.instead_of`).

## Hur ofta löses uppdragen?

Få spel, så läs det som en fingervisning. Konvojen: 0 av 6, men samma bot ensam löste den inte heller (0 av 4, frö 301–304).
Avledningen: 2 av 8, och två av de sex andra var fynd 3. Vakten: 4 av 4.
I vanlig patrull med två ja-botar ställdes tre frågor på 128 båttimmar, och ingen fick svar i tid. Spelarna kommer alltså sällan att möta uppdragen.

## Inte prövat

- Firefox och WebKit: webbläsarna finns inte i molnet, och grenen `test/*` ingick inte i uppdraget.
- En kamrat som byter hav mitt i uppdraget är bara läst i koden (`transfer` räknas som att båten lämnat). Fler än fyra kaptener är inte prövat.
- Byggarens sista commit (`0ab536f`) ändrar bara siffror i `kalibrering/README.md`.
- Den riktiga servern (Hetzner) är inte rörd.
- Hela testsviten är inte körd (uppdraget krävde det inte).
- Grenarna `matning/granska-samarbetet` och `matning/granska-utgangslaget` ligger kvar: skriptet fick inte ta bort dem (403).
