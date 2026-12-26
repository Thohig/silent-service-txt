# Utredning: spår A som reserv, om C inte håller (2026-12-19)

Kaptenen bad om en reserv om grafiken C (instrumenten, beslut 9 i `docs/historik/PLAN_VARLDEN_D3.md`) inte blir bra: inte de
gamla tecknen rakt av, utan **ny och bättre grafik som ändå känns som en terminal**. Det är spår A i skisserna 2026-12-17,
"terminalen ritad med pixlar", så som kaptenen uppfattade det. Det är en reservplan, inget som byggs nu.

## Läget

- **Klienten** ritar C i SVG och canvas: ~7 900 rader i `web/client/src/vyer/` (2026-12-25; ~4 400 när planen skrevs), och telefonens vyer i `mobil/` ärver dem. Geometrin (kortet, sonarens spår,
  profilen, siluetten, skrovet) står i ritningsfilerna (`kortritning.ts`, `sonarritning.ts`, `profilritning.ts`,
  `utsiktritning.ts`, `skrovritning.ts`), och färgerna är två uppsättningar värden i `stil.css` (ljusa, mörka; rött
  ljus ovanpå) som vyerna läser och aldrig skriver själva (`tema.ts`).
- **Typsnittet** finns redan: `web/client/fonts/k114-mono*` (DejaVu Mono med egen braille).
- **De gamla ritarna** i `ui/*_render.py` (~4 300 rader) är rena funktioner från vyns data till `rich.text.Text`, samma
  data som klienten får. Provat 2026-12-19: åtta av elva laddas utan Textual; sjökortet, sonaren och översikten hämtar
  bara `QUALITY_STYLE` ur `ui/widgets.py`.

## Spår A: C:s innehåll, terminalens drag

**Det som behålls ur C:** det C valdes för. Osäkerheten syns som form (ellipsen runt lösningen, siluetten som blir
skarpare med bedömningen), sonarens spår rör sig jämnt, kurvorna har sina siffror och banan sina tider, hotet och
förslaget syns först på huvudskärmen.

**Det som tas ur terminalen:**
- **Rutnätet styr allt.** Text, ramar och rubriker ligger i celler av fast storlek i k114-mono. Paneler med ramtecken
  (`┌─┐`), markering i inverterad text, en blinkande markör i orderraden. Inga rundade hörn, ingen skugga, inget papper.
- **Bilden ritas i punkter.** Linjer, kuster, ellipser och spår ritas som punkter i braillens stil, men tätare än
  braillens 2 × 4 per cell (t.ex. 4 × 8), och lagda på samma rutnät. Det blir jämnt där terminalen hackade (ellipsen
  blir rund, spåret glider), men det ser fortfarande ut som tecken och inte som en vektorbild. Styrkan och
  osäkerheten blir punkternas täthet (raster), inte glöd eller oskärpa.
- **Terminalens färger.** Mörk botten och få, mättade färger (de i `ui/styles.py`: ockra, rött, grönt, cyan för
  egen båt), som en tredje färguppsättning i `stil.css` eller i stället för de två. Rött ljus ligger ovanpå som förut.
- **Skarpa kanter.** Inga kantutjämnade linjer: punkterna ritas som skarpa rutor i hela bildpunkter.
- **Inte:** fosfor, glöd, krökt skärm eller CRT-filter (avrått 2026-12-17, gäller fortfarande).

## Hur det byggs

1. **Punktytan** (1–2 steg): en gemensam yta i TS (`punktyta.ts`) som ritar linjer, ellipser, fyllnad och raster i
   punkter på rutnätet och lägger text i cellerna; en canvas per vy. Motsvarar `ui/canvas.py` (`DotLayer`), men i
   högre upplösning.
2. **Vy för vy** (ett steg per vy, ~6–8 steg): sjökortet, sonaren, profilen, utsikten, ubåten och centralen byter
   SVG-ritningen mot punktytan. Geometrin i ritningsfilerna behålls; det är bara sista ledet, hur den läggs ut, som
   byts. Huvudskärmen, loggen och listorna är mest CSS (rutnät, ramar, färger).
3. **Ett utseende, inte två.** Väljs det här blir det klientens grafik i stället för C:s yta, så att inget ritas två
   gånger (A som andra utseende avråddes 2026-12-17 av samma skäl).

**Innan något byggs:** en skiss av en vy (sjökortet med en ellips, eller sonaren) i C och i terminalens drag, sida
vid sida, som en artefakt. Ett steg, och det avgör om riktningen håller.

## Reserverna

- **Bara färgerna** (1 steg): terminalens färger och typsnittet överallt, C:s former orörda. Billigast, men det ser
  fortfarande ut som C.
- **De gamla ritarna i workern** (3–5 steg): Pyodide-workern (6.4) kör `ui/*_render.py` på samma vydata och klienten
  visar `Text` som rader i k114-mono. Exakt den gamla bilden utan att något ritas två gånger, men flerspelet behöver då
  Pyodide (~15 MB i stället för < 1 MB), och C:s former försvinner.
- **A ritat om i TypeScript** eller **gamla webbversionen mot servern**: avrådda (dubbelt underhåll; struken i beslut 1).

## Rekommendation

Ingenting nu. Blir C fel: gör skissen först, sedan punktytan och vyerna en i taget, med början i den vy som känns
sämst. Det som håller vägen öppen gäller redan och ska inte brytas: vyerna läser färgerna som värden, och geometrin
står skild från hur den ritas.
