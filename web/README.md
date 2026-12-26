# K-114 i webbläsaren

Så är spelet i webbläsaren byggt och publicerat. För att spela behövs bara sidan:
https://thohig.github.io/silent-service-txt/ (se README.md, Spela).

Startsidan är klienten (`web/client/`, TypeScript och esbuild, sedan bytet M8, `docs/BYTET.md`): menyn, Världen mot servern
(`server/`, `docs/SERVER.md`) och, bara i utvecklingsläget (`?utveckling=1`), rummen för två kaptener och uppdragen i en
Web Worker med Pyodide (avsnittet "Ensamspelet i klienten"). Samma skärm mot workern och mot servern: båda skickar samma meddelanden (`sim/net.py`). Textual i
Pyodide med xterm.js, som låg på startsidan före bytet, togs bort i 8.3; `ui/` är nu bara verkstaden i terminalen.

    uv run python web/bygg.py                  # bygger web/dist (klienten när web/client/node_modules finns)
    python3 -m http.server -d web/dist 8000    # prova på http://localhost:8000
    uv run python -m server --alla-origin      # servern på port 8802, som sidan på localhost ansluter till
                                               # (--valj-hav: med ?utveckling=1 går det att välja hav; annars väljer staben)

    cd web/client && npm ci                    # en gång
    npm run check                              # typerna och vitest
    npm run e2e                                # Playwright: alla webbläsare (-- --project=chromium för en)
    npm run watch                              # bygger om klienten till web/client/dist vid varje ändring

`?seed=N` och `?scenario=kuba` i adressen motsvarar `--seed` och `--scenario`.

## Klientens delar
TypeScript utan ramverk (`dom.ts`), byggt av `client/bygg.mjs`. Vägen från spelet till skärmen och tillbaka:

    server/ (websocket)  → anslutning.ts ┐
    worker.py (Pyodide)  → ensam.ts      ┴→ spel.ts → skarm.ts → vyer/, mobil/, tal.ts, ljud/
    kaptenens order: orderrad.ts → skarm.ts → anslutning.ts eller ensam.ts → `Game.command`

| i `client/src/` | vad |
|---|---|
| `main.ts` | startpunkten (`Klient`): menyn, språket, transporten och skärmen (`Spelskarm`, på telefon `Mobilskarm`) |
| `anslutning.ts`, `ensam.ts` | transporterna, med samma meddelanden: servern (återanslutningen, kvittona) och workern (`worker.ts`, `befalet.ts`) |
| `spel.ts`, `wire.ts`, `tabeller.ts` | hälsningen, läget och vyerna ur sändningarna, som `remote.PushGame`: avkodaren, och tabellerna för det som skickas som tillägg |
| `skarm.ts`, `orderrad.ts`, `tryck.ts` | huvudskärmen, klientens egna ord (de når aldrig spelet) och spärren mot tryck på det som flyttat sig |
| `vyer/` | vyerna (`vy.ts`: `VYER` och `PANELVYER`), ritningen skild från vyn (`kortritning.ts`, `sonarritning.ts` …), och knapparna; `docs/system/vyer.md` |
| `mobil/` | telefonens flikar, som ärver datorns skärm och vyer |
| `meny.ts`, `menytext.ts`, `menybild.ts`, `menykarta.ts`, `minbat.ts`, `sidor.ts`, `sparas.ts`, `kamrat.ts` | menyn och dess sidor, och koden till en kamrat (också ombord); `docs/system/granssnitt.md` |
| `ljud/`, `tal.ts`, `ryska.ts` | mixern, ljuden och besättningens röst; `docs/system/granssnitt.md` |
| `sprak.ts`, `ordbok.ts` | engelskan; `docs/ENGELSKA.md` |
| `kortfil.ts`, `sjokortsdata.ts` | de statiska kortfilerna |
| `tema.ts`, `stil.css`, `kortgrund.css` | färgerna som värden; vyerna skriver aldrig egna färger |
| `kontrakt.ts`, `ord.json`, `ord.en.json` | genererade ur Python (`typer.py`, `exportera.py`): ändra aldrig för hand |

Proven: `client/test/` (vitest, mot `test/fixturer/` ur `fixturer.py`), `client/e2e/` och `client/bilder/` (Playwright, nedan).

