# Uppdrag: ett tydligare slut för förlorade båtar (SF1; kaptenen: ja, 2026-12-23), i molnet efter utläggning 6, ihop med KM1

I dag (`web/client/src/skarm.ts` `slutet`, `vyer/remsor.ts` `slutrapport`): loggboken öppnas direkt i full höjd med донесение, "Ur loggboken", texten,
orsaken, siffrorna och förloppet. Samma form som en lyckad patrull, inget eget ljud hittat. Bygg, bara för utfallet `lost`:
1. **De sista sekunderna** (cirka 10–20 s, går att hoppa över med Enter eller ett tryck): avdelningarna rapporterar och tystnar en efter en, djupet ökar,
   skrovet knakar, sedan tyst. Bara när orsaken passar (inte t.ex. på grunt vatten). Text och ljud, inga figurer eller bilder av rummen.
2. **Beskedet för sig** på en mörk skärm: båtens namn, platsen, tiden, orsaken. Respektfullt och kort.
3. **Vad som ledde dit, ur FACIT** (kaptenen 2026-12-23: "om båten förloras kan man väl få veta ur facit varför"): sanningen, inte besättningens bild.
   Vem som sänkte oss (fartygets slag och namn om det har ett), hur de fann oss (radar, passivt, ping, flyg, pejlad sändning, sedd master, hydrofon),
   när, på vilket avstånd, och vad vi gjorde då (djup, fart, kavitation, mast uppe). Bredvid: vad besättningen trodde då ("plottet sa 4 sjömil, sant 1,5";
   "hördes aldrig ombord"). Tre–fyra händelser med klockslag. Kräver att världen antecknar upptäckterna och skotten mot varje båt med orsak
   (sanningslagret, sparas; `Knowledge` når det aldrig, bara `Game._end`/summary, `tests/test_import_boundaries.py`). Klarspråk, aldrig interna id:n.
   I världen med flera kaptener: röj bara det som gällde den förlorade båten, inte andra spelares lägen, och inte var fienden är NU
   (kaptenen kan ta en ny båt i samma hav): lägen vid förlusten, inga patrullplaner. Sänkt av en annan spelare: båtens namn, aldrig vem kaptenen är.
4. **Slutrapporten** som i dag, sedan en knapp för en ny båt (i världen) eller tillbaka till menyn.
5. **Utloggad när båten förlorades** (hav och pass): beskedet möter kaptenen vid återkomsten, en gång. Passens rättelse (PR 14) har en del av detta: återanvänd.
Datorn och mobilvyn, ljust och mörkt, prefers-reduced-motion och ljud av. Andra kaptener i havet påverkas inte: världen väntar aldrig på slutet.
Prova en riktig förlust av varje orsak (torped, sjunkbomber, kross, grund, rammad, kanoner). Hela sviten, nya bilder, README på båda språken, engelska med E6.

## Ändrat av kaptenen 2026-12-23: gäller ALLA sätt att åka ut ur spelet ("det bör gälla för alla situationer där spelaren åker ut ur spelet")
Beskedet för sig, vad som ledde dit ur facit och slutrapporten gäller varje utfall som avslutar kaptenens spel, i haven, passen och uppdragen: `lost`,
`neutral_sunk`, `peace_broken`, `peace_shot`, `own_boat_sunk`, `nuclear`, `epoch_over`, hemkallad/klar patrull, tiden ute, och platsen
övertagen efter ett dygn (`server/overgivna.py`). Gå igenom `world.end(...)` och `World._check_outcome` så att inget missas. "De sista sekunderna" (punkt 1)
är bara för en förlorad båt. Innehållet följer utfallet: hemkallad för ett neutralt fartyg ⇒ vilket fartyg, vad plottet kallade det, vem som sköt när; klar
patrull ⇒ vad som avgjorde, och tonen är god. INTE: utloggning, vila eller överfart (båten finns kvar).

## Ny båt efter slutet (kaptenen: "kanske bör samma webbläsare inte få en ny båt nära samma situation"; regeln nedan är mitt förslag, sagt till honom)
- Servern minns per spelarnyckel (hashen, `server/spelare.py`; ingen ny uppgift om spelaren) hav, plats och tid för slutet. Sparas, glöms efter 24 h.
- Samma hav: den nya båten börjar minst 30 nm från platsen (`sim/entry.py` `place`, `WorldTheatre.entry_place`), bland de lediga inträdesplatserna.
- Går det inte (Clyde, passen): det havet är stängt för den nyckeln i 2 h verklig tid; menyn säger varför och när, de andra haven är öppna.
- Är inget annat hav öppet eller ledigt får spelaren ändå gå in, så långt bort som möjligt: ingen ska bli utelåst.
- En annan webbläsare är en ny spelare och går runt regeln: därför röjer facit ändå aldrig var fienden eller andra spelare är nu.
- Tester: båda reglerna, omstart av servern, fullt hav, ingen utelåsning.
