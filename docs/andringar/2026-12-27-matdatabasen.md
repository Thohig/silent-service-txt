## 2026-12-27 – Mätdatabasen: botarnas spel sparade över versionerna (MD1)

- **I spelet:** ingenting. Det är ett verktyg för felsökningen, och bara botarnas spel sparas, aldrig något om spelare.
- **Vad det ger:** när ett larm först syntes och i vilka spel, förlusterna per hav och version med osäkerhet, och vad som skiljer samma spel i två versioner. En ny version
  kan jämföras med en som redan är mätt utan att den gamla mäts om. Mac och Linux, och olika långa spel, blandas aldrig.
- **Fylls** av havsmätningarna själva, och av `databas.py natt` med provkörarens nätter (GitHub sparar dem fjorton dygn, förut tre). Ett spel som går olika två gånger med samma version märks.
- **Var:** `kalibrering/databas.py`, en SQLite-fil i huvudmappens `.matning/`, utanför git. Krokarna i `matning_ci.py` och `skytt.py haven`, som nu också skriver platsen i
  sina filer: `ihop` vägrar blanda Mac och Linux.
- **Prov:** `tests/test_databas.py`, och tre nätter och tre utläggningsmätningar inlästa.
