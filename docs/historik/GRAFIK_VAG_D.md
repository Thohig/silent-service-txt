# Utredning: väg D i detalj, en egen webbklient, och vad den betyder för flerspelet (2026-12-17)

**Genomförd i formen D3** (planen: `docs/historik/PLAN_VARLDEN_D3.md`). Klienten bor i `web/client/`, workern i `web/worker.py`, kontraktet i `web/typer.py`,
`fixturer.py` och `exportera.py`, och ljudet är förrenderade filer (`web/ljud.py`) också för ensamspelet. Kartan över delarna: `web/README.md`.
Filnamnen och stegen nedan är förslagets, inte kodens.

Fördjupning av väg D i `docs/historik/GRAFIK_WEBB.md`. Det här är en utredning och inget bygge: ingen kod är ändrad.
Utredningen bygger på `docs/SERVER.md` (servern, steg 1–2 byggda) och `docs/historik/VARLDEN.md` (den gemensamma
världen, inte beslutad). Siffrorna är mätta samma dag på en Mac (Apple Silicon) och står i § 7.

## 1. Kort svar

- **Det viktigaste fyndet:** nätets protokoll från serverns steg 1–2 (`hello`, `push`, `command`) är redan det
  kontrakt en egen klient behöver.
  - Om ensamspelet kör samma rum i en Web Worker (Pyodide, `sim/` och en lokal `Seat`) talar klienten exakt
    samma meddelanden mot workern som mot servern.
  - D blir då *en* klient med två transporter. Det är inte två gränssnitt.
- **Flerspelet talar mer för D än grafiken gör.** Utan D måste en flerspelare ladda ~15 MB Pyodide, numpy och
  Textual för att visa data som servern redan räknat fram. Med D laddar flerspelaren under 1 MB och startar på
  någon sekund. Den gemensamma världen ligger på servern, och där blir skillnaden avgörande.
- **Det dyra i D är inte ritandet** utan tre andra saker:
  1. Gränssnittets *beteende* ska byggas om: orderraden, förslagen, loggboken som lager, menyn och handboken.
  2. Ljudet är syntes med numpy i Python, som en klient utan Pyodide inte har.
  3. Testerna: pytest ser inte längre spelarens bild.
- **Två fel att rätta oavsett väg** (§ 5), som D gör synliga:
  - sonarvyn skickas hel (265 kB) och ändras varje sekund;
  - sjökortets fasta lodningar (Clyde 4,3 MB) går över websocketen.
- **Rekommendation (§ 8):** om den gemensamma världen ska byggas, välj D i stället för B. Låt då serverns
  steg 3 ("Flerspel i menyn") bli D:s första milstolpe: en tunn klient för flerspel, med text, förslag och
  översikten. Avvaktar du med världen gäller rekommendationen i `GRAFIK_WEBB.md`: steg 0, sedan B.

## 2. Tre former av D

| | D1 allt lokalt | D2 allt på servern | D3 en klient, två transporter |
|---|---|---|---|
| ensamspel | Pyodide + `sim/` i en worker | på servern | Pyodide + `sim/` i en worker |
| flerspel, världen | websocket | websocket | websocket |
| klientens storlek | ~15 MB | < 1 MB | < 1 MB för flerspel, ~15 MB för ensamspel |
| fungerar utan servern | ja | nej | ensamspelet ja |
| serverns last | bara flerspel | alla spelare (§ 6) | bara flerspel och världen |
| tidskomprimering 60× | gratis | dyr på servern | gratis ensam |

**D3 är den form som håller.** Ensamspelet kostar servern inget och fungerar när servern ligger nere. Flerspelet
och världen startar fort. Båda vägarna går genom samma klientkod.

Formen kräver en sak av Python-sidan:
- **Ett rum i workern.** Workern kör `Room` och `Seat` (`sim/net.py`) med en båt och en klocka på
  `setTimeout`. Klockan finns redan i `server/app.py`, där den bara behöver lyftas ut.
- **Inget Textual.** Workern laddar `sim/`, numpy och ljudet, men inte Textual, rich eller `ui/`. Det sparar
  ~3 MB, och starten slipper Textuals montering.