## Filerna
- `bygg.py` (sedan 8.2): förrenderar webbklientens ljud till `ljud/` (`ljud.py`; därför kör Pages den med `uv`,
  numpy och `soundfile`), gör `kort/` och `sjokort/` (nedan), packar ensamspelets `py/k114-sim.zip` (`sim_paket.py`) och bygger klienten till roten när
  `web/client/node_modules` finns. Inget `k114.zip`, ingen `index.html` för Pyodide (`tests/test_bygg.py`).
- `kortfiler.py` (7.5): områdenas fasta kort (land, djupkurvor, vrak, fyrar) till `kort/`, en fil per område med
  innehållets hash i namnet och `kort.json` som säger vilken som gäller (`sim/chartfile.py`). Klienten hämtar områdets fil
  innan den går in i världen (`client/src/kortfil.ts`); går det inte skickar servern kortet. Lokalt utan `bygg.py`:
  `uv run python web/kortfiler.py web/client/dist`.
- Sjökortets omgivning och detaljer (SK1, SK2), egna filer bredvid kortet, som servern inte vet något om. Klienten
  (`client/src/sjokortsdata.ts`) hämtar dem när kaptenen slår upp kortet, aldrig med startsidan (17–27 kB per hav packat, detaljerna 1–5);
  utan dem ritas kortet som förut.
  - `omgivning.py`: engångsskriptet som gör `omgivning/<område>.json`, kusten och de grova djupen 300 sjömil åt varje håll.
    **Källan är Natural Earth 1:10 000 000**, version 5.2.0-pre (`nvkelso/natural-earth-vector`, commit
    `ca96624a56bd078437bca8184e78163e5039ad19`): land, småöar och djupkurvor, allmän egendom (public domain, inga villkor).
    Körs om när ett områdes fasta kort får en ny kust, och bara då:
    `uv run --with shapely --with contourpy python web/omgivning.py <mapp>/geojson [område …]`.
    Det ej sjömätta (`omatt`) och de grova djupsiffrorna (`lod`) räknas ur samma utdrag. Bara de två, utan att göra om utdragen:
    `… python web/omgivning.py --tillagg <land-10m.json> [område …]`, med kusten ur npm-paketet `world-atlas` 2.0.2 (Natural Earth 4.1.0 1:10 000 000, allmän egendom).
  - `kortnamn.json`: namnen, handelslederna, vägarna till grannhaven och noterna, skrivna för hand; missvisningen är IGRF för 1962.
  - `sjokortsfiler.py`: gör `sjokort/` ur utdragen, namnen och sjökortet (djupsiffrorna, tonerna, bottens slag). Körs av
    `bygg.py`; lokalt `uv run python web/sjokortsfiler.py web/client/dist`. `tests/test_sjokortsfiler.py`.
  - `client/mat_kortet.mjs`: mäter hur länge kortet tar att rita på en dator och en telefon med fyra gånger långsammare processor, eller
    (`--bild mapp`) tar bilder av alla haven (`--skarmar dator,telefon,liggande`; `--historia N` mäter med en lång historia). Filens början säger hur.
- `worker.py`, `sim_paket.py`: ensamspelet i workern (se nedan).
- `typer.py`, `fixturer.py`, `exportera.py`: klientens kontrakt (`src/kontrakt.ts`), fixturerna (`test/fixturer/`) och `src/ord.json`
  (spelets texter och tabeller ur `sim/` och `ui/`). `--kolla` säger om filen är gammal, `tests/test_klientkontrakt.py` vaktar, och
  `tests/valj.py` gör om dem när `sim/` eller `ui/` ändrats.
