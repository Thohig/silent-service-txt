# Förslag: M8, bytet (2026-12-20)

**Genomfört 2026-12-20 (väg A, stegen 8.1–8.6).** Klienten på startsidan bor i `web/client/`, bygget i `web/bygg.py` och `pages.yml`, och
kontrollpunkt C, som `tester.yml` fortfarande kör, beskrivs i `web/README.md`. "I dag" nedan är läget före bytet. Kvar: serverns vecka i 8.6 (`docs/TODO.md`).

Förslaget till M8 i `docs/historik/PLAN_VARLDEN_D3.md`, som det skrevs. Bytet betyder att världen och den nya webbklienten
(`web/client/`) blir det spelarna möter, och att Textual-versionen bara är verkstad (planens beslut 6,
`docs/SERVER.md` § 0). I planen står M8 som två steg. Här står vad som byts, tre sätt att göra det, vad som måste
vara sant innan, en rekommendation och stegen.

**Beslutat 2026-12-20: väg A, snittet.** Klienten tar `/` och den gamla webben tas bort i samma utläggning, utan
`/terminal/`. Stegen i § 6 är skrivna om för A. Beslut 2 (väntetiden) föll bort med A.

**Beslutat 2026-12-20: bytet före M7.** M8 görs efter M6 (6.7–6.8) och 5.6, före M7 och M7b. Engelskan är därför inget
villkor för bytet (punkt 9 i § 4 struken), och E6 skrivs i README efter bytet.

**Beslutat 2026-12-20: besluten 4–6 som rekommenderat.** `fonster.py`, `ikon/bygg-app.sh` och K-114.app tas bort;
`say`-talet i Textual står kvar som det är; README:s "Spela utan webbläsare" blir "Utveckling". Alla besluten i
förslaget är därmed tagna.

## 1. Läget i dag

| adress | vad | byggs av |
|---|---|---|
| `thohig.github.io/silent-service-txt/` | **den gamla webben**: Textual i Pyodide med xterm.js (`web/index.html`, `start.py`, `pyodide_driver.py`, `web_audio.py`, `fonts/`, `k114.zip` med `sim/` och `ui/`). Ungefär 15 MB vid första laddningen. Alla uppdrag, huvudmenyn och Flerspel i menyn, som öppnar `flerspel/` | `web/bygg.py _site` |
| `…/flerspel/` | **den nya klienten** (TypeScript, grafiken C): menyn som i Textual (6.3), uppdragen ensamma i en worker (6.4–6.5, `py/k114-sim.zip`), handboken och inställningarna (6.6), ljudet (`ljud/`, 6.1–6.2), alla vyer (M4), hytten och mässen (5.3), övningsduellen och världen över servern (M1, M5) | `node bygg.mjs ../../_site/flerspel` i `pages.yml` |
| `/k114` på Hetzner | lobbyn, övningsrummen och världens områden (`server/`, `server/omrade.py`) | jobbet `server` i `pages.yml` |

Båda sidorna byggs i samma körning av `pages.yml` efter `tester.yml`. README och Spela leder till `/`, Flerspel till
`/flerspel/`. Textual-versionens huvudmeny länkar till flerspelet (`ui/menu.py` `MULTIPLAYER_URL`,
`pyodide_driver.open_url` med `flerspel/`).

Allt nytt sedan M4 (hytten, mässen, världen och snart engelskan) finns bara i klienten. Den som öppnar `/` får alltså
en äldre version av spelet, och skillnaden växer med varje milstolpe.

## 2. Vad som byts