Ensamspelets scenarier och uppvärmning (`Game.warm_up_steps`) körs i workern som i dag.

## 3. Klienten: vad som ska byggas

Klienten skrivs i TypeScript, ritar med canvas 2D, har DOM för text och inmatning och byggs med esbuild.
Ubåtssim på samma server är redan TypeScript, så verktygen finns hos dig.

### 3.1 Transporten och datan

| del | i dag (Python) | i klienten | storlek |
|---|---|---|---|
| avkodare för `wire` (`__c`, `__t`, `__e`, tupler) | `sim/wire.py` | `wire.ts` | ~150 rader |
| sjökortets tabell (`ChartItems`/`ChartTable`, sträckor) | `sim/remote.py` | `chart_table.ts` | ~80 rader |
| `PushGame`: hälsning, läge, vyer, händelser | `sim/remote.py` | `game.ts` | ~200 rader |
| transport: websocket / worker | `sim/net.py` (TCP) | `transport.ts` | ~100 rader |
| worker: Pyodide, rum, klocka | `server/app.py` (klockan) | `worker.ts` + `web/worker.py` | ~150 rader |

**Typerna.** Typerna för vyerna (`StatusSnapshot`, `ChartView`, `SonarView` …) bör genereras ur dataklasserna,
med ett litet skript som läser `dataclasses.fields`. Då slutar de aldrig stämma överens tyst. Ett test i CI
jämför de genererade typerna med de incheckade.

### 3.2 Vyerna och lagren

Siffrorna är rader Python i `ui/` i dag. Klientens motsvarighet blir ungefär lika stor, eftersom canvas och DOM gör
mycket av det som rastreringen gör för hand.

| det spelaren ser | i dag | rader | anmärkning |
|---|---|---:|---|
| huvudskärmen: översikten och loggremsan | `overview_render`, `widgets`, `app` | ~700 | först, den bär spelet |
| orderraden, förslag, "Menade ni …" | `viewbase`, `widgets` | ~300 | se 3.3 |
| sjökortet | `chart_render`, `chart`, `canvas` | ~650 | vektorer redan, enklast att vinna på |
| sonaren | `sonar_render`, `sonar` | ~510 | |
| ubåten: profilen och systemtavlan | `profile_render`, `systems_render`, `boat*` | ~1 140 | |
| centralen och instrumenten | `central*`, `instruments` | ~860 | |
| utsikten: bryggan, periskopet, siluetterna | `bridge*`, `periscope*`, `silhouettes`, `lookout` | ~1 750 | störst; siluetterna blir ritade ytor |
| loggboken, telegrammen och fjärrskrivaren | `logdrawer`, `telegram`, `teletype` | ~380 | text, enkelt i DOM |
| hytten | `cabin_render`, `cabin` | ~960 | kan vänta, och kan bli enklare |
| menyn, inställningarna och handboken | `menu*`, `settings`, `manual`, `placards` | ~1 000 | handboken genereras ur registren (§ 3.4) |
| ljudet och talet | `ambience`, `audio`, `menu_audio`, `voices` | ~2 590 | se 3.5 |

`ui/` har ~11 400 rader. Av dem blir ungefär 8 500 något i klienten, och resten är Textual-lim.

### 3.3 Orderraden och principerna

Designprinciperna är spelet. Klienten ska bära dem, inte bara rita om dem:

- **Ordern är text.** Det som tolkar ordern (`CommandRegistry`, `resolve`, `guess`) bor i `sim/` och körs där
  rummet är. Klienten skickar raden som den är, som `PushGame` gör i dag.
- **Klientens egna ord** stannar i klienten och skickas inte:
  - vyernas ord ur `ui/views.py`;
  - `logg` och `telegram`;
  - `hjälp`;
  - `tal …` och `ljud`.
  Klienten behöver en lista över dem, genererad ur registren så att den inte glider isär.
- **Förslagen.** Förslaget får `ja`/`nej` som knappar bredvid orderraden, och tangenterna `j`/`n` fungerar som
  förut. Det passar principen, eftersom besättningen föreslår och kaptenen svarar.
  - Vapen föreslås aldrig som ja-order, och det följer med av sig självt: klienten visar bara det `sim/` föreslår.
  - Att ett larmförslag står 30 s (`ALARM_HOLD_S`) gäller också, eftersom det avgörs i `sim/`.
