# Fartygens siluetter

Fartygen i utsikten (periskopet, kikaren och bryggan) är konturer ur egna modeller i Blender. Klienten läser bara
`web/client/siluetter.json`; Blender och shapely behövs när en modell ändras, inte för bygget, testerna eller CI.

```bash
python3 web/siluetter/gor.py                                   # modellerna → web/client/siluetter.json (~15 s)
cd web/client && npm ci && node ../siluetter/ark.mjs           # arket med alla typer: docs/bilder/siluetter.png
cd web/client && npx vitest run test/siluett.test.ts           # måtten, inget svävar, fören åt rätt håll
```

- `fartyg.py`: en modell per typ (`utsikt.profiler` i `ord.json`), byggd av lådor, skivor och stänger efter en förebild
  från 1962. Körs av `gor.py` i en egen process (`Blender --background --factory-startup`), aldrig i ett öppet Blender.
  Inga hämtade modeller.
- `kontur.py` (shapely, `uv run --no-project --with shapely`): projicerar trianglarna för var 5:e grad 0–90° och förenar
  dem till ytterkonturer, kroppen och masterna för sig.
- `gor.py`: båda i ordning, och filens storlek. `BLENDER=…` om programmet ligger någon annanstans.

**Måtten är spelets.** Längden, bredden, skrovets höjd i fören och masttoppen kommer ur `ui/silhouettes.py` och
`sim/periscope.py`, för spaningstrålaren och Foxtrot ur `web/client/src/siluettmatt.json` (Foxtrots höjder är desamma som i `HEIGHTS`, testat). `kontur.py` stannar om de inte stämmer, om något svävar eller om ett fartyg inte är lika på båda sidor.

**Varför bara 0–90°.** En siluett visar inte om sidan är nära eller långt bort. För ett fartyg som är lika på båda sidor är
den därför densamma vid v och 180° − v från fören (skriptet prövar det), och babord är spegelbilden av styrbord.

**Formatet:** `steg` (grader) och `typer`; per typ `enhet` (banornas steg i meter), `skorstenar` [x, z], `brygga` [x, halva
bredden, z], `topp` [x, z], `foren` (förstäven i vattenlinjen, x) och `vinklar`: [vänster kant, höger kant, kroppens bana,
masternas bana] med fören åt höger. Hål i banorna: `fill-rule: evenodd`.

**Ny typ:** en funktion i `fartyg.py` och namnet i `TYPER`, en profil i `ui/silhouettes.py` och höjder i `HEIGHTS`, eller båda i
`siluettmatt.json` (bara klienten). Vilken siluett som ritas när avgör spelet (`sim/stations/lookout.py`, `ship_type`): aldrig mer än
rapporten säger.
