# Utredning: flerspel via en Hetzner-server (2026-12-16)

> Fortsättning: en bestående gemensam värld i stället för scenarier, `docs/historik/VARLDEN.md`.
>
> **Avgjord och byggd** som väg B med en värld i stället för matcher: servern äger spelet (`server/`, `docs/SERVER.md`), klienten är en egen i
> TypeScript (`web/client/`) och inte Pyodide mot servern, och snittet är `sim/protocol.py`, `sim/remote.py`, `sim/wire.py` och `sim/net.py`.
> § 1 beskriver koden före det. § 4 om vad servern sparar gäller.

Frågan: kan K-114 spelas av flera samtidigt, med en server hos Hetzner? Svaret: ja, tekniskt är det
rimligt och billigt, men det finns tre ganska olika saker som kallas flerspel, och de kostar mycket
olika. Den här utredningen ändrar ingen kod; den beskriver vad som finns, vad som krävs och ett förslag
till ordning. Inget ska byggas innan kaptenen sagt ja till en väg.

## 1. Vad koden har i dag

- **Spelet är redan en server i miniatyr.** `Game` är en samordnare med ett smalt gränssnitt:
  `command(text, by=…)`, `tick()`, `status()`, vyerna (`chart()`, `profile()`, `sonar()`, `systems()`,
  `overview()`) och händelsebussen. Vyerna är färdiga dataklasser som byggs en gång per läge och bara
  läses. Det är precis det snitt en server behöver: ordrar in, ögonblicksbilder och rapporter ut.
- **Gränssnittet når lite förbi det snittet.** Det `ui/` läser ur `Game` (räknat 2026-12-16): `status`,
  `clock_str`, vyerna, `secret_order`, `over`, `time_scale`, `now`, `command`, uppvärmningen
  (`warm_up`, `warm_up_steps`, `warmup_pending`), bussen (`ReportDelivered`, `SoundHeard`,
  `OwnSoundMade`, `TimeScaleChanged`, `GameEnded`) och fyra ställen i kunskapen
  (`knowledge.bridge`, `knowledge.periscope`, `knowledge.periscope_blocked`, `knowledge.tracks` för
  bakgrundsljudet). Ett ställe går rakt in i sanningen: `ui/app.py` läser `game.world.own.state` för
  välkomstraden. Allt detta är ~25 namn; en fjärrproxy behöver bara dem.
- **Världen har exakt en egen ubåt.** `World.own` är ett fält, akustiken räknar till den
  (`tl_to_own`, `background_at_own`), och `world.own`/`w.own` förekommer ~80 gånger i 51 filer i `sim/`
  (jagaren, helikoptern, B-36, torpederna, målen, kollisionerna …). `Game` äger sin `World`.
- **Tiden är gemensam.** Tidskomprimeringen (`TIME_SCALES` 1–60) och kaptenens sömn i hytten
  (snabbspolat tills han väcks) gäller hela världen. Det fungerar bara så länge en människa bestämmer.
- **Två fönster fanns (2026-12-16; båda borta efter bytet M8, den gamla webben i 8.3 och `fonster.py` i 8.5):** `fonster.py` kör spelet genom `textual-serve` (spelet i en process per
  anslutning, skärmen strömmas till en webbterminal) och webbversionen kör `sim/` + `ui/` i
  webbläsaren med Pyodide. Ljud och tal i webbversionen spelas i webbläsaren (`web_audio.py`,
  `WebSpeech`); i `fonster.py` spelas de av spelprocessen.
- **Ett spel är lätt.** Mätt på användarens Mac (M-serien), 1 800 tick: kuba ~1,0 ms/tick, konvoj ~0,7,
  krig ~1,9 (de första minuterna, med `tracemalloc` på; utan ~0,2 ms). Fem samtidiga krigspatruller tog
  någon enstaka MB extra minne. Även med 60× komprimering och en långsammare molnkärna (räkna 3–4×)
  ryms tiotals spel på en kärna.

## 2. Tre sorters flerspel

### A. Delad båt (samarbete, samma `Game`)
Flera personer ombord på K-114: en kapten och en eller flera som ser vyerna (sonar, sjökort, ubåten)
och kan ge order, t.ex. som starpom (`command(..., by="starpom")` finns redan).

- **Kod:** ingen ändring i `sim/` utom kanske vem som får ge vilka order och vem som får styra tiden.
  Kunskapen är redan gemensam för båten, och sanning/kunskap hålls isär som förut.
- **Spelvärde: svagt.** Spelets idé är att besättningen räknar och föreslår och att kaptenen säger ja
  eller nej (princip 1 och 5). En andra människa har lite att göra: de kan titta, tycka och skriva order,
  men inte ta över en station utan att man bryter principen att spelaren aldrig räknar själv. Det liknar
  också det avslagna "besättningen som människor" och riktlinjen att spelaren inte ska få fler system att
  sköta. Det duger som "titta på när någon spelar" och som sällskapsspel framför samma skärm på distans.

