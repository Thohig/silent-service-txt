# K-114 på den gemensamma servern hos Hetzner

Skrevs som ett förslag 2026-12-17 och är byggt: servern är ute sedan samma dag, och världen spelas på den. § 0–2, 4, 6 och 7 har kvar
förslagets skäl och ordning; § 3 och 5 beskriver servern som den är.

## Så hänger det ihop

```
webbläsaren ──wss──▶ Caddy ──▶ lobbyn (server/app.py, 127.0.0.1:8802)
                                 ├─ rummen med kod (sim/net.py Room), i lobbyns egen process
                                 └─ stdin/stdout ──▶ en process per öppet hav eller pass (server/omrade.py)
                                                       └─ Room ▶ Sea ▶ World och ett Game per båt (sim/)
```

- **Klienten** skickar order som text och får sändningar (`Seat.push`): händelserna, läget och vyerna som ändrats. Vad som går in och ut står
  överst i `server/app.py` (vägarna, första meddelandet) och `sim/net.py`; objekten som JSON i `sim/wire.py`, protokollets nummer i `sim/remote.py`
  (`PROTOCOL`). Har kaptenen valt engelska (`sprak` i första meddelandet) görs texten om vid hans plats (`Seat.speak`, `sim/en/`).
- **Lobbyn** äger det som är gemensamt: förbindelserna, gränserna, spärrarna, båtarna på väg och världens läge. **Havets process** äger havet, dess
  sparfil och dess händelselogg. Haven talar aldrig med varandra, bara med lobbyn: en JSON-rad per order ned, en ram per svar upp (`read_frame`;
  sorternas betydelse står överst i `server/omrade.py`).

| Fil i `server/` | Vad |
|---|---|
| `app.py`, `lobby.py` | websocketen, inträdet, överfarten mellan processerna, hälsan; rummen med kod |
| `omrade.py` | havet i sin process (`Area`), och lobbyns sida av den (`AreaProcess`, `Areas`) |
| `sparande.py` | sparfilen, kopiorna, arkivet, minnet av ett hav som faller |
| `varldslaget.py` | världens nummer, datum och läge, och kaptensnumren |
| `intradet.py`, `nybat.py`, `overfarter.py`, `overgivna.py`, `hamnen.py` | vilket hav, båten efter slutet, båtarna på väg, tagna platser, hamnen som stängde |
| `berattelser.py` | patrullen dag för dag bredvid beskedet, åt den som var borta när båten slutade (LB4) |
| `inbjudan.py` | koden till en kamrat, platsen som hålls och när de två möts (BK1) |
| `forbindelse.py`, `utskick.py` | numrerade sändningar och sena order; sändkön |
| `spelare.py`, `granser.py`, `sparrar.py`, `hemkallade.py`, `omplacering.py` | spelarnyckeln; gränserna, spärrarna och reglerna mot sabotage |
| `medbatar.py` | hur många medbåtar som är ute, och lasten |
| `handelser.py`, `statistik.py`, `dotid.py`, `admin.py` | händelseloggen, siffrorna ur den, `k114-admin` |
| `felplats.py` | var i koden ett fel uppstod, utan dess text |
| `last.py` | lasten per hav: processorn, minnet och sparandet |

I datamappen (`$STATE_DIRECTORY`): `omraden/` (per hav `<nyckel>.json.gz`, `.lage.json` som lobbyn och menyn läser utan att öppna havet, och
`.fall.json`; `kopior/`, `fel/`, `arkiv/`), `varldslaget.json`, `overfarter.json`, `overgivna.json`, `berattelse-<besked>.xz`, `slut.json`, `hemkallade.json`, `hamnen.json`,
`turordning.json` (ett tal per hav, `intradet.Turns`), `sparrar.json`, `salt`, `logg/`, `lobby.lock`, `admin.sock` och `fore-varlden/`.

Förslaget utgick från serverrepot `thohig-server-hetzner` (läst 2026-12-17:
`README.md`, `docs/gemensam-server.md`, `caddy/`, `trafik/`) och från det som finns här: `sim/net.py`,
`server.py` (nu `python -m server --tcp`), `sim/remote.py` och rummet `duell-ovning`. **Ubåtssim** på servern är ett annat spel (repot
`ubatssim`, TypeScript) med port 8801 och vägen `/ubatssim*`; K-114 delar ingenting med det.

## 0. Webben är spelet, terminalen är verkstaden (beslut 2026-12-17, byggt med bytet M8 2026-12-20)

Användaren satsar framgent bara på webben (GitHub Pages) med servern hos Hetzner. Terminalversionen
avvecklas för spelarna men finns kvar för utvecklingen. *Byggt i M8* (`docs/BYTET.md`, väg A): klienten
(`web/client/`) är startsidan och spelet, Textual i Pyodide är borta från webben (8.3), och README och Spela leder
bara till klienten (8.4).

- `ui/` (Textual) är verkstaden: `uv run main.py` är det snabbaste sättet att prova en ändring i `sim/`, och
  testerna (`run_test`) och botarna behöver den. Den underhålls inte som egen produkt och är fryst (planens
  beslut 6): inga funktioner som bara finns i terminalen. `fonster.py` och `ikon/bygg-app.sh` är borta sedan 8.5;
  talet med `say` står kvar (BYTET beslut 5), eftersom Radio Moskvas inspelningar görs med det.
- `python -m server --tcp` och `--anslut` (TCP på samma dator) är verktyg för att prova servern lokalt och för botarna,
  inte en väg för spelare.
- README och Spela leder bara till webben; att ladda ner och köra med `uv` står under "Utveckling", inte som
  reserv.

## 1. Vad servern kräver av ett nytt spel

Ur `docs/gemensam-server.md` (Gemensamma regler, Att lägga till fler spel):

| Krav | K-114 |
|---|---|
| Ledig port på 127.0.0.1, skriven i portlistan först | **8802** (8800 är reserverad för närvaron, 8801 Ubåtssim) |
| En väg i Caddy, lagd bakom spelets egen väg | **`/k114*`**: `/k114` (websocket) och `/k114/halsa` |
| Tjänst i systemd: `DynamicUser`, `MemoryMax`, `CPUQuota` < 200 %, `IPAccounting=yes`, skydden | tjänsten `k114`, 1,5 GB (kaptenens beslut 2026-12-23, för de spelade passen; förut 1 GB; läggs in för hand med `installera.sh`, § 5) och 150 % (sedan 2026-12-22, förut 100 %; § 6) |
| `Origin` bara `https://thohig.github.io`; `X-Forwarded-For` bara från 127.0.0.1 | i servern |
| Gränser per IP-adress (förbindelser, nya rum per timme), IPv6 per /64 | i servern |
| Inga konton, slumpade namn, ingen fritext mellan främlingar | båtarna heter K-114/K-119 i övningsduellen och B-59, B-130, B-4 … i världen; ordern går bara till den egna båten, ingen chatt |
| Hälsoadress som visar om någon spelar | `/k114/halsa` → `{"rum": n, "spelare": n, …}` (botar räknas inte); `tillstand` och `las` säger om servern sparar, `proto` protokollet (U2, § 5) |
| Sparar inget utan tak | rummen med kod finns bara i minnet; världen sparas med tak för kopior, arkiv och logg (§ 3) |
| `installera.sh` som går att köra igen och inte rör Caddy eller `ufw` | `deploy/installera.sh` här |
| Utläggningsnyckel med tvingat kommando, förra versionen tillbaka om den nya inte svarar | `k114-deploy`, `k114-byt` (som Ubåtssims: byter när `"alla_rum": 0`) |
| Hemligheter i spelets repo | `K114_SSH_HOST`, `K114_SSH_KEY`, `K114_SSH_KNOWN_HOSTS`; serverns namn `K114_SERVER` är en **variabel** (Settings › Secrets and variables › Actions › Variables), bara `<namn>.sslip.io` |

**I serverrepot** (det enda som ändras där, av dig eller mig på din order): porten i portlistan,
`handle /k114*` i `caddy/Caddyfile` och kopian i `cloud-init.yaml`, `k114` i `TJANSTER` (`trafik/servertrafik`,
`trafik/installera.sh`), hälsoadressen i `tyst()` (`caddy/installera.sh`), tabellerna. Det kräver **en**
omladdning av Caddy, med `caddy/installera.sh` när ingen spelar, och kan göras långt före resten.

**Python på servern:** `cloud-init.yaml` ger bara Node. K-114:s `installera.sh` lägger `uv` och en egen
Python 3.12 med numpy under `/opt/k114/utlagg` (spelets egna filer; serverns grund rörs inte). Servern behöver inte
Textual: bara `sim/` och `server/`, med `websockets` som enda nya beroende (extra `server` i `pyproject.toml`).

## 2. Klockan går på servern *(byggt 2026-12-17)*

Förut drev klienten tiden: varje `tick()` var en fråga, och havet gick när alla bett om nästa sekund. Över
nätet blir det en tur och retur per spelsekund och klient, och i webbläsaren går det inte alls att vänta på
svaret (ingen blockerande websocket i Pyodide). Därför:

- **Rummet äger klockan.** En asyncio-uppgift per rum stegar havet i den lägsta takten någon kapten valt
  (`tid 1`/`tid 8` …, `TimeScaleChanged`), och skickar efter varje steg det som hänt till varje båt:
  händelserna (`ReportDelivered`, `SoundHeard` …) och ögonblicksbilden (`status`, version).
- **Klienten frågar inte, den får.** `RemoteGame` får ett läge där transporten är asynkron: order och
  vyfrågor går iväg utan att vänta, svaren och det som skickas läggs i cachen, och gränssnittet läser
  alltid den senaste (`chart`, `sonar` … begärs när versionen ändrats, och vyn ritas om när svaret kommer).
  `tick()` gör ingenting hos klienten.
- **Vyerna skickas bara när de ändrats**, och sjökortets fasta del (botten, kusten, Clydes rutnät ~0,7 MB)
  bara en gång per anslutning; i världens områden alls inte när klienten hämtat den som en fil från Pages (7.5,
  `sim/chartfile.py`).
- Det lokala `python -m server --tcp` med `--anslut` (TCP) får samma klocka, så att terminalen och webben spelar likadant.

## 3. Rum och koder

- **Ett rum** är ett hav (`sim.sea.open_room`) med en båt per spelare. Rummen med kod bor i lobbyns process (asyncio),
  inte en process per rum: Python med numpy är ~50 MB per process. Världens hav har däremot en var (nedan).
- **Starta:** menyn ger en kod på fyra bokstäver (utan förväxlingsbara tecken). **Gå med:** skriv koden.
  Ingen öppen lista över rum till att börja med (den kräver slumpade namn och skydd mot spam).
- **Gränser:** högst 3 förbindelser och 6 nya rum i timmen per IP-adress, högst 20 rum totalt, ett rum
  utan spelare stängs efter 10 min, ett rum stängs efter 3 timmar.
- **Tappad anslutning:** båten väntar (havet står) i 2 min; sedan tar **starpom** befälet med spelets egen
  överlämning (`starpom har befälet`, `stations/starpom.py`: håller orderna, beslutar inom sitt mandat, skjuter
  aldrig, kallar kaptenen vid fara) tills kaptenen ansluter igen med koden och platsens nyckel (i hälsningen;
  webbläsaren sparar den i `localStorage`), och då `jag har befälet`. Ingen kapten ansluten på 10 min: rummet
  stängs.
- *Byggt 2026-12-17:* `server/lobby.py` (koderna, gränserna, stängningen, hälsan), `server/app.py` (websocket,
  `Origin`, `X-Forwarded-For` bara från 127.0.0.1, högst 40 meddelanden på 10 s och 4 kB per meddelande; sedan A1
  gränserna nedan, och klientens egen hink, 15 i en följd och 5 i sekunden, är strängare än serverns),
  `sim/net.py` (platsens nyckel, frånvaron, starpom, `seats` i läget). Starta med `uv run python -m server`
  (`--alla-origin` på den egna datorn); `--tcp` är den lokala TCP-servern som förut var `server.py`.

### Världens områden (M5.1, 2026-12-20)

Världen (`docs/historik/VARLDEN.md` § 10) har ingen kod: `{"op": "enter", "area": "karibien", "player": …}` går in i området
(`server/omrade.py` `WORLD_AREAS`: `karibien`, `clyde`, `nord3`, `norska`). Havet i `area` är en önskan: på den riktiga servern väljer alltid staben (UT9, *Staben väljer havet* nedan).

**En båt i världen åt gången** (H2, 2026-12-21; frågan om att lämna båten ställs sedan UT9 bara med `--valj-hav` och till den som har två båtar från före H2). Har nyckeln en båt i ett annat hav, eller på väg till ett, svarar lobbyn
`{"error": "ni har redan en båt i …", "har": {"omrade", "bat", "pavag"}}`; klienten frågar spelaren en gång och går in igen
med `"lamna": ["<området>"]`. Har han båtar i flera hav (från före H2) frågas han om en i taget, och listan växer. Lobbyn håller ett lås per ägare (`_chooses`), frågar varje annat hav (`Areas.boat_of`: läget bredvid
sparfilen har `owners`, eller processen med `har`; `owners` går aldrig ut i `/k114/omraden`), låter spelaren in i det nya
havet och tar först sedan bort den gamla båten (`Area.give_up`, processens `lamna`; händelsen `lamnad` i loggen). Är det nya
havet fullt har han alltså båten kvar. Platsen får genast en ny ledig båt, och en annan flik med den lämnade båten stängs.
Är hans båt på väg till det nya havet lämnas de andra när området tagit emot den (`_leaving`, `_crossed`). Väljer han havet
båten är på väg från frågas han också; bara en återanslutning (`"igen": true`, efter ett avbrott) följer med till båtens mål.
Svarar ett hav inte får spelaren ett nej ("servern hann inte svara"), aldrig två båtar.

**Erbjudandena:** `"erbjud": ["första uppdraget", "rundtur", "manöverprov"]` i `enter` är det starpom inte erbjudit spelaren förut (ordningen
väljer servern: `HarborOfficer.OFFERS`, under isen `OFFERS_ICE`). Klienten
minns det (`k114.erbjudet`); utan fältet (en äldre sida, en bot) erbjuds inget.

**Hamnen är verkstad** (H2): `kola` går bara att öppna när `K114_HAMNEN=1` är satt, på den egna datorn:
`K114_HAMNEN=1 uv run python -m server --alla-origin`, och `?utveckling=1&server=ws://127.0.0.1:8802`. Sätt den aldrig på
servern. Startar lobbyn utan den och datamappen har en hamn från förr stängs den en gång (`server/hamnen.py`): båtar som
lämnat fjorden går till `overfarter.json`, ägarna till dem vid kajen skrivs i `hamnen.json` (0600, bara nyckelns SHA-256) och
får veta varför i sin nästa hälsning (`epoch_end: "hamnen"`), och filen läggs i arkivet. En klientsida från före H2 som frågar
efter `kola` får "det finns inget sådant område: hamnen är stängd. Ladda om sidan och gå in i världen" och försöker
inte igen; går den in i ett annat hav fungerar den som förut, utan erbjudanden, men frågan om båten blir ett fel i texten.

**Överfarten** (7.7, `server/overfarter.py`): en båt med utfallet `transferred` packas av områdets process, sparas i dess
fil (`posts`) och går till lobbyn i ramen `f`. Lobbyn skriver den i `overfarter.json` (0600; ägaren bara som nyckelns
SHA-256), svarar `kvitto`, och säger `{"overfart": …}` till klienten, som går in i nästa område och väntar i lobbyn tills
resan är slut (60 s + 5 s per dygn, högst 120). Då skickas `enter` med packningen, och målets process sparar havet med
båten innan den kvitterar (ramen `k`). Fullt: ramen `w`, nytt försök var 10:e sekund. Numret gör att en överfart som
skickas två gånger aldrig ger två båtar, och ett känt nummer kvitteras också när båten är borta. Går spelaren in i området
han lämnat medan båten är på väg gäller resan, utom när båten väntar på en plats i ett fullt område (`full` i filen): då
säger meddelandet `lamnas: true`, menyn har raden "Lämna B-59", och med
`"area": "staben", "lamna": ["<målet>"]` ger staben honom en ny båt i ett annat hav.

**De spelade passen** (V4, `sim/overfart.py` `PASS_AREAS`): Björnöpassagen (`bjorno`) och Färö-Islandspassagen (`giuk`) är områden med
egen process och egen fil, men inga hav att välja. Därför finns två listor:

| Lista | Var |
|---|---|
| `omrade.all_areas()`: haven och passen | `Area`, `Areas.enter`, `boat_of`, `_elsewhere`, `restart`, `k114-admin`, världens läge, sparprovet |
| `omrade.world_areas()`: haven | `/k114/omraden`, menyn, omplaceringens mål, provet efter utläggningen |

- **Platser:** `boats_of(key)`, fyra i ett pass och åtta i haven. In kommer bara en båt med en överfart eller den som redan har sin båt där;
  andra får "det finns inget sådant område att börja i …" (`NOT_HERE`, som klienten inte försöker igen på).
- **Fullt, eller för lite minne** (tjänsten under 1 GB, `Areas.plays`): lobbyn räknar ut passet på samma nummer (`Crossings.past`) och båten
  går direkt till nästa hav. Kaptenen är kvar i hytten. En frånvarande kaptens plats tas aldrig i ett pass (`Area._arrive`).
- **Slutar båten medan kaptenen är borta** får lobbyn det i ramen `t` med `slut` (`Area._lost_away`), och klienten säger det en gång (`borta.slut`).
- **Dör processen före kvittensen** av en avfärd står båten kvar i lägets `pa_vag`; `Areas.boat_of(…, known)` hoppar över den när lobbyn har numret.
- **När sista båten lämnat passet kastas det:** nästa gång det öppnas byggs ett nytt på världens datum, med samma kort och ny trafik
  (`Area._behind`). Numren på överfarterna följer med, så att ingen båt kommer in två gånger. Ligger en båt kvar finns passet kvar, och ligger det
  efter byggs det om som ett hav (V2) med båten vid kanten den kom in vid.
- **Klienten** visar "Fortsätt i Björnöpassagen" när spelarens båt är där (`meny.passen` i `ord.json`). En äldre klientsida har inte raden, men väljer
  spelaren ett hav svarar servern att båten är i passet, och frågan om att lämna den leder dit.