- `ljud.py` (M6.1): webbklientens ljud som filer, ur samma syntes som terminalen (`ui/ambience.py`,
  `ui/audio.py`, `ui/menu_audio.py`) och Radio Moskvas inspelningar genom `radio_voice`. MP3 (högst 2,5 MB i allt, och radiohyttens sändningar för sig, högst 1 MB, hämtade en i taget; Kennedys band 0,33 MB och Suliko 0,63 MB, hämtade när de spelas)
  i mapparna `ombord/`, `larm/`, `hydrofon/`, `meny/`, `radio/`, `avdelning/` och `handelser/`, och `ljud.json` (fil, slinga
  eller inte, längd i rutor, kontrollsumma, varianterna och händelserna, L2). En slinga får 0,25 s av sig själv vikt runt i båda ändar, så att MP3-avkodarens
  fördröjning inte ger en skarv: klienten loopar exakt `rutor` rutor därinne. Klientens egna bygge (`bygg.mjs`) har
  inga ljud; `uv run python web/ljud.py` lägger dem i `web/client/dist/ljud`. Tabellerna (vilket larm till vilken
  rapport, volymerna) exporteras till `ord.json` (`exportera.py`, `ljud`). `tests/test_webbljud.py`.
- `spela_in_radio.py`: spelar in Radio Moskvas sändningar med Milena till `ui/radio/` (på en Mac; kör om
  när `BULLETINS` ändras och committa). Klienten har bara inspelningarna (`ljud.py`). Apples licens för systemrösterna
  gäller personligt, icke-kommersiellt bruk; inspelningarna ligger på en offentlig sida.
- Kennedys tal (KT1): `web/tal/kennedy.flac`, ett klipp ur talet till nationen den 22 oktober 1962, med hans egen röst; `ljud.py` lägger det
  genom kortvågsmottagaren (`radio/kennedy`). Källa: John F. Kennedy Presidential Library, JFKWHA-142-001, public domain enligt bibliotekets
  sida. Originalfilen (sha256 börjar `2070f4eaac1d`) ligger inte i repot. Aldrig en konstgjord röst. Texterna: `sim/kennedy.py` och
  `sim/en/ord_radio.py` (`KENNEDY`).
- Suliko (SU1): `web/suliko.py`, spelets egen version (dragspel, stråkar, knäppta strängar och en ordlös manskör; 75 s), gjord av
  egen syntes (`radio/suliko`): dragspel med tre tungor per ton, sex fioler med var sitt vibrato, en strängmodell, 23 räknade sångare i fyra stämmor och ett rum. Stereo i 32 kHz, utan
  brus och överstyrning, finare packad än de andra ljuden. Ingen inspelning, inga samplingar, ingen verklig röst, ingen annans arrangemang: ackorden, andrastämman,
  kompet, körsatsen och formen är spelets.
  - *Kören:* andra basar, basar, barytoner och tenorer. Var sångare är stämband (övertoner som ljusnar med styrkan) genom munnens fem resonanser
    (`VOWELS`: sluten mun, o, å, a), med egen intonation, eget vibrato efter ansatsen och en andning före frasen. Den nynnar under dragspelet och
    stråkarna i versen; i omkvädet har tenorerna melodin. Satsen är skriven ur klippets egna ackord, och testerna vaktar stämföringen, läget och
    att melodin är minst 3,5 dB över allt annat vid varje ton.
  - *Melodin är fri:* Varinka (Barbare) Tsereteli, 1874–1948, till Akaki Tseretelis (1840–1915) dikt från 1895. Skyddet, 70 år efter
    upphovsmannens död, gick ut med 2018. Åren: genderbarometer.ge; att musiken är hennes och från 1895: IMSLP och Wikipedia.
  - *Källan till tonerna:* den övre sångstämman i Muzgiz tryck, Leningrad 1937 (uppteckning av A. V. Megrelidze, på starinnye-noty.ru), jämförd
    ton för ton med en gitarrtabulatur (classtab.org, *anon_suliko*) och för de fem första takterna med en utskrift för munspel (ScoreTail). De tre har samma toner.
    Rytmen i takt 1, 3 och 7 (punkterad åttondel och sextondel) följer trycket. Inget av deras ackompanjemang är använt, och inga noter ligger i repot.
  - Lyssna: `uv run python web/suliko.py fil.wav`. När den spelas i menyn: `MENU_AFTER` där; i radiohytten: `MUSIC_FROM_S` i
    `sim/stations/radio/cabin.py`. `tests/test_suliko.py`.
- Engelskan: `client/src/ord.en.json` (av `exportera.py`, ur `sim/en/`) och `ordbok.js`, ett eget skript. Båda hämtas bara av den som
  spelar på engelska (`?sprak=en`), och räknas inte i klientens storlek. `docs/ENGELSKA.md`.
