# Molnuppdrag: resten av de kända felen (SM4 punkt 1, 3, 4, 6, 7, 8 och 9)

Varje punkt utreds för sig och får sitt besked; rätta bara det bekräftade.
- **1, sparandet:** en mätning före utläggning 11 gav 2,7 s för ett hav med åtta båtar efter fyra timmars krig, nästan allt i kodningen, och `HeardEvent` (6,5 MB) och
  `HeardMark` (4,1 MB) störst av 15,8 MB. Pröva att gallra dem först (utan att vyerna förlorar något som syns). Trådar eller `fork` bara om det behövs, och då med prov
  på att filen alltid går ihop, också vid SIGTERM, utloggning och omstart.
- **3, färre rapporter:** jämför samma frön före och efter rådens ordning och hitta skälet. **4, beredskapen:** utan att höja falsklarmen.
- **6, `direktiv posten`:** säg det när han inte hinner. **7, packisen**, **8, posten:** staben ska inte räkna på en sanning som båten inte kan veta när svaret når kaptenen.
- **9, jagaren vid inträdet:** ändrar det svårigheten är det en fråga, ingen rättning.
- Rör inte `sim/advice.py`, starpoms filer eller klienten: de hör till de andra två.

## Gemensamt för alla tre
- Läs `CLAUDE.md` och `docs/historik/uppdrag/utl12-smafelen.md`. Lägg din gren på `bygg/varlden` (utläggning 11 med uppdragen). Pull request mot `bygg/varlden`, aldrig mot main,
  och slå inte ihop något: en push till main lägger ut spelet hos spelarna. Rör inte servern.
- Repot är offentligt: inga hemligheter, inga uppgifter om spelare, inga sökvägar från någons dator.
- Pröva först att felet finns kvar. Varje rättning har ett test som faller på koden före. Rätta aldrig på misstanke.
- Varje punkt får ett besked i pull requesten: bekräftat och rättat, bekräftat men inte rättat (varför), eller går inte att återskapa (vad som provats).
- Ändrar en rättning svårigheten eller ett beslut av kaptenen: gör den inte, skriv frågan i pull requesten.
- Sparfiler från `5cd728a0` och från `bygg/varlden` ska gå att läsa (`kalibrering/sparprov.py`). `EPOCH` och servergränserna rörs inte. Svenska och engelska.
- Loggpost i `docs/andringar/2026-12-25-<namn>.md`, rättade rader ur `docs/TODO.md`; rör inte `docs/ANDRINGAR.md` eller `docs/KO.md`.
- Mätningar i Actions (`kalibrering/matning_ci.py`) eller på din egen maskin. Hela sviten en gång på slutversionen: `uv run python tests/ci.py namn=<namn> alla=1`.
  Kön i Actions delas med utläggning 11: kör inte hela sviten i onödan.
- Fråga inte om bevakning av pull requesten. Välj själv i vanliga frågor och skriv valen i den.