Lobbyn startar en process per område (`server/omrade.py`, `python -m server.omrade NYCKEL FIL FRÖ`) när den första
båten går in, och ber den spara och stänga när den sista gått; ett område utan båtar är bara en fil i
`$STATE_DIRECTORY/omraden/` (`StateDirectory=k114`). Lobbyn och processen talar över processens stdin (en JSON-rad per
order: `enter`, `msg`, `leave`, `close`) och stdout (ramar: `"<anslutning> <sort> <längd>\n"` och texten). Processen
sparar också vid SIGTERM (systemd skickar det till hela tjänsten), när lobbyn försvinner, när en kapten går och var
5:e spelminut (högst var 30:e sekund), så att en process som dödas (`MemoryMax`, `TimeoutStopSec`) bara förlorar det
senaste. Ett meddelande som inte går att läsa stänger bara den anslutningen, och en rad från lobbyn som inte går att
läsa hoppas över. Hälsningens `seed` är aldrig havets frö (det bygger kalendern och konvojerna) utan ett eget nummer
för telegrammet. Processerna räknas in i
tjänstens `MemoryMax` och `CPUQuota`. På Macen (5.6, `kalibrering/omraden_last.py`, servern startad lokalt, tid 10,
6 h): ett område med 8 båtar 151 MB och ~⅓ kärna, två med 4 var 95 och 102 MB och lika mycket processor, lobbyn 29–49
MB; att öppna ett område med 8 båtar efter 6 h tar ~215 MB (hela filen läses innan havet byggs). Området sparas i bitar
(`Area.state_parts`, ett objekt i taget, packat medan det skrivs): som dict tog sparandet halva processens minne. Sonarrummets ljud (`HeardEvent`, `HeardMark`) packas som kolumner
(`sim/ljudminnet.py`): de var fyra femtedelar av delarna i filen, och sparandet av ett hav med 8 båtar efter 4 h krig gick från 2,2 till 0,6 s. Mäts
på servern i steget efter 5.6.

**Spelaren och båten** (M5.2, `server/spelare.py`): ingen inloggning. Webbläsaren skapar en anonym nyckel (128
slumpade bitar), sparar den i `localStorage` (`k114.spelare`, en per server) innan den första gången går in, och går
alltid in med den (`"player"`). Servern skapar aldrig nyckeln: utan en (eller med något som inte ser ut som en) svarar
den "ingen spelarnyckel: ladda om sidan". Båten hör till nyckeln: samma båt tillbaka, och ingen annan nyckel får den;
en spelare utan båt får en båt som ingen äger, i ett fullt område en övergiven (nedan), annars "området är fullt". Sparfilen har nyckelns SHA-256 och när
båten senast hade sin kapten, inga adresser eller namn, och av det kaptenen skriver bara det uppspelningen behöver
(Spelarnas text, nedan).

**Spelarnas text** (SP1, 2026-12-23): det en kapten skriver sparas bara så länge havets uppspelning behöver det.

- **Orderna** står i rummets journal så länge en kopia finns att spela upp dem från: när området sparas stryks texten i order äldre än
  den äldsta kopian (`Area._forget_text`, `Store.oldest_start`; raden står kvar utan text). Med tolv kopior, högst en i timmen, är det
  oftast ett halvt dygn. Huvudfilens order går högst 15 dygn bak (`sparande.COPY_TEXT_S`), så ett hav som går har aldrig order äldre än
  30 dygn, inte heller i kopiorna (nedan). Ett hav som ingen öppnar sparas inte om: dess text står kvar
  tills någon går in eller världen börjar om.
- **Text som inte är en order** sparas inte: den står som "…" (`CommandRegistry.readable`). "…" får samma svar av besättningen ("Kapten?"), så
  uppspelningen ger samma rapporter; bara citatet i "förstod inte «…»" på en rad med flera order skiljer. Fria ord som en order inte
  känner blir också "…" ("begär …", "förslag …", "ladda tub 7 …"): svaret är detsamma. En felskrivning nära en order ("kusr 090") står kvar,
  och likaså platsen i `kurs mot <plats>`: vilka platser som finns vet bara havet.
- **`fel`-texten** sparas till de 80 första tecknen (`sim.net.MARK_CHARS`); en längre text från före SP1 kortas när havet öppnas.
- **Kopiorna** (`kopior/`, `fel/`) följer huvudfilen: en kopia äldre än 30 dygn tas bort när en ny tas (`sparande.TEXT_KEPT_S`), men de tre
  nyaste säkerhetskopiorna står kvar hur gamla de än är. Efter 15 dygn (`COPY_TEXT_S`) stryks ordertexten och `fel`-texten ur en kopia: havet i den går
  att öppna men inte att spela upp. En kopia av en fil som legat räknas från när filen skrevs, inte från när den kopierades.
- **Havet självt** har aldrig kaptenens egna ord. Besättningen minns en order utan dem (`Game.own_words`: frågan som väntar på svar, förslagen som getts,
  telefonordern till starpom): i `kurs mot <plats>` står platsens namn som kortet har det, och en plats ingen känner blir "…". En rapport som
  väntar på leverans kan citera kaptenen ("vi har ingen position för …", "förstod inte «…»"): citatet sparas inte (`reports.without_quote`), så startar
  servern om just då står det "den platsen" eller "…" i svaret. I övrigt går havet vidare likadant. Hav från före utläggning 8 rensas när de öppnas.
- **Båtens logg** (LB1, `sim/patrullogg.py`) har det besättningen rapporterat, aldrig kaptenens order: kvittensen ("Jest, kurs 090") säger vad som gjordes, och ett citat
  av kaptenen i en rapport stryks innan raden skrivs. Högst 400 rader per båt (450 innan den gallras). Den ligger i havets fil och följer med till arkivet, och med båten till ett annat hav: då också, packad,
  i `overfarter.json` medan båten är på väg. Aldrig i journalen. Bara båtens egen kapten får den.
- **Patrullen dag för dag** (LB4, `server/berattelser.py`) sparas när båten slutade medan kaptenen var borta, eller innan han läst slutet. Den görs ur båtens logg och har bara det
  slutrapporten visar, på svenska och engelska: rapporterna som besättningen sade dem och telegrammens text, aldrig rapporternas `data` och aldrig något kaptenen skrivit. Den går med beskedet
  genom havets fil till lobbyn, och ligger där i en egen fil, `berattelse-<beskedets nummer>.xz` (0600, omkring 15 kB med full logg, aldrig över 150 kB; numret är slumpat och säger inget om spelaren), lika länge som beskedet
  i `overgivna.json`: tills han läst det, det blivit gammalt eller ersatts av ett nyare, eller det är 500 nyare som väntar. Någon annan tidsgräns har beskedet inte. Bara båtens egen kapten får den.
  Filer utan besked tas bort när lobbyn startar. Slutar hela världen på en gång (VS1) är det likadant för alla som var borta, i alla hav: samma innehåll, samma
  fil, samma gallring, och i beskedet också varför världen slutade (`varld`). För ett stängt hav görs den först när havet öppnas i den nya världen; tills dess finns bara loggen i havets fil. Loggen
  följer sedan med havet till arkivet, som förut.
- **Signalerna** mellan kaptenerna (KM3) är åtta färdiga ord, aldrig fri text. Områdets sparfil har vilken båt som sände vilken signal till vilken
  båt, när och från vilket bestick (`World.mission["signals"]`), och vad som blinkats de senaste sekunderna (`["lamp"]`); det följer med till arkivet.
- **Paret** (BK2, `sim/paret.py`): har två kaptener valt att segla ihop sparas i havets fil vilka två båtar det är, vem som bjöd in, när det började och slutade och
  varför, vem av dem som var ny, uppdragen de haft, posterna de senast hade och numret på en inställd uppgift som båten inte hört om (`WorldTheatre.companies`), och varje båts svar till staben, ja eller nej, med tiden
  (`World.mission["coop_answers"]`, som för stabens egna gemensamma uppdrag). Båtarnas id och ord ur spelet, aldrig nyckeln, ett avtryck eller fri text. Det följer
  med havet till arkivet. Vem som sade nej och varför paret tog slut sägs aldrig till den andra.
- **Koden till en kamrat** (BK1, `server/inbjudan.py`) skrivs aldrig på disk och aldrig i någon logg. Lobbyn har i minnet: sex slumpade tecken (`secrets`, 19 möjliga var), avtrycket av
  nyckeln som hör till den som bjöd in, och när koden slutar gälla. Koden säger inget om spelaren, och båtens namn och hav slås upp när någon frågar. Den glöms när den är
  inlöst, dragen tillbaka, 30 min gammal, när någon frågar och båten inte finns längre, och när servern startar om. Länken bär koden i fragmentet (`#kamrat=…`), som webbläsaren aldrig
  skickar till GitHub Pages eller servern; klienten skickar den i websocketen när spelaren frågar vad den gäller, och tar bort den ur adressen när hen är inne.
- **Två på väg att mötas:** när koden är inlöst minns lobbyn (också bara i minnet) de två avtrycken, havet, båtens namn, om kamraten är ny, till när, och ett saltat avtryck av koden (saltet
  är slumpat när servern startar och skrivs aldrig), så att en omladdad sida får samma svar och ingen annan kod får det. Det glöms när de seglar ihop: platsen efter 10 min, de två efter
  högst 6 timmar (en överfart, eller en kapten som loggat ut). Tar det slut innan, för att kaptenen drog tillbaka inbjudan, förlorade båten eller gick till ett annat hav, minns lobbyn det tills
  kamraten fått veta det, inom samma tid. Havets process minns avtrycket och tiden så länge platsen hålls; varken de eller att en plats hålls står i havets fil eller i läget bredvid
  den. Därefter gäller bara raden om paret ovan. Journalen i havets fil får platsernas nummer (`bredvid`, `par`), havet kamraten bad om (`begaran`), och stabens ord till kamraten
  om den som bjöd in (`kamrat`: vilket av de tre färdiga orden, båtens namn och havet). Ordern och telegrammet har båtens namn. Aldrig ett avtryck, en kod eller ett skäl.
- **Den som har koden** får veta båtens namn, havet, och om kaptenen är ombord just nu. Går koden inte att använda just då sägs varför: kaptenen är på väg till ett annat hav, havet
  börjar snart om, båten finns inte längre, eller (vid ett ja) kaptenen seglar redan ihop med någon annan, aldrig vem. Om kaptenen är ombord går att fråga om så länge koden gäller, och för
  den som löst in den tills de två seglar ihop eller mötet är slut, högst 6 timmar. Det upphör genast när kaptenen drar tillbaka inbjudan. Den som bjöd in får under samma tid veta om
  kamraten har sin båt i havet, och om han är inne just nu. Inget av det sparas.
- **Fel koder** räknas per nät (`granser.net_key`: IPv4-adressen eller IPv6-nätet /48, som en saltad hash) i minnet i en timme, som de andra gränserna nedan; aldrig vilka koder det
  var. Den som redan har löst in en kod räknas som alla andra.
- **Ett ja till en kod** från den som inte har en båt räknar spelarnyckeln (avtrycket) mot nätets tre i 7 dygn, i minnet, som när hen går in: också om hen sedan aldrig gör det.
- **Arkivet** har ingen text: ordertexten och `fel`-texten stryks när filen läggs där (`sparande.without_text`; epoker, ombyggda och
  ersatta hav), och i filer från före utläggning 8 också orden som havet mindes (`sim/own_words.py`; de gamla arkiven med `rensa-arkiv --ja` igen).
  Undantaget är en fil som inte går att läsa: den går inte att stryka i och ligger som den är. En arkiverad fil går att öppna
  men inte att spela upp förbi en order. Arkiven från före SP1, och `fore-varlden/`,
  rensas en gång med `k114-admin rensa-arkiv --ja` (kaptenens beslut 2026-12-23; `sparande.clean_archives`): haven står kvar, och haven som spelas rörs inte.
- **Kopiorna före varje byte av version** (ST4, `deploy/k114-gemensamt`; installerat 2026-12-26, § 5): `k114-byt` packar världens filer
  till `/opt/k114/kopior`, som bara root läser: haven i `omraden/` med lägesfilerna (`<nyckel>.lage.json`) och minnet av fallen (`<nyckel>.fall.json`), och
  `overfarter.json`, `varldslaget.json`, `hemkallade.json`, `overgivna.json`, `berattelse-*.xz`, `slut.json`, `hamnen.json` och `turordning.json`. Haven har kaptenernas text som
  huvudfilen har den (order högst 15 dygn, och `fel`-texterna). Spelarna står som i filerna, bara med nyckelns SHA-256; de avtrycken ligger alltså kvar i kopian
  i högst 15 dygn, också de i `slut.json`, som annars glöms efter 24 timmar. Aldrig med: loggen, saltet, spärrarna, havens egna kopior och arkivet. Högst tre kopior,
  och ingen äldre än 15 dygn (`KOPIA_DYGN`, gallrat varje minut, utom medan tjänsten står still och kopian är världen som ska läggas tillbaka): 15 + 15 är de 30 dygnen ovan. Tar världen slut finns texten kvar där i högst 15 dygn.
  Under en backning ligger det som gick i `/opt/k114/backning` (också bara root) och tas bort när den är klar.
- **I menyn** står det i klarspråk på sidan **Det servern sparar** (`web/client/src/sparas.ts`); ändras något här ändras det där och i README.
- **Prov:** `tests/test_spelarnas_text.py`.

**Flera båtar i ett område** (M5.4, `server/omrade.py`, `sim/net.py`): ett område har 8 båtar (`BOATS`). De som ingen
haft väntar i vila utanför havet (`Sea.rest`) och kostar inget; den som går in tar en, och dess patrull börjar då
(`events.Boarded`: inga missade sambandstider, besticket från inträdet). Takten är den lägsta önskan bland kaptenerna,
och med mer än en båt i havet högst 10× (`SHARED_SCALE_CAP`, beslut 5; ensam i havet går tiden från hytten i 60× som i
5.3). Samma tak gäller lobbyns övningsrum. Varje båt slutar för sig (`World.separate`): en sänkt båt, en kapten som
avbryter, en båt som sänkt ett civilt fartyg, eller en båt som gått hem är slut och tas ur havet
(`Sea.retire`, platsen `slut`), och spelarens nyckel får en ny ledig båt i samma hav. Finns ingen ledig ersätts en båt
som slutat (och vars kapten inte är kvar) av en ny (`Area._renew`, `Sea.renew`): 8 båtar i havet samtidigt, inte 8
under havets livstid. Patrullen räknas från båtens inträde (hemkallelsen efter 48 h, tiden ute efter 60 h) och
slutrapporten är båtens egen. Havet börjar om när den gemensamma världen slutar, ett dygn efter överenskommelsen den 28 oktober eller en vecka efter krigsutbrottet, och för alla
haven på en gång (nedan); att alla båtar i ett hav är klara avslutar det inte. Lobbyn säger nej till den nionde i ett område, "området är fullt" (`BOATS` 8), och till den
trettonde i världen, "världen är full, försök senare" (`MAX_WORLD_BOATS` 12, 7.10; lasten i § 6), men räknar aldrig en spelares egen döda anslutning mot honom själv. En sparfil med färre båtar
(före 5.4) börjar om (en ny epok, nedan): `BOATS` får därför inte höjas utan en migrering.

**Vad de tolv räknar** (7.10): kaptenerna som är **inne** (anslutningarna till områdena, också den som väntar vid kanten),
samma tal som menyn visar ("12 kaptener på servern", `/k114/omraden` `kaptener` och `max`). Mot områdets åtta räknas bara
de som har en båt där (`AreaProcess.aboard`, också menyns tal per hav): den som väntar vid kanten stänger aldrig ute en ägare
från hans egen båt. Inte båtarna: en båt vars kapten
är borta vilar utanför havet och kostar inget annat än sin del av sparfilen, och den håller bara en plats av åtta i sitt
område. Är världen full är alla tolv alltså anslutna, och ingen av dem kan ge sin plats.
Har tjänsten mindre än 1 GB (`memory.max` i dess cgroup, läst när lobbyn startar) är taket åtta som före 7.10
(`Areas.max_boats`), och journalen säger det.

**Staben väljer havet** (IN1 och UT9, `server/intradet.py`, där reglerna och konstanterna står): klienten går in med `"area": "staben"`, `ny`,
`senast` och `forslag` (havet menyn visade). `Areas.status` har ordningen i `staben` (`ny` och `van`, med skälet), menyn visar den
första som gäller spelaren, och lobbyn väljer på nytt ur samma ordning (`Server._staff_sends`).
- **Klienten väljer aldrig.** Ber den om ett hav där spelaren inte har sin båt (en äldre sida, en egen websocket) räknas det som `staben`: han kommer in,
  och `bytt` säger varför det blev ett annat. `forslag` ger bara det beskedet, `senast` läses inte, och `ny` gäller bara en spelare som servern inte känner
  (varken ett slut i `slut.json` eller en båt i den här världen; en klient som inte säger något om `ny` räknas då som ny). Den som har en båt, i ett hav, ett pass eller på väg, kommer alltid till den. Ber en äldre klient om ett annat hav medan båten väntar vid ett fullt får den frågan `har` som förut: den har ingen rad för att lämna henne.
- **Havet sist** vet servern ur `slut.json` och, för den som avbrutit patrullen eller tagit båten till ett annat hav, ur minnet (`Server._sent_to`, högst 500, borta vid en omstart). Inget nytt
  om spelaren skrivs på disk. Då kan menyns förslag, som webbläsaren räknar ut, någon gång bli ett annat hav än serverns: `bytt` säger det.
- **Turen** mellan lika bra hav (`intradet.Turns`) sparas i `turordning.json`: ett tal per hav.
- **Proven och verktygen** får välja hav bara när servern startas så: `python -m server --valj-hav` eller `Server(choose_sea=True)`. Med `STATE_DIRECTORY`
  (tjänsten på servern) startar den inte med flaggan, och inget meddelande från en klient slår på den. Provet efter utläggningen har ingen sådan väg (nedan).

**Bjud in en kamrat** (BK1, `server/inbjudan.py`, där tiderna och meddelandena står; klienten: `kamrat.ts`) är det enda undantaget från att staben väljer havet.
Varje fråga går på en egen websocket som svarar en gång och stängs: `{"op": "inbjudan", "gor": "skapa" | "lage" | "dra" | "visa" | "losa", …}`. Spelets egen förbindelse
får aldrig ett sådant meddelande, för en äldre server hade stängt den; där blir svaret "okänt meddelande", som klienten gör till vanliga ord. `/k114/omraden` har
`inbjudan: true` när servern kan, och annars visar menyn inga rader. En äldre klient vet inget om koder och märker inget.
- **Koden:** sex tecken, 30 min, en per kapten och för en person. Att titta på inbjudan använder inte koden, bara ja gör det. Fel koder: `WRONG_CODES_PER_HOUR`
  per nät (`granser.py`), och då är svaret nej också på en kod som stämmer. En kod som är använd, för gammal eller tillbakadragen får samma svar som en som aldrig funnits.
  Den som löst in en kod får samma svar igen på just den; varje annan prövas och räknas som för alla andra. Koden står kvar medan den löses in, så att den går att dra tillbaka också då.
