# Testerna, mätningarna och buggjakten i detalj

Flyttat ur CLAUDE.md (2026-12-24). Det som gäller varje arbetspass står kvar där (Arbetssätt); här står hur testerna väljs, vad
Actions gör och vad skripten lovar.

## Flödena i Actions (`.github/workflows/`)

**Schemana (natten och söndagarna) är stoppade sedan 2026-12-31**, och `provkorare.yml` och `kalibrering.yml` helt avstängda i GitHub: `docs/TODO.md`, Köra om.

| Flöde | Startas av | Gör |
|---|---|---|
| `tester.yml` | push till main, pull request, natten, `tests/ci.py`, `tests/ko.py` | `plan` (vad som körs, `tests/urval.py`), `pytest` i sex delar, `klient`, `e2e` i fyra jobb, `sparprov`, `bilder` på begäran, `bevis`, `rapport` |
| `pages.yml` | `tester` grön efter en push till main, eller för hand | utläggningen: `build`, `sparprov`, `server`, `deploy`, `prov` (`docs/SERVER.md` § 5) |
| `sparprov.yml` | de två ovan, eller för hand | läser koden sparfilerna från den utlagda versionen (`kalibrering/sparprov.py`) |
| `provkorare.yml` | pull request som rör `sim/`, natten, för hand | botarna i haven (`skytt.py haven`) |
| `kalibrering.yml` | söndagar, för hand | `kontroll.py` mot baslinjen |
| `matning.yml` | push till `matning/*` (`kalibrering/matning_ci.py`) | mätningarna, ett frö eller en del per jobb |

## Testerna
- Testerna körs parallellt (pytest-xdist, `-n auto` i pyproject; `-n0` för seriellt). Ett test som
  tar mer än ~1 s (hela spel, flera frön, uppvärmning, gränssnitt) märks `@pytest.mark.slow` och körs
  bara med `--slow` (`tests/conftest.py`); ett långsamt test som rör gränssnittet får också markören `ui` (sätts
  av conftest). Kör `uv run python tests/valj.py` före varje commit: de snabba testerna för all kod, de långsamma
  gränssnittstesterna när `ui/` ändrats, klientens och webbens egna tester när `web/` ändrats (tabellen står överst i filen), fingeravtrycket när `sim/` ändrats (mot utgångsläget, räknat en
  gång per commit i `.fingeravtryck/`) och de långsamma spelen bara om det skiljer sig, nätets tester, de ändrade
  testfilerna, och allt vid ändrade beroenden (`pyproject.toml`, `uv.lock`, `tests/conftest.py`); bara dokumentation kör inget. `--slow` före större steg (nya
  system, kalibrering). Webben och servern läggs ut först när CI:s tester gått igenom (`pages.yml` efter `tester.yml`) och `sparprov` läst den utlagda versionens sparfiler. GitHub Actions (`.github/workflows/tester.yml`) kör alla
  testerna (`--slow`, i sex jobb delade efter uppmätt tid; tiderna förnyas av sig själva ur de senaste körningarnas bevis, nattens
  alltid med, och `tests/tider.json` är reserven; dela
  tester över ~2 min per frö om kraven går att dela) vid push till main, pull request, varje natt (03.00 UTC, main) och manuellt (`workflow_dispatch`); uv:s cache och
  Python cachas (`setup-uv`: `cache-dependency-glob: uv.lock`, `cache-python`); ändringar som
  bara rör `.md` och `docs/` kör inget. `.github/workflows/kalibrering.yml` kör `kontroll.py` mot baslinjen varje
  söndag och för hand och misslyckas när något flyttat (efter en medveten ändring: `--spara` lokalt och committa). Repot är offentligt sedan 2026-11-21 (minuterna är
  gratis). `setup-uv` har inga flyttande huvudtaggar: exakt version (`@v10.3.3`); övriga actions på huvudversion. Scenariotestet hoppar över de korta
  varianternas uppvärmning utan `--slow`.
