# K-114 i webbläsaren

Så är webbversionen byggd och publicerad. För att spela behövs bara sidan:
https://thohig.github.io/silent-service-txt/ (se README.md, Spela).

Spelet körs i webbläsaren med [Pyodide](https://pyodide.org) (CPython i WebAssembly) och
[xterm.js](https://xtermjs.org). Det är samma `sim/` och `ui/` som i terminalen; nytt är bara
drivrutinen som ritar och läser tangenter, ljudutgången och talet. Sidan är statisk och ligger på
GitHub Pages: https://thohig.github.io/silent-service-txt/

    uv run python web/bygg.py                  # bygger web/dist
    python3 -m http.server -d web/dist 8000    # prova på http://localhost:8000

`?seed=N` och `?scenario=kuba` i adressen motsvarar `--seed` och `--scenario`.

## Filerna
- `index.html`: laddar xterm.js och Pyodide från jsDelivr, numpy ur Pyodide och Textual
  (fast version, `TEXTUAL`) från PyPI, packar upp `k114.zip` och startar `start.main`.
  Bygger också ljudet (`makeAudio`: en AudioWorklet i 22 050 Hz) och talet (`makeSpeech`:
  `speechSynthesis`) och lämnar dem till Python i bryggan (`bridge.audio`, `bridge.speech`).
- `start.py`: väljer drivrutinen (`TEXTUAL_DRIVER`), lappar Pyodide 0.29:s `WebLoop.create_task`
  (anropar `asyncio.tasks._set_task_name`, som Python 3.13 saknar), kopplar sidans ljud och
  tal (`WebOut.sink`, `ui.ambience.OUTPUT = WebOut`, `WebSpeech.bridge`) och startar `SubApp` med ljudet på.
- `pyodide_driver.py`: Textual-drivrutinen. Skriver till terminalen i sidan, tar tangenter och
  storlek från den på samma händelseslinga (inga trådar). Provas i CPython i `tests/test_webb.py`.
- `web_audio.py`: ljudutgången (`WebOut`, samma gränssnitt som `ui.ambience.AmbientOut`). Fyller var
  50:e ms på en kö 0,25 s fram ur mixern; sidans AudioWorklet (`index.html`, `WORKLET`) spelar kön i
  22 050 Hz, en processor och kö per `WebOut` (`audio.channel()`), så att menyns och spelets ljud blandas
  medan ordern skrivs ut. Ljudklockan står still tills sidan fått en tangent eller ett klick; sedan väcks
  ljudet av sig själv när webbläsaren stänger det (Safari gör det av och till, `interrupted`). Tar kön slut
  fylls den 0,1 s längre fram, högst 1 s (`WebOut.ahead`). Felsökning: `k114ljud` i konsolen (tillståndsbyten,
  glapp) och raderna `ljudet: …`. Mixern kostar ~0,3 ms
  per block om 46 ms i Pyodide, syntesen av bakgrundsljuden 0,2 s och menyns 1 s.
- Talet: `ui.voices.WebSpeech` (vald av `voices.backend()` under Pyodide) läser upp med webbläsarens
  `speechSynthesis` genom sidans `makeSpeech`: Alva och Milena om de finns (Safari och Chrome på Mac
  har dem), annars en annan röst på språket. Utan rysk röst talar besättningen svenska. Talet går inte
  genom mixern, så telefon- och skotteffekten finns inte i webben. Radio Moskva i menyn är inspelad med Milena
  (`ui/radio/`, `spela_in_radio.py`) och går genom mixern och radion som i terminalen.
- `spela_in_radio.py`: spelar in Radio Moskvas sändningar med Milena till `ui/radio/` (på en Mac; kör om
  när `BULLETINS` ändras och committa). Apples licens för systemrösterna gäller personligt, icke-kommersiellt
  bruk; inspelningarna ligger på en offentlig sida.
- `bygg.py`: packar `sim/`, `ui/` och startfilerna till `k114.zip` bredvid sidan och ikonerna, och förrenderar
  webbklientens ljud till `flerspel/ljud/` (`ljud.py`; därför kör Pages den med `uv`, numpy och `soundfile`).
- `ljud.py` (M6.1): webbklientens ljud som filer, ur samma syntes som Textual-versionen (`ui/ambience.py`,
  `ui/audio.py`, `ui/menu_audio.py`) och Radio Moskvas inspelningar genom `radio_voice`. MP3 (~2 MB i allt, som wav
  15 MB) i mapparna `ombord/`, `larm/`, `hydrofon/`, `meny/` och `radio/`, och `ljud.json` (fil, slinga eller inte,
  längd i rutor, kontrollsumma). En slinga får 0,25 s av sig själv vikt runt i båda ändar, så att MP3-avkodarens
  fördröjning inte ger en skarv: klienten loopar exakt `rutor` rutor därinne. Klientens egna bygge (`bygg.mjs`) har
  inga ljud; `uv run python web/ljud.py` lägger dem i `web/client/dist/ljud`. Tabellerna (vilket larm till vilken
  rapport, volymerna) exporteras till `ord.json` (`exportera.py`, `ljud`). `tests/test_webbljud.py`.
- Renderaren: xterm.js ritar med WebGL (`@xterm/addon-webgl`), annars canvas (`@xterm/addon-canvas`), annars
  med HTML-element (`useRenderer` i `index.html`). WebGL och canvas ritar ramar och block exakt i cellen, utan glapp
  mellan raderna, och är mycket snabbare än HTML-elementen. `?renderare=canvas` eller `?renderare=dom` väljer för
  felsökning; `k114renderare` i konsolen säger vilken som går.
- Typsnittet: `fonts/k114-mono*.woff2` (normal, fet, kursiv, fet kursiv; ~90 kB var), DejaVu Sans Mono 2.37 beskuret
  till det spelet skriver, med brailletecknen ritade i cellen (DejaVu Sans Mono har ingen braille: webbläsaren tog
  dem ur ett annat typsnitt, och periskopet, kompassen och vattenfallet blev glesa). Görs av `typsnitt.py` ur
  DejaVus ttf-filer (`uv run --with fonttools --with brotli python web/typsnitt.py <mapp>`); filerna och licensen
  (`fonts/LICENSE-DejaVu`) committas och kopieras av `bygg.py`, som sätter filens kontrollsumma i sidans
  adress (`?v=…`), så att ett ändrat typsnitt aldrig tas ur webbläsarens cache. Sidan väntar på typsnittet (högst 3 s) innan
  terminalen mäter sina celler. De kursiva saknar några symboler (★ ☎ ✠ …), som webbläsaren tar ur ett annat typsnitt.
- Textstorleken (`fontSizeFor` i `index.html`): så stor att vyerna får minst ~150×45 tecken, 14–24 px, räknad
  om när fönstret ändras. `ctrl`/`cmd` med `+ - 0` flyttar den en pixel i taget i stället för webbläsarens zoom
  (sparas i `localStorage`, `k114.textstorlek`). `k114term` i konsolen är terminalen.
- Ikonerna: `k114.png` (1024 px), flikikonen `k114-32.png` och `apple-touch-icon` `k114-180.png`,
  länkade med storlek i `index.html`. Safari visade ingen ikon när bara den stora fanns. Filerna görs av
  `ikon/bygg.py` (`WEB_SIZES`) och kopieras av `bygg.py` (`ICON_SIZES`). Safari sparar ikoner länge: syns
  ingen efter en ändring, töm `~/Library/Safari/Favicon Cache`.

## Skillnader mot terminalen
- **Inga trådar:** en kort variants uppvärmning körs i bitar (`Game.warm_up_steps`) mellan
  ritningarna i stället för i en tråd (`ui/app.py`, `THREADS`).
- **Ljudet** startar på, som i terminalen (sedan 2026-11-24; hörs först efter en tangent eller ett klick); `ljud` eller
  Inställningar slår av och på (`ctrl+t` tar Chrome själv). Allt utom talet går genom mixern som vanligt (`ui.audio.WebPlayer`); talet är webbläsarens
  (`voices.WebSpeech`), utan telefon- och skotteffekt; Radio Moskva är inspelad och låter som i terminalen. Menyns
  syntes görs utan tråd och låser sidan ~1 s när menyn visas med ljudet på.
- **Tangenter:** webbläsarna på Windows och Linux tar `ctrl+t` och `ctrl+w` innan sidan får dem. Ljudet
  har därför också `ctrl+l`, och texterna i webben visar den (`ui/keys.py`). Under ett uppdrag frågar sidan
  innan den stängs eller laddas om (`beforeunload` i `index.html`, `start.in_patrol`). `ctrl+q` och menyns
  Avsluta stänger spelet. Sanningsloggen skrivs i minnet och försvinner när sidan laddas om.
- **Fart:** simuleringen går 1–2 gånger långsammare än i CPython (övning ~8 ms per tick mot ~4).
- **Telefoner:** är terminalen mindre än 100×30 tecken, eller har enheten pekskärm utan mus, visar
  sidan en varning innan Pyodide laddas (`mobileWarning` i `index.html`): spelet är för dator, vrid
  telefonen om den står upp, och vyerna nås med ord (`central`, `sjökort`, `sonar` …, `översikt` tillbaka) eftersom
  telefonens tangentbord saknar Tab och Esc. "Spela ändå" startar spelet och sparas i `localStorage`.
- **Första laddningen** hämtar ~15 MB (Pyodide, numpy, Textual); sedan har webbläsaren det i cache.

## Publicering
`.github/workflows/pages.yml` bygger och publicerar när testerna (`tester.yml`) gått igenom för en push till main,
och bygger då den commit som testades (sedan 2026-12-17; en push som bryter något når aldrig webben, och bara
dokumentation kör inga tester och publicerar inget). För hand, utan att vänta på testerna: Actions › pages › Run
workflow, eller

    gh workflow run pages.yml --ref main

Två jobb sedan 2026-11-25: `build` packar och laddar upp, `deploy` publicerar. I ett jobb hittade publiceringen
ibland inte paketet som just laddats upp ("Found 0 artifact(s)").

Pages är
påslaget (Source: GitHub Actions, 2026-11-21) och repot offentligt. Besökarna hämtar Pyodide och
xterm.js från jsDelivr och Textual från PyPI; sidan har ingen spårning och sparar inget.

### Flerspelet (`flerspel/`)
`pages.yml` bygger också webbklienten (`web/client/`, `node bygg.mjs`) till `flerspel/` bredvid spelet. Serverns
värd kommer från repo-variabeln `K114_SERVER` (Settings › Secrets and variables › Actions › Variables) och byggs in
med esbuild. Den står aldrig i repot. Utan variabeln säger sidan att ingen server är inställd. `?server=wss://…` i
adressen går före, och på localhost ansluter sidan till `ws://localhost:8802/k114`
(`uv run python -m server --alla-origin`). Huvudmenyns Flerspel öppnar `flerspel/` i samma flik
(`pyodide_driver.open_url`). `web/bygg.py` tar med sidan lokalt när `web/client/node_modules` finns.
Sidan sparar platsen i rummet (koden och nyckeln, per server) i `localStorage`, och inget annat.

### Ensamspelet i klienten (`flerspel/`, M6.4)
Ett uppdrag går utan servern, i en Web Worker (`web/client/src/worker.ts`, byggd till `worker.js`): Pyodide (samma
version som `index.html`) och numpy från jsDelivr, och `py/k114-sim.zip` bredvid sidan, med `sim/` och `worker.py`
(`sim_paket.py`; `bygg.py` lägger den i `flerspel/py/`). Inget Textual, ingen `rich` och inget `ui/`
(`tests/test_webbworker.py`). `worker.py` (`Ensam`) kör ett rum med en båt (`sim.net.Room.scenario`) med samma plats och
samma sändningar som servern, och rummets klocka (`sim.net.Clock`, som servern kör i asyncio) på `setTimeout`.
Klienten (`ensam.ts`, `LokalAnslutning`) tar emot samma meddelanden som över websocketen, så skärmen är densamma.
Menyns uppdrag startar där (6.5): ordern skrivs ut medan vakten går, och klockan börjar när kaptenen tar befälet.
`?scenario=kuba` (och `?seed=N`) i klientens adress startar ett uppdrag direkt. Lokalt, efter `node bygg.mjs`:

    uv run python web/sim_paket.py web/client/dist