- **Platsen** hålls 10 min från ja och räknas i havets och världens tak (`Areas._full`, `Area._all_held`), aldrig utöver dem. Går kamraten in under tiden kommer han till
  det havet vad klienten än ber om, bredvid den som bjöd in (`Room.beside`, `entry.place_beside`), och skälet står i ordern. Är det fullt får kaptenen veta det före
  koden, och kan ge en ändå till någon som redan har en båt. Platsen släpps genast när inbjudan dras tillbaka, ersätts av en annan eller inte blir av (`Areas.release`). Lägesfilen
  säger inget om att en plats hålls: lobbyn räknar bort dem själv (`Areas._free_from`), också för ett stängt hav och i menyn.
- **Kamraten har en båt:** i samma hav (eller på väg dit) möts de när båda är inne. I ett annat säger han ja till en order dit; den begärs åt honom när han är
  ombord (`Room.ask_area`, som `begär …`, men ordern kommer genast på långvåg, inte vid nästa sambandstid), och överfarten är den vanliga. Går vägen genom ett hav till kommer ordern vidare genast också där.
  Säger han nej skickas inget, och koden gäller än. Har båten redan order dit sägs bara att den andra väntar, och är ordern inte sänd än kommer den
  genast (`hurry_on`). Är den hemkallad eller på väg åt ett annat håll (`may_go`)
  tar mötet slut: kamraten får veta att det inte blir av, och kaptenens sida att inbjudan inte gäller. Detsamma gäller när de är i samma hav och någon av dem har order därifrån
  (`LEAVING`). En kamrat på väg genom kaptenens hav till ett annat kan inte lösa in koden (`pavag`); den är inte använd.
- **Mötet:** lobbyn ser varje sekund (`meet`) om båda är inne i samma hav, och havets process gör dem till ett par (`Room.pair`, `paret.sail_together`). Den väntar högst 6 h.
  Varje möte prövas i en egen uppgift, så att ett fel eller ett långsamt hav inte håller upp de andra. Är kaptenen inte ombord när kamraten är inne säger staben det till kamraten
  efter 20 s (`LATE_S`), och kaptenens öppna sida, som frågar igen var 20:e s (`lage`, som aldrig skapar en kod), säger att kamraten väntar.
- **Det blir inget möte:** när kamraten går in, och sedan var halvminut (`LOOK_S`), prövas att den som bjöd in finns kvar med båten i havet. Är han spärrad, förlorad eller i ett annat
  hav, eller drog han tillbaka inbjudan, får en kamrat som inte gått in än ett hav av staben och ett besked om det (`bytt` i hälsningen), och den som är ombord ett telegram. Aldrig varför.
- **Omstart:** koden och mötet är borta, och platsen hålls inte längre. Båtarna är kvar, och kaptenen ger en ny kod. Är kamraten på väg mellan två hav är resan också kvar, men
  ingen säger ombord att mötet är glömt: det står i inbjudan. En ny kod går att lösa in genast på hela vägen till kaptenens hav (utom medan båten är i ett pass).

Säger havet självt nej, två om den sista platsen, prövas nästa utan att klienten ser felet (`_refusals`). Skälet till bytet står i
hälsningens `bytt`, och skälet till havet i en ny båts order (`Room.sent_here`, `staben` i journalen). Den som redan har en båt kommer
till den. En frånvarande kaptens plats tar staben bara när inget av haven som kan komma i fråga har en ledig, också åt en ny kapten (`TAKES`), och
havet får veta det (`ledig` i ordern `enter`): hann den lediga platsen gå åt säger det nej i stället för att ta en frånvarandes. Svarar havet inte
i tid kan spelaren ha fått en båt där: han får ett nej och prövar igen, aldrig en båt i ett annat hav (`NoAnswer`). Är processen död, och ingen båt
sparad, prövas nästa hav. En spärr från ett hav (omplaceringen) gäller också här.

**Övergivna båtar** (7.10, kaptenens beslut 2026-12-21; `Area._abandoned`, `_evict`): vill en kapten in i ett område där alla
åtta platser hör till någon får han platsen vars kapten varit borta längst, om det är minst 24 timmar i verklig tid
(`ABANDONED_S`). Det gäller en ny kapten och den som kommer med sin båt över en överfart och väntar vid kanten.
- Finns en ledig plats, eller en båt som slutat, rörs ingen, hur länge kaptenen än varit borta. En ansluten kaptens båt
  aldrig, och en båt på väg mellan två områden (`overfarter.json`) aldrig.
- Bara en båt som vilar utanför havet tas, så inget syns i spelet. Är den kvar i havet går den först till vila efter starpoms
  15 min som vanligt. Är ingen inne står havet still och de minuterna går aldrig (alla åtta försvann samtidigt, till exempel
  vid en omstart): då går den till vila med samma steg när någon vill in, och tas sedan.
- Tiden räknas från när kaptenen senast var ombord (`seen` i sparfilen, version 7) och går också när havet står still och
  servern är nere. En omstart ändrar den inte; var kaptenen ombord när servern stoppades räknas den därifrån. I en äldre
  fil var `seen` när han gick in: är det oklart gäller när filen sparades, aldrig tidigare.
- Patrullen slutar som avbruten (utfallet `quit`), inte som en förlust, och händelseloggen får raden `overgiven` med
  `borta_h`.
- Kaptenen får veta det en gång, nästa gång han går in i något hav: `{"error": "er plats i Karibien har gått till en annan
  kapten …", "borta": {"omrade", "bat"}}`. Klienten visar det i menyn, och staben ger honom en ny båt. Området säger till med ramen `t`
  när havet är sparat, och lobbyn minns det i `$STATE_DIRECTORY/overgivna.json` (0600, nyckelns SHA-256, högst 500).
- Samma besked, med `slut` och `facit`, får den vars båt slutade medan han var borta (SF1, i passen sedan V4; `Area._lost_away`), en gång.
- **Slutar hela världen** (VS1: krigsslut, avtal) får alla som var borta samma besked, med `varld` = skälet ur lobbyns lista (`WorldState.why`; `app.WORLD_ENDED` har orden). Båten slutade med världen,
  där den låg (`Game.end_with_world`), också en som vilade.
  - *Stängt hav:* inget görs när världen slutar. Första gången havet öppnas i den nya världen, av vem som helst eller av ägaren (`Areas.unread` öppnar det åt honom innan staben ger en ny båt),
    läses det gamla havet, beskeden byggs (`Area._world_ends`) och sparas i det nya havets fil, och går till lobbyn därifrån. Dör processen dessförinnan görs det om: den gamla huvudfilen står kvar tills den nya är skriven
    (`Store.end_epoch`, keep). Men en fil som inte går att läsa in får aldrig hålla havet stängt: försöket räknas i `<hav>.fall.json` innan filen läses, och lobbyn räknar en till om den dödat processen för att den
    hängde. Efter en hängning, eller två döda processer, börjar havet om utan att filen läses, och kaptenerna får bara veta varför. Går en enda båts slutrapport inte att bygga blir bara den utan facit.
  - *Öppet hav:* beskeden går när havet slutat och lobbyn sagt att världen är slut (`Area._lost_away`), eller när det börjar om. Så länge andra spelar klart lever den utloggades båt, och han kan gå ombord.
  - *Ombord när världen slutar:* havet sparas med vilka som läser (`slut_ombord`) innan lobbyn får veta att världen är slut, och när någon läst klart. Dör processerna medan de läser får de beskedet.
  - Den som läst slutet klart ombord får inget besked. Den som var ombord men inte läst klart får det, utan "medan ni var borta". Den som redan fått veta varför (`WorldState.told`) får inget gammalt besked
    när ett hav öppnas långt senare: lobbyn kvitterar det bara.
  - Hälsningen från den nya världen har `epoch_end` som förut. Går den gamla filen inte att läsa, eller börjar världen om för en ändring som inte går att migrera, är det allt han får.
  - En båt på väg mellan haven följer med till den nya världen: dess patrull slutar inte, så inget besked. Hamnen (verkstad, en egen värld) säger bara varför, som förut.
  - `slut_med_varlden` i havets läge är de som var borta när havet självt nådde slutet: de står inte i `owners` längre, och lobbyn ska ändå minnas att de inte fått veta.
  - Mätt (Linux, 4 haven fulla, 32 båtar, 440 rader i varje logg, alla fyra öppnade samtidigt): när världen slutar läses inget stängt hav. Första öppningen tar 1,1–2,1 s mot 0,3–1,0 förut, högst 8 MB mer minne som mest,
    och 24 kB per besked. Öppet hav: 0,8–1,0 s för sju besked och 12 MB, medan slutrapporten visas. Varje hav är en egen process: lobbyn svarade inom 43 ms hela tiden.
- **Kvittensen**, för alla dessa besked: också den som var ombord men inte läst klart får dem. Klienten kvitterar sista bladet (`{"op": "sedd", "sedd": n, "slut": true}`, `Area.end_seen`), och beskedet i
  menyn med `sett: <beskedets nummer>` nästa gång hen går in. Numret (`Area._end_nr`) får klienten med beskedet (`nr`) och med båten (`slutnr` i hälsningen), och
  lobbyn stryker bara det: stängs ett gammalt slut i en annan flik ligger det nya kvar. `sett: true` (en äldre klient) stryker det som väntar. Klienter som inte skickar `kvitterar: true` i `enter` (äldre) räknas som förut.
  Med `dagar` följer patrullen dag för dag på spelarens språk (LB4, `berattelser.pack`): områdets process bygger den på båda språken (`Area._end_post`), lobbyn lägger den
  i en egen fil och läser den först när beskedet skickas (`Server._told_days`). Går den inte att bygga, spara eller läsa går beskedet utan den, som ett äldre besked.
  Mätt (Mac, 440 rader): 19 kB i ramen `t` och i havets fil tills lobbyn kvitterat, 14–16 kB per fil hos lobbyn (taket är `MOST`, 200 000 tecken i ramen, 150 kB i filen), 106 kB i svaret före webbsocketens packning, 33 ms att bygga
  (första gången i processen 210) och 2,5 ms att läsa. Med 500 väntande besked: `overgivna.json` 0,48 MB som förut, berättelserna 7–8 MB på disken och inget i lobbyns minne. I samma fil
  hade det blivit 10 MB, både i minnet och skrivet om (50 ms) vid varje besked.
  Den som kommer tillbaka efter ett avbrott (`igen`) till en båt som slutat får ingen ny (`app.BOAT_ENDED`).
  Laddas sidan om medan slutet visas väntar lobbyn på havets besked (högst 8 s, `Server._settled`) innan den svarar något annat, också en hemkallad kapten.
  Kommer han med `sett` och slutets nummer medan den gamla anslutningen är öppen men död får havet kvittensen där först, och beskedet kommer inte en gång till.
  Dog servern medan han läste lämnar havet beskedet när det läses in, också när det byggs om, och lobbyn öppnar det för att fråga
  (`Areas.unread`, `slut_olast` i läget bredvid sparfilen) innan han får en ny båt någonstans. Var han ombord vid slutet (`ombord`, `slut_ombord` i
  filen) säger texten inte "medan ni var borta".
- **En ny båt efter slutet** (SF1, `server/nybat.py`): området säger var en båt slutade (ramen `n`), och lobbyn minns det i `slut.json` (0600: nyckelns
  SHA-256, havet, platsen, tiden) i 24 h. I samma hav går den nya båten in minst 30 nm därifrån (`undvik` till området, `entry.AVOID_NM`, i journalen
  som `undvik`). Når havet inte så långt (Clyde, packisen) är det stängt för honom i 2 h: `{"error": …, "stangt": {"omrade", "till"}}`. Är inget
  annat hav öppet med plats åt honom släpps han in ändå, så långt bort som möjligt. Gäller inte en lämnad eller övergiven båt, en överfart eller världens slut.
- Beskedet prövas när spelaren går in, igen när ordern går till området, och av området självt (ramen `b`): tas platsen
  medan han är på väg in får han beskedet och ingen ny båt. Har han en levande båt någonstans är beskedet gammalt, till
  exempel när området inte hann skicka det förrän det öppnades nästa gång. Då stryks det och stoppar honom inte.
- Det går inte att tränga ut någon som varit borta kortare tid, hur många som än försöker komma in, och A1:s gränser är
  desamma: högst två båtar inne och tre nycklar i veckan per adress.
- `full` i `overfarter.json` (båten väntar vid ett fullt område) tas bort när läget säger att det finns en plats
  (`plats_fran` i `omraden/<nyckel>.lage.json`, `Areas.place_free`).

**Sparandet och epoken** (M5.5, `server/sparande.py`): filen är `omraden/<nyckel>.json.gz`, JSON packad med gzip (8
båtar efter en timme 3,6 ⇒ 0,7 MB och 0,03 s), skriven till en tillfällig fil och flyttad på plats. Den sparas var 5:e
spelminut (högst var 30:e sekund), strax efter att en kapten fått en helt ny båt (`Area._new_boat`, samma spärr: genast om havet inte
sparats de senaste 30 sekunderna; annars fick han en annan båt om processen dog), när en kapten går (utloggningen), när den sista gått och vid SIGTERM.
Säkerhetskopior i `omraden/kopior/<nyckel>-<UTC-tid>.json.gz`: en när området öppnas (om den senaste är äldre än 10
min, en hård länk till filen som lästes) och sedan högst en i timmen när det sparas (en riktig kopia, inte
samma fil på disken som huvudfilen); de 12 senaste behålls (`BACKUPS`). En fil med fel form räknas som trasig. Går huvudfilen
inte att läsa öppnas området ur den senaste kopia som går, och den trasiga filen läggs i `omraden/arkiv/`. En kopia
läggs tillbaka för hand med området stängt (ingen båt inne): kopiera den till `omraden/<nyckel>.json.gz`.
Havet står still medan det sparas, så filen får inte växa för varje dygn: plottet gallrar bäringarna också i spår som varit tappade i mer
än en timme (`Knowledge.prune_lost`, S10), och båtarnas loggar har ett tak (LB1). Loggarna mätta 2026-12-26 på Macen, Karibien i krig med 8 båtar efter 3 h
(240–417 rader per båt), samma hav utan och med dem: kodningen 301 och 308 ms, hela skrivningen 384 och 393 ms, 5,63 och 6,42 MB JSON, 1,80 och 1,91 MB packat, och 0,9 MB
i minnet. Fulla (400 rader var) 1,1 MB i minnet. Till klienten går 90 kB (10 packat) en gång per anslutning, och i packningen till ett annat hav 23 kB.
Går disken inte att skriva (full) spelar havet vidare och försöker vid nästa sparande, också när världen just börjar om
(`Area._restart`, `_end_epoch`): den gamla världen kan då saknas i arkivet, och loggen säger det.
**Den gemensamma världen** (V1, `docs/historik/PLAN_EN_VARLD.md`, `server/varldslaget.py`): lobbyn äger det som är gemensamt för de fyra
haven, i `varldslaget.json` (0600, atomärt med fsync): världens nummer, världstiden, läget (fred, kris, krig, avtal) och stegen dit
(med `orsak` när ingen spelare tippade kriget, UT7), varningarna som getts, från vilken världstid ödet gäller (`odet_fran`) och det hemliga tal det dras ur (`odets_tal`,
också i havens `lage.json`; det går aldrig ut till klienten, menyn eller loggen, för med det går kriget att räkna ut i förväg),
händelserna som räknas mot nästa steg, kaptensnumren (nyckelns SHA-256 → numret, aldrig adressen) och hur den förra världen
slutade. Haven talar aldrig med varandra:

- **Upp** (ramen `v`, `Area.world_up`): världens nummer, havets världstid (högst var 5:e verklig sekund) och händelserna som inte
  är kvitterade. En händelse har ett slumpat id och en revision (den kan växa: fler skott, en träff). Havet sparar den innan den
  skickas och skickar den tills lobbyn kvitterat (`kvitto_handelser`), och lobbyn kvitterar när den står i filen. Dör någon av
  dem mitt i räknas händelsen en gång. Lobbyn kastar det som kommer från en gammal värld.
- **Ned** (ordern `varlden`, `WorldState.message`): hela läget med ett nummer (`rev`), när det ändras och före varje inträde.
  Samma eller äldre `rev` gör inget. Ändrar det havet står det i rummets journal, så att uppspelningen byter läge samtidigt.
  Ordern är också första raden på processens stdin: havet byggs efter den (`omrade._run`). Utan den är havet för sig (hamnen,
  testerna).
- **Epoken** i ett hav är världens nummer. När världen slutar (ett dygn efter överenskommelsen, eller en vecka efter krigsutbrottet) räknas numret upp. Ett stängt hav hör
  då till den gamla världen: menyn visar det som tomt, och det börjar om när det öppnas. I ett öppet hav får kaptenerna spela
  klart, högst 60 min verklig tid (`OLD_WORLD_S`), och sedan läsa slutrapporten i högst en kvart; under tiden kommer ingen ny
  in där. Ägarna till båtarna i den gamla världen får en gång veta varför, i vilket hav de än går in (`former`), och beskedet om sin egen patrull (VS1, ovan).
  En båt som lämnat ett hav utan att lobbyn kvitterat den (`pa_vag` i havets läge) förs till överfarterna när världen byts:
  den är fortfarande kaptenens, och han får ingen till. Menyn visar `gammal_varld` för ett öppet hav i den gamla världen.
- **Första gången** finns ingen fil. Då kopieras `omraden/` och `overfarter.json` till `fore-varlden/` innan något öppnas (finns mappen men saknar
  `omraden/` läggs den undan som `fore-varlden.ofullstandig-<tid>` och en hel kopia tas), och den första gemensamma världen får ett nummer över alla havens. Är filen borta eller trasig senare läggs den undan
  (`varldslaget.json.olasbar-<tid>`), och läget tas ur havens `lage.json`: högsta numret, längsta världstiden, skarpaste läget.
  Kaptenerna i hav som inte öppnats i den världen får beskedet om den förra, hellre en gång till än aldrig.
  Världen börjar aldrig om av det.