- `client/mat_ljud.mjs`: räknar hur ofta ljuden hörs i inspelade spel (`kalibrering/README.md`).
- Fartygen i utsikten: `client/siluetter.json`, konturer ur egna modeller i Blender (`siluetter/`, README där).
- Typsnittet: `client/fonts/k114-mono*.woff2` (normal, fet, kursiv, fet kursiv; ~90 kB var), DejaVu Sans Mono 2.37
  beskuret till det spelet skriver, med brailletecknen ritade i cellen (DejaVu Sans Mono har ingen braille: webbläsaren
  tog dem ur ett annat typsnitt, och periskopet, kompassen och vattenfallet blev glesa). Görs av `typsnitt.py` ur
  DejaVus ttf-filer (`uv run --with fonttools --with brotli python web/typsnitt.py <mapp>`); filerna och licensen
  (`client/fonts/LICENSE-DejaVu`) committas och kopieras av `client/bygg.mjs`. Låg i `web/fonts/` till 8.3.
- Ikonerna: flikikonen `k114-32.png` och `apple-touch-icon` `k114-180.png`, länkade med storlek i klientens
  `index.html`. Filerna görs av `ikon/bygg.py` (`WEB_SIZES`) och kopieras av `client/bygg.mjs`. Safari sparar ikoner
  länge: syns ingen efter en ändring, töm `~/Library/Safari/Favicon Cache`.

## Publicering
`.github/workflows/pages.yml` bygger och publicerar när testerna (`tester.yml`) gått igenom för en push till main,
och bygger då den commit som testades (sedan 2026-12-17; en push som bryter något når aldrig webben, och bara
dokumentation kör inga tester och publicerar inget). För hand, utan att vänta på testerna: Actions › pages › Run
workflow, eller

    gh workflow run pages.yml --ref main

Fem jobb: `build` packar och laddar upp sidan, `sparprov` ser att den nya versionen läser den utlagdas sparfiler (`sparprov.yml`),
`server` lägger ut servern (`docs/SERVER.md` § 5), `deploy` publicerar sidan efter `build` och `server`, och `prov` provar sidan och
servern efteråt (`kalibrering/utlaggningsprov.py`). Faller `sparprov` läggs varken servern eller sidan ut. `build` och `deploy` är skilda sedan 2026-11-25: i ett
jobb hittade publiceringen ibland inte paketet som just laddats upp ("Found 0 artifact(s)").

Pages är
påslaget (Source: GitHub Actions, 2026-11-21) och repot offentligt. Besökarna hämtar Pyodide och numpy från jsDelivr
(ensamspelet); sidan har ingen spårning.

### Klienten på startsidan (M8.2)
`pages.yml` bygger webbklienten (`web/client/`, `node bygg.mjs ../../_site`) till roten: sidan med titeln "K-114",
`app.js`, `worker.js`, stilen, typsnitten och ikonerna (`k114-32.png`, `k114-180.png`), och det som hämtas först när det
behövs: `sparas.js`, `ordbok.js`, `ord.en.json` och `siluetter.json`. `flerspel/`, där klienten låg
före bytet, är en liten sida (`web/client/flerspel.html`) som skickar vidare till `../` med frågan och `#`
(`location.replace`; Pages har inga omdirigeringar på servern), så att gamla länkar och bokmärken och
Textual-menyns Flerspel (`ui/menu.py` `MULTIPLAYER_URL`, nu startsidan) fortsätter att fungera. Det sparade i
`localStorage` gäller hela `thohig.github.io` och följer med. `e2e/flytt.spec.ts` provar flytten i alla tre webbläsarna. Serverns
värd kommer från repo-variabeln `K114_SERVER` (Settings › Secrets and variables › Actions › Variables) och byggs in
med esbuild. Den står aldrig i repot. Utan variabeln säger sidan att ingen server är inställd. `?server=wss://…` i
adressen går före, och på localhost ansluter sidan till `ws://localhost:8802/k114`
(`uv run python -m server --alla-origin`). `web/bygg.py` tar med klienten lokalt när `web/client/node_modules` finns.
Sidan sparar bara i `localStorage` (`forvaring.ts`): spelarens nyckel i världen (`k114.spelare`) och platsen i rummet (`k114.plats`);
det menyn minns om världen (`k114.hamn`, `k114.epoker`, `k114.erbjudet`, `k114.omplacerad`, `k114.stangt`, `k114.slutlast`); och
valen (`k114.installningar`, `k114.farger`, `k114.sjokort`, `k114.teckenforklaring`, `k114.sprak`, `k114.inledning`).

