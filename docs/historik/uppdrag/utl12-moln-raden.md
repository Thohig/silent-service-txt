# Molnuppdrag: råden som krockar, och starpom (SM3, SM5 punkt 2, SM4 punkt 2, 5 och 10)

1. **Utred först:** kör paren i `skytt.KNOWN` och nattens larm (provkorare 51749441185, 60 larm på 3138 speltimmar) och gruppera efter orsak, så att en rättning
   tar flera par. Sortera i riktiga fel, oraklets fel och kända. Faror utan råd (`fara_utan_råd`, 10 fall) är allvarligast.
2. **Rätta** det bekräftade, minsta möjliga ändring. Läs *Rådens ordning* och *Förslagens regler* i `docs/system/besattning.md` först. Rättat par ⇒ raden bort ur `KNOWN`;
   lägg aldrig till en rad för att få tyst. Starpoms girar (SM3 punkt 3) bara om avståndet till eskorten inte blir sämre.
3. **Mät** före och efter på samma frön: förluster, tid som jagad, utförda uppdrag, råd per timme, vändningar. `kontroll` som baslinjen, provköraren utan nya larm.
- Din är `sim/advice.py` och starpoms filer (`starpom.py`, `keep_off.py`, `report_ascent.py`). Rör inte klienten eller det `test/utl12-radio` ändrat.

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