- **Ett fel som består** (S2): faller klockan i ett hav sparas läget och processen stänger, och nästa kapten öppnar det igen. Faller den
  igen inom två spelminuter (`FALL_NEAR_S`, minnet i `omraden/<nyckel>.fall.json`) sitter felet i filen: då öppnas den nyaste kopian från
  före det första fallet, och faller den också den före (`Area._go_back`). Båtarna är filens, som lobbyn känner dem: en som finns i kopian
  ligger där den låg då, en som kommit in sedan dess får en plats med sitt skick, och en som gått vidare finns inte kvar. Kaptenerna
  förlorar högst tiden sedan kopian (kopiorna tas en gång i timmen). Filen som faller ligger i `omraden/arkiv/<nyckel>-fallen-<tid>`; de tas
  aldrig bort av sig själva. Raden `aterstalld` i händelseloggen, och servern skriver "klockan har fallit eller hängt" i sin logg: felsök den. Var i koden den
  föll står i raden `fallen`, en för varje fall, också det första (ST2, Var i koden, nedan).
  **Ett fel som hänger klockan räknas likadant:** lobbyn skriver minnet när den dödar processen (`AreaProcess._note_hang`), med havets tid som
  processen sade den senast (ramen `g`, var 30:e spelsekund). Hänger havet medan det läses in (`LOAD_HUNG_S`) två gånger i rad läses filen
  inte igen: båtarna tas ur platserna i den och ur `lage.json`, och den som kommit in efter kopian får en ny båt. Hänger också en kopia tas
  en äldre nästa gång (`provar` i minnet). Inläsningen räknas för sig (`hangt`): en enda långsam läggs aldrig ihop med att klockan föll,
  hur nära i havets tid det än är (den står still medan havet ligger stängt), och går havet sedan att läsa in glöms den, men inte klockans
  fall. Är havets tid slut (utan den gemensamma världen) börjar den nya epoken direkt i stället. Det som inte är ett fel i havet räknas
  inte: tog lobbyns egna varv mer än 1,5 gånger så lång tid under tystnaden (`SLOW_LAP`: en långsam dator, eller ett viloläge) dödas processen, men
  filen gäller ("datorn var långsam" i loggen), och två fall mer än två spelminuter isär, när havet hunnit gå lika långt sedan det öppnades,
  är två olika. En process som dödas för att hela lobbyn stänger räknas aldrig. Finns ingen äldre kopia öppnas filen som den är.
- **Sändkön** (S1, `server/utskick.py`): varje anslutning har sin egen kö, så en klient som inte tar emot håller inte upp havet för de andra.
  Den bryts när 8 MB väntar eller en sändning väntat i 20 s, och klienten går in igen av sig själv.
- **Datumet** (V2): när ett hav öppnas som ligger minst 12 h efter världens datum, och ingen kapten varit där på 8 h verklig tid
  (`REBUILD_BEHIND_S`, `REBUILD_AWAY_S`), byggs det om på världens dag (`Area._rebuild`): ett nytt hav med de levande båtarna,
  deras ägare och när ägarna senast var inne. `seen` ändras aldrig av det, så en övergiven plats går vidare som förut. Filen
  från före läggs i `omraden/arkiv/<nyckel>-ombyggd-<tid>` (de 3 senaste) och gäller tills den nya är skriven: dör processen
  innan dess byggs samma hav igen. Journalen börjar om. Raden `ombyggd` i händelseloggen; `oppnas` i `varld` säger hur långt varje
  hav ligger efter. Är kaptenerna inne eller nyss borta rörs havet aldrig, hur långt efter det än är.
  Hemkallelsen eller ordern om ett annat område följer med: båten får den genast vid inträdet och har minst 12 h på sig
  (`inpassering.HOME_S`, `WorldTheatre.standing_orders`).
- **Takten** (V2, ordern `varldstakt`): lobbyn sätter taket 10× på det hav som ligger främst när minst två spelare varit inne
  det senaste dygnet och har en levande båt (`WorldState.pace`). Havets egen tid följer havet, också bakåt när det läggs tillbaka från en kopia; bara världens
  datum är det längsta. Taket står inte i filen eller journalen; klienten får det som
  `tak` och säger varför på platsraden.
- **Namnen** (V2): ramen `v` bär havets båtar (`batar`: ägarens hash, namnet, senast inne) och `varlden` namnen som är upptagna
  i de andra haven och på väg (`namn`), utan en ny `rev` när bara de ändrats.
- **Ett hav i taget läses in** (V2): processen säger `l` när havet är laddat, och lobbyn startar nästa först då
  (högst `START_TIMEOUT_S`). Toppen när alla hav öppnas på en gång efter en omstart: siffrorna under Kapaciteten.
- **Ett hav som hänger** (S4): varje hav har sitt eget lås i lobbyn (`Areas._locks`), och en fråga väntas in utan det. Hörs processen
  inte (`AreaProcess.hangs`, `ALIVE_S` 8 s) släpps ingen in där ("servern hann inte svara", klienten försöker igen; staben väljer ett annat hav), och lobbyn
  svarar på vems båten är ur läget bredvid filen (`Areas._silent`): den som har en båt där får ingen till, inte heller den vars inträde processen
  inte svarat på, eller den som vill lämna båten medan havet läses in (`Areas.unheard`). Medan havet läses in, eller aldrig har sparats, säger lobbyn
  genast vem som ingen båt har där. Går den siste ur ett hav som hänger väntar ingen på stängningen längre än den hörs (`AreaProcess.wind_down`), och en långsam
  får spara klart; bara när hela lobbyn stänger, eller havet startas om från en kopia, dödas den efter 20 s (`CLOSE_TIMEOUT_S`). Är den tyst i 60 s (`HUNG_S`; 180 medan havet läses in, `LOAD_HUNG_S`) dödas den, och nästa som går in öppnar havet ur filen, högst 5
  spelminuter tillbaka; ingen ny startas förrän den gamla är borta. Tiden räknas i lobbyns egna varv, högst 2 s per varv, så en dator i viloläge
  dödar inget. Raden i journalen: "processen har inte hörts på 60 s". Prov: `tests/test_hangt_hav.py`.
- **Tillbaka till versionen före V1:** stoppa tjänsten, flytta undan `omraden/`, `overfarter.json` och `varldslaget.json`, flytta
  `fore-varlden/omraden` och `fore-varlden/overfarter.json` till datamappen, lägg ut den gamla versionen och starta. Det som
  spelats i den gemensamma världen följer inte med. Kopian tas bara en gång: ta bort den när vägen tillbaka inte behövs.

Världen börjar om, en ny **epok**, när den tagit slut och vid en driftsättning som inte går att migrera: filens epok är äldre än kodens (`sim.state.EPOCH`,
som höjs när en ändring i `sim/` inte går att migrera med `MIGRATIONS`; då börjar alla haven om), eller varken filen eller någon
kopia går att läsa med den nya koden (då bara det havet, i samma värld). Det märks när området öppnas första gången efter
driftsättningen (k114-byt byter version bara när inget rum eller område är öppet). Filen och kopiorna flyttas till
`omraden/arkiv/<nyckel>-epok<n>-<tid>/` (de 3 senaste epokerna står kvar), och en kapten som hade en båt i den gamla världen får
en gång veta det i hälsningen (`epoch_end`: `krigsslut`, `avtal` eller `driftsattning`). Sitter kaptener kvar och läser slutrapporten
börjar havet om när den siste gått, senast 15 min verklig tid efter slutet (`RESTART_AFTER_S`, `Area._ending`): de som är kvar
skickas till menyn med "epoken är slut: en ny epok börjar …" (`SEA_OVER`), och en annan som vill in under tiden får veta hur
länge det dröjer (`SEA_ENDING`, `OLD_WORLD`). Sparfilens version 9 bär händelserna till lobbyn (`handelser`), hur den förra epoken
slutade (`forra`), dagen och klockslaget då havet började (`start`, `start_klocka`) och kaptenernas nummer (`kaptener`; utan
lobby räknar området dem själv: samma nyckel eller samma adress är samma kapten; adressens hash sparas aldrig). Hälsningen bär
också epokens nummer (`epoch`).

**Felsökningen** (planens V3, `kalibrering/spela_upp.py`): rummet för en journal över det som ändrar havet utöver
spelens egna steg (kaptenernas order, kaptenen in och ut, starpom, vilan, nya båtar, havets takt; `Room.journal`, de
50 000 senaste raderna), och den sparas med området (filens version 5). En kapten som skriver `fel <kort text>` får
"Antecknat." (`noted` i sändningen); rummet antecknar tiden, båten, texten och var båten låg (`Room.note`, de 100
senaste), området sparas genast (högst var 30:e sekund, `MARK_SAVE_GAP_S`) och en kopia läggs i `omraden/fel/` (de 20
senaste, högst 30 dygn; följer med epoken till arkivet, utan texten).
Inga spelare och inga nycklar i markeringen, bara början av kaptenens egen text (80 tecken). `spela_upp.py` spelar upp
filen med journalen som servern spelade den; kommandot som hämtar filerna står i `kalibrering/README.md`.

**Världen i menyn** (5.6): `GET /k114/omraden` ger områdena som menyn visar dem innan man går in (`Areas.status`), och
världen (`varlden`: numret, datumet, läget (`skede`; `lage` säger kris i stället för avtal, för äldre sidor), om slutet är nära och hur den förra slutade; läget är det sanna,
detsamma till alla, för svaret vet inte vem som frågar. Har spelaren en båt ute visar klienten bara datumet tills båten hört om ett krig, `utanKriget` i `meny.ts`, UT10 och UT11; varningen och orsaken står aldrig här):
per område epoken, om världen börjar om (`borjar_om`: `havet` eller `driftsattning`; ett hav som är slut med kaptener
inne har `borjar_om_kl`, unix-tiden då det senast börjar om, och menyn visar klockslaget), läget (`lage`: fred, kris, krig, avtal),
hur den förra epoken slutade (`forra`: epoken, skälet, datumet), hur en ny värld börjar (`nasta`: datumet och läget), havets tid, dygn (`dygn`, `dygn_av`,
räknade som datumet) och datum (inte för ett stängt hav: det kan byggas om på världens dag, V2) och kaptenerna inne, och kaptenerna i alla områdena mot `MAX_WORLD_BOATS`. För världskartan står också båtarnas namn
per hav, på väg och i passen (`batar`, `pa_vag`, `i_pass`), och för "Gå in i världen" stabens ordning (`staben`). Lobbyn öppnar inget område
för det: processen skriver läget bredvid sparfilen (`omraden/<nyckel>.lage.json`) när området öppnas och varje gång
det sparas. Inga spelare och inga nycklar; läsbar från `origins` (CORS, `Access-Control-Allow-Origin`). Klienten
minns epoken där spelaren senast gick in (`k114.epoker` i `localStorage`) och säger i menyn om den världen har slutat, och världen där båten hört om kriget (`k114.hort`).

### Medbåtarna (M10.2–M10.3, 2026-12-23)

Datorstyrda båtar under stabens befäl i världens hav (`server/medbatar.py`; reglerna i havet: `docs/system/scenarier.md`).

- **Antalet:** `K114_MEDBATAR` på servern, så många som en ensam kapten får omkring sig (standard 3, och aldrig fler, **0 stänger av dem**: de som är
  ute kallas hem). Med fler kaptener blir de färre: båtarna är tillsammans antalet + 1. Med fyra kaptener i havet tas de som är kvar ur det så snart ingen
  spelare märker det. I Clyde högst en (`AreaDef.staff_most`). De går in en i taget (den första efter en
  minut, sedan var femte), blir de för många kallas en hem efter tio minuter, och en som sänkts eller gått hem ersätts efter en halvtimme (speltid).
  Aldrig i passen eller i hamnen. Är ingen inne står havet stilla, och de med det.
- **Platserna** är deras egna, efter kaptenernas åtta (`omrade.BOATS` är oförändrat; `staff_place`, `Sea.extend`): de läggs till medan havet går när den
  första behövs, högst tre, och en som är slut får en ny båt. De finns i sparfilen; en fil utan dem läses som förut, och med dem börjar inget om. En medbåt har ingen ägare och räknas inte
  mot de tolv, och ingen kapten sätts på hennes plats. Fullt beror aldrig på dem, och åtta frånvarande kaptener tränger inte ut dem. De räknas inte heller mot
  60×-taket: den som är ensam kapten i havet behåller hyttens takt.
- **Lasten:** varje hav säger sin processortid och hur sen klockan är i pulsen (ramen `p`). Går haven tillsammans över 1,1 kärna, eller ligger något
  efter mer än en fjärdedel av tiden, sänker lobbyn taket för medbåtarna ett steg i halvminuten, när det varat i en kvarts minut (`Governor`; en rad i journalen och `medbat_tak` i
  händelseloggen), och höjer det igen efter tio lugna minuter under 0,85 kärna. Det rör aldrig spelarnas båtar.
- **Uppmätt** (i molnet på en Linuxmaskin, inte på servern; `kalibrering/README.md`, Medbåtarna): fyra kaptener och tolv medbåtar i tid 10 0,88 kärna
  och 489 MB efter 6 h; tolv kaptener och fyra medbåtar 1,08 kärna och 533 MB, och då tar servern hem medbåtarna; tolv och tolv i tid 5 0,94 kärna
  och 567 MB (`MemoryMax` 1536 MB). På Macen 2026-12-24, med alla åtta platserna tagna i varje hav (en kapten inne, sju borta) och tio medbåtar: 0,54 kärna, och
  omkring 815 MB som högst när servern startar om och tolv kaptener går in på en gång (två mätningar om två hav, summerade).
- **Ärligt:** `/k114/omraden` och `/k114/halsa` har `medbatar` för sig, `k114-admin batar` skriver `staben`, händelseloggen har `medbat` (in, hem,
  slut, ut) och `medbat: true` på deras skott och förluster, och statistiken räknar dem på en egen rad.
- **Rummets journal** har `medbat_plats` (en plats till), `medbat`, `medbat_hem` och `medbat_ut`, så att `kalibrering/spela_upp.py` spelar upp dem likadant.

### Gränserna mot missbruk (A1, 2026-12-20)

Mot en spelare som medvetet saboterar spelet för andra (kaptenens beslut 2026-12-20). Allt i `server/granser.py`
(`Guard`), frågat av lobbyn (`server/app.py`) före varje anslutning, spelare, båt, order och markering.

- **Adressen** sparas och loggas aldrig i klartext. Lobbyn gör den genast till en saltad hash (HMAC-SHA256 av
  IPv4-adressen eller IPv6-nätet /64); saltet är 32 slumpade byte i `$STATE_DIRECTORY/salt` (0600, skapat första
  gången, aldrig i repot; på den egna datorn utan `--data` ett salt per process). Räknarna finns bara i minnet och
  glöms när de inte räknas längre. En gräns som slår till ger en rad i journalen, `gräns: <hashens 12 första tecken>
  <anslutningar|spelarnycklar|båtar|båtar i världen|fel|koder>`, högst en gång i timmen per adress (eller nät) och gräns. Inga namn och ingen chatt.
- **Per anslutning:** order 10 i sekunden med en hink på 20; meddelandet högst 4 KiB (websockets stänger större), och
  bara en order (`sim.net.order_text`: JSON-objektet `{"op": "command", "a": [text]}` med högst 200 tecken; aldrig
  `wire.decode`). Allt annat (ingen JSON, för djup JSON, ogiltig UTF-8, en annan form) stänger anslutningen med
  "felaktigt meddelande", en tömd hink med "för många meddelanden". Ett meddelande till ett område läses och skrivs om
  av lobbyn innan det går till processen: inget trasigt når den. En tyst ny anslutning stängs efter 30 s.
- **Per adress:** 10 nya anslutningar i minuten och 3 samtidigt (lobbyn sedan förut), 3 nya spelarnycklar i timmen
  (en ny nyckel tar en av områdets 8 platser, i ett fullt område tills den varit borta ett dygn), 5 `fel` i timmen (fler går inte till området, som annars
  fylldes av dem: 100 markeringar och 20 kopior), högst 2 anslutningar till världen samtidigt.
- **Per nät** (IPv4-adressen eller IPv6-nätet /48, som ett hem ofta har helt; `granser.net_key`): högst 3 olika
  spelarnycklar, alltså båtar i världen, som gått in de senaste 7 dygnen (`KEYS_PER_NET`, `KEY_MEMORY_S`, havets tid);
  en nyckel som räknas går alltid in igen, en fjärde får "för många båtar i världen från samma adress". Förut kunde en
  adress som gick in och ut med en ny nyckel tre gånger i timmen ta alla 8 båtarna på 2 h 40 min, och en /48 hade
  65 536 adresser à /64 (granskningen av A1). Räknaren finns i minnet: en omstart av lobbyn glömmer den.
- **Koder till en kamrat:** högst 10 fel i timmen per nät (`WRONG_CODES_PER_HOUR`, BK1), också för den som redan löst in en: 47 miljoner möjliga koder, och högst en ute per kapten.
- **Väntan på en försvunnen kapten** (`GRACE_S`, 120 s, då havet står för alla): bara när anslutningen varat minst
  60 s och spelarens nyckel inte fått havet att vänta de senaste 10 min; annars tar starpom befälet genast. Väntan räknas
  per nyckel (två spelare bakom samma adress har var sin) och bara när den ges, alltså när andra är kvar i området: den
  siste lämnar ändå båten åt starpom, så en vanlig utloggning tar ingen väntan (`Server._grace`). Utan det höll en
  spelare som gick in och ut havet stilla. Tappar en kapten nätet i hytten, där starpom redan har befälet, går havet vidare utan att vänta (`Seat.covered`, UT11):
  platsraden säger starpom, och inom 120 s är han kvar i hytten när han kommer tillbaka. Lobbyn vet inte var han var, så hans väntan räknas ändå som given.
- **`/k114/omraden`** läser filerna högst en gång i sekunden (och när någon gått in eller ut).
- **Fuzzprovet** (`kalibrering/fuzzprov.py`, `kalibrering/README.md`): servern startad lokalt med gränserna, två ärliga
  kaptener och angripare med trasiga, överfulla och snabba meddelanden och många anslutningar; larm om kaptenerna
  märker något, en gräns saknas, områdets process byts, en adress står i klartext eller ett sant id (`OWN2`, `PD1`,
  `SSN-1` …) går till en klient. Mätverktygen som kör många botar från 127.0.0.1 lyfter gränserna i sin egen server
  (`granser.lift()`); `server_matning.py --mot` mot den riktiga servern har dem kvar (10 anslutningar i minuten).
- **Det gränserna inte stoppar:** många adresser (ett botnät, eller flera nät) kan ta områdets 8 båtar, men sedan 7.10 bara så
  länge varje nyckel kommer tillbaka varje dygn (`docs/TODO.md`), och den som sköter servern kan se det i händelseloggen och spärra (A2, nedan). Att en
  kapten som ber om tid 1 håller havet för alla tar A3 hand om (nedan).

### Order i en död förbindelse (MV1, 2026-12-23)

En order kan ligga i nätets buffert när förbindelsen dör och komma fram minuter senare, också `eld`. Lobbyn avgör med sin egen klocka
om den gäller (`server/forbindelse.py`, `Link`), aldrig med klientens. Fälten ligger bredvid `hello` och `push` i meddelandet:

- **Från servern:** `nr` i varje sändning (hälsningen är 1, och bär också förbindelsens namn `forb`), `kvitto` (löpnumren på de
  verkställda orderna) och `kastade` (`[[lop, order, sekunder sedan], …]`).
