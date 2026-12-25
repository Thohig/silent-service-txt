## 2026-12-25 – Mindre minne på servern: båtarna i samma hav delar sjökortet

- **För spelaren** ändras ingenting: vyerna, orderna och sparfilerna är desamma. Servern får mer luft när Clyde är fullt.
- **Mätt först** (åtta båtar, ~3 h speltid, en körning per hav på Macen): Clyde 384 MB, Karibien 154, Norska havet 185, Nord-3 139, passen 76 och 81.
  Clyde var alltså fortfarande mer än dubbelt så tungt. **Efter:** Clyde 136 MB, Karibien 144.
  Toppen i Clyde, som avgör mot serverns gräns, sjunker mindre: 402 ⇒ 204 MB i drift och 332 ⇒ 258 MB vid en omstart ur filen.
  Bara Clyde och Karibien är mätta efteråt, och inget på servern.
- **Vad det var:** varje båt hade en egen tabell med numren på kortets ~32 000 fasta delar, och det som fallit ur vyn glömdes först när det var fler än dem.
  Nu delar båtarna kortets delar och nummer, och varje båts gamla delar glöms efter vad den själv har. Klienten får beskedet att glömma (`pruned`)
  oftare i Clyde, som den redan fick i de andra haven. Bottnens rutnät i Clyde delas också mellan lika kort.
- **Var:** `remote.ChartItems`, `chartfile.FixedChart.by_object`, `seabed._firth_grid`; mätningen `kalibrering/havsminne.py`, siffrorna i `docs/SERVER.md` § 6.
  **Tester:** `tests/test_chartfile.py`.
