# Utredning: grafiken när webben är spelet (2026-12-17)

**Avgjord och historisk:** det blev väg D, en egen klient i `web/client/` (`docs/historik/GRAFIK_VAG_D.md`, `web/README.md`), och steg 0 byggdes. Väg B
byggdes aldrig; det väg C ville ha i HTML ingår i klienten. Terminalen i webbläsaren (xterm.js, `web/start.py`, `PyodideDriver`, `tests/test_webb.py`) som beskrivs här togs bort i M8.3.

En utredning, inte ett bygge. Inget i `sim/`, `ui/` eller `web/` är ändrat. Bakgrunden är beslutet samma dag
(`docs/SERVER.md` § 0): webben på GitHub Pages med servern hos Hetzner är spelet, och terminalen är verkstaden.
Frågan är vad det beslutet öppnar för grafiken, och vad det kostar.

Kort svar: det som sätter gränsen i dag är inte xterm.js eller typsnittet. Det är att varje bild går
Python → Rich → Textual → escapesekvenser → xterm.js, med en färg per cell, och att vyerna skriver om hela skärmen
~35 gånger i sekunden fast de ritar om 2–4 gånger. Rekommendationen är **väg B** (rita sjökortet, sonaren och
utsikten i en canvas över terminalen, ur samma dataklasser som servern redan skickar). Före den kommer ett litet
**steg 0** (omritningen). Väg D, en egen webbklient, prövas först när den gemensamma världen (`docs/historik/VARLDEN.md`)
är beslutad. Väg B:s ritare går att flytta in i D, så B är ingen omväg dit.

---

## 1. Så fungerar grafiken i dag

```
sim/ (Game, kunskapen) ──GameView──▶ ui/*_render.py ──▶ Canvas/DotLayer (tecken + stil per cell, braille 2×4)
   │                                   (rich.Text)
   │                                        ▼
   │                               Textual: Static.update → kompositorn → segment → escapesekvenser
   │                                        ▼
   └─ i webben: PyodideDriver.write ──▶ bridge.write ──▶ xterm.js (parser → WebGL-atlas, K114 Mono med egen braille)
```

- **Allt körs på sidans huvudtråd**: Pyodide (simuleringen, `ui/`, Textual, ljudmixern) och xterm.js (tolkningen
  och ritningen). Inga trådar och ingen Web Worker (`web/README.md`, Skillnader).
- **Rutnätet**: textstorleken räknas så att vyerna får minst ~150×45 tecken (`fontSizeFor`). Med braille blir det
  300×180 prickar i en helskärmsvy. Varje cell har **en** förgrundsfärg (`DotLayer`: pricken med högst prioritet
  vinner). Två spår som korsar varandra i samma cell får alltså samma färg, och ytor går inte att fylla.
  Fyllda egna tecken prövades och lades bort 2026-12-17: xterm klipper vid cellkanten, och det blev springor.
- **Texten sitter i cellerna.** En etikett kan inte stå mellan två celler, en linje kan inte vara tunnare än en
  prick, och det finns varken genomskinlighet, toning eller kantutjämning.
- **Vyerna ritas om** var 0,25 s (sjökortet, ubåten) eller 0,5 s (sonaren, utsikten, `REDRAW_S`). Spelets klocka
  pumpas var 0,05 s (`ui/app.py`, `FRAME_S`).

### Mätt 2026-12-17

**I webbläsaren:** den publicerade sidan i appens inbyggda Chrome, `konvoj-kort` frö 3, 125×47 tecken,
WebGL-renderaren. Rutan var dold, så bildrutetakten mättes inte; textmängden och Pythons tider gäller ändå.

| vy | tecken/s till xterm | skrivningar/s | en skrivning | `draw()` i Pyodide | hel skärm |
|---|---:|---:|---:|---:|---:|
| översikten | ~140 000 | ~40 | median 2 800 | – | – |
| centralen | ~680 000 | ~50 | – | 5 ms | 13 000 tecken |
| sjökortet | ~890 000 | ~40 | 22 300 | 10 ms | 22 000 tecken |
| sonaren | ~1 700 000 | ~40 | – | 20 ms | 43 000 tecken |
| ubåten | ~1 860 000 | ~39 | – | 19 ms | 46 000 tecken |
| utsikten | ~2 900 000 | ~35 | 84 700 | 34 ms | 82 000 tecken |