- **Fokus:** orderraden har alltid fokus. I DOM är det ett `<input>` med `autocomplete=off` och
  `autocapitalize=off`, och vyernas tangenter gäller bara när raden är tom (`EMPTY_KEYS`). Det är samma regel
  som i dag och lättare att hålla.
- **Telefonen:** en knapprad med Tab, Esc, ja, nej och loggboken. Raden är telefonens eget tangentbord. Väg C i
  `GRAFIK_WEBB.md` ingår alltså i D.

### 3.4 Handboken, menyn och texterna

Texterna spelaren läser finns i Python: fraserna i `sim/`, och menyn, handboken och skyltarna i `ui/`. Fraserna
följer redan med, eftersom rapporterna skapas i `sim/` (`phrases.render`) och kommer som text.

Det som bor i `ui/` exporteras vid bygget till JSON:
- handboken ur vyregistret och kommandona (`CommandSpec`);
- menyns scenarier (`ScenarioDef`: namn, minuter, avdelning);
- ordlistan (`russian.WORDS`).

Exporten görs av ett skript i `web/`, som `typsnitt.py` gör. Klienten skriver ingen spelartext själv.

### 3.5 Ljudet: det som inte finns i en klient utan Python

Bakgrundsljudet syntetiseras med numpy (`ui/ambience.py`: slingor i frekvensplanet, 6 s, 22 050 Hz). Repliker och
larm är kort syntes och inspelningar (`ui/audio.py`, `ui/radio/`).

- **D3 ensam:** ljudet stannar i workern och fyller AudioWorkleten som i dag (`web/web_audio.py`). Inget ändras.
- **Flerspel och världen utan Pyodide:** ljudet förrenderas när sidan byggs.
  - Slingorna blir filer (~20 slingor à 6 s, Opus ~10 kB var), och engångsljuden likaså.
  - Mixern skrivs om i TypeScript med `GainNode`, `StereoPannerNode` och mjuka rampningar. Funktionen
    `ambient_targets(status, tracks)`, som avgör vad som ska höras och hur starkt, är ren: den läser läget och
    kontaktspåren och ger mål. Den portas rakt av, ~150 rader.
  - Radio Moskva är redan förinspelad.
  Det här är samma mönster som `spela_in_radio.py` och en rimlig sak att göra också för ensamspelet, så att ljudet
  bara finns på ett ställe.
- **Talet:** rapporterna har redan sin text och sin ryska (`Report.speech`), och `speechSynthesis` finns i alla
  webbläsare. Vad som läses upp avgör `speech_rank` och `ROUTINE_TYPES` (`ui/audio.py`). Rangen bör följa med
  händelsen från `sim/`, som ett fält i datan. Annars måste klienten känna rapporttyperna.

## 4. Testerna

Det verkliga priset för D. I dag provar `run_test` spelarens bild, och med D gör det inget längre.

- **Kontraktet är hela gränsen.** `tests/test_protocol.py` och `wire` vaktar redan namnen. Lägg till följande:
  - *Fixturer ur Python:* ett skript sparar `Seat.push`-sändningar ur några frön och scenarier, till exempel
    konvoj-kort efter 30 min och Clyde, som JSON i `web/client/fixtures/`, och kör om i CI.
  - *Klientens tester* (vitest) läser fixturerna: avkodaren, sjökortets tabell, vad varje vy ritar (en ritare
    som skriver till en låtsascanvas och räknar linjer och etiketter) och orderradens regler.
  - När `sim/` ändrar en dataklass ändras fixturerna. Typtestet (§ 3.1) säger till.
- **Ett prov i en huvudlös webbläsare** (Playwright i `tester.yml`) för helheten:
  - starta sidan mot `python -m server --alla-origin`;
  - starta ett rum, ge en order och se `Jest` i loggen;
  - Tab genom vyerna utan fel i konsolen.
  Det tar ~1 min i CI.
