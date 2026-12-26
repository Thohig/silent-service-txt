# K-114: världskartan och mobilvyn (V3, MV2, MV3)

## Bakgrund

K-114 är en textbaserad ubåtssimulator i realtid; spelarnas klient är TypeScript i `web/client/` (esbuild, vitest, Playwright), spelet Python 3.12 i `sim/` och `server/`. Repot är Thohig/silent-service-txt. Kaptenen (användaren) har beslutat en sammanhållen värld med fyra hav (väg A) och en mobilvy med alla datorns vyer (väg C). Klart sedan tidigare och på main: gemensamt läge och datum (V1, V2), uppdragen 9.2 och 9.3, knapparna (KN2, KN3) och mobilvyns första etapp (MV1). Samtidigt byggs uppdragen 9.4–9.6 på kaptenens dator (mest `sim/uppdrag.py`, `sim/campaign.py`, `sim/radiogram.py`, radion) och de spelbara passen V4 i en annan molnsession (servern, överfarterna, `sim/`). Grenarna granskas och slås ihop på kaptenens dator. En sammanslagning till main lägger ut spelet hos spelarna och får aldrig göras härifrån. Referensbilderna för macOS (`bilder/referens/darwin`) kan bara göras på kaptenens dator.

## Uppdrag

Bygg V3 (världskartan), MV2 (mobilvyn: utsikten och sonarn) och MV3 (mobilvyn: centralen, ubåten och resten), i den ordningen, på en egen gren.

Utgångspunkt: grenen `bygg/varlden` på origin (samma commit som main just nu, `8f4df58`). `git fetch origin bygg/varlden` och lägg din gren på den.

Läs först: `CLAUDE.md`, `docs/historik/PLAN_EN_VARLD.md` (V3, Kaptenens svar: alla nio förslagen gäller, och uppdraget V3 sist), `docs/historik/skisser/UPPDRAG.md` med `mobil-b.html` och `mobil-c.html` (riktning, siffrorna är exempel), `docs/system/vyer.md`, `web/README.md`, `web/client/src/mobil/` och `web/client/src/tryck.ts`.

V3, världskartan: följ uppdraget i planen punkt för punkt. Egen ny vy i webbklienten (kaptenen har godkänt den, det enda undantaget från regeln om nya vyer; skriv in det i `CLAUDE.md`), inte i `ui/`. Aldrig fiendens lägen, beredskapens siffror, exakta lägen, id:n eller att en båt omplacerats. Menyns data används aldrig ombord. PROTOCOL höjs inte, och världarna ska inte behöva börja om. Passen ritas som punkter; den andra molnsessionen gör dem spelbara, så lämna en tydlig plats för båten i ett pass.

MV2: periskopet och bryggan med drag i sidled och förstoring, sonarns vattenfall med dragbar bäring, liggande läge för den breda bilden.

MV3: centralen som nav där stationerna öppnar sina vyer, ubåten med avdelningar och djupprofil, avdelningarna, loggboken, mässen och världskartan. Sedan finns alla datorns vyer på telefonen. Mät också ensamspelets uppdrag på telefon (minne och starttid) så långt det går i emulering.

Regler för mobilvyn: samma rum, order, kontrakt och kunskap som på datorn, ingen ny order, inget nytt i `ui/`. Datorns utseende är oförändrat (bildjämförelsen). Stående och liggande, minst 360 px bredd, tryckytor minst 44 px, safe-area, tangentbordet får inte täcka orderfältet. Kurs, fart, djup, befäl och besättningens fråga med Ja och Nej syns i alla vyer. En dragen mätare ger ordern först efter `Ge order`. Eld, salva, kärnladdning och nödblåsning blir aldrig knappar.

Lärdomar från MV1, prova dem under bygget med riktiga tryck i Chromium och WebKit: dubbeltryck och tryck strax intill får aldrig ge fel order, avsiktliga tryck får inte sväljas, inget får flytta sig under fingret när en rad eller varning dyker upp, och ett kort får inte täcka en knapp eller frågan med Ja och Nej.

Allt spelaren ser är svenska, texterna i `ord.json` inför engelskan. Spelaren räknar aldrig själv; sanning och kunskap hålls isär. Scenariernas fingeravtryck är oförändrat. Rör så lite som möjligt av `sim/campaign.py`, `sim/uppdrag.py`, `sim/overfart.py` och serverns överfarter, eftersom andra bygger där.

Prov: tester per steg, `uv run python tests/valj.py`, `npm run check`, Playwright i telefonstorlek i Chromium och WebKit, stående och liggande, referensbilder för Linux, sparprovet för V3, och hela sviten i Actions (`tests/ci.py` med `alla=1 bilder=1`; grenar `test/*` får pushas). Ta bort dina egna testgrenar efteråt om det går.

Klart: en commit eller fler per steg, granskat och rättat av dig själv, pushat efter varje steg så att V3 kan hämtas före resten, dokumentationen (`docs/ANDRINGAR.md`, `docs/system/vyer.md`, `web/README.md`, README på båda språken) i takt, och en pull request mot `bygg/varlden`, ALDRIG mot main. Slå inte ihop något. Avsluta med vad som är byggt, skärmbilder, vad som är osäkert (en emulerad telefon är ingen riktig telefon) och vad som måste göras på Mac.

Kräver något ett nytt beslut av kaptenen: bygg det som går utan det och fråga. Avsluta commits med raden: Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