**Telefoner** (MV1–MV3, 2026-12-23; planens beslut 8): `telefon.ts` avgör när sidan läses in om det är en telefon (pekskärm och en
kort sida under 500 px, eller pekskärm utan mus, så att också en platta får den), och `main.ts` gör då `mobil/skarm.ts` (`Mobilskarm`) i stället för `Spelskarm`, med samma
förbindelse, sändningar och order. Datorns vy är orörd, också i ett litet fönster, och alla datorns vyer finns på telefonen. Se `docs/system/vyer.md`, Mobilvyn.

**Avbrott** (`anslutning.ts`): har klienten en gång varit inne försöker den så länge det behövs, efter 1, 2, 4, 8, 15 och 30 s.
Tänds skärmen eller kommer nätet tillbaka (`Klient.vakna`) försöker den genast, högst var 8:e sekund (servern tar emot 10
anslutningar i minuten och adress), och en förbindelse som ser öppen ut men inte svarar inom 3 s byts. Servern
märker en förbindelse som dött tyst först efter upp till ~40 s och nekar platsen så länge; klienten fortsätter försöka. Har ingen
sändning hörts på 5 s medan rummet går skickas ingen order. Medan havet väntar på en annan kapten (`borta`) kommer bara serverns
livstecken var 10:e sekund (`LIV_S`), och då är gränsen 15 s; vakten byter förbindelsen efter 20 s tystnad. Också under en överfart. Är båten ny eller epoken en annan
när klienten är tillbaka (`spel.ts` `nyBatEfterAvbrott`) gör `main.ts` en ny skärm: beskedet, den nya ordern och en ny logg.

**Serverns nej** (`besked.ts`): gäller det till en tid har svaret `kod`, `till` och `mall`, och klienten skriver tidpunkten i webbläsarens
egen tid (`tidpunkt`). Koden (`SLUTKODER`) eller textens början (`SLUTGILTIGA`, för en äldre server) säger att den inte ska försöka igen.

**Order som inte kom fram i tid** (`server/forbindelse.py`, `docs/SERVER.md` § 3): ordern bär numret på den senaste sändningen
klienten fått (`sedd`) och ett löpnummer (`lop`). Servern kvitterar löpnumren (`kvitto`); de okvitterade när förbindelsen dör står i
loggen som osäkra. En order som legat i nätets buffert kastar servern (`kastade`), och loggen säger det en gång, också på nästa
förbindelse (`ersatter`); klienten kvitterar beskedet (`sedd`), så att det inte kommer igen när sidan laddas om. Ingen order går
förrän hälsningen kommit på den nya förbindelsen. Klienten skickar aldrig om en order. Utan `nr` i sändningarna (en äldre server) gissar den som förut:
`SVAR_S`, och 120 s tystnad medan en kapten är borta.

### Ensamspelet i klienten (M6.4)

Ett uppdrag går utan servern, i en Web Worker (`web/client/src/worker.ts`, byggd till `worker.js`): Pyodide (`ensam.ts`,
`PYODIDE`) och numpy från jsDelivr, och `py/k114-sim.zip` bredvid sidan, med `sim/` och `worker.py`
(`sim_paket.py`; `bygg.py` lägger den i `py/`). Inget Textual, ingen `rich` och inget `ui/`
(`tests/test_webbworker.py`). `worker.py` (`Ensam`) kör ett rum med en båt (`sim.net.Room.scenario`) med samma plats och
samma sändningar som servern, och rummets klocka (`sim.net.Clock`, som servern kör i asyncio) på `setTimeout`.
Klienten (`ensam.ts`, `LokalAnslutning`) tar emot samma meddelanden som över websocketen, så skärmen är densamma.
Uppdragen står i menyn bara med `?utveckling=1` (7.6) och startar där (6.5): ordern skrivs ut medan vakten går, och klockan börjar när kaptenen tar befälet.
`?scenario=kuba` (och `?seed=N`) i klientens adress startar ett uppdrag direkt. Lokalt, efter `node bygg.mjs`:

    uv run python web/sim_paket.py web/client/dist