- **Botarna och kalibreringen** rör inte gränssnittet, så de påverkas inte.
- **`tests/valj.py`:** en ny regel. Ändringar i `web/client/` kör vitest, och ändringar i `sim/` gör om
  fixturerna och kör vitest.

## 5. Flerspelet

### 5.1 Det som blir bättre

- **Starten.** Flerspelaren laddar klienten (< 1 MB) och ansluter. I dag laddar den Pyodide från CDN (~15 MB),
  numpy, Textual via micropip och spelets zip (1,4 MB) och kör sedan `PushGame` i Python. På telefon är det
  skillnaden mellan att spela och att ge upp.
- **En tråd mindre att dela.** Klienten ritar i 60 bilder/s utan Python. Allt spelet räknar sker på servern.
- **Sanning och kunskap (princip 3) håller över nätet utan ändring.** Sändningarna innehåller bara det
  `GameView` ger, alltså kunskap, aldrig sanning. En klient som någon skriver om kan inte se mer än besättningen
  vet. Fusk blir inte lättare med D: att läsa datan är möjligt redan i dag, och den innehåller inget dolt.
- **Serverns steg 3** ("Flerspel i menyn", `docs/SERVER.md` § 7) blir D:s första milstolpe i stället för ett
  bygge i Pyodide som D sedan ersätter.

### 5.2 Det som måste rättas (gäller också i dag)

Mätt i § 7:

1. **Sonaren skickas hel och ändras varje sekund** när kontakter finns: 265 kB i konvoj-kort, 84 kB i krig-kort.
   Med högst 4 sändningar i sekunden blir det upp till **~1 MB/s per spelare**. Bäringsspåren ska skickas som
   tillägg (nya punkter sedan förra sändningen), som sjökortets delar. Med D är det klientens tabell som håller
   dem, och samma ändring behövs för en Textual-klient över nätet.
2. **Sjökortets fasta data går över websocketen.** I Clyde är det 4,3 MB första gången, nästan bara lodningar.
   I övningen är det 787 kB. Land, botten och fyrar ändras aldrig under ett spel. De kan byggas till statiska
   filer per område (`web/dist/kort/clyde.bin`), som Pages serverar och webbläsaren cachar. Servern skickar då
   bara det som rör sig och det plottet ritat. Med den gemensamma världen, där områdena är fasta (`VARLDEN.md`
   § 3), blir det särskilt naturligt.
3. **Profilen** är 65 kB i konvojen och ändras sällan. Den gynnas också av tillägg men är inte bråttom.

Hör till `docs/SERVER.md` § 6 (mätning) och bör göras före en publik server, oavsett väg.

### 5.3 Serverns last när spelet går på servern

Ett rum kostar CPU-tid efter spelsekunder och inte efter verkliga sekunder. Tidskomprimeringen är därför det som
kostar på servern (§ 7):

| per båt | 1× | 10× | 60× (sömn) |
|---|---:|---:|---:|
| kuba-kort, övning, krig-kort (~2 ms per spelsekund) | 0,2 % av en kärna | 2 % | 12 % |
| konvoj-kort (~8,5 ms per spelsekund) | 0,9 % | 9 % | 51 % |

Det är mätt på en Mac. Hetzners CX23 är troligen 1,5–2 gånger långsammare per kärna, men det är inte mätt.
`CPUQuota` under 200 % ger ändå plats för **hundratals båtar i 1×** men bara **ett tiotal som sover i 60×**.
Det betyder följande:

- **D2 (allt på servern) är dyrt** för ensamspel med tidskomprimering. Det är ytterligare ett skäl för D3.
- **I den gemensamma världen** går ett område i den lägsta takten bland båtarna där, och ensam i ett område
  väljer man själv (`VARLDEN.md` § 2). En ensam spelare som sover i 60× på servern kostar som 60 i 1×. Två sätt:
  1. **Ett tak per område på servern**, till exempel 10×. Hytten och sömnen (60×) gäller då bara ensamspel i
     workern.
  2. **En budget per rum.** Klockan ger varje rum högst sin andel av CPU-tiden per bildruta, och den som
     begärt 60× får det som räcker.
  Förslag: tak 10× på servern från början, och budgeten när det behövs.