- **Testerna i Actions så mycket som möjligt** (beslutat 2026-12-19): `uv run python tests/ci.py` gör en
  commit av arbetsträdet på samma sätt, pushar den till `test/<din gren>-<arbetsträdets fyra tecken>` (eller `namn=`), startar `tester.yml`, väntar, skriver vad som
  hoppades över och de jobb och tester som föll (samma väg som mätrapporten, jobbet `rapport`) och tar bort
  grenen (`behåll=1`: den ligger kvar). Samma arbetsträd och gren igen avbryter den gamla körningen. `test/*` får pushas för det; Pages publicerar bara
  efter main. Lokalt körs bara det som måste köras på
  Macen: fingeravtrycket (`kalibrering/fingeravtryck.py` eller `tests/valj.py`, som också kör de snabba testerna)
  och `kontroll.py`; de långsamma testerna och klientens tester går i Actions. Före commit: fingeravtrycket lokalt och
  `tests/ci.py` gröna.
  - **Först det billiga** (ST3, `tests/forkontroll.py`, ett par sekunder): innan något pushas kör `ci.py` ruff (F821, F823) och ändringsloggens
    test, och stannar vid fel. Med `alla=1` ska också varje post i `docs/andringar/` vara inbyggd. `valj.py` kör samma ruff när Python ändrats.
    Kommandot med ruffs version läses ur `tester.yml`: byt den bara där. Utan nät blir ruff en varning; en version som
    inte finns stannar. Ospårade filer som inte följer med pushen stannar inget: ett utkast i `docs/andringar/` blir en varning. `ko.py` har inte kontrollerna.
  - **Bara det som behövs** (TK3, `tests/urval.py`): ett test hoppas över när ett bevis från de tre senaste dygnen har det grönt med samma kod,
    data och beroenden (`tests/beroenden.py`: importerna ur källan, filerna det läste när det kördes). Startar det en process är beroendet
    oklart, och då körs det alltid. `hela=1` kör allt. `fallna=<körning>` kör bara det som inte var grönt där och är **ingen hel svit**: kör
    `tests/ci.py` utan den före commiten.
  - **Allt körs alltid** vid push till main, på pull requests, på natten och i utläggningens slutprov (`alla=1`, uppdragen i alla tre
    webbläsarna). `urval.far_valja` är enda platsen för regeln, och jobbet `bevis` prövar den en gång till: rött om något hoppats över där,
    om ett test varken körts eller hoppats över med rätta, eller om en del saknas. Ändra den aldrig utan `tests/test_urval.py`.
  - **Flera grenar** (TK2, `tests/ko.py`): kön på grenen `test/ko` slår ihop grenarna som väntar och kör en svit; faller den delas gruppen och
    bara det som föll körs om, tills den skyldiga är funnen. Vad som händer när en session dör står i filen.
  - **Utläggningen går först:** `ci.py` och `ko.py` väntar på en push till main och ett slutprov, och viker om dess jobb står kvar i kö. Kontot har
    högst 20 jobb samtidigt (GitHubs Free, mätt 2026-12-24), och en hel svit är 14.
- Bildjämförelsen av klienten (`web/client/bilder/`, `web/README.md`): `uv run python tests/ci.py bilder=1` jämför menyn och varje vy med
  referensbilderna (`bilder/referens/linux/`) och hämtar en rapport med före, efter och skillnad. Den går bara i Actions: på en egen dator säger
  `npm run bilder` bara det, och `tests/valj.py` påminner, också på sista raden, när klientens utseende ändrats. `alla=1`, push till main och natten
  jämför dem **inte**: utläggningens slutprov körs med `alla=1 bilder=1`. En bild utan referens i repot fäller jobbet. Efter en medveten ändring: se igenom de nya bilderna i
  `web/client/bilder-ci/nya/` (ur körningens artefakt `bilder`), kopiera dem till `bilder/referens/linux/` och ta med dem i commiten.

## Mätningarna och provkörarna
- Världspatrullens mätning (`kalibrering/varld.py`) kan köras i GitHub Actions: `kalibrering/matning_ci.py` med samma
  argument gör en commit av arbetsträdet som det är (också ocommittat; grenen, indexet och stashen rörs inte), pushar
  den till en gren `matning/<namn>` (`.github/workflows/matning.yml`, ett frö per jobb, `varld.py ihop` slår ihop till
  samma rapport som lokalt), väntar, hämtar
  rapporten med git (jobbet lägger den som en commit överst på mätgrenen, `kalibrering/ci_rapport.py`, och skriver den i loggen: en molnsession når
  inte artefakterna), sparar den i `.matning/` och tar bort grenen (`behåll=1`: den ligger kvar, `hämta <namn>` senare). `matning_ci.py kontroll` kör `kontroll.py` så, delad på
  sex jobb efter spelens längd (`delar=n`); saknas en del ger sammanslagningen inget omdöme. Grenarna
  `matning/*` får pushas för det; aldrig main. Commiten blir offentlig: av ospårade filer kommer bara spelets slag i spelets
  kataloger med (`sim/`, `ui/`, `tests/`, `kalibrering/`, `server/`, `web/`; `.py`, `.json`, `.md` …), aldrig sådant som liknar en hemlighet (`.env`, nycklar; `.gitignore` har dem) eller
  inbäddade repon (`matning_ci.split_untracked`). Ctrl-C, SIGTERM och SIGHUP stoppar körningen och tar bort grenen.
  Samma väg har `takt`, `passet`, `krislaget`, `sändningar`, `kontroll` och `haven` (argumenten överst i skriptet, för `haven` överst i `kalibrering/skytt.py`).
  `matning.yml` kör bara mätningarna (testerna har sitt eget flöde, fingeravtrycket körs lokalt):
  Linux och Mac skiljer sig i sista decimalen, så jämför mätningar gjorda på samma ställe.
