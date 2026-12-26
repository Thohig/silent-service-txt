# Molnuppdrag: granska och gör klart skärmen och sambandet (SM1, SM2, SM5 punkt 1)

Byggt men ogranskat: `test/utl12-skarm` (SM1 och webkitprovet) och `test/utl12-radio` (SM2). Slå ihop båda till din gren och granska dem som om någon annan
skrivit dem; lita inte på beskeden i dem. Byggarnas sista kontroller avbröts.
- **Skärmen:** titta själv på bilder i 1024, 1600 och 1920 punkter och i telefonformat, ljust och mörkt, på båda språken. Telegrammen efter omladdning: inga egna
  rapporter, ingen ny text från spelare (`docs/SERVER.md` § 3), en äldre klient mot en ny server och tvärtom, fjärrvyn. Referensbilderna bara för medvetna ändringar.
- **Webkitprovet:** är det provet, maskinen eller ett riktigt fel i Safari att ordern i ensamspelet inte kom på tre minuter?
- **SM2:** punkt 3 (back 2) uppges redan rättad i utläggning 8: bekräfta det med eget prov. Mät före och efter på samma frön att det inte blir fler förluster, fler
  missade sambandstider eller mer tjat. Vilan: kaptenen som väcks ska varken få gamla sambandsrader eller anmärkning, i alla fyra haven.
- Rätta det du hittar. Rör inte `starpom.py`, `keep_off.py`, `report_ascent.py`, `sim/advice.py`: de hör till de andra två.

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