**Fyndet:** i vyerna är varje skrivning en hel skärm (utsikten: alla skrivningar under 4 s var 84 700 tecken).
Vyerna ritar om 2–4 gånger i sekunden men skickar hela skärmen ~35–40 gånger. Orsaken ser ut att vara
`_pump`, som var 0,05 s uppdaterar huvudraden (`StatusBar.show`) på huvudskärmen under vyn. Det fick Textual att
skriva om hela den översta skärmen.

**Provat i CPython** med samma drivrutin (`scratchpad`, inte committat): när huvudraden bara uppdaterades när
huvudskärmen syntes sjönk utsikten från 2 460 kB/s och 41 skrivningar/s till 440 kB/s och 8,6 skrivningar/s.
Resten är troligen djupmätaren och översikten (`GAUGE_EVERY_S`, `OVERVIEW_EVERY_S`) på samma sätt.
Det är ett fel och inte ett vägval. Det står först i ordningen (steg 0).

**Var tiden går (CPython, utsikten, 5 s, cProfile):** av den tid processen arbetade gick ~60 % till Textual och
Rich, ~11 % till `ui/` (rastreringen, `DotLayer`), ~4 % till `sim/` och resten till inbyggda funktioner.
Pyodide är 1–2 gånger långsammare (`web/README.md`, Fart). En telefon är troligen 3–5 gånger långsammare till.
Det är en gissning, inte mätt.

**Vyernas data över nätet** (`wire.dumps`, konvoj-kort efter 30 min): sonaren 258 kB, sjökortet 141 kB (skickas
packat, delarna en gång, `ChartItems`), profilen 64 kB, bilderna 3 kB och status 1 kB. I övningen är sjökortet
768 kB, nästan allt fasta lodningar. Sonarvyn skickas hel varje gång den ändrats, högst 4 gånger i sekunden. Det
gäller oavsett väg, och `docs/SERVER.md` § 6 ska mäta det.

### Vad som sätter gränserna

1. **Celler och en färg per cell.** Det sätter taket för hur bilderna kan se ut: inga ytor, ingen toning, inga
   fria etiketter och 300×180 prickar. Varken typsnittet eller renderaren kan flytta det taket.
2. **Vägen genom Textual.** Varje bild blir en `rich.Text`, sedan segment och sedan escapesekvenser, som xterm.js
   tolkar tillbaka till celler. Bilddata som redan finns som linjer och punkter (`ChartView`, `SonarView`,
   `PeriscopePicture`) rastreras i Python och tolkas om i JavaScript, på samma tråd.
3. **En tråd.** När Python arbetar står ritningen still, och tvärtom. På dator märks det knappt. På telefon gör det
   troligen det (inte mätt).
4. **Telefonen.** Under 100×30 tecken varnar sidan, och vyerna är gjorda för 150×45. Telefonens tangentbord saknar
   Tab och Esc. En terminal i en mobil webbläsare ger också ett dåligt tangentbord: ingen autokorrigering att stänga
   av per fält och ingen knapprad.

Det som **inte** är en gräns: själva xterm.js-ritningen med WebGL (atlas, snabb) och typsnittet (beskuret,
~90 kB). De är redan gjorda och fungerar.

---

## 2. Vägarna

Alla vägarna läser samma snitt, `GameView` (`sim/protocol.py`). Ingen av dem rör `sim/`. Ingen av dem behöver en
ny vy: det som ändras är hur de vyer som finns ritas.

### Väg A: kvar i cellerna, rensat (måttligast)

Behåll allt och ta bort spillet: steg 0 ovan, och sedan möjligen Pyodide i en Web Worker så att xterm.js ritar på en
egen tråd.

- **Spelaren ser** samma bilder, jämnare. Mindre fläkt i bärbara datorer, och troligen spelbart på surfplatta.
- **Byggs om:** i `ui/app.py` uppdateras det som ligger under en vy inte längre (en ändring). Workern kräver
  följande i `web/`:
  - drivrutinen skickar med `postMessage` i stället för `bridge.write`;
  - ljudkön (`WebOut`) går genom en `MessagePort` till workleten;
  - talet går tillbaka till huvudtråden, eftersom `speechSynthesis` inte finns i en worker;
  - `beforeunload` frågar workern.
- **Testerna:** oförändrade. Ett test kan räkna skrivningarna med `FakeTerm` (`tests/test_webb.py`).
- **Telefon:** bättre men samma celler och samma tangentbord.
- **Risk och storlek:** steg 0 är ett steg med låg risk. Workern är 2–3 steg med medelrisk; ljudet i Safari
  har varit känsligt.