- **Från klienten:** `sedd` (den senaste sändningen den fått) och `lop` i ordern, och `ersatter` (förra förbindelsens `forb`) när den
  går in igen. Klienten ger ingen order förrän hälsningen kommit på just den förbindelsen, så att ordern alltid har ett nummer.
- **För sent:** en order kastas när det gått mer än 10 s (`LATE_S`) sedan den äldsta sändning klienten inte sett gick ut. Har servern
  själv varit tyst är ordern alltså inte gammal, och ett nät med 2–3 s åt varje håll är långt från gränsen. En order på en
  förbindelse som samma kapten ersatt kastas alltid.
- **Beskedet** upprepas på nästa förbindelse tills klienten visat att den fått det (högst 10 order, 10 min). Klienten kvitterar genast
  (`{"op": "sedd", "sedd": nr}`), så att en omladdad sida inte säger det igen, och raden säger hur länge sedan det var.
- **Livstecknet:** den som inte hört något på 10 s (`LIFE_S`) får en sändning med bara `nr`, också när havet står still för en kapten
  som är `borta`. Kvittenser som ingen sändning tar med går inom en halv sekund.
  I världen går livstecknet bara när områdets process hörts av de senaste 8 s (`ALIVE_S`; den säger till var 5:e, ramen `p`): hänger
  havet märker klienten det efter 20 s och byter förbindelse, som när nätet dör.
  Under en överfart har klienten inte gått in än, och livstecknet är `{"liv": true}` (`VOYAGE_LIFE`, `Link.voyage`), tills hälsningen
  kommer. Fältet `liv` i beskedet om resan säger att det går: klienten byter då en tyst förbindelse som annars, och går också in igen
  60 s efter att resan skulle vara slut (`RESA_MARGINAL_S`; det enda mot en äldre server). Har den döda förbindelsen hunnit ta in
  båten får den nya vänta tills servern märkt att den är död (`båten har redan en kapten`, högst 8 s mellan försöken): båten är alltid en.
- **I världen** säger områdets process att ordern är verkställd med ramen `q`; en kastad order når aldrig processen. Lobbyn skickar med när
  den tog emot ordern, och har den legat över 10 s i röret till en process som hängt ger området den inte (ramen `s`). Rummet,
  journalen och sparfilerna vet inget om numren, så uppspelningen är som förut.
- **Äldre sidor**, `remote.PushGame` och botarna skickar inte fälten: deras order gäller som förut. `PROTOCOL` är oförändrat.

Prov: `tests/test_forbindelse.py`, `web/client/test/anslutning.test.ts`.

### Händelseloggen, spärrlistan och `k114-admin` (A2, 2026-12-20)

Mot en spelare som medvetet saboterar för andra (kaptenens beslut 2026-12-20): det som gränserna (A1) inte stoppar ska
den som sköter servern kunna se och göra något åt. Inga namn och ingen chatt; adressen aldrig i klartext.

- **Händelseloggen** (`server/handelser.py`): en fil per område och en för lobbyn, `$STATE_DIRECTORY/logg/<område>.jsonl`
  och `logg/lobby.jsonl`, en JSON-rad per händelse med tiden (UTC) och havets tid. Varje fil har en skrivare (områdets
  process, eller lobbyn) och roteras vid 2 MB (`<namn>.1.jsonl` … `.5.jsonl`, den äldsta faller bort): högst ~12 MB per
  fil. Rader äldre än 30 dygn gallras (SP1, `handelser.prune`, `KEPT_S`), högst en gång per dygn av den som skriver filen och en gång i
  timmen av lobbyn för de hav som är stängda. I området: `in` och `ut` (med `sparkad` eller `vantan`), `skott` (en
  skarp torped ur en båt, inte övningstorpeder), `sankt` (vems torped), `bat_sankt` (av vem), `hemkallad` (`skal`: `egen_bat`,
  `fredsbrott`, `skott_i_fred`, `karnladdning`), `kris` (ett steg i krisens kalender, och `kris`/`krig` när läget ändras, med
  `tippad`: båtarna och spelarna som tippade det, eller `orsak`: händelsen som gjorde det), `fel` (markeringens nummer, aldrig texten), `lamnad` (för ett annat hav), `slut` (en spelares patrull är
  slut: utfallet och speltiden i patrullen), `overgiven` (platsen
  gick till en annan, `borta_h`), `omplacering` (A4) och `epok`. Skotten, sänkningarna, hemkallelserna
  och krisen läser områdets process ur sanningen efter varje steg (`Watch`): det ändrar inte spelet (ingen dragning,
  ingen prenumeration, inget som sparas). I lobbyn: `sparr`, `sparr_hav`, `nekad` (en spärrad försökte komma in, högst
  en rad per spärr och timme), `sparkad`, `starta_om` och `rum_fel` (ett privat rum kastade: bara det stängs, kaptenerna får
  "rummet stängdes: ett fel i spelet", och de andra rummen går vidare; S3). Personerna står som `spelare` (spelarnyckelns SHA-256) och
  `adress` (adressens saltade hash), de 16 första tecknen: aldrig nyckeln eller adressen själv.
- **Var i koden** (ST2, `server/felplats.py`): ett fel som servern fångar skrivs i tjänstens logg som sorten och de sista sex anropen,
  `nord3: klockan: KeyError i server/omrade.py:2003 _serve.<locals>.clock > … > sim/sonar.py:412 Sonar.tick`, och felet som orsakade
  det efter `; efter`. Aldrig felets egen text, ett värde eller källraden: de kan bära en order, en nyckel eller en adress. Kvar är bara
  systemets ord om en fil utan dess namn ("No space left on device") och sparandets egna ord om en klass, ett fält eller en version. Samma
  sak gäller det ingen fångat: Pythons egen spårning och asyncios och websockets varningar (`felplats.quiet`). Faller ett havs klocka blir
  det raden `fallen` i händelseloggen: havet, havets tid, `fel` (sorten), `plats` (raden där det kastades) och `anrop`. `k114-admin logg --slag
  fallen` visar dem, och `statistik` räknar dem (inte ett hav som hängde och dödades: det kastar inget). `rum_fel` har också `plats`. Fel i spelarnas webbläsare samlas inte in: det kräver ett
  eget beslut och en rad i § 3. Prov: `tests/test_felplats.py`.
- **Lasten per hav** (ST5, `server/last.py`): vilket hav som är tungt, i siffror och inget om spelarna. Havets puls till lobbyn, var femte
  sekund, har processorn (i kärnor), eftersläpningen (andelen av tiden som havets klocka låg efter), processens minne (RSS, ur `/proc`;
  tomt på Mac), hur länge det senaste sparandet höll klockan stilla och filens storlek. `k114-admin last` frågar lobbyn om det senaste, och
  läser dygnets högsta ur loggen: raden `last`, en gång i timmen per öppet hav och när det stänger (inte om det var öppet under en minut, utom när ett sparande var långsamt), med medlet, det
  högsta och antalet sparningar. Tar ett sparande över en sekund skrivs `sparning_lang` och en rad i journalen, högst en gång i timmen medan havet är öppet.
  Går servern inte visas bara loggen. **Kostnaden, mätt 2026-12-25** (Linux, en kärna): pulsen 14 µs mot 4 förut, alltså 0,0003 % av de fem
  sekunderna; ett sparande 1 µs mer av 60–110 ms; timraden 30 µs. Minnet stämde med `ps` på 0,1 MB när och processortiden med `/proc/<pid>/stat`. Prov: `tests/test_last.py`.
- **Spärrlistan** (`server/sparrar.py`) i `$STATE_DIRECTORY/sparrar.json` (0600), som överlever en omstart: en spelare
  (nyckelns hash) eller en adress (den saltade hashen, IPv4-adressen eller IPv6-nätet /64), som hashens början (minst 12
  tecken), med utgångstid och ett skäl. Lobbyn prövar adressen när en anslutning kommer (före rummen och världen) och
  spelaren när den går in i ett område. Den spärrade får "spärrad från servern till den 21 december kl. 14.05 (UTC)",
  och klienten försöker inte igen. Byts saltet (`$STATE_DIRECTORY/salt`) gäller adressernas spärrar inte längre.
- **`k114-admin`** (`server/admin.py`, `deploy/k114-admin`): ett underkommando per sak. Det talar med lobbyn genom en
  unix-socket i tillståndet, `$STATE_DIRECTORY/admin.sock` (0600, bara tjänstens användare), aldrig över nätet; loggen,
  kopiorna och stängda områden läser det direkt ur mappen. Går servern inte gör `sparra`, `hav` och `starta-om`
  ändringen i filerna (den gäller när servern startar). Lobbyn håller ett lås i mappen (`lobby.lock`, `flock`) så länge
  den går: svarar den inte på socketen men håller låset säger verktyget nej i stället för att ändra filerna under den.

  | kommando | vad |
  |---|---|
  | `batar [--json]` | båtarna per område: plats, båtens id, läget (kapten, starpom, borta, vila, ledig, slut), ägaren och adressen (hasharnas början), när den senast hade sin kapten; rummen med kod |
  | `logg [-n 50] [--omrade K] [--slag S] [--vem HASH] [--json]` | loggens senaste händelser, i tidsordning (`--typ` är detsamma som `--slag`) |
  | `statistik [OMRADE] [--dygn N] [--json]` | antal och tider ur loggen (S1, nedan) |
  | `last [--json]` | lasten per hav: processorn, eftersläpningen, minnet, hur länge sparandet tog och filens storlek, det senaste och dygnets högsta (ST5, nedan) |
  | `sparka HASH` | ta ut spelaren eller adressen: i ett område tar starpom befälet genast (ingen väntan), och klienten försöker inte igen (men en omladdad sida går in: spärra för att hålla någon ute) |
  | `sparra spelare\|adress HASH TID [--skal TEXT]` | spärra till en tid (`30m`, `12h`, `7d`, `2w`); den som är inne tas ut |
  | `hav HASH` | häv spärren |
  | `sparrar` | spärrarna som gäller |
  | `kopior OMRADE` | områdets säkerhetskopior och kopiorna vid `fel`, nyast först |
  | `rensa-arkiv [--ja]` | stryk kaptenernas text ur arkiven från före SP1 och `fore-varlden/`; utan `--ja` visas bara filerna. Servern får gå |
  | `starta-om OMRADE [KOPIA]` | starta om området från en kopia (utan: den nyaste som inte är samma hav som huvudfilen efter stängningen; att spara tar en kopia varje timme, och den vore samma hav): kaptenerna inne får "området startas om" (klienten går in igen av sig själv), området sparas och stängs, huvudfilen går till arkivet (`karibien-ersatt-<tid>`) och kopian blir huvudfil |

  HASH är hashens början som i loggen. En spelare som själv lämnat sin nyckel (`k114.spelare` i webbläsaren) kan anges
  med den: verktyget gör om den till hashen och skriver den aldrig.

  **På servern** (som root, `sudo`; verktyget kör som tjänstens dynamiska användare med `systemd-run`, `User=k114` och samma
  `StateDirectory`, så att det når socketen och filerna; `installera.sh` lägger det i `/usr/local/bin`):

  ```bash
  ssh <administratören>@<servern> sudo k114-admin batar
  ssh <administratören>@<servern> sudo k114-admin logg -n 100 --slag skott
  ssh <administratören>@<servern> sudo k114-admin statistik --dygn 7
  ssh <administratören>@<servern> sudo k114-admin sparra spelare 3fa2c1d09e8b7a65 7d --skal "sänker andras båtar vid hamnen"
  ssh <administratören>@<servern> sudo k114-admin starta-om karibien karibien-20261220-140305-120.json.gz
  ```

  **Lokalt** mot en server med datamapp: `uv run python -m server --data /tmp/k114` och sedan
  `uv run python -m server.admin --data /tmp/k114 batar` (utan `--data` öppnar lobbyn ingen socket: den vore i ens hem).
- **Proven:** `tests/test_admin.py` (loggen och rotationen, vad den skriver och aldrig skriver, sanningens händelser,
  spärrarna efter en omstart, verktyget utan server, och mot en lokalt startad server: sparka, spärra, nekad, häv och
  starta om från en kopia).

### Statistiken (S1, 2026-12-22)

`k114-admin statistik [OMRADE] [--dygn N] [--json]` (`server/statistik.py`, kaptenens beslut 2026-12-21) räknar ur
händelseloggen, för alla hav ihop och per hav. Utskriften har bara antal och tider: inga adresser, namn, hashar (inte ens
början av dem) eller skäl som någon skrivit. Den läser filerna direkt och frågar aldrig lobbyn.

- **Spelare och sessioner:** unika spelarnycklar, besök (`in` till `ut`), och sessionslängden i verklig tid (median, p90).
  Besök med högst 5 min emellan är samma session: en bruten anslutning, en driftsättning, ett byte av hav. Sessionen hör
  till det hav där den slutade. En person som rensat webbläsaren är en ny spelare, och provet efter varje utläggning
  (U2) också: det syns som en session under en minut (`korta`).
- **Var och när man slutar:** hur varje session slutade (sänkt, avbruten av kaptenen, utloggad med båten kvar, borta från
  skärmen, på väg till ett annat hav, servern stängdes …) med tidpunkten i patrullen (speltid sedan båten gick in); samma
  sak för dem som sedan inte kommit tillbaka på ett dygn; och hur båtarnas patruller slutat, också medan kaptenen var borta.
- **Dötiden** (speltid): luckorna mellan händelserna i varje besök, med samma definition som i mätningarna
  (`server/dotid.py`, som `kalibrering/dotid.py` tar in: kontakt, order, telegram, förslag, larm, rapport av vikt; jagad är
  ingen dötid). Områdets process mäter den under besöket (`handelser.Stay`, lyssnar på båtens rapporter som sändningen till
  klienten gör) och skriver siffrorna i raden `ut`. Loggen från före S1 har inga.
- **Sänkningar, förluster, omplaceringar och spärrar:** antal. Spärrarna delas i omplacering, två egna båtar sänkta och
  administratören. Med ett område räknas bara spärrarna därifrån.
- **`--dygn N`** räknar det som slutade eller hände de senaste N dygnen, och de besök som pågår nu (platsens och spelarens
  senaste `in` utan `ut`, om området inte börjat om sedan dess). Loggarna roteras var för sig vid 2 MB: med ett område säger
  utskriftens första rad hur långt bak dess egen logg når, och för alla hav står det vid varje hav (`fran`; första raden är då
  den äldsta av dem).
- **En sänkt båt som lever igen** (området startat om från en kopia, eller processen dog före sparningen): utfallet i raden
  `ut` gäller, aldrig en äldre `bat_sankt`. Den används bara för rader från före S1, som saknar `patrull`.
- `ut` har sedan S1 `patrull` (speltid i patrullen), `utfall` om patrullen var slut och `dotid`, och skrivs också när området
  stängs med kaptener inne (`skal` `stangd`). `logg` visar inte `dotid` (men `logg --json` gör det).
- **Proven:** `tests/test_statistik.py` (en syntetisk logg, utskriften utan hashar, och det området skriver).

### Mot sabotage i spelet (A3, 2026-12-21)

Kaptenens beslut 2026-12-20: det spelet självt gör mot en spelare som medvetet saboterar för andra, utan att någon
behöver se loggen. Inga namn och ingen chatt; spelaren bara som nyckelns hash, adressen bara som saltad hash.

- **Hemkallad för en sänkt egen båt** (7.0, `goals.OwnBoatSunk`): områdets process ser utfallet `own_boat_sunk` efter
  steget (`handelser.Watch`, raden `hemkallad` med `skal` `egen_bat`) och säger till lobbyn med en ram (`-1 h
  {"spelare": <ägarens SHA-256>}`, `Area.recall_own`). Lobbyn för in det i `$STATE_DIRECTORY/hemkallade.json` (0600,
  `server/hemkallade.py`, överlever en omstart, hemkallelser äldre än ett dygn faller bort) och låter spelaren vänta
  30 min i verklig tid (`WAIT_S`) innan han går in i ett område igen, alltså innan en ny båt: «hemkallad till Poljarnyj
  efter att ha sänkt en egen båt: en ny båt i världen tidigast den 21 december kl. 14.35 (UTC). Två gånger på ett dygn
  spärrar er från servern ett dygn» (raden `nekad` med `sparr` `hemkallad` i loggen). Andra gången på ett dygn spärras
  nyckeln ett dygn i spärrlistan (A2; `sparr` med `auto` i loggen; en längre spärr som administratören redan satt står kvar), och den spärrade ser skälet: «spärrad från servern
  till … (UTC): två egna båtar sänkta på ett dygn» (skälet bara när servern själv spärrat). Klienten visar beskedet i
  menyn och försöker inte igen. Den som är kvar i området när han kallas hem ser slutet som förut.
- **Tiden i spelarens egen klocka** (UT1, 2026-12-25): nejet till den som väntar eller är spärrad har `kod` (`hemkallad`, `sparrad`),
  `till` (unix-tid) och `mall` (texten med `{tid}`) bredvid `error` (`server/app.py`, `Until`). Klienten skriver tidpunkten i webbläsarens
  tid, uppåt till hel minut (`web/client/src/besked.ts`), och känner igen koden, inte bara textens början. En äldre sida visar `error`,
  i UTC som förut, och mot en äldre server visar den nya sidan samma text, liksom i timmen som upprepas när sommartiden slutar.
- **Takten** (`sim/net.py`, `Room.scale`, i rummets verkliga tid `Room.real_s`): en kapten som inte gett någon order på
  5 min (`IDLE_SCALE_S`; `fel` och närvaron räknas inte) räknas inte när havets takt bestäms; har ingen gett en order
  räknas alla, som förut; ett larm som sänker båtens takt räknas som en order. Och ingen enskild håller havet under tid
  5 (`HOLD_FLOOR`) i mer än 10 min (`HOLD_MAX_S`) när de andra kaptenerna vill högre (alla anslutna i havet, också de
  som inte gett en order på 5 min: den som bett om tid 10 och sedan väntar räknas mot den som håller havet): sedan räknas han som tid 5 (`Seat.lifted`, raden `lyft` i rummets journal) tills han
  själv vill 5 eller mer eller ingen annan vill högre. Hans båt går då i havets takt; ett larm i hans båt sänker den
  inte längre under 5. Klienten säger varför på raden om takten (UT1, `sim/taktfragan.py` `Tempo.faster`, `s.takt.fortare`: `lyft` eller
  `tyst`), så länge havet går fortare än han valt och utan att nämna någon annan. Två kaptener tillsammans kan hålla havet, och den som är ensam i havet styr takten som förut.