### Bildjämförelsen (V4, verktyg för felsökning)

Skärmbilder av menyn och varje vy, jämförda med referensbilderna i `web/client/bilder/referens/<plattform>/`
(`bilder/bilder.spec.ts`, `playwright.bilder.config.ts`, bara Chromium, 1600×1000; mobilvyn i `mobil.spec.ts` och världskartan i
`varldskarta.spec.ts`): menyn, inledningen, och översikten, instrumenten,
sjökortet (i spelets färger och i de andra, `sjökort ljust/mörkt`), sonar, ubåten, utsikten, torpedrummet,
loggboken och hytten med skrivbordet i `kuba-kort` (på djupet, jagaren) och `konvoj-kort` (periskopet ger ett svep), och översikten och bryggan i
`ovning-kort` i ytläge; i mörka och ljusa färger, utom `kuba-kort`, som går på natten i rött ljus (`body.rott`), samma
i båda färgsättningarna: det prövas bara i mörka (`test/bilder.test.ts` ser att ingen ljus referens är lik den mörka), ~20 s.
Bildjämförelsen körs av `tests/valj.py` när klientens utseende, bygget, nätet eller `sim/` ändrats (rapporterna,
plottet och sjökortet syns i bilderna). Uppdragen går i workern med frö 5 och **stilla**
(`?stilla` i adressen): spelets klocka står efter befälet och går bara när provet stegar (`window.k114Stega(n)`,
`Ensam.step` i `web/worker.py`), och sidans klocka är Playwrights (`page.clock`), så att det som blinkar och visarnas
tröghet ritas likadant varje gång. Toleransen (600 bildpunkter per bild) släpper igenom en siffra som skiljer men
inte en vy som flyttat eller bytt färg. Servern behövs inte (den pekar på en död port, som i `start.spec.ts`).

    cd web/client
    npm run bilder                         # jämför; alla bilder jämförs också efter en som flyttat
    npx playwright show-report bilder-rapport   # rapporten: före, efter och skillnaden per bild som flyttat
    npm run bilder:uppdatera               # efter en medveten ändring: skriver om de bilder som flyttat

Typsnitten ritas olika på macOS och Linux, så referenserna står per plattform; i repot finns de för båda (`darwin`, `linux`).
`tests/valj.py` kör jämförelsen när det som syns ändrats (`LOOKS`) och det finns referenser för plattformen. I Actions bara när den begärs:
`uv run python tests/ci.py bilder=1` kör jobbet `bilder` i `tester.yml` mot referenserna för Linux; de som saknas
skrivs, och rapporten och bilderna hämtas till `web/client/bilder-ci/`. Efter en medveten ändring läggs de
nya i `bilder/referens/linux/`.

### Kontrollpunkt C (8.1, `docs/BYTET.md` § 4)
Det som ska vara sant innan klienten tar startsidan (M8, bytet), mätt med Playwright i `web/client/e2e/` och i
`tester.yml` (jobbet `e2e`: Chromium i två delar, Firefox och WebKit; `npm run e2e -- --project=webkit`).
Mobilvyn provas i fyra projekt till med pekskärm i telefonstorlek (`telefon-chromium`, `telefon-webkit` och `-liggande` av båda;
`e2e/mobil.spec.ts`), i samma jobb som sin webbläsare. Avbrottet mitt i en jakt går mot en egen server (`e2e/jaktserver.py`) genom en
ledning som provet kan bryta, laga och frysa (`e2e/ledning.ts`). Världskartan (V3) prövas mot en inspelad värld (`e2e/fejkvarld.ts`), i e2e och i bilderna. En emulerad telefon är ingen riktig telefon: tangentbordet,
urtaget och en app i bakgrunden provas för hand (`docs/TODO.md`).
I alla tre går det som bara behöver klienten och workern (`ALLA_TRE` i `playwright.config.ts`: `uppdrag`, `start`, `ensam`, `flytt`,
`avbrott`, `engelska`); resten, med servern och rummen, bara i Chromium.