- **Takhöjd:** ingen. Bilderna ser likadana ut.

### Väg B: glasrutor, rita vissa vyer i canvas över terminalen

Vyn behåller sin plats i Textual men lämnar en rektangel tom. Ett JavaScript-lager ritar bilden där i canvas 2D
(eller WebGL), ur samma dataklasser som servern skickar. Kroken byggs som ljudet:
- `ui.ambience.OUTPUT` → `WebOut`;
- här `ui.glass.OUTPUT` (namnet är ett förslag), som är `None` i terminalen och sätts av `web/start.py`.
Widgeten ger kroken sin region i celler och datan: `ChartView`, `SonarView`, `PeriscopePicture` och vyns eget
läge (skala, mitt, förstoring). Datan går som `wire.encode`, samma JSON som servern redan skickar. JavaScript räknar
cellerna till pixlar med xterm.js mått.

- **Spelaren ser:**
  - **Sjökortet:** riktiga linjer och cirklar med kantutjämning. Djupkurvor som kurvor, etiketter fritt placerade,
    flera färger där spår korsar, tunn blyerts. Zoom och panorering mjuka utan ny bild från Python. Plottlagets
    blyertsmärken går att rita som blyerts.
  - **Sonaren:** vattenfallet som bild, med bäring–tid i full upplösning, plottets lösning ovanpå och ljusstyrka
    efter styrka. Ett *riktigt* bredbandsvattenfall med brus kräver data som `SonarView` inte har i dag
    (nivå per bäring och tid ur sonarstationen, alltså kunskap). Det är en ny del i `sim/`, och den ska beslutas
    för sig.
  - **Utsikten:** himmel och hav med toning efter ljusfasen och sjögången. Siluetterna som ytor i stället för
    prickar, lanternor som ljuspunkter, dis efter sikten och is och land som ytor.
  - Allt annat, som översikten, centralen, loggboken, orderraden och menyn, är text som förut.
- **Byggs om i `ui/`:** en liten modul för kroken, och i varje vy som får en glasruta en widget som ger region och
  data. Rastreringen i braille (`*_render.py`) blir kvar som terminalens och testernas bild.
- **Byggs om i `web/`:** ett lager över `#term` och en ritare per vy i JavaScript (~200–500 rader var). Lagret
  måste döljas eller klippas när något ligger ovanpå: loggboken är ett lager över vyn (`ui/logdrawer.py`), och
  menyer och frågor öppnas över vyerna. Textual vet vad som syns (widgetens synliga region), så kroken skickar
  den regionen och inte widgetens hela.
- **Testerna:** `run_test` och `tests/test_protocol.py` gäller som förut, eftersom terminalen ritar braille som
  i dag. Det nya som behöver tester:
  - att kroken får region och data (pytest, en låtsaskrok);
  - ritarna i JavaScript, som pytest inte ser. Antingen ett litet prov i en huvudlös webbläsare (Playwright, i CI)
    som ritar en sparad vy och jämför några pixlar, eller ingen automatisk kontroll alls.
  Det är det verkliga priset: **två ritare per vy**, en i braille som spelaren aldrig ser och en som spelaren ser
  men som pytest inte ser.
- **Telefon:** canvas kostar lite att rita. Python slipper rastrera och tolka den största delen av skärmen
  (utsikten: 82 000 tecken per helskärm). Cellerna i den rektangeln är tomma. Tangentbordet är som förut.
- **Risk och storlek:** medel.
  - Kroken och den första vyn tar 3–4 steg.
  - Varje vy till tar 2–3 steg.
  - Sjökortet, sonaren och utsikten tar sammanlagt 8–12 steg.
  Risken ligger i lagren och storleksändringarna (cellmått, typsnittsstorlek, `ctrl +/-`), inte i ritandet.

### Väg C: en HTML-yta runt terminalen

Det som är text och inmatning blir sidans egna element: orderraden som ett riktigt `<input>`, en knapprad
(Tab, Esc, ja, nej, PageUp) för pekskärm och möjligen rapportremsan med `aria-live`. Vyerna stannar i terminalen.

- **Spelaren ser** en orderrad med telefonens eget tangentbord, utan autokorrigering och med Enter som skickar,
  knappar för det som saknas och rapporter som en skärmläsare kan läsa. På dator ser det nästan ut som i dag.