- **Mätningarnas siffror:** det som gäller (värdena, varför, de senaste siffrorna) i `kalibrering/README.md`, de äldre i `kalibrering/HISTORIK.md` under samma
  rubriker. En ny mätning skrivs i den första; den som då är ersatt flyttas ordagrant till den andra.
- Buggjakt efter en ändring (`kalibrering/README.md`, Buggjakt): `kontroll.py` säger vad som flyttat och vilka
  frön; `skillnad.py scenario frö --mot <commit>` visar första rapporten som skiljer (sparar timmar av spårande);
  `skytt.py ja|skjut|lyssna alla` kör botarna med oraklet (larm mot sanningen: grund utan varning, tjat, låg
  fart kvar, säker men fel …) och skriver JSON-loggar som `sok.py` söker i. Nytt fel hittat för hand ⇒ nytt larm
  i `orakel.py`.
- Provköraren för haven (`skytt.py haven`, VK1): världens hav och passen med epoken, botarna ja, nej, passiv, slump, stavfel, sänder och borta,
  och reglerna i `orakel.HavsOrakel` (råd som vänds eller drar åt var sitt håll, stilla, uppdraget oense, fara utan råd …). Kör den
  efter en ändring av råden, uppdragen eller haven (`matning_ci.py haven`, ~3 min i Actions); `provkorare.yml` kör den på pull
  requests som rör `sim/` och fullt varje natt. Ett rättat fynd: stryk raden i `skytt.KNOWN`. `uppdrag=<slag>` jämför förlusterna med
  uppdraget och utan, `mot=<commit>` spelar en äldre commit med dagens regler.
- **Övergångarna mitt i ett uppdrag** (ST7, `overgangar.py`): `skytt.py haven övergång=alla uppdrag=<slag>` låter kaptenen gå till hytten, logga ut
  eller låta båten vila, eller sparar och läser in havet, när uppdraget just kommit, när ett råd väntar på svar, vid platsen och när staben ska svara.
  Kör det efter en ändring av vilan, inloggningen, sparandet, starpoms överlämning eller ett uppdrag. **Ett nytt slag av uppdrag skrivs in i
  `overgangar.UPPDRAG`**; `tests/test_overgangar.py` faller annars. Natten kör alla övergångar i alla skeden, med dagens nummer på året
  som frö. Ett uppdrag där ingen övergång gick att pröva är rött, och likaså om havets klocka stannar (`havet_står`).
- **Före en utläggning** (ST6, `jamforelse.py`): kandidaten jämförs med den utlagda versionen på samma spel, för hand än så länge och aldrig
  samtidigt med slutprovet. Rött (felkod 1) är bara det kandidaten gör värre: ett slags larm som inte fanns, en ny fara utan råd, eller
  tydligt fler, fler förlorade båtar, spel som slutar i förtid eller tydligt oftare med ett annat utfall och övergångar som inte längre prövas. Utfallen skrivs alltid ut. De kända fynden och det som ryms i den vanliga variationen skrivs ut men stoppar inget. `pages.yml` väntar inte på den.

  ```bash
  PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven läge=snabbt frön=1-4 ut=ut/ny.json
  ```

  ```bash
  PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven läge=snabbt frön=1-4 mot=origin/main ut=ut/ute.json
  ```

  ```bash
  uv run python kalibrering/skytt.py haven ihop ut/ny.json ute=ut/ute.json
  ```

  I Actions är det två körningar av `matning_ci.py haven` med samma argument, den ena med `mot=origin/main`; `ihop` tar rapporternas `alla.json`.
  Skriv `frön=` i båda: `läge=fullt mot=…` utan frön vägrar, för övergångarna tar annars dagens nummer.
- **Mätdatabasen** (MD1, `kalibrering/databas.py`, kommandona i `kalibrering/README.md`): varje havsmätning läggs in av sig själv i huvudmappens
  `.matning/matdatabas.sqlite3`. Den svarar på när ett larm först syntes, förlusterna per hav och version och vad som skiljer två versioner.
  Finns den utlagda versionen där, från samma ställe, med samma spel, längd och regler, ersätter `databas.py skriv <version> ut/ute.json som=ut/ny.json`
  den andra mätningen ovan. Är `orakel.py` ändrad sedan dess: mät om med `mot=`. Kör `databas.py natt` minst vart tredje dygn, annars är nattens delar borta.