- **Uppdragen i workern** (punkt 1, `uppdrag.spec.ts`, märkta `@uppdrag`): sedan 7.6 ett urval (kuba-kort, arktis-kort,
  clyde-in, provtur; förut alla menyns uppdrag). `?scenario=…&seed=5`, ordern på fjärrskrivaren, vakten klar,
  befälet, sedan 5 spelminuter i tid 10 med `kurs`, `fart`, `ja` och `läget`, utan fel på sidan eller i konsolen
  (`e2e/hjalp.ts`). `ovning-kort` går till slutet (40 spelminuter), med slutrapporten och Enter till menyn. Proven går
  tre åt gången i Actions, i Firefox och WebKit bara vid push till main, på natten och i slutprovet (`alla=1`); lokalt hoppar `tests/valj.py` över dem (`--grep-invert @uppdrag`, ~20 min i en webbläsare när alla provades).
- **Utan servern** (punkt 6, `start.spec.ts`): servern pekar på en port där ingen lyssnar (`DOD_SERVER`; inte en av
  webbläsarnas spärrade portar). Menyn syns direkt, säger "Servern svarar inte just nu" och försöker igen, och havens rad
  säger "Kommer inte fram"/"Det gick inte" och går tillbaka till menyn. Sedan 7.6 erbjuder menyn inget ensamspel då. Alla proven
  per uppdrag går också mot den döda servern.