- **Byggs om:**
  - orderraden i `ui/viewbase.py` och på huvudskärmen har historik, förslag i platshållaren och "Menade ni …".
    Den gömmer sig i webben, och en ny ingång (`start.order(text)`) tar hela raden;
  - platshållaren med förslaget måste nå sidan (`status().suggestion` finns redan i `GameView`);
  - i `web/` tillkommer element och CSS, och terminalens storlek minskar med raden.
- **Testerna:** `run_test` fortsätter att prova Textuals orderrad. Den nya ingången provas med pytest. Elementen
  provas inte.
- **Telefon:** det här är vägen som gör telefonen *spelbar*. B gör den vackrare.
- **Risk och storlek:** låg till medel, 4–6 steg. Det känsliga är fokus: orderraden ska alltid ha fokus
  (Fallgropar i `CLAUDE.md`), och nu finns två ställen att skriva på.

### Väg D: egen webbklient, Textual lämnas för spelaren (radikalast)

Hela gränssnittet ritas i webbläsaren (TypeScript, canvas/WebGL och DOM för texten). `sim/` finns kvar:
- **ensam:** i Pyodide i en Web Worker, och klienten läser `GameView` som JSON (`wire`) genom `postMessage`;
- **flerspel och den gemensamma världen:** på servern, och klienten pratar websocket direkt utan Pyodide.
Ljudmixern (`ui/ambience.py`, `ui/audio.py`) kan ligga kvar i Python i workern och fylla AudioWorkleten som i dag.

- **Spelaren ser** ett gränssnitt som är byggt för skärmen och inte för ett rutnät:
  - layout som följer fönstret och telefonen (stående och liggande);
  - knappar och val i stället för tangenter som måste läras in;
  - vyer i full upplösning och övergångar mellan dem;
  - i flerspel startar sidan på någon sekund, eftersom de ~15 MB för Pyodide, numpy och Textual inte behövs alls.
- **Byggs om:**
  - allt det spelaren ser i `ui/`: ~12 000 rader Python, varav ~5 000 rastrering och vyer. Menyn, handboken,
    fjärrskrivaren, loggboken, hytten, centralens instrument, översikten och alla vyer görs om i JavaScript;
  - texten följer redan med: rapporterna skapas i `sim/` (`phrases.render`), och vyernas data är dataklasser.
  Textual blir kvar som verkstad och för botarna, men glider isär från det spelarna ser. Då är `uv run main.py`
  inte längre "det snabbaste sättet att prova en ändring" (`docs/SERVER.md` § 0), eftersom ändringen inte syns där.
- **Testerna:** `tests/test_protocol.py` och `wire` blir viktigare, eftersom snittet är hela kontraktet.
  `run_test` provar inte längre spelarens gränssnitt. Det behövs en egen testsvit i JavaScript (enhetstester och
  huvudlös webbläsare) och en avkodare för `wire` i JavaScript (formen är gjord för det: `__c`, `__t`, `__e`).
- **Telefon:** bäst av alla. En egen tråd för simuleringen eller ingen simulering alls, en layout gjord för telefon,
  och 60 bilder/s utan att Python berörs.
- **Risk och storlek:** hög, 25–40 steg. Under övergången finns två gränssnitt. Designprinciperna (förslag,
  `ja`/`nej`, en orderrad, en översikt som samlar) ska byggas om och inte bara ritas om. Fel i den nya klienten
  syns inte i pytest.

### Väg E: three.js för periskopet och bryggan

Det här är en gren av B och ingen egen väg: utsiktens glasruta ritas i 3D i stället för i 2D. `PeriscopePicture`
har det som behövs: föremålen med typ, avstånd, vinkel på bogen och hur mycket som syns, ljusfasen, solen, månen,
sjögången, sikten, isen och landet.

- **Spelaren ser** en horisont som gungar med sjön, vågor, fartyg som lågpolygonsmodeller efter typ, dimma, lanternor
  i mörker och okularets rund med sikte.
- **Byggs om:** det B kräver, plus three.js (~600 kB) och modeller per fartygstyp. **Modellerna är kostnaden.**
- **Ett förbehåll som gäller principerna:** bilden är utkikens bild och inte världen. Vinkeln på bogen och avståndet
  är bedömningar med kvalitet (princip 2). En skarp 3D-bild ser exakt ut och kan visa mer än utkiken vet. Ritaren
  behöver alltså visa osäkerheten (dis, oskärpa, siluett i stället för detalj vid dålig bedömning). Annars bryter
  bilden mot principen att sanning och kunskap hålls isär, fast datan inte gör det.