- **Borta i 20 minuter** (`server/omrade.py`, `Area._idle`, `IDLE_LEAVE_S`): en kapten som inte rört något på 20 min i
  verklig tid (ingen order, inget `fel` och ingen närvaro: klienten skickar `{"op": "narvaro"}` när kaptenen rör en
  tangent eller musen, högst en gång i minuten och bara i världen; lobbyn tar den ur samma hink som orderna och
  skickar den till området som `touch`) lämnar befälet åt starpom genast, samma väg som en utloggning utan väntan
  (`Area.leave`, raden `ut` med `skal` `overksam`), och anslutningen stängs: «ingen order och ingen tangent på 20
  minuter: starpom har befälet, och båten väntar på er». Platsen blir ledig, båten är kvar hans, och han får den
  tillbaka när han går in igen. Felet har `kod` `overksam` bredvid texten.
- **I hytten är han inte borta** (UT2, 2026-12-25; `sim/net.py`, `Seat.gone_idle`): har kaptenen lämnat över till starpom och är i
  hytten får han vara kvar i 60 min (`CABIN_LEAVE_S`) utan att röra något, så att telefonen kan väcka honom. I tid 10 är det tio timmar i
  havet: mer än det längsta mellan två lägesrapporter, sex timmar, men en glömd flik håller inte platsen och havet över natten. Är havet eller
  världen full av kaptener gäller 20 min som för alla andra; lobbyn säger till haven när världen är full (ordern `fullt`,
  `AreaProcess.tell_full`, vid pulsen var 5:e sekund). Kallar högtalaren honom till centralen är befälet hans igen, och då har han minst 2 min
  (`CABIN_WAKE_S`) på sig innan starpom tar det tillbaka, också om de 60 minuterna går ut under tiden. Undantaget är ett hav eller en värld
  som är full: där gäller 20 min utan påslag. Under de två minuterna räknas larmet som hans order, också om telefonen redan satt tiden till 1: båten är i fara, och
  havet går i tid 1 tills han svarat eller tagits till menyn, men högst fem minuter utan en order (`IDLE_SCALE_S`). Efter 20 min utan att röra något räknas han inte när takten bestäms, varken som den som
  håller havet eller som den som vill fortare (`Seat.dozing`, `Room._live`), om det finns någon annan kapten i havet. Hans båt är inte övergiven medan han
  är inne: dygnet räknas från när han gått. Han kan omplaceras och frågas som de andra; svarar han inte räknas han inte, och
  efter 20 min är han inte heller en av de tre kaptener som en begäran kräver, om han inte själv är den utpekade eller den som begärt.
- **Krisen tippar inte på ett enda skott** (epoken, 7.8, `sim/epok.py`): det krävs två kaptener eller tre händelser, i vilka hav det än är, och spelarna tippar högst ett steg per dygn (världstid). Nycklar
  som gått in från samma nät de senaste sju dygnen är samma kapten (`Guard.same`, i lobbyns minne: glöms när lobbyn startas om). Den
  som skjuter skarpt i fred eller kris utan att vara angripen kallas hem och väntar som den som sänkt en egen båt, också om
  han lämnar båten innan staben hunnit (`Watch._why`, `Watch.left`); den som avfyrar kärnladdningen likaså. Detsamma
  gäller den som sänkt en annan spelares båt, i alla lägen (staben hinner annars först efter 45 s).
  Går torpeden ännu när han lämnar båten eller området stänger står han i sparfilen (`skyttar`, får saknas; `Watch.shooters`)
  tills skottet gått klart, och kallas hem om den träffar.
- **Proven:** `tests/test_mot_sabotage.py` (takten utan order, lyftet efter 10 min, journalen, ensam som förut, närvaron
  som inget annat än närvaro; borta i 20 min till starpom och samma båt tillbaka; hemkallelsen från området till lobbyn
  en gång, väntan och spärren andra gången (som aldrig kortar en längre spärr av administratören), beskedet, klientens
  slutgiltiga fel, bara overksamheten utan väntan; över nätet mot en lokalt startad server: närvaron stänger inget, den
  hemkallade får beskedet, och en egen båt sänkt i områdets process ger lobbyns väntan), och klientens `test/anslutning.test.ts`. Hytten: `tests/test_i_hytten.py`.

### Omplacering genom omröstning (A4, 2026-12-22)

Kaptenerna i ett område kan be staben skicka en annan spelares båt till ett annat område. Reglerna är områdets
(`server/omplacering.py`, `Moves`, ägs av `Area`), orden är radions (`sim/stations/radio/moves.py`), spärren lobbyns.

- **Begäran:** `begär omplacering B-130`. `Area.message` frågar reglerna innan ordern når rummet och lämnar beskedet till
  radion (`Room.move_rule`), som säger nej med skälet: färre än tre kaptener inne (den som sover i hytten räknas inte, se UT2), ingen sådan båt med sin kapten ombord, den
  egna båten, mindre än 15 min i området, en egen begäran den senaste timmen, båten prövad den senaste timmen, eller själv
  omplacerad. Annars sänds den vid nästa sambandstid som en rapport med vanlig pejlrisk. När den är framme prövas reglerna
  igen; faller den då hör kaptenen inget (loggen: `nekad`).
- **Frågan** går till alla anslutna kaptener utom den utpekade och den som begärt, som räknas som ett ja: med tre kaptener
  finns bara en att fråga, och två ja vore annars omöjligt. Den kommer genast, inte vid nästa sambandstid, för svarstiden är
  10 min i verklig tid. Svaret är `staben ja` eller `staben nej`; `ja` och `nej` är besättningens. Svaren sänds inte på
  kortvåg och pejlas inte.
- **Beslutet** när alla som är kvar i området svarat eller tiden är ute: minst två ja och minst två tredjedelar av svaren, och
  ja-rösterna från minst två olika nätadresser (kaptenens beslut 2026-12-22). Vid nej händer inget och ingen får veta något. En omröstning i taget: nästa begäran väntar tyst på sin tur, och
  faller om den som begärde omplaceras eller lämnar området under tiden. Lämnar den utpekade området, eller
  stängs området, är omröstningen avbruten. Timgränserna sparas med området (`omplaceringar` i sparfilen, får saknas).
- **Ordern ut:** området säger till lobbyn (ramen `m`), som sätter en spärr i spärrlistan på 1 h för nyckeln i det området
  (`Ban.omrade`; `k114-admin sparrar` visar den och `hav` tar bort den) och väljer ett grannområde: det närmaste med
  plats, där han inte själv är spärrad, annars det närmaste. Överfarterna går bara till grannar, och från Karibien finns
  bara Firth of Clyde. Båten får stabens order på radion, och starpom lämnar området efter 30 s var den än är, också om
  kaptenen är borta och båten vilar.
- **Kaptenen** följer med i hytten som vid en vanlig överfart. Är området fullt väntar båten vid kanten med starpom, och han
  får felet `{"error": "Omplacerad från …, åter tidigast HH.MM (UTC)", "omplacerad": {omrade, till, bat, vart}}`; klienten
  går till menyn och visar det i spelarens egen tid, också på havets rad tills timmen gått. Går han in i det spärrade
  området får han samma besked.
- **Loggen:** slaget `omplacering` med `vad`: `begaran` (`nekad`), `rost` (`svar`), `utfall` (`ja`, `nej`, `fragade`,
  `omplaceras`, eller `avbruten`) och `utford` (`till`), med hashens början för spelaren och den utpekade och deras adresser:
  `sudo k114-admin logg --typ omplacering`.
- **Två nätadresser:** två spelare i samma hem får båda rösta, men behöver ett ja från en annan adress; den som begär räknas
  som ett ja, med sin adress. Adressen är samma saltade hash som räknar båtarna per adress (`Guard.address`, A1): IPv4-adressen
  eller IPv6-nätet /64, ur `X-Forwarded-For` bakom Caddy. Den tas när ordern ges, så att den som sedan tappar
  förbindelsen eller byter nät räknas rätt, och finns bara i minnet. Öppnas området igen medan en begäran väntar på
  sambandstiden gäller adressen när den kommer fram, och en okänd adress räknas inte som en egen. Faller begäran på detta säger
  ingen något; loggens `utfall` har `skal` `samma_adress` (annars `roster`). En spelare med två nät (telefonens och hemmets) kommer
  förbi: då är timgränserna och loggen skyddet.
- **Proven:** `tests/test_omplacering.py` (varje regel med tre och fyra kaptener, sändningen, uppspelningen, spärren, valet
  av område, fullt, och hela vägen genom en lokalt startad server) och klientens `test/omplacering.test.ts`.

## 4. Webben *(byggt som klienten, M1 och M8; Pyodide-transporten byggdes aldrig)*

Förslaget här var att låta den gamla webben (Textual i Pyodide) köra `RemoteGame` över en websocket i JavaScript.
Det byggdes aldrig: planen (`docs/historik/PLAN_VARLDEN_D3.md`, beslut 1) ersatte det med en egen klient i TypeScript.

- **Klienten** (`web/client/`, M1 och M4) talar direkt med servern över en websocket (`anslutning.ts`) till
  `K114_SERVER`, som byggs in av Pages-workflowen (`adress.ts`; `?server=` i adressen går före, och på localhost
  `ws://localhost:8802/k114`). Samma skärm går mot workern för uppdragen (`ensam.ts`, M6.4). Sedan bytet (M8.2) är den
  startsidan; `flerspel/` skickar vidare dit.
- **Huvudmenyn** har "Gå in i världen", eller "Fortsätt i …" för den som har en båt ute, och världskartan (läget ur `/k114/omraden`, 5.6; `meny.ts`). Bara med
  `?utveckling=1` visas en rad per hav (servern följer det med `--valj-hav`), de äldre uppdragen och **FLERSPEL**: "Övningsduellen – nytt rum" (koden visas medan vi väntar på den andra) och "Gå med i ett rum".
  I verkstaden finns `main.py --anslut` för den lokala servern.
- **Om servern ligger nere** säger menyn det, och uppdragen går som vanligt i webbläsaren (BYTET § 4 punkt 6, provat
  i `e2e/start.spec.ts`).

## 5. Utläggning

Som Ubåtssim (GitHub skickar, servern byter när ingen spelar):

- Ett jobb i `.github/workflows/pages.yml` (eller ett eget) packar `sim/`, `server/`, `pyproject.toml` och
  `uv.lock` och skickar paketet över SSH till `k114-deploy`. Det tvingade kommandot kontrollerar paketet,
  packar upp det som nästa version och kör `uv sync --frozen --extra server` där.
- `k114-byt` byter när `/k114/halsa` visar `"alla_rum": 0`, varje minut tills dess (`k114-byt.timer`); svarar den
  nya inte inom 15 s läggs den förra tillbaka. Läget i `/opt/k114/lage`. Sedan ST4 packas världen först, med tjänsten stoppad
  (Bytet och backningen, nedan; installerat 2026-12-26).
- Ändras protokollet läggs servern ut före sidan; klienten skickar sin protokollversion och servern säger
  ifrån om de inte passar ("Ladda om sidan").
- *Byggt 2026-12-17 (M1.9):* `deploy/` med `installera.sh` (användaren `k114-deploy` med tvingat kommando, sudo
  bara för `systemctl start k114-byt.service`, uv 0.13.15 med kontrollsumma i `/opt/k114/bin`), `k114.service`,
  `k114-deploy`, `k114-byt` med timern, och `packa.py` (`sim/`, `server/`, `pyproject.toml`, `uv.lock` och
  `.python-version`; samma källor ger samma paket). `k114-deploy` tar bara vanliga filer i de mapparna, kör
  `uv sync --frozen --no-dev --extra server --no-install-project` med Python ur `.python-version` (3.12; en annan nekas) under `/opt/k114/utlagg/python` och
  provar att servern går att importera.
  **Vem skriver var** (efter granskningen samma dag: importkontrollen kör paketets kod som `k114-deploy`, så det
  som den användaren äger räknas som paketets): `k114-deploy` skriver bara i `/opt/k114/utlagg` (versionerna i
  `versioner/<kontrollsumma>`, Python, uv:s cache och `nasta`, ett id i en vanlig fil). `/opt/k114` med pekarna
  `aktuell` och `forra`, läget och `misslyckad` ägs av root och skrivs bara av `k114-byt`, som från `utlagg` bara
  läser ett id som kontrolleras (12 hexadecimala tecken, ingen länk) och aldrig skriver där. Hemmet och
  `authorized_keys` ägs av root, så att `restrict` inte kan skrivas bort. `k114-deploy` tar ett lås (`flock`), och
  `pages.yml` avbryter inte en pågående körning, och stegen med rör körs med pipefail. En version som inte svarade
  prövas inte igen förrän nästa utläggning (id och utläggningens nummer i `nasta`). `k114-deploy` säger själv hur
  det gick för just sin version (utlagd, väntar eller fel) och avslutar med fel bara vid fel.
  **Återställning** om ett paket eller ett beroende kan ha varit fientligt: koden i `utlagg` (Python, uv:s cache,
  en kvarlämnad process) överlever nästa utläggning. Som root: `systemctl stop k114 k114-byt.timer;
  pkill -KILL -u k114-deploy; rm -rf /opt/k114/utlagg /opt/k114/aktuell /opt/k114/forra /opt/k114/misslyckad`, kör
  `deploy/installera.sh` igen och lägg ut på nytt (`pages` i Actions). Ett oförändrat paket ger "oförändrad".
  **När `deploy/k114.service` (eller någon annan fil i `deploy/` utom `packa.py`) ändrats** räcker ingen utläggning: `k114-deploy`
  och `k114-byt` byter bara koden. Kopiera `deploy/` till servern och kör som root `sh installera.sh "<publik nyckel>"` igen
  (samma nyckel som i `/home/k114-deploy/.ssh/authorized_keys`). Den startar inte om tjänsten: gör det **före** utläggningen, så
  startar bytet den, eller kör `systemctl restart k114` när ingen spelar. **V4 kräver det** (`MemoryMax` 1G ⇒ 1536M).
  Detsamma gäller `deploy/k114-backa`, `deploy/k114-gemensamt` och `deploy/k114-admin` (`/usr/local/bin/`): **allt installeras för hand efter varje ändring.** Det glömdes en
  gång: tjänsten gick i över ett dygn med filen från före M5, utan `StateDirectory`, och sparade inget (rättat för hand
  2026-12-21 06.54). Sedan U2 säger provet efter utläggningen det (nedan).
  Kontrollera med `systemctl show k114 -p MemoryMax,StateDirectory`: `StateDirectory=k114`, och `MemoryMax`: `1610612736`. Under 1 GB släpper lobbyn in åtta kaptener i världen, inte tolv.
  Bytet väntar på `"alla_rum": 0`, alltså också öppna hav (`Server.health`) och rum där starpom väntar på en kapten som tappat anslutningen, inte bara `"rum": 0`. Jobbet `server` i
  `pages.yml` skickar paketet före sidan och hoppas över tills hemligheterna finns. Väntar servern på att rum ska
  stängas publiceras sidan ändå (en varning i Actions); har protokollet ändrats säger sidan då "servern har en annan
  version" tills bytet. Kontrollen utifrån kräver K-114:s hälsa (`"alla_rum"`), inte bara ett svar. Provat lokalt med låtsad
  systemctl: väntan på rum, byte, oförändrat, återställning av en version som inte startar, och avvisade paket
  (`tests/test_deploy.py`). På servern sedan 2026-12-17 (1.10): första versionen kom genom `pages`, hälsan svarar
  utifrån, en websocket från `https://thohig.github.io` öppnas och andra `Origin` får 403.

### Sparfilerna provas före utläggningen (U1, 2026-12-21)

Servern som läggs ut öppnar världarna som den förra sparade. Går en fil inte att läsa börjar världen om, och kaptenerna
förlorar sina båtar. Därför kräver jobbet `server` i `pages.yml` att `sparprov` gått igenom (`needs`): faller det, eller
går det inte att köra, läggs varken servern eller sidan ut. Samma prov går i `tester.yml`, så `tests/ci.py` visar det
före en push till main. Båda anropar `.github/workflows/sparprov.yml`. För hand, med koden i den kopia det körs från:

```bash
uv run python kalibrering/sparprov.py --fran 9856930     # den utlagda commiten
uv run python kalibrering/sparprov.py                    # den som pages.yml senast lade ut (frågar gh)

# går den utlagda versionen på en annan Python (3.15.3 till och med utläggning 14) byggs de gamla filerna med den:
UV_PROJECT_ENVIRONMENT=/tmp/k114-3.15 uv sync --frozen --no-dev --extra server --no-install-project --python 3.15.3
uv run python kalibrering/sparprov.py --fran 0f741c17 --python-gammal /tmp/k114-3.15/bin/python
```

- **De gamla filerna** byggs av den gamla koden själv (`git archive` av commiten i en tillfällig mapp): varje område den
  versionen har, spelat en halvtimme med kaptener ombord, med starpom och i vila, två par som seglar ihop (ett med sitt uppdrag, ett som är slut), order på väg, en markering, en båt på
  väg till varje granne (`overfarter.json`), en överfart som lobbyn inte kvitterat och en spärrad och en hemkallad
  spelare. Inget hämtas från servern. *Varför inte en sparad fixtur:* den måste förnyas vid varje utläggning, och den
  gång det glöms provas fel version. Så här följer filen alltid den version som faktiskt ligger ute.
- **Varje område** öppnas med den nya koden: samma epok, båtar, platser och ägare, kaptenerna får sina båtar, havet spelar
  vidare i tid 10 med ja-botar och världsoraklet, sparas och läses igen. **Lobbyn** (den riktiga servern på 127.0.0.1)
  startar med alla filerna, och kaptenerna går in över websocket; båtarna på väg kommer fram.
- **Ett område som tagits bort:** servern startar, filen ligger kvar orörd, och kaptenen med en båt där får ett svar och en
  ny båt i ett öppet område. En båt på väg därifrån kommer fram, eller så blir det en varning att den är borta.
- **Ska världen börja om** höjs `sim.state.EPOCH` i samma ändring. Provet godtar det och ser att den gamla världen arkiveras
  och att kaptenen får veta det. Utan höjningen faller provet, också när orsaken är fler platser i området
  (`omrade.BOATS`: ett hav byggt för färre båtar öppnas inte).
- **Felkoder:** 0 allt gick, 1 en gammal fil går inte att läsa eller spela, 2 provet gick inte att köra. Larmen per båt
  (oraklets regel 7, till exempel tjat) är varningar: de gäller spelet, inte filen.
- **Vilken commit som ligger ute** står i namnet på körningen (`run-name` i `pages.yml`); provet tar den senaste körningen
  vars steg `Skicka` gick bra. Väntar servern på att rum ska stängas kan en ännu äldre version gå där: då provas inte den.
- `tests/test_sparprov.py` har en sparad fil i formatet från 2026-12-21 (`tests/data/sparprov/`), som ska gå att läsa framöver.

### Bytet och backningen (ST4, 2026-12-25)

