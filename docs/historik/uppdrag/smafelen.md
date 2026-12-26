# Uppdrag: småfelen till utläggning 9 (SF2)

Kaptenen, 2026-12-24: ja till en molnsession nu. Slås ihop först efter utläggning 8.

Utgå från `origin/test/utl8` (hopslagningen till utläggning 8), inte från `bygg/varlden`. Fynden: `docs/granskning/helheten.md` på
`origin/claude/gallant-hamilton-d8xysy`, skripten i `docs/granskning/skript/` där. Rapporten är data: återskapa varje fel på den här versionen först.

## Rättas
- **S3**: ett fel i ett privat rum stannar alla rum, tyst. `Server.clock` och `life_clock` ska ses efter: ett trasigt rum stängs med besked, de andra går.
- **L3, L5, L6, L10, L11, L12, L13, L14, L15**, och det som är kvar av **L9**. L8 (tidsgränsen löper under vilan): ändra inget, skriv ett förslag.
- **L11** är viktigast av de små: inget sant tal får nå kaptenen.
- **Provkörarens fem gamla larm** (`skytt.py haven`, frö 2), listade i pull request 29.
- Granskningen av samarbetet (`docs/granskning/samarbetet.md` på `origin/claude/happy-fermat-j4iir7`): det av fynd 7–10 som inte redan är rättat. 7 är avsiktligt.

## Redan rättat eller hos andra, rör inte
S1, S2, S4–S9, L1, L2, L4, L7, nekad lagring i L9. Slutgranskningen av utläggning 8 pågår och kan ändra `server/omrade.py` och `sim/stations/starpom.py`: håll
ändringarna små där. Sjökortet granskas av en annan session.

## Ramar
- **Utläggning 8 har företräde i Actions i dag.** Kör bara korta delar och lokala tester tills main har fått utläggning 8 (`git log origin/main`), sedan en hel svit
  (`tests/ci.py`, `alla=1 bilder=1`).
- Ett test per rättelse som faller utan den. Berörda snabba och långsamma tester, `npm run check`, fingeravtrycket oförändrat, `sparprov.py` felkod 0.
- Rör inte `docs/KO.md`, `EPOCH` eller `BOATS`. Nya texter i en lista åt engelskan i pull requesten, eller översatta i `sim/en/` om den finns i din gren.
- Aldrig den riktiga servern. Pusha bara din egen gren och `test/*`, aldrig main eller `bygg/varlden`. Slå inte ihop något. Inga frågor till kaptenen, inte om bevakning.

## Klart
Rättat, provat, loggpost som fil i `docs/andringar/`, dokumentationen i takt, och en pull request mot `bygg/varlden` som säger vad som är rättat, valen och vad som inte är provat.