- **Testerna:** som B.
- **Telefon:** three.js går bra på telefonernas grafikkretsar. Minnet och laddningen är priset.
- **Risk och storlek:** 3–5 steg efter B:s krok, mer om modellerna ska vara bra.
- WebGL och three.js för periskopet utreddes 2026-11-25. Svaret var "inte nu", två gånger. Det står här bara som
  en fråga om premissen ändrats (avsnitt 5).

### Jämförelse

| | A rensat | B glasrutor | C HTML runt | D egen klient | E three.js |
|---|---|---|---|---|---|
| bildernas tak | som i dag | högt (2D) | som i dag | högst | högst (3D) |
| telefon | lite bättre | bättre att se | spelbar | bäst | som B |
| `ui/` | en ändring | krok + widgetar | orderraden | ersätts för spelaren | som B |
| `web/` | worker (valfri) | lager + ritare | element | allt | lager + 3D |
| pytest ser spelarens bild | ja | nej i rutorna | nej i raden | nej | nej |
| steg | 1 (+2–3) | 8–12 | 4–6 | 25–40 | 3–5 efter B |
| risk | låg | medel | låg–medel | hög | medel |

---

## 3. Flerspelet

Rummet på servern skickar vyerna som dataklasser (`Seat.push` och `wire.dumps`, sjökortets delar packade med
`ChartItems`), och klienten är `remote.PushGame`, som håller dem i Python och ger dem genom `GameView`.

- **A och C** märker inte flerspelet. Orderraden i C går till `game.command` som förut, och det är `PushGame`
  som skickar den.
- **B** passar direkt: glasrutans krok läser samma `GameView` lokalt och i flerspel. Datan finns redan i
  klientens Python, och kroken kodar den med `wire.encode` till JavaScript. Med sjökortet kan kroken skicka
  bara de nya delarna, på samma sätt som `ChartItems`, så att JavaScript håller tabellen. Inget i servern ändras.
- **D** passar bäst på lång sikt. Klienten kan prata websocket med rummet direkt och läsa `wire` i JavaScript.
  Med den gemensamma världen på servern (`docs/historik/VARLDEN.md`) behöver spelaren då aldrig Pyodide. Ensamspel
  utan server kräver fortfarande Pyodide i en worker, eller att också ensamspelet går på servern.
- **E** som B.
- **För alla vägar:** sonarvyn är 258 kB och skickas hel. En ritare i webbläsaren behöver den lika ofta som
  Textual gör. Bäringsspåren behöver skickas som tillägg, som sjökortets delar. Det hör till serverns steg
  (`docs/SERVER.md` § 6) och inte till grafiken, men B och D gör det mer synligt.

Glasrutornas ritare i B läser samma JSON som D:s klient skulle läsa. Bygger vi B först kan ritarna (sjökortet,
sonaren och utsikten) flyttas in i D om den dagen kommer.

---

## 4. Rekommendation

**Väg B, med steg 0 först. C om telefonen ska vara ett mål. D först när den gemensamma världen är beslutad.**

Motivering:
- Det som håller nere bilderna är cellerna, inte renderaren. Bara B, D och E tar bort cellerna, och B gör det där
  det syns (sjökortet, sonaren och utsikten) utan att röra resten.
- B följer riktlinjen: samma vyer, samma order, besättningen som förut. Det nya syns i de vyer som finns.
- B behåller terminalen som verkstad på riktigt. Varje vy har kvar en braillebild som `run_test`, botarna och
  `uv run main.py` ser. Vyernas logik (läge, tangenter, vad som visas) är densamma i båda.
- B fungerar likadant i flerspel och bygger på det som just gjorts (`GameView`, `wire`). Ritarna går att flytta
  in i D.
- D är det enda som gör telefonen riktigt bra och tar bort Pyodide för flerspelaren. Men det är 25–40 steg och
  ett nytt gränssnitt, och nyttan hänger på om världen ska ligga på servern. Det beslutet är inte fattat.

### Ordning i steg (varje steg committas för sig)