| del | efter bytet |
|---|---|
| **Startsidan** (`/`) | klienten. `pages.yml` bygger den till `_site/` i stället för `_site/flerspel/`, och sidans titel blir "K-114". `?scenario=…&seed=…` fungerar redan i klienten (6.4), så gamla bokmärken till ett uppdrag fortsätter att fungera |
| **`/flerspel/`** | en liten sida som vidarekopplar till `../` och tar med frågan och `#` (`location.replace`; Pages har inga omdirigeringar på servern). Den ligger kvar för gott, eftersom den är billig och länkar finns i README-historiken, i gamla bokmärken och i Textual-versionens meny |
| **Sparat i webbläsaren** | inget behöver flyttas. `localStorage` gäller hela `thohig.github.io`, inte en sökväg, så `k114.spelare` (båten i världen), `k114.plats` (rummet), `k114.installningar` och `k114.farger` följer med från `/flerspel/` till `/`. Den gamla webben sparar bara textstorleken och "spela ändå" på telefon, och de behövs inte längre |
| **Den gamla webben** | bort i samma utläggning (A, beslutat 2026-12-20). Då går `web/index.html`, `start.py`, `pyodide_driver.py`, `web_audio.py`, `typsnitt.py`, `fonts/`, `k114.zip` i `bygg.py` och `tests/test_webb.py` bort, och i `ui/` vägarna som bara finns för Pyodide: `THREADS` i `ui/app.py`, `MenuSound(threaded=False)`, `audio.WebPlayer`, `voices.WebSpeech` och `ui.ambience.OUTPUT`. `Game.warm_up_steps` blir kvar, eftersom workern använder den |
| **README och Spela** | leder till klienten. "Spela utan webbläsare" blir "Utveckling": Textual-versionen saknar hytten, mässen, världen och engelskan och är ingen reserv för spelare (`SERVER.md` § 0). Flerspel är inte längre en egen sida utan rader i menyn. Engelska README med länk till den svenska (E6) kommer efter bytet, med engelskan (beslut 3) |
| **`web/README.md`** | om klienten, workern, ljudfilerna och publiceringen. Pyodide-terminalen, typsnittet och renderaren försvinner därifrån |
| **`CLAUDE.md` och `docs/`** | "Språk" (dokumentationen leder till webben; `uv` som reserv), "Webbversionen" (Pyodide-drivrutinen, inga trådar), kommandona och `docs/system/vyer.md` och `granssnitt.md` skrivs om: klienten är spelet och Textual verkstaden. `docs/SERVER.md` § 0 och § 4 (Pyodide-transporten byggdes aldrig) blir "byggt" eller stryks |
| **`fonster.py` och K-114.app** | bort: `fonster.py`, `ikon/bygg-app.sh`, `ikon/webb/app_index.html`, `ikon/K-114.icns` och extran `fonster` i `pyproject.toml` (pywebview, textual-serve) med `uv.lock`. Appen är inte installerad sedan 2026-11-21. `ikon/bygg.py` och PNG-filerna står kvar, eftersom webbens ikoner görs av dem |
| **`say`-talet** | `ui/voices.py` `MacSay` står kvar: `web/spela_in_radio.py` spelar in Radio Moskva med Milena genom `MacSay.render`, och inspelningarna blir klientens ljud (`web/ljud.py`). Det levande talet i Textual står också kvar som det är (beslut 5: lite kod, provat) |

**Vad som blir kvar för verkstaden:** `uv run main.py` med huvudmenyn och alla scenarier, `--scenario`, `--seed`
och `--tyst`, för att snabbt prova en ändring i `sim/`; `run_test` och `save_screenshot` i testerna; botarna och
kalibreringen (`kalibrering/`, som inte behöver `ui/`); `python -m server --tcp` och `main.py --anslut`; syntesen av
ljudet i `ui/ambience.py`, `ui/audio.py` och `ui/menu_audio.py`, eftersom `web/ljud.py` gör klientens MP3-filer ur
den; och texterna i `ui/manual.py`, `ui/settings.py` och `ui/menu.py`, som exporteras till `ord.json`. Verkstaden är
fryst (beslut 6): inga nya vyfunktioner, men den ska gå att köra och testerna står kvar.

## 3. Tre sätt

### A. Snittet *(vald 2026-12-20)*

Klienten tar `/` och den gamla webben tas bort i samma utläggning.

- **Kostnad:** lägst, 5–6 steg och ~13–19 h (först räknat till 3–4 steg; rättat när stegen skrevs ut i § 6). `tests/test_webb.py` och Pyodide-vägarna i `ui/` går bort direkt, så
  CI blir kortare och `ui/` enklare.
- **Risk:** spelaren har inget att falla tillbaka på om klienten inte fungerar i en webbläsare vi inte provat
  (Firefox, Chrome på Windows, en äldre Safari) eller om något saknas som bara den gamla hade. Att gå tillbaka är
  en `git revert` och en körning av `pages` (~10 min), så felet blir kort, men vi märker det bara om någon säger till.

### B. Den nya på `/`, den gamla på `/terminal/` en tid (rekommenderades, inte vald)