**Det spelaren hade i den gamla webben** (punkt 3). Allt i listan provas i `start.spec.ts` ("det spelaren hade i den
gamla webben") om inget annat står.

| i den gamla webben | i klienten | provat |
|---|---|---|
| `?scenario=` och `?seed=` | `main.ts` (`klient.ensam`, `seed`) | `uppdrag.spec.ts`: `?scenario=` fyra uppdrag; `?seed=` i `ovning-kort` (Inställningarna efteråt: "Senaste uppdraget hade frö 5", fröets inställning slumpad) |
| ljudet: `ljud`, `ljud av/på`, `ctrl+t`/`ctrl+l` | `Klient` (tangenten), `Spelskarm.vaxlaLjud` | `ljud av`, `ctrl+l` |
| talet: `tal lugnt\|viktigt\|allt\|larm\|av` | `orderrad.ts` (`talniva`), `tal.ts` | `tal allt` |
| talet: `tal ryska\|svenska` | borttaget 2026-12-23: besättningen talar svenska, orden ger det beskedet (`orderrad.ts`, `sprak`) | båda |
| loggboken: PageUp ned och bakåt, PageDown framåt och upp förbi slutet, `logg` | `vyer/loggbok.ts` | alla |
| `telegram`: bara remsorna | `vyer/loggbok.ts` | `telegram`, `logg` |
| `hjälp`: orderna och ordlistan | `system.help` ur spelet (samma som i Textual) | `hjälp` |
| ordlistan och orderna i menyn | menyns "Order och ordlista" (6.6, `sidor.ts`) | `ensam.spec.ts` |
| inställningarna (ljud, tal, nivå, frö) | menyns Inställningar (6.6) | `ensam.spec.ts` |
| frågan innan sidan stängs under ett uppdrag | `beforeunload` i `main.ts` (`Klient.iUppdrag`) | sidan stängs med `runBeforeUnload` |
| varningen på telefon (`mobileWarning`) | en egen mobilvy i stället (MV1): `telefon.ts`, `mobil/` | `e2e/mobil.spec.ts`, `test/telefon.test.ts`, `test/mobil.test.ts` |
| Radio Moskva och menyns ljud | `ljud/menyljud.ts` (6.3) | `test/ljud.test.ts` (vitest) |

Avsiktligt borta: talets telefon- och skotteffekt (fanns inte heller i den gamla webben; `say` i Textual har dem),
sanningsloggen (bara i verkstaden), textstorleken med `ctrl`/`cmd` `+ - 0` (klienten är HTML och följer webbläsarens
zoom), renderaren (`?renderare=`, bara för xterm.js), "Spela ändå" på telefon (mobilvyn i stället),
och `ctrl+q`/menyns Avsluta (en flik stängs med webbläsaren).

**Storleken och starttiden** (punkt 8, provet "storleken och starttiden" i `start.spec.ts`, som skriver siffrorna).
Mätt 2026-12-20 lokalt (Mac, M-serien; klienten från `python3 -m http.server` utan komprimering, Pyodide från jsDelivr,
ny webbläsarprofil utan cache). Siffrorna på Pages står under tabellen (8.6).

| | Chromium | WebKit |
|---|---|---|
| klienten utan workern (sidan, `app.js`, `stil.css`, de fyra typsnitten), på disk | 0,65 MB | 0,65 MB |
| hämtat från sidan till första uppdragets order (de typsnitt som används, `worker.js`) | 0,59 MB | 0,59 MB |
| menyn syns | 0,3 s | 0,1 s |
| första uppdragets order på fjärrskrivaren (Pyodide och numpy 8,1 MB, `k114-sim.zip` 0,6 MB) | 4,2 s | 2,5 s |
| befälet, uppdrag utan uppvärmning / de korta (`uppdrag.spec.ts`) | 4–5 s / 4–17 s | 4–6 s / 4–23 s |

Målet < 1 MB för klienten utan workern håller provet (`expect`). Firefox gick inte att starta lokalt (Playwrights
Firefox på den här Macen: "Could not find profile folder"); den mäts i Actions.

**Ensamspelet på en telefon** (MV3, provet "ensamspelets starttid och minne" i `mobil.spec.ts`, som skriver siffrorna). Mätt
2026-12-23 i Actions, två körningar, stående och liggande, i emulerad telefon: datorns processor, nät och minne. Tiderna är ett golv, inte
vad en riktig telefon tar; det provas för hand (`docs/TODO.md`).

| | Chromium | WebKit |
|---|---|---|
| ordern på fjärrskrivaren | 2,9–5,6 s | 3,6–6,6 s |
| befälet: `kuba` / `konvoj-kort` / `krig-kort` | 5–15 / 18–20 / 20–23 s | 14–17 / 19–22 / 10–25 s |
| Pythons minne (WebAssembly), vid befälet och efter 6 min speltid | 44 MB | 44 MB |
| hinner den med 10×, kaptenens högsta takt? | ja | ja |

Klienten utan workern är nu 0,99 MB på disk (världskartan och mobilvyerna): nästan hela målet är förbrukat.

**På Pages** (8.6, `node mat_pages.mjs [adress] [--webblasare chromium,webkit] [--varv 3]` i `web/client/`). Mätt
2026-12-20 mot startsidan (utlagd från `a4b6ac4`), från Sverige över fast bredband, tre kalla varv (ny profil) och ett
varmt (omladdat i samma profil) per webbläsare; byten räknade som de går över nätet (Pages och jsDelivr komprimerar).
Skriptet ger klienten en server som ligger nere (`?server=`, som e2e), så att det aldrig rör spelservern.

| | Chromium | WebKit |
|---|---|---|
| klienten till menyn (sidan, `app.js`, `stil.css`, typsnitten), över nätet | 0,36 MB | 0,36 MB |
| menyns ljud (`ljud/meny/`, Radio Moskva), hämtas efter att menyn syns | 0,75 MB | 0,75 MB |
| menyn syns, kall (median av tre) | 0,1 s | 0,2 s |
| till första uppdragets order: Pyodide och numpy / `k114-sim.zip` | 8,1 / 0,6 MB | 8,1 / 0,6 MB |
| första uppdragets order på fjärrskrivaren, kall (median) / varm | 4,5 s / 3,9 s | 4,5 s / 3,9 s |

Varm laddning i Chromium hämtar ingenting (allt ur cachen); WebKit hämtade Pyodide igen i den huvudlösa profilen.
Den gamla webben hämtade ~15 MB innan något syntes. Siffrorna gäller en snabb förbindelse: med 20 Mbit/s tar de 9 MB
till första uppdraget ~4 s till. Firefox går inte att starta lokalt (se ovan) och är inte mätt mot Pages.