### 5.4 Väntetid och känsla

- **En order** går till servern, och `Jest …` kommer i nästa sändning. Servern skickar direkt efter ordern
  (`Server.handler`), så det tar en tur och retur. Det ger ~30–60 ms inom Europa och ~120 ms över Atlanten. Det
  märks inte i ett spel där kaptenen ger order och besättningen svarar.
- **Klienten** visar raden i loggen direkt som "egen order" och sedan besättningens svar. Så gör terminalen
  redan med `OrderIssued`.
- **Tappad anslutning:** starpom efter 2 min (byggt, steg 2). Klienten sparar platsens nyckel i `localStorage`
  och återansluter av sig själv, vilket också är serverns steg 3.

### 5.5 Den gemensamma världen

- **Världen** ligger på servern (`VARLDEN.md`). Med D är klienten för världen samma som för rummen: `hello`, `push`
  och `command`.
- **Det nya i världen är sånt som bara syns i menyn:** hamnen, områdena och båtens läge mellan passen. Det är
  enklare i DOM än i Textual.
- **Ensamspel i workern (D3)** och världen på servern kan leva sida vid sida: scenarierna lokalt och världen
  över nätet. Världen parkerar scenarierna (`VARLDEN.md` § 4), men en lokal övning för den som aldrig spelat kan
  finnas kvar, och den kostar servern inget.
- **AI-ubåtarna och flera spelare i samma hav** syns som andra kontakter. Klienten behöver inget nytt för dem.

## 6. Det som går förlorat, och riskerna

- **Terminalen glider isär.** `uv run main.py` slutar visa det spelarna ser, och terminalen blir en verkstad för
  `sim/`. Spelarens bild provas i klienten med fixturerna.
  - Förslag: frys Textual-gränssnittet som det är. Det får inga nya vyfunktioner men hålls körbart för botarna,
    `run_test` av `sim/`-flöden och felsökning.
  - Det ändrar § 0 i `docs/SERVER.md` ("det snabbaste sättet att prova en ändring").
- **Två gränssnitt under övergången** (25–40 steg). Webben byter först när klienten har allt spelaren använder,
  och fram till dess serverar Pages Textual-versionen. Klienten kan ligga under `/beta/` på samma sida.
- **Principerna kan tappas.** Ett riktigt gränssnitt lockar till sådant som riktlinjen avslagit:
  - fler vyer och knappar för order;
  - animerade symboler på sjökortet;
  - siffror som spelaren själv räknar med.
  Regel: klienten visar det som `GameView` ger och inget annat, och varje vy i klienten motsvarar en vy i
  `ui/views.py`. Det kan vaktas med ett test.
- **Ljudet i två former** tills ensamspelet också använder de förrenderade slingorna (§ 3.5).
- **Arbetsmängden:**
  - ~8 500 rader att skriva om;
  - ett nytt språk i repot;
  - Node och esbuild i CI;
  - Playwright i `tester.yml`.

## 7. Mätt 2026-12-17

Mätt på en Mac (Apple Silicon) med CPython 3.12, frö 3, efter 1 800 spelsekunder. Skriptet låg i scratchpad.

| scenario | ms per spelsekund | status | sjökort | profil | sonar | system | översikt | bilder | sonaren ändrad |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| konvoj-kort | 8,5 | 1 kB | 144 kB | 65 kB | 265 kB | 5 kB | 3 kB | 3 kB | 60 av 60 s |
| clyde-in | 4,6 | 1 kB | 4 294 kB | 9 kB | 30 kB | 5 kB | 1 kB | – | 60 av 60 s |
| krig-kort | 2,3 | 1 kB | 168 kB | 55 kB | 84 kB | 5 kB | 2 kB | 3 kB | 60 av 60 s |
| kuba-kort | 2,1 | 1 kB | 132 kB | 16 kB | 38 kB | 5 kB | 1 kB | – | 1 av 60 s |
| ovning | 2,0 | 1 kB | 787 kB | 5 kB | 3 kB | 5 kB | 1 kB | 10 kB | 1 av 60 s |
| duell-ovning, två båtar | 0,6 (båda) | | | | | | | | |