### B. Ubåt mot ubåt / mot jagare (tävlan, flera egna fartyg i samma `World`)
Två spelare i samma hav: K-114 mot en annan sovjetisk eller amerikansk ubåt (duellen, `duell`, med en
människa i stället för `FoxtrotAI`/Mk 37-ubåten), eller två båtar i samma konvojanfall (en vargflock,
där B-36 i dag är AI).

- **Spelvärde: starkt.** En människa som lyssnar tillbaka är det enda motståndet som inte går att lära
  sig utantill. Duellscenariot är redan byggt för det.
- **Kod: stor ändring i sanningslagret.**
  - `World.own` blir en lista egna båtar; varje akustikfunktion "till egen" tar mottagaren som argument.
    Det rör ~80 ställen, och kalibreringen (`kontroll.py`, baslinjen) visar om spelet ändrats.
  - Världen tickar en gång, sedan tickar varje båts `Game` (stationer, kunskap, rapportkö). `Game` slutar
    äga världen; en ny tunn `Match` (eller `Sea`) äger den och båtarna.
  - Mot en människa i en amerikansk ubåt behöver den sidan sin egen besättning: samma stationer, men
    fraser, klassning och vapen för den sidan. Två sovjetiska båtar (vargflock eller övningsduell) slipper
    det och är därför den billigare vägen in.
  - Den andra spelarens båt måste vara en riktig källa för sonar (ljud, transienter, ping), torpedmål och
    kollisioner. `Vessel` och `OwnShip` delar redan mycket, men `OwnShip` har system (reaktor, trim,
    skador) som fiendefartyg saknar.
  - Målen (`goals.py`) och slutet (`World._check_outcome`) blir per båt: en sänkt båt är slut för den
    spelaren, inte för världen.
- **Tiden:** ingen tidskomprimering, eller bara när alla ber om den (lägsta av spelarnas val), och ingen
  sömn i hytten. Det ändrar spelets rytm: ett konvojanfall i realtid tar en timme eller mer.

### C. Löst kopplade spel (samma kväll, var sin värld)
Var och en spelar sitt eget spel; servern förmedlar sådant som ändå går över radio: stabens telegram,
rapporter, gemensam topplista per frö. Kräver nästan ingen kod, men är knappt flerspel. Topplista går
emot det strukna "tjänsteblad" (spelade uppdrag sparade mellan körningar) och nämns bara för fullhets skull.

## 3. Teknik: hur servern och klienterna hänger ihop

### Servern äger spelet, klienterna ritar (rekommenderat)
- På Hetzner kör en Python-process (`uv`, asyncio; `aiohttp` finns redan med `textual-serve`, annars
  `websockets`) som håller `Game`/`Match` och tickar i realtid med 1 s steg (princip 6 behålls; slumpen
  är fortfarande seedad per station).
- Klienten skickar ordrar (text, som i dag) och får per tick: `StatusSnapshot`, de vyer som ändrats
  (versionen finns redan i `Game._version` och vyernas cache), levererade rapporter (`Report` med
  `type`, `data`, färdig text och `speech`) och ljudhändelserna. Det serialiseras som JSON eller msgpack;
  några kB per sekund och spelare.
- I klienten ersätter en `RemoteGame` den lokala `Game` med samma ~25 namn som `ui/` använder. `ui/`
  ändras då nästan inte: först flyttas läckan i `ui/app.py` (`world.own.state`) till `status()`, och
  de fyra kunskapsfälten skickas med i ögonblicksbilden.
- **Webbklienten är den naturliga klienten.** GitHub Pages-sidan finns redan; den laddar Pyodide och
  `ui/` och kan öppna en `wss://`-anslutning till servern (Pyodide når webbläsarens `WebSocket` via
  `js`). Ljud och tal stannar i webbläsaren som i dag. Terminalklienten (`main.py --server …`) blir
  samma `RemoteGame` över en vanlig websocket.
- **Sanning och kunskap:** servern får aldrig skicka sanning till klienten. Ögonblicksbilderna byggs
  redan ur kunskap och egna instrument, så det följer av designen, men protokollet behöver ett test i
  stil med `test_import_boundaries.py` (inga sanningens id:n, `DD1`, `T1`, i något som skickas).

### Varför inte textual-serve rakt av
`textual-serve` startar en ny spelprocess per anslutning och strömmar terminalen. Det ger webbspel på en
server, men inte flerspel: processerna delar ingen värld. Ljudet skulle spelas på servern, inte hos
spelaren. Det går att låta varje sådan process ansluta till en gemensam spelprocess, men då är det
samma `RemoteGame` som ovan med en tyngre klient (en Python-process och ~50–100 MB per spelare på
servern). Webbklienten är billigare och har redan ljudet.