**Installerat på servern 2026-12-26**, medan utläggning 14 låg ute; steg 1–3 stämde, och tjänsten startades inte om. Skripten är också provade på en egen dator och under systemd i en Linuxbehållare (nedan,
Prövat). Checklistan gäller nästa gång skripten ändras: installationen ändrar inget i spelet, rör varken världen eller pekarna och startar inte om tjänsten.

**Installera, när ingen spelar och inget byte väntar.** På datorn, i repots mapp med den version som ska installeras (`main` har den först när utläggning 15 är inne):

```bash
test -f deploy/prova.sh && git log -1 --oneline -- deploy                      # finns, och är den granskade
ssh <administratören>@<servern> rm -rf k114-skript
scp -r deploy <administratören>@<servern>:k114-skript
ssh <administratören>@<servern>
```

På servern. **1. Före** (läser bara; stämmer något inte: installera inte, fråga):

```bash
cat /opt/k114/lage; curl -fsS http://127.0.0.1:8802/k114/halsa; echo          # "utlagd: …", inget "väntar"; "alla_rum": 0
systemctl show k114 -p MemoryMax,CPUQuotaPerSecUSec,StateDirectory,ActiveEnterTimestamp,DropInPaths
#   MemoryMax=1610612736, CPUQuotaPerSecUSec=1.5s (kan stå som 1.500000s), StateDirectory=k114, inget i DropInPaths. Är någon gräns LÄGRE höjer installationen den, genast: fråga först
diff /etc/systemd/system/k114.service ~/k114-skript/k114.service               # bara raden med /opt/k114/flyttar, och kommentarer
df -h /opt; sudo du -sh /var/lib/private/k114                                  # ledigt: minst tre gånger världen, och 1 GB
```

**2. Installera** (de gamla filerna undan först, bara om de inte redan är det; `installera.sh` provar skripten med serverns egna verktyg i en tillfällig mapp, en halv minut, innan något ändras). Avbryts det:
kör hela steget igen.

```bash
sudo test -e /root/k114-skript-fore.tar || { sudo tar -C / -cpf /root/k114-skript-fore.ny usr/local/bin/k114-deploy usr/local/bin/k114-byt usr/local/bin/k114-admin \
  etc/systemd/system/k114.service etc/systemd/system/k114-byt.service etc/systemd/system/k114-byt.timer etc/sudoers.d/k114-deploy home/k114-deploy/.ssh/authorized_keys \
  && sudo mv /root/k114-skript-fore.ny /root/k114-skript-fore.tar; }
NYCKEL=$(sudo sed -n 's/^restrict,command="[^"]*" //p' /home/k114-deploy/.ssh/authorized_keys); echo "$NYCKEL"      # en rad: ssh-ed25519 …
sudo tar -tf /root/k114-skript-fore.tar && sudo sh ~/k114-skript/installera.sh "$NYCKEL"      # åtta filer, och sist: "Klart. Tjänsten är inte omstartad; …"
```

**3. Kontrollera**, en dryg minut senare:

```bash
systemctl show k114 -p MemoryMax,CPUQuotaPerSecUSec,StateDirectory,ActiveEnterTimestamp       # exakt som i 1: samma gränser, inte omstartad
systemctl show k114-byt.service -p ReadWritePaths,TimeoutStartUSec,Result      # /var/lib/private/k114 med, 5min, success
systemctl list-timers k114-byt.timer                                           # nästa inom en minut
cat /opt/k114/lage; curl -fsS http://127.0.0.1:8802/k114/halsa; echo           # som i 1
sudo k114-backa                                                                # "Det finns ingen kopia av världen …": rätt, tills nästa byte
```

**4. Efter nästa utläggning:**

```bash
cat /opt/k114/lage                                                             # "utlagd: … (kopia av världen: …)"
sudo ls -l /opt/k114/kopior                                                    # en fil, bara root läser
/opt/k114/aktuell/.venv/bin/python -V                                          # 3.12 (den förra, som k114-backa går till, har kvar sin egen: 3.15.3)
sudo k114-backa                                                                # visar versionen och kopian, gör inget
```

Kopiorna som tagits för hand i `/root` före varje utläggning (`k114-fore…`) har kaptenernas text och gallras inte av något skript: ta bort dem som är äldre än 15 dygn (§ 3).

**Återgång till de gamla skripten**, om installationen krånglar. Raderna hänger ihop: går en inte stannar det där, och det sista startar timern igen. Kommer inte "De gamla skripten är tillbaka":
finns `byter`, `backar` eller `flyttar` (de gamla skripten känner inte till dem), vänta en minut och kör om (står de kvar säger `lage` varför); annars kör `installera.sh` igen (de två sista raderna i 2, utan `tar -tf`), så är de nya hela.

```bash
sudo systemctl stop k114-byt.timer
[ -z "$(ls /opt/k114 | grep -Ex 'byter|backar|flyttar')" ] \
  && sudo tar -C / -xpf /root/k114-skript-fore.tar && ! grep -q k114-gemensamt /usr/local/bin/k114-byt \
  && sudo rm -f /usr/local/bin/k114-backa /usr/local/bin/k114-gemensamt \
  && sudo systemctl daemon-reload && echo "De gamla skripten är tillbaka"
sudo systemctl start k114-byt.timer
ls /opt/k114                                                                   # finns kopior gallrar inget den längre: nedan
```

Kopiorna där har kaptenernas text. Ta bort dem för hand senast 15 dygn efter den nyaste (§ 3): `sudo rm -rf /opt/k114/kopior /opt/k114/losa`. `k114-skript-fore.tar` gäller bara den här installationen: ta
bort den när steg 4 stämmer. Tjänsten startas inte om av återgången heller. En utläggning som gått snett backas inte så här, utan med `k114-backa`.

- **Bytet från Python 3.15 till 3.12:** servern har gått på 3.15.3, för `k114-deploy` från före ST4 tog den nyaste som fanns. Det första ändrade paketet efter installationen byggs med 3.12; ett oförändrat
  ger "oförändrad", och ett som redan byggts med de gamla skripten byggs inte om. **Prövat 2026-12-26** på en Mac: filer skrivna av utläggning 14
  under 3.15.3 öppnas, spelas 25 minuter och sparas av samma kod under 3.12.16, och öppnas sedan igen och spelas vidare under 3.15.3; och filer byggda under 3.12.16 öppnas och spelas under 3.15.3. Tre frön, fyra hav och två pass, och lobbyn
  med båtarna på väg: samma båtar, ägare och epok varje gång. Hela kedjan också, med riktig uv och riktig server: utläggning 14 med de gamla skripten (3.15.3), nästa version med de nya (3.12.16, kopian 5,5 MB) och `k114-backa --ja`
  (3,4 s) till 3.15.3 igen, med samma båtar i alla hav. Koden var densamma på båda sidor: utläggning 15:s egen kod provas med sparprovet och `--python-gammal` (ovan) när den är hopslagen.
- **Bytet** (`k114-byt`, när inget rum finns): stoppa tjänsten (haven sparas), packa världen till `/opt/k114/kopior/<tid>-<den gamla versionens
  id>.tar`, flytta pekaren, starta. Kopian får sitt namn först när den är hel och läst tillbaka: en halv ersätter aldrig en gammal. Tjänsten är nere några sekunder.
- **Hinner tjänsten inte svara** på hälsan inom 3 s väntar bytet ("väntar: …, servern hinner inte svara (försök 2 av 5)"): någon kan vara inne. Femte gången i rad, efter ungefär fyra minuter, räknas den som nere
  och byts ut. Lyssnar ingen alls byts den direkt.