Storlekarna är `wire.dumps` av hela vyn. Sjökortet skickas packat (`ChartItems`): delarna en gång och sedan
bara nummer. Ändå går 4,3 MB över i Clydes första sändning.

## 8. Rekommendation och ordning

**Om den gemensamma världen ska byggas: D3, och den börjar med flerspelet.** Om världen inte är bestämd:
steg 0 och B (`GRAFIK_WEBB.md`), och D tas upp igen när världen avgjorts. B:s ritare skrivs då som fristående
moduler i TypeScript som läser `wire`-JSON och en rektangel. Det gör att de kan flyttas in i D.

Ordning med D3. Varje steg committas, och varje fas slutar spelbar:

**Fas 0, nätet (oavsett väg, 3–4 steg)**
1. Sonaren som tillägg i sändningen (§ 5.2.1).
2. Sjökortets fasta data som statiska filer per område (§ 5.2.2).
3. Talets rang i händelsen (§ 3.5).
4. Steg 0 ur `GRAFIK_WEBB.md` (omritningen i Textual), så länge Textual är det spelarna ser.

**Fas 1, en tunn klient för flerspel (6–8 steg; ersätter serverns steg 3)**
5. `web/client/` med TypeScript och esbuild, och `pages.yml` bygger klienten. Avkodaren, typerna ur
   dataklasserna och fixturerna med vitest.
6. Transporten över websocket, hälsningen, återanslutningen med nyckeln och `PushGame` i TypeScript.
7. Huvudskärmen: översikten, loggremsan, huvudraden, orderraden, förslagen med ja och nej, och knappraden.
8. Flerspelsmenyn: starta rum, gå med med kod, väntar på den andra, utfallet.
9. Playwright mot `python -m server` i CI.
10. Talet med `speechSynthesis`.
→ Övningsduellen går att spela i webbläsaren med text och översikten, och flerspelaren laddar under 1 MB.

**Fas 2, vyerna (10–14 steg)**
11. Sjökortet (2–3 steg).
12. Sonaren (2 steg).
13. Ubåten: profilen och systemtavlan (2–3 steg).
14. Centralen (2 steg).
15. Utsikten: bryggan, periskopet och siluetterna (3–4 steg).

**Fas 3, ljudet (3–4 steg)**
16. Förrenderade slingor och engångsljud när sidan byggs.
17. `ambient_targets` och mixern i TypeScript.
18. Menyns ljud.

**Fas 4, ensamspelet i klienten (4–6 steg)**
19. Workern: Pyodide, `sim/`, ett lokalt rum och klockan utan Textual.
20. Scenarioväljaren, uppvärmningen och ordern som skrivs ut.
21. Loggboken som lager, telegrammen och fjärrskrivaren.
22. Handboken och inställningarna ur exporterad JSON.
23. Hytten.

**Fas 5, bytet (2 steg)**
24. Pages serverar klienten. Textual-versionen flyttas till `/terminal/` eller tas bort.
25. `CLAUDE.md`, `README.md` och `docs/SERVER.md` § 0 skrivs om: klienten är spelet och Textual verkstaden.

Sammanlagt blir det **~28–38 steg**. Fas 0 och 1 (~10–12 steg) ger det flerspelet behöver. Efter dem kan du avgöra om
resten är värt det, innan något är bortkastat: steget i fas 1 ersätter ett bygge som serverns steg 3 ändå hade
krävt.

## Beslut som behövs

1. **Den gemensamma världen:** bygga den (`VARLDEN.md`)? Det avgör om D3 är rätt nu.
2. **Serverns steg 3:** som D:s fas 1 (tunn klient i TypeScript) eller som planerat (`PushGame` i Pyodide över
   websocket)?
3. **Fas 0** (sonaren som tillägg, sjökortets fasta data, talets rang): göra det nu oavsett väg?
4. **TypeScript, Node och Playwright i repot och i CI?**
5. **Tidskomprimering på servern:** tak 10×, så att hytten och sömnen bara finns i ensamspel?
6. **Textual efter bytet:** frysas som verkstad, eller tas bort ur webben helt?