### Fördröjning
Spelet är 1 tick per sekund och ordrar är text; 20–80 ms till Falkenstein, Nürnberg eller Helsingfors
märks inte. Under 60× komprimering skickar servern bara det senaste läget per bildruta, inte varje tick.

## 4. Hetzner

- **Storlek:** en minsta molnserver räcker gott (2 vCPU, 2–4 GB). Priserna har höjts två gånger 2026:
  CAX11 (ARM, 2 vCPU, 4 GB) 5,99 €/mån och CX23 5,49 €/mån för nya beställningar från 15 juni 2026, exkl.
  moms och IPv4-adress. De billigaste planerna har periodvis inte gått att beställa (hösten 2026); en
  CPX-plan kostar mer men finns. Kontrollera på hetzner.com innan beställning.
- **Uppsättning:** Debian eller Ubuntu, `uv sync`, en `systemd`-tjänst för spelservern, Caddy framför som
  gör TLS med Let's Encrypt (en egen domän eller underdomän behövs för `wss://` från GitHub Pages),
  brandvägg med bara 22/80/443 öppna, automatiska säkerhetsuppdateringar.
- **Driftsättning:** en GitHub Actions-körning som vid push till main gör `ssh` + `git pull` + omstart,
  med en nyckel som bara får göra det. Klienten och servern måste ha samma protokollversion; sidan och
  servern bör därför byggas från samma commit och klienten säga ifrån vid fel version.
- **Rum:** inget konto. Den som startar ett spel får en kort rumskod (t.ex. "KVADRAT-7-412") att ge till
  den andra; servern tar bort rum som stått tomma i 10 min. Begränsa antalet rum och ordrar per sekund per
  anslutning, och kontrollera `Origin`. Inga namn och ingen e-post sparas.
  Det servern sparar (SP1, 2026-12-23; detaljerna i `docs/SERVER.md` § 3): båten, knuten till spelarnyckelns SHA-256; orderna så
  länge en kopia av havet kan behöva spelas upp (oftast ett halvt dygn, i ett hav som går högst 30 dygn), utan text som inte är en order;
  de 80 första tecknen av `fel`; och händelseloggen i 30 dygn (nyckelns och nätadressens hash, aldrig dem själva). Arkiverade
  världar har ingen av texterna.
- **Pengar och tid:** ~6–8 €/mån med moms och IPv4. Det verkliga priset är underhållet: en publik server
  ska uppdateras och vaktas, och repot är offentligt.

## 5. Förslag till ordning

Varje steg står för sig och committas för sig; inget av dem ändrar spelet för den som spelar ensam.

1. **Snittet (utan nät).** *Byggt 2026-12-17: `sim/protocol.py`, `sim/wire.py`, `sim/remote.py`, `docs/ANDRINGAR.md`.* Gör det `ui/` läser till ett uttalat protokoll (`GameView`), flytta läckan i
   `ui/app.py` till `status()` och kunskapsfälten in i ögonblicksbilden. Ett test som kör gränssnittet
   (`run_test`) mot en `RemoteGame` som går genom JSON i samma process. Fingeravtrycket ska vara oförändrat.
2. **En båt var lokalt** *(byggt 2026-12-17 i stället för delad båt: `server.py`, `sim/net.py`, `main.py --anslut`,
   övningsduellen).* **Delad båt lokalt.** Spelservern i Python, två terminaler på samma Mac mot `localhost`; en kapten,
   en starpom. Kaptenen styr tiden. Här syns om samarbete är roligt nog att gå vidare med.
3. **Webbklienten och Hetzner.** `wss://` från GitHub Pages-sidan, rumskod, Caddy, systemd, driftsättning.
4. **Flera egna båtar (eget beslut; fördjupat i `docs/historik/FLERA_UBATAR.md`).** `World.own` → båtarna, `Match` som äger världen, mål per båt, en
   duell mellan två sovjetiska båtar (övningsduell i Barents hav, eller vargflock mot konvojen). Störst
   ändring och kalibrering; föreslå strukturen och invänta ok innan det börjar.

Steg 1 är värt att göra även om flerspel aldrig blir av: det skärper gränsen mellan spel och gränssnitt.
Det som avgör om resten lönar sig är om B (en människa som motståndare) är det som lockar; A ensamt ger
lite, och C är inte flerspel.

## Källor (priser)
- Hetzner, prisjusteringen: https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/
- Bitdoze, Hetzner Cloud-priser och tillgång 2026: https://www.bitdoze.com/hetzner-cloud-cost-optimized-plans/