0. **Omritningen** *(byggt 2026-12-17, M0.4: vyerna 2–10 skrivningar/s i stället för ~40)* (ett steg, `ui/app.py`): uppdatera inte huvudraden, djupmätaren och översikten under en vy
   som täcker dem. Ett test räknar skrivningarna med `FakeTerm` i en vy. Det här är ett fel och kan göras oavsett
   vilken väg som väljs.
1. **Mät i telefon** (inget bygge): den publicerade sidan på en iPhone och en Android, med bildrutor och långa
   uppgifter per vy före och efter steg 0. Det avgör om workern (A) behövs och hur viktig C är.
2. **Kroken** (`ui/glass.py`, namnet är ett förslag; `web/start.py` sätter den): region, synlig region och data
   som `wire`-JSON. Ett tomt lager i `web/index.html` som följer cellmåtten. Tester med en låtsaskrok.
3. **Sjökortet i glasrutan:**
   - linjer, cirklar, kurvor och etiketter;
   - zoom och mitt från vyns tangenter som förut;
   - delarna med nummer som `ChartItems`.
   Det börjar med sjökortet för att datan redan är vektorer och redan packas, och för att kortet är kaptenens
   viktigaste verktyg.
4. **Lagren:** loggboken, frågorna och menyn över glasrutan. Storleksändring och `ctrl +/-`.
   Ett prov i en huvudlös webbläsare i CI, om du vill ha det (beslut nedan).
5. **Sonaren i glasrutan:** bäring–tid och plottets lösning. Ett riktigt brusvattenfall är ett eget beslut,
   eftersom det kräver ny kunskap i `sim/`.
6. **Utsikten i glasrutan**, i 2D (eller E, om premissen ändrats).
7. **C**, om telefonen är ett mål: orderraden som `<input>` och knappraden.

Väg D tas upp igen när `docs/historik/VARLDEN.md` är beslutad. Då är frågan om flerspelaren ska slippa Pyodide.

---

## 5. Frågor om premisser (inga beslut)

Följande avslogs eller parkerades medan terminalen var en målplattform. Det står här bara för att premissen har
ändrats, och det är ditt att avgöra om det spelar någon roll:

- **Animering på sjökortet** (avslagen 2026-11-17, ersatt av plottlagets blyertsmärken). I en glasruta kostar mjuk
  rörelse inget tekniskt. Gäller avslaget också nu, eller var det tekniken? Utredningen förutsätter att det gäller:
  blyerts, inga glidande symboler.
- **WebGL och three.js för periskopet** ("inte nu" 2026-11-25, två gånger). Utredningen rekommenderar en
  glasruta i 2D, och E bara om du vill.
- **Fyllda ytor och CRT-effekt** (lagda bort 2026-12-17). Fyllda ytor fungerade inte i cellerna; i en glasruta
  fungerar de. CRT-effekten avråddes av andra skäl (läsbarhet) och tas inte upp.
- **PWA** (struken 2026-12-17, eftersom flerspelet kräver servern) påverkas inte av grafiken.
- **"Inga nya vyer"** gäller. Ingen väg här kräver en ny vy.

---

## Beslut som behövs

1. **Steg 0** (omritningen, ~5 gånger mindre text i vyerna): göra det nu, för sig?
2. **Väg B** med sjökortet som första glasruta (steg 2–4)? Eller vänta på mätningen i telefon (steg 1)?
3. **Två ritare per vy:** godtar du att spelarens bild i rutorna inte provas av pytest? Ska det i så fall finnas
   ett prov i en huvudlös webbläsare i CI?
4. **Telefonen:** ett mål (då C efter B), eller bara "går att titta på"?
5. **Premisserna i avsnitt 5:** gäller avslagen fortfarande?
6. **Väg D:** knyts till beslutet om den gemensamma världen. Inget att avgöra nu.

## Mätningarnas metod

Skripten låg i sessionens scratchpad och är inte committade.
- **CPython:** `SubApp` med `PyodideDriver` och en terminal som räknar skrivningarna, i 150×45, `konvoj-kort` frö 3.
  Varje vy mättes i 5 s, och `cProfile` kördes i utsikten.
- **Webbläsaren:** den publicerade sidan med `?scenario=konvoj-kort&seed=3`. `k114term.write` var omsluten för att
  räkna skrivningarna, och `draw()` och Textuals helskärmsrendering tidmättes med `time.perf_counter` i Pyodide.
- **Vyernas data:** `GameHost.views()` med `wire.dumps` efter 1 800 tick.
