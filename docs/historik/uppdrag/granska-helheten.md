# Uppdrag: granska helheten i utläggning 7 (kaptenens beslut 2026-12-24)

Allt som byggts 17–24 december är granskat del för del. Du letar efter det som blir fel **mellan** delarna, i långa spel och för flera spelare. Koden att
granska är `main` (`5fc7d149`), den som är ute hos spelarna. Du har inte byggt den: leta fel, bekräfta inte.

**Ändra inget i spelet.** Resultatet är en rapport. Skript som återskapar felen läggs bredvid den.

Läs först `CLAUDE.md`, `docs/ANDRINGAR.md` (posterna från 2026-12-17 och framåt), `docs/SERVER.md`, `docs/TODO.md` och `docs/historik/uppdrag/kanda-fel.md`. Det som redan står i de två
sista, och raderna i `KNOWN` i `kalibrering/skytt.py`, är kända: rapportera dem bara om de är värre än det står.

## Leta här, i den här ordningen
1. **Det som stänger havet för alla.** Ett undantag i klockan kopplar ned alla kaptener. Kör varje order i `orders.py`, rätt och felstavad, i varje läge: i hytten, med starpom
   i befälet, i rundturen, under stridslarm, på botten, under is, i passen, på väg till ett annat hav, som förlorad, vid världens slut. Sök också statiskt.
2. **Hela epoken** från 21 oktober till slutet, i alla fyra haven med lobbyn (`python -m server --alla-origin`), båda vägarna (överenskommelsen och kriget): fyra till åtta kaptener och
   medbåtar som kommer och går, överfarter, omplacering, överlämning till starpom, vila, omstart av servern mitt i, omstarten av världen. Mät minne och takt över tid.
3. **Delarna mot varandra:** hytten (tiden, direktiven) mot stridslarmet, uppdragen, krisens telegram, taktfrågan och svansen; medbåtarna mot platserna, omplaceringen och uppdragen;
   inträdet mot fulla, stängda och slutande hav; slutet ur facit mot varje sätt en båt kan sluta på.
4. **Kunskap och sanning.** Text, vyer, råd, telegram, kartan, slutet, ramarna till klienten och felbeskeden: inget får avslöja sanningens id:n, lägen, slag eller andra
   spelares nycklar, och kvaliteten ska komma ur datan.
5. **Sparfiler och text.** Spara och läs mitt i varje läge ovan: samma spel framåt. Spelarnas text ska vara borta där `docs/SERVER.md` § 3 säger det.
6. **Klienten** på dator (1440×900 och större) och telefon, ljust och mörkt, i Chromium, och Firefox och WebKit om det går: långa pass, tappad förbindelse, omladdning, två flikar.
   Titta på bilderna.
7. **Missbruk** av servern inom det du kör lokalt: gränserna i `server/granser.py`, stora och trasiga meddelanden, många anslutningar.
8. **Dokumentation och död kod** som inte längre stämmer. Kort, sist.

## Rapporten
`docs/granskning/helheten.md` i din egen gren, med en pull request mot `bygg/varlden` som inte ska slås ihop. Varje fynd: allvar (stänger havet, stort, litet), vad spelaren
märker, exakt hur det återskapas (skript, hav, frö, order, klockslag), orsak med fil och rad, förslag på rättelse, och om det bör med i utläggning 8. Pröva varje fynd en gång till
innan det skrivs in, och stryk det som inte går att återskapa. Pusha stora fynd så fort de är bekräftade. Sist: vad som höll, och vad som inte är prövat.

## Ramar
- **Kör allt själv, inte i Actions:** kön där behövs för utläggning 8. Högst så många processer som maskinen har kärnor.
- **Bara lokala servrar.** Den riktiga servern och den publicerade sidan rörs aldrig, inte ens för att läsa eller prova.
- Pusha bara din egen gren. Aldrig main eller `bygg/varlden`, inga hopslagningar, inga raderade grenar. Repot är offentligt: skriv inga hemligheter, och beskriv ett fynd
  som går att missbruka mot den riktiga servern utan färdigt angrepp (vad, var i koden, rättelsen).
- Inga frågor till kaptenen, och ingen bevakning av pull requesten: välj själv och skriv valet i rapporten.