Klienten tar `/`. Den gamla webben flyttas oförändrad till `/terminal/`, med en rad överst ("Den gamla
terminalversionen, tas bort <datum>. Spelet finns på K-114:s startsida") och en rad längst ned i klientens meny
("Terminalversionen"). Efter en bestämd tid tas den bort och `/terminal/` vidarekopplar till `/`.

- **Kostnad:** 5–6 steg och ~12–20 h, och väntetiden. Den gamla sidan byggs i `pages.yml` en tid till, och
  `tests/test_webb.py` får gå tills den tas bort. Det kostar lite, eftersom `ui/` redan är fryst. Den gamla sidans
  sökvägar är relativa (`k114.zip`, `fonts/`) och flyttar med. Länken till flerspelet i den (`flerspel/`) blir `../`.
- **Risk:** låg för spelarna. Två versioner för spelarna en tid, men med ett slutdatum, så att den gamla inte blir
  kvar av sig själv. Den gamla har inte världen och inte engelskan, och raden överst säger det.

### C. Terminalen kvar på `/terminal/` för gott

Som B, men utan slutdatum: den gamla webben blir en del av sidan.

- **Kostnad:** varaktig. Pyodide (0.29 med lappen för `WebLoop.create_task`), den fasta Textual-versionen, xterm.js och
  typsnittet ska hållas igång; varje ändring i `ui/` ska fungera i Pyodide; CI kör `test_webb.py` för alltid.
- **Risk:** spelare hamnar i en version som saknar det nya och bara finns på svenska. Det går emot beslut 6 (fryst
  verkstad, ingen egen produkt) och mot beslutet 2026-12-17 att bara webben med servern gäller framåt. Avråds.

| | steg | tid | spelarnas risk | varaktig kostnad |
|---|---|---|---|---|
| **A, snittet (vald)** | 5–6 | ~13–19 h | inget att falla tillbaka på (rättas med revert) | ingen |
| B, en tid på `/terminal/` | 6–7 | ~15–23 h + väntan | låg | ingen efter slutdatumet |
| C, för gott | 4–5 | ~10–15 h | låg, men en äldre version blir kvar | Pyodide, Textual och CI för alltid |

## 4. Kontrollpunkt C: det som måste vara sant innan

Som A och B i planen: en punkt där det går att stanna. Allt utom det sista mäts med prov och inte med hand.

1. **Alla uppdrag spelbara i klienten.** Varje nyckel i menyns uppdrag (`ord.json`, samma som `ScenarioDef`) startar
   i workern, uppvärmningen går klart, kaptenen tar befälet och spelet går 5 spelminuter i tid 10 med några order
   och ett `ja`, utan fel i konsolen. Det ska vara ett Playwright-prov per uppdrag (`web/client/e2e/`) i `tester.yml`.
   Ett kort uppdrag (`ovning-kort`) körs till slutet med slutrapporten och Enter tillbaka till menyn.
2. **Webbläsarna.** Samma prov i Chromium, WebKit och Firefox (Playwrights tre). I dag körs bara Chromium. Pyodide i en
   worker i Safari är den punkt där det är mest troligt att något skiljer.
3. **Det spelaren hade i den gamla webben finns i klienten.** En lista i `web/README.md`: `?scenario=` och `?seed=`,
   `ctrl+l` och `ljud`, talet med `tal viktigt|allt|larm|av` och `tal ryska|svenska` (valet borttaget 2026-12-23), loggboken med PageUp och
   PageDown, `telegram`, `hjälp`, ordlistan, inställningarna, frågan innan sidan stängs under ett uppdrag, och
   varningen på telefon (i dag bara i den gamla, `mobileWarning`: klienten behöver en egen, enligt beslut 8 ett
   meddelande och ingen layout; sedan MV1, 2026-12-23, en egen mobilvy). Det som avsiktligt saknas står också där: talets telefon- och skotteffekt fanns inte
   heller i den gamla webben, och sanningsloggen finns bara i verkstaden.
4. **Ljudet** (M6): 6.1–6.3 är byggda; hyttens ljud, telefonen och knackningen (6.7–6.8) ska vara klara.
5. **Handboken** (6.6): order och ordlista, inställningarna, och hjälptexterna som beskriver klienten och inte
   terminalen (`ui/keys.py` och texterna om `ctrl+t` och Tab).
6. **Startsidan klarar sig utan servern.** Med servern nere säger Världen och Flerspel det, och uppdragen går som
   vanligt. Det ska finnas ett prov för det (Playwright utan server). Startsidan får aldrig hänga på Hetzner.
7. **Lasten på servern** (5.6): världen mätt på servern med flera områden mot målet i planens 3.7 och 3.14 (8 båtar,
   tid 10, efter 6 h ~½–¾ kärna och ~120 MB inom 256 MB och 100 %). Bytet flyttar inga uppdrag till servern (de går i
   webbläsaren), men fler hittar Världen när den står på startsidan. "Världen är full, försök senare" ska vara ett
   meddelande i menyn och inget fel.
8. **Storleken och starttiden**, mätta och nedskrivna: klienten utan workern (målet < 1 MB), tiden tills menyn syns
   och spelar, och tiden till första uppdraget (Pyodide och numpy i workern, ~10 MB första gången).
9. ~~**Engelskan** (M7b, E1–E5)~~: struken som villkor 2026-12-20, när bytet flyttades före M7. Engelskan kommer i
   klienten efter bytet och syns då direkt på startsidan.

`kontroll.py` och fingeravtrycket berörs inte: bytet ändrar inget i `sim/`.

## 5. Rekommendationen och beslutet

Förslaget rekommenderade **B**, med fyra veckor på `/terminal/`. **Beslutat 2026-12-20: A**, snittet. Det som B gav,
något att falla tillbaka på i en webbläsare vi inte provat, får A av proven i tre webbläsare (8.1) och av att
en `git revert` och en körning av `pages` tar tillbaka den gamla sidan på ~10 min.

- Klienten har redan allt för uppdragen (M4, 6.1–6.6). Det som skiljer är mest det som bara finns i klienten, så
  varje vecka med den gamla på `/` är en vecka då spelarna möter ett sämre spel.
- **Ordningen (beslutad 2026-12-20: före M7):** bytet efter M6 (6.7–6.8) och 5.6, före M7 och M7b, i stället för sist.
  Klienten är det enda som får något nytt efter M4, och engelskan och M7:s områden finns bara i klienten. De kräver
  alltså inte att bytet väntar, och båda landar då direkt på startsidan. Det bryter mot beslutet att engelskan kommer
  före M8 (`docs/ENGELSKA.md`, beslut 2), som skrevs om i 8.4. E6 kommer efter bytet och skrivs i README då.

## 6. Stegen (A)

Varje steg committas för sig med `tests/valj.py` och `tests/ci.py`. Inget av dem ändrar `sim/`. 8.2 och 8.3 läggs ut
tillsammans (samma push till main), så att det aldrig finns en sida som pekar på kod som tagits bort.

| steg | vad | var | prov | ungefär |
|---|---|---|---|---|
| 8.1 *(byggt 2026-12-20, gröna i Actions i tre webbläsare)* | Kontrollpunkt C mätbar: ett Playwright-prov per uppdrag i workern (punkt 1), i tre webbläsare (2), utan server (6); listan över det spelaren hade (3); storleken och starttiden (8) i `web/README.md` | `web/client/e2e/`, `playwright.config.ts`, `tester.yml`, `web/README.md` | proven gröna i Actions; listan utan luckor eller med luckorna som egna steg | 1–2 steg, 4–6 h |
| 8.2 *(byggt 2026-12-20, inte utlagt: läggs ut med 8.3)* | Klienten på `/`: `bygg.py` och `pages.yml` bygger klienten till roten och inte längre den gamla webben; `flerspel/` vidarekopplar till `../` med frågan och `#`; klientens titel "K-114"; varningen på telefon i klienten; Textual-menyns Flerspel (`ui/menu.py` `MULTIPLAYER_URL`) leder till startsidan | `web/bygg.py`, `web/client/bygg.mjs`, `.github/workflows/pages.yml`, `web/client/src/`, `web/client/index.html`, `ui/menu.py` | `_site/` lokalt: `/` och `/flerspel/?scenario=kuba` hamnar rätt, ingen `k114.zip`; `k114.spelare` kvar efter flytten (Playwright) | 1 steg, 3–4 h |
| 8.3 *(byggt 2026-12-20, inte utlagt; `fonts/` och `typsnitt.py` blev kvar, typsnittet i `web/client/fonts/`, eftersom klienten använder det)* | Den gamla webbens kod bort: `web/index.html`, `start.py`, `pyodide_driver.py`, `web_audio.py`, `typsnitt.py`, `fonts/`, `tests/test_webb.py`; Pyodide-vägarna i `ui/` (`THREADS`, `WebPlayer`, `WebSpeech`, `ambience.OUTPUT`, `MenuSound(threaded=False)`) och deras tester; `valj.py`:s regler för `web/` | `web/`, `ui/`, `tests/`, `tests/valj.py` | `--slow` i Actions; `uv run main.py` och botarna som förut; `web/ljud.py` och `spela_in_radio.py` går | 1–2 steg, 3–5 h |
| 8.4 *(byggt 2026-12-20)* | Dokumentationen: README och Spela (klienten, Världen och Flerspel i menyn, "Utveckling" i stället för "Spela utan webbläsare"; utan E6, som kommer efter bytet), `web/README.md`, `CLAUDE.md` (Språk, Kommandon, Webbversionen), `docs/SERVER.md` § 0 och § 4, `docs/system/vyer.md` och `granssnitt.md`, planens M8 och ordningen (M8 före M7 i bilden och i § 3), `docs/ENGELSKA.md` beslut 2 (efter bytet, inte före) | dokumenten | — | 1 steg, 3–4 h |
| 8.5 *(byggt 2026-12-20)* | Verkstaden städad: `fonster.py`, `ikon/bygg-app.sh`, `ikon/webb/`, `ikon/K-114.icns`, extran `fonster` och `uv.lock`; `say`-talet orört (beslut 5); `docs/TODO.md`:s handprov i terminalen och i den gamla webben strukna | rot, `ikon/`, `pyproject.toml`, `uv.lock`, `docs/TODO.md` | `valj.py`; `spela_in_radio.py` går | ½–1 steg, 1–2 h |
| 8.6 *(klienten mätt 2026-12-20, `web/client/mat_pages.mjs`; serverns vecka i `docs/TODO.md`, 2026-12-27)* | Mätt efter bytet (planens § 4, vid varje milstolpe): klientens storlek och starttid på Pages, serverns last och trafik en vecka efter (hälsan, `IPAccounting`) | `docs/SERVER.md` § 6, `docs/ANDRINGAR.md` | — | ½ steg, 1–2 h |

**Sammanlagt ~5–6 steg, 13–19 h.** 8.4 och 8.5 kan göras i valfri ordning efter 8.3; 8.5 följer besluten 4 och 5.

## 7. Riskerna

| risk | motmedel |
|---|---|
| Klienten fungerar inte i en webbläsare | tre webbläsare i Playwright (8.1) före bytet; revert och `pages` på ~10 min |
| Gamla länkar slutar fungera | `flerspel/` vidarekopplar för gott med frågan; `?scenario=` och `?seed=` fungerar i klienten på `/` |
| Världen eller flerspelet ligger nere och startsidan verkar trasig | uppdragen kräver ingen server (punkt 6, med ett prov) |
| Fler i världen än servern klarar | 5.6 före bytet, taket 8 båtar och ett vänligt nej i menyn; större `CPUQuota` eller server är ett beslut efter 8.6 |
| Verkstaden ruttnar när Pyodide-vägarna går bort | `run_test`-proven och botarna i CI står kvar; `uv run main.py` är det snabbaste sättet att prova `sim/` |

## Besluten

1. **Sättet:** *beslutat 2026-12-20:* A, snittet.
2. ~~Väntetiden för `/terminal/`~~: föll bort med A.
3. **Ordningen:** *beslutat 2026-12-20:* bytet efter M6 och 5.6, före M7 och M7b. Planen och `ENGELSKA.md` skrivs
   om i 8.4 (gjort).
4. **`fonster.py`, `ikon/bygg-app.sh` och K-114.app:** *beslutat 2026-12-20:* bort (8.5).
5. **`say`-talet i Textual:** *beslutat 2026-12-20:* kvar som det är (lite kod, och `MacSay.render` behövs ändå för
   Radio Moskvas inspelningar).
6. **README:** *beslutat 2026-12-20:* "Spela utan webbläsare" blir "Utveckling" (8.4), utan att `uv` erbjuds som reserv
   för spelare.
