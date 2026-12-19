# Utredning: den gamla grafiken i nya klienten, om C inte håller (2026-12-19)

Kaptenen bad om en reserv: hur nära terminalversionens grafik (Textual, tecken och braille) kan den nya klienten
(`web/client/`) komma, om grafiken C (instrumenten, beslut 9 i `PLAN_VARLDEN_D3.md`) inte blir bra? A i
skisserna 2026-12-17 var "terminalen ritad med pixlar"; det är den riktningen det gäller.

## Läget

- **Klienten** ritar C i SVG och canvas: ~4 400 rader i `web/client/src/vyer/`, färgerna som två uppsättningar
  värden i `stil.css` (ljusa, mörka; rött ljus ovanpå), som vyerna läser och aldrig skriver själva (`tema.ts`).
- **De gamla ritarna** i `ui/*_render.py` (sjökortet, sonaren, profilen, periskopet, bryggan, centralen, ubåten,
  systemtavlan, översikten, hytten; ~4 900 rader med `canvas.py` och siluetterna) är rena funktioner: vyns data
  (`ChartView`, `SonarView`, `PeriscopePicture` …) in, `rich.text.Text` ut. De importerar inte Textual, bara
  `rich.text`. De är samma data som klienten redan får (`sim/wire.py`, `GameView`).
- **Typsnittet** finns redan i klienten: `web/fonts/k114-mono*` (DejaVu Mono med egen braille), från webbversionen.
- **Terminalen är verkstad** (beslut 2026-12-17): ritarna i `ui/` underhålls ändå, eftersom verkstaden används.

## Fyra vägar, från billigast

| | vad | likt det gamla | kostnad | underhåll |
|---|---|---|---|---|
| **1. Terminalens färger** | en tredje färguppsättning i `stil.css`: mörk botten, terminalens färger, typsnittet k114-mono överallt, inga papper eller glöd | färgen och känslan; formerna är C:s (runda ellipser, jämna linjer) | 1 steg | ingen extra: vyerna läser bara värdena |
| **2. De gamla ritarna i workern** | workern (6.4, Pyodide) kör `ui/*_render.py` på samma vydata och klienten visar `Text` som rader i k114-mono (färgerna som spans) | **samma bild som i terminalen**, tecken för tecken | 3–5 steg (bryggan `Text` ⇒ HTML, workern laddar `rich` och ritarna, vyernas tangenter i TS) | liten: ritarna finns redan och underhålls för verkstaden |
| **3. A ritat om i TypeScript** | rutnät och braille i TS (`canvas.DotLayer`), varje vy ritad om i tecken | nära, men en kopia som glider isär | ungefär halva M4 | dubbelt: varje vy två gånger (avrådd 2026-12-17, gäller fortfarande) |
| **4. Gamla webbversionen mot servern** | Textual i Pyodide med `PushGame` över websocket | exakt, också layouten | 2–4 steg | två klienter; struken i beslut 1 (D3) |

Väg 2 och väg 1 kan blandas **per vy**: det var mellanvägen 2026-12-17, A för centralen och systemtavlan och C för
sonaren, sjökortet och utsikten. Med väg 2 kostar varje sådant val nästan inget, för den gamla vyn finns redan.

## Det väg 2 kostar

- **Storleken:** beslutet om workern var "inget Textual, `rich` eller `ui/`" för att spara ~3 MB. Med väg 2 laddas
  `rich` och ritarna (inte Textual), och bara när den gamla grafiken är vald. Ensamspelet laddar Pyodide ändå
  (~15 MB); **flerspelet** gör det i dag inte (< 1 MB) och skulle behöva Pyodide för att rita, alltså samma
  start som ensamspelet.
- **Takten:** ritarna går i webbversionen i dag i samma takt (vyerna högst 4/s), så de räcker; sjökortet och
  sonaren ritas om bara när deras data ändrats.
- **Det som inte följer med:** Textuals layout (rutorna runt vyerna, huvudraden, orderraden) och vyernas tangenter
  (`EMPTY_KEYS`). Dem ritar klienten själv, i samma stil som rutnätet. Orderraden, förslagen, loggen och ljudet är
  klientens som förut.
- **Det som C har och det gamla saknar:** osäkerheten som form (ellipsen blir trappsteg), jämna rörelser i sonaren,
  siluetten som blir skarpare med bedömningen. Det var skälen till C; de försvinner i de vyer som går tillbaka.

## Rekommendation

1. Blir C fel: pröva **väg 1** först, ett steg. Det visar om det är färgerna och känslan som saknas, eller formerna.
2. Saknas formerna: **väg 2**, vy för vy, med början i den vy som känns sämst. Den ger den gamla bilden exakt utan
   att något ritas två gånger, för ritarna i `ui/` finns kvar för verkstaden.
3. Väg 3 bara om Pyodide i flerspelet visar sig för tungt; väg 4 bara om hela klienten överges.

Inget av detta behöver göras nu. Det som håller vägen öppen, och som redan gäller: vyerna i klienten läser
färgerna som värden (väg 1), och vydatan är densamma som ritarna i `ui/` tar (väg 2). Den regeln ska inte brytas.