- **Kopiorna:** en per version (den nyaste), de tre senaste, högst 15 dygn (medan ett avbrutet byte eller en avbruten backning väntar tas ingen bort för sin ålder: den kan vara den enda hela världen). Bara root läser dem (0700 och 0600). Vad som är med, och varför så länge: § 3, Spelarnas text.
- **Går något fel** startas den förra versionen igen och skälet står i `/opt/k114/lage` ("fel: … byttes inte, kopian av världen: packningen
  misslyckades (full disk?)"): full disk, en trasig kopia, en packning över 45 s, en tjänst som inte går att stoppa, en ny version som inte svarar. Den nya prövas då
  inte igen förrän vid nästa utläggning, så tjänsten stoppas inte varje minut; samma version igen: kör om `pages` i Actions. En ny version som startade men
  inte svarade kan ha skrivit i världen (lobbyn läser och sparar `varldslaget.json` innan den lyssnar), fast ingen kunnat gå in: då läggs kopian från före bytet tillbaka
  innan den förra startar. Kopian tas inte heller om världen är över 500 MB eller disken har mindre än tre gånger så mycket ledigt. Går det inte att skriva i `/opt/k114` stoppas inget alls.
- **Dödas bytet mitt i** (systemds gräns, 5 min) startar skriptet själv den förra. Hinner det inte (strömavbrott) gör nästa körning det, inom en minut, eller två efter att datorn startat (`/opt/k114/byter`
  har vägen tillbaka). Svarar tjänsten redan då rörs den inte.
- **`sudo k114-backa`** visar vilken version och vilken kopia det blir, vad som försvinner, vilka hav som sparats sedan dess och hur många som är inne, och gör
  inget. **`sudo k114-backa --ja`** gör det: tjänsten stoppas, det som går nu packas som en egen kopia, världens filer byts mot kopians, den förra versionen startas, och den
  nya prövas inte igen förrän vid nästa utläggning. Går något fel, eller svarar den gamla inte, läggs allt tillbaka och den nuvarande går som förut. Går filerna inte att
  lägga tillbaka står tjänsten still, läget säger vilken kopia som är världen, och `k114-byt` försöker igen varje minut. Väntar en ännu nyare version stoppas den också, och skriptet säger vilken. Dödas det mitt i gör `k114-byt` det
  inom en minut. Skriptet och timern delar ett lås (`/opt/k114/las`), så timern behöver inte stoppas. En gång till backar inte ett steg till: då säger det att ingen förra version finns.
- **En väg tillbaka:** backningen, ångrandet och ett byte som misslyckats använder samma `lagg_tillbaka` (`k114-gemensamt`): stoppa, packa upp kopian i en mapp som bara root når, ta
  bort världens filer, flytta in kopians. Går tjänsten inte att stoppa flyttas inget. Medan filerna flyttas finns `/opt/k114/flyttar`, och då startar systemd inte tjänsten
  (`k114.service`), inte heller om datorn startar om: `k114-byt` gör om steget från början. Går tjänsten redan när `k114-byt` kommer rörs den inte.
- **Havens egna kopior** (`omraden/kopior`) följer inte med tillbaka och rörs inte, utom av ett hav som öppnats först efter kopian: de flyttas till `/opt/k114/losa` (bara root läser) och tas bort när backningen gått igenom; ångras den läggs de tillbaka (går det inte ligger de kvar där i högst 15 dygn, och läget säger det). Den gamla versionen hade annars öppnat havet
  ur dem, och en båt som gått dit hade funnits på två ställen.
- **Root i tjänstens mapp:** skripten går som root utanför tjänstens lås, och datamappen kan tjänsten skriva i. De tar därför bara vanliga filer med vanliga namn i roten och `omraden/`,
  säger nej om någon av de två mapparna är en länk (en länk i en fils ställe tas bort), och packar upp i `/opt/k114/backning`, aldrig i datamappen.
- **En halv värld** (läget säger det, och tjänsten står still): filerna flyttades när datorn dog, och anteckningen om vilken kopia som gäller gick förlorad, eller så är versionen som världen hör
  till borttagen. Inget byte görs ovanpå den. Saknas versionen: lägg ut den igen, så gör nästa minut klart. Saknas anteckningen: `ls -l /opt/k114/kopior` och `readlink /opt/k114/aktuell`; med
  `k114-byt.timer` stoppad, packa upp den nyaste kopian av den versionen enligt *Att backa en utläggning för hand* (steg 2, men med den kopian), ta bort `/opt/k114/flyttar`, starta `k114` och sedan timern.
- **Finns ingen kopia** (före installationen, eller äldre än 15 dygn) säger skriptet nej. Då gäller stegen för hand nedan.
- **Prövat med riktiga filer** på en egen dator: Karibien sparat av version 6 (`967438b6`), bytet, öppnat och sparat av den nya koden (format 8), `k114-backa --ja`, och version 6
  öppnar havet med samma fyra båtar och ägare. Bytet tog 1,3 s.
- **Prövat under systemd 2026-12-25** (Ubuntu 24.04, systemd 255 i en behållare; `StateDirectory`, `DynamicUser` och tjänstens lås som på servern, utläggningen genom riktig ssh): från den
  gamla installationen till den nya, med en ändrad `k114.service` som `installera.sh` lade tillbaka utan att starta om tjänsten; bytet med kopia (ungefär en sekund nere), väntan på öppna hav, en trasig
  version och `k114-backa --ja` (1,3 s), med samma båtar, ägare och filrättigheter; full disk (kopiorna, inoderna och hela `/opt/k114`); en packning som hänger till systemds gräns; 120 dödade byten
  och backningar på slumpade ställen; och ett strömavbrott medan filerna flyttas, där tjänsten står still tills timern lagt tillbaka världen, två minuter efter starten.
- **Serverns verktyg är andra än behållarens:** den har Ubuntu 26.04, där flera av grundverktygen (coreutils, sudo) är nyskrivna i Rust. Därför kör `installera.sh` först `deploy/prova.sh`: bytet med
  rum öppna och stängda, kopian, en version som inte svarar och backningen, med serverns egna verktyg men låtsad tjänst och värld i en tillfällig mapp. Faller det avbryts installationen, och inget är ändrat. För hand: `sh prova.sh`.
- **Installationen på en server som går:** varje fil byts i ett steg, så ett byte eller en utläggning som redan kör läser klart sin gamla fil; enheterna läggs in före skripten. Gränserna i `k114.service` gäller genast,
  också för den som går: därför jämförs de före. `tests/test_deploy.py` kör `installera.sh` mot en låtsad server med en värld, pekare och en version som väntar: allt är orört efteråt.
- **Vad som inte gick att pröva där:** serverns egen dator och Caddy, dess systemd och cgroup v2 (behållaren har v1, så `MemoryMax` och `CPUQuota` är lästa men inte
  belastade), ARM, och ett verkligt strömavbrott med skivans cache. Är hela `/opt/k114` full går inte heller läget att skriva: tjänsten går, men `lage` säger det gamla.

### Att backa en utläggning för hand (2026-12-24)

Så här görs det utan `k114-backa`, och därför behövs kopian. När ST4 är installerat är det här reserven.

En äldre version läser inte en nyare sparfil: havets format står i filen (`sim.state.FORMAT_VERSION`: 8 sedan det första uppdraget i utläggning 10, 7 sedan utläggning 7, före den 6) och
migreringarna går bara framåt. Att bara byta tillbaka koden tar därför båtarna från kaptenerna. **Prövat 2026-12-24** på en egen dator: filer
byggda av version 6 (`967438b6`), öppnade och sparade av den nya, och sedan version 6:s server på samma mapp:

| Mappen version 6 får | Vad den gör |
|---|---|
| havens filer i format 7, en kopia i format 6 i `omraden/kopior/` | servern startar ("sparfilens version 7 är nyare än koden (6)" i loggen), filen läggs i `omraden/arkiv/<nyckel>-olasbar-<tid>` och havet öppnas ur kopian. Kaptenerna har sina båtar, som de var då. Båtarna som kommit fram från ett annat hav efter kopian är borta, för `overfarter.json` har dem som framme |
| detsamma, men alla kopior är i format 7 (den nya har gått i tolv timmar med någon inne: `BACKUPS`) | servern startar, men **havet börjar om**: filen och kopiorna går till `omraden/arkiv/<nyckel>-epok<n>-<tid>/` och alla får en ny båt med beskedet om driftsättningen |
| mappen som den var före utläggningen | allt som då: båtarna, ägarna, och båtarna på väg kommer fram |

Servern stannar alltså aldrig på en för ny fil, och säger inget utom i loggen. Hittar den gamla versionen läget `avtal` i `varldslaget.json` läggs
också den filen undan (`.olasbar-<tid>`) och läget tas ur havens. Därför: **ta en kopia av hela mappen före varje utläggning**, inte bara när
`FORMAT_VERSION` höjs, och lägg tillbaka den *innan* den gamla versionen startar. En ny klass i det som sparas gör filen lika oläslig med samma nummer.

**Utläggning 14 till 13** (prövat 2026-12-26; formatet är 8 i båda): 13 läser ett hav där ingen seglat ihop, men inte ett där två någon gång gjort det, också om paret är slut
("sim.paret:Company finns inte"): då öppnas en kopia från före det första paret, och finns ingen börjar havet om för alla där. Med världen från före bytet (`k114-backa`, eller för
hand nedan) finns alla båtar som de var då. Paren är borta, och en kamrat som fick sin båt efter kopian får en ny. Sparprovet stoppar en push av 13:s kod sedan det bygger par.
`FORMAT_VERSION` höjdes inte för det: då hade 13 inte läst något hav alls, inte heller de utan par.

Kommandona för filerna är prövade med version 6 på en egen dator och
`misslyckad` i `tests/test_deploy.py`; på servern är de inte körda. Som root:

```bash
# före utläggningen, när ingen spelar (stoppet sparar haven)
D=/var/lib/private/k114
systemctl stop k114 && tar -C $D --exclude=./admin.sock -cpf /root/k114-fore.tar . ; systemctl start k114

# backa: 1. stoppa tjänsten och bytet (timern hade annars bytt fram igen inom en minut)
systemctl stop k114-byt.timer k114-byt.service k114
# 2. undan med det nya (det ligger kvar i /root/k114-efter), och tillbaka med kopian. Loggen, saltet och spärrarna står kvar som de är
mkdir /root/k114-efter
cd $D && find . -mindepth 1 -maxdepth 1 ! -name logg ! -name salt ! -name sparrar.json -exec mv {} /root/k114-efter/ \;
tar -C $D --exclude=./logg --exclude=./salt --exclude=./sparrar.json -xpf /root/k114-fore.tar
# 3. den förra versionen, och den nya prövas inte igen förrän vid nästa utläggning
readlink /opt/k114/forra                                          # ska vara den gamla versionens mapp
ln -sfn "$(readlink /opt/k114/forra)" /opt/k114/aktuell
head -n 1 /opt/k114/utlagg/nasta > /opt/k114/misslyckad
# 4. starta, och se att haven öppnas ur sina egna filer
systemctl start k114 && sleep 5 && curl -fsS http://127.0.0.1:8802/k114/halsa
journalctl -u k114 -n 50 | grep -E "nyare än koden|epok .* slut"  # ska inte ge något
systemctl start k114-byt.timer
```

- **Hela mappen, inte bara `omraden/`:** båtarna på väg (`overfarter.json`), världens datum och läge (`varldslaget.json`) och hemkallelserna hör
  till samma ögonblick. Läggs bara haven tillbaka försvinner båtarna som var på väg då och har kommit fram sedan dess.
- **Spelarna förlorar** allt sedan kopian: resor, rapporter och träffar, och världens dag går tillbaka. En båt som sänkts sedan dess lever igen. En
  båt som börjat efter kopian finns inte: kaptenen får en ny. Den som flyttat sin båt till en annan webbläsare sedan dess har den i den förra igen.
- **Finns ingen kopia** är säkerhetskopiorna i `omraden/kopior/` reserven, och bara de som är från före utläggningen. Backa då inom
  tolv timmar, eller rätta framåt i stället: den nya versionen läser alla äldre filer.
- **Sidan** backas inte av det här: Pages har kvar den nya klienten. En push av den gamla koden stoppas av `sparprov` (den läser inte den utlagda
  versionens filer), och det är rätt så: rätta framåt.

### Provet efter utläggningen (U2, 2026-12-22)

Sist i `pages.yml` går jobbet `prov` (`kalibrering/utlaggningsprov.py`), över samma vägar som spelarna och utan ssh. Faller det
blir körningen röd och raderna säger vad. Utläggningen är då redan gjord och inget läggs tillbaka av sig självt.

- **Sidan:** titeln, klientens huvudfiler (200), `k114.zip` (404: den gamla webben) och att `app.js` pekar på servern.
  `app.js` och `worker.js` har den utlagda commiten i första raden (`K114_COMMIT` i bygget, `--commit` till provet), så den
  förra sidan godtas inte. Pages får 180 s på sig att visa den nya.
- **Hälsan:** `/k114/halsa` har `"tillstand"` (servern har en datamapp den kan skriva i) och `"las"` (den håller `lobby.lock`
  där). Är något av dem falskt sparas varken världen, spärrarna eller loggen, och **tjänstens fil på servern behöver
  installeras om för hand** (ovan, `installera.sh`).
- **Områdena:** alla hav finns i `/k114/omraden`. Släpper servern in färre än tolv kaptener är det en varning: tjänstens minne
  är under 1 GB, alltså troligen den gamla tjänstefilen.
- **En bot** i ~30 s, två anslutningar: en ny anonym nyckel går in i ett hav, ber om tid 10 och `läget`, loggar ut, får samma
  båt tillbaka med samma nyckel (starpom hade befälet), avbryter patrullen och loggar ut. Platsen är då ledig igen.
- **De andra spelarna** ska märka så lite som möjligt. Boten går bara in där en plats är ledig (`"ledig"` i `/k114/omraden`),
  så att den aldrig tar en frånvarande kaptens plats (7.10), och aldrig i ett hav som står stilla med en frånvarande kaptens
  båt kvar i det (`"vilar"`: ingen sådan båt finns): havet hade börjat gå, med hans båt under starpom. Menyn läser inget av
  dem. Boten är en spelare som andra: staben väljer havet (UT9). Den läser stabens ordning (`staben` i `/k114/omraden`) och går in som ny eller van
  kapten, där havet som står först duger, helst ett där ingen är inne; är någon inne ser han en båt till i havet en stund. Duger inget av de två blir det
  en varning, och spelet i världen är då inte provat (förut valde den bland alla fyra, så varningen kan komma något oftare). Faller provet mitt i avbryter boten
  patrullen om den är ansluten; annars ligger båten kvar tills någon behöver platsen.
- **Varningar, inte fel:** världen är full, A1:s gränser släpper inte in boten (Actions adresser delas), eller servern väntar på
  att rummen ska stängas (`ny` från jobbet `server`): då kan den förra versionen gå, och den provas så långt det går. Saknar den ett nytt hav
  är det en varning, och har den ett annat protokoll (`"proto"` i hälsan) också, och boten går inte in.
- Serverns värd kommer ur variabeln `K114_SERVER` och skrivs aldrig ut. Är den tom provas bara sidan.

Lokalt med samma skript:

```bash
uv run python -m server --data /tmp/k114
uv run python kalibrering/utlaggningsprov.py --server ws://127.0.0.1:8802      # också --sida http://localhost:8000
```

Tester: `tests/test_utlaggningsprov.py` (boten mot en lokalt startad server med gränserna på, `--slow`).

## 6. Mätningarna bakom gränserna

Med botar (`kalibrering/duell_ovning.py` mot servern): minne per rum och process, processor per rum i tid 1
och tid 8, trafik per spelare och timme. Gränserna i `k114.service` och tabellerna i serverrepot sätts efter
det. Grov gissning: < 1 ms per båt och spelsekund, några kB/s per spelare.

*Uppmätt 2026-12-17* med `kalibrering/server_matning.py` (botar i övningsduellen, två per rum, 60 s per körning,
på en Mac med Apple-processor; Hetzners kärnor är troligen långsammare, räkna med det dubbla):

| rum | tid | minne (topp) | processor | ms per båt och spelsekund | trafik per spelare (deflate) |
|---|---|---|---|---|---|
| 4 | 1 | ~50 MB | 1 % | 1,6 | 0,3 kB/s, ~1 MB/h |
| 4 | 10 | 54 MB | 5 % | 0,7 | 1,0 kB/s, ~3,4 MB/h |
| 20 | 1 | 57 MB | 6 % | 1,5 | 0,3 kB/s, ~1 MB/h |
| 20 | 10 | 72 MB | 17–26 % | 0,4–0,7 | 0,95 kB/s, ~3,3 MB/h |

Processen börjar på ~40 MB, och varje rum lägger till 1–3 MB. Med lobbyns tak på 20 rum räcker `MemoryMax=256M`
(som Ubåtssims) med god marginal, och `CPUQuota=100%` lämnar gott om plats för de andra spelen. Trafiken är
uppskattad med deflate per anslutning. Okomprimerat är det 9 kB/s i tid 1 och 36 kB/s i tid 10, och första
sjökortet kommer utöver det. Gränserna i lobbyn (`MAX_ROOMS` 20, 3 anslutningar per adress) behöver inte ändras.

*Mätt på servern 2026-12-17* (Hetzner CX23, ett rum med två botar från Macen, 5 min per körning,
`server_matning.py 1 <tid> 300 --mot wss://<namn>/k114 --stats "ssh … systemctl show k114 …"`; inga andra rum):

| tid | tjänstens minne | processor | ms per båt och spelsekund | ut från tjänsten per spelare | ping (median, p95) | besättningens svar |
|---|---|---|---|---|---|---|
| 1 | 35–37 MB | 0,9 % | 4,8 | 2,4 kB/s, ~8,7 MB/h | 27 ms, 32 ms | ~3 s |
| 10 | 36–41 MB | 3,5 % | 1,8 | 13,4 kB/s, ~48 MB/h | 27 ms, 32 ms | ~0,26 s |

- **Processorn och minnet** stämmer med Macen (per båt och spelsekund ungefär det dubbla i tid 1, som väntat;
  i tid 1 är det mest fast kostnad per sekund). 20 rum i tid 10 blir ~35–50 % av en kärna, inom `CPUQuota=100%`.
- **Trafiken var ~9 gånger uppskattningen.** websockets komprimerar som standard med ett fönster på 12 bitar
  (4 kB) och memLevel 5; en sändning är ofta större än 4 kB, så den förra gick inte att återanvända. Med samma
  inställning räknade skriptet lokalt 2,3 kB/s (`kB_s_per_spelare_deflate_12`), med hela fönstret 0,3. Därför har
  servern nu hela fönstret (`server/app.py`, `DEFLATE`, ~300 kB per anslutning), och `tests/test_server.py` vaktar
  det. Mätas om på servern när det är utlagt. Siffran gäller trafiken till Caddy över 127.0.0.1; TLS lägger till lite.
- **Fördröjningen:** pingen fram och tillbaka från Sverige är ~27 ms. Besättningens svar ("Jest …") kommer
  genom rapportkön några spelsekunder efter ordern, med flit; det är spelets takt, inte nätets.
- 15 TB i månaden räcker även med den gamla siffran till tusentals spelartimmar i tid 10; trafikvakten behöver inte ändras.

*Mätt efter bytet 2026-12-20* (M8.6, `docs/BYTET.md` § 6): **klienten på Pages** med `web/client/mat_pages.mjs`
(siffrorna i `web/README.md`, "På Pages"). Startsidan hämtar 0,36 MB till menyn, som syns efter 0,1–0,2 s; menyns ljud
(0,95 MB) kommer efteråt. Första uppdraget hämtar Pyodide och numpy (8,1 MB, jsDelivr) och `k114-sim.zip` (0,6 MB) och
står på fjärrskrivaren efter ~4,5 s kall och ~3,9 s varm, i Chromium och WebKit. Ingenting av det går genom servern:
bytet flyttar inga uppdrag dit.

**Serverns last och trafik en vecka efter bytet** kan inte mätas förrän veckan gått: en punkt i `docs/TODO.md` (Köra om,
2026-12-27). Det som ska läsas på servern: `systemctl show k114 -p CPUUsageNSec,MemoryPeak,MemoryCurrent,
IPIngressBytes,IPEgressBytes,ActiveEnterTimestamp` (räknarna börjar om när tjänsten startas om, så per dygn sedan
`ActiveEnterTimestamp`), `/k114/halsa` och `/k114/omraden` några gånger om dagen, och journalens rader om fulla
områden och tappade anslutningar. Jämförs med tabellerna ovan och med målet för världen (planens 3.7 och 3.14: 8 båtar,
~½–¾ kärna och ~120 MB inom 256 MB och 100 %); större `CPUQuota` eller server är ett beslut efter det (`BYTET.md` § 7).

*Tolv kaptener i världen, mätt på Macen 2026-12-22* (7.10, `kalibrering/omraden_last.py`, servern startad lokalt, en bot per
båt i tid 10, `ja` var 20:e s, kurs var 30:e spelminut, med det fasta kortet som klienten; processorn efter 10 spelminuter):

| kaptener | hav | speltid | minne per hav, slut | lobbyn | allt (topp) | processor | takten de fick |
|---|---|---|---|---|---|---|---|
| 8 + 4 | Karibien, Norska havet | 6 h | 174 + 121 MB | 60 MB | 358 MB | 0,38 kärna | 8,8 och 9,5× |
| 6 + 6 | Karibien, Norska havet | 3 h | 127 + 121 MB | 60 MB | 308 MB | 0,29 kärna | 9,2 och 9,3× |
| 3 + 3 + 3 + 3 | Karibien, Norska havet, Barents, Clyde | 3 h | 100 + 89 + 95 + 206 MB | 59 MB | 556 MB | 0,34 kärna | 9,4–10,0× |

- **Öppningen:** Karibien med 8 båtar efter 6 h, medan de 4 i Norska havet spelar: 217 MB i området och 403 MB i allt som
  högst, hälsningen efter 1,2 s. Minnet går inte tillbaka (360 MB efteråt).
- **Minnet följer båtarna i filen, inte kaptenerna som är inne.** Fyra hav med 8 båtar var, spelade 4 h (32 botar, taket
  lyft i mätningen) och sparade; sedan servern om och 12 kaptener in samtidigt, 3 per hav: 866 MB som högst och 757 MB efter
  5 min. Det var det värsta en omstart kunde ge med tolv före passen, och därför var gränsen 1 GB. 512M räcker inte ens för 3 i varje hav.
- **Med de spelade passen** (V4, 2026-12-23, samma container): fyra hav med 32 båtar och två pass med 4 var, ~4 h, sedan servern om och 12 kaptener
  in samtidigt. Mätt två gånger: 937 och 917 MB som högst, 904 och 877 efter; utan passen 795 och 752. Summan räknar delat minne en gång per process.
  Räknat en gång (PSS): 799 MB med passen och 692 utan. Målet var 900 MB. Kaptenen höjde gränsen till **1,5 GB** 2026-12-23 (`MemoryMax=1536M`); under
  1 GB släpps som förut bara åtta kaptener in. Processorn med 12 kaptener i tid 10: 0,51 kärna med passen (6 områden × 2), 0,54 utan (4 × 3), alltså
  samma uppskattning för servern som förut (0,7–0,95, högst 1,2).
- **Clyde var dyrast:** 206 MB med 3 kaptener och ~400–440 MB med 8 (Karibien ~160): sjökortets många delar, som servern höll per båt
  (`remote.ChartItems`). Rättat i UT3, se nedan.
- **Efter V2** (2026-12-23, mätt i en Linuxcontainer och inte på Macen, så jämför inte rakt av med 866 MB): samma fyra hav med 32
  båtar efter ~4 h, 12 kaptener in samtidigt, 3 per hav. Ett hav i taget: 737 MB som högst, 691 efter, hälsningen efter 1,9–7,8 s.
  Alla på en gång, som förut: 731 och 691 MB, 2,1–5,6 s. Kön sänker alltså inte toppen vid en vanlig omstart. Den gör det när alla fyra
  haven byggs om på en gång: 474 mot 576 MB, hälsningen senast efter 7,6 mot 4,9 s. Det ombyggda havet är mindre än det gamla
  (430 MB efter). Clyde för sig: 125 MB att läsa in efter 4 h, 180 MB som högst och 1,3 s att bygga om. Processorn är inte mätt om.
- **Processorn:** servern är ~2,5 gånger långsammare per kärna, så 0,29–0,38 här blir ~0,7–0,95 kärna där, en uppskattning.
  `CPUQuota` höjdes därför till 150 % (2026-12-22): i 100 % ryms det nästan utan marginal när alla tolv går i tid 10 samtidigt. Räcker det inte går haven
  långsammare än tid 10, och svaren blir segare; inget går sönder. 150 % ger marginal (ett beslut).
- Summorna är processernas RSS och räknar delade bibliotek flera gånger: tjänstens minne i systemd är något lägre. På
  servern läses det med `systemctl show k114 -p MemoryPeak,CPUUsageNSec`, och per hav med `k114-admin last` (ST5, § 3).

*Ett hav åt gången med alla platser tagna, mätt på Macen 2026-12-25* (UT3, `kalibrering/havsminne.py`): havets process utan nät, i fred, en bot
per båt med det fasta kortet, 24 verkliga minuter i tid 10 (3,1–3,9 h speltid), en körning per hav. RSS i MB; andra raden är en ny process som läser filen:

| hav (båtar) | alla inne | efter 1, 2, 3 och 4 fjärdedelar | topp | omstart: topp, efter 5 min |
|---|---|---|---|---|
| Karibien (8) | 79 | 112, 130, 155, 154 | 166 | 239, 207 |
| Clyde (8) | 231 | 194, 293, 374, 384 | 402 | 332, 328 |
| Norska havet (8) | 77 | 103, 132, 160, 185 | 186 | 246, 224 |
| Nord-3 (8) | 79 | 127, 135, 136, 139 | 139 | 152, 140 |
| Björnöpasset (4) | 67 | 71, 73, 76, 76 | 76 | 79, 79 |
| GIUK (4) | 68 | 72, 74, 79, 81 | 81 | 86, 86 |
| **Clyde (8) efter UT3** | 198 | 144, 114, 132, 136 | 204 | 258, 168 |
| **Karibien (8) efter UT3** | 76 | 95, 121, 140, 144 | 145 | 227, 205 |

- **Vad som tog minnet i Clyde:** kortet har ~32 000 fasta delar. Varje båt hade en egen kopia av tabellen med deras nummer (5,5 MB), och gallringen räknade
  mot hela kortet, så ~14 000 gamla delar per båt låg kvar (gränsen var ~33 000). Nu finns kortets delar och nummer en gång per hav
  (`FixedChart.ids`, `by_object`), och båtens tabell gallras mot det båten själv har. Rutnätet för Clydes botten (6 MB) delas av lika kort
  (`seabed._firth_grid`): förut fanns det två gånger till efter en omstart.
- **Kvar:** ~100 MB läggs på när Clydes kort räknas ut (tillfälliga fält), och toppen när filen läses in. En klient utan det fasta kortet (en äldre sida)
  får tabellen för sig som förut. Hamnen (verkstad) hann inte mätas färdigt, ~140 MB när den avbröts. Servergränserna är orörda, och inget är mätt på servern.
- **Innan någon gräns sänks:** räkna med toppen, inte slutvärdet, och läs `MemoryPeak` på servern efter utläggningen eller kör `havsminne.py` på Linux.
  Siffrorna efter är en körning per hav, bara Clyde och Karibien, och RSS på macOS visade i granskningens körning i Clyde 23–27 MB mer än
  processens fysiska fotavtryck (före 309 mot 286 MB, efter 133 mot 106).

## 7. Ordningen det byggdes i

Allt är byggt. Varje steg committas för sig; inget av dem ändrar spelet för den som spelar ensam (fingeravtrycket).

1. **Klockan på servern och push** (§ 2), lokalt över TCP *(byggt 2026-12-17, `docs/ANDRINGAR.md`)*: `RemoteGame` asynkront, vyer bara när de
   ändrats, sjökortets fasta del en gång. Tester: två klienter, tid 8, ingen fråga per tick.
2. **Rum med kod, gränser, `Origin`, hälsa, starpom vid tappad anslutning** (§ 3), websocket i `server/` *(byggt 2026-12-17)*.
3. **Webben:** transporten i Pyodide, Flerspel i menyn (§ 4); provas mot servern på `localhost`. *Ersatt av klienten
   (planens M1), aldrig byggt i Pyodide.*
4. **Utläggningen:** `deploy/` (tjänsten, `installera.sh`, `k114-deploy`, `k114-byt`) och jobbet i Actions;
   mätningen (§ 6).
5. **Serverrepot och servern:** porten, vägen, trafikvakten, hälsan i `tyst()`; omladdningen av Caddy när
   ingen spelar; `installera.sh` och hemligheterna. Kräver din SSH och dina hemligheter: du gör det, eller
   jag på din uttryckliga order steg för steg.

Den gemensamma, bestående världen (`docs/historik/VARLDEN.md`) bygger på samma server och rum; det här var första
steget dit.

## Besluten (alla tagna)

- ~~Terminalversionen som verkstad (§ 0): ska `fonster.py`, `ikon/` och `say`-talet tas bort, och README
  skrivas om nu eller när servern är ute?~~ *Beslutat 2026-12-20* (`docs/BYTET.md`, besluten 4–6): `fonster.py` och
  `ikon/bygg-app.sh` bort (8.5), `say` kvar, README omskriven i bytet (8.4).

- Vägen `/k114*`, porten 8802 och tjänstens namn `k114`.
- Python via `uv` under `/opt/k114` (inte i serverns `cloud-init.yaml`).
- Klockan på servern (§ 2) i stället för att klienten driver tiden.
- Starpom efter 2 min tappad anslutning.
