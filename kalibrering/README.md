# Kalibreringsbotar

Huvudlösa genomspelningar som ger siffrorna under Siffrorna nedan (förut i CLAUDE.md). De är inga tester.
De körs för hand från repots rot efter en medveten ändring av kalibreringen:

```bash
uv run python kalibrering/ja_bot.py ovning-kort,konvoj-kort 8
```

Varje skript beskriver sina argument överst i filen. Botarna är flyttade hit som de var i
scratchpad (2026-11-14–15). En del läser sanningen (`sundet.py --orakel`, `sundet_folj.py` utan
`--följ`). Sådana värden mäter bara scenariot, inte vad besättningen klarar.

**Buggjakt (2026-11-23).** Ordningen när något ändrats: `kontroll.py` (flyttat? vilka frön?), sedan
`skillnad.py` på ett frö som bytt utfall (första rapport som skiljer mot baslinjens commit), och
`skytt.py` i alla tre lägena för larmen (oraklet). `sok.py` söker i skytt-loggarna.

```bash
PYTHONHASHSEED=0 uv run python kalibrering/kontroll.py
uv run python kalibrering/skillnad.py clyde 15 --mot 09baead
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py lyssna alla 0-7 180
uv run python kalibrering/sok.py lyssna --larm
```

**Provköraren för haven (VK1, 2026-12-23).** `skytt.py haven` spelar världens hav och passen som servern öppnar dem, med epoken i
fred, kris eller krig, och `orakel.HavsOrakel` larmar mot sanningen med reglerna ur det granskarna hittade för hand 22–23 december
(modulens text räknar upp dem). Botarna: `ja`, `nej`, `passiv`, `slump` (kaptenens egna order och ja på vartannat råd) och `borta`
(två båtar i rummet, kaptenerna loggar ut och in, starpom har befälet: `varldsorakel.py`, som har samma regler per båt), och `stavfel` (som `slump`, med skrivfel i varannan order,
också i hytten). `skede=hem` (bara haven) löser krisen efter en kvart och kallar hem alla, så att vägen ut spelas; snabbt läge har ett sådant
spel per hav med ja-boten, fullt läge alla botar utom `borta`. Ett undantag i klockan är ett larm och stoppar inte körningen.

```bash
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven                              # snabbt: 40 spel à 3 h, ~4 min på 4 kärnor
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven hav=nord3 skede=krig bot=ja frön=221-224 timmar=12
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven … mot=02d7c5b               # samma prov på en äldre commit
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven uppdrag=duell frön=1-24     # med uppdraget mot utan, från samma läge
uv run python kalibrering/matning_ci.py haven läge=snabbt [delar=3] [mot=…] namn=prov  # samma ord, i Actions
uv run python kalibrering/sok.py haven --larm                                          # flödet per spel i logs/skytt/haven/
```

- **I Actions** (`provkorare.yml`): snabbt läge på en pull request som rör `sim/`, fullt läge (alla skeden, 6 h, två frön, och
  uppdragen mot utan uppdrag i 24 frön) varje natt på main. Pages väntar inte på den.
- **Felkoden** är 1 när något **nytt** larmat. Äkta fynd som väntar på sin rättelse står i `skytt.KNOWN` med skälet, räknas för sig
  och skrivs ut i varje rapport. Rättar man ett: stryk raden. Ett falskt larm: undantaget hör hemma i `orakel.py` (`PLANNED`,
  `SAME_OK`, `SAFETY`, `REASONS`), aldrig i `KNOWN`.
- **Uppdraget mot utan**: staben ger uppdraget i ett sparat läge (`Game.to_state`), och samma läge spelas också utan. Larmet
  `uppdraget_förlorar` kommer när förlusterna skiljer mer än slumpen gör (parvis teckentest, p < 0,01).

- **Övergångarna mitt i uppdraget** (`övergång=`, ST7) och **jämförelsen med den utlagda versionen** (`ihop … ute=`, ST6) har egna
  avsnitt nedan.

**Beviset (2026-12-23, i Actions, ja-boten, samma frön före och efter rättelsen):**

| fel | prov | före | efter |
|---|---|---|---|
| 9.5, stilla under isen | nord3 i krig, frön 221–229, 12 h | `02d7c5b`: 25 `stilla` i 8 av 9 spel | `3738fb8`: 0 |
| 9.6, skuggaren vid inträdet | Norska havet i fred och kris, frön 1–16, 1 h | `c7e1b53`: `fiende_vid_inträdet` i 22 av 32 spel | `7c74c55`: 0 |
| Inträdet i Norska havet (utläggning 10) | fred, kris och krig: åtta kaptener på en gång (20 frön var, 480 inträden) och en i taget i ett hav som gått 6 h (15 spel, 107 inträden) | – | närmaste fartyg minst 9,3 och 10,0 sjömil, median 21,6 och 14,7–17,5; under 6: 0 |
| 9.6, duellen i krig | `uppdrag=duell`, frön 1–24, 4 h | `c7e1b53`: förlorade 13/24 mot 0/24 utan (p < 0,001) | `7c74c55`: 0/24 mot 0/24 |

**Larmen på dagens version** (alla hav, skeden och botar, 3 h, 180 spel, ~648 h). Varje rad är mätt på frön som ingen regel ställts in på,
med reglerna som de var då, och ingenting är omräknat efteråt. Alla nya larm är med, äkta och falska:

| frön | nya larm | per 20 h | reglerna |
|---|---|---|---|
| 21–22 | 59 | 1,82 | de första (0,71, som stod här förut, var omräknat efter att undantagen ändrats) |
| 41–42 | 33 | 1,02 | efter granskningen: råden par för par, faran kräver ett råd som svarar, starpom följer råden. Lästa ett och ett: 5 falska |
| 51–52 | 23 | 0,71 | före version 6 (undanmanövern som pågår, sprintens upprepning, paren från 41–42). Minst 3 falska: nyisen och klassningarna |

| 81–82 | 76 | 2,35 | version 6 (rådens ordning), alla undantag för råd som krockar borttagna. Lästa: äkta krockar och åtta slag som är rätt |
| 83–84 | 37 | 1,14 | nivån i rådens ordning läst, plottets ben och den smala råken undantagna |
| 91–92 | 19 | 0,59 | de slutliga. Med de kända rådkrockarna och `samma_råd` inräknade: 33, 1,02; bara rådkrockarna: 31, 0,96 |

**Råden som krockar (version 6).** Frön 51–52 före rådens ordning: 123 råd åt var sitt håll. Frön 91–92 med den: 23 (11 nya larm, 12 kända).
Ett råd som räddar båten eller låter oss undkomma får vända ett på lägre nivå (`Game.suggestion_advice`), och ett råd som själv säger varför det
vänder (`data["change"]["why"]`) har ett skäl. Det som är rätt beteende står par för par i `orakel.PLANNED` (plottets ben, grundets gir,
kanten av havet …). De äkta krockarna står par för par och i sin ordning i `skytt.KNOWN`, så att nattens körning blir röd bara av nytt, och
i `docs/TODO.md` med hav, skede, bot, frö och tid.
**`frakt`** prövas i kris (i krig har Moskva vänt fartygen): förlorade 0/24 med uppdraget, 0/24 utan. Går ett uppdrag inte att ge säger
rapporten "n av m gick att ge".

**Världsoraklet (2026-12-20).** Skytten och oraklet spelar en båt; världen med flera båtar (`karibien`, `Sea`, ett
`Game` per båt) har sitt eget orakel, `varldsorakel.py`. Det kör 2–8 båtar genom rummet (`sim/net.py`, `Room`) som
servern gör: en bot per båt (`bot=blandat` ger båtarna passiv, ja, verktyg, undvik och skjut i tur och ordning), och
med `vila=1` loggar kaptenerna ut och in efter en plan ur fröet (ute 20 min–3 h, inne 1–4 h, alltid minst en kvar):
starpom tar befälet efter `GRACE_S`, båten vilar efter `REST_AFTER_S` och vaknar när kaptenen kommer tillbaka. En båt
som slutat ersätts efter 20 min (`renewed_boat`, `Sea.renew`, `Room.renew`, som `server/omrade.py`). Efter varje
sekund prövas reglerna (larmets typ i parentes): 1 en sänkt båt utan utfall eller vars spel går (`sänkt_utan_utfall`,
och omvänt `utfall_utan_slut`); 2 rapporter från en båt som är slut eller sänkt (`rapport_efter_slut`); 3 en vilande
båt som rör sig, hörs (ljud eller utsändning), pejlas av en annan båts sonar, skadas, är torpedens mål, eller står
både i vilan och havet (`vilande_*`); 4 en båt i havet utan kapten och starpom, vars tid gått ut utan att den slutat,
eller som slutat men ligger kvar i havet (`utan_befäl`, `tid_ute`, `slutad_i_havet`); 5 havets tid ute utan att
världen slutat (`havet_slut`); 6 sanningens id i en rapports text eller data, och en sonar som hör sin egen båt
(`sanningsid`, `hör_sig_själv`); 7 `orakel.py` per båt (grundstötningen är båtens egen, `hull_stop`, och bara det
neutrala fartyg båtens egen torped sänkt räknas). Loggarna har samma form som skyttens, med `båt` på varje rad och
rummets händelser som `RUM`: `sok.py varld-blandat --larm`. `tests/test_varldsorakel.py` visar att regel 1 fångar det
kända felet (en egen torped sänker en annan båt med `_sink` utan utfall, köat som 7.0).

```bash
PYTHONHASHSEED=0 uv run python kalibrering/varldsorakel.py båtar=4 timmar=12 frön=1-4 bot=blandat
uv run python kalibrering/sok.py varld-blandat --larm
```

Sedan VK1 har varje båt också havens regler (`orakel.HavsOrakel`), och världsoraklet räknar alla larm: de kända fynden (`skytt.KNOWN`)
skiljs ut bara av `skytt.py haven`.

Första körningen (2026-12-20, 4 båtar, 12 h, frön 1–4, `blandat` 23 min och `skjut` 20 min med 4 processer var):
kaptenerna gick ut 9–11 gånger per frö, båtarna vilade och vaknade 7–9 gånger, 1–3 båtar per frö förlorades (`lost`)
och ersattes, en gick hem (`patrol_done`). Regel 1–6 larmade inte (ingen båt sänkte en annan: skjut-boten fick ingen
säker lösning på 12 h och sköt aldrig; det kända felet visas av testet). Ur `orakel.py`: `tjatar` 32 + 18 (mest sonars
`djup 120/160/200` mot sjunkbomberna och radions `sänd kort rapport` fyra gånger på 12–20 min), `låg_fart_kvar` 3
(fart 4 kvar i 84–138 min, frö 2 och 4), `säker_men_fel` 1 (frö 3, OWN3 17:08: jagaren S-17 säker på 9,4 nm kurs
137, sant 6,4 nm kurs 231). Ett larm `vilande_hörs` var falskt (reparationsslaget sekunden båten förlorades och togs ur
havet) och är borta: ljud räknas från vilans första sekund.

**Boten svarade aldrig (rättat i S1, 2026-12-22).** Oraklet gav aldrig botarna rapporterna (`Captain.feed`), så ja-, verktygs-,
undvik- och skjutboten svarade aldrig på ett förslag: alla lopp före detta, också det ovan och de med `bot=ja` längre
ned, är spelade av kaptener som tiger på varje förslag. Nu hör boten rapporterna medan den är kapten, och sammanfattningen säger
`svar på förslag`. Samma frön före och efter (4 båtar, 12 h, frön 1–4, `ja`, `PYTHONHASHSEED=0`):

| | svar | förlorade båtar | larm |
|---|---|---|---|
| före | 0 | 4 (frö 1, 2 och 4) | tjatar 21, upprepar 9, låg_fart_kvar 1, grund_utan_varning 1 |
| efter | 363, 397, 395, 480 | 0 | upprepar 20 |

`blandat` efter: 289–356 svar, 1 förlorad båt, larm upprepar 23, tjatar 7 (den passiva boten bland dem) och låg_fart_kvar 1.
Regel 1–6 larmar inte i något av loppen. `upprepar` är mest `sonar.ping.first` och `sonar.ping.fast_far` fyra gånger inom en
minut: flera avlägsna pingare i olika bäringar på en gång. `låg_fart_kvar` räknade förut tiden i vilan (103 min, varav 87 i
vila): rättat. Skjut-boten sköt inte nu heller.

**Anslutningsprovet (2026-12-20, V6, `anslutningsprov.py`).** Oraklen spelar havet i processen; det här provet går
genom servern som spelarna gör. Servern startas lokalt (tillfällig datamapp, lobbyns gränser per adress lyfta), och
4–8 botar går in i Karibien över websocketen, ber om tid 10 (igen efter ett larm), säger `ja` och girar som i
`omraden_last.py`. Var `paus` sekund (×0,5–1,5) gör en av dem något med anslutningen, efter en plan ur fröet (det
första loppet gör allt en gång): bryter den utan att stänga och kommer tillbaka före `GRACE_S` (var fjärde genast),
efter `GRACE_S` (den första tills båten vilar, den andra medan starpom har befälet, sedan hälften var), loggar ut och
in, eller går in med en ny nyckel; mitt i och sist går alla, och området ska stängas, ha sparfilen och öppnas med samma
tid i havet, samma båtar och samma epok. Som klienten försöker en bot igen vid "båten har redan en kapten" i upp till
60 s. Reglerna prövas på platsraden (`seats`) i varje sändning, hälsningen och rapporterna: samma båt med samma nyckel
(`fel_båt`), en ny nyckel får en ledig båt (`ny_nyckel_fel`), starpom inte före `GRACE_S` (`starpom_för_tidigt`, utom
för den siste) och ingen båt utan kapten och starpom efter (`utan_befäl`, också "Kapten, ni har befälet" i stället för
lägesrapporten), en bruten anslutning märks inom 15 s (`kapten_kvar`), vilan `REST_AFTER_S` (−30/+60 s) efter starpom
(`vila_för_tidigt`, `vila_sent`, `vila_uteblir`), lägesrapporten inom 180 spelsekunder (`ingen_lägesrapport`),
området (`stängs_inte`, `inte_sparad`, `öppnas_annorlunda`), serverns logg (`serverlogg`, varje rad utom en epok som
slutar), fel till botarna (`serverfel`, `avvisad`) och minnet för lobbyn och områdena (`minne`, ur `ps`; macOS
packar minnet i en process som står still, så värdet är lägre än på servern). `tests/test_anslutningsprov.py` prövar
reglerna utan nät och ett lopp med 4 botar, `grace=6 vila=60`, 0,15 h (~2,5 min).

Loppen (spelets `GRACE_S` 120 s och `REST_AFTER_S` 900 s, tid 10; serverns logg tom och ingen bot fick nej i alla):

| lopp | i havet | vägg | avbrott: kort, långt (till vilan), utloggning, ny nyckel | alla går | platserna | minnet (topp) | larm |
|---|---|---|---|---|---|---|---|
| 6 botar, frö 1 | 2,2 h | 55 min | 10, 12 (3), 11, 2 | 3 (öppnat 2) | 42 kapten ⇒ borta, 21 ⇒ starpom, 5 ⇒ vila | 211 MB | `utan_befäl` 1 |
| 8 botar, frö 2 | 1,3 h | 24 min | 3, 4 (1), 4, 0 (alla 8 båtar har en ägare) | 3 (öppnat 2) | 23, 14, 1 | 147 MB | inga |

Larmet var ett riktigt fel i `sim/`, rättat 2026-12-24 (`FirstOfficer.logged_out`): ett larm på nivån fara fick starpom att lämna befälet åt en kapten som loggat ut, och
kaptenen fick "Kapten, ni har befälet" i stället för lägesrapporten. Ett lopp före den sista
versionen av provet (6 botar, frö 1, 50 min) såg samma fel två gånger av ~19 återkomster. Den högsta minnestoppen kom
när området öppnades igen efter 1 h (hela filen läses innan havet byggs, `docs/SERVER.md`).

```bash
uv run python kalibrering/anslutningsprov.py botar=6 timmar=2                       # utan pauser: full tid 10
uv run python kalibrering/anslutningsprov.py botar=6 timmar=2 paus=90 vägg_min=200  # pauserna, utloggningen, vilan
uv run python kalibrering/sok.py anslutning --larm
```

**Fuzzprovet (2026-12-20, A1, `fuzzprov.py`).** Gränserna mot missbruk (`server/granser.py`, `docs/SERVER.md` § 3)
prövade genom en lokalt startad server, med gränserna kvar: alla kommer från 127.0.0.1 och servern tar adressen ur
`X-Forwarded-For` (som bakom Caddy), så kaptenerna och angriparna får egna adresser ur dokumentationens nät. Två ärliga
kaptener går in i Karibien, ber om tid 10 och ger en order var 5:e sekund. Samtidigt: 14 trasiga meddelanden efter
inträdet (ingen JSON, inget objekt, okänd op, ingen text, `wire`-objekt, för djup JSON, ogiltig UTF-8, för lång order,
över 4 KiB) och 10 som första meddelande, en flod med 2 000 order, `fel` 15 gånger, en tredje båt från samma adress,
nya nycklar från samma adress (sist, eftersom varje ny nyckel tar en båt), 15 anslutningar på en gång som sedan är
tysta, och 160 trasiga anslutningar från 40 adresser. Larmen: `kapten_märkte` (fel, en lucka över 5 s, havet gick
mindre än en halv spelsekund per sekund), `gräns_saknas`, `områdets_process` (ny pid), `server`, `serverlogg` (en rad som inte är
`gräns: …`), `adress_i_klartext` (i loggen eller i någon fil i datamappen, också de packade), `sanning` (ett id ur
sparfilens hav i trafiken till någon klient), `minne`, `undantag`. `tests/test_granser.py` kör det i 45 s.

| lopp | stoppade | kaptenerna | minnet (topp) | sanna id:n mot trafiken | larm |
|---|---|---|---|---|---|
| före väntan per adress, 60 s | alla | havet gick 2 s på ~1 min | 152 MB | 48 mot 8 MB | `kapten_märkte` 4 |
| 150 s, frö 1 | alla (4 gränsrader i loggen) | 1 494 spelsekunder, längsta lucka 1,2 s | 160 MB | 50 mot 18 MB | inga |

```bash
uv run python kalibrering/fuzzprov.py sekunder=150
```

**Mätningen i GitHub Actions (2026-12-18).** Världspatrullens mätning (`varld.py`, båda lägena) kan köras med ett
frö per jobb i stället för lokalt (riktmärket med två botar och 16 frön: 15 min i stället för 30 på Macen; det längsta fröet avgör):

```bash
uv run python kalibrering/matning_ci.py riktmärke 24 passiv,ja,verktyg 16      # samma argument som varld.py
uv run python kalibrering/matning_ci.py 24 ja 1-8 namn=fiskare
```

Skriptet gör en commit av arbetsträdet som det är (också ocommittat och nya filer, inte ignorerade; grenen, indexet
och stashen rörs inte), lägger argumenten i `.matning.json` och pushar den till `matning/<namn>` (namnet ur `namn=`,
annars tid och kort sha). `.github/workflows/matning.yml` startar av den pushen: planen gör matrisen ur filen, ett
jobb per frö kör `varld.py … frö=N --ut` (botarna parallellt på runnerns 4 kärnor), och sammanslagningen
(`varld.py ihop`) skriver samma rapport som en körning i en process, som artefakten `rapport` och i jobbets
sammanfattning. Skriptet väntar på körningen, skriver rapporten, sparar den i `.matning/<namn>/` (`rapport.txt`,
rådatan `alla.json`), tar bort grenen på GitHub (också när något gått fel) och säger hur lång tid det tog; felkod när
körningen misslyckades (ett frö som inte gick: sammanslagningen säger vilket). Bara grenarna `matning/*` pushas av
skriptet, aldrig main. Linux och Mac skiljer sig i sista decimalen, så samma frö kan bli ett annat spel i Actions än
lokalt: jämför före och efter mätta på samma ställe. `matning.yml` kör bara mätningen: testerna och `kontroll.py`
har sina egna flöden i Actions (`tester.yml`, `kalibrering.yml`), fingeravtrycket körs lokalt (`tests/valj.py`).
Commiten blir offentlig (den går att nå med sin SHA också när grenen är borta): av ospårade filer kommer bara
spelets slag i spelets kataloger med (`sim/`, `ui/`, `tests/`, `kalibrering/`, `server/`, `web/`; `.py`, `.json`, `.md`, `.yml`, `.toml`, `.txt`, `.ts`, `.wav`), aldrig något som liknar en hemlighet
(`.env`, nycklar, `secret`, `token` …) eller ett inbäddat git-repo; skriptet säger vilka som lämnats utanför (`git add`
en fil för att ta med den). `gh` prövas före pushen, och Ctrl-C, SIGTERM och SIGHUP (terminalen stängd) stoppar
körningen i Actions och tar bort grenen.

**Provat i Actions (2026-12-18, commit 1232335, `matning_ci.py riktmärke 24 ja,verktyg 1-16`):** rapporten från
Linux är **tecken för tecken densamma** som från Macen (`varld.py riktmärke 24 ja,verktyg 16`, samma commit), också
per frö: ja 73 % i luckor > 30 min, vägd median 80 min, lucka median 6 / p90 53 min, pågår 12, förlorad 4; verktyg
68 %, 74 min, 6 / 42 min, pågår 10, förlorad 6 (som 3.9 rättad ovan). Skillnaden i sista decimalen har inte gett ett
annat spel här, men det är inget löfte: jämför ändå före och efter på samma ställe. Tiden: **14 min 32 s** i Actions
(start till rapport; planen 5 s, fröna 3–14 min, det längsta, frö 7, avgör; sammanslagningen 12 s; omkring 1 min är
push, kö, installation och hämtning) mot **30 min 32 s** lokalt på Macen (10 kärnor, 32 spel) – ungefär hälften.
Ett litet prov (0,1 h, ett frö) tar en minut. Felvägarna provade: ett frö som kastar ⇒ `saknas: frö 2`, felkod 1,
rapporten för resten; Ctrl-C ⇒ körningen stoppas (`cancelled`), felkod 130; grenen borta på GitHub i alla fallen,
och arbetsträdets ospårade fil följde med i commiten medan HEAD, indexet och stashen var orörda.

| Skript | Scenario | Botar |
|---|---|---|
| `kontroll.py` (också i Actions: `kalibrering.yml`, söndagar och för hand) | alla utom världspatrullen (`UTAN`, mäts med `varld.py`) | passiv och ja-boten, 8 frön (16 där slumpen avgör, `FLER_FRÖN`), mot `baslinje.json` (`--par n` processer; `delar=n frö=i` och `ihop`: jobben i `matning_ci.py kontroll`; `--spara` skriver den, med commit och utfall per frö, och visar först vad som flyttat mot den förra); listar fröna som bytt utfall och kommandot för `skillnad.py` |
| `radbyten.py` | scenarier eller `alla`, frön, timmar, `ja`/`passiv`, `--spara`, `--par` | hur ofta besättningen vänder på ett råd kaptenen följt, och vilka par |
| `spaning.py` | hav:läge, frön, timmar | ja-boten i världen: spaningsuppdragen, upp till masterna och strax ned igen, och tiden utan fart efter botten |
| `skillnad.py` | ett scenario, ett frö, `--mot COMMIT`, `--bot`, `--minuter`, `--sammanhang` | samma frö med arbetskopian och en äldre commit (utpackad i `logs/skillnad/`); första rapport som skiljer, med sammanhang från båda. `spela.py` spelar och skriver flödet som JSON |
| `skytt.py` | läge (`ja`, `skjut`, `lyssna`, `nej`), scenarier eller `alla`, frön, minuter | ja-boten, skyttebot (eld/salva på säkra lösningar, går förbi frågorna), lyssnande skyttebot (avstår vid långt skott, tar anfallet, skjuter på god i skjutläget) och nej-boten (nej på varje förslag); oraklet (`orakel.py`) larmar för grund utan varning, skjutläge för djupt, tjat, samma rapport 4 gånger på 60 s (`upprepar`), låg fart kvar, säker men fel, neutral utan varning, textfel, undantag; flödet som JSON till `logs/skytt/<läge>/` |
| `skytt.py haven` | `läge=snabbt` eller `fullt`, `hav=`, `skede=`, `bot=`, `frön=`, `timmar=`, `uppdrag=`, `mot=<commit>`, `ihop` | provköraren för haven (VK1, ovan): ja, nej, passiv, slump och borta i världens hav och passen, med havens regler ur `orakel.py` |
| `utbrottet.py` | `varldar antal=1000`; `spel hav= frö= båtar= fore= efter= varning=krig\|falsk` | kriget som ingen spelare styr (UT7): andelen och dagen i världar utan spel; vad ja-kaptenerna hör över utbrottet, när och på vilket djup |
| `krislaget.py` (också `matning_ci.py krislaget`) | `haven timmar= frön= hav= skede= kaptener= medbatar=`; `varlden frön= bevis=` | ja-kaptener i samma hav med och utan lägesbilden och bevisen (RA3, RA4): förluster, beredskap, följder; `varlden`: lobbyns läge i hela epoken, hur ofta och när kriget kommer |
| `skytt.py haven` | `läge=snabbt` eller `fullt`, `hav=`, `skede=`, `bot=`, `frön=`, `timmar=`, `uppdrag=`, `mot=<commit>`, `ihop` | provköraren för haven (VK1, ovan): ja, nej, passiv, slump, stavfel, borta och sänder i världens hav och passen, med havens regler ur `orakel.py` |
| `sandningar.py` | världens hav (RA5): `hav=`, `skede=`, `kapten=sällan,ofta,platsen`, `fiende=före,efter`, `frön=`, `timmar=` (i Actions: `matning_ci.py sändningar`) | ja-boten som också sänder på egen hand: vad sändningarna kostar i jagare och förluster, med och utan pejlplatsen |
| `sok.py` | läge, `--typ`, `--text`, `--roll`, `--scenario`, `--antal`, `--visa`, `--larm` | söker i skytt-loggarna |
| `varldsorakel.py` | karibien med flera båtar genom rummet (`sim/net.py`): `båtar=4 timmar=12 frön=1-4 bot=ja vila=1`; `hav=clyde` ett av serverns hav med epoken (9.4) | en bot per båt (passiv, ja, verktyg, undvik ur `varld.py`, skjut som skyttens, eller blandat), kaptener som går och kommer (starpom, vila, väckning) och båtar som slutar och ersätts; larm per regel (sänkt utan utfall, rapport efter slutet, vilande som hörs/rör sig/pejlas, båt utan befäl, tid ute, havet slut, sanningens id, `orakel.py` per båt); loggarna till `logs/skytt/varld-<bot>/` (`sok.py varld-ja --larm`) |
| `talniva.py` | kommaseparerade, frön, `--typer` | ja-boten med ett `SoundBoard` per talnivå: tecken och repliker per timme som läses upp, larm och förslag för sig; `--typer` listar det som läses mest på nivån viktigt (finjustera `ROUTINE_TYPES` i `ui/audio.py`) |
| `fingeravtryck.py` | alla | ja-boten, hash av rapporter, läge och vyer: samma frö ⇒ samma spel (omstruktureringar) |
| `ja_bot.py` | alla (kommaseparerade) | ja-boten, parallellt |
| `duell.py` | duell, duell-kort, duell-torped, svansen-kort | passiv, ja, verktyg (ja + målsökande torpeder) |
| `ovning.py` | ovning | ja-boten: tid, grund, bestickfel |
| `ovning_lyssna.py` | ovning | lyssningens längd, partnerns svar |
| `ovning_torped.py` | ovning, ovning-kort | ja + skjuter övningstorped |
| `jagad.py` | jagad (`--scen=` annat) | ja, `--passiv`, `--taktisk`, `--sprint` |
| `jagad_djupt.py` | jagad | djupt och fort längs navigatörens väg ut |
| `jagad_kort.py` | jagad-kort | passiv, ja, fast |
| `kuba_kort.py` | kuba-kort | passiv, ja |
| `norska_uppdrag.py` | världens Norska hav (9.6), två båtar | ja; ett bestämt uppdrag av staben: `svansen`, `duell`, `övningsduell` |
| `clydes_uppdrag.py` | världens Clyde (9.4) | ja; ett bestämt uppdrag av staben: inspelningen, fyrarna |
| `barents_uppdrag.py` | världens Barents (9.5) | ja (`bot=botkapten`: medbåtarnas kapten); upp genom isen vid platsen i ordern och rapporten därifrån |
| `forsta_uppdraget.py` | världens fyra hav (FU1) | ja, själv, tyst, nej; det första uppdraget: hur ofta det ges, klaras, och tiden |
| `karibiens_uppdrag.py` | världens Karibien (9.3) | ja; ett bestämt uppdrag av staben: fraktfartyget, linjen, jagad |
| `anfall_i_krig.py` | Karibien och Norska havet i krig, hela pass (UT6) | ja, verktyg och starpom i befälet: hur stor del av stabens uppdrag som är anfall, varje anfall för sig (varifrån, avståndet, strukna inom 10 min), förluster, jakt och luckor |
| `kuba_flyg.py` | kuba | ja; flygets och jagarens kontakter |
| `kuba_jakt.py` | kuba | ja över 12 frön: upptäckt, sjunkbomber |
| `sundet.py` | sundet | besättningens verktyg, `--ja`, `--orakel` |
| `sundet_folj.py` | sundet | grindtricket (`--följ` = besättningens verktyg) |
| `sundet_in.py` | sundet-in | passiv, ja, grind |
| `sundet_ut.py` | sundet-ut | passiv, ja, ut |
| `clyde.py` | clyde, clyde-in | passiv, ja, verktyg (över skiktet, följ Polarisbåten) |
| `konvoj.py` | konvoj | passiv, ja, attack |
| `konvoj_salva.py` | konvoj, konvoj-kort | ja + salva mot stora fartyg |
| `konvoj_mot.py` | konvoj-mot | passiv, ja, bort |
| `krig.py` | krig, krig-kort (första argumentet), botar, antal frön; `KRIG_VERBOSE=N` skriver de sista N rapporterna | passiv, ja, verktyg (ja på alla förslag, periskop var 4:e min, `anfall`, salva mot klassad transport/tanker ≤ 3 nm med god lösning, sedan djupt bort en kvart) |
| `varld.py` | karibien (världspatrullen, M3), timmar (24), botar, frön (antal, `3,7,9`, `1-16`, `frö=3`); `riktmärke` också andra scenarier; `--ut FIL` rådatan som JSON, `ihop FIL…` slår ihop till samma rapport; `spara FIL timmar [frö] [bot]` sparar mitt i, läser in och jämför rapporterna framåt | passiv, ja, verktyg (som `krig.py`), undvik (mätningen av jakten: under skiktet på smygmotorn när de har oss), botkapten (medbåtarnas, `sim/botkapten/`, med en rad om skötseln: på grund, isen, tjat, svaren och hans kostnad); beredskapen per timme, uppgifterna, jaktgrupperna, patrullerna, jakterna ur sanningen (undan, förlorad, pågår) |
| `matning_ci.py` | samma argument som `varld.py` och `namn=`; mäter arbetsträdet som det är i GitHub Actions (`matning.yml`), ett frö per jobb | rapporten som `varld.py` lokalt, sparad i `.matning/<namn>/` |
| `ljudspel.py` | `område= frön=1,2 timmar=4 ut=.matning/ljud`; läses av `web/client/mat_ljud.mjs` | ja-boten i världens hav: hur ofta varje ljud hörs i klienten, tid 1 och tid 10 (Hur ofta ljuden hörs) |
| `ljudmat.py` | namn …, `--rot KATALOG`, `--filer KATALOG`, `--ombord` | webbklientens ljud i siffror: nivå, klang, skarvar och storlek (Hur ljuden låter i siffror) |
| `varld_last.py` | världspatrullen: lasten (processor, minne, sparfil) med 1–8 båtar i tid 1 och 10 |
| `profil.py` | `--scenario KEY` eller `--varld N`, `--minuter`, `--frö`, `--vyer`, `--spara`, `--utan-cprofile`, `--json` | ja-boten med vyerna packade som servern och sparandet; ms per spelsekund och båt för varje del (egen tid) och cProfile (under Profilering) |
| `omraden_last.py` | båtar per område (`8`, `4,4`), timmar, tid, varm, vägg_min | lasten genom en lokalt startad server: en bot per båt genom lobbyn, minnet och processorn per områdesprocess och lobbyn (5.6) |
| `fuzzprov.py` | `sekunder=150 minne=256 frö=1` | servern lokalt med gränserna mot missbruk: två ärliga kaptener och angripare med trasiga, överfulla och snabba meddelanden och många anslutningar; larm om kaptenerna märker något, en gräns saknas, en adress står i klartext eller ett sant id går till en klient (A1), utfallet i `logs/skytt/fuzz/` |
| `anslutningsprov.py` | `botar=6 timmar=2 tid=10 frö=1 paus=0 minne=256 vägg_min=120` (`paus=60` för avbrotten), `grace=`/`vila=` kortar `GRACE_S`/`REST_AFTER_S` | botar genom en lokalt startad server som tappar anslutningen, loggar ut, byter nyckel och går alla; larm när rummets regler för kaptenerna bryts (V6), loggen till `logs/skytt/anslutning/` (`sok.py anslutning --larm`) |
| `gallring_ab.py` | scenario (karibien), frö, spelminuter | ja-boten med och utan gallrade bäringar (`ContactTrack.prune`): samma rapporter och vyer |
| `arktis.py` | arktis | ja |
| `arktis_kort.py` | arktis-kort | passiv, ja |
| `tma_kvalitet.py` | flera | ja; plottets lösningar mot sanningen per kvalitet |
| `rad.py` | kuba, kuba-kort, jagad, jagad-kort (kommaseparerade) | hök-boten: ja-boten som laddar T-5, håller kärnvapenrådet vid varje bomb nära, går upp till skjutdjup och skjuter med nycklarna |
| `starpom.py` | kuba, konvoj (kommaseparerade), frön, ev. `salva` | kaptenen lämnar över och sover, går till centralen för sina beslut; med `salva` skjuter han där (som `konvoj_salva.py`); mot samma kapten utan starpom |
| `langvag.py` | scenarier (kommaseparerade), frön | ja-boten; radiogram med masten och på långvåg, stympade och missade sambandstillfällen |
| `ytskott.py` | (eget upplägg) typer, frön (24) | ytläge, stillaliggande jagare 1–6 nm, radar varje minut i 10 min, sedan ett skott (eller `salva`) per typ |
| `uppe.py` | [frön, 2] | går upp genast och ligger kvar i alla scenarier: utfallet, tiden mot patrullens tidsgräns, skrovet (fastnar inget spel?) |
| `skott_saker.py` | scenarier, frön (1-16 eller 1,4,7), minuter, typer (53-61, SET-53, salva), max skott per spel | ja-boten; vid varje säker lösning (högst var 5:e min per kontakt) spelas fröet om och kaptenen skjuter; lösningens fel, siktfelet och utfallet. `PYTHONHASHSEED=0` |
| `provspel.py` | scenarier (kommaseparerade), timmar, frö | provspelskaptenen: ja, rutinorder, vyer, periskop, eld på god lösning ≤ 3 nm; hela rapportflödet till `logs/provspel/` att läsa |
| `kaos.py` | scenarier, frön (kommaseparerade), minuter | kaosboten: slumpade, udda och felaktiga order (också `länsa`, `läns stopp`, `reparera …`), ja/nej/jest på förslagen, vyer varje minut; letar undantag, oifyllda fält, punktdecimaler, kurser utan tre siffror, NaN, sanningens id:n; flödet till `logs/kaos/` |
| `spela_upp.py` | ett områdes sparfil från servern (huvudfilen, en kopia), `--fel N`, `--fore`, `--efter`, `--kor` | ingen bot: spelar upp rummets journal (kaptenernas order, in och ut, starpom, vila, nya båtar, takten) som servern; rapporterna per båt, sanningsloggen, världsoraklet; se Spela upp en spelares värld nedan |
| `samarbete.py` | konvojen, avledningen eller vakten; `skede=`, `hav=`, `med=ja\|medbåt\|borta\|ensam`, `bot=`, `frön=` | två båtar får stabens fråga om ett gemensamt uppdrag: hur ofta det löses, båtarnas delar, förluster och jagade minuter (Gemensamma uppdrag) |
| `rapporterna.py` | en del av `varld.py takt … medbatar=0,3` | hur många av spelarens rapporter som får en följd (RA1, RA2), när kaptenen får veta det och hur den slutar (Vad rapporterna leder till) |
| `rapportens_vag.py` | hav, skeden, frön | en sann rapport om ett riktigt fartyg: finner medbåten som skickas målet, och hur nära kommer hon? |
| `segla_tillsammans.py` | `hav=`, `skede=`, `frön=`, `timmar=4`, `hur=par\|ensamma\|båda`, `ny=1`, `bot=`, `extra=`, `passiv=1\|2`, `slag=`, `jobb=3` | två som valt att segla ihop (BK2) mot två ensamma: tiden till ordern, lösta uppdrag och förluster |
| `tillsammans.py` | `båtar=2`, `skede=`, `hav=`, `timmar=6`, `frön=`, `rot=KATALOG` | ja-botar i samma hav: förluster, råd per timme och tiden som jagad, också med en äldre version (`rot`) |
| `sparmatning.py` | `hav= timmar= båtar= frö= läge= ut=`, `in=fil` | hur länge havet står still när det sparas: kodningen, skrivningen och storleken per klass; `in=` mäter ett sparat hav (en fil från en äldre version går bra) |
| `sparprov.py` | `--fran COMMIT` (standard: den utlagda), `--timmar`, `--omrade`, `--behall` | ja-botar genom serverns område: den gamla versionen bygger områdenas sparfiler, koden här läser dem, spelar vidare med världsoraklet och startar lobbyn med dem; felkod 1 om något inte går. Krävs före varje utläggning av servern (`docs/SERVER.md` § 5) |
| `utlaggningsprov.py` | `--sida URL`, `--commit SHA`, `--server VÄRD` eller `ws://127.0.0.1:8802`, `--vantar` | en bot i världen i ~30 s: efter en utläggning provar den klienten på Pages, serverns hälsa och områden, och går in dit staben skickar den (den väljer inget hav, UT9), ger en order, loggar ut, kommer tillbaka och avbryter patrullen; felkod 1 om något inte går. Sist i `pages.yml` (`docs/SERVER.md` § 5) |
| `pingtakt.py` | `hav=` (haven, korta scenarier, sundet), `skede=`, `bot=`, `regel=ny,gammal`, `timmar=`, `frön=a-b` (`frö=N` för ett) | ja eller annan: sonarens larm om ökad pingtakt mot sanningen, gammal och ny regel på samma pingar; se Pingtakten nedan |
| `skiktmarginal.py` | `hav=`, `skede=`, `kapten=håller,ja`, `klocka=`, `arm=nu,10,15,20`, `timmar=`, `frön=a-b` | ja, eller en som håller rådets djup: marginalen under språngskiktet, parat; se Marginalen under skiktet nedan |
| `intradet_fordelning.py` | inträden per spelare, frön | ingen bot och ingen server: vart staben skickar 1, 2, 5 och 12 spelare, med och utan turordningen (Vart staben skickar båtarna) |
| `lage.py` | ett scenario och frö (`--batar N` i världen), en sparfil eller ett områdes fil från servern; ändringar med `-a` eller en JSON-fil | ingen bot (`--ja` ja-boten): ställer upp ett läge, kör det och skriver rapporterna per båt, sanningen mellan enheter, plottet mot sanningen, översikten och sjökortet; se Lägesbyggaren nedan |

Provspel 2026-11-25: `kaos.py` alla 22 scenarier, frön 101–102, 90 min (inga anmärkningar; loggarna lästa för
hand gav nödblåsningen under is och sonar mot land i Clyde), `skytt.py lyssna alla 101-102 150` (inga larm).

Provkörda 2026-11-15 med ett frö var. Alla gick utan fel. `konvoj.py` och `kuba_jakt.py`
kördes bara 45 s utan fel, eftersom de har fasta frön och tar lång tid.

## Övergångarna mitt i ett uppdrag

`overgangar.py` (ST7, 2026-12-25) prövar det granskarna annars hittar sent: kaptenen går till hytten, loggar ut, låter båten vila, eller
servern sparar och läser in havet, mitt i ett uppdrag. `varldsorakel.py` gör också allt det, men när fröet säger det. Här är skedet valt.

```bash
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven övergång=alla                          # alla uppdrag, en övergång per skede
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven övergång=vila uppdrag=följ steg=råd    # en enda
PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven övergång=alla läge=fullt frön=2        # alla fyra i varje skede
```

Ett spel är ett uppdrag. Stammen spelas utan övergång, havet sparas i minnet vid varje skede, och varje övergång spelas på en egen kopia
därifrån, så ett spel ger upp till sexton prov. Vid `spara` ska kopian säga ord för ord detsamma som stammen i 40 minuter, och havet vara
detsamma tecken för tecken efteråt. Reglerna står i modulens text. Skeden som uppdraget aldrig nådde räknas upp i rapporten: de är inte prövade.

Uppdrag som följer av en annan båts rapport (`foljder.py`) prövas inte för sig, bara slaget de har.

## Kandidaten mot den utlagda versionen

`jamforelse.py` (ST6, 2026-12-25) läser två körningar av samma spel och säger vad kandidaten gör värre. Kommandona står i `docs/ARBETSSATT.md`.

**Varför inte varje nytt larm är rött.** En ändring kastar om slumpen, och då är frö 3 ett annat spel. Samma version (`2e4b790`, haven, fyra
botar, tre skeden, frön 21–28, 384 spel ur mätningen `utl12-raden-m-fore`) delad i två högar med olika frön, i alla uppdelningar: ett slags
larm som bara fanns i den ena högen kom i 80–93 % av jämförelserna, och ett nytt par av råd i alla. Den regeln hade alltid varit röd.

**Lägen, inte larm.** De larm som följer med fröet kommer i klump: samma jagare möter alla botarna, i fred som i krig. Räknat per spel eller
per hav, skede och frö blev en version röd mot sig själv i upp till 29 % av fallen. Räknat per hav och frö blev det högst 5 %:

| samma version, olika frön | spel | frön per sida | röda |
|---|---|---|---|
| `utl12-raden-m-fore` | 384 | 1, 2, 3, 4 | 0, 0, 1, 1 % |
| `utl12-raden-m-efter` | 384 | 1, 2, 3, 4 | 0, 0, 0, 0 % |
| `utl12-raden-lang` | 96 | 1, 3 | 0, 5 % |
| `utl12-raden-vrak` | 96 | 1, 3 | 0, 5 % |
| utläggning 13:s bas (`52d55c1`), frön 1–8 | 368 | 1, 2, 3, 4 | 0, 0, 0, 0 % |
| övergångarna, alla uppdrag, frön 1–6 | 510 | 1, 2, 3 | 3, 0, 0 % |

`jamforelse.py falska <fil>` räknar om det. Gränserna: ett nytt slag i 5 lägen, en ny fara i 3, tydligt fler med p < 0,01 (faran 0,05), och
fler spel med p < 0,002 för felet som bara finns i ett hav. Förlusterna och de andra
utfallen (`neutral_sunk`, `nuclear` …) prövas spel mot samma spel med teckentestet, p < 0,01; tabellen ovan mättes innan de andra utfallen och
den ena båten av två i `borta` räknades. Larm som aldrig kom i någon av mätningarna (undantag, sanningens id:n, reglerna
för övergångarna) är röda vid det första.

**Vad den ser och inte ser.** Med sex hav och två frön är lägena tolv: där syns ett fel som kommer ofta, inte ett som kommer en gång på hundra
timmar. Fler frön ger skarpare svar. Det som inte är rött skrivs ut och ska läsas.

**Provet på utläggning 13** (2026-12-25, `läge=snabbt`):

| kandidat | utlagd | spel | svar |
|---|---|---|---|
| utläggning 13:s bas (`52d55c1`) | utläggning 11 (`9dd53a7`) | 184 mot 184, frön 1–4 | grönt åt båda håll |
| ST6 och ST7 (`8329cb7`) | utläggning 12 (`f03f9bb`) | 184 mot 184, frön 1–4 | grönt, alla spel lika |
| planterat: maskin vill ha farten tillbaka för tidigt | basen | samma frön | rött, sex slag (`råd_mot_varandra` i 28 spel mot 0) |
| planterat: havets klocka stannar efter vilan (foto, frö 1) | – | tre övergångar | rött, `havet_står`, inget prövat |
| planterat: staben kan inte ge uppdraget (följ, frö 1) | – | ett uppdrag | rött, inget prövat |

Övergångarna på samma version, frön 1–6: 397 prövade, 32 nya larm på 779 speltimmar, inget i `spara`. Fynden står i `docs/TODO.md`.

## Lägesbyggaren

`lage.py` (2026-12-20) gör en felsökningsfråga till en rad i stället för ett nytt skript: bygg läget (scenario och
frö, världen med flera båtar, eller en sparfil), ändra det, kör framåt och skriv det man frågar om. Hela
beskrivningen står överst i filen (`uv run python kalibrering/lage.py -h` för argumenten). Båtarna heter `B1`, `B2` …,
kontakterna sanningens id (`DD1`, `H3`; nya får det id man ger dem).

```bash
# två spelarbåtar 2 nm från varandra i Karibien i 20 min: vad hör de av varandra?
uv run python kalibrering/lage.py --scenario karibien --batar 2 -a "B2 = 2 nm 000 från B1" --kor 20m \
    --par B1-B2 --var 5m --plott alla
# en jagare som pingar på 3 nm i konvoj-kort med vår båt på 120 m
uv run python kalibrering/lage.py --scenario konvoj-kort --seed 5 -a "B1 = djup 120" \
    -a "+jagare DD9 = 3 nm 045 från B1, mot B1, fart 12, jakt B1" --kor 10m --par B1-DD9 --var 5m --plott B1 --oversikt B1
# öppna en sparfil och kör 10 min framåt (ett områdes fil från servern: -a "vakna alla", båtarna vilar där)
uv run python kalibrering/lage.py --sparfil läge.json --kor 10m --ja --sjokort B1 --spara läge2.json.gz
```

Ändringarna (`-a`, i tur och ordning efter uppvärmningen; med en tid först, `5m B1 > kurs 180`, under körningen):

| Ändring | Vad |
|---|---|
| `B2 = 2 nm 000 från B1, djup 120, kurs 090, fart 5` | placera en båt eller kontakt i sanningen (`R nm [i] BBB från ENHET`, `x X y Y`, `mot ENHET`); en egen båts bestick följer med (`Relocated`, som ur vilan) |
| `+jagare DD9 = 3 nm 045 från B1, mot B1, fart 12, jakt B1, skarp` | ny kontakt med scenariernas AI: `jagare` (`DestroyerAI`; `jakt` har oss, `skarp`, `tyst`), `handel`, `fiske` (`MerchantAI`), `foxtrot` (`FoxtrotAI`), `ubåt` (`PatrolSSN`); `passiv` utan AI |
| `B1 > kurs 180` | order genom besättningen (`Game.command`), också `ja` |
| `bort H3`, `rensa` | ta bort en kontakt eller alla (spawnarna lägger ut nya) |
| `upplägg konvoj B1` | ett scenarios styrkor runt båten i världen (9.1, `sim/scenario/varldsupplagg.py`): `konvoj`, `styrkan`, `karantän`, `jagade`, `ankarplatsen`, `polaris`, `packisen`, `duellen`, `svansen`; säger varför om det inte går |
| `sjö 5`, `klocka 22:30`, `vakna B3` / `vakna alla` | sjögången (fast), klockan vid start (bara scenario), väck vilande båtar |

Utskriften: rapporterna per båt (`B2 06:31:52 +01:52 Sonar (Volkov): …`; `--bara B1`, `--tyst`), `--par B1-B2`
sanningen (avstånd, bäring, kurs, fart, djup) vid start och slut och var `--var`, `--plott B1` plottet med sanningen
bredvid (beteckningen paras med sanningen genom sonarens `designation_of`), `--oversikt B1` och `--sjokort B1` i text i
slutet, `--spara FIL` (`.json`, `.json.gz`; ett områdes fil sparas som område, så att servern kan läsa den) och
`--sanning [FIL]` sanningsloggen. `--fil läge.json` tar allt som JSON (`{"scenario": …, "andringar": [...], "kor":
"20m", "par": ["B1-B2"]}`); raden går före filen. Verktyget läser sanningen och kunskapen som botarna, och ändrar spelet
bara genom det som finns (fartygens tillstånd, `World.contacts`/`ais`, `Game.command`, `Sea.wake`).

Provat 2026-12-20: två båtar på 2 nm i 80 m och 5 kn i Karibien hör inte varandra på 20 min (plotten tomma); på
0,5 nm med B1 i 12 kn hör B2 den (S-1, ubåt, atomdriven, säker klassning efter 2 min).

**Uppläggen i världen** (9.1, 2026-12-22). Hur ofta de ryms vid havets början, 20 frön, ensam ⇒ med åtta båtar i havet; det närmaste
fartyget eller ubåten i nm vid utläggningen (median, ensam):

| Upplägg | Karibien | Norska havet | Clyde | Barents | Närmast |
|---|---|---|---|---|---|
| konvoj | 20 ⇒ 13 | 20 ⇒ 12 | | | 15 |
| styrkan | 20 ⇒ 15 | 20 ⇒ 12 | | | 11–12 |
| karantän | 20 ⇒ 19 | | | | 13 |
| jagade | 20 ⇒ 14 | | | | 10 |
| ankarplatsen | 20 ⇒ 19 | | | | 11 |
| polaris | | | 20 ⇒ 20 | | 29 |
| packisen | | | | 20 ⇒ 20 | 14 |
| duellen | | 20 ⇒ 20 | | 20 ⇒ 9 | 5–6 |
| svansen | | 20 ⇒ 19 | | | 1,7 |

Avstånden prövas för varje fartyg, inte bara ledpunkten (rättat 2026-12-22): närmaste fartyg som minst 8,3 nm från båten (förut 7,3),
12,0 från en annan spelares båt i Karibien och Norska havet (förut 10,0) och 1,5 från ett annat fartyg (förut 0,5).

Ensam båt, passiv och ja-boten, frön 1–3, upplägget 10 min in: jagarna i jagade hörs inom 6 min (6 av 6), karantänjagaren efter
37–39 min i 4 av 6, styrkan efter 12–51 min (12 av 12), konvojen i 8 av 12. Ubåtarna i Norska havets duell och under packisen hördes
i 1 av 12. Svansen sänkte båten inom 30 min i 4 av 6, och en båt gick förlorad i duellen i Barents: där behöver kaptenen veta vad
han ska göra (ordern i 9.5–9.6). Med världsoraklet (fyra båtar, ja-boten med vila, 10 h, frön 1–2 per hav) och ett slumpat upplägg till varje båt så fort den var ledig:
inga larm om havets regler, sanningens id:n eller undantag, 2 av 32 båtar förlorade (båda i Norska havet; utan
upplägg ingen). Riktmärkets tid mellan händelser är orörd, för inget läggs ut av sig självt än; den mäts i 9.2.

## Kortbilden

`kortbild.py` (2026-12-21, för 7.2–7.4) ritar ett områdes kort som PNG ur sanningen. Bilden visar land och botten
(djupet i färg, bottnens djupkurvor och kusten), vraken och isen. Den visar också det `AreaDef` säger: lederna med
fartyg per timme och hamnarna, konvojernas och styrkornas rutter, ankarplatsen, fiskelägena och trålrutorna,
ubåtarnas rutor och krisens linjer. Med finns också Polarisbåtarnas väg, patrullernas baser och rutor, bevakningen med
hydrofonlinjen, platserna och de förtöjda, inträdets ruta, fyrarna med lysvidden och flygets inträde. Sist ritas
fartygen och båtarna med kursstreck och id, vid start eller med `--tid`/`--dygn` vid den tiden ur kalendern. Spelet
körs då fram utan kapten, ~35 s för 12 h i Karibien. Kalenderns händelser skrivs ut till tiden (minst ett dygn).

```bash
uv run python kalibrering/kortbild.py alla                       # alla områden, frö 1, till logs/kortbild/
uv run python kalibrering/kortbild.py karibien --seed 3 --tid 12h   # fartygen kl 18.30 (också --tid 18:30, --dygn 0.5)
uv run python kalibrering/kortbild.py clyde --sjokort --storlek 1200   # sjökortets botten (kunskapen) i stället
uv run python kalibrering/kortbild.py --scenario arktis          # ett scenarios hav: botten, isen, fartygen vid start
```

Det finns inga nya beroenden. Bilden ritas med numpy och skrivs som PNG med zlib. Texten har ett eget typsnitt på
5 × 7 punkter med versaler, siffror och åäö. matplotlib och Pillow finns inte i projektet. `tests/test_kortbild.py`
ritar Karibien och Clyde till en temporär fil och läser tillbaka PNG-filen.

## Hur ofta ljuden hörs

`ljudspel.py` (L1, 2026-12-22) spelar ja-boten i världens hav och sparar det klienten får och låter av, med verklig tid i två
lägen ur samma spel: tid 1, och tid 10 där varje larm sänker till tid 1 och kaptenen höjer igen efter 2 min.
`web/client/mat_ljud.mjs` spelar upp det genom klientens riktiga ljudbord och räknar. `--klient` pekar på en annan version av
klienten, så att före och efter hör samma händelser. Det är siffror: ingen har lyssnat.

```bash
uv run python kalibrering/ljudspel.py frön=1-4 timmar=8             # ut=.matning/ljud, ~2 min; rum=torpedrum: kaptenen står där
node web/client/mat_ljud.mjs .matning/ljud [--klient ANNAT/web/client] [--ping viktiga|alla|av] [--json]
```

L1 (frön 1–2 i 4 h och 3–6 i 8 h, 40 h per hav; före ⇒ efter, i högtalarna):

| hav, tid | pingar/min | utan någon nära: /min | flest på en minut | långt larm/h | is/min | detonationer/h | undervattenstelefon/h |
|---|---|---|---|---|---|---|---|
| karibien, 1 | 1,74 ⇒ 1,44 | 0,98 ⇒ 0,71 | 20 ⇒ 5 | 5,0 ⇒ 3,7 | – | 5,1 ⇒ 1,7 | 8,8 ⇒ 6,6 |
| karibien, 10 | 5,39 ⇒ 3,80 | 3,62 ⇒ 1,61 | 45 ⇒ 5 | 16,8 ⇒ 8,7 | – | 15,4 ⇒ 4,3 | 28,2 ⇒ 14,3 |
| norska, 1 | 1,53 ⇒ 1,19 | 0,79 ⇒ 0,63 | 18 ⇒ 5 | 4,4 ⇒ 3,0 | – | 2,5 ⇒ 0,8 | 6,5 ⇒ 5,4 |
| norska, 10 | 6,61 ⇒ 3,48 | 4,95 ⇒ 1,93 | 55 ⇒ 5 | 17,6 ⇒ 8,0 | – | 8,5 ⇒ 2,2 | 25,9 ⇒ 11,7 |
| clyde, 1 | 1,34 ⇒ 1,21 | 0,87 ⇒ 0,75 | 9 ⇒ 5 | 2,6 ⇒ 1,6 | – | 3,9 ⇒ 1,4 | 1,4 ⇒ 1,1 |
| clyde, 10 | 4,47 ⇒ 2,82 | 2,73 ⇒ 1,20 | 23 ⇒ 5 | 12,6 ⇒ 5,2 | – | 17,8 ⇒ 6,1 | 6,2 ⇒ 4,6 |
| nord3, 1 | – | – | – | 0 | 1,64 ⇒ 0,78 | – | – |
| nord3, 10 | – | – | – | 0 | 10,72 ⇒ 1,21 | – | – |

"Utan någon nära" är tiden mer än en minut från en ping på 75 dB eller en rapport om snabb takt (63–70 % av tiden i tid 10,
85–88 % i tid 1), och "flest på en minut" gäller den tiden; med en jagare nära är det 26–48 i tid 10 (44–63 förut). Snittet
över hela patrullen hamnar därför över 3 i Karibien och Norska havet i tid 10: resten är jagare nära, som ska höras. Bojarnas
pingar är inte med i första kolumnen (högst 0,13 i minuten).

**Jakten** (rättat samma dag): sonar säger snabb takt en gång per jakt, och L1 hörde jägaren tätt bara i 60 s efter det.
`mat_ljud.mjs` räknar nu hela jakten som nära (från `sonar.ping.fast` tills `sonar.ping.slow` eller tills läget inte är jagat;
tabellen ovan är från före det) och skriver hur många av jägarnas pingar på 65–74 dB som hörs. Ja-boten, frön 1–4 i 8 h, Clyde 1–2:

| hav, tid | före L1 | L1 | nu | av |
|---|---|---|---|---|
| karibien, 1 | 179 | 55 | 176 | 183 |
| karibien, 10 | 105 | 26 | 117 | 183 |
| norska, 1 | 253 | 89 | 250 | 256 |
| norska, 10 | 160 | 55 | 165 | 256 |
| clyde, 1 | 48 | 21 | 48 | 48 |
| clyde, 10 | 28 | 10 | 33 | 48 |

I tid 10 är resten tätare än varannan sekund i verklig tid. Pingarna per minut över hela patrullen i tid 10 blev 3,45 ⇒ 3,75
(karibien), 3,87 ⇒ 4,25 (norska) och 2,09 ⇒ 2,29 (clyde), och utan någon nära är det högst 5 på en minut som förut.

## Hur ljuden låter i siffror

`ljudmat.py` (L2, 2026-12-22) mäter det `web/ljud.py` gör: nivån, nivån genom en bärbar dators högtalare (förenklad: högpass
180 Hz, 24 dB/oktav), A-vägd nivå, andelen energi över 150 Hz, och för filerna storlek, topp och slingornas skarvar.
Det är siffror: ingen har lyssnat.

```bash
uv run python kalibrering/ljudmat.py explosion reactor            # ljuden vars namn innehåller orden; utan ord: alla
uv run python kalibrering/ljudmat.py --rum                         # rummens ljud mot centralen och larmen (R1–R6)
uv run python kalibrering/ljudmat.py --rot KATALOG explosion      # en annan version (git archive), före och efter
uv run python web/ljud.py /tmp/ljud && uv run python kalibrering/ljudmat.py --filer /tmp/ljud
```

L2, före ⇒ efter:

| ljud | RMS, dB | högtalaren, dB | A-vägt, dB | över 150 Hz |
|---|---|---|---|---|
| explosion | −12,8 ⇒ −14,7 | −23,1 ⇒ −19,4 | −28,1 ⇒ −24,2 | 11 ⇒ 46 % |
| nuclear | −9,8 ⇒ −11,8 | −23,1 ⇒ −17,9 | −28,7 ⇒ −22,9 | 6 ⇒ 32 % |
| launch | −20,7 ⇒ −21,6 | −25,8 ⇒ −23,9 | −26,6 ⇒ −27,3 | 32 ⇒ 68 % |
| reactor | −8,7 ⇒ −10,7 | −22,1 ⇒ −16,9 | −27,8 ⇒ −22,0 | 9 ⇒ 37 % |
| turbine | −11,3 ⇒ −11,7 | −19,6 ⇒ −16,1 | −23,9 ⇒ −20,4 | 17 ⇒ 41 % |
| dan (avdelningen) | −18,9 ⇒ −19,7 | −37,4 ⇒ −24,7 | −41,0 ⇒ −29,8 | 2 ⇒ 36 % |

Den totala nivån är alltså lägre, men örat är känsligare i mellanregistret: A-vägt är alla utom avfyringen 3–6 dB starkare
(`dan` 11) också i hörlurar. Det går inte att få dem hörda i högtalaren helt utan det.

Slingorna: skarven är högst 0,61 av slingans egna största knyckar (99,9 %) för alla, efter klientens övertoning på 20 ms; utan den
var den 45 gånger för `dread` och 17 för `groan`, som bara har bas (den värsta före L2: 11,6). Mixern med riktig Web Audio (`OfflineAudioContext` i Chromium, ett prov
för hand): en svag detonation (10 dB) har 11 dB mindre över 1,5 kHz mot sin egen nivå och 39 dB mer kvar efter 3 s än förut, en stark är oförändrad;
åtta starka ljud och fyra lager på en gång når −0,1 dB. Händelserna i slingorna blir 20–94 i minuten och slingan med dem 0,2–3,4 dB svagare än förut.

**Ombord** (L3, 2026-12-22, `ljudmat.py --ombord`): skadekontrollens lager som mixern spelar dem, med händelserna, A-vägt mot båten i
5 knop på turbinen (−33,2 dB). Takten (tonhöjden) räknas inte in. Starkaste stunden (99 % av 50 ms) mot båtens snitt, före ⇒ efter:

| ljud | dB mot båten |
|---|---|
| läcka 0,1 / 0,5 / 2 t/min | +6,6 / +9,0 / +14,7 (oförändrat) |
| reparationens slag | −1,8 ⇒ +4,2 |
| droppar, 1 / 10 t inne | +1,5 / +5,8 ⇒ −2,8 / +1,4 |
| länspumpen / trimpumpen | −4,9 / −8,0 ⇒ −0,8 / −4,1 |
| den tysta filningen | −13,4 ⇒ −7,4 (på smygmotorn −4,3) |

Volymen 50 % är −12 dB: det långa larmet är då −20,7 dB, 12 dB över båten i 5 knop, och det korta −27,5.

**L3, hur ofta** (`mat_ljud.mjs`, frön 1–4 i 8 h, Clyde och nord3 1–2; tid 1 / tid 10, per timme): sänksonaren i Karibien 4,3 / 11,6,
slammer 1,2 / 4,2 (Norska havet 1,0 / 3,9), omladdningens två ljud 0,3 / 0,9–1,8 var. Ingen har lyssnat.

**Rummen** (R1–R6, 2026-12-22, `ljudmat.py --rum`): båten i rummet som `rum.ts` blandar den, A-vägt, mot centralen i samma läge.

| rum, läge | centralen, dB | rummet, dB | skillnad |
|---|---|---|---|
| torpedrummet, lugnt / tråden löper | −33,2 | −34,3 / −31,8 | −1,1 / +1,5 |
| kojerna, lugnt / tystnad i båten | −33,2 / −36,3 | −32,0 / −41,5 | +1,2 / −5,2 |
| radiohytten, för djupt / sambandet / vi sänder | −33,2 | −35,6 / −27,6 / −27,9 | −2,4 / +5,6 / +5,3 |
| maskinrummet, smygmotor 3 kn / turbin 5, 14, 25 kn | −36,3 / −33,2, −29,2, −23,9 | −31,0 / −29,6, −26,0, −22,7 | +5,4 / +3,7, +3,2, +1,2 |
| maskinrummet, 25 kn och läcka 2 t/min | −18,4 | −18,0 | +0,4 |
| tornet, på djupet / ytläge i sjö 6 | −33,2 / −29,5 | −31,9 / −24,7 | +1,3 / +4,9 |

Larmen ligger över det högsta rummet (starkaste stunden): det långa +10,7 dB, det korta +4,9, telefonen +1,1. Förslagstonen är 2,2 dB
under läckan i 25 kn (i centralen 1,8 under), och 2,5 över turbinen i 25 kn utan läcka. Rummens engångsljud har sina starkaste stunder på −20 till −32 dB.

Hur ofta (`ljudspel.py rum=torpedrum`, sedan `mat_ljud.mjs`; Norska havet, frö 1, 4 h, tid 1 / tid 10, per timme): i torpedrummet
kättingen 1,5 / 3,5, bakluckan 0,5 / 1,2, detonationen inifrån 1,0 / 1,7, slammer 2,0 / 4,1; i radiohytten kättingen 0,5 / 1,2 genom skotten. I
centralen (Karibien och Norska havet, frö 1, 4 h) är varje räknat ljud detsamma som med L3:s klient. Ett frö, och ingen har lyssnat.

## Snabbmätningen och dötiden

`snabbvarld.py` (2026-12-21) är `varld.py` i liten skala, lokalt på ungefär en minut: 2 frön, 6 h och ja-boten. Den
skriver huvudsiffrorna i kort form: utfallet, stabens uppgifter (givna och avgjorda), sänkta, pejlade, kontakter (nya
beteckningar), jakter med anfall (undan, förlorad, pågår) och förlusterna, per frö och ihop. Sedan kommer dötiden per
båt och ihop.

```bash
uv run python kalibrering/snabbvarld.py                         # karibien, frön 1–2, 6 h, ja
uv run python kalibrering/snabbvarld.py område=clyde frön=1-4 timmar=3 bot=verktyg --ut snabb.json
uv run python kalibrering/snabbvarld.py område=norska frön=1-4 timmar=12 --epok     # som på servern: epoken, åtta platser
```

**Epokens första 12 timmar** (K1, 2026-12-22; ja-boten, frön 1–4, en kapten inne; utan epok ⇒ med epok från havets startdag):

| hav (start) | första kontakt, min | första order, min | i luckor > 30 min (utan vikt) | jagade | jakter med anfall | förluster |
|---|---|---|---|---|---|---|
| clyde (20, fred) | 61, 61, 62, 61 ⇒ samma | ingen ⇒ ingen | 5 ⇒ 8 % (38 ⇒ 45) | 22 ⇒ 8 % | 4 ⇒ 1 | 0 ⇒ 0 |
| nord3 (24, kris) | 113, 16, 62, 23 ⇒ 12, 97, 15, 396 | ingen ⇒ ingen | 2 ⇒ 1 % (58 ⇒ 60) | 0 ⇒ 0 % | 0 ⇒ 0 | 0 ⇒ 0 |
| karibien (26, kris) | 142, 91, 51, 61 ⇒ 0, 201, 61, 49 | 250, 61, 61, 61 ⇒ 61, 241, 61, 72 | 1 ⇒ 3 % (36 ⇒ 23) | 30 ⇒ 37 % | 10 ⇒ 6 | 1 ⇒ 0 |
| norska (27, kris) | 114, 79, 92, 108 ⇒ 62, 229, 66, 118 | 61, 161, 61, 61 ⇒ 61 i alla | 2 ⇒ 2 % (33 ⇒ 31) | 31 ⇒ 46 % | 10 ⇒ 11 | 0 ⇒ 0 |

Order är stabens uppgifter; Clyde och Barents har inga under patrullen, bara patrullordern vid inträdet. Första telegrammet
kom efter 1–6 timmar. Fyra frön räcker inte för skillnader av den här storleken.

**Världens första 12 timmar i fred** (V2, 2026-12-23; `snabbvarld.py --epok`, ja-boten, frön 1–4, en kapten inne). Sedan V1 börjar
alla haven den 21 oktober i fred, så det här och inte tabellen ovan är utgångsläget för 9.2:

| hav | median, p95, längsta (min) | i luckor > 30 min | utan vikt: median, p95, längsta | utan vikt: i luckor | jagade | kontakter | order | jakter med anfall |
|---|---|---|---|---|---|---|---|---|
| karibien | 2, 11, 25 | 0 % | 3, 27, 66 | 17 % | 43 % | 71 | 10 | 9 |
| clyde | 3, 15, 54 | 7 % | 4, 41, 93 | 38 % | 15 % | 58 | 0 | – |
| norska | 2, 9, 26 | 0 % | 3, 28, 70 | 19 % | 45 % | 65 | 12 | 10 |
| nord3 | 3, 16, 31 | 1 % | 6, 56, 163 | 53 % | 0 % | 35 | 0 | 0 |

Inga förluster i Karibien och Norska havet. I Barents kom den första kontakten efter 12–402 min. Norska havet gav 10 uppgifter, varav 8 missades. Barents och
Clyde är tommast: ingen order alls. Inte mätt: `varld.py` i fred, processorn på servern, och hur länge en värld varar i verklig tid
med spelare i flera hav.

**Dötiden** (`dotid.py`, för 9.2; koden bor i `server/dotid.py` sedan S1, så att serverns statistik räknar likadant) är tiden mellan händelser per båt. Händelserna är en ny kontakt, en order från staben
(`TasksOrdered`), ett telegram, ett förslag som inte är skötsel eller tjat (samma `ROUTINE_SUGGESTIONS` och samma regel
som riktmärket), ett larm och en rapport av vikt (`Report.rank` ≥ 1, inte svar på kaptenens order eller systemrader).
Händelser inom 60 s är samma stund. Tiden då fienden har oss är ingen lucka, efter kaptenens beslut 2026-12-19. Luckorna
skrivs i speltid och i väggtid i tid 10: median, 95:e percentilen, längsta lucka och andelen speltid i luckor över
30 min. De skrivs per båt, ihop och ihop utan rapporterna av vikt.

Mätt 2026-12-21 (ja-boten, frön 1–2, 6 h, speltid och inom parentes väggtid i tid 10):

| Område | Median | p95 | Längsta | Utan vikt: p95, längsta | Händelser (12 h) |
|---|---|---|---|---|---|
| karibien | 2 min (0:13) | 14 min (1:22) | 28 min (2:46) | 47 min, 82 min | kontakt 19, order 3, telegram 19, förslag 64, larm 71, vikt 340 |
| clyde | 3 min (0:18) | 18 min (1:47) | 78 min (7:49) | 59 min, 85 min | kontakt 11, order 0, telegram 7, förslag 56, larm 54, vikt 252 |

Clydes längsta lucka var 78 min speltid (nästan 8 min väggtid) i frö 1, där båten var jagad bara 5 % av tiden.

**Takten i världen** (9.2, 2026-12-23; `varld.py takt [timmar] [botar] [frön] [scenario] [skede=fred,kris,krig]`, också med
`matning_ci.py`). Havet öppnas som på servern i valt läge, med en kapten inne av åtta. Måttet är dötiden **utan** rapporterna av
vikt, i väggtid i tid 10: målet är median ≤ 5 min och p95 ≤ 15 min. "Tomt" är andelen av tiden i stunder över 30 speltidsminuter
utan både kontakt och uppdrag (handelsfartyg räknas som kontakt, trålare inte). En kapten i
tid 1 har tio gånger längre luckor i väggtid.

12 h, frön 1–8, i Actions, före ⇒ efter 9.2 (median, p95 och längsta lucka i minuter väggtid):

| hav | läge | bot | median, p95, längsta | tomt | uppgifter | förluster av 8 |
|---|---|---|---|---|---|---|
| karibien | fred | ja | 0,3 / 2,5 / 8,0 ⇒ 0,2 / 2,1 / 5,2 | 10 ⇒ 3 % | 15 ⇒ 27 | 0 ⇒ 0 |
| karibien | kris | ja | 0,3 / 2,6 / 8,6 ⇒ 0,2 / 1,6 / 6,4 | 19 ⇒ 1 % | 21 ⇒ 23 | 0 ⇒ 0 |
| karibien | krig | ja | 0,3 / 3,1 / 8,3 ⇒ 0,3 / 2,5 / 9,0 | 24 ⇒ 0 % | 24 ⇒ 24 | 0 ⇒ 1 |
| karibien | fred | passiv | 0,6 / 21,7 / 41,8 ⇒ 0,6 / 6,0 / 25,8 | 82 ⇒ 49 % | 8 ⇒ 14 | 0 ⇒ 0 |
| karibien | kris | passiv | 0,9 / 24,9 / 41,0 ⇒ 0,9 / 6,0 / 29,0 | 84 ⇒ 47 % | 8 ⇒ 13 | 0 ⇒ 0 |
| karibien | krig | passiv | 0,5 / 5,2 / 36,0 ⇒ 0,5 / 6,0 / 12,0 | 72 ⇒ 30 % | 4 ⇒ 10 | 2 ⇒ 2 |
| clyde | fred | ja | 0,6 / 5,7 / 9,4 ⇒ 0,4 / 3,3 / 10,5 | 11 ⇒ 0 % | 0 ⇒ 37 | 0 ⇒ 0 |
| clyde | kris | ja | 0,5 / 4,5 / 19,2 ⇒ 0,4 / 2,8 / 9,0 | 14 ⇒ 0 % | 0 ⇒ 33 | 0 ⇒ 0 |
| clyde | krig | ja | 0,6 / 4,8 / 20,4 ⇒ 0,4 / 4,1 / 9,4 | 18 ⇒ 3 % | 0 ⇒ 25 | 1 ⇒ 2 |
| clyde | fred | passiv | 0,4 / 6,0 / 22,3 ⇒ 0,5 / 4,5 / 7,3 | 74 ⇒ 31 % | 0 ⇒ 20 | 1 ⇒ 1 |
| clyde | kris | passiv | 0,4 / 6,0 / 22,3 ⇒ 0,5 / 4,5 / 7,3 | 74 ⇒ 31 % | 0 ⇒ 20 | 1 ⇒ 1 |
| clyde | krig | passiv | 0,3 / 6,0 / 12,0 ⇒ 0,4 / 4,1 / 7,3 | 70 ⇒ 29 % | 0 ⇒ 19 | 3 ⇒ 2 |
| nord3 | fred | ja | 0,6 / 5,8 / 17,9 ⇒ 0,5 / 6,0 / 15,1 | 80 ⇒ 36 % | 0 ⇒ 43 | 0 ⇒ 0 |
| nord3 | kris | ja | 0,5 / 6,3 / 15,6 ⇒ 0,5 / 5,3 / 11,8 | 82 ⇒ 37 % | 0 ⇒ 42 | 0 ⇒ 0 |
| nord3 | krig | ja | 0,6 / 6,3 / 18,3 ⇒ 0,5 / 5,4 / 11,8 | 83 ⇒ 34 % | 0 ⇒ 43 | 0 ⇒ 0 |
| nord3 | fred | passiv | 1,2 / 5,7 / 10,5 ⇒ 1,1 / 5,2 / 10,5 | 90 ⇒ 82 % | 0 ⇒ 16 | 0 ⇒ 0 |
| nord3 | kris | passiv | 1,2 / 5,7 / 10,5 ⇒ 1,1 / 5,2 / 10,5 | 90 ⇒ 82 % | 0 ⇒ 16 | 0 ⇒ 0 |
| nord3 | krig | passiv | 1,2 / 5,7 / 10,5 ⇒ 1,1 / 5,2 / 10,5 | 90 ⇒ 82 % | 0 ⇒ 16 | 0 ⇒ 0 |
| norska | fred | ja | 0,3 / 2,7 / 9,4 ⇒ 0,2 / 2,0 / 8,3 | 11 ⇒ 4 % | 20 ⇒ 31 | 0 ⇒ 0 |
| norska | kris | ja | 0,3 / 3,3 / 9,4 ⇒ 0,2 / 1,5 / 9,0 | 12 ⇒ 1 % | 25 ⇒ 32 | 0 ⇒ 0 |
| norska | krig | ja | 0,3 / 2,5 / 9,0 ⇒ 0,2 / 1,5 / 6,4 | 16 ⇒ 5 % | 25 ⇒ 29 | 0 ⇒ 0 |
| norska | fred | passiv | 0,5 / 15,6 / 36,0 ⇒ 0,4 / 6,6 / 31,0 | 84 ⇒ 47 % | 7 ⇒ 15 | 0 ⇒ 0 |
| norska | kris | passiv | 0,5 / 13,2 / 36,0 ⇒ 0,4 / 5,9 / 31,0 | 77 ⇒ 37 % | 7 ⇒ 15 | 0 ⇒ 0 |
| norska | krig | passiv | 0,5 / 12,4 / 36,0 ⇒ 0,4 / 5,2 / 14,6 | 80 ⇒ 44 % | 6 ⇒ 11 | 1 ⇒ 4 |

- **Målet nås i alla 24 fallen**; före låg den passiva över det i Karibien (fred, kris) och Norska havet (fred). Med ja-boten låg
  takten inom målet redan före: det som fattades var uppdragen (Clyde och Barents hade inga) och första timmen.
- **Den passiva botens tomma tid** är mest tid utanför området: den går rakt ut (frön 1–4 i fred: 76 % av den i Karibien, 90 % i
  Nord-3), och där kommer ingen trafik. Barents är fortfarande tommast också med ja-boten (34–37 % tomt, p95 5–6 min mot 6 före): under
  isen finns ingen trafik, bara en ubåt per 4 h.
- **Uppgifterna klaras sällan av botarna** utom bevakningen: spaning, foto och följ kräver att kaptenen söker upp målet. Att följa en
  ubåt under isen klarade ja-boten aldrig (0 av 23, första eftermätningen) och staben ger det inte längre där.
- **Förlusterna** i Norska havet i krig med den passiva boten steg från 1 till 4 av 8, och med frön 9–32 (lokalt, 24 spel) från 5
  till 9: ihop 6 ⇒ 13 av 32 (de 24 före den sista ändringen: ordern vid inträdet läggs ut när den ges). Boten går rakt fram i 12 h och gör ingenting; uppläggen och trafiken för troligen fler fartyg förbi den.
  Ja-boten förlorade ingen båt där (0 ⇒ 0 av 8), men en till
  i krig i Karibien (0 ⇒ 1) och i Clyde (1 ⇒ 2).

**Karibiens uppdrag** (9.3, 2026-12-23). Samma mätning av takten efter 9.3 (Karibien, 12 h, frön 1–8, i Actions; median, p95, längsta), 9.2 ⇒ 9.3:

| läge | bot | median, p95, längsta | tomt | uppgifter | förluster av 8 |
|---|---|---|---|---|---|
| fred | ja | 0,2 / 2,1 / 5,2 ⇒ 0,2 / 2,2 / 5,7 | 3 ⇒ 4 % | 27 ⇒ 30 | 0 ⇒ 0 |
| kris | ja | 0,2 / 1,6 / 6,4 ⇒ 0,2 / 1,6 / 5,2 | 1 ⇒ 4 % | 23 ⇒ 27 | 0 ⇒ 0 |
| krig | ja | 0,3 / 2,5 / 9,0 ⇒ 0,2 / 2,5 / 6,9 | 0 ⇒ 5 % | 24 ⇒ 21 | 1 ⇒ 0 |
| fred | passiv | 0,6 / 6,0 / 25,8 ⇒ 0,4 / 10,3 / 31,0 | 49 ⇒ 52 % | 14 ⇒ 15 | 0 ⇒ 0 |
| kris | passiv | 0,9 / 6,0 / 29,0 ⇒ 0,5 / 8,6 / 29,0 | 47 ⇒ 48 % | 13 ⇒ 15 | 0 ⇒ 0 |
| krig | passiv | 0,5 / 6,0 / 12,0 ⇒ 0,8 / 6,0 / 6,0 | 30 ⇒ 39 % | 10 ⇒ 13 | 2 ⇒ 3 |

Målet (median ≤ 5, p95 ≤ 15) nås i alla sex, men den passiva botens p95 steg i fred och kris: ett uppdrag stänger av trafiken mot båten,
och den som inte går mot fraktfartyget hör inget. Att ge upp fraktfartyget efter 2 h i stället för 3 tog kris från 10,0 till 8,6
och ändrade inget i fred.

**Anfallen i krig** (UT6, 2026-12-25; `anfall_i_krig.py`, 9 h, frön 1–6, lokalt, före ⇒ efter): anfall 8 av 96 ⇒ 20 av 96 uppdrag,
tiden som jagad ja 32 ⇒ 29 %, verktyg 45 ⇒ 43 %, starpom 17 ⇒ 18 %, luckor över 30 min 27 ⇒ 29, 13 ⇒ 14 och 39 ⇒ 42 %. Staben valde 33 anfall och 20
hördes. Innan ohörda anfall drogs tillbaka (`Assignment.unheard`) var det 24 av 99. Med två uppdrag mellan anfallen också före det första
(`ATTACK_FIRST = ATTACK_EVERY = 2`) blev det 9 av 56 på 22 spel: ett pass på 9 h rymmer bara två eller tre uppdrag.
*Förlusterna* (1 ⇒ 0 av 36) gäller bara botar som inte skjuter: de genomförde inget anfall, och 0 av 36 utesluter inte ungefär 8 %. De är inget skäl för
eskortens styrka. Granskningens skjutande bot, grov (styr mot konvojens väg med sanningen, viker inte för eskorten; frön 1–12 per hav, före rättningen):
Karibien 12 av 12 sköt, 5 sänkte, 2 båtar förlorade; Norska havet 4 av 12 sköt, 1 sänkte, 0 förlorade. Mät med en skjutande bot i Actions, minst 50
anfall per hav, innan eskorten eller andelen ändras.

**Anfall som inte gick att nå** (UT6, 2026-12-26; `anfall_i_krig.py bot=verktyg frön=1-12`, 9 h, Karibien och Norska havet, lokalt, 24 spel var, före ⇒ efter):

| | före | efter |
|---|---|---|
| hörda anfall av uppdragen | 15 av 74 (20 %) | 13 av 73 (18 %) |
| varav ur kalendern / runt båten / ur vår rapport | 3 / 11 / 1 | 0 / 13 / 0 |
| strukna inom 10 min från att ordern hördes | 3 | 0 |
| avgjorda: missade / pågick vid passets slut | 9 / 6 | 6 / 7 |
| förlorade båtar | 0 | 0 |
| tiden som jagad (Karibien, Norska havet) | 49, 42 % | 48, 42 % |
| luckor över 30 min | 13 % | 13 % |

De tre strukna låg 14,6, 24,0 och 26,6 nm från båten när ordern hördes: staben valde efter ett läge som var timmar gammalt. Nu krävs att läget är känt på `OWN_KNOWN_NM` (5 nm),
det vill säga en rapport yngre än drygt en timme (`STAFF_DRIFT_KN`), så i praktiken kommer anfallen från uppläggen. Tre fall är få: provet i `tests/test_uppdrag.py` bär regeln,
inte mätningen. Boten löste inget anfall, så svårigheten och förlusterna är fortfarande omätta.

*Oberoende frön* (granskningen, 31–40, samma bot och hav, 20 spel var, före ⇒ efter): strukna inom 10 min 0 av 14 ⇒ 0 av 12. Siffran 3 ⇒ 0 går alltså inte igen, och effekten på strukna
order är liten och osäker. De långa avstånden försvann: hörda på över 20 nm sant avstånd 3 av 14 (25,1, 27,1 och 29,0) ⇒ 0 av 12, ur kalendern 8 ⇒ 1. Andelen anfall 14 av 58 (24 %) ⇒
12 av 60 (20 %; Karibien 29 ⇒ 22, Norska havet 20 ⇒ 18), förlorade båtar 2 ⇒ 2, jagad 51 ⇒ 50 %. Ett anfall löstes före (Norska havet frö 36, kalenderns, hört på 8,5 nm) och inget efter: ett
fall säger inget. Efter granskningens rättelser (gemensamma uppdrag, andras rapporter, radion) gav samma frön samma utfall.
*Andras rapporter* (`rapportens_vag.py karibien krig 1,2,3,4`): en medbåt skickades i 4 av 4 spel både före och efter att hennes läge krävs känt.

Uppdragen var för sig (`karibiens_uppdrag.py <frakt|linjen|jagad> [skede=…]`, ja-boten, frön 1–8, lokalt):

| uppdrag | läge | klart | tid i median när det gick |
|---|---|---|---|
| fraktfartyget | fred | 6 av 8 | 48 min |
| linjen | kris | 4 av 8 | 178 min |
| linjen | krig | 2 av 8 | 122 min |
| jagad | kris | 4 av 8 | 93 min |
| jagad | krig | 8 av 8 | 72 min |

Linjen var 0 av 8 i kris och 0 av 4 i krig i första bygget. Det som hjälpte: kursen dit utan marschfart, jagaren får rapporteras i en timme efter
jakten också på en dålig lösning med känt läge, och uppdraget slutar inte när jagaren går hem.
Jagad efter granskningen (jagarnas lägen var för sig, vägen undan från båda), 16 frön: 9 av 16 i kris och 16 av 16 i krig, som före.

**Det första uppdraget** (FU1, 2026-12-24; `forsta_uppdraget.py`, frön 1–8, lokalt). Uppdraget gavs i alla 192 försök av botarna `ja` och `själv`,
och staben fick rapporten i 185. "Genomgången klar" är att starpom kom till slutet; tiden är spelminuter i `tid 1` från första meningen, minst–median–mest:

| hav | ja: löst, genomgången klar (fred / kris / krig) | tid, fred | själv: löst, genomgången klar | tid, fred |
|---|---|---|---|---|
| Karibien | 8/8/8, 6/6/8 av 8 | 21–24–28 | 8/8/8, 7/7/8 | 17–22–28 |
| Clyde | 8/8/8, 5/5/8 | 26–29–37 | 6/7/8, 4/4/8 | 24–26–27 |
| Norska havet | 7/8/7, 7/7/7 | 19–23–25 | 7/8/7, 7/7/7 | 22–26–28 |
| Barents, under isen (råken) | 8/8/8, 7/7/7 | 42–65–95 | som ja: navigatören föreslår | som ja |

- I Clyde pejlar jagarna sändaren och kommer: då väntar slutet på att det blivit lugnt, och i fred och kris kommer det i en del spel aldrig inom tre timmar.
- Kaptenen som bara säger ja till uppdraget och sedan tiger (`tyst`) får 3–12 rader, och sedan ger starpom upp.
- Under språngskiktet hördes ett handelsfartyg i 9–11 kn först på 2–3 nm, efter 50 min. Därför går fartyget i 13–15 kn, och starpoms första
  order tar oss över skiktet: kontakten kom inom några minuter.
- Råken är inte 20–25 min: vägen dit är 4–5 nm i smygfart, och råken ska hittas.
- Botarna visar att uppdraget går att klara. Om en människa förstår det visar de inte.
- Tabellen är från före granskningen. *Efter den* (samma dag, `omtag=0`: bara första försöket): Clyde med tre båtar, ja-boten, 16 frön: staben fick rapporten och
  kaptenen hörde att uppdraget var löst i 16/16/13 (fred/kris/krig; i krig hade staben inget uppdrag att ge i tre), genomgången gick till
  slutet i 13/11/12, och botten föreslogs aldrig (före: i alla). De andra haven, 8 frön: slutord i 7/7/8 i Karibien, 7/7/7 i Norska havet och 8 av 8
  under isen (fred; genomgången tar inte längre slut när båten stöter i is som drivit in). Boten `själv` i Clyde: slutord i 5/5/7 av 8, lika med före inom slumpen.
- Boten `nej` (nej till allt utom uppdraget): genomgången tar slut i alla hav, under isen efter ungefär fem minuter.

**Norska havets uppdrag** (9.6, 2026-12-23; lokalt i molnets container, Linux). Takten i Norska havet (12 h; median, p95, längsta i minuter
väggtid i tid 10; målet är median ≤ 5 och p95 ≤ 15):

| skede | passiv (frön 1–8) | ja-boten | tomt > 30 min, passiv / ja | förlorade, passiv / ja |
|---|---|---|---|---|
| fred | 0,4 / 6,8 / 31,0 | 0,2 / 1,6 / 8,3 (frön 1–8) | 50 % / 3 % | 0 av 8 / 0 av 8 |
| kris | 0,4 / 6,1 / 31,0 | 0,2 / 1,4 / 9,0 (frön 1–8) | 39 % / 2 % | 0 av 8 / 0 av 8 |
| krig | 0,4 / 5,0 / 14,6 | 0,3 / 1,7 / 7,2 (frön 1–16) | 42 % / 6 % | 4 av 8 / 0 av 16 |

Den passiva boten tar emot få order, så dess längsta tystnad (31 min) är havet utan uppdrag. Ja-boten i krig förlorade 0 av 16 före 9.6 (samma
frön), 5 av 16 med scenariots skjutande ubåt i duellen, 3 och 2 när den väntade 15 och 30 min, och 0 av 16 när den bara skjuter om den hört oss skjuta.
På nya frön (17–32) i krig förlorade ja-boten 1 av 16: svansen, som hade kvar båten efter fristen. Takten där 0,3 / 1,7 / 7,4.

Uppdragen var för sig (`norska_uppdrag.py`, ja-boten):

| uppdrag | fred | kris | krig |
|---|---|---|---|
| svansen, undkom (frön 17–32) | 16 av 16 | 16 av 16 | 13 av 16, 2 missade, 1 förlorad |
| duellen, rapporterad | 15 av 16 (frön 1–16) | 9 av 16 (frön 1–16) | 17 av 24, 0 förlorade (frön 17–40) |
| övningsduellen (frön 1–16) | 3 avgjorda, 2 oavgjorda | 2 avgjorda, 3 oavgjorda | ges inte |

Övningsduellen kunde inte ges i 11 av 16 frön: de två båtarna låg längre isär än 24 nm. Världsoraklet (`varldsorakel.py hav=norska`, fyra båtar som
vilar och går in igen, 8 h, frön 1–4): inga larm.

**Efter granskningens rättelser (2026-12-23, ordern dras inte tillbaka före tillfället):** hur ofta uppdragen når båten i krig (ja-boten, 12 h, frön
33–48), före ⇒ efter: duellen 5 ⇒ 15 (indragna 10 ⇒ 0), svansen 1 ⇒ 7 (8 ⇒ 0), följ 3 ⇒ 3 (11 ⇒ 3), bevakning 21 ⇒ 9; förlorade 1 ⇒ 1 av 16.
Svansens frist i krig 25–35 ⇒ 40–50 min: förlorade 5 ⇒ 3 av 24 (frön 41–64) och 4 ⇒ 2 av 24 (nya, 65–88). Duellen i krig: 12 av 24 rapporterade,
0 förlorade (frön 41–64). Takten med ja-boten: fred 0,2 / 1,4 / 8,3, kris 0,2 / 1,5 / 9,0 (frön 1–8), krig 0,3 / 1,7 / 7,2 (frön 1–16, 1 förlorad).
Tabellerna ovan och riktmärket nedan är från före rättelserna.

Världens riktmärke för Norska havet (`varld.py riktmärke timmar=24 scenario=norska-varld`, frön 1–8): i luckor > 30 min passiv 89 %, ja-boten 29 %,
verktygsboten 18 %; vägd lucka 297, 27 och 16 min; förlorade 1, 0 och 0 av 8.

**Clydes uppdrag** (9.4, 2026-12-23). Takten i Clyde (12 h, frön 1–8, i Actions; median, p95, längsta), 9.2 ⇒ 9.4:

| läge | bot | median, p95, längsta | tomt | uppgifter | förluster av 8 |
|---|---|---|---|---|---|
| fred | ja | 0,4 / 3,3 / 10,5 ⇒ 0,4 / 4,7 / 9,0 | 0 ⇒ 0 % | 37 ⇒ 36 | 0 ⇒ 0 |
| kris | ja | 0,4 / 2,8 / 9,0 ⇒ 0,5 / 5,2 / 9,0 | 0 ⇒ 1 % | 33 ⇒ 37 | 0 ⇒ 0 |
| krig | ja | 0,4 / 4,1 / 9,4 ⇒ 0,7 / 4,7 / 18,9 | 3 ⇒ 2 % | 25 ⇒ 23 | 2 ⇒ 2 |
| fred | passiv | 0,5 / 4,5 / 7,3 ⇒ 0,4 / 4,9 / 8,7 | 31 ⇒ 26 % | 20 ⇒ 20 | 1 ⇒ 1 |
| kris | passiv | 0,5 / 4,5 / 7,3 ⇒ 0,4 / 4,9 / 8,7 | 31 ⇒ 26 % | 20 ⇒ 20 | 1 ⇒ 1 |
| krig | passiv | 0,4 / 4,1 / 7,3 ⇒ 0,4 / 4,4 / 8,4 | 29 ⇒ 28 % | 19 ⇒ 18 | 2 ⇒ 3 |

Målet (median ≤ 5, p95 ≤ 15) nås i alla sex. I krig med ja-boten slutade dessutom två patruller i förtid (`patrol_done`). Med ja-boten gav staben
inspelningen 24 gånger (23 band) och fyrarna 36 (25 rapporterade, 11 missade). Mätt före den sista ändringen: förslaget om
periskopdjup vid fyrarna upprepas var 15:e i stället för var 10:e minut (radions var 6:e i stället för var 3:e).

Uppdragen var för sig (`clydes_uppdrag.py <inspelning|fyrar> [skede=…]`, ja-boten, lokalt):

| uppdrag | fred | kris | krig |
|---|---|---|---|
| inspelningen, frön 1–32 | 32 | 32 | 32 |
| fyrarna, frön 1–16 | 16 | 16 | 15 (1 förlorad) |

Inspelningen i första bygget, 16 frön: 10, 11 och 13. Utan lägesrapport före bandet 16, 16 och 15; resten gjorde djupet och fören mot vägen.

**Barents uppdrag** (9.5, 2026-12-23). Takten i Barents (12 h, frön 1–8, i Actions; median, p95, längsta), 9.2 ⇒ 9.5:

| läge | bot | median, p95, längsta | tomt |
|---|---|---|---|
| fred | ja | 0,5 / 6,0 / 15,1 ⇒ 0,6 / 4,8 / 16,8 | 36 ⇒ 27 % |
| kris | ja | 0,5 / 5,3 / 11,8 ⇒ 0,6 / 4,6 / 14,1 | 37 ⇒ 27 % |
| krig | ja | 0,5 / 5,4 / 11,8 ⇒ 0,5 / 4,7 / 14,1 | 34 ⇒ 37 % |
| fred, kris, krig | passiv | 1,1 / 5,2 / 10,5 ⇒ 1,0 / 5,3 / 10,5 | 82 ⇒ 59 % |

Målet (median ≤ 5, p95 ≤ 15) nås i alla sex, och ingen båt förlorades. Med ja-boten rapporterades råken 45 gånger av 47 (två missade, en i fred och
en i kris). Nya frön, 9–16: fred 0,5 / 5,0 / 16,3 och krig 0,5 / 4,5 / 15,9, råken 32 av 32. Den passiva missar alltid råken.

På 30 andra frön (100–129, krig, ja-boten) missades råken 4 gånger av 73 med samma kod. Tomtiden i krig, 34 ⇒ 37 %, är brus: på de fröna gick den
från 45 till 41 % med granskarens mått.

Efter rättelserna i den andra granskningen, samma frön 100–129 i krig (12 h, i Actions): takten 0,5 / 4,3 / 20,9, tomt 26 %, ingen båt förlorad och råken
rapporterad 72 av 72. Uppdraget för sig på nya frön: fred 54 av 54 (400–415, 500–515 och 524–547), krig 46 av 46 (500–547), median 57–60 min, p90 73–82.

Efter rättelserna om stöten i isen (tredje och fjärde granskningen): ja-boten på nya frön 720–743 23 av 24 i fred och 23 av 24 i krig, median 60 min,
p90 76 (frö 740 missades likadant före dem). Grund gång i fred, frön 700–717 eller 700–711, från 22–30 m: ja till allt 12 av 12 rapporterade; nej till
djup 60 18 av 18 (9 stötar); `djup 26` mitt i sökandet 18 av 18 (5); nödblåsning efter stöten 11 av 12 (6); djup 17 eller ytläge som svar 12 av 12 (2).
Ingen djuporder utan kaptenens ord. Sex timmar med ja-boten, frön 400–423 i fred och 200–215 i krig: 12 stötar ⇒ 2 när djupet föreslås före farten
också efter rapporten och med `sök råk`, skrovet orört. Arktis som baslinjen (frön 0–3). Stilla på över 25 m i perioder över fem minuter, tolv timmar med ja-boten: krig, frön 221, 223–225, 228
och 229, 348 minuter ⇒ 0; fred, frön 300–305, 0. Efter den sista ändringen: fred och krig 16 av 16 var (744–759), och nej, `djup 26`, nödblåsning och
djup 17 eller ytläge 8 av 8 var (712–719).

Uppdraget för sig före dem (`barents_uppdrag.py [skede=…]`, lokalt): ja-boten i fred 39 av 39 (frön 40–55 och 60–83), i kris och krig 24 av 24
var (frön 300–323), median 60 min, p90 78–94 min. Botkaptenen: fred 16 av 16 (frön 1–16), krig 12 av 12 (frön 17–28). På ungefär ett
frö av fyrtio finns ingen plats nära nog (frö 50, 137); då ger staben något annat.

## Spela upp en spelares värld

`spela_upp.py` (planens V3, 2026-12-20) öppnar ett områdes sparfil från servern och spelar upp havet huvudlöst som
servern spelade det. Servern sparar området med rummets journal (`sim.net.Room.journal`: kaptenernas order, kaptenen
in och ut, starpom, vilan, nya båtar och havets takt, med världens tid och ett löpnummer; de 50 000 senaste raderna).
Skriver en kapten `fel <kort text>` i orderraden antecknar rummet tiden, båten, texten och var båten låg
(`Room.note`, markeringen; de 100 senaste), området sparas genast och en kopia läggs i `omraden/fel/` (de 20 senaste).
Spelaren får "Antecknat." och inget mer. Bara världens områden antecknar: i uppdragen (workern) och lobbyns rum är
`fel` en order som besättningen inte förstår.

Verktyget bygger rummet som servern gör när området öppnas (`Area._resume`), med kaptenerna som var ombord när filen
sparades, och spelar journalen sekund för sekund: en sekund går bara när en kapten är ombord, som på servern. Med
`--fel N` börjar det från den nyaste fil bredvid (huvudfilen, `kopior/`, `fel/`) som sparats senast `--fore` före
markeringen, och journalen tas ur den nyaste filen. Vid varje markering skrivs båtens läge mot det antecknade, och vid
den nyaste filens tid alla båtar mot den filen ("uppspelningen följer servern", annars hur långt ifrån). Rapporterna
per båt (`--bara`, `--tyst`), kaptenens order (`KAPTEN`) och rummets händelser (`RUM in`, `ut`, `starpom`, `vila`,
`ny`), sanningsloggen (`--sanning`), världsoraklets regler (`--orakel`, `varldsorakel.py`), plottet mot sanningen och
översikten (`--plott`, `--oversikt`, som lägesbyggaren). Med `--kor` går havet vidare efter journalen utan kaptener.

```bash
uv run python kalibrering/spela_upp.py karibien.json.gz --lista          # havets tid, båtarna, journalen, markeringarna
uv run python kalibrering/spela_upp.py karibien.json.gz --fel -1 --fore 10m --efter 5m --orakel --sanning
uv run python kalibrering/spela_upp.py kopior/karibien-20261220-120000-000.json.gz --bara B2 --plott B2
```

Lägesbyggaren öppnar samma filer när man vill ändra läget (`lage.py --sparfil karibien.json.gz -a "vakna alla" …`).

**Hämta filerna från servern** (för hand; agenterna når aldrig servern). Tjänsten har `DynamicUser=yes` och
`StateDirectory=k114`, så filerna står i `/var/lib/k114/omraden/` (en länk till `/var/lib/private/k114`) och läses
med sudo:

```bash
mkdir -p ~/k114-fel && ssh hetzner 'sudo tar -C /var/lib/k114 -czf - omraden/karibien.json.gz omraden/fel omraden/kopior' \
    | tar -C ~/k114-fel -xzf -
uv run python kalibrering/spela_upp.py ~/k114-fel/omraden/karibien.json.gz --lista
```

Prova lokalt utan servern: starta lobbyn (`uv run python -m server`), gå in i Världen i klienten, skriv `fel …`, och
läs filen ur `~/.local/state/k114/omraden/` (eller `$STATE_DIRECTORY`). Testerna (`tests/test_spela_upp.py`) gör ett
område med `server/omrade.py` direkt.

Orderna har sin text så långt bak som den äldsta kopian (SP1, `docs/SERVER.md` § 3): `--fore` når alltså till den, text som inte var en
order står som "…", och en fil ur arkivet har ingen text (verktyget säger nej vid den första ordern).

Gränserna: journalen har de 50 000 senaste raderna, så en fil som sparats före journalens första rad går inte att
spela vidare ur (verktyget säger det), och en fil från före V3 har ingen journal (den börjar när området öppnas med
den nya koden). Uppspelningen förutsätter att spelet är deterministiskt ur sparfilen (`tests/test_state.py`); går den
isär säger jämförelsen det.

## Profilering

`profil.py` (2026-12-20) mäter var simuleringens tid går. Det kör ett scenario, eller världspatrullen med N båtar i
samma hav (`world_patrol_room` och `Sea`, som `tests/test_campaign.py`), med ja-boten och ett fast frö; vyerna byggs
och packas som servern skickar dem (`GameHost.views`, `ChartItems`/`SonarItems`, `wire.dumps`) var 2,5:e spelsekund
(fyra i väggsekunden i tid 10) och spelet sparas var 5:e spelminut. Mätningen sker utifrån: verktyget omsluter
metoder och funktioner (världens tick och delarna i det, varje AI och spawner per klass, varje stations `update`,
kunskapens händelser, TMA, vyerna, paketen, sparandet) och räknar egen tid, så att delarna summerar till hela tiden.
Sedan samma spel en gång till under cProfile, med de 25 dyraste funktionerna kumulativt och eget.

```bash
uv run python kalibrering/profil.py --scenario konvoj-kort            # hela scenariot (högst 4 h)
uv run python kalibrering/profil.py --varld 8 --minuter 120 --utan-cprofile --json ut.json
```

**Före och efter snabbningarna** (Macen, ms per spelsekund och båt, frö 1, före = main 16009b8, efter = grenen;
körda efter varandra med annan last på datorn, så jämför paren och inte siffrorna mellan dagar; utfallen desamma):

| Mätning | Före | Efter | Gånger | Dyraste delen före → efter |
|---|---|---|---|---|
| kuba-kort, hela (2700 s med uppvärmningen) | 1,40 | 0,86 | 1,6× | TMA 0,76 → 0,36; trålarna 0,073 → 0,007 |
| konvoj-kort, hela (4800 s) | 2,62 | 1,47 | 1,8× | TMA 1,71 → 0,70; paketen 0,27 → 0,17 |
| krig-kort, hela (10 500 s) | 1,98 | 1,03 | 1,9× | TMA 0,94 → 0,24; paketen 0,41 → 0,22 |
| karibien × 8 båtar, 2 h | 2,97 | 1,91 | 1,6× | paketen 1,10 → 0,65; sonarens svep 0,90 → 0,42; TMA 0,21 → 0,09 |

Med 8 båtar i tid 10 är det 8 · 10 · 1,91 ms ≈ 15 % av en kärna på Macen (förut 24 %). Under hög last på datorn
(andra flöden, belastning ~25) blev alla siffrorna 5–7 gånger större men fördelningen densamma.

Vad tiden gick till före (andel): i scenarierna TMA 46–65 % (plottets Levenberg–Marquardt från sju startavstånd,
brytpunktstestet), paketen och JSON 5–17 %, sonarens svep 4–6 %. I världen med 8 båtar paketen 36 %, sonarens svep
31 % (`masking_noise` gick igenom alla fartyg för varje kontakt, och varje båt lyssnar på alla), TMA 6 %, sparandet 4 %.

Snabbningarna (varje en commit; samma rapporter: fingeravtrycket 120 min × 3 frön mot main, världen med 8 båtar
60 min med egen hash av rapporter och vyer, `tests/valj.py` före varje commit, `kontroll.py` mot baslinjen):

| Ändring | Var | Vinst |
|---|---|---|
| LM räknar residualerna en gång per punkt, jakobianen och normalekvationerna bara där steget godtas | `tma.py` `_levenberg_marquardt` | TMA ~1,9× (300 slumpade problem, bit för bit samma) |
| Den raka lösningen sparas för brytpunktstestet på samma bäringar (16 senaste, nycklade på bäringsobjekten) | `tma._straight_fit` | ytterligare ~1,5× på samma problem; 27 % träffar i konvoj-kort |
| Lösningen på oförändrade bäringar räknas inte om (64 senaste; bara framräkningen till nu görs) | `tma._fit` | krig-kort 43 % av lösningarna, konvoj-kort 17 %, kuba-kort 11 % |
| Sonarens svep: bakgrundsbruset, eget brus och fartygen som kan dölja en gång per svep, ordnade efter bäring | `World.hydrophones`, `Maskers`, `SonarStation.update` | sonarens svep i världen 0,90 → 0,42 |
| Paketen slår upp delarna efter objektet (id) först, efter värdet bara för nya objekt | `remote._ById`, `ChartItems.pack`, `SonarItems.pack` | ~1,6–1,8× på paketen (tecken för tecken samma) |
| Tråden: exakta grundtyper först, fälten och namnet per klass en gång | `wire.encode` | ~1,6× på JSON-kodningen |
| Radion läser klockan en gång per varv över sambandstillfällena | `RadioStation.window_pending`, `update` | radion i världen ~0,06 → 0,03 |
| Trålaren räknar bottnen under trålen bara när ubåten är nära vajern | `fishing.Trawler._fouls` | trålarna 10× (kuba-kort 0,073 → 0,007) |

Provat och **skulle ändra spelet** (inte gjort):

- Kölens tre punkter i ett numpy-anrop (`seabed.keel_clearance`, botten 3–5 % av tiden): numpys vektoriserade
  `tanh`/`exp`/`sin` skiljer i sista biten från samma funktion på en skalär, 11 punkter av 207 000 i alla scenariers
  bottnar. Vinsten högst ~3 %.
- Färre startavstånd i TMA (tre i stället för sju, eller ett från förra lösningen): solve ~1,7–2,1× snabbare på
  200 slumpade problem, utan synlig skillnad i kvalitet eller avstånd där, men lösningarna blir andra i sista biten
  och därmed spelet; TMA är fortfarande 25–45 % av tiden i scenarierna.

**Varmstarten (T1, 2026-12-21).** Plottets LM börjar från spårets förra lösning på samma ben (`tma._warm_fit`,
`Knowledge.resolve`), och brytpunktstestets ben från den raka lösningen; sju startavstånd bara när varmstarten inte
konvergerar, passar sämre än normaliserad chi² 2 (`WARM_MAX_FIT`), ger fart över 35 kn eller avstånd utanför
0,5–28 nm. Ändrar spelet i sista decimalen (fingeravtrycket flyttar), `kontroll.py` som baslinjen. Ms per spelsekund
och båt (frö 1, Macen, före = f8d683d):

| Mätning | Före | Efter | TMA före → efter |
|---|---|---|---|
| karibien × 8 båtar, 2 h | 1,286 | 1,277 | 0,059 → 0,045 (4,5 % → 3,6 %) |
| konvoj-kort, hela | 1,453 | 1,180 | 0,678 → 0,408 (47 % → 35 %) |
| krig-kort, hela | 1,000 | 0,939 | 0,235 → 0,170 (24 % → 18 %) |

I konvoj-kort (cProfile) går 4 av 5 lösningar från varmstarten (~2 ms mot ~17 ms för sju starter); av varmstarterna
faller ~11 % tillbaka (de flesta för att målet girat, chi² > 2). Det som är kvar av TMA är de kalla sökningarna (nya
ben, omstarter, återfallen) och manöverbrusets två varv.

Plottet mot sanningen (`tma_kvalitet.py ovning,kuba,konvoj-kort,sundet,krig-kort 16 120`), före ⇒ efter:

| kvalitet | n | grovt fel | > 3σ | kurs > 90° |
|---|---|---|---|---|
| osäker | 2029 ⇒ 2086 | 18,1 ⇒ 18,4 % | 12,6 ⇒ 12,4 % | 7,4 ⇒ 7,3 % |
| god | 1439 ⇒ 1491 | 4,8 ⇒ 4,7 % | 5,6 ⇒ 5,6 % | 2,4 ⇒ 2,2 % |
| säker | 430 ⇒ 435 | 0,7 ⇒ 0,7 % | 1,6 ⇒ 1,6 % | 0,2 ⇒ 0,2 % |

Övning, kuba och sundet är nästan tecken för tecken samma; skillnaden ligger i konvoj-kort (goda grovt fel 4,0 ⇒ 3,6 %)
och krig-kort (11,4 ⇒ 10,2 %, 317 ⇒ 374 goda). `kontroll.py` som baslinjen (sparad efter T1: konvoj-kort ja missad
konvoj 3 ⇒ 2 av 16, krig-kort ja klar 6 ⇒ 5 av 16). Världens riktmärke (`matning_ci.py 24 passiv,ja,verktyg 8`, i Actions,
f8d683d ⇒ 7660bd7): rapporten tecken för tecken samma (ja 28 % i luckor > 30 min och vägd 24 min, verktyg 17 % och 12 min). De två andra delarna av T1 behövdes inte: plottet räknar redan om var
30:e s (`PLOT_INTERVAL`), inte vid varje bäring, och brytpunktstestet går bara med omräkningen och är efter
varmstarten ~9 % av TMA i konvoj-kort; att glesa ut det skulle fördröja manöverlarmen för någon procent.

Det som är kvar: i scenarierna TMA (själva LM-räkningen) och paketen; i världen paketen (sonarvyns och profilens
~1300 + 2100 delar per båt och sändning), sonarens svep (spritt på många små funktioner: tröskeln, döda sektorn,
utbredningen per kontakt), sparandet (~7 %) och jagarnas AI.

## Starpom och uppdraget

`starpom_uppdrag.py` (2026-12-24): staben ger ett uppdrag av varje slag, starpom har befälet, och varje beslut som tar från uppdraget det som det
behöver (dyker, girar bort, stannar, saktar, lämnar platsen, också sista sjömilen och mot ett vrak) räknas, med rådet och om en fara pågick. Fartyget
ordern gäller läses ur sanningen, så att plottets ben om det inte räknas som brott. Tiden räknas också: minuterna utan fara då vi går från platsen
("bort") av dem då uppgiften där är ogjord, och minuterna på mastdjup med ett fientligt örlogsfartyg inom 5 och 3 nm. Dessutom minuterna på botten,
följda råd upp till masterna ("upp") och starpoms "Faran är över" ("åter"), och hur många av dem som kom med ett sådant fartyg inom 3 nm (sanningen).

```bash
PYTHONHASHSEED=0 uv run python kalibrering/starpom_uppdrag.py [uppdrag=frakt,foto] [läge=ute|hytt|ja] [skede=krig] [frön=1-6] [spara=fil]
```

Utloggad kapten (`ute`), 2,5 h, frön 1–3, före uppdragets steg ⇒ efter (`stations/steps.py`):

| Uppdrag (3 patruller var) | Brott utan fara | Bort, min | Mast inom 5 nm, min | Jagad, min |
|---|---|---|---|---|
| frakt | 3 ⇒ 1 | 1 ⇒ 1 | 0 ⇒ 0 | 0 ⇒ 0 |
| linjen | 7 ⇒ 0 | 62 ⇒ 23 | 0 ⇒ 0 | 134 ⇒ 131 |
| foto | 10 ⇒ 0 | 45 ⇒ 21 | 45 ⇒ 12 | 5 ⇒ 43 |
| spaning (Karibien, Norska havet) | 4 ⇒ 4 | 14 ⇒ 0 | 0 ⇒ 0 | 251 ⇒ 268 |
| anfall (Karibien, Norska havet) | 12 ⇒ 7 | 31 ⇒ 0 | 22 ⇒ 14 | 171 ⇒ 254 |
| följ (Karibien, Norska havet) | 19 ⇒ 11 | 1 ⇒ 1 | 5 ⇒ 4 | 214 ⇒ 167 |
| bevakning (fyra hav) | 7 ⇒ 1 | 35 ⇒ 4 | 0 ⇒ 0 | 6 ⇒ 0 |
| fyrar | 12 ⇒ 0 | 12 ⇒ 0 | 0 ⇒ 0 | 0 ⇒ 0 |
| duell | 1 ⇒ 0 | 9 ⇒ 9 | 0 ⇒ 0 | 0 ⇒ 0 |
| avledningen, vakten | 7 ⇒ 1 | 27 ⇒ 22 | 39 ⇒ 2 | 121 ⇒ 39 |
| första uppdraget (två hav; utan steg) | 8 ⇒ 8 | 422 ⇒ 422 | 21 ⇒ 21 | 0 ⇒ 0 |
| jagad, inspelning, råken, svansen, överfarten | 0 ⇒ 0 | 0 ⇒ 0 | 0 ⇒ 0 | 182 ⇒ 182 |
| Summa av 75 | 90 ⇒ 33 | 659 ⇒ 503 | 132 ⇒ 53 | 1084 ⇒ 1084 |

Inga förluster. I krig (frön 1–4, 2 h, linjen, foto, spaning, anfall, följ, bevakning) brott 53 ⇒ 24, bort 255 ⇒ 34 av cirka 2 450 min, mast inom
5 nm 49 ⇒ 20 och inom 3 nm 8 ⇒ 1, jagad 383 ⇒ 430, förlorade 0 ⇒ 0 av 24; anfallets brott där 5 ⇒ 8. Den första mätningen (122 ⇒ 38) underskattade: spaning och
anfall hade ingen plats att bryta, och de sista tre sjömilen och tiden bort räknades inte. Kvar är mest plottets ben, i spaning, anfall och följ, och att lyssna
akterut i tre minuter. Spelen är få per uppdrag och banorna skiljer sig, så enskilda rader är osäkra (fotots jagade minuter).

**Anfallets jagade minuter i krig är en följd, inte slump** (granskningen, Karibien, frön 1–28, koden före stegen ⇒ med dem): 926 ⇒ 1396 min, +17 per
patrull (95 % 5–29, p = 0,01), mer i 15 frön och mindre i 7, median 27 ⇒ 48; första jakten efter 85 ⇒ 75 min, utan jakt 5 ⇒ 3 av 28; sjunkbomber 0 ⇒ 28
(19 i frö 4, en träff, skrov 0,92); sänkta 0 ⇒ 0. Vi håller vägen mot konvojen och går in till eskorten, där vi förut tog ett sökben bort. Utan säker
skillnad: foto krig 219 ⇒ 249 (22 frön), foto kris 166 ⇒ 156 (12), spaning krig 973 ⇒ 941 (22), spaning kris 588 ⇒ 540 (12), bevakning kris 141 ⇒ 105
och krig 172 ⇒ 156 (12), frakt fred 53 ⇒ 87 (12, p = 0,37).

**Efter granskningens rättelser** (`602bdfb3` ⇒ efter; utloggad, Karibien, 2–2,5 h, foto i fred 4 h; inom 3 nm inom parentes; inga förluster):

| Uppdrag | Brott | Bort, min | Mast inom 3 nm, min | Botten, min | Upp | Åter | Jagad, min | Klara |
|---|---|---|---|---|---|---|---|---|
| foto kris, 1–12 | 1 ⇒ 2 | 78 ⇒ 94 | 35 ⇒ 4 | 7 ⇒ 0 | 36 (17) ⇒ 31 (12) | 23 (18) ⇒ 9 (5) | 156 ⇒ 156 | 0 ⇒ 0 |
| foto krig, 1–12 | 2 ⇒ 0 | 58 ⇒ 57 | 21 ⇒ 4 | 51 ⇒ 0 | 28 (8) ⇒ 30 (10) | 7 (5) ⇒ 5 (3) | 193 ⇒ 194 | 0 ⇒ 2 |
| foto fred, 21–32 | 6 ⇒ 2 | 53 ⇒ 103 | 12 ⇒ 8 | 113 ⇒ 0 | 37 (19) ⇒ 30 (16) | 24 (18) ⇒ 11 (6) | 564 ⇒ 361 | 3 ⇒ 5 |
| frakt fred, 21–32 | 19 ⇒ 18 | 1 ⇒ 1 | 4 ⇒ 3 | 0 ⇒ 0 | 22 (3) ⇒ 18 (1) | 2 (0) ⇒ 1 (0) | 159 ⇒ 151 | missade 1 ⇒ 2 |
| spaning krig, 21–32 | 12 ⇒ 11 | 14 ⇒ 14 | 1 ⇒ 1 | 0 ⇒ 0 | 15 (3) ⇒ 15 (3) | 0 ⇒ 0 | 268 ⇒ 268 | |
| avledningen kris och krig, 21–28 | 1 ⇒ 1 | 127 ⇒ 91 | 19 ⇒ 5 | 0 ⇒ 0 | 41 (12) ⇒ 44 (14) | 16 (8) ⇒ 16 (6) | 249 ⇒ 253 | 3 ⇒ 2 |
| anfall krig, 1–12 | 19 ⇒ 20 | 0 ⇒ 0 | 4 ⇒ 4 | 0 ⇒ 0 | 13 (2) ⇒ 13 (2) | 0 ⇒ 0 | 447 ⇒ 447 | |
| bevakning kris, 1–8 | 1 ⇒ 2 | 3 ⇒ 6 | 0 ⇒ 0 | 0 ⇒ 0 | 7 (0) ⇒ 8 (0) | 0 ⇒ 0 | 42 ⇒ 42 | 8 ⇒ 8 |

Uppgångarna som är kvar inom 3 nm är mest sådana där besättningen inget vet (det var tyst i en halvtimme), och några är radions sambandstillfällen och
navigatörens fix. Minuterna bort i foto är fler för att starpom nu väntar när en bevakare är nära.

## Direktiven

`hytten.py` (H2, 2026-12-23): kaptenen går till hytten, ger ett direktiv och låter tiden gå till sambandet; han svarar i telefonen, säger ja,
och går tillbaka till hytten efter tio lugna minuter i centralen. 4 h per båt, 16 frön; "inget" är starpom utan direktiv, som förut.

```bash
uv run python kalibrering/hytten.py hav=norska-varld skede=krig [direktiv=tyst,snabb] [frön=16] [timmar=4] [kärnor=3] [spara=fil]
```

| Förlorade av 16 | inget | posten | patrullera | följ | håll undan | tyst | normal | snabb |
|---|---|---|---|---|---|---|---|---|
| Norska havet, krig | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 1 |
| Norska havet, kris | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Firth of Clyde, krig (av 8) | 1 | 3 | 0 | 2 | 0 | 2 | 1 | 0 |
| Firth of Clyde, kris (av 8) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

- **Tiden:** aldrig förbi händelsen, och aldrig över 1× den sista minuten, i någon körning.
- **Direktivet följs:** patrullera är inom området 94–99 % av tiden; följ följer 75–90 % av tiden kontakten hålls; tyst går i 4 kn; håll undan
  håller fienden längre bort (närmaste 4,5–4,9 nm mot 3,7–3,9) och är jagad kortast tid.
- **Posten i Norska havet** är oftast en styrka som går fortare än vi: kursen hålls dit, men den går ifrån oss (framme 1 av 32).
- **Snabb** är språng och lyssning: 11 kn, och 4 kn ungefär halva tiden när sonar ber att få lyssna bakåt (medianen 5 kn). Med flit: rådens ordning.

Efter granskningens rättelser (2026-12-24, frön 201–212): Norska havet i krig och kris med inget, posten och tyst, 0 av 72 förlorade, tiden aldrig
förbi eller för fort (förut detsamma). Posten på frön 213–236: jagad 68 och 64 min per båt (förut 69 och 67), framme 4 av 48 (3): styrkorna går
ifrån oss. Clyde i krig, frön 1–24: posten 3 förlorade (frö 3, 5, 6; samma tre före rättelserna), utan direktiv 2 (6, 11); posten framme 10 av 12.

**Håll undan med fart** (2026-12-24): direktivet gav bara en kurs, och en båt som låg nästan stilla blev kvar. Nu också fart, 8 kn (5 på
smygmotorn) eller försiktighetens. Frön 1201–1216, 4 h, före ⇒ efter:

| | fart, median (medel) | närmaste fiende, median (medel) | jagad, min per båt | till centralen | förlorade av 16 |
|---|---|---|---|---|---|
| Clyde, kris | 4,0 (2,9) ⇒ 4,0 (2,8) | 3,6 (3,3) nm ⇒ 3,6 (3,5) nm | 21 ⇒ 16 | 26 ⇒ 34 | 0 ⇒ 0 |
| Clyde, krig | 4,0 (3,1) ⇒ 4,0 (3,3) | 3,1 (3,3) nm ⇒ 3,4 (3,6) nm | 13 ⇒ 22 | 31 ⇒ 29 | 0 ⇒ 1 |
| Norska havet, kris | 5,0 (4,9) ⇒ 5,0 (5,0) | 4,5 (4,5) nm ⇒ 4,5 (4,4) nm | 84 ⇒ 83 | 115 ⇒ 116 | 0 ⇒ 0 |
| Norska havet, krig | 5,0 (4,8) ⇒ 5,0 (4,9) | 4,4 (4,4) nm ⇒ 4,5 (4,5) nm | 71 ⇒ 67 | 140 ⇒ 128 | 0 ⇒ 0 |

Skillnaderna i avstånd ryms i spridningen mellan fröna. Jakten i Clyde i krig blev 10 min längre (± 4) på de fröna och 5 min kortare (± 7) på
tolv till (1217–1228); tillsammans 13 ⇒ 16 min (skillnaden 3 ± 4) och närmaste fiende 3,3 ⇒ 3,5 nm (0,2 ± 0,2), alltså ingen säker skillnad. Den förlorade båten (Clyde i krig, frö 1215) jagades efter en rapport på
periskopdjup, och ja-boten hade då befälet i centralen. Medianfarten räknar hela tiden i hytten, och därför syns rättelsen dåligt i den: i Clyde går det mesta av tiden
utan någon nära, och av resten ligger båten oftast i väntläget (1 kn) eller på botten, där den ska ligga kvar. Den tid direktivet får styra (Clyde i
kris, frön 1203–1208) är farten 4,8–5,0 kn, före rättelsen 1,5–4,9 (medel 4,1). **Prövat och bortvalt:** att lätta från botten när ingen jagar oss (samma frön): båten tog i
botten i alla sex och fick backa loss (i det spel som lästes gick den sedan 2 kn akterut i en kvart), och jakten blev inte kortare (Clyde 28 min i kris och 23 i krig).

**Tiden till målet** (`mål=8`: en fast plats så många sjömil bort, `posten=1` med direktivet; `mål=stabens`: orderns egna mål):

```bash
uv run python kalibrering/hytten.py hav=clyde-varld skede=fred mål=8 frön=970-993 [posten=1]
uv run python kalibrering/hytten.py hav=karibien skede=kris,krig mål=stabens frön=970-993 timmar=3
```

| Fast plats, frön 970–993 | framme, utan fara | avbrutna av fara |
|---|---|---|
| Clyde, fred, 8 sjömil | 23 av 23 | 1 |
| Clyde, fred, 4 sjömil, posten | 24 av 24 | 0 |
| Clyde och Barents, krig, 8 sjömil | 42 av 42 | 6 |
| Barents, fred, 8 sjömil | 21 av 21 | 3 |
| Karibien, fred, 3 sjömil (med och utan posten) | 42 av 42 | 6 |
| Norska havet, fred och kris, 3 sjömil | 14 av 14 | 34 |

Före rättelserna: 1 av 23. En fara tar kaptenen till centralen, och på åtta sjömil i Karibien och Norska havet kom den nästan alltid före målet
(24 av 24, frön 970–981). Stabens egna mål i Karibien, kris och krig: mål som går 174 val, 121 nej genast (de går ifrån oss), 34 fara, framme 16 av 18
utan fara; fasta platser 168 val, 148 fara, framme 12 av 12. Val om igen när vi redan är framme räknas inte.

**Möteskursen** (posten, fraktfartyget i Karibiens kris, frön 950–973, 9 spel med uppgiften): kursorder före bilden 67 ⇒ 23, bilden tagen i 9 av 9 som förut.

## De spelade passen

`passet.py` (V4, 2026-12-23) låter botar gå igenom ett pass, eller hela vägen Barents–Clyde genom båda (`pass=hela`). Körs lokalt eller i Actions
(`matning_ci.py passet …`). `frön=9` betyder 1–9; ett enda frö är `9-9`. Minnet: `pass_minne.py`; lasten med passen: `omraden_last.py … passen=N`.

```bash
PYTHONHASHSEED=0 uv run python kalibrering/passet.py pass=bjorno skede=krig botar=ja,verktyg frön=1-16
PYTHONHASHSEED=0 uv run python kalibrering/passet.py pass=hela skede=krig håll=ut frön=65-96
```

**Björnöpassagen** (frön 1–16, båda hållen, fred, kris och krig, 480 pass): ingen förlorad och ingen på grund. Hörd av linjen: smyg 6–12 %, ja 6–12 %,
verktyg 0–19 %, fort 100 %, passiv 44–62 %. Mediantid i tid 10: 25–30 min, men fort 8–9 (målet var 10–30) och enstaka upp till 50. Första händelsen
inom 1,1 verkliga minuter. Luckan kom i 13 av 480 pass.

**Färö-Islandspassagen** (samma 480 pass): ingen förlorad och ingen på grund, en passiv båt kvar efter nio timmar. Hörd: smyg 6–19 %, ja 0–12 %,
verktyg 0–19 %, fort 100 %, passiv 38 %. Mediantid 25–31 min, fort 8–9. Luckan i 12 av 480 pass.

**Efter granskningens rättelser** (2026-12-23: ingen fix i passen, ben och kursen tillbaka som en plan, ryggen i ett steg, ingen gir vid linjen).
Ingen förlorad och ingen på grund, varken i de 512 passen före den sista rättelsen (frön 1–16, fred och krig) eller i ja-botens 128 efter den.
Hörd av linjen i krig:

| Bot | Björnö | Färö-Island | Frön |
|---|---|---|---|
| ja, slutlig kod | 12–19 % (25 % innan ingen gir föreslogs vid linjen) | 3–6 % | 1–32 |
| smyg (rör inga råd) | 6–12 % | 6–19 % | 1–16 |
| verktyg, före de två sista rättelserna av råden | 9–12 % | 6–9 % | 1–32 |
| rusa (28 knop på 100 m) | 100 %, igenom på 6 min i tid 10 | 100 %, 6 min | 1–16 |

**Hela vägen i krig på den slutliga koden** (frön 65–96, båda hållen): ja 0 av 64 förlorade, verktyg 1 av 64 (en kvar efter nio timmar). Hörda i något
av passen: ja 12 % ut och 25 % in, verktyg 12 och 22 %. Median 55–57 min i tid 10 för båda passen.

I de flesta av de 8 pass av 32 där ja-boten först hördes vid Björnö låg den på ett ben snett över eller längs linjen. Mediantiden är som förut 27–30 min.

**Full fart** (kaptenens beslut 2026-12-23, `passteatern._Ahead`; bara i krig). Båda passen och hållen, lika många pass i varje ruta. `rusa` håller 28 knop på
100 m, `ångra` saktar när jakten märks och följer sedan råden. "Kvar": skadad och inte ute efter nio timmar.

| Bot | Frön | Pass | Förlorad | Kvar | Mål för förluster |
|---|---|---|---|---|---|
| rusa | 600–695 | 384 | **65 (17 %)**: Björnö 15 och 21, GIUK 16 och 13 av 96 | 50 | 15–30 % |
| ångra | 600–631 | 128 | 1 (1 %) | 2 | högst 10 % |
| ja | 400–431 | 128 | 0 (utläggning 7: 0) | 0 | högst 1 av 16 |
| smyg | 400–431 | 128 | 0 (utläggning 7: samma pass, sekund för sekund) | 4 | som förut |
| alla fyra, fred och kris | 400–407 | 256 | 0 | 0 | 0 |

Ja-boten anfölls i 16 pass av 128 (utläggning 7: 15), med 18 fällningar mot 15. I fred och kris fälls lika många signalladdningar mot `rusa` och `ångra`
som i utläggning 7 (48 på 128 pass). Raden för fred och kris är mätt med 2,7 gånger så många laddningar: där gäller regeln inte.

**Vägen dit** (28 knop i krig; "oanvända": frön som inte valt nivån):

| Version | Frön | Förlorad |
|---|---|---|
| före granskningens rättelser | 400–495, oanvända | 59 av 384 (15 %) |
| rättelserna, matta × 2,0 | 330–369 | 16 av 160 (10 %) |
| rättelserna, matta × 2,7 (utläggning 8) | 330–369, valde nivån | 30 av 160 (19 %) |
| samma | 400–495, oanvända | 36 av 384 (9 %) |
| matta × 4,0 | 500–547, valde nivån | 40 av 192 (21 %) |
| **matta × 4,0** | 600–695, oanvända | **65 av 384 (17 %)** |

Lärdom: 160 pass räcker inte för att välja mellan 10 och 20 %, och fröna som valde nivån säger för mycket. Fartygets egna ekon efter 60 s i stället för 90
gav 31 av 192, båda tillsammans 44. Fler fria fällningar (`FAST_FREE` 9) och mindre fel i linjens kurs gav inget. På Macen, utläggning 8, frön 1–40:
12 av 80 vid Björnö och 5 av 80 i GIUK (11 %).

**Skadad båt i krig** (skrovet 60 %, framdrivningen skadad; båda passen, båda hållen, 64 pass per bot; inget mål): förlorade ja 0, smyg 1, verktyg 3,
passiv 7, fort 7. Många är "kvar" vid mätningens tak på nio timmar, eftersom de går runt 3 knop. Med 16 timmar kom 11 av 12 prövade ut (en
sänktes) på ungefär en timme i tid 10: de sitter inte fast.

**Hela vägen i krig, två pass** (mål från Barents till Clyde: verktyg högst 1 av 16, ja högst 2 av 16):

| Regel för bevakningsfartygen | Frön | Håll | Ja förlorad | Verktyg förlorad |
|---|---|---|---|---|
| havens: 6 fällningar, vila 1 h | 1–16 | ut, in | 1, 0 | 0, 3 |
| samma | 17–32 | ut, in | 0, 0 | 4, 1 |
| 3 fällningar, vila 1 h | 33–64 (32) | ut | 0 | 3 |
| 3 fällningar, vila 4 h (omkörda frön) | 1–16 | ut, in | 0, 0 | 0, 1 |
| **3 fällningar, vila 4 h** | 65–96 (32) | ut, in | 0, 0 | **1, 1** |

De förlorade överlevde ofta första jakten och sänktes i nästa, av samma fartyg med påfyllt förråd: därför vilan. Verktygsboten säger nej till
maskins råd om turbin när den är jagad och ligger i 3 knop; ja-boten följer det och klarar sig bättre. Tre av verktygsbotens 32 båtar ut (65–96)
levde men var kvar efter nio timmar. Hydrofonens `noise_nm` är 2 i passen: med hamnlinjernas 5 dövade bevakningsfartygen linjen (smyg hörd 0 av 64).

## Packisen: vägarna upp och sparandet (2026-12-25)

Barents, ja-boten, 5 h, fred och krig, frön 700–711 och 720–743 (72 spel, 360 h). Alla tre har postens rättelse:

| | före | fixen före vägen | och radion väntar tio minuter i råken (förkastat) |
|---|---|---|---|
| vägar upp till masterna | 280 | 266 | 255 |
| fixen trängdes undan av vägen till nästa post | 13 | 0 | 0 |
| fixar tagna | 103 | 112 | 114 |
| isen drev in: djup 60 | 151 | 142 | 143 |
| "stoppa här" inom en kvart efter radions "djup 100" | 27 | 27 | 11 |
| missade sambandstider | 38 | 38 | 54 |

Posten: med postens rättelse löstes 79 uppgifter (mot 89) men 51 poster bevakades hela timmen (mot 39), alltså 130 mot 128 tillsammans: staben avslutade förut
posten medan besättningen ännu bevakade den, och gav nästa order tidigare.

**Sparandet** (`sparmatning.py`, Norska havet i krig, 4 h, 8 båtar, samma maskin): kodningen 2,02 ⇒ 0,45 s, med packning och skrivning 2,22 ⇒ 0,57 s,
15,4 ⇒ 4,8 MB JSON, 2,02 ⇒ 1,58 MB på disk, 89 782 ⇒ 9 822 delar.

## Beredskap och stridslarm

`stridslarm.py mät [scenarier|alla] frön= timmar= botar= jobb= --ut fil` spelar och skriver larm och anfall, `läs fil` räknar förvarningen
(`K114_ROT` väljer vilket spelträd som mäts). SL1, ja-boten och den passiva, nio korta scenarier 2 h (frön 200–207) och tre hav 4 h
(200–204), frön som inte användes när reglerna ställdes in:

| | korta före | korta efter | haven före | haven efter |
|---|---|---|---|---|
| stridslarm per timme | 0,63 | 0,78 | 0,18 | 0,19 |
| sjunkbomber utan stridslarm före | 9 av 58 | 0 av 56 | 2 av 15 | 1 av 16 |
| stridslarmets förvarning, median | 327 s | 566 s | 1157 s | 1767 s |
| beredskap före sjunkbomber | – | 11 av 56, median 17 min | – | 5 av 16, median 81 min |
| förlorade båtar | 24 | 24 | 1 | 1 |

Tillsammans 0,42 ⇒ 0,51 stridslarm/h (målet högst 0,7); de korta för sig ligger över. Ökningen är mest konvoj-mot (0 ⇒ 3,0/h, ett larm per spel),
där jakten börjar redan under vakten före kaptenen. Fiendens torped: 20 s som förut. Beredskapen uteblir oftast för att de redan har oss, eller för att
plottet saknar en användbar lösning på fartyget. På 144 spel bytte två utfall plats (konvoj-kort 202 och 204: missad konvoj och tidens slut), av att
rapportkön flyttade ja-botens svar några sekunder.

Fingeravtrycket (30 min, 2 frön): 21 av 48 skiljer. I alla är larmraden, eller skälet i dess data, det första som skiljer.

**Rättelserna inför utläggning 7 (2026-12-24).** Samma blandning på nya frön (korta 300–307, haven 300–304, 260 h), version 64d99c4d ⇒ rättad:

| | korta före | korta efter | haven före | haven efter |
|---|---|---|---|---|
| stridslarm per timme | 0,73 | 0,88 | 0,19 | 0,21 |
| beredskap per timme | 0,28 | 0,42 | 0,07 | 0,07 |
| sjunkbomber utan stridslarm före | 0 av 63 | 0 av 65 | 0 av 9 | 0 av 10 |
| stridslarmets förvarning, median | 543 s | 564 s | 1123 s | 1394 s |
| torpeder med beredskap före | 0 av 27 | 10 av 27, median 229 s | – | – |
| förlorade båtar | 18 | 18 | 1 | 1 |

Tillsammans 0,48 ⇒ 0,57 stridslarm/h. Ökningen är revun när de får kontakt efter ett larm ur plottet (`hunted`, konvoj-kort 1,35 ⇒ 2,33/h och
krig-kort 0,51 ⇒ 0,80). Det första larmet kom som mest 2 s senare (sju spel, talets plats i kön), och varje tecken på jakt som larmade förut larmar nu; ett spel i Karibien
(302) tog en annan väg efter det nya larmet och jakten där blev en annan. Beredskapen för ubåten kommer i
duell-kort före 10 av 16 torpeder: i de andra är sonar inte säker på klassen. Övningsduellen (`duell-ovning`, 900–907): beredskap mot den egna
båten 2 ⇒ 0 av 8. Fingeravtrycket (30 min, 2 frön): 5 av 48 skiljer, av larmraderna. Ingen
beredskap i de 174 spelen kom senare eller uteblev, men i duell-kort frö 0 uteblev en mot en "möjlig undervattenskontakt", 13 s före luckorna: den
klassen ger inget sedan rättelsen.

Minuterna mot sanningen i samma sekund (`sant_min`: tiden till 1,5 nm i farten den närmar sig just då). Med ett enda tal och bara på en god lösning
var det sanna minst dubbelt så långt, eller fartyget på väg bort, i 13 av 23: därför sägs ett spann (1σ). Sanningen ligger inom det i 14 av 23, minst
dubbelt så långt bort som det senaste i 5. 37 larm i de korta och 7 i haven sades som osäkra. Konvojens jagare girar: farten mot oss just nu är inte medelfarten.

**"Trolig ubåt" på en dålig lösning (2026-12-25).** I krig räcker god klass i tre minuter; en diesel med bara god klass väntar. Ja-boten och den passiva, 1,5 h,
före ⇒ efter. Frön 300–315 användes när regeln ställdes in (utan undantaget för diesel), 400–411 är nya:

| | frön | torpeder med beredskap före | beredskap för ubåt, falsk | stridslarm | förlorade |
|---|---|---|---|---|---|
| duell-kort | 300–315 | 18 ⇒ 30 av 32 | 18 ⇒ 30, 0 | 32 ⇒ 32 | 14 ⇒ 14 |
| duell-kort | 400–411 | 17 ⇒ 19 av 24 | 17 ⇒ 19, 0 | 24 ⇒ 24 | 16 ⇒ 16 |
| svansen-kort | 300–315 | 0 ⇒ 3 av 21 | 0 ⇒ 12, 0 | 16 ⇒ 16 | 13 ⇒ 12 |
| svansen-kort | 400–411 | 0 ⇒ 4 av 18 | 0 ⇒ 7, 0 | 15 ⇒ 15 | 9 ⇒ 9 |
| kuba, krig-kort, Norska havet i krig (108 h) | 400–411 | – | 0 ⇒ 0 | 64 ⇒ 64 | 1 ⇒ 1 |
| Norska havet, Karibien och Barents i krig, konvoj-kort (126 h) | 320–331 | – | 1 ⇒ 4, 0 ⇒ 1 | 72 ⇒ 72 | 0 ⇒ 0 |

Falsk: ingen fientlig ubåt inom 6 nm i sanningen. Den enda var en av våra dieselbåtar, därav undantaget. De fem som är kvar i duell-kort 400–411 sköt
inom 9–13 minuter, innan sonar kom till god klass och en lösning.

## Gemensamma uppdrag

`samarbete.py` ställer stabens fråga direkt efter 15 min patrull till två båtar 12–18 nm isär i Karibien. Frön 101–108, som inte användes när
reglerna ställdes in (2026-12-24, åtta frön per ruta: små skillnader säger inget). Löst av åtta:

| | ja och ja | ja och medbåt | ja och en som loggar ut | ensam, vanligt uppdrag |
|---|---|---|---|---|
| vakten (fred, ja-boten) | 8 | 8 | 8 | – |
| avledningen (krig, ja-boten) | 2 | 3 | 2 | 2 |
| avledningen i Norska havet (krig, ja-boten) | 5 | 4 | 7 | 3 (2 utan mål, 1 förlust) |
| konvojen (krig, verktygsboten) | 1 | 0 | 0 | 0 |

- **Vakten** fungerar: med två båtar klarades båda posterna i alla spel, och den som blir ensam klarar sin.
- **Avledningen** mättes om 2026-12-24 efter granskningen: två ja ger nu alltid ett uppdrag, men det kan bli vakten i stället (ett av åtta spel
  i Karibien, fyra av åtta i Norska havet, alla lösta). Där det blev en avledning löstes 2 av 11 (två spelare), 2 av 11 (medbåt) och 4 av 11 (den ena
  loggar ut), mot 5 av 14 ensam: den hjälper inte ja-boten. Huvudbåten blir ofta klar, eller missar, innan avledaren hunnit sända.
- **Konvojen** är svår för botarna, också ensamma. Spanaren rapporterade den i 3 av 8 (två spelare) och 2 av 8 (medbåt), men skottet kom en gång.
- Inga förluster i de gemensamma uppdragen. Kaptener som väntar in varandra kan göra det bättre än botarna, som inte känner till varandra; det är inte mätt.

### Två som valt att segla ihop (BK2, 2026-12-25)

`segla_tillsammans.py`, frön 101–108 och 301–304 (nya), fyra timmar från att de parades ihop, tolv spel per ruta, lokalt, efter granskningens rättningar och ovanpå utläggning 13. Båt 1 har
varit ute i 20 min, båt 2 går in 8–15 sjömil bort med en ny kapten som får rundturen. Ensamma: samma båtar på samma platser utan paret. Ja-boten. Små skillnader säger inget.

| | ordern inom 30 min | gemensamma: lösta, missade | frågan nådd | väntan på kamraten, median | utan order, par ⇒ ensamma | egna lösta/missade, par ⇒ ensamma | förlorade båtar, par ⇒ ensamma |
|---|---|---|---|---|---|---|---|
| Karibien, fred | 12 av 12 | 12, 3 | 11 av 12 | 40 min | 12 ⇒ 45 % | 21/3 ⇒ 11/19 | 0 ⇒ 0 |
| Karibien, krig | 12 | 9, 0 | 9 | 40 | 9 ⇒ 19 | 12/0 ⇒ 10/10 | 0 ⇒ 0 |
| Clyde, fred | 10 | 14, 0 | 11 | 39 | 11 ⇒ 44 | 28/0 ⇒ 23/3 | 0 ⇒ 0 |
| Clyde, krig | 10 | 15, 0 | 11 | 40 | 12 ⇒ 42 | 26/1 ⇒ 30/4 | 3 ⇒ 3 |
| nord3, fred | 12 | 15, 0 | 12 | 25 | 9 ⇒ 45 | 30/0 ⇒ 39/0 | 0 ⇒ 0 |
| nord3, krig | 12 | 15, 0 | 12 | 11 | 7 ⇒ 45 | 32/0 ⇒ 40/0 | 0 ⇒ 0 |
| Norska havet, fred | 12 | 11, 5 | 11 | 22 | 9 ⇒ 50 | 18/5 ⇒ 4/24 | 0 ⇒ 0 |
| Norska havet, krig | 12 | 13, 2 | 11 | 40 | 9 ⇒ 35 | 18/2 ⇒ 3/24 | 0 ⇒ 0 |

- **Ordern** hann fram inom 30 min i 92 av 96 spel, längst 34 min (alla fyra i Clyde).
- **Väntan** på kamraten: median 35 min, längst 40 (`paret.WAIT_S`), 0 av 124 över 45. Före rättningarna mätte granskaren 39 av 90 över en halvtimme, 18 över en timme och 179 min som längst. Priset:
  i 57 av 104 vakter avslutades den andras del efter de 40 minuterna, innan han var klar. Vakten räknas då som löst för båda, men han fick inte göra klart sin timme.
- **Frågan** om att fortsätta nåddes i 88 av 96 spel (före: 62 av 97).
- **Lösta per slag:** vakten 104 av 104, **avledningen 0 av 10**. Vakten räknas som löst när en av dem gjort sin del, så siffran säger att den går att klara, inte att båda gjorde det. Avledningens huvuddel
  är spaningen, som ja-boten sällan klarar ensam heller (Norska havet, egna uppdrag: 7 av 55).
- **Konvojen går inte att lösa för botarna:** verktygsboten, två vana (`ny=0`), krig, Karibien och Norska havet: 0 av 12 när bara konvojen gavs (`slag=konvojen`, frön 201–206, 3 h) och 0 av 2 i vanligt val
  (frön 201–204, 5 h), också sedan den bara läggs ut när anfallaren hinner fram i 6 knop. Den ges därför aldrig när någon av de två var ny. Boten är en dålig skytt (den klarar inte heller
  de ensamma anfallen, UT6): att två kaptener klarar den är inte visat, och inte heller motsatsen.
- **Förlusterna:** 3 på 800 båttimmar mot 3 på 799, alla i Clyde i krig (1 ⇒ 3 på frön 101–108, 2 ⇒ 0 på 301–304). Det går inte att skilja från slump.
- **En passiv kamrat** (`passiv=1` värden, `passiv=2` gästen, gör ingenting alls; frön 301–302, 5 h, 32 spel): den andra väntade aldrig längre än 40 min, och var utan order
  10 % av tiden. Paret bröts av tystnaden i 13 spel; i 17 pågick det ännu efter fem timmar, med en order åt den aktive, och i 2 sänktes en båt. Före rättningarna löpte uppdraget ut först efter drygt fyra timmar.
  Är värden passiv med en Polarisbåt på väg förbi i Clyde kommer den gemensamma ordern först efter 90 min; gästen har ett eget uppdrag så länge.
- **Trädet:** tabellen är mätt på 76eb6d14 av utläggning 13 med rättningarna. Med resten av utläggning 13 inne kördes paren om på 301–304: ordern inom 30 min i 30 av 32, vakten löst 36,
  avledningen missad 3, 0 väntan av 42 över 45 min, 2 förluster, samma som i tabellen. Utan par är spelet detsamma rapport för rapport (frön 401–402, Karibien och Norska havet, 2 h).
- **Kris med en tredje båt** (mätt före rättningarna, två timmar, fyra frön per hav): ordern inom 30 min i 15 av 16 (längst 31), 4 vakter lösta, 0 missade, inga förluster.
- **Från inbjudan** (BK3, 2026-12-26, 1d1ce078): kamraten placerad av spelets egen kod, frön 501–508, tre timmar, 128 spel, lokalt. "Ensamma" ligger på samma platser, bredvid varandra, utan paret.

  | | avstånd vid inträdet, sjömil (minst / median / längst) | ordern hos båda, min (median / längst) | gemensamma lösta av avslutade | egna lösta/missade, par mot ensamma |
  |---|---|---|---|---|
  | Karibien, fred | 8,4 / 9,6 / 14,6 | 15 / 23 | 7 av 9 | 11/2 mot 8/7 |
  | Karibien, krig | 9,0 / 12,8 / 13,6 | 15 / 25 | 5 av 5 | 9/0 mot 6/0 |
  | Clyde, fred | 8,1 / 9,4 / 14,5 | 24 / 33 | 9 av 9 | 19/0 mot 11/2 |
  | Clyde, krig | 8,1 / 9,4 / 14,5 | 23 / 31 | 9 av 9 | 19/0 mot 16/2 |
  | nord3, fred och krig (lika) | 8,1 / 10,0 / 14,2 | 15 / 17 | 9 av 9 | 14/0 mot 17/0 |
  | Norska havet, fred | 10,0 / 11,1 / 17,7 | 15 / 15 | 7 av 10 | 8/3 mot 2/14 |
  | Norska havet, krig | 8,1 / 10,7 / 17,7 | 15 / 15 | 6 av 7 | 8/1 mot 4/10 |

  - Inom 8–15 sjömil 61 av 64 inträden (de tre andra i Norska havet). Alla 64 par fick ordern, 60 inom 30 min (de fyra andra i Clyde). Minst ett löst uppdrag på tre timmar: 57 av 64.
    Alla lösta är vakten (61 av 61); avledningen 0 av 6. Förluster 1 på 405 båttimmar mot 1 på 405, båda i Clyde i krig: för få för att visa en skillnad.
  - **Tar botarna det första uppdraget** (fred, 501–502, 8 spel): ordern efter 16–109 min (median 37), och i 5 av 8 skrevs den över ombord av svaret på det första uppdraget. Rättat: svaret läses före
    ordern, och den som seglar ihop med en kamrat erbjuds inte det första uppdraget. Samma frön efteråt (4 h): ordern efter 15,5–19,5 min i alla 8, aldrig överskriven, och vakten löst i alla 8. Avledningen 0 av 4.
  - **I webbläsaren** (10×, verklig tid efter ja): ihop efter 0,2–0,35 min, ordern efter 1,5–1,7, uppdraget löst och frågan ställd efter 7,6 (Karibien, krig) och 10,5 min (fred). Från Nord-3 till
    Norska havet: ordern att gå efter 15 min, framme och ihop efter 57. Rättat efteråt: ordern att gå kommer genast på långvåg; resan i sig är lika lång, och hela vägen är inte mätt om.
  - **Sparfiler** från f03f9bb6 och 02b2f3b1 (sex hav och en lobby med 30 kaptener var) lästes och spelades en timme utan fel. Utan inbjudan är spelet detsamma rapport för rapport (16 av 16 spel, 02b2f3b1 mot 1d1ce078).
  - **Koden:** 60 samtidiga fel koder gav 10 "gäller inte" och 50 "för många" (19⁶ ≈ 47 miljoner koder).
  - **Inte provat:** ett löst uppdrag i webbläsare i Clyde, nord3 och Norska havet, den gemensamma ordern efter en överfart, riktiga telefoner, och flera nät samtidigt.
- **Efter omgranskningen** (2026-12-26), på egna frön:
  - *Nästa post* (`nya_poster` i raderna; nord3 och Clyde, fred och krig, 520–522, 5 h): för den vars förra del avbröts låg den inom 3,5 sjömil från båten i 3 av 12 fall (närmast 1,2)
    ⇒ 0 av 10 (närmast 4,3), och 0 av 12 på fler frön (523–524, och Clyde i fred 501–503, 4 h). För den som höll sin post 0 av 30 ⇒ 0 av 26.
  - *Utan par* är spelet detsamma före och efter, rapport för rapport (tre båtar, Karibien, Clyde och Norska havet, fred och krig, frö 611, 3 h).
  - *Avledningen går att lösa:* verktygsboten, två vana, bara avledningen (`slag=avledningen bot=verktyg ny=0`, 701–703, 5 h): 8 av 16 (Karibien 5 av 6, Norska havet 3 av 10). I nord3 och Clyde gick
    den aldrig att lägga ut. Ja-boten, som sällan går upp och tittar, löste 0 av 10 i tabellen: därför ligger avledningen kvar i valet.
  - *Konvojen:* 0 av 13 till (verktygsboten, två vana, 201–204, 4 h). Missar anfallaren utan att rapportera väntar båda 20 min på nästa ord (`REPORT_WAIT_S`): det är priset för att staben inte
    säger det den inte vet.

`tillsammans.py`, två och tre ja-botar i samma hav, 4 h, frön 101–106, före (2b14a90) ⇒ efter:

| | förluster | råd per timme | jagade |
|---|---|---|---|
| 2 båtar, fred (48 båttimmar) | 0 ⇒ 0 | 11,2 ⇒ 11,7 | 27,6 ⇒ 24,9 % |
| 3 båtar, fred (72) | 0 ⇒ 0 | 12,1 ⇒ 12,1 | 18,3 ⇒ 23,0 % |
| 2 båtar, krig (48) | 0 ⇒ 0 | 11,4 ⇒ 11,4 | 36,4 ⇒ 36,4 % |
| 3 båtar, krig (72) | 0 ⇒ 0 | 11,2 ⇒ 11,2 | 33,0 ⇒ 33,0 % |

I krig avslutades ingen fråga på 120 båttimmar, och siffrorna är desamma som före: staben frågar bara när båda är utan uppgift vid sambandstiden, inom 28 nm.
I fred avslutades tre på 120 båttimmar (en löst, två utan svar i tid). Utan medbåtar är de gemensamma uppdragen alltså ovanliga. Plottet sade en gång att en
ubåt kunde vara en av våra, och ingen båt såg en annan i ytläge, så lampan är bara provad i testerna.

## Vad rapporterna leder till

`matning_ci.py takt timmar=8 botar=ja frön=1-8 skede=fred,kris,krig medbatar=0,3` (2026-12-24, i Actions), utgångsläget b36b3c62 ⇒ med följderna. Per rad 24 spel;
skedena delar frön, så spelen liknar varandra de första timmarna. "Av intresse": rapporten bar en konvoj, ett transportfartyg, en jagare, en patrullbåt eller en ubåt.

| hav, medbåtar | uppgifter | dötid, median min | tid i luckor > 30 min | jagad | rapporter | av intresse | följd (alla sagda inom 1 h) |
|---|---|---|---|---|---|---|---|
| Karibien, 0 | 58 ⇒ 59 | 2,9 ⇒ 2,8 | 19 ⇒ 18 % | 40 ⇒ 41 % | 13 | 10 | 6 (5 frågor, 1 egen) |
| Karibien, 3 | 59 ⇒ 59 | 3,5 ⇒ 3,5 | 20 ⇒ 20 % | 25 ⇒ 25 % | 8 | 6 | 4 (skickade) |
| Clyde, 0 | 76 ⇒ 76 | 5,1 ⇒ 5,1 | 42 ⇒ 42 % | 14 ⇒ 14 % | 1 | 0 | 0 |
| Clyde, 3 | 80 ⇒ 80 | 4,0 ⇒ 4,0 | 31 ⇒ 31 % | 21 ⇒ 21 % | 13 | 8 | 0 |
| Barents, 0 | 88 ⇒ 89 | 5,5 ⇒ 5,5 | 45 ⇒ 43 % | 0 | 2 | 2 | 0 |
| Barents, 3 | 85 ⇒ 85 | 5,0 ⇒ 5,0 | 41 ⇒ 41 % | 0 | 0 | 0 | 0 |
| Norska havet, 0 | 65 ⇒ 65 | 3,0 ⇒ 3,0 | 19 ⇒ 18 % | 34 ⇒ 34 % | 25 | 25 | 7 (frågor) |
| Norska havet, 3 | 68 ⇒ 68 | 3,3 ⇒ 3,3 | 19 ⇒ 19 % | 23 ⇒ 24 % | 19 | 16 | 4 (3 frågor, 1 skickad) |

- 21 av 67 rapporter av intresse (31 %; 26 % av alla 81) fick en följd. Ja-boten sänder bara en full rapport på ungefär 19 h, så talen är små.
- **Utan följd:** många av dem sade bara att båten jagats, eller bar en kontakt med för gammal lösning (> 30 min, i Clyde Polarisbåten efter 100–134 min). I
  Barents var kaptenen ensam. Testerna visar att en färsk, god rapport ger en följd i alla fyra haven.
- **Hur de slutade:** frågorna 14 utan svar och 1 öppen (ja-boten jagades, eller fick ingen ny lösning). De skickade: 3 fann inget, 2 svarade inte. Clyde och Barents mättes
  före den sista ändringen (den tappade kontakten, nedan), som bara rör en båt med en order ur en rapport; där skickades ingen.

`rapportens_vag.py`, Karibien och Norska havet, fred och krig: innan radion föreslog att rapportera ett nyss tappat mål fann medbåten det i 0 av 11, sedan i 1 av 14.
Hon går i 8 knop mot jagare i 15, och i flera spel var hon inom 0,3–3 nm men jagades bort utan att hinna rapportera. Med högst en timmes väg till målet
(`MEET_MAX_S`) 2 av 12 i fred, i stort sett samma spel: gränsen står kvar på två timmar.
Efter granskningens rättelser (samma skript, frön 1–4): 1 av 16, som förut. Ett av spelen slutade innan följden var avgjord. Tabellen ovan är mätt
före rättelserna och har inte körts om: tankfartygen räknades inte då, och två kaptener i samma hav mäts inte där.

Medbåtar bara mot det de hinner (`svaret._staff_can`, 2026-12-24; samma skript, frön 1–4, 16 spel före och 16 efter; skriptet rapporterar nu vidare tills en
medbåt skickas; ett av spelen slutade innan följden var avgjord, både före och efter):

| | medbåten skickad mot | fann målet | inom 5 nm av det | sände ingen rapport | övriga följder |
|---|---|---|---|---|---|
| före | 14 jagare, 2 transportfartyg | 1 av 16 | 8 | 6 | – |
| efter | 13 transportfartyg (10–16 kn), 3 tankfartyg (10–12 kn), ingen jagare | 1 av 16 | 6 | 9 | 16 besked att ingen båt kan gå dit (15 om jagare), 1 mål till kaptenen själv |

Regeln gör det den ska (ingen går efter en jagare i fart, och kaptenen får veta det, 0–2 gånger per spel), men **medbåten finner inte målet oftare**:
transport- och tankfartygen i de här haven går 10–16 knop, också fortare än hennes 8, och skriptet rapporterar bara enstaka fartyg, aldrig en konvoj. I sju spel kom hon aldrig närmare än
7,9 nm. En gräns på farten också för dem skulle nästan aldrig skicka någon; det som kan hjälpa är ett krav på att hon ligger före målet (`_meet` räknar med att hon
hör på 9 nm), eller att hon får gå fortare dit. Inte prövat.

**Möteskursen** (`sim/moteskurs.py`, 2026-12-25). Tre versioner av medbåten, alla med kravet att hon hinner till inom 2 nm från målet (`STAFF_NEAR_NM`):

| | frön 1–4, båda haven, fred och krig: fann målet | Norska havet i fred, frön 5–12 (7 spel med en medbåt) |
|---|---|---|
| hon räknar mötet själv (före) | 3 av 16 | 0 av 7 |
| navigatören räknar, 8 knop hela vägen | 0 av 16 | – |
| navigatören räknar, 4 knop inom 6 nm (vald) | 0 av 16 | 3 av 7 |
| navigatören räknar, 4 knop inom 10 nm | 0 av 16 | 1 av 7 |

Tillsammans 3 av 23 före och 3 av 23 efter: **ingen skillnad som går att se**, och valet mellan 6 och 10 nm vilar på tre spel. Hon kom inom 5 nm i ungefär
hälften av de 16 spelen både före och efter. Två spel följda minut för minut (Karibien i fred frö 4, Norska havet i fred frö 2): kursen var rätt räknad ur
stabens bild, men fartyget gick inte som stabens kurs sade (128–248° mot 250°), och på dess väg hörde eskorten henne och drev bort henne från det.

`krig` med ja-boten, 40 frön, före ⇒ utan kanten ⇒ med områdets kant, patrullens slut och utan sökben från mötet (vald): klar 37 ⇒ 38 ⇒ 39, förlorad
0 ⇒ 1 ⇒ 0, foton 17 ⇒ 16 ⇒ 20, rapporter om styrkan 4 ⇒ 0 ⇒ 6 (inställda 14 ⇒ 15 ⇒ 8), konvojer sänkta 0 i alla. Nollan kan ha varit slump, men sökbenet
föreslogs före mötet i 15 av 16 spel (frön 16–31), och ja-boten följde det. Medbåtens 24 spel fick samma utfall med kanten som utan. `krig-kort` (16 frön) har samma utfall och tider. Konvoj, clyde-in, svansen och de andra scenarierna
har ingen plats som går: fingeravtrycket (60 min, två frön) är oförändrat i alla utom `krig`. Baslinjen är inte ändrad.

## Kriget som ingen spelare styr

`utbrottet.py varldar` (UT7, 2026-12-25), 1 000 världar genom lobbyns läge, utan spel: krig i 60,2 % (önskat 60). Ändra andelarna i `sim/utbrottet.py`
(`WAR_ODDS`), ingen annanstans; kör sedan mätningen igen. Över 19 000 världar är de 15,1, 9,7, 10,0 och 25,6 %.

| dagen | krig | önskat | varnad | varningen stämde |
| --- | --- | --- | --- | --- |
| den 24 | 16,3 % | 15 % | 31,0 % | 53 % |
| den 25 | 8,7 % | 10 % | 18,6 % | 47 % |
| den 26 | 9,4 % | 10 % | 20,4 % | 46 % |
| den 27 | 25,8 % | 25 % | 51,8 % | 50 % |

**Genomspelningar** (`spel fore=2.5 efter=3`, tre ja-kaptener i varje hav, frö 2–5): när telegrammet om kriget nådde båten.

| hav | händelsen | minuter efter utbrottet |
| --- | --- | --- |
| Karibien | anfallet mot luftvärnet | 6, 137, inte på 3 h |
| Clyde | lastfartyget | 0, 99, inte på 3 h |
| Nord-3 | tankfartyget | 0, 0, 120 |
| Norska havet | tankfartyget | 0, inte på 3 h, inte på 3 h |

Fyra av tolv hörde det genast (antennen eller flytkabeln uppe), fyra inom drygt två timmar, och fyra inte på tre timmar. I Norska havet (följt i loggen, frö 5) lät besättningen
sambandstiden gå på 200 m (`radio.wait`, `radio.missed`). Ordningen var alltid varningen, telegrammet, starpoms ord, Moskvas tystnad och sedan orsaken. Moskva säger orsaken nästa
gång antennen är uppe, 84–155 min efter utbrottet. En falsk varning (Karibien, frö 1): Moskva och staben sade den, och inget mer hände.

**Radions råd att gå upp och lyssna** (UT10, 2026-12-25, `sim/stations/radio/listen.py`), före ⇒ efter på samma frön, samma upplägg som ovan, slutkoden. Ovanstående tolv båtar:
okunniga efter 3 h 0 ⇒ 0 (de fyra ovan hördes redan av ändringarna sedan UT7), sena över 90 min 4 ⇒ 2, förlorade 0 ⇒ 0. Frön 11–14 i alla fyra haven (48 båtar): okunniga 3 ⇒ 2,
sena 6 ⇒ 6, median 8 ⇒ 10 min, förlorade 1 ⇒ 1, jagade 2 279 ⇒ 2 253 min. Frön 21–23 i Karibien, Norska havet och Barents (27 båtar): okunniga 4 ⇒ 4, sena 6 ⇒ 5, förlorade 0 ⇒ 0,
jagade 1 378 ⇒ 1 393 min. 19 råd på 87 båtar. De okunniga är oftast jagade eller har ett örlogsfartyg nära: gränserna (`CALM_S`, `_listen_calm`) ska inte lättas för deras skull.
I isen (Barents) bröts 10 av 12 råd av `nav.suggest.ice_closing` inom två minuter innan `_open_above` krävde öppet vatten en halvtimme eller att vi ligger stilla; sedan 0 av 3.

## Vart staben skickar båtarna

UT9 (2026-12-25): `uv run python kalibrering/intradet_fordelning.py`, reglerna i `server/intradet.py` med tjugo inträden per spelare och 200 frön, i fred.
Alla spelar i snitt en timme, är borta i två, och förlorar var tredje båt. Före: "Gå in i världen" som i utläggning 12 (den som valde själv räknas inte).

| Spelare | Regler | Karibien | Clyde | Barents | Norska havet | såg alla fyra | längsta följd i samma hav (median, värst) |
|---|---|---|---|---|---|---|---|
| 1 | före | 50 % | 0 % | 0 % | 50 % | 0 % | 1, 1 |
| 1 | efter | 30 % | 20 % | 10 % | 40 % | 100 % | 1, 1 |
| 2 | före | 52 % | 0 % | 0 % | 48 % | 0 % | 3, 5 |
| 2 | efter | 31 % | 20 % | 11 % | 38 % | 98 % | 2, 5 |
| 5 | före | 53 % | 1 % | 0 % | 46 % | 0 % | 6, 14 |
| 5 | efter | 37 % | 17 % | 9 % | 37 % | 82 % | 5, 10 |
| 12 | före | 42 % | 15 % | 0 % | 43 % | 4 % | 5, 10 |
| 12 | efter | 35 % | 19 % | 7 % | 38 % | 73 % | 4, 8 |

I krig såg 100, 97, 78 och 67 % alla fyra. Samma hav igen när ett annat var lika bra: aldrig. Ingen började i Barents hav. Följderna som är kvar kommer av att
sällskap går före turen (regel 3): är andra kaptener i ett enda hav skickas nästa också dit. `tests/test_staben_valjer.py` vaktar det.

## Lägesbilden och bevisen

`krislaget.py` (RA3 och RA4, 2026-12-24): blir kriget vanligare eller tidigare, och förloras fler båtar? Samma spel utan delarna ("utan", som före) och med.

**Kriget** (`varlden frön=201-400`, granskningens nya frön och regler): lobbyns eget läge (`WorldState`) i hela epoken med tolv kaptener. Skotten är
påhittade och desamma i alla rader med samma takt (15 % av dem träffar); bevisen är blandade (70 % lugnande) där inget annat sägs. Raden med 0 bevis är före.
Sista kolumnen jämför frö mot frö: världar där kriget kom tidigare än utan bevis.

| skott per kapten och dygn | bevis per kapten och dygn | krig | dygn till krig (median) | dygn till kris (median) | tidigare krig än utan bevis |
|---|---|---|---|---|---|
| 0.05 | 0 | 128 av 200 | 3.6 | 1.0 | 0 |
| 0.05 | 0.5 | 91 av 200 | 3.6 | 1.0 | 0 |
| 0.05 | 2, bara lugnande | 59 av 200 | 3.6 | 1.0 | 0 |
| 0.05 | 2, bara skärpande | 128 av 200 | 3.6 | 1.0 | 0 |
| 0.1 | 0 | 195 av 200 | 2.2 | 1.0 | 0 |
| 0.1 | 0.5 | 180 av 200 | 2.7 | 1.0 | 0 |
| 0.1 | 2, bara lugnande | 164 av 200 | 2.8 | 1.0 | 0 |
| 0.1 | 2, bara skärpande | 195 av 200 | 2.2 | 1.0 | 0 |
| 0.2 | 0 | 200 av 200 | 1.7 | 0.8 | 0 |
| 0.2 | 0.5 | 200 av 200 | 1.8 | 0.8 | 0 |
| 0.2 | 2, bara lugnande | 200 av 200 | 1.8 | 0.8 | 0 |
| 0.2 | 2, bara skärpande | 200 av 200 | 1.7 | 0.8 | 0 |
| 0.5 | 0 | 200 av 200 | 1.3 | 0.3 | 0 |
| 0.5 | 0.5 | 200 av 200 | 1.3 | 0.3 | 0 |
| 0.5 | 2, bara lugnande | 200 av 200 | 1.3 | 0.3 | 0 |
| 0.5 | 2, bara skärpande | 200 av 200 | 1.3 | 0.3 | 0 |

Kriget kommer aldrig oftare eller tidigare av bevis, och skärpande bevis ändrar ingenting. Lugnande skjuter upp det, mest när få skjuter. Två fel rättades på vägen:
- Första versionen strök en händelse för vartannat bevis utan tak och tog bort över hälften av krigen. Därför högst en strykning per dygn (`bevis.STRIKE_GAP_S`).
- Medianen dolde att lugnande bevis kunde ge ett **tidigare** krig (granskningen, frö mot frö: 34 av 1 600 par med blandade bevis, 41 av 1 600 med bara lugnande). Ströks
  ett skott i freden kom krisen av kalendern i stället för av skotten, och då gällde inte dygnets spärr efter ett tippat steg (`Epoch.tipped_t`). Därför stryker
  bevisen bara i krisen: 0 av 1 600 i båda. Lobbyn stryker inte heller skott som fortfarande pågår.

**Haven** (`matning_ci.py krislaget timmar=8 frön=1-8`, i Actions): sex ja-kaptener i samma hav, 384 båttimmar per rad. Ja-boten skjuter aldrig i fred och kris, så
kriget kommer inte där i någon rad.

| hav | rapporter utan ⇒ med | lägesbilder fred, kris, krig | bevis fred, kris | förluster i krig utan ⇒ med |
|---|---|---|---|---|
| Barents (nord3) | 190 ⇒ 190 | 0, 0, 0 | 0, 0 | 0 ⇒ 0 |
| Norska havet | 214 ⇒ 211 | 4, 2, 2 | 0, 0 | 0 ⇒ 1 |
| Clyde | 199 ⇒ 198 | 0, 0, 0 | 1, 2 (skärpande) | 13 ⇒ 13 |
| Karibien | 201 ⇒ 191 | 0, 1, 2 | 29, 35 (lugnande) | 1 ⇒ 1 |

Inga förluster i fred och kris i någon rad. En förlust till av 192 båtar i krig är inom slumpen. Mätningen gjordes före taket på strykningen, som inte rör ett
hav utan skott.

**Lägesbilden är sällsynt med ja-boten:** 11 på 768 timmar hav, och ingen i Barents och Clyde. Båtarna läggs isär med flit och ja-boten rapporterar en
gång på omkring sex timmar. Först krävdes 8 nm och 2 timmar och bara rapportens främsta kontakt räknades: 0 på 768 timmar hav med tre kaptener (12 h, frön 1–8). Nu
15 nm (i de små haven `apart_nm`), 4 timmar och alla kontakter i rapporten.

**En ensam kapten med tre medbåtar** (granskningen, `krislaget timmar=8 kaptener=1 medbatar=3 frön=9-12` och `13-16`, 768 timmar hav per rad): 10 lägesbilder, varav
kaptenen hann höra 4: Norska havet 6 (4 hörda), Karibien 4 (ingen hörd), ingen i Barents och Clyde. Inget krig ur fred eller kris och 1 ⇒ 1 förlorad båt.

**Sex kaptener efter granskningen** (`krislaget timmar=8 frön=9-12`, 384 timmar hav per rad): 4 lägesbilder (Norska havet 1, Karibien 3), hörda 16 gånger ombord.
Inget krig ur fred eller kris och 8 ⇒ 8 förlorade båtar, alla i Clyde i krig. Bevis: 31 lugnande i Karibien, 4 skärpande i Clyde, inga i Norska havet och Barents.

**Mest är det rapporterna som håller igen, inte gränserna.** `krislaget.py` sparar lägena i alla rapporter (`reported`), och med dem räknas bilderna om med andra
gränser. Spel av 48 med minst en bild:

| gränser | en kapten och tre medbåtar (frön 13–16) | sex kaptener (frön 9–12) |
|---|---|---|
| 15 nm, 4 h (gäller) | 5 | 4 |
| 20 nm, 6 h, också i de små haven | 5 | 7 |
| 25 nm, 6 h, också i de små haven | 6 | 9 |
| 30 nm, 8 h, också i de små haven | 6 | 9 |

Bara 30 av 270 rapporter med en kapten och 43 av 358 med sex hade med något som kan vara fiendens; i Barents 1 av 138 och i Clyde 5 av 156. Ingen av gränserna ger en
bild där. Med 25 nm och 6 h är ett område nästan hela havet och bygger på upp till sex timmar gamla rapporter, så de står kvar. En kapten som rapporterar det han har i plottet ger fler bilder än
ja-boten; hur många är inte mätt.

## Anfallet före undanmanövern

AN1 (2026-12-26, `anfallsrad.py`, i Actions: `matning_ci.py anfall frön=… mot=<commit>`): staben lägger ut konvojen runt båten i krig i Karibien och Norska havet,
ja-boten följer råden och skjuter själv när plottet har målet. 3 h, samma hav och frön på `0f741c17` och efter, 180 anfall per rad:

| frön | version | sköt | sänkte | förlorade | jagad per anfall |
|---|---|---|---|---|---|
| 201–290 | första | 19 ⇒ 66 | 7 ⇒ 20 | 0 ⇒ 0 | 22 ⇒ 35 min |
| 301–390 | efter granskningen | 27 ⇒ 55 | 7 ⇒ 18 | 0 ⇒ 2 | 25 ⇒ 36 min |

- Inget frö i den första raden och ett i den andra gick åt andra hållet (sköt före, inte efter).
- Rättningarna efter granskningen, mätta för sig (frön 301–390 mot `c48bf8d`): 67 ⇒ 55 skott och 22 ⇒ 18 sänkta. Tolv anfall sköt bara före. Spärren mot att vända på rådet undan (`SHAKEN_S`)
  förklarar ett av dem; de andra beror på att en jagare nära eller på väg in stoppar hållet, och att bara stora fartyg är mål. Det är avsikten.
- De två förlorade (Karibien 336 och 346) sänktes av en torped 25 och 80 minuter efter sina skott. Båda hade sänkt sitt mål, vikit undan på rådet och var jagade sedan dess:
  priset är att den som skjuter blir jagad, inte att båten hölls kvar. 2 av 180 mot 0 kan vara slump (p 0,50), men är inget bevis för att risken är oförändrad.
- Granskaren fann att den första versionen höll anfallet med en eskort närmare än 0,8 sjömil i 14 av 84 anfall, med skador i ett (Norska havet 325). Därför räknas pingens styrka:
  165 dB är i median 0,8 sjömil, 162–164 dB 1,0. 
- Hållet bryts ibland inom en minut: jagaren kommer in i 22 knop (Norska havet 602 och 607, Karibien 610). En vidare gräns för att börja hålla (1,5 sjömil enligt plottet) är prövad på
  180 anfall och ändrade inget, för plottet har ingen lösning på jagaren just då. I Karibien 610 sköts tre torpeder i den minuten. Inte infört.

## Fara utan råd

De åtta larmen från natten till 2026-12-26 (`skytt.py haven`), alla återskapade på `0f741c17`. Fyra var falska: jagaren snuddade vid tre sjömil utan att jaga oss (jagad 9), navigatören
lyfte båten över ett grund mitt i undanmanövern (bevakningen i Clyde, spaningen i Karibien), och vakthavande hade nyss sagt varför vi låg kvar (svansen 7). I tre föll bomberna medan båten redan
låg så djupt botten tillåter och gick i den högsta farten utan kavitation (inspelningen i Clyde två gånger, linjen 16). Ett var ett fel: fyrarna 9 lade sig vid ett vrak på navigatörens råd två minuter
efter de senaste laddningarna, bombades där och fick inget råd.

Prövat från tolv sparade lägen där besättningen teg eller båten låg på botten, 30 förlopp var med ny slump, 30–40 minuter:

| | förlopp | sänkta | skrovet, skillnad | nära laddningar |
|---|---|---|---|---|
| en gir på minst 60° ur mönstret | 240 | 20 ⇒ 19 | +0,011 ± 0,019 | 22 ⇒ 19 |
| inte till botten inom 5 min från laddningar en bit bort | 240 | 20 ⇒ 18 | +0,016 ± 0,010 | 22 ⇒ 19 |
| lätta från botten också på grunt vatten | 120 | 5 ⇒ 3 | +0,047 ± 0,017 | 36 ⇒ 28 |

Giren ger ingen vinst och är inte införd: i det läget finns inget bättre råd. De två andra är införda, bara i världens hav. "Inte till botten" spelade bara roll i ett av lägena (fyrarna 9: 5 ⇒ 3 sänkta av 30).

## Rapporten efter jakten

UT10 punkt 3 (2026-12-25), **prövat och inte infört**: rapporten om ett fartyg väntar tio lugna minuter i stället för tre (`SIGN_REPORT_S`). Ja-boten, 4 h, samma frön med 3 ⇒ 10 min.
Kravet var inte fler förlorade och mindre tid som jagad.
- Karibien krig och kris, Norska havet krig och kris, Clyde krig, frön 201–212 (60 spel): förlorade 0 ⇒ 0, jagad tid 276 950 ⇒ 276 773 s, råd om rapporten 39 ⇒ 35, sända rapporter med
  kontakter 17 ⇒ 17. Två spel skilde sig (Karibien i krig, 209 och 212), och hela vinsten, tre minuter, kom i ett av dem.
- Granskarens nya frön 221–228 (Karibien, Norska havet och Clyde i krig, 24 spel): ett spel skilde sig (Karibien 226), och där blev den jagade tiden längre, 8 089 ⇒ 8 157 s. Förlorade 1 ⇒ 1 (Clyde 226, lika).

Jakten själv håller rådet i fem minuter (`HUNTED_WINDOW_S`), och radion har sedan sällan något att rapportera: därför spelar väntan nästan aldrig roll.

*Helikoptern som letar nära* (HE1, 2026-12-26, inte infört): rapporten väntade medan en helikopter doppat inom hörhåll de senaste 8 minuterna, högst 30 minuter, aldrig i en duell eller
den sista timmen före orderns slut. Karibien, krig och kris, frön 401–700, 6 h, parat i Actions: väntan slog till i 91 av 600 spel och ändrade förloppet i 60.

| | utan | med |
|---|---|---|
| sända rapporter | 102 | 101 (bara utan 10, bara med 8) |
| uppdrag rapporterade / missade | 21 / 92 | 22 / 93 |
| dopp hörda på periskopdjup | 38 | 31 |
| jagade, skillnad per spel som ändrades | | −4 ± 8 min |
| förlorade båtar | 0 | 0 |

Rapporten blev 10 min senare i median, 27 i medeltal, och båten varken mindre jagad eller oftare framme. Räknas bara de mycket starka doppen slår väntan till i 2 av 400 spel. Fallet det började med
(karibien krig ja 212: upp, och ned igen 80 s senare) är alltså äkta men sällsynt.

## Larmens rättningar: fraktfartyget och titten i grov sjö (LA1)

Mätt 2026-12-26 i molnet, ja-boten. Varje par börjar i samma sparade läge, strax innan staben ger uppdraget, och spelas högst 3,5 timmar med och utan ändringen.
Frön där uppdraget inte gick att ge är borträknade.

| prov | spel | lösta före | lösta efter | förlorade före/efter | beslut |
|---|---|---|---|---|---|
| Uppe redan räknas fraktfartyget som nära till 7 sjömil i stället för 5 (kris, frön 101–212) | 39 | 23 | 23 | 0/0 | infört |
| Samma, i fred (frön 101–124) | 24 | 18 | 18 | 0/0 | infört |
| Samma villkor upp som ned nära en trolig jagare (`threat_close` också i `_freight_ship_near`; kris, frön 101–212) | 39 | 23 | 20 | 0/0 | inte infört |
| Kort titt i grov sjö också när radion sänder eller ett följt råd tog oss upp, och med ett fartyg i närheten (linjen, fyrarna, duellen och jagad i krig, frakt i fred; jagad undkom 31 av 32 i båda) | 152 | 78 | 76 | 1/1 | inte infört |

- **Fraktfartyget till sju sjömil:** utfallet är detsamma i alla 63 paren. Vinsten är rådet som vände: nattens två larm (130 meter och upp igen på tre minuter) är borta, och de andra fem
  fraktövergångarna fick inget nytt.
- **Samma villkor upp som ned** tar bort ett råd upp mot en trolig jagare, men tre uppdrag gick förlorade (frön 104, 120 och 151) och inget vanns: båten kommer inte upp i tid.
- **Titten:** trimmarens "djup 25" gick från 33 till 23, men lika många rapporter kom i väg (143 och 141). Tornet bröt ytan i ett spel av 152 med titten (73 sekunder, duellen frö 111), aldrig utan.
- **`skytt.py haven uppdrag=frakt`** går inte att ge i kris eller krig: havet börjar 18.16, i mörker, och uppdraget kräver dagsljus. Mätningen ovan började havet tolv timmar senare,
  som `overgangar.DAY_W`.

## Sändningarna och jagarna

`sandningar.py` (RA5, 2026-12-24, i Actions): 24 frön × fyra hav × kris och krig × tre kaptener, 8 h, 1 152 spel. Före ⇒ efter är samma kod och
samma frön med pejlplatsen av och på. `sällan` sänder bara det besättningen föreslår (den vanliga kaptenen), `ofta` en kort rapport var 45:e
minut och följer rådet att flytta sig, `platsen` hela rapporten tre gånger med tio minuter emellan och ligger kvar. Per spel; ± är
medelfelet för skillnaden mellan paren:

| | förlorade av 192 | tydliga platser | grupper sända | ankomster inom 5 nm | jagarminuter inom 5 nm |
|---|---|---|---|---|---|
| sällan | 3 ⇒ 3 | under 0,1 | 1,27 ⇒ 1,27 | 2,42 ⇒ 2,43 | 322 ⇒ 322 (+0 ± 4) |
| ofta | 26 ⇒ 26 | 0,9 | 1,71 ⇒ 1,82 | 2,39 ⇒ 2,40 | 570 ⇒ 582 (+13 ± 7) |
| platsen | 27 ⇒ 25 | 3,5 | 1,61 ⇒ 2,09 (+0,48 ± 0,05) | 2,49 ⇒ 2,48 | 449 ⇒ 492 (+43 ± 12) |

Delat på haven, `platsen`:

| | grupper sända | jagarminuter inom 5 nm | minuter någon söker |
|---|---|---|---|
| de tre öppna haven | 1,82 ⇒ 2,26 | 476 ⇒ 490 (+14 ± 15) | 360 ⇒ 368 (+8 ± 4) |
| under isen (Barents) | 1,00 ⇒ 1,58 | 367 ⇒ 499 (+132 ± 19) | 396 ⇒ 405 (+9 ± 3) |

Förlusterna, av 24 per ruta (de andra rutorna 0 ⇒ 0):

| | sällan | ofta | platsen |
|---|---|---|---|
| Clyde, krig | 3 ⇒ 3 | 24 ⇒ 24 | 23 ⇒ 24 |
| Karibien, krig | 0 ⇒ 0 | 1 ⇒ 1 | 4 ⇒ 1 |
| Norska havet, krig | 0 ⇒ 0 | 1 ⇒ 1 | 0 ⇒ 0 |

- **Mätt om efter granskningen** (samma frön). Under isen kom den andra ubåten förut redan 60 s efter den första, och ubåtsminuterna steg
  367 ⇒ 545; nu väntar den 20 minuter. Den vanliga kaptenen fick 0,2 tydliga platser per spel av besättningens egna långa rapporter; nu
  föreslår radion bara kontakten uppgiften gäller, eller för styrkan i spaningen de kontakter som ryms under en minut. Norska havet, ja-boten,
  24 spel på 6 h (kris och krig, med duellen), före ⇒ efter: sändningar på minst 60 s 9 ⇒ 0, förklaringar från radiomannen 6 ⇒ 0, spaningen
  rapporterad 10 ⇒ 10, duellen 7 ⇒ 8. Med bara en kontakt också i spaningen blev den 9: en ensam jagare hörde till någon annan.
- **Den vanliga kaptenen märker inget**, och förlusterna steg inte för någon: ingen dämpning behövdes.
- **I de öppna haven är följden fler grupper, inte mer tid med jagare intill.** Ökningen där går inte att skilja från slumpen, och de kommer
  inte oftare. Skälet: redan före söker de i 6 av 8 timmar när någon sänder så, och den första gruppen hittar oftast båten.
- **Under isen märks det**, också för `ofta` (347 ⇒ 407 ubåtsminuter, +59 ± 14): där hinner båten sällan fem sjömil bort på 45 minuter.
- **Första försöket** (bara tätare ring och längre sökning, `platsen` var 45:e minut, frön 1–8) gav ingenting: 1,83 ⇒ 1,80 grupper, 277 ⇒ 280
  minuter med någon nära. Därför den andra gruppen och den kortare spärrtiden.
- **Att sända ofta i Clyde i krig är förlust** för ja-boten, 24 av 24, också före RA5. Det kommer av pejlingen i sig, inte av platsen.
- Frön 1–8 och 9–24 är körda var för sig. Regeln valdes på frön 1–8.

## Språngskiktet över dygnet

UT4 (2026-12-25), världens hav i krig, samma frön före ⇒ efter, på en Mac. Havet börjar tidigt på eftermiddagen, så de korta spelen har
skiktet grunt (dag); "natt" är samma spel med klockan för skiktet vriden tolv timmar. Jagad är andelen av tiden; ± är medelfelet för
skillnaden mellan paren, i procentenheter. Råd är `sonar.suggest.layer` per dygn.

| Hav, bot, frön, timmar | förlorade före ⇒ dag, natt | jagad före ⇒ dag, natt | råd före ⇒ dag, natt |
|---|---|---|---|
| Karibien, ja, 24, 4 h | 0 ⇒ 0, 0 | 38,2 ⇒ 36,8 (−1,5 ± 3,4), 37,5 (−0,7 ± 3,6) | 1,5 ⇒ 3,0, 3,5 |
| Norska havet, ja, 24, 4 h | 0 ⇒ 0, 0 | 35,4 ⇒ 37,2 (+1,8 ± 2,3), 35,8 (+0,4 ± 3,3) | 3,5 ⇒ 3,0, 3,5 |
| Clyde, ja, 12, 4 h | 1 ⇒ 1, 1 | 5,1 ⇒ 5,1, 5,8 (+0,9 ± 1,1) | 0,5 ⇒ 1,5, 1,0 |
| Björnöpassagen, ja, 24, 4 h | 0 ⇒ 0, 0 | 3,0 ⇒ 3,0, 3,2 | 0 ⇒ 0, 0 |
| Färö-Islandspassagen, ja, 24, 4 h | 0 ⇒ 0, 0 | 0,6 ⇒ 0,6, 0,6 | 0 ⇒ 0, 0 |
| Karibien, sänder, 8, 4 h | 0 ⇒ 0, 0 | 64,2 ⇒ 66,4 (+2,2 ± 3,4), 66,9 (+2,7 ± 5,4) | 14,3 ⇒ 15,8, 12,0 |
| Norska havet, sänder, 8, 4 h | 0 ⇒ 0, 0 | 58,5 ⇒ 66,1 (+7,6 ± 4,5), 64,9 (+6,3 ± 2,9) | 18,0 ⇒ 14,3, 18,0 |
| Karibien, slump, 8, 4 h | 3 ⇒ 2, 3 | 32,4 ⇒ 30,2 (+1,1 ± 1,9), 43,7 (+9,9 ± 6,0) | 8,6 ⇒ 8,1, 11,5 |

Hela dygn med ja-boten (skiktet går hela vägen):

| Hav, frön | förlorade | jagad | råd per dygn |
|---|---|---|---|
| Norska havet, 28 | 4 ⇒ 1 | 28,2 ⇒ 30,5 (+2,2 ± 2,0) | 8,8 ⇒ 9,2 |
| Karibien, 4 | 1 ⇒ 1 | 40,7 ⇒ 33,7 (−5,6 ± 4,9) | 3,6 ⇒ 6,8 |

- **Ingen stor skillnad för ja-boten**, så utslaget står kvar; mer än så visar mätningen inte (95 %: −1,8 till +6,2 procentenheter jagad i Norska
  havet). Han ligger på 120 meter eller på periskopdjup och prövar knappt ändringen. En kapten som håller 60 meter: se nedan. Norska havets förluster 4 ⇒ 1 är fem frön som skiljer, fyra åt ena
  hållet (p 0,38); de fyra låg bland frön 1–16, och de tolv nya fröna 17–28 som kördes för att pröva det gav 0 ⇒ 1.
- **Osäkert:** den som sänder ofta i Norska havet var jagad 6–8 procentenheter mer (åtta frön, ungefär två medelfel, ingen förlorad), och
  slumpboten i Karibien om natten 10 mer (± 6). Kör om med fler frön om någon klagar på jakten.
- **Den som håller 60 meter i krig** (2026-12-26, slutgranskningen av utläggning 13; Norska havet, 36 frön à 4 h, boten går tillbaka till sitt djup också under jakt och
  säger nej till sonar; ± är medelfelet för skillnaden mellan paren):

  | Version och djup | förlorade av 36 | jagad |
  |---|---|---|
  | före skiktets dygn, 60 m | 3 | 30,7 % |
  | dag, 60 m | 3 | 36,7 % |
  | natt, 60 m | 10 (+0,19 ± 0,08 per båt) | 43,3 % |
  | natt, djupet som vakthavandes råd nu ger (90 m) | 1 (−0,25 ± 0,08 mot natt på 60) | 41,3 % |

  Råden "djup 60" undan radarn och flyget lade båten ovanför skiktet på natten. Nu går de under det (`Station.hiding_depth`). Tiden som jagad är kvar på samma nivå, 10 ± 3
  procentenheter över den gamla. Raden på 90 m börjar på det djupet; råden själva kom bara fyra gånger på 36 spel, så mätningen gäller djupet och inte hur ofta rådet hinner komma.
  Den som själv ligger kvar på 60 meter om natten mot sonars råd förlorar fortfarande oftare än förr.
- **Rådet när skiktet flyttat sig** (`sonar.suggest.layer_moved`) kom aldrig för ja-boten på 1 600 timmar: han ligger på 120 meter eller på
  periskopdjup. En kapten som ligger på 60 meter i fred får det två gånger om dygnet (två frön vardera i Karibien och Norska havet, 24 h).
- **Den som ligger på 60 meter om natten** ligger över skiktet från omkring 22 till 10, och sonar föreslog djup 130 vid varje ny kontakt eller
  avlägsen ping: Norska havet i fred från kl 19, frö 1 sex gånger på 10,7 h och frö 2 fem gånger på 9,6 h, första gången inom en minut från rådet om
  det flyttade skiktet. Med ett råd i taget och fyra timmars vila (`_layer_known`): frö 1 tre gånger på 10,6 h och frö 2 en gång på 10,3 h, aldrig
  direkt efter det andra rådet. Mätt med en kapten som inte svarar.
- **Att mäta** i Actions: en bot som håller 60 meter och den som sänder ofta, Norska havet och Karibien, minst 24 frön över hela dygn.
- Utan mätningens gräns (skiktet måste ha rört sig) gav en båt som gungar på 60 meter i scenarierna falska besked: fingeravtrycket fann det.

## Marginalen under skiktet i djupråden

AN3 (2026-12-26). Råden ned undan radarn, flyget och ett nära fartyg ger 60 meter om det är minst 3 meter under skiktet, annars 20 meter under det (`stations/layer.below`).
Mätt mot minst 10, 15 och 20 meter i båda fallen (`skiktmarginal.py`, `matning_ci.py skiktet`): samma hav, frö och klocka, 6 timmar. Kaptenen `håller` följer varje råd och går
tillbaka till djupet han senast fick. ± är medelfelet för skillnaden mellan paren mot nu, i procentenheter.

| Mätning | marginal | förlorade | jagad | de har oss |
|---|---|---|---|---|
| Krig, Norska havet och Karibien, start kl 13, 16 och 19, frön 4001–4064, 384 par | nu | 2 | 29,0 % | 22,7 % |
| | 15 m | 1 | −0,8 ± 0,9 | +0,8 ± 0,7 |
| | 20 m | 4 | −0,4 ± 0,9 | +1,3 ± 0,7 |
| Clyde, krig och fred, frön 4201–4248 | | mäts | | |

- **Ingen vinst, så värdet står kvar.** Med dagens marginal hinner skiktet ibland förbi på kvällen (3,1 % av tiden på rådets djup i spelen från kl 19, 0 med större marginal). Då säger
  sonar till, 107 gånger på 384 spel, och båten går under det igen. Det räcker.
- 10 meter prövades bara i första omgången (frön 3001–3048): i Norska havet jagad +2,7 ± 1,4, och rådet blir grundare på natten.
- **Fred och kris** (Norska havet, Karibien och passagen mellan Färöarna och Island, frön 4101–4116, kaptenerna `håller` och `ja`): ingen förlorad i någon arm. Ja-boten ligger sällan på
  rådets djup, och för honom skiljer inget.
- **Fälla:** första omgången såg ut som en vinst (krig, 576 par: 27 förlorade nu, 16 med 15 och 20 meter). Nästan allt låg i Clyde, där mätboten beordrade rådets djup varje minut också när
  navigatören tagit upp båten från botten, och slog sönder henne. Nu går boten aldrig djupare än navigatören går med på, och stötarna räknas. Clydes siffror från frön 3001–3048, 4001–4064
  och 4101–4116 ska inte användas.

## Pingtakten och en och samma sändare

AN2 (2026-12-26). "Pingtakten har ökat kraftigt" räknade mellanrummet till den förra pingen i samma bäring, så två eskorter i nästan samma bäring såg ut som en jagare i anfall. Nu räknas
bara pingar av samma styrka, eller tre täta i rad som stiger eller faller hela vägen (`SonarRoom._pace_up`). `pingtakt.py` låter båda reglerna höra samma pingar i samma spel. Ett larm är falskt när
ingen jagare har båten då eller 30 s senare; ett anfall är en jagare som har oss och pingar nära med ett mellanrum på 6–13 s, räknat från den första täta pingen.

| Mätning (nya frön) | spel | falska larm | anfall | i tid | högst en ping sent | senare |
|---|---|---|---|---|---|---|
| Norska havet och Karibien, krig, ja, 6 h, 2601–2664 | 128 | 339 ⇒ 118 | 566 | 554 | 7 | 5 (högst 42 s) |
| Tre hav, fyra korta scenarier och sundet, krig, ja, 3 h, 2401–2440 | 320 | 145 ⇒ 52 | 509 | 498 | 10 | 1 (27 s) |
| Tre hav, kris och krig, ja och sänder, 3 h, 2501–2512 | 144 | 159 ⇒ 73 | 426 | 419 | 5 | 2 (42 och 70 s) |

- **Inget anfall blev utan larm.** De sena är ivriga jagare i förföljelse (12–15 s mellan pingarna, så bara somliga mellanrum är täta), långt ifrån oss. Konstruerat som värst 158 s.
- **Kvar:** lika starka sändare i samma bäring går inte att skilja. De är de flesta av de falska larm som granskaren följde upp.
- **Bieffekten:** ett falskt larm fick båten att gå undan innan någon hittat henne. Utan det har jagarna oss längre: hela spel med var regel, Norska havet och Karibien i krig, ja-boten,
  256 par: +3,5 ± 0,8 procentenheter av tiden (de 176 paren à 6 h: +2,4 ± 0,9), jagade enligt besättningen +0,7 ± 0,8. Förlorade 2 ⇒ 4, vilket inte går att skilja från slumpen.
- **Scenarierna:** `kontroll.py` som baslinjen; tre fingeravtryck skiljer (krig frö 1, Karibien frö 0 och 1).
- **Patrullbåten** (196 dB) är svag också på 0,1 nm, och styrkan ändras 2–4 dB per ping: därför regeln om tre pingar som stiger eller faller.

## Kalibreringen

Flyttad ur CLAUDE.md (2026-12-24): värdena spelet är inställt på, varför, och vad mätningarna visade. Ändra medvetet, kör sedan
provspel, och uppdatera här. Botarnas utfall står under Siffrorna nedan.

- Språngskikt 60 m, 7 dB (`Thermocline` i `environment.py`); i världens hav 60 m ± 4–10 över dygnet (`sim/skiktet.py`). Arktis (`ArcticProfile`):
  inget skikt, sfäriskt till 1 nm sedan cylindriskt, isstudsar 2,4 dB/nm som halveras
  vid 150 m medeldjup. Kavitationsfart `6 + djup/25` kn.
- Jagare: källnivå `137 + 1,25·fart`, under 3 kn linjärt ned till 12 dB lägre vid stopp (alla fartyg:
  `IDLE_KN`, `IDLE_DB`, bara hjälpmaskinerna); ping 230 dB; aktiv räckvidd ~4,4 nm över
  skiktet, ~2 nm under. Passivt hör den oss sällan om vi inte kaviterar.
- Egen ubåt: turbin 128 dB, smygmotor 112, reaktorpumpar 120 (går alltid när
  reaktorn är i drift). Vi hör jagaren på ~5–6 nm under skiktet i 5 kn.
- TMA: svaga antaganden (fart σ 30 kn, avstånd log-normal kring 6 nm), 30 min
  fönster, kvalitet ur σ_r/r (10/25/50 %), fart > 35 kn ⇒ dålig. Målmanöver vid
  chi² > 4 eller brytpunktstest > 15 (två raka ben före/efter 5 eller 10 min mot ett;
  raka mål ger median 2, max ~12). Plottlaget säger manöver högst var 5:e min per kontakt.
  Två ben i sicksack ska normalt ge god/säker lösning på ~20 min.
  Ärlig kvalitet (`tma.py`): processbrus för målets manöver q = 1 kn²/h (3 gav ofta bara osäker på
  två ben); utan nya bäringar sannolikheten τ/(τ + 10 min) att målet girat, σ 90° (en 10 min gammal
  lösning blir osäker); jagare som pingar medan vi är jagade q = 400 (inte i lugn patrull: då
  tappade plottet patrulljagaren och radion gick upp för tidigt); mål som plottet vet sicksackar
  (konvojfartyg eller två märkta girar, `Knowledge.zigzags`) q = 30 (med q = 1 var konvojlösningar
  god/säker med σ 0,02–0,1 nm men 1–3 nm fel, för låg fart); kursens σ ≥ 15/30/60° ⇒ högst
  god/osäker/dålig när målet kan gå (fart + 2σ ≥ 3 kn; med bara farten ≥ 3 kn kallades ett mål
  i 6 kn skattat till 2 kn god med okänd kurs). Brytpunktstestet räknar utan brus. Mot sanningen (ja-boten,
  övning/kuba/konvoj-kort/sundet, 8 frön): grova fel (avstånd > 50 % eller kurs > 90°) bland god/säker
  11 % ⇒ 9 %, fel > 3σ 18 % ⇒ 11 %; säkra lösningar med kurs > 90° fel 6 % ⇒ ~1 %. Efter slumpen per
  station och q för sicksack (2026-11-18): grova 6,9 % ⇒ 4,8 %, > 3σ 10,4 % ⇒ 7,9 % (konvoj-kort god
  grova 18 % ⇒ 8 %). Avståndets σ har ett golv på 0,05 nm (`RANGE_SIGMA_FLOOR_NM`, ~båtens längd): utan det
  kollapsade lösningar på patrullbåten i sundet mot oss med σ ≈ 0 och kallades säkra (sundet säker grova
  18 % ⇒ 0); alla scenarier grova 4,8 % ⇒ 3,9 %, > 3σ 7,9 % ⇒ 6,0 %. Kurstaket när målet kan gå (2026-11-21, övning/kuba/konvoj-kort/sundet/krig-kort): god grova
  6,5 % ⇒ 5,3 %, säker grova 2,5 % ⇒ 1,7 %, säker > 3σ 9,5 % ⇒ 5,1 %. Det som är kvar är mest girar de senaste minuterna som plottet inte hunnit se. Därför (2026-11-22): mål som girar ofta (q ≥ 30, sicksack eller jagare som jagar) kan ha girat
  osett de senaste 3 min (`RECENT_TURN_S`, kortat till tiden sedan senaste titt med kurs): sannolikheten lag/(lag + 7,5 min), gir 50° (1σ);
  säker bara med en färsk titt. Säkra lösningar på sicksackande mål med kurs > 3σ 28 % ⇒ 6 %; alla säkra grova 1,7 % ⇒ 1,1 %, > 3σ 5,1 % ⇒ 5,7 %.
  En lösning som inte satt sig (2026-11-23, `Knowledge._settled`) är ett steg lägre (god ⇒ osäker, säker ⇒ god): hopp > 1σ
  (`JUMP_SIGMA`, mot lösningen minst 20 s före, i deras sammanlagda σ) de senaste 2 min, eller en lucka > 3 min (`GAP_S`) i
  bäringarna som slutade för < 5 min sedan. Säkra grova 1,1 % ⇒ 0,5 % (frön 9–16: 2,4 % ⇒ 0,2 %), goda 5,8 % ⇒ 2,8 %
  (6,5 % ⇒ 4,7 %), ~10 % färre säkra.
  Ubåtar i undervattensläge (`submerged_submarine`, sonars klassning) och konvojens eskort räknas som
  sicksackande, q = 30 (2026-11-23; fartyg i grupp innan konvojen är känd, `Knowledge.grouped`, sedan 2026-11-24:
  konvoj goda grovt fel 28 % ⇒ 21 %, 24 frön; övningens bevakningsfartyg q = 10, `PATROL_MANEUVER_Q`: goda grovt fel
  3,2 % ⇒ 2,6 %, säkra 0,4 % ⇒ 0,2 %, med 30 blev torpedövningens lösning för sällan god): duell-kort goda lösningar på ubåten grovt fel 69 % ⇒ 50 %, kurs > 90° fel
  56 % ⇒ 17 %; konvojernas säkra men grovt fel lösningar på jagarna 7 ⇒ 3 (32 spel).
  Säker kräver bäringar över minst 20 min (`SURE_MIN_SPAN_S`) om inget avstånd mätts i fönstret (2026-11-24): konvojens
  fartyg kallades säkra på 0,7–1,2 nm efter 6–10 min (sant 2,8–3,7); säkra grovt fel 2,9 % ⇒ 0,4 %, > 3σ 3,6 % ⇒ 0,4 %,
  16 % färre säkra. Luckan som sänker ett steg är > 3 min (`GAP_S`, förut 10): goda grovt fel 5,2 % ⇒ 3,2 %.
  En jagare som pingar utan att jaga oss (patrull, eskort) q = 10 (`PINGER_MANEUVER_Q`, 2026-11-25): goda grovt fel
  4,7 % ⇒ 4,1 %, konvojens 10,3 % ⇒ 5,3 %; säkra 232 ⇒ 242, grovt fel 0,4 % som förut. Täckningskrav före säker gav inget.
  Varmstart (T1, 2026-12-21): plottet börjar Levenberg–Marquardt från spårets förra lösning på samma ben (framräknad
  till t_ref; inte efter en omstart, `tma_from_t`) och söker från alla sju startavstånd bara när den inte konvergerar,
  passar sämre än normaliserad chi² 2 (`WARM_MAX_FIT`) eller hamnar orimligt; brytpunktstestet börjar från lösningen.
  Ja-boten, övning/kuba/konvoj-kort/sundet/krig-kort, 16 frön: goda grovt fel 4,8 % ⇒ 4,7 %, > 3σ 5,6 % ⇒ 5,6 %; säkra
  430 ⇒ 435, grovt fel 0,7 % som förut; TMA i konvoj-kort 1,7× fortare. Plottet räknar om var 30:e s (`PLOT_INTERVAL`)
  och brytpunktstestet går med omräkningen (~9 % av TMA efter varmstarten): glesare gav för lite för att vara värt det.
  Mätskripten: `kalibrering/tma_kvalitet.py` (`GAP_S`, `SURE_MIN_SPAN_S`, `TMA_Q`, `PINGER_Q` ur miljön), `kalibrering/skott_saker.py`.
- Radion: rapporten 6 s + 4 s per femsiffergrupp (kort ~22 s); fiendens pejlnät pejlar aldrig under
  10 s, alltid över 25 s, σ = 1,5 nm · √(30 s / längd), 0,7–3 nm (`DF_*` i `enemy.py`). Radion väntar på
  djupet för ett hot inom 5 nm (`RADIO_SAFE_NM`; spaningens rapport 3 nm, `SCOUT_SAFE_NM`, där det närmaste avståndet gäller i 5 min, `SCOUT_NEAR_S`, och starka pingar räknas, `PING_RANGE_DB`; jagare och ubåtar också på dålig lösning, avståndet − 1σ, högst
  30 %, `POOR_NEAR_F`) eller en jagare/ubåt tappad de senaste 15 min (`LOST_RECENT_S`), och säger 5 min före
  stängning om rapporten ordern kräver inte är sänd (`CLOSING_WARN_S`, `radio.closing`).
- Back i maskin: broms 0,15 kn/s mot farten, backfart 8 kn (turbin) / 3 kn (smygmotor), gir ⅓ och
  djuproder 30 % akterut, omkastning 120 + 2,5·fart dB från ≥ 2 kn, kavitation akterut vid halva farten.
- Sjögången (Beaufort, `docs/system/hav.md`): havsbrus +2,5 dB per steg från 3, jagarens ping −3 dB per
  steg från 5, mastradar ×0,5 vid 4 och ×0,25 vid 6, sikt ×0,6 vid 6; sjön suger från 4 (2,4 m per meter
  våghöjd i ≤ 2 kn), tornet bryter ytan med kölen grundare än 13 m. Kuba 3, konvoj 5, övning/sundet 2.
- Provdjup 300 m, krossdjup 450 m, periskopdjup ≤ 18 m, antenndjup ≤ 30 m, torpedavfyring ≤ 100 m, ≤ 12 kn och ≤ 7° lutning
  (en skottorder i lutning väntar tills båten är rak, högst 2 min, `LEVEL_WAIT_S`). Målsökande torped: varning för
  kontakter utan lösning inom 10° från kursen eller vars bäring drar in över den under gångtiden (`_bearing_crosses`).
- Stampvinkeln (`docs/system/besattning.md`, Lutningen): rodrens del av djupändringen mot farten, ~13° i 12 kn;
  brant vinkel (jagade, torped i vattnet) 1,4× fortare djupbyte, ~19°; över 15° slammer 135 dB som en lyssnande
  jagare kan pejla, men i praktiken nästan aldrig gör: jagaren som har oss anfaller i full fart och är döv av sitt
  eget brus (handprovet 2026-12-20: 1 av 233 slammer med en lyssnande jagare hördes, median −20 dB på 1,4 nm;
  skrovknaket 0 av 1134; +10 dB hade gett 19 av 233, alla av jagare som redan anföll). Stämning, inte en risk;
  nivåerna är oförändrade.
- Egna torpeder (`weapons.py`): gyrofel σ 0,4°, 5 % blindgångare, 2 % förtidsdetonationer (inte övning eller
  kärnladdning); träff när banan går genom skrovets ellips (`HULL_M`, halva längden och bredden + 10 m). Tester
  av geometri och rapporter stänger av felen med fixturen `perfect_torpedoes`. Träff bara inom 20 m i djup
  (`DEPTH_HIT_M`: den raka går på 5 m över en ubåt på djupet, målsökarna styr i djup); alla torpeder går på grund
  mot botten > 1 m grundare än de själva (`GROUND_MARGIN_M`), armerade detonerar där. Detonation mer än 30 s och
  en fjärdedel av gångtiden före beräknad tid: torpedrummet säger `torp.run.early`, inte träff.
  Provskjutningen: `ytskott.py` (ytläge, stilla mål), `skott_saker.py` (säkra lösningar i scenarierna).
  Långvåg med flytkabeln ≤ 50 m och ≤ 5 kn, 5 min; hel med två av mörker, ≤ 3 kn och ≤ 40 m.
- Vaken (`docs/system/hav.md`, Is): `vak` i fart (> 1,8 kn) saktar till 1,5 kn över råken (`VAK_MEASURE_KN`), back 2 kn
  till mitten när isekolodet ser slutet (`VAK_BACK_KN`, omkastningen under 2 kn); > 250 m stopp där vi är; nyis kortare
  än båten (120 m) inte värd att backa till; kaptenens back under mätningen behåller vaken.
- Clyde: Polarisbåten 130 + 2·fart dB i ytläge; bandet 10 min med SE ≥ 8 dB (`stations/recording.py`; sonar skär
  av målet med förhåll ur plottets lösning i 5 kn eller strax under kavitationsfarten, `_intercept`; plottet föreslår
  inga ben på bandets mål; clyde-in ja-boten 9 ⇒ 12 av 16);
  fyrfix σ 0,1 (två) / 0,2 (en); moln ≥ 0,6 stänger stjärnfixen. Firth-bottnen i ett rutnät 0,05 nm.
- Omladdning: två slammer à 145 dB (torpeden in, bakluckan stängs); på smygmotorn eller jagade laddar
  minören försiktigt, 8 min i stället för 5 och −12 dB. Jagaren hör slammret ~1,5 nm över skiktet i 5 kn.
- Jakten (`docs/system/besattning.md`): maskins sprint 220 m, godtar beordrat 180–290 m; smygmotor tidigast
  10 min efter senaste jakttecknet; sonars undanmanöver uppåt bara till skiktet + 60 m; undervattenstelefonen
  och "mycket starka" 2, 4, 8 … högst 30 min emellan; skenmål högst var 20:e min; nära pingare (≥ 142 dB)
  1,5°/s, högst 60°, okända 0,4°/s plus pingarens egen skattade drift (`rate`, framräknad högst 30 s), två pingare i grinden skiljs på styrkan; ingen botten föreslås när de har oss (`_settle_proposal`, 2026-12-22), utom vid ett vrak: inte där när skarpa laddningar fallit nära de senaste 5 min, och inte igen under jakten på 30 min efter att de bombat oss på botten (`SETTLE_AFTER_BOMBED_S`). Radarvarnaren
  upprepar en fartygsradar efter 30 min (eller ny styrka, > 15° i bäring). Ytläge sedda i krig: kanoner från 4,5 nm, de första 90 s
  missar (`GUN_*` i `enemy.py`).
- Tystnad i båten: jagade och på smygmotorn eller ≤ 6 kn (`OfficerStation._hush_watch`, hävs efter 60 s).
  Skrovknak 132 dB var 25:e m vid djupändring > 1 m/s under 80 m (rodren i ≳ 6 kn); maskin säger det under jakt.
- Trådstyrd 53-62T (försök): 35 kn, 7 nm, tråd 5,5 nm; styrs var 20:e s, målsökaren släpps 0,6 nm från
  målet; tråden av efter 15 s över 12 kn, gir > 90° från kursen vid skottet, ~1 %/min av sig själv. Medan tråden
  lever säger torpedrummet nej till förslag om gir > 90°, fart > 12 kn och anfall (inte jagade eller torpedlarm).
- Torpedrummets frågor (`docs/system/besattning.md`, 2026-11-23): fredstid (ordern säger inte krig, inte angripna
  skarpt) ⇒ en fråga före skarpt skott, och första sänkta fienden avslutar (`PeaceBroken`); rak torped med gångtid
  > 5 min (`LONG_RUN_S`) ⇒ en fråga och förslag om `anfall S-x` (inte under jakt); träffpunkt innanför
  armeringssträckan ⇒ en fråga, också salva. Omladdning föreslås 60 s efter skottet (inte under jakt) och genast
  när ett skott nekas; minören föreslår en 53-62T när ingen tub har en. Framme i skjutläget djupare än 100 m ⇒
  navigatören föreslår `fart 3, djup 90`.
- Döda sektorn (alla scenarier sedan 2026-11-23, `OwnShip.baffle_deg` 30°): 12 dB + 1,5 dB/kn över 4 kn, högst 25; sonar
  föreslår `kurs ±60°, fart 4` efter 10 min rakt i ≥ 6 kn (20, 40 efter tomma lyssningar; inte när navigatören styr, vid "kurs mot …" eller mot kortets land), och en gir
  som lägger en nyss tappad kontakt tvärs när den ligger akterut (`sonar.suggest.astern_lost`, en gång per tappning). Skuggaren 1,6–1,9 nm akterut, märker vår fart med 90 s
  eftersläpning, anfaller 12–16 min efter överlämnandet.
- Fiendens torped Mk 37: 26 kn, 5 nm, 145 dB, söker passivt i 40° och aktivt inom 0,4 nm och ±50 m i höjd;
  skenmålet 135 dB och bubbelekot starkare än skrovet; en träff är förlusten. Vi går 28 kn på turbinen.
  Tappad i döda sektorn gäller torpedlarmet 12 min från första bäringen (`TORPEDO_RUN_S`); tystnad där vi hör
  också, om det var före 75 % av den tiden (`RUNNING_FRACTION`, duell-kort ja-boten förlorade 5 ⇒ 3).
- Skadekontrollen (`sim/damage.py`, `docs/system/besattning.md`): läcka k·√(1 + djup/10) t/min (packbox 0,08, rör 0,18,
  svetsfog 0,30, spricka 0,50 och 30 % kvar), tätas på 120–600 s · (1 + djup/400); avdelning 25–40 t, utrymd halvfull;
  länspumpar 1 t/min vid ytan, linjärt mot 0 vid 500 m (minst 25 %), 124 dB, står i tystnad till 8 t; reparation
  1200 s, slag var 40:e s 130 dB, tyst halva takten; provdjup 300·min(1, 0,5 + 0,5·skrov); fastnat roder < 0,35, 90 s;
  lager 20/30 min i ≥ 24 kn, kavitation 15/30 min, packbox 10/20 min under 95 % av provdjupet.
- Trim (`sim/trim.py`): kompression 1 t/100 m, skiktet bär 3 t, smältvatten 1 t, torped netto 0,6 t förut,
  rodren 0,8·v² t (högst 10), drift 0,03 m/s per ton, styrningen borta vid 2 t, pumpar 1 t/min och 121 dB.
  Ny djuporder i ≤ 2 kn och uppstigning till ytan görs med barlasten (trimmen spelar ingen roll).
- Scenariernas och systemens siffror (botar, frön, utfall) står i `kalibrering/README.md` under
  Siffrorna. `uv run python kalibrering/kontroll.py` jämför passiva boten och ja-boten med
  `kalibrering/baslinje.json` (8 frön, 16 i Clyde, Clyde-in, konvoj, konvoj-kort och krig-kort; utfall per frö
  och baslinjens commit, `--spara` efter en medveten ändring); `kalibrering/fingeravtryck.py` visar att en
  omstrukturering inte ändrar spelet (samma frö ⇒ samma rapporter).
## Siffrorna

**Felen till utläggning 8 (2026-12-24).** De fem felen, `direktiv håll undan` och råden som krockade (`docs/historik/uppdrag/kanda-fel.md`), före
(`bygg/varlden`) och efter på frön som ingen ställt in något på.

- **Provköraren, alla hav och pass** (Actions, frön 200–201, alla skeden och botar, 180 samma spel, 1 270 h per sida; larmen med de kända):

| | före | efter |
|---|---|---|
| alla larm | 83 | 61 |
| uppdraget och råden oense | 20 | 9 |
| råd mot varandra | 10 | 5 |
| samma råd från två | 6 | 3 |
| låg fart kvar | 9 | 5 |
| fara utan råd | 4 | 3 |
| råd som vänds | 26 | 26 |
| tjat | 5 | 8 |
| förlorade båtar | 5 | 4 |

  Av de 26 som vändes efter var ungefär 12 passets kursförslag, som bad om en fart motorn inte gjorde; det rättades efter mätningen.
- **Med uppdraget mot utan** (samma körning, frön 1–24): svansen 1 förlust av 24 mot 0, fyrarna 3 mot 2, inspelningen 0 mot 2, de andra 0.
- **`direktiv håll undan`** (`hytten.py hav=clyde-varld skede=kris,krig frön=16 timmar=4 "direktiv=håll undan"`):

| | jagad, min per båt | till centralen | ringt per timme | närmaste jagaren | förlorade |
|---|---|---|---|---|---|
| kris | 19 ⇒ 2 | 20 ⇒ 16 | 1,4 ⇒ 1,1 | 3,2 ⇒ 3,9 nm | 0 ⇒ 0 |
| krig | 12 ⇒ 6 | 33 ⇒ 20 | 1,2 ⇒ 1,1 | 3,4 ⇒ 3,6 nm | 0 ⇒ 0 |

- **Spaningen** (fel 5, ja-boten, frön 840–863, 288 h per sida): 7 av 45 uppgifter rapporterade ⇒ 7 av 45, råd per timme 10,2 ⇒ 10,2,
  förluster 0 ⇒ 0. Rättningen ger alltså inte fler lösta spaningar, och inget blev sämre.
- **Första uppgiften** (radiogrammen vid inträdet): 128 inträden i de fyra haven, åtta tider före sambandet: alltid exakt en uppgift.
- **Fraktfartyget** (`karibiens_uppdrag.py frakt`, fred, ja-boten): att hindra både sökbenet och plottets ben på väg dit gav 18 rapporterade av 24
  mot 21, så bara sökbenet hindras: frön 1–72 55 av 72 före och efter. Plottets ben står kvar i `KNOWN`.
- **Slutkoden på frön 260–261** (alla hav och pass, ja, slump, stavfel och borta, 180 h): nya larm 14 ⇒ 12, sex av dem på vägen till
  fraktfartyget (sökbenet rättades efter körningen). En båt av 60 förlorad mot ingen före: Clyde i krig, två jagare i grunt vatten.
- **Clyde i krig och kris** (ja, frön 210–221, 95 h): 1 förlust av 24 före och efter.
- **`kontroll.py`**: bara `duell ja` flyttade (undan i 83 min i stället för 46, frö 1 hann inte ut): efter lyssningen i kölvattnet föreslås
  16 knop i stället för 28, som kaviterade. Inga fler förluster. Baslinjen är inte sparad om: det görs på Macen.
- **Sändkön** (S1): se `docs/andringar/2026-12-24-havet-stannar-inte.md`.

**Medbåtarna (M10.2–M10.3, 2026-12-23).** `varld.py takt timmar=8 botar=ja,verktyg skede=fred,krig medbatar=0,3` i Actions, på version 6
(rådens ordning). Frön 1–8 ställde in dem, de här är nya (41–48, 64 h per ruta; Clyde 49–64, se nedan). Utan ⇒ med medbåtar:

| hav, bot | jagad tid, fred | jagad tid, krig | förluster | uppgifter | märks per timme |
|---|---|---|---|---|---|
| Karibien, ja | 52 ⇒ 37 % | 33 ⇒ 25 % | 0 ⇒ 0 | 40 ⇒ 37 | 1,0 och 1,0 |
| Karibien, verktyg | 39 ⇒ 29 % | 44 ⇒ 34 % | 0 ⇒ 0 | 47 ⇒ 58 | 1,3 och 1,2 |
| Norska havet, ja | 33 ⇒ 28 % | 26 ⇒ 27 % | 0 ⇒ 0 | 44 ⇒ 40 | 0,8 och 1,0 |
| Norska havet, verktyg | 42 ⇒ 43 % | 52 ⇒ 36 % | 0 ⇒ 0 | 43 ⇒ 50 | 1,1 och 0,9 |
| Barents, ja | 0 ⇒ 0 % | 0 ⇒ 0 % | 0 ⇒ 0 | 65 ⇒ 71 | 0,3 och 0,4 |
| Barents, verktyg | 0 ⇒ 0 % | 0 ⇒ 0 % | 0 ⇒ 0 | 50 ⇒ 53 | 0,3 och 0,3 |

Medbåtarna sänkte inget och ingen egen båt. **Målet 1–3 gånger i timmen nås inte i Barents och Clyde** (godtaget: det kräver jägare nära
spelaren). Under isen finns ingen jakt att höra; där är det telegrammen.

Clyde med tre medbåtar höll inte (frön 41–48): jagad tid 17 ⇒ 32, 31 ⇒ 39 (fred), 9 ⇒ 14 och 17 ⇒ 19 % (krig), förluster 3 ⇒ 5. Två orsaker: en medbåts
pejlade sändning kallade dit jaktgruppen (rättat, `medbatar.draws_hunters`), och gruppen som kom för spelarens egen sändning stannade längre
med fyra båtar att hitta (ja-boten i fred, 5 h: jagad enligt besättningen 14 % utan, 19 med en, 28 med tre). Därför högst en där (`AreaDef.staff_most`).
Med en medbåt, 16 frön som ingen inställning sett (49–64):

| Clyde, bot | jagad tid, fred | jagad tid, krig | förluster | uppgifter | märks per timme |
|---|---|---|---|---|---|
| ja | 8 ⇒ 11 % | 7 ⇒ 11 % | 4 ⇒ 3 | 96 ⇒ 98 | 0,4 och 0,3 |
| verktyg | 19 ⇒ 22 % | 10 ⇒ 10 % | 4 ⇒ 5 | 91 ⇒ 92 | 0,3 och 0,4 |

Förlusterna är desamma, den jagade tiden fortfarande 2–4 procentenheter högre i tre av fyra lägen. Vill man ha noll skillnad: `staff_most=0`.

Lasten (`omraden_last.py`, Linux i molnet, fyra kärnor, inte servern):

| | processor | minne | takt |
|---|---|---|---|
| 4 kaptener + 12 medbåtar, tid 10, 6 h | 0,88 kärna | 489 MB | 9,7–10 (regulatorn tog hem en per hav en gång) |
| 12 kaptener + 4 medbåtar, tid 10, 2 h | 1,08 kärna | 533 MB | 9,5–9,9; regulatorn tog hem alla fyra |
| 12 kaptener + 12 medbåtar (`K114_MEDBATAR=5`), tid 5, 2 h | 0,94 kärna | 567 MB | 4,9–5,0 |
| 4 kaptener + 12 medbåtar, tid 1, 0,5 h | 0,11 kärna | 397 MB | 1,0–1,0 |

Mätt med tre medbåtar också i Clyde: med en där är det mindre. Tolv och tolv i tid 10 skulle ta omkring 1,9 kärnor (räknat ur raden för tid 5):
med två kärnor för tjänsten behövde ingen medbåt tas hem. Minnet är ingen gräns.

**Fullt av frånvarande och medbåtar (2026-12-24, medbåtarnas egna platser).** Förut trängde de frånvarande kaptenerna ut medbåtarna: en ensam kapten hade
tre med 0–3 borta, två med 4, en med 5 och ingen med 6–7 (Karibien). Nu tre med 0–7 borta. Lasten med alla åtta platserna tagna i varje hav: en kapten
inne, sju som spelat en timme och gått, och medbåtarna (`omraden_last.py 1,1 2.1 10 90 30 omstart borta=7`, `K114_BORTA_S=3600`; två hav åt gången, på en
Mac som också gjorde annat; summan av de två körningarna är räknad, inte mätt i en):

| hav | medbåtar | processor | takt | minne efter 2 h | omstart: tre kaptener per hav in på en gång |
|---|---|---|---|---|---|
| Karibien + Norska havet | 6 | 0,30 kärna | 9,8 och 9,0 | 300 MB | 453 MB, hälsningen efter 1,8–3,7 s |
| Barents + Clyde | 4 | 0,24 kärna | 10,0 och 9,7 | 305 MB | 433 MB, 1,2–3,2 s |
| alla fyra (räknat, en lobby) | 10 | 0,54 kärna | | ~575 MB | ~815 MB |

De frånvarande vilar utanför havet och kostar minne, inte processor. Servern är ~2,5 gånger långsammare per kärna: ~1,35 kärnor av 1,5 om alla fyra haven
går i tid 10 samtidigt, över regulatorns 1,1, så då tar den hem några. Minnet är långt under 1,5 GB.

En medbåt vars mål går till en spelare mitt i anfallet (frön 931–938): torpeder i 4 av 8 före, 0 av 8 efter.

**Spaningen (2026-12-24, `kalibrering/spaning.py`).** Ja-boten i Karibien (fred och krig) och Norska havet (krig), 4 h per spel. "Före rådens
ordning" är e2be8f0, "före" fb50ace0. Frön 720–759 (Karibien fred, Norska krig) användes när reglerna ställdes in; 800–839 var orörda.
600–619 är omprovets frön, där tappet först syntes (358 h, också Clyde): reglerna ställdes inte in på dem, men orsaken söktes där.

| | före rådens ordning | före | efter |
|---|---|---|---|
| 800–839: spaning rapporterad | 14 av 72 | 7 av 73 | 22 av 75 |
| … råd upp, ned inom 10 min | 521, 422 | 244, 144 | 268, 182 |
| … utan att ärendet blev gjort | 323 | 81 | 106 |
| … råd per timme | 14,3 | 10,0 | 10,3 |
| … tid under jakt | 43 % | 34 % | 37 % |
| … förlorade båtar | 0 | 0 | 0 |
| 600–619: spaning rapporterad | 8 av 36 | 2 av 35 | 19 av 34 |
| … ned inom 10 min | 214 | 103 | 119 |
| … råd per timme | 12,6 | 9,8 | 10,2 |
| … förlorade båtar | 3 | 2 | 1 |
| 720–759: spaning rapporterad | 20 av 69 | 4 av 69 | 27 av 72 |
| … ned inom 10 min | 286 | 95 | 127 |

Tappet var ingen slump: på 700–759 26 av 106 ⇒ 7 av 105. **Priset** är en fjärdedel till en tredjedel fler vändor än före rättelsen (800–839: 144 ⇒ 182, granskningens 900–939: 114 ⇒ 153, mest i
Norska havet och Karibien i fred), men mindre än hälften av de gamla. Prövat och förkastat (720–759): bara titten, med rapporten kvar på 5 nm: 10 av 71; antecknad lösning med tre minuters
väntan: 32 av 68, men 168 vändor och 43 % under jakt. Andra uppdrag, hav och scenarier (frön 800–807, 147 h) rör sig inte utom i Clyde.
**Hur nära är jagaren? (samma dag, efter granskningen)** Spärren öppnade ofta just när plottets lösning börjat om eller jagaren tappats. Nu
gäller det närmaste avståndet i 5 min, och en stark ping räknas (`RadioStation.warship_near`, `SonarRoom.ping_within`). Siffrorna ovan är
från före den ändringen. Följda råd om periskopdjup för spaningen, ja-boten, samma tre hav, 480 h per rad; "nära" är en jagare inom 3 nm i sanningen:

| | rapporterade | titten: följda, nära, jagade inom 15 min | rapporten: följda, nära, jagade | upp, ned inom 10 min | sagt avstånd utan förbehåll ≥ 1,5 nm för långt |
|---|---|---|---|---|---|
| 1000–1039 (orörda), före | 15 av 73 | 25, 10, 15 | 34, 11, 18 | 271, 191 | 4 av 33 |
| … efter | 18 av 73 | 12, 0, 4 | 33, 4, 16 | 255, 174 | 1 av 16 |
| 900–939 (granskningens, där felet hittades), före | 23 av 72 | 31, 7, 14 | 39, 13, 20 | 254, 153 | 8 av 49 |
| … efter | 19 av 72 | 13, 0, 3 | 43, 3, 21 | 242, 141 | 0 av 29 |

**Titten** kostar alltså hälften så många vägar upp och ger lika många rapporter ihop (38 ⇒ 37 av 145). Rapporten blir vi jagade efter lika ofta som förut: det är
sändningen och masterna, med en eskort 3–5 nm bort. Fönstret 2, 5 eller 10 min (frön 720–739) gav samma sak (11, 10 och 11 av 40 rapporterade, 89, 89 och 91 ned):
det är pingen som gör det mesta. Pingens styrka mot sant avstånd (3 700 pingar under skiktet, 900 över): 142 dB under skiktet
3,6–4,5 nm, 148 dB 2,0–2,6; över skiktet sju dB till för samma avstånd. Clyde (frön 1000–1009, 80 h, ingen spaning): oförändrat.
**Fart efter botten** (`_lifted_watch`), minuter i fart 0 efter att ha lättat, Clyde och Karibien i krig: frön 70–74, 6 h: 165 ⇒ 0; orörda frön 80–89, 5 h: 362 ⇒ 0.
**Fingeravtrycket är oförändrat**, också med 120 min och frön 0–3: inget av spelen får spaning som uppgift (`krig` och
`karibien` börjar med anfall eller patrull), och nya råd om fart efter botten kom inte.
**Efter hopslagningen till utläggning 7** (medbåtarna, stridslarmet, hytten och spaningen ihop), nya frön 1100–1115, samma tre hav, 192 h per
rad: utan spaningens rättelse (c2754e35) rapporterade 2 av 22, råd upp 103, ned inom 10 min 64, tid under jakt 37 %; med allt ihop 8 av 23, 102, 62
och 39 %. Ingen båt förlorades i någon av dem.

**Vägen upp (2026-12-23, `sim/advice.py`, regel e).** Ett följt råd om periskopdjup som följs av ett råd ned till minst 50 m inom tio
minuter. Ja-boten: åtta scenarier (sundet, kuba-kort, konvoj-kort, krig-kort, clyde-in, konvoj-mot, jagad-kort, svansen-kort) och tre av världens hav
(karibien och norska i krig, clyde i fred, 6 h var). Frön 200–223 (haven 200–211) användes när reglerna ställdes in; på 300–323 (300–311)
syntes två fel som sedan rättades, så ingen av omgångarna är helt orörd.

| 451 h per omgång | 200– före | 200– efter | 300– före | 300– efter |
|---|---|---|---|---|
| råd upp | 369 | 236 | 351 | 188 |
| … ned inom 10 min | 200 (54 %) | 99 (42 %) | 205 (58 %) | 81 (43 %) |
| … utan att ärendet blev gjort | 178 | 48 | 180 | 29 |
| vända råd per timme | 1,20 | 0,97 | 1,19 | 0,94 |
| råd per timme | 11,6 | 10,7 | 11,6 | 10,5 |
| förlorade båtar | 6 | 6 | 3 | 3 |
| världens uppdrag, utförda | 24 | 29 | 30 | 31 |

Fixen, titten mot konvojen och radions "fritt nu": 360 av 650 (55 %) ⇒ 150 av 356 (42 %). Av de 106 fixar som ännu följs av ett råd ned
är 70 tagna först; före var det 10 av 219. Upp och sedan till botten: 44 ⇒ 0. Ingen grundstötning, besticket högst σ 3,1 ⇒ 3,3 nm och 2,7 ⇒ 3,1 nm fel.
**Inte bättre:** kuba-kort (39 av 45 före och efter: sambandet är uppdraget, radarn står där), sundet 72 ⇒ 64 % (men 126 ⇒ 54 till antalet), och krig-kort klarar
19 av 48 mot 23 (tio frön sämre, sex bättre: kan vara slump, inte visat).

**Vägen upp, rättelserna efter granskningen (2026-12-23).** Ja-boten; "före rådens ordning" är e2be8f0, "före" db9a7a1a.

| | före rådens ordning | före | efter |
|---|---|---|---|
| karibien i krig, 4 h, spel med rapporterat uppdrag, frön 180–211 | 12 av 32 | 5 | 10 |
| … frön 212–243 | 11 | – | 9 |
| Norska havets duell i krig, 3 h, frön 180–211 | 22 av 32 | 15 | 18 |
| … frön 212–243 | 15 | – | 16 |

En båt förlorad, i duellen på 212–243 (0 före rådens ordning). Regel (e) var en del av tappet: målet pingade och väntan började om. Tröskeln valdes på 180–211;
212–243 användes en gång tidigare, för ett mellansteg. Det som är kvar (60 av 128 före rådens ordning, 53 nu) ryms i slumpen men är inte bevisat borta: första målet
att rapportera kommer lika ofta (30 och 31 av 32 spel).

**Resten, utredd (2026-12-25).** Nya frön 2000–2127, samma två lägen, "före rådens ordning" e2be8f0 mot 2e4b790 (256 spel per version):

| | före rådens ordning | nu | bara före, bara nu |
|---|---|---|---|
| karibien i krig, 4 h, spel med rapporterat uppdrag | 34 av 128 | 34 | 26, 26 |
| Norska havets duell i krig, 3 h | 87 av 128 | 77 | 23, 13 (p 0,13) |
| … båten gick upp för sambandstiden före målrapporten: spel, rapporterade | 78, 41 | 87, 40 | |
| … målrapporten först | 50, 46 | 41, 37 | |

I Karibien finns inget tapp, och i duellen är det inte visat. Där skillnaden uppstår går båten upp för det vanliga sambandet först (20 av de 23 som bara
rapporterades före): hon hörs, jagas eller tappar kontakten, och målrapporten kommer sent eller aldrig. Så var det också före rådens ordning.

Samma elva lägen som ovan på nya frön, 400–415 (haven 400–407), 300 h, före ⇒ efter:

| | före | efter |
|---|---|---|
| råd upp, ned inom 10 min | 135, 65 (48 %) | 138, 74 (54 %) |
| … utan att ärendet blev gjort | 26 | 37 |
| vända råd per timme | 0,88 | 0,97 |
| råd per timme | 10,1 | 10,0 |
| förlorade båtar | 2 | 2 |
| styrbyten inom 10 min med ett mål (kurs mot X, anfall, väntläget) | 166 (2 med skäl) | 67 (61 med skäl) |
| … uppdragets kurs mot plottets ben | 45 | 8 |

**Priset:** fler råd upp blir ned, mest i karibien i krig (6 av 20 ⇒ 12 av 25), där rapporten nu går före väntan. Nej-boten, frön 180–187
(karibien, norska och krig-kort): 1 265 ⇒ 1 132 nej, samma råd inom 30 min 834 ⇒ 598. Turbinen efter att jakten börjat (styrt prov): 548, 488 och 38 s ⇒ 6, 6 och 5 s.
Under isen (norra Barents i krig, frön 180–195): råken, annan kurs, råken igen inom en halvtimme 17 ⇒ 9, styrbyten 93 ⇒ 24.
**konvoj-mot, 112 frön (180–291):** anfallen och undan 71 (före rådens ordning) ⇒ 59, ingen förlorad. Med ett kort steg (sonars djup, ingen sprint) när jakten börjar över
skiktet: 62, men 2 förlorade. Vakthavandes sprint står kvar.

**Radion efter klockan (UT8, 2026-12-25): två förslag. Radion i råken är införd på kaptenens beslut fast kravet föll; sambandet i duellen är inte infört.** Mätta på en Mac med ja-boten, före = 8e3905a7. Jämför inte med siffrorna från Linux.

*Radion i råken* (införd): norra Barents i fred och krig, två båtar, 5 h, 72 spel per rad och version (48 på den sista raden). Är nästa
sambandstid närmare än 15 min efter rapporten föreslår radion att vi ligger kvar, annars att vi går ned. Vända = ned efter rapporten och "öppet vatten ovanför oss" inom 15 min.

| före ⇒ efter | vändor | missade sambandstider (av 216, sista raden 144) | spel med fler, färre missade | råken rapporterad | förlorade |
|---|---|---|---|---|---|
| frön 700–711, 720–743 (kravets) | 24 ⇒ 3 | 38 ⇒ 44 | 9, 5 (p 0,42) | 78 ⇒ 79 | 0, 0 |
| … ett första utkast, med en annan regel för hur väntan tar slut | 24 ⇒ 4 | 38 ⇒ 43 | | 78 ⇒ 88 | 0, 0 |
| frön 800–835 (nya, spelade efter att kravet fallit) | 10 ⇒ 2 | 43 ⇒ 38 | 4, 8 (p 0,39) | 75 ⇒ 76 | 0, 0 |
| frön 900–923 (nya, granskarens körning) | 4 ⇒ 0 | 29 ⇒ 29 | 4, 4 (p 1) | 49 ⇒ 48 | 0, 0 |

Kravet var högst 38 på de första fröna, och det klarades inte. Tillsammans (192 spel, utan utkastet) är det 110 ⇒ 111 av 576 och
vändorna 38 ⇒ 5. Sambandstiden vi låg kvar för missades aldrig (0 av 64); de missade är senare
tider, när båten är någon annanstans i isen än i jämförelsen. Det talar för slump men visar den inte.

Så långt försöket. *Som det infördes*, efter granskningen (väntan bryts också av ett örlogsfartyg eller en okänd ubåt nära eller nyss tappad, av radarn och av en trasig radio, och
rådet att gå ned kommer alltid efteråt), mätt på samma frön, Mac och ja-bot; före = cea49216:

| före ⇒ efter | vändor | missade sambandstider | spel med fler, färre missade | råken rapporterad | bevakningen klar | förlorade |
|---|---|---|---|---|---|---|
| frön 700–711, 720–743 (kravets), 72 spel | 25 ⇒ 4 | 36 ⇒ 44 av 216 | 10, 5 (p 0,30) | 77 ⇒ 79 | 54 ⇒ 52 | 0, 0 |
| frön 800–835, 72 spel | 10 ⇒ 3 | 44 ⇒ 38 av 216 | 3, 8 (p 0,23) | 75 ⇒ 76 | 56 ⇒ 57 | 0, 0 |
| frön 900–923, 48 spel | 4 ⇒ 0 | 28 ⇒ 29 av 144 | 5, 4 (p 1) | 49 ⇒ 48 | 31 ⇒ 30 | 0, 0 |
| alla, 192 spel | 39 ⇒ 7 | 108 ⇒ 111 av 576 | 18, 17 (p 1) | 201 ⇒ 203 | 141 ⇒ 139 | 0, 0 |

**Kravet (högst 38 missade på de första 72) föll också här, med 44.** Båten väntade i råken 62 gånger, och ingen av de sambandstiderna missades; i jämförelsen utan ändringen missades 7 av dem.
De 23 missade som bara finns efter ändringen är andra sambandstider i spel där båten väntat, mot 20 som bara fanns före. Ingen båt var jagad
en enda minut i de 192 spelen, före eller efter: farorna under väntan är prövade i `tests/test_barents_uppdrag.py`, inte här.

*Sambandet i duellen* (inte infört): Norska havet i krig, 3 h, frön 2000–2127. Håller plottet en möjlig ubåt vid platsen i ordern när sambandstiden förvarnas väntar sambandet, högst 15 min.
"Sambandet först" är här spel där radions första förslag om sambandet kom före förslaget om målrapport, medan båten låg under 30 m: 127 av 128 (62 rapporterade). Tabellen under
"Resten, utredd" räknar i stället spel där båten *gick upp* för sambandstiden före målrapporten: 87 (40). Måtten är alltså olika. Räknat på uppgångar, det närmaste vi kan komma den
tabellen, kom en annan uppgång före rapporten i 117 spel (52 rapporterade), och i 11 gav den första uppgången målrapporten; efter ändringen 113 (47) och 15. Inte heller det ger 87 och
40, så de siffrorna gick inte att återskapa. Förspel på 0 och 62 min (32 spel var) och version 2e4b790 (24 spel, förspel 0 och 20 min) gav dem inte heller.
Jämförelsen är därför före mot efter på samma spel.

| | före | efter |
|---|---|---|
| rapporterade, av alla 128 | 63 | 62 |
| rapporterade, av de 127 där sambandet kom först före | 62 | 61 |
| rapporterade, av de 20 där sambandet fick vänta | 14 | 13 |
| missade sambandstider (av 256) | 67 | 68 |
| stabens anmärkningar | 5 | 5 |
| förlorade | 0 | 0 |

Av de 20 kom rapporten tidigare i 7, senare i 3, bara efter ändringen i 1 och bara före i 2. I de övriga 108 väntade sambandet aldrig, och rapporten kom på samma sekund.

*Rådens ändringar mellan 2e4b790 och 8e3905a7 i samma duell* (samma Mac, ja-boten, 128 spel per rad och version). Granskningen fann färre rapporterade på den nyare; de nya fröna
spelades för att pröva det:

| 2e4b790 ⇒ 8e3905a7 | rapporterade av 128 | bara äldre, bara nyare | missade sambandstider (av 256) | minuter jagad |
|---|---|---|---|---|
| frön 2000–2127 (där skillnaden syntes) | 71 ⇒ 63 | 12, 4 (p 0,08) | 65 ⇒ 67 | 7 965 ⇒ 7 971 |
| frön 2128–2255 (nya) | 70 ⇒ 67 | 11, 8 (p 0,65) | 66 ⇒ 77 | 7 243 ⇒ 8 002 |

Ingen förlorad. De nya fröna bekräftar inte tappet men utesluter det inte: tillsammans 141 ⇒ 130 av 256 (23, 12; p 0,09, med fröna som väckte frågan inräknade).
Vilken ändring det i så fall är har vi inte utrett.

**Rådbyten (2026-12-23, `radbyten.py`, `sim/advice.py`).** Hur ofta besättningen vänder på ett råd kaptenen följt de senaste tio
minuterna (minst 30 m, 3 kn, 45° eller annan motor; nästa steg i samma plan räknas inte). Ja-boten, frön 0–3, högst 2 h, 8f4df58 ⇒ efter,
vända per timme:

| | före | efter |
|---|---|---|
| karibien | 1,8 | 0,4 |
| kuba-kort | 4,7 | 2,3 |
| konvoj-kort | 9,7 | 0,7 |
| krig-kort | 5,8 | 1,6 |
| jagad-kort | 0 | 0 |
| sundet | 2,9 | 2,5 |
| clyde-in | 3,2 | 2,9 |
| arktis-kort | 0 | 0 |
| svansen-kort | 2,0 | 2,0 |
| duell-kort | 1,8 | 0,4 |
| alla | 3,50 (131) | 1,34 (51, varav 44 med skäl) |

Åt samma håll 1,47 ⇒ 0,45, råd per timme 15,3 ⇒ 13,5. Karibien, frön 4–15, 6 h: 2,96 ⇒ 1,11. Den passiva kaptenen följer inget och
räknas på alla par: 1,65 ⇒ 1,86 (jagad-kort 4,1 ⇒ 10,8: djupgränsen krymper med skrovets skador, 220, 210 … 140 m).

Utfallen, ja-boten, frön 16–47, före ⇒ efter: clyde-in inspelad 21 ⇒ 20; konvoj-kort missad 5 ⇒ 4; duell-kort förlorad 11 ⇒ 11; jagad-kort
undkommen 29 ⇒ 30; svansen-kort förlorad 5 ⇒ 5, avskakad 17 ⇒ 17; krig-kort klar 5 ⇒ 19; kuba-kort rapporterad 10 ⇒ 12. Mätta strax före
de sista rättelserna: krig (frön 16–39) klar 21 ⇒ 23; clyde klar 9 ⇒ 6 på frön 0–39 men 6 ⇒ 7 på 40–71 (slump, boten går utan plan).
**konvoj-mot är lägre:** anfallen och undan 14 ⇒ 13 av 32 (frön 16–47) och, strax före de sista rättelserna, 27 ⇒ 23 av 48 (48–95); resten
får slut på tid med en jagare efter sig. Ingen förlorad i något av fallen. Förut var maskins sprint spärrad efter uppvärmningen och kom
3–5 min sent (utan den spärren ger den gamla koden också färre). Nu går båten djupt genast och håller dubbla avståndet till jagaren
(median 0,79 nm mot 0,38, frön 16–63), men utfallet kräver ett ögonblick då jagaren tappat oss, och det kommer oftare rakt under den.
Skrovet i medel 0,95 mot 0,98. Inget ändrat för det.
**Övningens skott** (ovning-kort, frön 1–32, en kapten som skjuter på god lösning): 18 ⇒ 17 av 32. Med en spärr mellan plottets ben och
sonars gir om samma kontakt blev det 6: `advice.hearing` gör dem till en plan. Utfallen i `kontroll.py` visade det inte.

**Aldrig slut i ytläge (2026-12-22, `enemy.DestroyerAI._against_surfaced`).** `kontroll.py`, alla scenarier, 294f41b ⇒
07faea1: det enda som flyttat är sundet med passiva boten.

| sundet, passiv, 8 frön | före | efter |
|---|---|---|
| `forced` | 4 (median 220 min) | 0 |
| `patrol_end` | 4 (420 min) | 8 (420 min) |

Kanonerna (kuba, en jagare med skarpa regler, dagsljus, vi i ytläge i 5 knop, 16 frön per avstånd):

| jagaren börjar på | dyker till 60 m på första varningen (15 min) | ligger kvar (högst 30 min) |
|---|---|---|
| 1 nm | 0 av 16 förlorade | 16 av 16, median 8 min (9 rammade) |
| 2 nm | 0 av 16 | 16 av 16, 8 min (2 rammade) |
| 3 nm | 0 av 16 | 16 av 16, 9 min (6 rammade) |
| 4,5 nm | 0 av 16 | 16 av 16, 12 min (14 rammade) |

Ingen av dem som dök blev träffad av en granat. `uppe.py` (går upp genast och ligger kvar, frön 0–1, alla scenarier utom provturen):
inget spel gick längre än patrullens tidsgräns. I krigsscenarierna blev konvoj, konvoj-mot, krig (73 och 620 min) och
världspatrullen (114 och 130 min) förluster av kanoner eller rammning, konvoj-kort en av två, krig-kort ingen. I jagad-kort är
jagarna redan skarpa: rammad efter 6 och 8 min. Kuba, jagad, sundet,
clyde-in och ovning-kort gick tiden ut. I duellerna och svansen-kort förlorades 6 av 8 ("skrovet brast"), i arktis båda (röken);
clyde och ovning slutade på grund.

**Archipov-ögonblicket (B1, 2026-12-22, `war.held_down`).** Havet som på servern (`snabbvarld.epoch_game`), 14 h, en kapten,
ja- och undvik-boten, karibien, norska och clyde (24 spel, frön 1–5). 30 jakter var minst 2 h i kunskapen (tecken högst
15 min isär). Så många av dem gav läget, efter gränserna (jaktens längd, fällningar med övningsladdningar, Moskvas tystnad):

| jakt, fällningar mot oss | tyst 4 h | 6 h | 8 h | 10 h |
|---|---|---|---|---|
| 2 h, 6 | 6 | **4** | 2 | 2 |
| 2 h, 15 | 6 | 4 | 2 | 2 |
| 3 h, 6 | 5 | 3 | 2 | 2 |
| 4 h, 6 | 3 | 2 | 2 | 2 |

Valt: 2 h, 6 fällningar, 6 h (4 av 30, 13 %). Tystnaden styr; batteriet och skrovet var nästan aldrig dåliga och krävs inte.
Alla fyra var undvik-boten: ja-boten, som följer besättningens förslag, får sällan mer än fyra fällningar nära sig och hör
staben oftare. Sonar kallade 13 laddningar i ett spel skarpa långt bort (plottets avstånd var fel): bara skarpa mot oss
stoppar frågan.

Prövat på nya frön (7–10, 24 spel, den färdiga koden): frågan kom i **3 av 39** långa jakter (8 %), alla tre med
undvik-boten (3 av 21; ja-boten 0 av 18). Ihop med tabellens frön 7 av 69 (10 %). Inget spel kortare än 6 h kan nå den, så
`skytt.py` (kuba, jagad, sundet, frön 0–3) gav varken frågan eller larm. `kontroll.py` som baslinjen.

**Väderomslaget och sonarbojarna (D1, 2026-12-22, `stations/barometer.py`, `sim/buoys.py`).** `varld.py`, 24 h, 6f078d5 ⇒
slutversionen (5c64d15):

| hav, bot, frön | förluster | undan | jakter/dygn | jagade | flygets kontakter/dygn | luckor > 30 min | stunder/h |
|---|---|---|---|---|---|---|---|
| karibien verktyg 1–32 | 7 ⇒ 8 av 32 | 182 ⇒ 201 | 7,2 ⇒ 7,7 | 47 ⇒ 47 % | 5,5 ⇒ 6,0 | 29 ⇒ 25 % | 6,0 ⇒ 6,1 |
| karibien ja 1–16 | 3 ⇒ 2 av 16 | 88 ⇒ 89 | 6,3 ⇒ 6,1 | 37 ⇒ 35 % | 4,0 ⇒ 4,3 | 41 ⇒ 40 % | 5,2 ⇒ 5,4 |
| karibien passiv 1–16 | 3 ⇒ 3 av 16 | 11 ⇒ 12 | 1,0 ⇒ 1,0 | 7 ⇒ 7 % | 0,4 ⇒ 0,4 | 94 ⇒ 94 % | 1,0 ⇒ 1,0 |
| norska verktyg 1–16 | 0 ⇒ 0 av 16 | 87 ⇒ 99 | 5,6 ⇒ 6,3 | 34 ⇒ 37 % | 3,6 ⇒ 4,4 | 41 ⇒ 40 % | 5,1 ⇒ 5,3 |
| norska ja 1–16 | 0 ⇒ 0 av 16 | 108 ⇒ 96 | 6,9 ⇒ 6,2 | 37 ⇒ 37 % | 3,1 ⇒ 2,9 | 43 ⇒ 44 % | 5,0 ⇒ 4,6 |
| norska passiv 1–16 | 3 ⇒ 3 av 16 | 18 ⇒ 15 | 1,3 ⇒ 1,1 | 5 ⇒ 4 % | 0,3 ⇒ 0,3 | 94 ⇒ 95 % | 0,7 ⇒ 0,7 |

Luckorna är andelen av den ojagade tiden i luckor, som riktmärket. Förlusterna är oförändrade inom bruset, men verktygsbotens
är osäkra: frön 1–16 i Karibien gav 2 ⇒ 6 och 17–32 gav 5 ⇒ 2. Flygets kontakter med verktygsboten ligger ~10–20 % högre i
båda haven. Dötiden är nästan oförändrad. Före för frön 1–16 mättes i Actions, resten i molnets container; sex förluster ur
Actions (en tidigare version) spelades om i containern med samma utfall.

Vägen dit, alla tre botarna i båda haven (frön 1–16, 96 spel): före 11 förluster och 2,8 flygkontakter per dygn; första
versionen, där jagarnas senaste läge också gav ett fält, 16 och 3,4; den andra, utan det, 13 och 3,2 (de siffrorna
hämtade av en annan session); slutversionen 14 förluster. Bojfälten själva hörde båten 0–1 gånger per spel. Det som ökade var planets
egna bojar och MAD-utslag, för att fältet höll planet nära. Därför ett fält per tecken, i 3 h, och inget under jakten.

**Radarns klassning (G4, 2026-12-22, `ContactTrack.improves`):** radarns "ytfartyg" osäkert, utkikens typ ersätter det, och
sonars "trolig jagare" ersätter inte en typ vi sett. Fingeravtrycket (60 min, frön 0–3) skiljer i ovning, ovning-kort,
konvoj-kort, konvoj-mot (frö 3) och krig-kort. `kontroll.py` som baslinjen, sedan sparad. Ja-boten, baslinjen ⇒ efter (passiva
boten och de scenarier som inte står här har samma utfall):

| scenario | utfall | median |
|---|---|---|
| ovning | klar 8 ⇒ 8 av 8 | 124 ⇒ 126 min |
| ovning-kort | klar 8 ⇒ 8 av 8 | 54 ⇒ 54 min |
| konvoj-kort | missad 2 ⇒ 1 av 16 | 74 ⇒ 78 min |
| konvoj-mot | anfallen 5 ⇒ 5 av 8 | 27 ⇒ 27 min |
| krig | hemma 7 ⇒ 7 av 8 | 689 ⇒ 683 min |
| krig-kort | klar 4 ⇒ 2 av 16 | 154 ⇒ 142 min |
| clyde | klar 2 ⇒ 3 av 16 (frö 7) | 449 ⇒ 412 min |

Krig-kort prövades med fler frön (16–111): klar 16 ⇒ 20 av 96, alltså 20 ⇒ 22 av 112 med de första: slump. Konvoj-kort,
samma frön: missad 16 ⇒ 16 av 96. Rapporterna där: 28 765 ⇒ 28 392 i krig-kort och 14 138 ⇒ 14 012 i konvoj-kort, sonars
klassningsrader 603 ⇒ 424 och 516 ⇒ 338, förslagen 3 765 ⇒ 3 814 och 1 621 ⇒ 1 641.
Plottet mot sanningen (`tma_kvalitet.py ovning,ovning-kort,kuba,konvoj-kort,konvoj-mot,sundet,krig-kort 16 120`), före ⇒ efter:

| kvalitet | n | grovt fel | > 3σ | kurs > 90° |
|---|---|---|---|---|
| osäker | 2232 ⇒ 2398 | 19,7 ⇒ 19,8 % | 11,7 ⇒ 11,7 % | 8,6 ⇒ 8,7 % |
| god | 1862 ⇒ 1977 | 5,1 ⇒ 4,9 % | 4,4 ⇒ 4,8 % | 3,0 ⇒ 2,9 % |
| säker | 343 ⇒ 359 | 0,9 ⇒ 0,3 % | 4,1 ⇒ 3,3 % | 0,3 ⇒ 0,3 % |

**Rättelserna efter handproven (H1, 2026-12-21; underlaget är handproven 2026-12-20, ~210 spel med ja-boten och
passiva boten, `docs/ANDRINGAR.md`).** `kontroll.py` före ⇒ efter, mot baslinjen (som sparas igen i T1, med båda
ändringarna):
- Länsningen (hysteres, larmet en gång per tillfälle): som baslinjen; fingeravtrycket oförändrat. Nej-boten
  (`skytt.py nej`) i jagad frö 4 och 9 och jagad-kort frö 7: `dc.bilge.danger` 93, 207 och 93 gånger ⇒ 1, 1 och 1;
  oraklets `upprepar` 3 ⇒ 0.
- Bandet (ingen förföljelse efter "hinner inte ikapp" utan lösning; sonar säger nej till periskopdjup och fix medan bandet
  går, högst 10 min): som baslinjen; fingeravtrycket oförändrat. Handprovets mätning (`harness.py clyde-in 0-15 240`,
  ja): bandet klart 12 av 16 före och efter (samma frön), förföljelse mot bäringen inom 15 min efter outrun 5 ⇒ 1 (den
  som är kvar kom 899 s efter repliken), fixförslag på periskopdjup medan bandet gick 2 ⇒ 1 (frö 4: efter 598 s, när
  bandet tappat ljudet).
- Radion (stängningen som förslag när bara en dålig lösning håller oss nere, `radio.clear` en gång till): kuba-kort ja
  rapporterad 3 ⇒ 5, missad 4 ⇒ 2 av 8 (resten som baslinjen); fingeravtrycket ändrat (kuba-kort). Handprovets mätning
  (`harness.py kuba-kort 0-15 240`, ja): rapporterad 4 ⇒ 6 av 16, stängningsförslag 3 (frö 4 sände; i 12 och 15 tog
  flygradarn oss ned), `radio.clear` igen 3; konvoj-kort 0–15 oförändrat. Världen (`varldsorakel.py båtar=3 timmar=6
  frön=1-3 bot=ja`): samma larm före och efter, ett stängningsförslag på 54 båttimmar.
- Talnivån (plottets manöver larm bara för hot; konvojens sicksack, plottets bättre lösning utom säker och klassningens
  mellansteg rutin): som efter radion (bara talet och larmflaggan ändras; botarna svarar på förslag). `talniva.py
  <scenario> 4 --typer`, repliker/h på `tal viktigt` före ⇒ efter: kuba-kort 91 ⇒ 87, konvoj-kort 124 ⇒ 115, jagad-kort
  95 ⇒ 90, duell-kort 114 ⇒ 112, clyde-in 61 ⇒ 54, karibien 51 ⇒ 47.
- Skadekontrollen (ett mönster sjunkbomber en replik, provdjupet efteråt): som efter radion. `skytt.py nej|ja
  jagad,jagad-kort 0-7 240` (16 spel): nej-boten `damage` 132 ⇒ 87 + 30 `damage.more`, `dc.test_depth` 105 ⇒ 80; ja-boten
  15 ⇒ 10 + 2, 12 ⇒ 9; utfallen oförändrade.
- Helikopterns dopp (larm bara första gången och vid ändring, annars en kort rutinrad): som efter radion. Kuba 0–7 (ja):
  56 dopp, alla larm ⇒ 9 larm och 47 korta; världen (`varldsorakel.py båtar=3 timmar=6 frön=1-3 bot=ja`): 98 larm ⇒ 17
  och 74 korta. Stampvinkeln: ingen ändring av nivåerna (1 av 233 slammer hörs av en lyssnande jagare).
- Baslinjen är inte sparad här: T1 sparar den efter H1 (kuba-kort ja rapporterad 3 ⇒ 5 är den enda flyttningen).

**Världspatrullen (2026-12-17, `karibien`, M3, `varld.py 24`, frön 1–8, 24 h speltid):**

| bot | utfall efter 24 h | uppgifter givna | avgjorda | sänkta | beredskapen median 3 / 12 / 24 h (högst) | patruller högst | första kontakt (median) |
|---|---|---|---|---|---|---|---|
| passiv | pågår 8 | 1 | – | 0 | 0,0 / 0,0 / 0,0 (0,9) | 1 | 120 min |
| ja | pågår 8 | 24 | a missad 14, f missad 7, s missad 2 | 0 | 0,4 / 0,5 / 0,9 (3,5) | 3 | 97 min |
| verktyg | pågår 5, förlorad 3 | 24 | a sänkt 1, missad 14; f fotograferad 1, missad 3; s missad 4 | 1 (12 000 t) | 0,2 / 0,9 / 0,7 (3,5) | 3 | 184 min |

Beredskapen med ja-boten stiger ~0,2 per timme de första tre timmarna (jägarna och flyget som får oss), ligger sedan
kring 0,5 och når över 1,5 (stabens "ökad") i 4 av 8 spel under dygnet; med verktygsboten (som går på periskopdjup var
5:e min och anfaller) är medianen 1–1,8 mellan timme 4 och 11. Tecknen över alla 8 spel: ja 30 sedd och 17 flyg,
verktyg 28 sedd, 27 flyg, 2 pejlade och 1 sänkt. Den första mätningen (rutterna var 5–14 h, patrullen pingade alltid,
räckvidden 15 nm): passiva boten förlorad 3 av 8 och ja-boten 2 av 8 (patrulljagaren hittade båten på 80 m), staben gav
15 uppgifter på 8 dygn. Utan spärren en gång i timmen för "sedd" drev beredskapen till taket på tre timmar (ja frö 1)
och båten sänktes.

Jämfört med krigspatrullen (`krig.py`, samma frön; krig: 14 h, krig-kort: 140 min): krig passiv tiden ute 8 (alla
uppgifter missade), ja hemma 6 och förlorad 2, verktyg hemma 7 och förlorad 1, ingen sänkt konvoj (a missad 8 av 8
för alla botar); krig-kort verktyg 1 sänkt av 8. Botarna kan inte anfalla en konvoj (de anfaller bara med
`anfall` när plottet satt ihop konvojen och skjuter på god lösning inom 3 nm), så sänkningarna säger inget om
världen mot scenarierna: det gör bara en människa. Sparad efter 6 h (`varld.py spara`, frö 3, verktyg): 2,6 MB JSON,
samma 500 rapporter de följande 6 h; mest båtens kunskap (bäringarna i plottets spår 0,9 MB, djupprofilens och
vattenfallets märken 1 MB), som inte gallras efter TMA-fönstret. Bäringarna gallras nu till den senaste timmen per spår
(2026-12-17, `ContactTrack.prune`): frö 1, ja, 6 h 4 157 ⇒ 1 832 bäringar och 2 380 ⇒ 1 516 kB, 24 h 9 910 ⇒ 2 696 och 6 056 ⇒ 3 102 kB.
`gallring_ab.py` med och utan gallring: samma rapporter och vyer i karibien frö 1 och 3 (6 h), konvoj frö 1 (4 h),
krig frö 1 (2,5 h) och 2 (6 h), krig-kort frö 1.

**Riktmärket, utgångsläget (2026-12-17, M3b 3.14a, `varld.py riktmärke`):** något värt kaptenens uppmärksamhet är
en ny kontakt (första rapporten som nämner en ny beteckning), ett telegram från staben (`radio.message`) eller ett
förslag som inte är rutin (initiativen efter tystnad och skötseln efter klockan, `ROUTINE_SUGGESTIONS`) och inte
samma förslag igen (inom 30 min, eller utan att något annat räknats sedan: tjatet när ingen svarar). Händelser inom en
minut är samma stund. Luckorna mellan stunderna i speltid, från överlämnandet till spelets slut, alla frön ihop;
"vägd" är luckan en slumpvis sekund av speltiden ligger i (median), som täta stunder i en strid inte drar ned.
Frön 1–8; karibien 24 h, krig 14 h (eller till hemma/förlorad) som jämförelse, samma botar.

| scenario, bot | lucka median | p90 | speltid i luckor > 30 min | vägd median | stunder/h | per dygn: kontakter / telegram / förslag |
|---|---|---|---|---|---|---|
| karibien passiv | 17 min | 134 min | 92 % | 669 min | 0,7 | 8 / 0 / 14 |
| karibien ja | 7 min | 58 min | 74 % | 83 min | 2,3 | 19 / 4 / 57 |
| karibien verktyg | 6 min | 45 min | 68 % | 76 min | 2,9 | 22 / 6 / 71 |
| krig passiv | 5 min | 188 min | 90 % | 290 min | 1,1 | 10 / 0 / 23 |
| krig ja | 6 min | 35 min | 52 % | 32 min | 4,7 | 32 / 6 / 121 |
| krig verktyg | 5 min | 24 min | 46 % | 25 min | 5,3 | 38 / 5 / 124 |

Medianen av luckorna är redan under 20 min överallt, för att stunderna kommer i klungor (en kontakt drar med sig
plottets, sonarns och vakthavandes förslag, en jakt ett förslag i minuten): den säger inte hur tomt det är. Det gör
andelen speltid i långa luckor och den vägda medianen: i världspatrullen står ja-boten tre fjärdedelar av dygnet i
luckor över en halvtimme och den typiska sekunden i en lucka på 1½ timme, mot hälften och en halvtimme i krig. Den
passiva boten (djupt, ingen antenn) får inga telegram alls, och frö 2 hör ingenting på hela dygnet. Spridningen
mellan fröna är stor (ja: vägd 47–481 min; verktyg 11–768 min, där de korta är spel som slutade med att båten
förlorades). Det är de två måtten 3.8–3.13 ska flytta.

**Målet** (ändrat 2026-12-17 efter utgångsläget): dötiden. För ja- och verktygsboten högst 30 % av speltiden i luckor
över 30 min och väntan från ett slumpvis ögonblick (vägd median) högst 20–30 min. Den passiva boten (djupt, ingen
antenn) redovisas men är inget mål. Medianen av luckorna är inget mål längre (den låg under 20 min redan från början). Efter
3.8–3.13 (3.14, nedan): ja 62 % och 49 min, verktyg 80 % och 135 min; målet är inte nått, och det som står i vägen
är jakten. **Ändrat 2026-12-19** (kaptenen: "att vara jagad är inte dötid"): tiden då fienden har oss
(`Knowledge.hunted`, minut för minut) räknas inte i luckorna, en jakt bryter en lucka som en stund, och den jagade tiden
står på en egen rad (andelen av speltiden) med riktmärket som det var före som jämförelse. Med det och jakten som går
att undkomma (2026-12-20, nedan) är målet nått: ja 25 % och 21 min, verktyg 17 % och 14 min (16 frön, Actions).

**3.8, staben ger bara det du hinner (2026-12-18, `varld.py 24`, frön 1–8, 24 h), före ⇒ efter:**

| bot | luckor > 30 min | vägd median | lucka median / p90 | per dygn: kontakter / telegram / förslag | uppgifter givna (underrättelser) | utfall |
|---|---|---|---|---|---|---|
| passiv | 92 ⇒ 92 % | 669 ⇒ 669 min | 17 / 134 ⇒ 17 / 134 min | 8 / 0 / 14 ⇒ 8 / 0 / 14 | 1 ⇒ 2 (97, inga mottagna) | pågår 8 ⇒ 8 |
| ja | 74 ⇒ 73 % | 83 ⇒ 70 min | 7 / 58 ⇒ 8 / 61 min | 19 / 4 / 57 ⇒ 22 / 7 / 53 | 24 ⇒ 21 (71) | pågår 8 ⇒ 7, förlorad 0 ⇒ 1 |
| verktyg | 68 ⇒ 75 % | 76 ⇒ 119 min | 6 / 45 ⇒ 6 / 44 min | 22 / 6 / 71 ⇒ 21 / 5 / 55 | 24 ⇒ 18 (77) | förlorad 3 ⇒ 2, sänkta 1 ⇒ 0 |

Telegrammen med ja-boten blev nästan dubbelt så många (underrättelserna), men de kommer vid sambandstillfällena
tillsammans med det andra där och flyttar dötiden lite. Verktygsboten går inte upp till tillfällena medan den anfaller
(frö 2: 7 av 8 tillfällen de första 12 timmarna missade), så underrättelserna står i kön; att den blev sämre är spridningen mellan spelen
(en sänkning och en jakt mindre ger färre förslag, och ett förlorat spel blir ett längre). Uppgifterna missas som förut
(ja 13 a och 5 f missade), för att botarna inte kan föra ett anfall. Staben räknar från sin bild av vårt läge, och
botarna sänder ingen rapport: deras telegram säger "om ert läge kl 06.30" hela dygnet. Målet är långt borta; 3.9–3.13
ska bära det.

**3.8 rättad (2026-12-18): en uppgift som inte nått båten avgörs inte mot sanningen** (`varld.py 24`, frön 1–8, 24 h),
före ⇒ efter:

| bot | luckor > 30 min | vägd median | lucka median / p90 | per dygn: kontakter / telegram / förslag | uppgifter givna (underrättelser) | utfall |
|---|---|---|---|---|---|---|
| passiv | 92 ⇒ 92 % | 669 ⇒ 669 min | 17 / 134 ⇒ 17 / 134 min | 8 / 0 / 14 ⇒ 8 / 0 / 14 | 2 ⇒ 7 (97 ⇒ 97, inga mottagna) | pågår 8 ⇒ 8 |
| ja | 73 ⇒ 71 % | 70 ⇒ 68 min | 8 / 61 ⇒ 7 / 55 min | 22 / 7 / 53 ⇒ 20 / 7 / 61 | 21 ⇒ 24 (71 ⇒ 60) | pågår 7 ⇒ 6, förlorad 1 ⇒ 2 |
| verktyg | 75 ⇒ 73 % | 119 ⇒ 99 min | 6 / 44 ⇒ 6 / 43 min | 21 / 5 / 55 ⇒ 22 / 5 / 60 | 18 ⇒ 21 (77 ⇒ 73) | pågår 6 ⇒ 5, förlorad 2 ⇒ 3 |

Förut valde staben om och drog tillbaka samma uppgift var 10:e s inom förberedelsen (konvojen förbi båtens sanna
läge, inte stabens bild) och sände sedan ingenting vid tillfället. Nu blir fler uppgifter givna och färre
underrättelser; dötiden flyttar sig lite, inom spridningen. Målet är kvar långt borta.

**3.9, havet är aldrig tyst (2026-12-18, `varld.py 24`, frön 1–8, 24 h; frön 1–16 med `riktmärke`), före ⇒ efter:**

| bot | luckor > 30 min | vägd median | lucka median / p90 | per dygn: kontakter / telegram / förslag | utfall |
|---|---|---|---|---|---|
| passiv | 92 ⇒ 93 % | 669 ⇒ 975 min | 17 / 134 ⇒ 13 / 98 min | 8 / 0 / 14 ⇒ 9 / 0 / 15 | pågår 8 ⇒ 8 |
| ja | 71 ⇒ 73 % | 68 ⇒ 90 min | 7 / 55 ⇒ 7 / 61 min | 20 / 7 / 61 ⇒ 22 / 6 / 56 | pågår 6 ⇒ 6, förlorad 2 ⇒ 2 |
| verktyg | 73 ⇒ 60 % | 99 ⇒ 42 min | 6 / 43 ⇒ 6 / 32 min | 22 / 5 / 60 ⇒ 34 / 9 / 73 | pågår 5 ⇒ 5, förlorad 3 ⇒ 3 |
| ja, 16 frön | 69 ⇒ 72 % | 63 ⇒ 80 min | 7 / 49 ⇒ 7 / 55 min | 20 / 8 / 65 ⇒ 24 / 8 / 62 | förlorad 4 ⇒ 3 |
| verktyg, 16 frön | 72 ⇒ 63 % | 86 ⇒ 55 min | 6 / 44 ⇒ 6 / 33 min | 21 / 7 / 66 ⇒ 34 / 9 / 70 | förlorad 6 ⇒ 7 |

Fiskelägena (fyra, efter kalendern) och sju leder ger 10–20 handelsfartyg och 5–10 fiskebåtar i området dygnet runt
(förut 3–7 handelsfartyg som aldrig togs bort, och inga fiskebåtar). Verktygsboten, som går på periskopdjup var 5:e
min och tittar, ser dem: nya kontakter 21 ⇒ 34 per dygn, dötiden 72 ⇒ 63 % och vägd 86 ⇒ 55 min (16 frön). Ja-boten
märker nästan ingenting (kontakter 20 ⇒ 24): i sjögång 4 hörs ett handelsfartyg i 12 kn bara ~2–3 nm från oss på 80 m
och ~3,5 nm på periskopdjup, en trålande fiskebåt ~0,5 nm (havsbruset, kalibreringen orörd), och ja-boten ligger
djupt, ofta i 13 kn efter en jakt. Att ja blev sämre är spridningen (en mätning med tre fiskelägen i stället för fyra, utan mittgrundet, gav ja
60 % och 48 min, verktyg 70 % och 71 min). Det civila havet syns alltså först när båten kommer upp: sambandstiderna (3.10)
tar upp henne på fasta tider, och då ska det finnas något där. Målet (30 %, 20–30 min) är kvar långt borta för ja-boten.

Lasten (`varld_last.py 8 120 10 1 10` och `8 360`, 8 båtar i tid 10, frö 1), före ⇒ efter: 2 h 1,25 (vyerna 0,74) ⇒ 1,78
(0,77) ms per båt och spelsekund, 10 ⇒ 14 % av en kärna, 41 ⇒ 55 fartyg, minne 85 ⇒ 83 MB, sparfil 6,4 ⇒ 7,6 MB;
6 h 1,99 (1,20) ⇒ 2,43 (1,23) ms, 16 ⇒ 20 %, 69 ⇒ 74 fartyg (förut växte de med handelsfartygen
som aldrig togs bort, nu med fiskebåtarna och fler leder), minne 123 ⇒ 111 MB, sparfil 12,1 ⇒ 13,3 MB. Havet kostar dubbelt (0,5 ⇒ 1,0 ms), vyerna desamma; målet 8 båtar per område i tid 10 håller.

**3.9 rättad (2026-12-18): fiskebåtarna hemma ligger förtöjda** (`varld.py 24`, frön 1–8, 24 h; `riktmärke` 16 frön),
före ⇒ efter. Förut styrde en fiskebåt som kommit hem mot hamnen i 7–9 kn tills ingen båt var inom 15 nm: de som kom
hem samlades i samma punkt och körde i cirklar där, och flottan växte för varje ny resa medan en båt patrullerade nära
kustbankens hamn (6 nm söder om kanten; båten fast på (30, 6) i 48 h: frö 1 8 ⇒ 25, frö 2 15 ⇒ 23 fiskebåtar). Nu
saktar de in inom 1 nm, ligger förtöjda och stilla, och fler än två vid samma hamn ⇒ den som kom först går in
(`PORT_MAX`); samma prov 7–19 och 9–18, upp och ned med dygnet, högst två förtöjda per hamn.

| bot | luckor > 30 min | vägd median | lucka median / p90 | per dygn: kontakter / telegram / förslag | utfall |
|---|---|---|---|---|---|
| passiv | 93 ⇒ 94 % | 975 ⇒ 975 min | 13 / 98 ⇒ 13 / 97 min | 9 / 0 / 15 ⇒ 9 / 0 / 14 | pågår 8 ⇒ 8 |
| ja | 73 ⇒ 73 % | 90 ⇒ 88 min | 7 / 61 ⇒ 6 / 52 min | 22 / 6 / 56 ⇒ 21 / 7 / 59 | förlorad 2 ⇒ 3 |
| verktyg | 60 ⇒ 69 % | 42 ⇒ 78 min | 6 / 32 ⇒ 7 / 44 min | 34 / 9 / 73 ⇒ 26 / 7 / 57 | förlorad 3 ⇒ 2 |
| ja, 16 frön | 72 ⇒ 73 % | 80 ⇒ 80 min | 7 / 55 ⇒ 6 / 53 min | 24 / 8 / 62 ⇒ 22 / 7 / 61 | förlorad 3 ⇒ 4 |
| verktyg, 16 frön | 63 ⇒ 68 % | 55 ⇒ 74 min | 6 / 33 ⇒ 6 / 42 min | 34 / 9 / 70 ⇒ 29 / 7 / 63 | förlorad 7 ⇒ 6 |

En del av vad 3.9 gav verktygsboten var felet: fiskebåtar som cirklade vid hamnen och nya som kom dit, sedda i
periskopet som nya kontakter (34 ⇒ 29 per dygn, 16 frön). Det som är kvar av 3.9 för verktygsboten mot före 3.9:
luckor över 30 min 72 ⇒ 68 %, vägd 86 ⇒ 74 min, kontakter 21 ⇒ 29. Ett spel mindre förlorat (frö 7 lever hela dygnet
i stället för 7 h) drar också åt det tommare hållet. Ja-boten är oförändrad. Lasten efter ett helt dygn (`varld_last.py 8 1440 10 1 10`, 8 båtar
i tid 10, frö 1; förut mätt bara 2 och 6 h): 4,05 ms per båt och spelsekund (vyerna 2,43), 32 % av en kärna, minne
178 MB, sparfil 25 MB, 124 fartyg (59 AI); inom målet (256 MB, 100 %), men fartygen och vyerna växer över dygnet
(6 h: 74 fartyg, vyerna 1,23 ms) och bör följas.

**3.10, sambandstiderna (2026-12-19, i GitHub Actions: `matning_ci.py riktmärke 24 ja,verktyg 1-16`), före (commit
1232335, ovan) ⇒ efter.** Staben väntar en lägesrapport var 6:e timme; radiomannen förvarnar, föreslår rundblick,
den korta rapporten (22 s, pejlas i 80 %) och att lämna platsen; fienden som pejlat oss vid två sambandstider i rad
skickar flyget dit före nästa. Inom parentes den del av speltiden i långa luckor då fienden hade oss (`jagade`, ny).

| bot | luckor > 30 min | vägd median | lucka median / p90 | per dygn: kontakter / telegram / förslag | utfall |
|---|---|---|---|---|---|
| ja, 8 frön (utan rundblick) | 73 ⇒ 75 % (65) | 88 ⇒ 96 min | 6 / 52 ⇒ 7 / 59 min | 21 / 7 / 59 ⇒ 24 / 7 / 58 | förlorad 3 ⇒ 5 |
| ja, 8 frön | 73 ⇒ 69 % (53) | 88 ⇒ 67 min | 6 / 52 ⇒ 6 / 49 min | 21 / 7 / 59 ⇒ 26 / 10 / 74 | förlorad 3 ⇒ 5 |
| verktyg, 8 frön | 69 ⇒ 72 % (65) | 78 ⇒ 105 min | 7 / 44 ⇒ 7 / 42 min | 26 / 7 / 57 ⇒ 28 / 9 / 52 | förlorad 2 ⇒ 3 |
| ja, 16 frön | 73 ⇒ 75 % (60) | 80 ⇒ 80 min | 6 / 53 ⇒ 7 / 61 min | 22 / 7 / 61 ⇒ 22 / 7 / 60 | förlorad 4 ⇒ 7 |
| verktyg, 16 frön | 68 ⇒ 72 % (65) | 74 ⇒ 127 min | 6 / 42 ⇒ 6 / 40 min | 29 / 7 / 63 ⇒ 27 / 8 / 59 | förlorad 6 ⇒ 8 |

Ja-boten sänder nu (förut ingen rapport alls): frön 1–8 lokalt (`varld.py 24 ja 8`, samma som i Actions) 12 rapporter,
10 pejlade, 10 jaktgrupper, flyget vid sambandstiden en gång (fienden lärde sig rytmen i ett spel). Dötiden flyttar
inte: 60–65 % av speltiden ligger i långa luckor medan fienden har oss (pingar och jakttecken inom 5 min,
`Knowledge.hunted`), och en jakt ger inga nya kontakter eller förslag som räknas. Rundblicken före rapporten gav ja-boten
fler kontakter på 8 frön (24 ⇒ 26 per dygn, 75 ⇒ 69 %), men över 16 frön är det inom spridningen; verktygsboten tittar
redan var 4:e min. Fler förlorade spel är rapporternas pris (botarna sänder vid varje sambandstid och går i 4–8 kn
därifrån). Målet (30 %, 20–30 min) är kvar långt borta: det som står i vägen är jakten, som 3.11 tar upp.

**3.10 rättad (2026-12-19, i Actions: `matning_ci.py riktmärke 24 ja,verktyg 1-16 namn=3-10-ratt`), 3.10 ⇒ rättat.**
Periskopet uppe räknas som rundblicken, och den korta lägesrapporten släcker inte spaningens rapport (hela rapporten
föreslås vid sambandstiden när spaningen har en lösning). Ja: luckor > 30 min 75 ⇒ 78 % (jagade 60 ⇒ 67 %), vägd
80 ⇒ 124 min, per dygn kontakter / telegram / förslag 22 / 7 / 60 ⇒ 21 / 6 / 51, förlorad 7 ⇒ 4 (frön 1, 8, 10 klarar
nu dygnet, och den längre speltiden är mest jakt). Verktyg oförändrad: 72 % (65), 127 min, förlorad 8.

**3.11, fienden söker (2026-12-19, i Actions: `matning_ci.py riktmärke 24 ja,verktyg`), 3.10 rättad (`3-10-ratt`) ⇒
3.11.** Jaktgruppen efter en pejling eller en sänkning söker i en växande ring kring fiendens bild av platsen och ger
upp efter beredskapens tid; sonar släpper en jakt när pingarna blivit svaga (tre i rad). Fyra mätningar på 8 frön och
slutmätningen på 16; inom parentes den del av speltiden i långa luckor då fienden hade oss.

| variant | bot | luckor > 30 min | vägd median | förlorade |
|---|---|---|---|---|
| ringen, jagaren in 12 kn fortare efter 20 min (8 frön, `3-11-b`) | ja / verktyg | 54 (38) / 56 (48) % | 37 / 38 min | 7 / 8 av 8 |
| samma, efter 45 min (`3-11-d`) | ja / verktyg | 66 (51) / 70 (64) % | 60 / 74 min | 7 / 4 av 8 |
| ringen, jagaren som förut (`3-11-c`) | ja / verktyg | 76 (65) / 77 (71) % | 109 / 116 min | 3 / 3 av 8 |
| **ringen, jagaren som förut, 16 frön (`3-11-slut`)** | ja | 78 (67) ⇒ **69 (54) %** | 124 ⇒ **66 min** | 4 ⇒ 9 |
| | verktyg | 72 (65) ⇒ **70 (64) %** | 127 ⇒ **85 min** | 8 ⇒ 10 |

Slutmätningen, lucka median / p90 och per dygn kontakter / telegram / förslag: ja 7 / 61 ⇒ 6 / 43 min, 21 / 6 / 51 ⇒
23 / 10 / 72; verktyg 6 / 40 ⇒ 6 / 42 min, 27 / 8 / 59 ⇒ 26 / 7 / 65 (`3-11-a`, en första variant med jagaren in
12 kn fortare genast: ja 66 %, 65 min, verktyg 55 %, 36 min, 15 av 16 förlorade). Det som håller båten jagad är sällan
jaktgruppen: lokalt (frön 3, 4, 9, 12 h, `ja`) var 250–350 av 720 min en patrulljagare i anfall som följde båten i
15 kn på 0,3–0,5 nm medan ja-boten gick 13–15 kn på 260–280 m, strax utanför dödzonen (0,4 nm) och aldrig ikapp, och
upp till 300 min (frö 5) en eskort 10–20 nm bort som pingade var 16–19 s och som sonar räknade som att den hade oss
(det är det som rättats). Att låta jagaren gå in fortare (`DestroyerAI.overtake_kn`) bryter låsningen men dödar
botarna, som inte gör något åt den; den är av (`campaign.OVERTAKE_KN = None`). Fler förlorade också utan den (4 ⇒ 9
för ja): båten som inte längre tror sig jagad går upp och sänder, och ringen hittar den; på 8 frön var det 3 mot 3.

**3.11 rättad (2026-12-19, i Actions, `3-11-slut` ⇒ `3-11-ratt`, 16 frön).** Sonar släpper en jakt efter tre svaga
pingar i rad bara om pingarna aldrig varit säkert nära (ett skikt över gränsen); annars är de svaga pingarna jakttecken
och jakten är över efter 30 min utan en nära ping (`HUNT_FAR_SURE_S`). Lokalt (frön 1–8, 12 h, ja, med 3.11) slutade
32 jakter på regeln; hälften började på gränsen (135–137 dB mottaget), resten hade varit närmare (140–164 dB), och de
flesta slutade på pingar strax under gränsen (134–135 dB). Patrullbåten i sundet-in (frö 0) gick 0,5–1 nm bort i över
15 min med pingar på 124 dB under skiktet medan den sökte; med 3 och 15 min skilde fingeravtrycket där, med 30 min är
det som före 3.11 i alla scenarier.

**3.12, andra ubåtar i området (2026-12-19, i Actions: `matning_ci.py riktmärke 24 ja,verktyg`), 3.11 rättad
(`3-11-ratt`) ⇒ 3.12.** B-36 och den amerikanska jaktubåten efter kalendern, B-36 som hålls nere av patrullerande
jagare (`sim/subpatrol.py`). Raden "ubåtar" i `varld.py`: hur många som gått in, hur många sonar gett en beteckning,
jaktubåtens följningar, brott och skott, B-36 nerhållen.

| variant | bot | luckor > 30 min | vägd median | förlorade |
|---|---|---|---|---|
| jaktubåten skjuter i krig vid stark beredskap (8 frön, `3-12-a`; före: `3-11-ratt` på samma frön) | ja / verktyg | 68 ⇒ 71 / 73 ⇒ 68 % | 57 ⇒ 81 / 103 ⇒ 68 min | 3 ⇒ 4 / 4 ⇒ 6 av 8 |
| skjuter i krig först när vi sänkt något (8 frön, `3-12-b`) | ja / verktyg | 72 / 69 % | 80 / 78 min | 3 / 5 av 8 |
| samma, 16 frön (`3-12-slut`; jaktubåten räknades i starten) | ja / verktyg | 62 (43) / 66 (57) % | 51 / 56 min | 8 / 11 |
| **samma, starten som före 3.12, 16 frön (`3-12-slut2`)** | ja | 67 (46) ⇒ **61 (41) %** | 54 ⇒ **50 min** | 10 ⇒ 8 |
| | verktyg | 69 (62) ⇒ **64 (55) %** | 73 ⇒ **52 min** | 10 ⇒ 12 |

Slutmätningen, lucka median / p90 och per dygn kontakter / telegram / förslag: ja 6 / 44 ⇒ 6 / 40 min, 25 / 10 / 79 ⇒
29 / 15 / 83; verktyg 6 / 38 ⇒ 6 / 34 min, 28 / 8 / 71 ⇒ 32 / 12 / 82. Ubåtarna över 16 spel per bot: 54 och 49 gick
in, sonar gav B-36 en beteckning 1 och 1 gång och jaktubåten 2 och 0 gånger; jaktubåten följde ja-boten 9 gånger
(verktyg 5) och bröt 7 (5); B-36 hölls nere 25 och 12 gånger (0–7 per spel). Starten: `_clear_start` håller båten
12 nm från fiendens fartyg, och jaktubåten räknades bland dem, så båten började på ett annat ställe i några frön (frö 2
in bland jagarna: `test_sambandstider` föll); nu räknas den inte, och starten är som före 3.12 (det som skiljer i
början är sonarns slump, som drar för varje kontakt i världen). Det som når kaptenen är mest stabens
telegram (B-36 har gått in, B-36 hålls nere: telegrammen 10 ⇒ 14 per dygn för ja) och jagarna som pingar på B-36 i
fjärran; ubåtarna själva hörs nästan aldrig (sjögång 4: B-36 som snorklar ~2 nm på 80 m, ~3,5 nm på periskopdjup,
jaktubåten i 5 kn ~0,6 nm, i 12 kn ~2 nm), och så ska det vara. I den första varianten sköt jaktubåten när beredskapen
var stark (stabens "stark", ≥ 3) och sänkte ja frö 8 och verktyg frö 4 med ett skott vardera efter 19,5 h, utan att
sonar någonsin haft den: beredskapen stiger av pejlingar och jakter, som inte är något angrepp, så nu skjuter den i
krig först när vi sänkt ett fartyg i området (och alltid när den hört oss skjuta). Botarna sänker sällan något, och i
slutmätningen sköt den aldrig. Förlusterna i övrigt är spridningen (samma frön förlorade av samma skäl som efter
3.11, `docs/TODO.md`; förlorade ja + verktyg 20 ⇒ 20, andra frön). Fingeravtrycket skiljer bara i karibien; `kontroll.py` som baslinjen (karibien undantagen).

**3.12 rättad (2026-12-19, i Actions, `3-12-slut2` ⇒ `3-12-ratt`, 16 frön).** Jagaren som håller B-36 nere har inte
oss på datumet på B-36 (`DestroyerAI.held_datum`, `World._hunting_us`; förut släpptes nedhållningen med skarpa regler
och beredskapen steg när en båt var inom 3 nm från B-36), och staben får veta nedhållningen efter 10 min
(`HELD_NEWS_S`). Ja: i luckor > 30 min 61 (41) ⇒ 64 (45) %, vägd 50 ⇒ 56 min, telegram per dygn 15 ⇒ 13, förlorade
8 ⇒ 8, B-36 nerhållen 25 ⇒ 19; bara frön 13 och 14 skiljer (13 förlorad, 14 inte). Verktyg oförändrat (64 (55) %,
52 min, förlorade 12, nerhållen 12). Fingeravtrycket oförändrat; `kontroll.py` som baslinjen.

| bot | luckor > 30 min | vägd median | lucka median / p90 | per dygn kontakter / telegram / förslag | förlorade |
|---|---|---|---|---|---|
| ja | 69 (54) ⇒ **67 (46) %** | 66 ⇒ **54 min** | 6 / 43 ⇒ 6 / 44 min | 23 / 10 / 72 ⇒ 25 / 10 / 79 | 9 ⇒ 10 |
| verktyg | 70 (64) ⇒ **69 (62) %** | 85 ⇒ **73 min** | 6 / 42 ⇒ 6 / 38 min | 26 / 7 / 65 ⇒ 28 / 8 / 71 | 10 ⇒ 10 |
Målet (30 %, 20–30 min) är kvar: ja-boten närmar sig (66 min), och det som står i vägen är fortfarande jakten som
inte ger något nytt att räkna. De gamla scenarierna: fingeravtrycket skiljer bara i sundet-in (sonars ändring),
`kontroll.py` som baslinjen.

**3.13, krisens kalender (2026-12-19, i Actions: `matning_ci.py riktmärke 24 ja,verktyg 1-16`).** Före: 3.12 rättad
med rättningen av världens avgångar (`3-13-fore`, commit 8ba1eee: en ny avgång föll bort i 15 % av fallen när
sidledsspridningen la starten utanför området; `3-12-ratt` ⇒ `3-13-fore` ja 64 ⇒ 62 %, 56 ⇒ 51 min, verktyg 64 ⇒ 63 %,
52 ⇒ 50 min). Efter: krisens kalender (`area.Crisis`: blockadlinjen med två jagare, fartygen vänder, beredskapen höjs,
huvudstyrkan, linjen flyttas) och den sovjetiska leden mot Kuba (0,5 fartyg i timmen tills ordern). Raden "krisen" i
`varld.py`: händelserna, fraktfartygen som vände på order, linjens jagare som sonar gett en beteckning och krisens
telegram som radion tagit emot.

| variant | bot | luckor > 30 min | vägd median | förlorade |
|---|---|---|---|---|
| beredskapen höjs till 1,5 (8 frön, `3-13-a`; före: `3-13-fore` frön 1–8) | ja / verktyg | 71 ⇒ 62 / 63 ⇒ 80 % | 75 ⇒ 49 / 53 ⇒ 135 min | 3 ⇒ 5 / 5 ⇒ 3 av 8 |
| beredskapen höjs till 1,0 (8 frön, `3-13-b`) | ja / verktyg | 61 / 80 % | 48 / 135 min | 5 / 3 av 8 |
| till 1,0, 16 frön (`3-13-slut-b`) | ja / verktyg | 64 (48) / 73 (67) % | 52 / 103 min | 11 / 8 |
| **till 1,5, 16 frön (`3-13-slut`)** | ja | 62 (44) ⇒ **64 (48) %** | 51 ⇒ **53 min** | 8 ⇒ 12 |
| | verktyg | 63 (50) ⇒ **72 (66) %** | 50 ⇒ **89 min** | 11 ⇒ 8 |

Slutmätningen, lucka median / p90 och per dygn kontakter / telegram / förslag: ja 7 / 37 ⇒ 7 / 45 min, 30 / 13 / 84 ⇒
29 / 15 / 80; verktyg 6 / 34 ⇒ 6 / 52 min, 33 / 14 / 82 ⇒ 27 / 10 / 57. Krisen över 16 spel per bot: 46 och 53
händelser, 18 och 26 fraktfartyg vände på Moskvas order, sonar gav linjens jagare en beteckning 12 och 16 gånger, och
radion tog emot 21 och 14 av krisens telegram (botarna missar sambandstillfällena under jakt). Dötiden flyttade sig inte
mot målet: krisens telegram är 1–2 per dygn och kommer vid sambandstillfällena med det andra, och det som står i vägen
är jakten (jagade 48 % och 66 % av speltiden). Golvet i beredskapen avgör inte det (1,0 och 1,5 ger samma inom
spridningen; på frön 1–8 tecken för tecken samma för verktyg): det är områdets patrulljagare (`PD`) som jagar i
timmar, lokalt verktyg frö 11 1 379 av 1 440 min jagad, mest av patrullerna, några timmar av linjens jagare. Fler
överlevande spel för verktyg (5 ⇒ 8) ger fler långa jakter, för ja tvärtom; spridningen mellan fröna är större än
skillnaden. Golvet 1,5 är kvar, för att höjningen ska märkas (en andra patrull som pingar, stabens "ökad"). De gamla
scenarierna: fingeravtrycket skiljer bara i karibien (krigspatrullen har ingen kris; Radio Moskva följer dagen bara
efter midnatt), `kontroll.py` som baslinjen (karibien undantagen).

**3.14, riktmärket efter M3b (2026-12-19–20, i Actions: `matning_ci.py 24 passiv,ja,verktyg 8 namn=3-14-botar` och
`matning_ci.py riktmärke 14 passiv,ja,verktyg 8 scenario=krig namn=3-14-krig`, commit 589c9fc).** Utgångsläget
(3.14a, 2026-12-17, på Macen) ⇒ efter 3.8–3.13, frön 1–8, karibien 24 h och krig 14 h (eller till hemma/förlorad);
inom parentes den del av speltiden i långa luckor då fienden hade oss (utgångsläget mätte det inte). Frön 1–8 för ja
och verktyg är tecken för tecken samma som i 3.13:s slutmätning (`3-13-slut`, 16 frön).

| scenario, bot | lucka median | p90 | speltid i luckor > 30 min | vägd median | stunder/h | per dygn: kontakter / telegram / förslag |
|---|---|---|---|---|---|---|
| karibien passiv | 17 ⇒ 18 min | 134 ⇒ 262 min | 92 ⇒ 94 % (2) | 669 ⇒ 340 min | 0,7 ⇒ 0,7 | 8 / 0 / 14 ⇒ 8 / 0 / 14 |
| karibien ja | 7 ⇒ 6 min | 58 ⇒ 39 min | 74 ⇒ **62 %** (47) | 83 ⇒ **49 min** | 2,3 ⇒ 3,6 | 19 / 4 / 57 ⇒ 27 / 14 / 88 |
| karibien verktyg | 6 ⇒ 7 min | 45 ⇒ 77 min | 68 ⇒ **80 %** (76) | 76 ⇒ **135 min** | 2,9 ⇒ 2,1 | 22 / 6 / 71 ⇒ 23 / 6 / 44 |
| krig passiv | 5 ⇒ 5 min | 188 ⇒ 188 min | 90 ⇒ 90 % (2) | 290 ⇒ 290 min | 1,1 ⇒ 1,1 | 10 / 0 / 23 ⇒ 10 / 0 / 23 |
| krig ja | 6 ⇒ 6 min | 35 ⇒ 34 min | 52 ⇒ 50 % (11) | 32 ⇒ 30 min | 4,7 ⇒ 4,9 | 32 / 6 / 121 ⇒ 33 / 6 / 127 |
| krig verktyg | 5 ⇒ 6 min | 24 ⇒ 27 min | 46 ⇒ 48 % (10) | 25 ⇒ 27 min | 5,3 ⇒ 5,0 | 38 / 5 / 124 ⇒ 36 / 5 / 117 |

Botarna i karibien (`varld.py 24`), utgångsläget (M3, ovan) ⇒ efter:

| bot | utfall efter 24 h | uppgifter givna (underrättelser) | sänkta | rapporter (pejlade) | beredskapen median 3 / 12 / 24 h (högst) | första kontakt (median) |
|---|---|---|---|---|---|---|
| passiv | pågår 8 ⇒ 8 | 1 ⇒ 7 (106, inga mottagna) | 0 ⇒ 0 | 0 ⇒ 0 | 0,0 / 0,0 / 0,0 (0,9) ⇒ 0,0 / 1,5 / 1,5 (1,9; krisens golv från 18.00) | 120 ⇒ 101 min |
| ja | pågår 8 ⇒ pågår 3, förlorad 5 | 24 ⇒ 18 (51) | 0 ⇒ 0 | 0 ⇒ 8 (6) | 0,4 / 0,5 / 0,9 (3,5) ⇒ 1,3 / 2,8 / 3,3 (4,2) | 97 ⇒ 73 min |
| verktyg | pågår 5, förlorad 3 ⇒ samma | 24 ⇒ 13 (79) | 1 ⇒ 0 | 0 ⇒ 8 (6) | ~1–1,8 mitt på dygnet ⇒ 2,0 / 3,8 / 3,8 (4,5) | 184 ⇒ 75 min |

Krig (samma frön): ja hemma 6, förlorad 2 som förut; verktyg hemma 7, förlorad 1 ⇒ hemma 8. Krigspatrullen delar
området och sonar med världen men har ingen kris och inga sambandstider; skillnaden (inom 2 procentenheter och 3 min)
är utgångslägets Mac mot Linux i Actions och det delade som ändrats, orsaken inte utredd längre; `kontroll.py` (krig-kort
16 frön) som baslinjen.

**Målet är inte nått.** Ja-boten har gått från 74 % och 83 min till 62 % och 49 min (dubbelt så många telegram, fler
kontakter och förslag), verktygsboten har gått bakåt till 80 % och 135 min; målet är högst 30 % och 20–30 min. Det som
är tomt:
- **Jakten.** Av de långa luckorna är nästan allt tid då fienden har oss: ja 47 av 62 %, verktyg 76 av 80 %. Utanför
  jakten ligger 15 (ja) och 4 (verktyg) procentenheter av speltiden i långa luckor. Per frö är verktyg jagad 64–84 %
  av speltiden i 6 av 8 spel (frö 3 förlorades efter 2,7 h utan jakt), ja 16–79 %. Det är områdets patrulljagare, som
  efter 3.11 följer båten i timmar utan att komma ikapp och utan att något nytt hörs, och beredskapen som stiger och
  stannar: median över 3 ("stark") från 10–12 h med båda botarna, mot 0,5–0,9 i utgångsläget. Den stiger av
  rapporterna (var 6:e timme, 6 av 8 pejlade), sedd i periskopet (verktyg 81 gånger, flyg 58) och krisens golv, och
  med den fler patruller som pingar.
- **Natten.** Andelen i långa luckor per klocktimme (start 06.30): ja 00–06 70–90 %, verktyg 93–97 %; dagen 06–09
  44–52 % (överlämnandet, första sambandstiden, krisens händelser 08.00 och 12.00), ja 12–15 38 %. De längsta luckorna
  (ja 376 min frö 7 från 21.40; verktyg 346 min frö 7 från 15.40, 332 min frö 1 från 12.30, 318 min frö 5 från 01.10) är
  jakter efter middag och på natten.
- **Den passiva boten** (ingen mål): 94 %, vägd 340 min (669 förut, fisket och lederna hörs), men nästan ingen jakt
  (2 %); den ligger djupt utan antenn och får inga telegram alls, och frö 2 och 6 hör inget på 17 h.

Förslag (inte byggt, väntar på beslut):
1. **Riktmärket och jakten.** Räknas jakten som dötid? Botarna gör inget under den, men en spelare har något att göra
   (undanmanövrer, skiktet, smygmotorn). Antingen räknas jakttecknen (en nära ping, ett jakttecken) som stunder, eller
   mäts dötiden utanför jakten: då är ja 15 % och verktyg 4 % av speltiden i långa luckor (den vägda medianen utanför
   jakten mäts inte än; en rad i `varld.py`).
2. **Jakten ska gå att undkomma och ta slut.** Patrulljagaren som följer i anfall (3.11: 15 kn på 0,3–0,5 nm i timmar)
   ger upp efter en tid utan att komma närmare eller utan säker kontakt, som jaktgruppens ring (90 min + 60 per steg);
   och beredskapen sjunker mot golvet efter några lugna timmar som i M3 (nu stannar den kring 3,5 hela andra halvan).
3. **En bot som undviker** (mätverktyg, inte spel): går under skiktet på smygmotorn när de har oss och svarar på
   besättningens undanmanöver, så att mätningen visar om jakten går att undkomma; ja- och verktygsboten gör det inte.
4. **Natten.** Staben sänder på fasta tider (långvågens schema, samma för alla båtar) också mellan lägesrapporterna, och
   nattfisket (ut kl 17) syns i lederna där båten är; mätt efter 1–3.

**Förlusterna: jakten går att undkomma (2026-12-20, i Actions: `matning_ci.py 24 ja,verktyg,undvik 1-16`, före
`forlust-fore` på 921b2f5 med det nya riktmärket, efter `forlust-efter2`).** Utredningen (sanningen och botarnas
rapporter, `varld.py` och ett skript i scratchpad med jakterna per jagare och fällningarna): nästan varje förlust var en
områdets patrulljagare (`PD`, någon gång blockadlinjens `BL`) som haft båten i timmar (ja frö 4: PD1 950 min, varav 747 i
anfall) och fällt var 4:e min när den kom ikapp, tills skrovet brast; en träff som stoppade reaktorn eller
framdrivningen gjorde båten långsam och då gick det fort. Besättningens råd var inte felet: maskin föreslår djupt och
fort, sonar byter djup mot laddningarna, radion väntar med att sända nära ett hot och föreslår att lämna platsen efteråt.
Mätboten `undvik` (ja-boten som går under skiktet på smygmotorn i 3 kn när de har oss och säger nej till turbinen)
förlorades i alla 16 spel: en långsam båt under en jagare med kontakt blir bombad tills den brister. Jakten var för hård.
Rättat i jagarna (bara områdets, `campaign.GIVE_UP_S`, `PATTERNS`, `PICKET_REST_S`): 30 min med båten (från första
anfallet) utan att komma in och fälla, eller sex skarpa fällningar, och jagaren bryter och går hem med sin grupp
(blockadlinjens tillbaka till sin plats, en timme); beredskapen sjunker fortare efter 3 lugna timmar (halveringstiden 90
min, `area.READINESS_QUIET_S`). Och ett fel hos maskin, i alla scenarier: snabbstoppade reaktorn igen under uppstarten
föreslogs aldrig omstart igen (ordern `starta reaktorn` stod kvar som bestående; ja frö 10 smög på batteriet i 6 h tills
en eskort hittade den), nu gäller ordern bara medan reaktorn startar eller är i drift
(`EngineeringStation.order_in_force`). En mellanmätning (`forlust-efter`, utan maskins rättelse och med tiden räknad från
jaktens början, så att en jaktgrupp som sökte kring en pejling gav upp efter 30 min): ja förlorad 4, verktyg 3, undvik 12.
Jakterna räknas ur sanningen: tiden då någon jagare har båten (`World._hunting_us`) med uppehåll under 15 min ihop, bara
de där någon kom i anfall. Före ⇒ efter:

| bot | förlorade av 16 | jakter med anfall: undan av avgjorda | undan efter (median) | jagade av speltiden | i luckor > 30 min (utan jakten) | vägd median (utan jakten) | med jakten i luckorna | beredskapen median 3 / 12 / 24 h |
|---|---|---|---|---|---|---|---|---|
| ja | 12 ⇒ **3** | 17 av 29 (59 %) ⇒ 87 av 90 (**97 %**) | 20 ⇒ 48 min | 66 ⇒ 36 % | 15 ⇒ **25 %** | 24 ⇒ **21 min** | 64 ⇒ 44 %, 53 ⇒ 25 min | 1,3 / 2,5 / 3,4 ⇒ 1,3 / 1,8 / 2,9 |
| verktyg | 8 ⇒ **1** | 16 av 24 (67 %) ⇒ 103 av 104 (**99 %**) | 29 ⇒ 56 min | 83 ⇒ 45 % | 5 ⇒ **17 %** | 16 ⇒ **14 min** | 72 ⇒ 36 %, 89 ⇒ 19 min | 2,0 / 3,2 / 3,8 ⇒ 2,0 / 1,6 / 2,3 |
| undvik | 16 ⇒ 13 | 8 av 24 (33 %) ⇒ 30 av 43 (70 %) | 11 ⇒ 48 min | 50 ⇒ 50 % | 19 ⇒ 18 % | 19 ⇒ 18 min | 32 ⇒ 36 %, 16 ⇒ 17 min | 0,9 / 1,5 / – ⇒ 1,2 / 1,9 / – |

Den längsta jakten 1 379 ⇒ 216 (ja) och 197 min (verktyg). Botarna lever längre och gör mer: per dygn telegram ja 15 ⇒
33, verktyg 10 ⇒ 33, förslag 80 ⇒ 131 och 57 ⇒ 145, uppgifter givna 34 ⇒ 83 och 35 ⇒ 82, pejlade 15 ⇒ 33 och 17 ⇒ 41
(fler sambandstider levda). Fler jakter (fler spel lever, och en patrull som gått hem ersätts av en ny som inte vet var
båten är), men korta. Målet för dötiden (högst 30 %, 20–30 min) är nått för båda botarna, utan nattens sändningar
(förslag 4 i 3.14, inte byggt). De förluster som är kvar (ja 3, verktyg 1) är jakter där båten var långsam (på
batteriet efter skador, eller på smygmotorn när en eskort eller blockadlinjens jagare kom) och flera fällde; undvik-botens
13 är misstaget att smyga med jagaren på sig. De gamla
scenarierna: fingeravtrycket oförändrat (jagarna i scenarierna har inga gränser), `kontroll.py` som baslinjen.

Lasten (`varld_last.py 1,2,4,8 120 10 1 10`, `1,8 360` och `2,4 360`, tid 10, frö 1), 3.7 ⇒ 3.14:

| båtar | tid | ms per båt och spelsekund (varav vyerna) | andel av en kärna | minne (topp) | sparfil | fartyg |
|---|---|---|---|---|---|---|
| 1 | 10, 2 h | 1,3 (0,9) ⇒ 1,3 (0,6) | 1,3 % ⇒ 1,3 % | 57 ⇒ 58 MB | 0,8 ⇒ 0,9 MB | 50 |
| 2 | 10, 2 h | 1,8 (0,9) ⇒ 2,2 (0,9) | 3,5 % ⇒ 4,4 % | 61 ⇒ 64 MB | 1,9 ⇒ 3,1 MB | 58 |
| 4 | 10, 2 h | 1,4 (0,9) ⇒ 1,9 (0,9) | 5,5 % ⇒ 7,7 % | 68 ⇒ 72 MB | 3,1 ⇒ 4,8 MB | 68 |
| 8 | 10, 2 h | 1,7 (1,1) ⇒ 1,9 (1,0) | 14 % ⇒ 15 % | 84 ⇒ 92 MB | 6,4 ⇒ 10,1 MB | 41 ⇒ 70 |
| 1 | 10, 6 h | 2,7 (1,4) ⇒ 2,6 (1,3) | 2,7 % ⇒ 2,6 % | 61 ⇒ 62 MB | 1,5 ⇒ 2,0 MB | 68 |
| 2 | 10, 6 h | – ⇒ 3,6 (1,8) | – ⇒ 7,2 % | – ⇒ 73 MB | – ⇒ 5,6 MB | 75 |
| 4 | 10, 6 h | – ⇒ 2,8 (1,5) | – ⇒ 11 % | – ⇒ 89 MB | – ⇒ 8,7 MB | 88 |
| 8 | 10, 6 h | 2,7 (1,7) ⇒ 3,6 (2,0) | 22 % ⇒ 29 % | 105 ⇒ 120 MB | 10,9 ⇒ 17,5 MB | 75 ⇒ 99 |

Havet har fler fartyg (fisket, lederna, krisens linje, ubåtarna, jaktgrupperna: 8 båtar efter 6 h 75 ⇒ 99), och
simuleringen kostar mer (8 båtar efter 6 h 1,0 ⇒ 1,6 ms per båt och spelsekund); vyerna är desamma. 8 båtar i tid 10
efter 6 h är ~30 % av en kärna och 120 MB på Macen (målet från 3.7: ~¼ kärna och ~110 MB), på servern ~¾ kärna
(2,5 gånger långsammare). Det håller inom 256 MB och 100 %, men marginalen till lobbyns rum är mindre; efter 24 h (3.9:
32 %, 178 MB) bör det mätas på servern i M5.6. Sparfilen växer med havet (8 båtar 10,9 ⇒ 17,5 MB efter 6 h).

**Lasten per område (2026-12-17, M3.6, `varld_last.py`):** 1, 2, 4 och 8 båtar i världspatrullen i samma värld
(en process, ett `Game` per båt, ja-boten), med vyerna byggda och packade som servern gör (`net.Seat.push`, högst 4 i
väggsekunden; sjökortet, sonarn och djupprofilen som nummer och tillägg). 10 min uppvärmning, sedan 2 h speltid
(frö 1); de två sista raderna 6 h (frö 1). Andel av en kärna i den tiden (Apple M-serie; servern är långsammare per
kärna). Omräknat samma dag: den första mätningen packade inte djupprofilen som servern gör utan skickade den hel
genom `wire.dumps` (1 båt tid 1: 4,4 ms; 8 båtar tid 10 efter 6 h: 6,8 ms och 54 % av en kärna).

Före ⇒ efter gallringen (M3.7: sonarns, profilens och sjökortets tabeller glömmer, kunskapens bäringar gallras;
mätt igen samma dag, samma frö och längd):

| båtar | tid | ms per båt och spelsekund (varav vyerna) | andel av en kärna | minne (topp) | sparfil |
|---|---|---|---|---|---|
| 1 | 1 | 1,9 (1,6) ⇒ 2,2 (1,8) | 0,2 % ⇒ 0,2 % | 64 ⇒ 57 MB | 0,8 ⇒ 0,8 MB |
| 2 | 1 | 2,8 (2,1) ⇒ 3,1 (2,3) | 0,6 % ⇒ 0,6 % | 86 ⇒ 62 MB | 1,9 ⇒ 1,9 MB |
| 4 | 1 | 2,6 (2,2) ⇒ 3,0 (2,4) | 1,1 % ⇒ 1,2 % | 109 ⇒ 70 MB | 3,0 ⇒ 3,1 MB |
| 8 | 1 | 3,8 (3,1) ⇒ 3,2 (2,5) | 3,0 % ⇒ 2,5 % | 176 ⇒ 88 MB | 6,3 ⇒ 6,4 MB |
| 1 | 10 | 1,3 (0,8) ⇒ 1,3 (0,9) | 1,3 % ⇒ 1,3 % | 59 ⇒ 57 MB | 0,8 ⇒ 0,8 MB |
| 2 | 10 | 1,9 (1,0) ⇒ 1,8 (0,9) | 3,8 % ⇒ 3,5 % | 69 ⇒ 61 MB | 1,9 ⇒ 1,9 MB |
| 4 | 10 | 1,6 (1,0) ⇒ 1,4 (0,9) | 6,2 % ⇒ 5,5 % | 82 ⇒ 68 MB | 3,0 ⇒ 3,1 MB |
| 8 | 10 | 2,0 (1,3) ⇒ 1,7 (1,1) | 16 % ⇒ 14 % | 112 ⇒ 84 MB | 6,3 ⇒ 6,4 MB |
| 1 | 10, 6 h | 2,4 (1,3) ⇒ 2,7 (1,4) | 2,4 % ⇒ 2,7 % | 80 ⇒ 61 MB | 2,3 ⇒ 1,5 MB |
| 8 | 10, 6 h | 3,1 (2,0) ⇒ 2,7 (1,7) | 25 % ⇒ 22 % | 283 ⇒ 105 MB | 10,9 ⇒ 10,9 MB |

Simuleringen är billig och nästan oberoende av antalet båtar (0,3–0,6 ms per båt och spelsekund); vyerna är resten.
Det som växer med patrullen är vyerna, inte havet. Djupprofilen är det inte: navigatörens djuplogg är kapad till 3 h
(`PROFILE_KEEP_S`, högst 1 082 punkter), och det som växer i den är sonarens hörda ljud (till ~99 % patrullernas
pingar, ~3 500 efter 3 h, också kapade där). Hel genom `wire.dumps` kostade profilen 2 ⇒ 7 ms från 1 h till 3 h; packad
som servern gör (`ProfileItems`) 0,2 ⇒ 0,8 ms, och bygget (`Game._build_profile`) ingenting. Sonar behåller nu ett ljud per
sekund, det som vinner kolumnen (3 483 ⇒ 2 987 efter 3 h, bilden densamma), och sonarns och profilens tabeller hos
servern och klienten glömmer delar som fallit ur vyn (`SonarItems`, `pruned`): efter 6 h med en båt sonarns 11 686 ⇒ 1 532
delar och profilens 5 402 ⇒ 2 613, efter 12 h 749 och 2 034 (förut växte de till `LIMIT`, 50 000, och ~10 MB per plats på
30–40 h). Sjökortets tabell hos servern (`ChartItems`) växte likadant: 1 båt i tid 10 efter 6 h 62 774 delar och 15,8 MB (vyn
2 217), i tid 1 efter 2 h 33 703 och 7,7 MB; nu glömmer den som sonarns och skickar långa spår i block om 32 punkter:
3 409 delar och block och 1,2 MB, och 5 093 och 1,7 MB (processen 82 ⇒ 62 MB och 66 ⇒ 57 MB; kolumnerna
`sjokort_tabell_*` i `varld_last.py`). Sändningen 2 700–9 000 ⇒ 1 800–3 400 byte. Kunskapens bäringar
(sparfilen) gallras nu till den senaste timmen per spår (se ovan).

Efter gallringen: minnet per båt utöver den första 8 ⇒ 4 MB efter 2 h (tid 1 och 10) och 29 ⇒ 6 MB efter 6 h;
processen börjar på 43 MB. Sjökortets tabell hos servern 1,0–1,3 MB per spelare efter 2 h med 1–8 båtar, 1,2 MB efter
6 h. Processorn är densamma inom bruset (±15 %); det som växer från 2 h till 6 h (8 båtar i tid 10 1,7 ⇒ 2,7 ms) är
området som fylls (41 ⇒ 75 fartyg) och fler kontakter i vyerna. Sparfilen med 8 båtar efter 6 h (10,9 MB) ändrades inte:
med fler båtar hör var och en mindre (150–1 800 bäringar per båt), och filen är djupprofilens hörda ljud (3,9 MB, 32 000,
fönster 3 h) och vattenfallets märken (2,0 MB, 1 h); bäringarna 2,4 ⇒ 2,1 MB. Fasta fönster, så filen följer aktiviteten,
inte patrullens längd. Målet (`docs/historik/PLAN_VARLDEN_D3.md`, 3.6 och M5): högst 8 båtar per område i tid ≤ 10 (~¼ kärna och
~110 MB här efter 6 h, ~½ kärna på servern), och 8 sammanlagt på servern (256 MB, 100 %) bredvid lobbyns rum.
Rummen (`server_matning.py`, duell-ovning): 0,4–1,6 ms och 1–3 MB per båt.

**Lasten med flera områden på servern (2026-12-20, M5.6, `omraden_last.py`):** servern startad lokalt (tillfällig
datamapp), en bot per båt genom lobbyn (`enter`), tid 10 (igen 3 s efter ett larm: takten är den lägsta bland
kaptenerna, och med 10 s gick havet i ~4× när jagarna pingade), `ja` var 20:e s, kurs var 30:e spelminut; 6 h, processorn
efter 10 spelminuter. Före ⇒ efter att sparandet kodar havet ett objekt i taget (`Area.state_parts`; förut hela havet som
dict var 5:e spelminut, ~140 MB efter 6 h med 8 båtar, och minnet gick inte tillbaka):

| båtar | områdets minne slut (topp) | områdets processor, ms per båt och spelsekund | lobbyn | allt |
|---|---|---|---|---|
| 8 | 222 (242) ⇒ 151 (151) MB | 36 ⇒ 33 %, 5,0 ⇒ 4,8 | 29 ⇒ 41 MB, < 1 % | 251 ⇒ 193 MB, 37 ⇒ 34 % |
| 4 + 4 | 153 + 133 (153, 145) ⇒ 95 + 102 (96, 103) MB | 18 + 14 ⇒ 16 + 18 %, 4,7 och 3,9 ⇒ 4,1 och 4,9 | 47 ⇒ 49 MB | 333 ⇒ 246 MB, 32 ⇒ 35 % |

Genom servern kostar en båt mer än i processen (`varld_last.py` 8 båtar 6 h: 3,6 ms, 29 %, 120 MB): sändningarna till
varje spelare och ramarna till lobbyn. Målet från 3.7 (~¼ kärna och ~110 MB här) är inte nått, men det ryms i 256 MB och
100 %. Att öppna ett område med 8 båtar efter 6 h (sparfilen 17 MB som JSON, 2 MB packad) tar ~215 MB: `json.loads` ger
~140 MB, sedan havet. Siffrorna gäller Macen; servern mäts i steget efter 5.6.

**Tolv kaptener i världens egna hav (2026-12-22, 7.10, `omraden_last.py`, tid 10):** 8 + 4 i 6 h 358 MB och 0,38 kärna, 6 + 6 i
3 h 308 MB och 0,29, 3 + 3 + 3 + 3 i 3 h 556 MB och 0,34 (Clyde 206 MB av det). ms per båt och spelsekund: Karibien 2,6–3,5,
Norska havet 2,0–3,1, Barents 1,9, Clyde 4,9. Körningarna gick samtidigt; ensamma gav de samma inom ±15 %. Öppningen av
Karibien med 8 båtar: 217 MB i området. Tabellen och värsta fallet står i `docs/SERVER.md` § 6.

**Övningsduellen (2026-12-17, rummet `duell-ovning`, två båtar):** `duell_ovning.py` med två botar (ja till
förslagen, `eld` på en lösning minst god eller osäker inom 1,5 nm), frön 1–8: 1 vunnen av K-114, 1 av K-119, 6
oavgjorda; kontakt (klassad ubåt) hos någon i 5 av 8, oftast bara hos den ena; närmast 0,3–1,1 nm. Två 627A hör
varandra på ~1,3 nm i 5 kn och ~6 nm när den andra kaviterar (10 kn på 80 m): med 6–8 nm isär vid start fick
ingen kontakt på 50 min, därför 3–4,5 nm, och startplatsen i ordern är ett mål (navigatören föreslår kurs dit).

**Skadekontrollen, kollisionen och livet i världen (2026-11-25, ny baslinje):** `kontroll.py --spara` mot 3b5637c:
jagad ja frö 2 förlorad ⇒ undkom; krig ja hemma 7 ⇒ 5 (frö 4 och 5 slutar i tidsgränsen, en förlust som förut);
kuba-kort ja rapporten sänd 3 ⇒ 6 av 8 (radions förvarning säger periskopdjup). Med helikopterns Mk 44 förlorade
ja-boten 6 av 8 i krig och sänktes i jagad frö 102: torpeden är av (`HeloDef.torpedo`). Med packboxvarningen på
90 % av provdjupet tjatade maskin på besättningens egna 280 m (krig frö 2): 95 %. `skytt.py lyssna alla` frön
61–63, 81–83, 101–103 och `skjut` 64–66, 84–85: inga nya orakellarm (`säker_men_fel` i konvoj 62 fanns förut);
`kaos.py` frön 71–74, 91, 111: inga undantag efter rättelsen av `ytläge` (krig-kort frö 71).

**Stampvinkeln (2026-11-24, baslinjens commit 70832d5):** `kontroll.py` (35 min): krig ja hemma 4 ⇒ 7 av 8 (frön 0, 4, 5;
förlorad median 513 ⇒ 337 min, ett frö), jagad ja undkom 6 ⇒ 7, duell ja undkom 3 som förut men median 54 ⇒ 93 min,
duell-kort ja förlorad 4 ⇒ 5 (3 i en körning med brant vinkel också uppåt: brus). Första versionen gick brant också uppåt:
konvoj-mot ja anfallet 4 ⇒ 2 (frö 0: uppåt mot periskopdjupet 21°, slammer, eskorten hörde oss och salvan kom aldrig
iväg; `skillnad.py konvoj-mot 0`); med brant bara nedåt 4 som förut. Baslinjen sparad (commit 3b5637c).

**Talnivån (2026-11-24):** ja-boten 2 h per spel, frön 0–3, kuba, konvoj-kort, jagad-kort, ovning, sundet, krig-kort
(2181 min, ett `SoundBoard` per nivå på samma spel, tecken i det som köas för uppläsning; loggen påverkas inte): allt 131 tecken/min och 115 repliker/h,
viktigt 76 och 65 (42 % mindre uppläst), larm 44 och 26 (`talniva.py`); alla 935 larm och förslag på de tre nivåerna. Störst kvar på viktigt:
`plot.improved`, `plot.maneuver` (larm), `sonar.lost`, `sonar.classified`. Boten ger få order, så kvittenserna (som
blir "Есть") väger mer i riktigt spel. Mätskriptet låg i scratchpad (en `SoundBoard` per nivå i `LEVELS`).

**Utredningen av krig-kort och vaken under isen (2026-11-24, baslinjens commit 70832d5 för isen, c59554b för
resten):** krig-kort ja-boten frö för frö (`perseed`-skript i scratchpad med `kontroll.run`): 3c9ce48 10 av 32
hemma, d3d4621 5, c14e215 6; 12 frön bytte utfall åt båda håll, flödena skiljer sig efter några minuter (en rapport
1–2 s senare, `skillnad.py` frö 0 och 8). Frön 32–95: 3c9ce48 12, c14e215 14; över 96 frön 22 mot 20, slump.
`kontroll.py` alla scenarier: krig ja hemma 7 ⇒ 4 av 8 (frön åt båda håll; frö 4 förlorad på botten när reaktorn
snabbstoppat, nu lättar maskin på elmotorn men frö 4 förloras ändå). Vaken (mät upp råken, back till mitten, kort
nyis inte värd att backa till, öppningen isen drivit in över stryks): arktis ja stationen 5 ⇒ 7 av 8 (median 227 ⇒
252 min), arktis-kort 2 ⇒ 3; duell ja undan 5 ⇒ 3 av 8 (frön 0–7), men frön 8–23 9 ⇒ 8, över 24 frön 14 mot 11: slump.
Oraklet (`skytt.py ja alla 16-23`, 176 spel): ett larm, arktis 16 "vak" 4 gånger på 19 min när isen driver (fyra olika
lägen; förslag och order talar nu om samma öppning). `--slow` 1179 gick igenom.

**Provspelet i alla scenarier (2026-11-23 kväll, baslinjens commit cc8eb9e):** `skytt.py` ja/skjut/lyssna frön
8–15, `provspel.py` alla 22 scenarier (frö 31, 41, 51), `kaos.py` 88 spel utan undantag. Torpeden i döda sektorn
(larmet gäller 12 min): duell-kort ja förlorad 13 ⇒ 6 av 16 (60 min), Svansen-kort 3 ⇒ 2, jagad oförändrad; försök
utan döda sektorn för torpeder bara 13 ⇒ 11 (förslagen efteråt var det som dödade). TMA (`tma_kvalitet.py`):
ubåt i undervattensläge som sicksack, duell-kort god grova 69 % ⇒ 50 %, kurs > 90° 56 % ⇒ 17 % (12 frön, 60 min);
konvojens eskort som sicksack, konvoj/konvoj-kort/krig-kort/konvoj-mot god grova 7,3 % ⇒ 5,8 %, > 3σ 8,0 % ⇒ 7,0 %,
säkra grova på jagarna (skyttebot, 32 spel) 7 ⇒ 3; arktis, övning, Clyde-in oförändrade. Övningens bevakningsfartyg
(kursen ~100° fel med rätt avstånd) är minuten efter en gir på 130°, inte ett fel. `kontroll.py`: arktis ja stationen
3 ⇒ 6 av 8, duell-kort ja förlorad 6 ⇒ 4, konvoj-kort ja missad 4 ⇒ 1 av 16, duell ja ute 6 ⇒ 4 (ingen förlorad),
arktis-kort 3 ⇒ 2. Lyssningsgirens upptrappning: svansen-kort, clyde-in, ovning-kort oförändrade (16 frön).

**Rättelser efter provspelet (2026-11-21, `kontroll.py` frön 0–7):** jagad ja undan 5 ⇒ 7, förlorad 3 ⇒ 1
(median 74 ⇒ 49 min); jagad-kort ja undan 6 ⇒ 8; konvoj-mot ja anfallen 3 ⇒ 5; konvoj-kort ja konvojen
passerad 1 ⇒ 3 (tiden ute 7 ⇒ 5; ja-boten skjuter aldrig, se nedan); krig ja hemma 7, förlorad 1 (efter första omgången 2: båten la sig på botten
mitt i anfallet, nu `charged_close` och `eng.suggest.lift`). konvoj-mot passiv med vaktens salva, 24
frön: neutral sänkt 2 ⇒ 0. Baslinjen sparad. Provspelet före rättelserna: ~100 spel (provspel.py frö
29, `kaos.py` 3 frön × 20 scenarier, riktade lägen, krig 14 h frö 5–7), inga undantag.

**konvoj-kort, ja-boten efter rättelserna (utrett 2026-11-21):** ingen försämring av anfallet. Ja-boten
skjuter aldrig i konvoj-kort, varken före eller efter (avfyring föreslås aldrig som ja-order), så båda
utfallen är utan skott: `convoy_missed` ("kom aldrig till skott", inte en missad salva; den texten hör
till konvoj-mot) när hela konvojen hunnit 8 nm bort före tidsgränsen, annars `patrol_end`. Närmaste
avstånd till konvojen ungefär som förut (median 2,4 ⇒ 2,6 nm; efter kommer tre frön under 0,5 nm, före
inget), men färre förslag om sprint (`djup 220, turbin, fart 13` bland de vanligaste förslagen i 6 av 8
frön före, 2 av 8 efter; glesare larm under långa jakter)
gör att boten inte jagar ikapp konvojen efteråt, så den hinner förbi i 3 frön i stället för 0–1.

**Plottets kurs med osedd gir (2026-11-22, `tma.RECENT_TURN_S`):** `tma_kvalitet.py` övning, kuba, konvoj-kort,
sundet, krig-kort, 8 frön, 120 min: osäker n 913 grova 20,0 %, god n 1008 grova 5,8 % > 3σ 8,7 %, säker n 439 grova
1,1 % > 3σ 5,7 % kurs > 90° 1,1 %. `skott_saker.py` kuba, konvoj-kort, konvoj-mot, sundet-in, krig-kort, frön 1–8,
150 min, 53-61: 98 skott, 42 % träff (förut 38 %), kurs > 3σ 11 % (15 %), sundet-in 84 %, konvoj-kort 42 %,
krig-kort 15 %. Mätningen före (80 spel, säkra och goda lösningar): kurs > 3σ 39 % när målet girat de senaste 5 min,
4 % efter 20 min; varianterna "skala σ med anpassningen" och "anpassningen de senaste 3 min" flyttade under en
procentenhet.

**Provskjutning på säkra lösningar (2026-11-22, `skott_saker.py`, före rättelserna samma dag):** kuba, kuba-kort,
konvoj-kort, konvoj-mot, sundet, sundet-in, krig-kort, duell-kort, clyde-in, frön 1–30, 150 min, högst 8 skott per
spel; 493 skott med en 53-61, 223 parade med salva, 148 med SET-53. 53-61 träffar 32 %: rakt gående mål 60 %,
mål som girar under gången 4 %; gångtid < 2 min 69 %, > 6,5 min 10 %. Handelsfartyg 56 %, jagare 1 av 84 (99 % girar
under gången), transporter och tankfartyg 4–11 % (konvojens sicksack). Mot rakt gående mål: siktfel mot den ideala
kursen < 0,5° ger 71 % (gyrot och smala skott rakt för- eller akterifrån, 0–20° mellan banorna 48 %), 0,5–1° 51 %,
1–2° 23 %, > 2° nästan aldrig. Salva mot ensam torped i samma lägen 35 % mot 23 %. SET-53 sänkte ett annat fartyg i
19 av 148 skott (i sundet oftast patrullbåten: torpedrummet varnar inte för målsökande). Plottets säkra lösningar:
läge > 3σ 7 %, kurs > 3σ 18 % (mål > 3 kn; kursfel > 30° i 36 % i konvoj-mot, 24 % i krig-kort), avståndet inte
systematiskt för kort (median −0,3 %). Inget mål närmare än 0,5 nm blir säkert (golvet 0,05 nm ger 10 %). 14 % av
de säkra lägena var för djupa eller för snabba för avfyring (spärren av i omspelningen). Skott som avbröts av
tidsgränsen (mest clyde-in) räknas som missar.

**Stilla fartyg tystare (2026-11-22, `acoustics.IDLE_KN`/`IDLE_DB`):** under 3 kn faller källnivån linjärt till
12 dB under framdrivningens vid stopp (stoppad jagare 125 dB i stället för 137). `ytskott.py` 24 frön: målsökarna
påverkas knappt inom 3 nm (SET-53 23/23/23 på 1–3 nm, 125 dB hörs väl så nära), men längre ut: SET-53 på 4 nm
10 ⇒ 7 av 24, 53-62T på 5/6 nm 20/22 ⇒ 14/16. Raka torpeder som förut (inom slumpen). `kontroll.py` (alla
scenarier, 8 frön, efter torpedfelen, ellipsen och de tystare stilla fartygen): som baslinjen, inget flyttat ≥ 2;
konvoj-mot ja anfallen 5 ⇒ 4.

**Ytskott efter torpedfelen och träffellipsen (2026-11-22, `ytskott.py`, 24 frön):** träffar av 24 på
1/2/3/4/5/6 nm: 53-61 ensam 22/18/6/9/1/1, salva 21/17/15/9/5/5, SET-53 23/23/23/10 (resten utom räckhåll),
53-62T 23/23/23/23/20/22. Gyrot (σ 0,4°), blindgångare (5 %), förtidsdetonationer (2 %) och skrovets ellips
(`HULL_M`, rakt förifrån ~30 m bred, från sidan ~130 m) tar en ensam rak torped från säker till 2 nm till
ungefär 3 av 4 på 2 nm och var tredje–fjärde på 3–4 nm; salvan håller ungefär 2 av 3 på 3 nm. Målsökarna
missar bara på felen (1 av 24). Salvan är inte bättre än en ensam torped på 1–2 nm: solfjädern går minst
150 m isär vid målet, så mot ett mål från för eller akter kan bara mittorpeden träffa. Före stegen:

**Ytskott mot stillaliggande mål (2026-11-22, `ytskott.py`, 24 frön, eget spelfrö per frö och avstånd):**
träffar av 24 på 1/2/3/4/5/6 nm: 53-61 ensam 24/24/10/13/5/3, salva med tre 53-61 24/24/19/19/9/10,
SET-53 24/24/24/10 (resten utom räckhåll: 14 på 4 nm, alla på 5 och 6), 53-62T 24/24/24/24/24/23. Plottets
relativa lägesfel vid skottet median 0,010/0,013/0,038/0,039/0,055/0,073 nm mot träffradien 0,03 nm. En
ensam rak torped är säker till 2 nm och ungefär slantsingling på 3–4 nm (90 % intervall 27–58 % och
38–70 %); salvan håller 63–89 % till 4 nm. Före (2026-11-21, 8 frön) gav samma frö samma sensorslump och
bäring på alla avstånd (53-61 ensam 8/7/2/2/2/2: samma två frön träffade överallt), så det var 8 försök och
inte 48. Det som var för träffsäkert (stilla mål för högljudda för målsökarna, raka torpeder utan spridning,
träffcirkel oavsett vinkel) rättas i stegen efter.

**Provspel i 3 timmar (2026-11-21, `provspel.py`, alla långa scenarier, frö 11):** gav förslagen som
rättades den dagen (`docs/ANDRINGAR.md`). Efter rättelserna inga förslag uppåt under jakt (`upp`-kontroll i
kuba, krig, konvoj, sundet), inga undantag. `tma_kvalitet.py` övning/kuba/konvoj-kort/sundet/krig-kort, 8 frön,
120 min, kurstaket när målet kan gå: god grova 6,5 % ⇒ 5,3 %, säker grova 2,5 % ⇒ 1,7 %, säker > 3σ
9,5 % ⇒ 5,1 %. `kontroll.py` som baslinjen (31 min på 4 kärnor).

**Krigspatrullen (2026-11-20, `krig.py`, 8 frön 1–8; uppgifter a = anfall, f = foto, s = spaning):**
- `krig` passiv: tiden ute 8 (hör aldrig telegrammen på 80 m; alla uppgifter missade). Ja-boten: hemma
  (`patrol_done`) 5, tiden ute 2, förlorad 1; foto 4 av 8, spaning 0 (2 inställda), konvojen 0; inget pejlat.
  Verktyg: hemma 6, tiden ute 2, ingen förlorad; konvojen sänkt 3, foto 3, spaning rapporterad 3; 3
  fartyg sänkta, 5 sändningar pejlade. Första förslaget efter 0–6 s. Hemma efter 8–14 h (median ~12,5 h).
- `krig-kort` passiv: hemma 1, tiden ute 7. Ja-boten hemma 4 (konvojen missad 6, inställd 2). Verktyg:
  hemma 3, en konvoj sänkt. Första förslaget 0–9 min efter överlämnandet (median ~1 min).
- `kontroll.py` (frön 0–7): krig passiv tiden ute 8; ja hemma 6 (median 718 min), tiden ute 1, förlorad 1;
  krig-kort passiv hemma 1, ja hemma 5 (median 141 min). Baslinjen sparad.
- Efter provspelet (2026-11-20: konvojen i krig-kort 11–13 nm, samband var 30:e min, ingen botten och fart 4
  ut när vi är hemkallade, stabens väntan på rapport hävs av en ny uppgift): `krig` ja hemma 5, foto 3,
  spaning 2, förlorad 1; verktyg hemma 6, förlorad 2, 2 konvojer, 3 foton. `krig-kort` passiv hemma 1; ja
  hemma 4; verktyg hemma 4 och 3 konvojer sänkta (förut 1). Plottet har stora fartyg vid överlämnandet i
  8 av 8 (konvojen grupperad i 7), som konvoj-kort; förut 9–11 nm bort och i 2 frön bara handelsfartyg.
  `kontroll.py`: krig ja hemma 6 (median 674 min); krig-kort ja hemma 3 (143 min). Baslinjen sparad.
- Efter de gamla buggarna (2026-11-20: ett benförslag åt gången, `LEG_GAP_S` 300 s; ingen botten medan ett
  sambandstillfälle väntar): `kontroll.py` alla scenarier som baslinjen utom kuba-kort ja rapporterad 3 ⇒ 5
  (plottet drar inte bort båten med fyra benförslag) och krig ja hemma 6 (median 664 min; utan bottenregeln
  3: båten la sig på botten en minut efter radions "djup 40" och missade hemkallelsen). Baslinjen uppdaterad.
- Efter sammansatta förslag och `order_in_force` (2026-11-23, frön 0–7): alla scenarier som baslinjen utom duell
  ja undan 1 ⇒ 5 (sonar föreslår inte samma undanmanöver igen) och krig ja hemma 7 ⇒ 5, förlorad 1 ⇒ 2 (före
  ändringarna redan 6/1; frö 0 skiljer sig från 483 min: trimmarens "fart 6" ges nu när ett uppdrag ändrat
  farten, och resten är en annan väg i ett spel på 14 timmar). Nya: duell-torped passiv förlorad 8, ja undan 1
  (tiden ute 7); svansen-kort passiv förlorad 5, ja skakad av 4, förlorad 2. Baslinjen sparad.
- Vägen dit: utan marschfart till ankarplatsen och ut efter hemkallelsen, och med plottets TMA-ben efter
  hemkallelsen, kom ja-boten hem i 2 av 8 (foto 0); vaktjagaren som pingade i patrull hittade oss 6 nm från
  ankarplatsen (nu lyssnar den). Verktygsboten förlorades i 7 av 8 när den avböjde maskins förslag att gå
  djupt och fort bort; med förslagen 0. Jaktgruppen utan koppel jagade ja-boten i 5 h. Fingeravtrycket för
  alla andra scenarier oförändrat (60 min, 2 frön).

**Clyde (2026-11-19, N2–N6, `clyde.py`, 8 frön; passiv / ja / verktyg = djup 40 och följ Polarisbåten):**
- `clyde-in`: inspelad 0 / 4 / 4 av 8 (resten tiden ute; passiva får 1–9 min på bandet). Första förslag
  eller kontakt efter överlämnandet ≤ 3 min i 6 av 8 (Little Cumbrae skymmer ibland Polarisbåten).
  Inställt efter avståndet från farleden: 1,4–2,2 nm gav passiv 3, ja 4; 1,6–2,3 utan falska jakttecken
  ja 7; 2,0–2,8 ja 2, verktyg 1; 1,9–2,6 valt. Sonars förslag (djup 40, kurs mot kontakten) är vad ja-boten
  lever på; utan att navigatören föreslår botten och sonar skiktet under inspelningsordern föll ja till 2.
- `clyde`: passiv på grund 8 (efter 2,1–3 h: kurs 010 upp på Arrans östkust); ja ut med bandet 3,
  record_missed 5 (Polarisbåten passerade för långt bort); verktygsboten som ja. Besticksfel ≤ 0,35 nm.
- Två patrullbåtar i nästan samma bäring gav sonar falska jakttecken (deras pingar tolkades som en
  pingare med tät takt); de lyssnar nu i fred (`quiet_patrol`) och pingar först när de söker.
- `kontroll.py` (ja-boten svarar efter 20 s): clyde passiv grounded 8, ja clyde_done 3 / record_missed 5;
  clyde-in passiv 0, ja 3. Övriga scenarier som baslinjen utom jagad ja (undan 47 ⇒ 35 min, efter O1/H1/J1).
  `MAX_H` 10 h (clyde); hela kontrollen ~9 min på 4 kärnor.
- Prestanda: Firth-bottnen analytiskt 7 ms/tick, i rutnät 0,05 nm 2 ms (fel < 1 m för 99 % av punkterna).

**Clydes fasta kort (2026-12-21, 7.1 (2), `area.CLYDE.chart_seed`):** botten och sjökortet samma i alla frön.
- `kontroll.py --bara clyde,clyde-in` (frön 0–15), före ⇒ efter: clyde passiv på grund 16 ⇒ 16 (142 min); ja klar
  3 ⇒ 2, missad 12 ⇒ 14, tiden ute 1 ⇒ 0; clyde-in passiv tiden ute 16 ⇒ 16; ja inspelad 12 ⇒ 14, tiden ute 4 ⇒ 2.
  Som förra baslinjen; sparad för de två scenarierna.
- `clyde.py` (frön 1–16): clyde-in ja inspelad 12 ⇒ 14, verktyg 13 ⇒ 15, besticksfel 0,80 ⇒ 0,77 nm i medel; clyde ja
  klar 3 ⇒ 2, verktyg 4 ⇒ 2, besticksfel ja 0,16 ⇒ 0,22 nm (högst 0,36 ⇒ 0,53), verktyg 0,19 ⇒ 0,20.

**Barents fasta kort (2026-12-21, 7.2 (2), `area.KOLA.chart_seed` 1952, `area.NORD3.chart_seed` 1962):** Kolafjordens
och Nord-3:s botten och sjökort är desamma i alla frön (duellens korta hav, 10 nm, är en del av Nord-3:s 20 nm).
- `kontroll.py --bara ovning,ovning-kort,arktis,arktis-kort,duell,duell-kort,duell-torped` (frön 0–7), före ⇒ efter:
  ovning passiv på grund 8 ⇒ 8, median 18 ⇒ 16 min; ja klar 8 ⇒ 8, 122 ⇒ 124 min; ovning-kort passiv tiden ute 8 ⇒ 8, ja
  klar 8 ⇒ 8 (54 min). Arktis, arktis-kort, duell, duell-kort och duell-torped har samma utfall per frö och samma
  medianer: djuphavsslätten (3 300–3 800 m) och ryggen (900–1 200 m) når ingen under isen. Utfallen är som i förra
  baslinjen, och baslinjen är sparad för de sju scenarierna.
- I spel: fjorden är nu densamma varje gång. Den är nästan rak de första milen, så bryggan ser fartyget som möter oss
  redan från kajen (8–10 nm, alla frön). Mässens prov (borttaget med mässen) väntade därför in de första rapporterna.

**Karibiens fasta kort (2026-12-21, 7.3 (2), `area.KARIBIEN.chart_seed` 1942, kvadraterna 7, 12 och 14 utsnitt ur det;
Norska havets `chart_seed` 1960):** samma botten och sjökort i alla frön, i scenarierna och i världen.
- Bankernas bredd mot världen (verktygsboten, `varld.py`, 24 h, frön 1–8, lokalt på Macen; före: en bank ~5 nm längs
  ena sidan, dragen i varje spel, förlorad 2): västra banken 16 nm och kustbank 10 nm ⇒ förlorad 5, alla fem över
  bankerna (botten 169–255 m, båten nere på 150 m och fast); 11 och 5 nm ⇒ 5 (4 över banken); västra banken 7 nm och
  djupt längs Kuba ⇒ 2 (båda på västra banken, som före). Den sista är byggd.
- `kontroll.py --bara kuba,kuba-kort,konvoj,konvoj-kort,konvoj-mot,krig,krig-kort,svansen-kort` (frön 0–7, konvojerna och
  krig-kort 0–15), före ⇒ efter: samma utfall utom kuba-kort ja rapporterad 5 ⇒ 4 av 8 (16 frön: 6 ⇒ 6, missad 9 ⇒ 8)
  och krig ja förlorad 2 ⇒ 0 av 8 (16 frön: 3 ⇒ 1; frö 6 sänktes förut över banken på 127 m, kvadrat 14 har ingen
  bank nu). Baslinjen är sparad för de åtta scenarierna.
- Världen i Actions (`matning_ci.py 24 frön=8`, före `m7-3-fore` ⇒ efter `m7-3-efter2`): passiv oförändrad; ja förlorad
  2 ⇒ 2, jakter med anfall 48 ⇒ 33, i luckor > 30 min 28 ⇒ 30 %, vägd 24 ⇒ 25 min; verktyg förlorad 2 ⇒ 2, jakter 49
  ⇒ 50, luckor 17 ⇒ 15 %, vägd 12 ⇒ 12 min. Med de breda bankerna (`m7-3-efter`): verktyg förlorad 5, ja 2.

**Norska havet i världen (2026-12-21, 7.4, `varld.py scenario=norska-varld`, Actions, 24 h, frön 1–8; inom parentes
Karibien efter 7.3, `m7-3-efter2`):**
- ja: 8 patrullerar (förlorad 2). 55 uppgifter (32), rapporter och pejlingar 22 och 21, jaktgrupper 21. Jakter med
  anfall 40, alla undan efter i median 39 min (längst 116). Jagad 32 % av tiden (33), beredskapen högst 3,9. Lucka i median
  3 min, p90 25 min, 29 % av tiden i luckor över 30 min (30), vägd 24 min (25), 34 telegram och 118 förslag per dygn.
- verktyg: 8 patrullerar (förlorad 2). Jakter med anfall 55, 53 undan och 2 pågår. Jagad 40 % (44), beredskapen högst
  4,3. Lucka i median 3 min, 26 % i luckor över 30 min (15), vägd 24 min (12).
- passiv: 5 patrullerar, 3 förlorade (0). Frö 3 och 6: jagarnas sjunkbomber, skrovet brast efter ~7 h. I frö 7 (alla tre
  körda om lokalt) stoppade flygets sjunkbomber reaktorn; ingen startade om den, batteriet tog slut och båten sjönk efter 20 h.
- Jaktubåtarna: 47 ubåtar inne, jaktubåten hörd 0–1 gånger, följde 4 (ja) och 6 (verktyg), sköt aldrig. B-94 hölls nere
  50 gånger (18–28): jagarnas rutor täcker dess ruta i väster.
- Djupt överallt (ryggen ~900–1 200 m): båten kommer alltid under laddningarna, till skillnad från Karibiens banker.
- Mätt innan världens kort räknades ur svansens i stället för tvärtom; djupen skiljer mindre än 10⁻⁹ m.
- `kontroll.py`: som baslinjen, inte omsparad.
- Efter granskningen (`m7-4-ratt`, jagarna går vidare förbi basen i stället för att försvinna där; inom parentes ovan,
  `m7-4`): ja förlorad 0 (0), jakter med anfall 41 (40), jagad 33 % (32), i luckor över 30 min 28 % (29), vägd 24 min
  (24). Verktyg förlorad 0 (0), en `patrol_done`, jakter 43 (55), jagad 31 % (40), luckor 32 % (26), vägd 29 min (24).
  Passiv förlorad 3 (3), jagad 12 % (12). B-94 nerhållen 59 och 64 gånger (50 och 50).

**Clyde i världen (2026-12-21, 7.1 (3), `varld.py scenario=clyde-varld`, Actions, 24 h, frön 1–8):**
- ja: 8 patrullerar. Underrättelser 19, rapporter och pejlingar 31, jaktgrupper 31. Jakter med anfall 15, alla undan
  efter i median 129 min (längst 152). Jagad 23 % av tiden, beredskapen högst 1,9. Lucka i median 6 min, p90 36 min,
  40 % av tiden i luckor över 30 min, 16 telegram och 84 förslag per dygn.
- verktyg: 8 patrullerar. Jakter 29, alla undan efter i median 137 min (längst 175). Jagad 40 % av tiden, beredskapen
  högst 2,0. Lucka i median 4 min, 26 % av tiden i luckor över 30 min.
- passiv: 5 patrullerar och 3 `forced` (på grund med tidvattnet, sedan upp). Ingen rapport, beredskapen högst 0,9.
- Före rättelserna (lokalt, frö 2, 14 h): jaktgruppen höll ja-boten på botten från 23.30 till morgonen, och
  handelsfartygen H1–H15 låg kvar förtöjda.

**Barents i världen (2026-12-21, 7.2 (3), `varld.py scenario=barents-varld`, Actions, 24 h, frön 1–8):**
- ja: 8 patrullerar. 18 pejlingar (20 rapporter), lika många sökningar med jaktubåten, ingen jakt med anfall. Jaktubåten
  hörd 8 gånger, följde 2, sköt 0. Beredskapen högst 1,5. Lucka i median 8 min, p90 56 min, 68 % av tiden i luckor
  över 30 min (under isen händer lite), 16 kontakter, 5 telegram och 60 förslag per dygn.
- verktyg: 8 patrullerar. 18 pejlingar och sökningar; jaktubåten följde 5 (bröt 3), sköt 0. Lucka i median 7 min,
  63 % av tiden i luckor över 30 min. Före rättelserna `lost` 3 av 8 efter 12–14 h: boten gick till periskopdjup var
  5:e minut också under isen, och navigatörens väg ut (turbin, 8 kn) på 17 m tog båten in i en isköl. 18 kollisioner på
  12 h i frö 3, tills skrovet brast.
- passiv: 8 patrullerar. Jaktubåten följde 4 och bröt 4; beredskapen högst 0,9.

**Barents i världen, rättat (2026-12-21, granskningen av 7.2 (3): T-3 en främmande isstation, inga förslag om Nord-7
i världen, stationerna läggs ut igen; Actions, 24 h, frön 1–8):**
- ja: 8 patrullerar. Första förslaget efter 10 min (förut "gå till Nord-7" efter 5 s, och sedan var 15:e min). 15
  pejlingar (17 rapporter) och lika många sökningar, ingen jakt med anfall. Jaktubåten hörd 14 gånger, följde 15 (bröt
  5), sköt 0 (förut följde 2: båten drogs mot Nord-7 i väster, utanför jaktubåtens ruta). Beredskapen högst 1,9. Lucka
  i median 6 min, p90 46 min, 63 % av tiden i luckor över 30 min.
- verktyg: 8 patrullerar. 15 pejlingar och sökningar; jaktubåten följde 9 (bröt 2), sköt 0. Lucka i median 6 min,
  55 % i luckor över 30 min.
- passiv: 8 patrullerar. Jaktubåten följde 4 och bröt 4; beredskapen högst 0,9 (som förut).
- `kontroll.py`: som baslinjen.

**Startplatserna (2026-12-21, 7.9, `sim/entry.py`):** åtta båtar i samma hav, närmaste paret i nm, 40 frön, median
(som minst), före ⇒ efter: Karibien 9,4 (5,6) ⇒ 14,8 (13,2), Norska havet 5,3 (2,0) ⇒ 15,1 (11,2), Clyde 1,4 (1,2) ⇒ 4,8
(4,6), Nord-3 1,8 (1,5) ⇒ 5,9 (5,5). Närmaste fientliga fartyg som minst 12,0 ⇒ 10,6 i Karibien och 12,0 ⇒ 9,5 i Norska havet.
En ensam båt börjar på en av samma platser (Karibien oförändrad: samma start i 40 frön, inte omkörd). Mätt om i Actions, 24 h,
frön 1–8 (`m7-9-*`), inom parentes förut (7.4 rättad, 7.1 (3), 7.2 rättad):

| Område, bot | Förlorade | Jagad % | Jakter med anfall | Luckor > 30 min % | Vägd lucka min | Första kontakt min |
|---|---|---|---|---|---|---|
| Norska havet, ja | 0 (0) | 38 (33) | 58 (41) | 27 (28) | 22 (24) | 86 (70) |
| Norska havet, verktyg | 0 (0) | 35 (31) | 50 (43) | 27 (32) | 21 (29) | 55 (53) |
| Norska havet, passiv | 1 (3) | 6 (12) | 13 (17) | 88 (79) | 297 (142) | 129 (66) |
| Clyde, ja | 0 (0) | 22 (23) | 16 (15) | 44 (40) | 36 (32) | 58 (61) |
| Clyde, verktyg | 0 (0) | 33 (40) | 24 (29) | 30 (26) | 25 (26) | 58 (62) |
| Clyde, passiv | 1, och 1 `forced` (0 och 3) | 1 (2) | 3 (6) | 81 (69) | 61 (50) | 73 (86) |
| Barents, ja | 0 (0) | 0 (0) | 0 (0) | 59 (63) | 37 (41) | 33 (209) |
| Barents, verktyg | 0 (0) | 0 (0) | 0 (0) | 58 (55) | 42 (36) | 33 (119) |
| Barents, passiv | 0 (0) | 0 (0) | 0 (0) | 66 (68) | 40 (42) | 33 (89) |

- Botarna sänker inget i något av områdena, varken före eller efter: "träffar" går inte att jämföra med dem.
- Norska havets passiva båt möter mindre: flera av platserna ligger längre från konvojvägarna, och den styr aldrig dit.
- Clydes förlorade passiva båt (frö 3) började där den alltid gjort, gick på grund efter 3 h, drev på 9 m och rammades av
  hamnbevakningens patrullbåt efter 20 h.
- `kontroll.py`: som baslinjen.

**Botkaptenen (M10.1, 2026-12-22).** `varld.py 24 botkapten`, `sim/botkapten/`, 24 h per båt. Gjort i en molnmaskin (Linux, 4
kärnor), inte i Actions; utfallen ska inte jämföras frö för frö med mätningar gjorda på Mac. Kostnaden är botkaptenens egen, per
båt och spelsekund, utöver båtens spel. Samma kod i hela tabellen; "nya" frön är sådana ingen rättelse har gjorts mot.

| Hav, frön | Förlorade | På grund | Mot isen | Sänkta | Uppgifter givna | Utförda | Missade | Jagad % | Tjat | Kostnad ms |
|---|---|---|---|---|---|---|---|---|---|---|
| Karibien 1–8 | 0 | 0 | 0 | 0 | 44 | 1 (foto) | 40 | 38 | 12 | 0,055 |
| Karibien 33–40 | 0 | 0 | 0 | 0 | 44 | 0 | 40 | 38 | 9 | 0,062 |
| Karibien 41–56, nya | 0 | 0 | 0 | 0 | 93 | 2 (foto) | 82 | 37 | 17 | 0,077 |
| Clyde 1–8 | 0 | 0 | 0 | 0 | 0 | – | – | 28 | 9 | 0,118 |
| Clyde 9–16 | 0 | 0 | 0 | 0 | 0 | – | – | 30 | 0 | 0,113 |
| Clyde 25–32, nya | 0 | 0 | 0 | 0 | 0 | – | – | 17 | 0 | 0,076 |
| Barents 1–8 | 0 | 0 | 1 | 0 | 0 | – | – | 0 | 0 | 0,040 |
| Norska havet 1–8 | 0 | 0 | 0 | 0 | 51 | 2 (spaning) | 42 | 41 | 12 | 0,056 |

- Clyde och Barents ger inga uppgifter än (9.2–9.6): där visar mätningen bara att han klarar sig.
- Uppgifterna är den svaga punkten: 5 utförda av 209 avgjorda. Konvojerna går förbi innan en båt i 4–8 knop hinner fram.
- **Vägen dit: varje ny omgång frön visade något.** Karibien 1–16: 3 förlorade som lagt sig på botten medan de hade oss, nu säger han
  nej. Clyde frö 8: på grund på radions `djup 100` över 50 m, nu prövar han förslagens djup mot kortet. Den koden prövades på nya
  frön: Karibien 17–32 0 förlorade och 0 på grund, Clyde 9–16 0 förlorade men **1 på grund** (frö 13: han avbröt vägen till botten med
  en fart men inget djup). Rättat, och Clyde 17–24 gav 0 men Karibien 33–40 **1 på grund** (frö 39: besticket låg 0,8 sjömil fel i en
  sluttning och maskins `djup 220` gick förbi kortet; nu gäller det grundaste kortet visat på fem minuter). Tabellens "nya" rader är
  mätta efter det. Grundstötningar kan alltså komma igen när besticket är fel, men de är sällsynta.

**Botten under jakt (2026-12-22, `nav.suggest.settle`).** Misstanken från botkaptenen prövad: Karibien, 24 h, frön 401–431 (nya), på en
Mac, med `varld.py`:s spel och bot. Spelet delas vid förslaget (högst ett i timmen räknas): samma läge fortsätter med nej och med ja
till botten så länge vi är jagade. Förslaget kom i 12 av 31 frön, 30 gånger.

| | Nej | Ja |
|---|---|---|
| Båten förlorad inom 4 h efter förslaget, av 30 | 0 | 9 (i 6 av de 12 fröna) |
| Hela dygnet, ja från dygnets första förslag, av 31 | 0 | 4 |

- Förslagen i samma frö är inte oberoende. Räknat per frö: 6 frön där bara ja förlorade, inget där bara nej gjorde det (teckentest 0,03).
- Mönstret (frö 413): jagaren 0,1–0,3 nm bort, båten saktar på 5 min från 12 knop till 1, bomberna faller, maskin föreslår att lätta.
- Navigatörens "back 2" vid lättningen (docs/TODO.md) förklarar bara en del: 14 av lägena spelade också utan det rådet gav 3
  förlorade mot 5.
- Därför föreslås botten inte längre under jakt. Botkaptenen svarade redan nej där.
- `kontroll.py`, alla scenarier: som baslinjen utom `jagad` med ja-boten, undan 6 ⇒ 8 av 8 och förlorad 2 ⇒ 0. I båda fröna som bytt (2
  och 3) är första skillnaden att förslaget om botten uteblir (`skillnad.py`). Baslinjen sparad för jagad.

**Kärnvapenrådet (2026-11-19, KV1–KV8, `rad.py`, 8 frön):**
- `kuba`: patrol_end 8; 23 råd, zampoliten ja 3, starpom ja 0, inga nycklar. De tre ja var signalladdningar
  som sonaren tog för skarpa med god kvalitet (plottets avstånd till jagaren var fel), alltså B-59-läget:
  zampoliten trodde på ett angrepp, starpom krävde säkerhet. `kuba-kort`: inga bomber nära, inga råd.
- `jagad`: escaped 4, nuclear 4; 22 råd, zampoliten ja 17, starpom ja 9 (bara med skadat skrov och avskuren
  stab), nycklar 9, skjutit i 4 av 8. Före B-59-regeln (starpom utan krav på skadat skrov) gav han ja i
  24 av 37 råd. `jagad-kort`: 5 råd, zampoliten ja 5, starpom ja 0 (skrovet höll).
- Rådet trodde aldrig på skarpa bomber när det bara fanns signalladdningar nära i jagad (0), och missade
  aldrig skarpa (0). Boten skjuter mot bäringen när plottet saknar lösning; först efter att boten gick upp
  till skjutdjup (≤ 100 m) sköt den alls (förut nekade torpedrummet på 170 m).
- `kontroll.py` (kuba, kuba-kort, jagad, jagad-kort, konvoj-kort, konvoj-mot) efter sonarens nya klassning
  (KV2): som baslinjen; efter KV8 alla scenarier: som baslinjen.

**Sjögången och vädret (2026-11-19, V1–V5, `kontroll.py`, 8 frön):** alla scenarier som baslinjen utom
konvojerna, som nu går i Beaufort 5 (4–6 med vädret): `konvoj` ja convoy_missed median 112 ⇒ 149 min (alla
8 missar som förut), `konvoj-mot` passiv convoy_attacked 4 ⇒ 2 och patrol_end 1 ⇒ 4, ja convoy_missed median
21 ⇒ 28 min. Kuba med vädret (3 → 4 efter 2 h), jagad, övning, sundet, arktis och duell oförändrade (B ≤ 3
ger samma brus, radar och σ som förut; övning och sundet fick background_noise +2,5 dB för att vara det vid
2). Baslinjen sparad för konvoj, konvoj-kort och konvoj-mot. `konvoj_salva.py konvoj-kort 8`: 1 sänkt
(frö 2), 1 neutralt (frö 4, som förut), mot 0–2 förut. Ja-boten i konvoj-kort (4 frön): trimmaren
föreslår fart 6 på väg upp till periskopdjup i 3 av 4; med ja bröt tornet aldrig ytan
(utan förslaget före djupet bröt det i 2 av 4).

**Duellen (2026-11-18, `duell.py`, 8 frön; utfall, i parentes andra utfall):**
- `duell`: passiv förlorad 6 (undan 2); ja-boten undan 3 (tiden ute 5, aldrig förlorad); verktygsboten
  sänkt 2, undan 2 (tiden ute 4). Första rapport ≤ 61 s.
- `duell-kort`: passiv förlorad 6 (tiden ute 2); ja-boten överlever 3 (tiden ute), förlorad 5, varken sänker
  (avfyring är kaptenens) eller kommer undan; verktygsboten sänkt 1, överlever 2. Första rapport 8–93 s.
  Medvetet svår: ubåten har redan pejlat oss. Med tre torpeder och 8 min mellan skotten.
- `svansen-kort` (2026-11-23, frön 1–8): passiv förlorad 5 (tiden ute 3); ja-boten skakad av 3, tiden ute 3, förlorad 2;
  verktygsboten som ja-boten (skjuter en gång). Första rapport 128–130 s (sonars förslag att lyssna akterut).
  Giren med fart 4 hittar ubåten inom 3 min i de flesta frön (`tests/test_tail.py`). Ubåten skjuter 0–3.
- `duell-torped` (2026-11-23, frön 1–8): passiv förlorad 8 (träffad efter 5–6 min, en efter 13); ja-boten överlever 8, undan 2
  (tiden ute 6); verktygsboten som ja-boten (skjuter aldrig: ingen lösning ≥ osäker medan den springer). Luckorna
  13–15 s efter överlämnandet; ubåten skjuter 2–3. `duell-kort` efter rättelsen av sammansatta förslag: ja oförändrad,
  verktyg tiden ute 2, förlorad 5, sänkt 1 (förut 3/4/1).

**Trim (2026-11-18, TR4):** efter trimmen (`sim/trim.py`, trimmaren) ger `kontroll.py` samma utfall som
baslinjen i alla scenarier (passiv och ja-boten, 8 frön; inget flyttat ≥ 2 av 8 eller ≥ 25 % i tid).
Arktis med ja-boten (`test_icemap`, 6 h): drivstationen 5–6 av 8 och öppet vatten 8 av 8, mot 5 och 8 utan
trim; utan regeln att barlasten bär lodräta djupändringar i låg fart och att trimmaren väntar med sina
förslag när ett annat väntar blev det 2 av 8 och två kvävda (uppstigningarna under öppningarna gick för
långsamt, och trimmarens förslag tog platsen för navigatörens).

Flyttade ur CLAUDE.md (2026-11-18). Ändra medvetet och kör sedan botarna; uppdatera här.

**Skyttebotarna och döda sektorn (2026-11-23).** `skytt.py`, alla 22 scenarier, frön 0–7 (före verktygen samma
botar i scratchpad, frön 1–8), 180 min:
- *skjut* (eld/salva på varje säker lösning, upprepar ordern): före rättelserna 33 skott, 3 träffar (alla på
  Polarisbåten i ytläge), 0 av 26 mot jagare, transporter och tankfartyg (median 4,6 nm, målet girade under gången i
  30 av 34 missar).
- *lyssna* (avstår vid frågan om långt skott, tar anfallet, skjuter på god lösning i skjutläget): 13 skott, 5 sänkta;
  med minörens 53-62T 15 skott mot ytmål, 9 sänkta.
- Plottets lösningar som inte satt sig (`Knowledge._settled`), `tma_kvalitet.py` övning, kuba, konvoj-kort, sundet,
  krig-kort, 120 min: frön 1–8 säker grova 1,1 % ⇒ 0,5 %, god 5,8 % ⇒ 2,8 %; frön 9–16 säker 2,4 % ⇒ 0,2 %, god
  6,5 % ⇒ 4,7 %; ~10 % färre säkra.
- Döda sektorn i alla scenarier, ny baslinje (`kontroll.py --spara`, commit de1a306): ja-boten clyde-in inspelad 3 av 8
  ⇒ 11 av 16, krig hemma 5 ⇒ 8 (förlorad 2 ⇒ 0), arktis stationen median 270 ⇒ 179 min, jagad förlorad median 49 ⇒
  64 min, övrigt som förut. Clyde 3 av 16 (gamla koden 4 av 16: brus). Arktis drivstationen 11 av 16 frön med och
  utan sektorn (testets gräns nu 3 av 8).
- Oraklet, ja-boten, alla scenarier: tjat 25 ⇒ 7, skjutläge för djupt 13 ⇒ 0, låg fart kvar 4 ⇒ 0, säker men fel 3
  (övningens bevakningsfartyg, `docs/TODO.md`).

**Omkört 2026-11-18** (efter slumpen per station, processbrus för sicksack q = 30 och avfyring ≤ 100 m;
`tma_kvalitet.py` och `kontroll.py` även efter golvet för avståndets σ, 0,05 nm),
8 frön om inget annat står. Siffrorna längre ned är de äldre; jämför med dessa.

**Lotsen och periskopets land (2026-11-18):** `fingeravtryck.py` (30 min, frön 0–1) ändrades bara i
`sundet-in/1` (lotsen: patrullbåten i farleden girar 20° från stranden) och `ovning-kort/0–1` (periskopet
ropar ut land). `kontroll.py` för sundet, sundet-in, sundet-ut, ovning och ovning-kort: som baslinjen
(ja-boten i ovning-kort median 48 min mot 54, inom gränsen). Lotsen: fartyg som jagar en punkt på land
håller ≥ 5 m vatten (testat 4 frön i sundet och fjorden, minst ~10 m).

| Bot | Nu | Förut |
|---|---|---|
| `konvoj_salva.py konvoj` / `konvoj-kort` | 2 / 0 sänkt | 2–3 / 1–2 |
| `konvoj_salva.py … titt` (skjuter efter titt ≤ 60 s) | 0 / 0 | – |
| `konvoj.py attack` | 1 (convoy_attacked) | 2 |
| `sundet_folj.py --följ` (grindtricket, besättningens verktyg) | 5 klara, bilder i 7 | 5, bilder i 7 |
| `sundet_in.py` passiv / ja / grind | 0 / 0 / 6 (17–32 min) | 0 / 0 / 6 |
| `sundet_ut.py` passiv / ja / ut | 0 / 0 / 5 (19–21 min) | 0 / 0 / 5 |
| `sundet.py --orakel` (smyger genom skärmen, läser sanningen) | 0 klara på 5 h, 1 genom grinden | samma skript före slumpbytet: 0, 2 genom grinden |
| `sundet.py` (samma utan sanningen) | 0 klara, 1 genom grinden | – |
| `jagad_djupt.py` | 8 (29–49 min) | 8 |
| `jagad_kort.py` passiv / ja / fast | 0 / 5 / 7 | 0 / 4 / 6 |
| `kuba_jakt.py` (12 frön) | upptäckt 11, flyget 9, 279 sjunkbomber, skrov skadat 3 | 12, 11, 338, 2 |
| `kuba_flyg.py` | 8 patrol_end, jagarkontakter 0–27, flygkontakter 0–2 | – |
| `ovning.py` | 8 training_done (103–120 min), ingen grundstötning, bestickfel 0,04–0,26 nm | – |
| `ovning_lyssna.py` | lyssning 7–25 min; plottets lösning stämmer i 5, fel i 2 | – |
| `ovning_torped.py ovning` / `ovning-kort` | träff 2 / 3 | – |
| `langvag.py kuba,jagad,konvoj,duell,sundet,arktis` (2026-11-19) | radiogram mast/långvåg/stympat: kuba 0/9/4, jagad 0/0/0, konvoj 1/0/0, duell 6/0/0, sundet 8/2/0, arktis 14/0/0; utfall som ja-boten | före långvågen (bara masten): kuba 10, jagad 1, konvoj 3, duell 6, sundet 8, arktis 14 |
| `starpom.py kuba,konvoj` (kaptenen i centralen direkt, 2026-11-19) | utfall som ja-boten; kuba 2–10 ringningar, 0–2 fara; konvoj 1–9, 1–4 | kuba 2–13, 0–2; konvoj 1–17, 1–4 (med gången 40 s) |
| `starpom.py konvoj,konvoj-kort salva` | konvoj 0 sänkt; konvoj-kort 1 anfallen, 1 neutral sänkt (frö 4) | konvoj 1 sänkt (ja-boten 2); konvoj-kort 0, 1 neutral (med gången) |
| `tma_kvalitet.py` (god/säker) | grova 3,9 %, > 3σ 6,0 % (sundet säker grova 0) | 6,9 %, 10,4 % före q för sicksack; 4,8 %, 7,9 % före golvet för σ |
| `kontroll.py` | som baslinjen efter golvet för σ (konvoj-kort ja uppdaterad efter q för sicksack) | – |
| Efter radion R3–R6 (huvudstaben, slutrapporten, radiospaning, villkorat T-5; 2026-11-19) | som raden "Efter radion R1–R2", utom arktis ja: station_reached median 295 ⇒ 336 min (5 frön; omläggningarna under öppningarna). Ryska talet rent över alla scenarier (133 typer hörda). `baslinje.json` sparad efter detta | se raderna ovan |
| Efter felrättningarna från provspelet (2026-11-18: pingare, bottenkontakt, isekolod för/akter, kortets land) | `kontroll.py` som baslinjen utom jagad ja: escaped 4 ⇒ 6, lost 4 ⇒ 2; arktis-kort ja station 5 ⇒ 4 (±1) | se raderna ovan |
| Efter radion R1–R2 (rapportens innehåll, pejlning efter längd, 2026-11-19) | som raden ovan, utom kuba-kort ja: reported 2 ⇒ 3, patrol_end 2 ⇒ 1 (kort rapport ~22 s pejlas mer sällan) | se raderna ovan |
| Efter larmförslagens 30 s (`ALARM_HOLD_S`, `MAST_ORDERS`, 2026-11-18) | `kontroll.py` som baslinjen utom kuba-kort ja: reported 3 ⇒ 2, report_missed 2 ⇒ 4, patrol_end 3 ⇒ 2 (ja-boten tar nu "djup 60" vid flygradar nära i stället för att "sänd rapport" skriver över larmet; baslinjen uppdaterad). Inom ±1: arktis ja station 6 ⇒ 5, jagad ja escaped 5 ⇒ 4, jagad-kort ja 6 ⇒ 5. 45 korta spel med ja-boten: larmförslag ersatta av rutinförslag 7 ⇒ 0 | se raderna ovan |
| Efter periskopets förstoring (Z1–Z4) | `kontroll.py` som baslinjen utom konvoj-mot (vakten tittar i hög: passiv anfallen 3 ⇒ 4, patrol_end 4 ⇒ 1; baslinjen uppdaterad); `tma_kvalitet.py` god/säker grova 3,9 %, > 3σ 6,0 % (oförändrat); `konvoj_salva.py` konvoj 2, konvoj-kort 2; `sundet_folj.py --följ` 5; `sundet_in.py` grind 6; `sundet_ut.py` ut 5; `ovning_torped.py` träff 2 | se raderna ovan |

Det neutrala fartyget i konvoj-kort frö 4: starpoms kapten sköt mot rätt mål (tankern, plottet 2,0 nm,
sanningen 4,0 nm); salvans raka torpeder gick vidare och träffade handelsfartyget S-3, som sonar hade och
klassat säkert. Ingen varnade för att det låg i skjutriktningen.

Siffrorna nedan är tagna före slumpen per station (`Game.rng_for`, 2026-11-18). Bytet ger varje frö
andra dragningar. `kontroll.py` före och efter (passiv och ja, 8 frön, 14 scenarier): kuba, kuba-kort,
jagad-kort, sundet-in, sundet-ut, konvoj, konvoj-kort, ovning och ovning-kort lika eller ±1; arktis ja
station 6 ⇒ 4 men arktis-kort ja 2 ⇒ 5, jagad ja escaped 4 ⇒ 5, konvoj-mot passiv anfallen 5 ⇒ 3 och ja
5 ⇒ 4, sundet ja 0 ⇒ 1 forced. Skillnaderna går åt båda hållen och är inom vad 8 frön ger; de särskilda
botarna är inte omkörda. `baslinje.json` är efter bytet.

- Periskopet i TMA: varje titt ger, utöver avstånd (σ 8 % + 0,03 nm), kurs (`AOB_SIGMA` efter synlig del)
  och fart (σ 2 kn) som mätningar (`BearingObs.course_obs`/`speed_obs`). En titt vars kurs avviker mer
  än max(20°, 3σ) från lösningen före titten ⇒ målet har girat, TMA börjar om från titten
  (`PlotTeam._look_turn`). Konvoj, titt var 2:a min på 2–6 nm: lösningar säker hade läge median
  0,48 nm, kurs 39°, fart 3 kn fel; nu 0,23 nm, 7°, 0,9 kn (p90 0,5 nm, 41°: girar mellan tittarna).
- Civil trafik (Kuba, `KUBA_TRAFFIC` i `scenario/kuba.py`): tre leder, 1,8 fartyg/h plus 3 från
  start, 9–14 kn, källnivå `140 + fart`. Maskering: neutralt fartyg inom 4° av målets
  bäring adderar sitt brus; ubåt < 100 m inom 0,3 nm från ett handelsfartyg får −12 dB eko
  hos jagaren. Jagaren hittar ja-boten i ~5 av 8 frön, som utan trafik.
- Ubåtsjaktflyg (Kuba, `KUBA_AIR`): första plan efter 40–80 min, 60–90 min över kvadraten,
  45–75 min mellan. Radar: master 6 nm (6 %/svep), ytläge 25 nm. MAD 250 m snedavstånd
  från 60 m höjd (säkert under ~190 m). Passiva bojar DT 8; aktiv boj 205 dB var 20:e s.
  Med flyg: jagaren hittar ja-boten i 9 av 12 frön (7 utan), flyget självt i 8 av 12. Omkört
  2026-11-15 (`kuba_jakt.py`): jagaren 12 av 12, flyget 11 av 12, 338 sjunkbomber, skrovet skadat i 2;
  2026-11-18: upptäckt 11, flyget 9, 279 sjunkbomber, skadat i 3.
- Botten (Kuba): djuphav 1 850–2 350 m, +15 m/nm norrut; bank 120–200 m med kanten 4,5–5,5 nm
  från väst- eller östsidan ⇒ ~15–18 % grundare än 300 m; berg med topp 250–400 m minst 4 nm
  från start; ränna 250–450 m djup. Kortets fel 0,5 nm (Arktis 0,8), berget saknas i 25 %.
  Arktis: slätt 3 300–3 800 m, rygg med krön 900–1 200 m ± 100–200 m.
- Jagare (alla scenarier): död zon under skrovet, ingen eko om horisontellt avstånd < djup/tan 20°
  (200 m ⇒ 0,3 nm), så en djup ubåt tappas i slutet av anfallet. Döv 60 s efter en detonation
  inom 1,5 nm. Jagare hör inte sina egna sidans pingar. Kuba efter detta: ja-boten hittas
  fortfarande 8 av 8, men jagaren tappar och återfinner kontakt 2–20 gånger (förut 1) och
  anfaller 1–19 gånger (förut 2–37).
- Sonarrummets takt: samma kontakts bäring ropas högst var 60:e s (`BEARING_MIN_GAP_S`), annars vid
  5° ändring eller var 5:e min. Pingtakt snabb vid ≤ 13 s, långsam först efter två mellanrum ≥ 20 s
  i rad (en missad ping vänder den inte). Jagade, ja-boten: ~5 rapporter/min under jakten (förut ~11).
- Pingarnas styrka (2026-11-21): en jagarping (230 dB) hörs på 50–100 nm i lugn fart, ekot når bara
  ~4,4 nm. Snabb takt räknas som jakt på oss bara med mottagen nivå ≥ 142 dB (`PING_NEAR_RL`, ~8 nm;
  under skiktet lägger operatören till 7 dB). Svagare: `sonar.ping.fast_far` utan larm, högst var 15:e
  min per pingare. Krig ja, 24 frön: förlorad 2 ⇒ 4 på olika frön (brus), stridslarm 67 ⇒ 60; övriga
  scenarier som baslinjen.
- Sonar publicerar `HuntSigns` vid snabb pingtakt med starka pingar och plask; `Knowledge.hunted()` (5 min). Då
  föreslår vakthavande `off.suggest.shake` (maskins turbin, djup ≤ 220 m, fart = kavitationsfart − 1; före 2026-12-23 `eng.suggest.sprint`)
  i stället för smygmotor, och sonar föreslår inte fart 4 när en kontakt tappas.
- Jagade (`jagad`, `hunted_scenario`): ubåten börjar 45 m, 6 kn, 1,3 nm från bankens
  300-meterskurva på djupt vatten; DD1 2,2–3 nm i norr med färsk kontakt (`start_hunt`), DD2
  7–8,5 nm i söder. Jagarna är `partners` och delar fix (σ + 0,4 nm). `escalate_after=3`:
  skarpa efter tre övningsanfall (~25 min). `leash_nm=1`: släpper jakten när datumet ligger mer
  än 1 nm utanför kvadraten. Mål `EscapeGoal`: 1 nm utanför och ingen jägare med datum
  inom max(1 nm, 3σ) från oss (ett skenmål räknas inte). Navigatören (`exit_route`) föreslår
  närmaste kant, +4 nm straff inom 40° från en hotkontakt, och sträckan där kortet visar grundare än
  300 m (`EXIT_DEEP_M`) räknas dubbelt: över banken kan vi inte springa djupt. 8 frön: passiv 0,
  ja-boten 6 (15 av 24), djupt och fort (turbin 12 kn, 200 m, navigatörens väg ut vid start, ja till
  djupförslag) 8. Utan grundstraffet gick vägen ut ofta över banken och ja-boten klarade 2 av 24
  (vilket förslag som kommer först beror på rapporternas slumpade fördröjning).
- Jagade kort (`jagad-kort`, `hunted_scenario(short=True)`): kvadraten 7 nm, ubåten 2–2,5 nm från
  djupvattensidans kant, DD1 1,4–1,7 nm bort i anfall, DD2 3–3,8 nm bort på djupvattensidan, båda
  skarpa från start; tidsgräns 30 min. 8 frön: passiv 0, ja-boten 4 (24–26 min), djupt och fort
  (navigatörens `exit_route` var 60:e s) 6 (19–27 min); omkört 2026-11-18: 0, 5, 7. Sonar hör jakten efter 6–8 s.
  Medan vi är jagade (`Knowledge.hunted`) föreslår plottet inga TMA-girar, och maskinens sprintförslag
  har alltid med `turbin` (förslaget levereras sent).
- Kust (`seabed.Coast`, `strait_seabed`): land har negativt djup (`Seabed.min_depth` < 0),
  sjökortet ritar land (`░`) och kustlinje. Tidvatten (`environment.TidalStream`, period 12 h 25 min)
  skalar med djupet: `peak·clamp(60/djup, 0,2, 1,5)`; `Environment.current_at(x, y, t)` används för
  alla fartyg och torpeder. Navigatören räknar besticket med `Knowledge.tide_table` (fel ±20 % och
  ±20 min) och lägger 0,3·|tidvatten| per timme på σ. Landvarning (`_land_watch`) föreslår gir när
  kortet visar < 21 m framåt. Fix nära land (land inom 8 nm dag, 5 natt): 30 s / 45 s, σ 0,05.
  Vägen ut (`exit_route`) går aldrig över land; finns ingen rak väg söker den på kortets rutnät.
  Efterklang på grunt vatten (`seabed.shallow_reverb`): aktiv sonar −15 dB vid 0 m, 0 vid 100 m.
  Navigatören tittar 6 min framåt, minst 0,6 nm (förut 1 nm).
- Hamnskydd (`harbor.py`): hydrofoner DT 10, rundstrålande: kustbrus 64 dB plus alla fartyg inom
  5 nm (smygmotor 3 kn hörs < 0,15 nm, turbin 5 kn ~0,5 nm; ett fartyg nära dränker oss). Nät med
  grind ±0,1 nm som är öppen 4 min efter att ett fartyg varit inom 1 nm; hamnlederna har brytpunkter
  (`Lane.via`) så att fartygen går genom grindens mitt. Patrullbåt (`PatrolBoatAI`): ping 196 dB
  (~0,5 nm under skiktet, ~1 nm över), 6 kn, ping var 45:e s i patrull, master inom 2 nm med 1 %/s,
  skärm 1,5–2,5 nm ut. Ett fartyg på väg in inom 6 nm från grinden eskorteras (`escort`, 0,4 nm
  framför) till grinden. Jägare tar aldrig emot ett datum utanför `leash_nm` (gäller även Jagade).
  Förtöjda fartyg (`moored`) driver inte.
- Navigatören `följ S-3`: styr på kontaktens bäring var 15:e s och håller plottets fart (tills
  kaptenen sätter farten själv); `kurs` avbryter.
- Sundet (`sundet`, `strait_scenario`), 7 h, ett fartyg in efter 45–75 min, sedan 0,6/h in och ut
  i lotsfart (6–8 kn). Grindtricket: vänta söder om grinden, `turbin, djup 40, följ S-x` när
  fartyget passerat 0,2–0,45 nm, foto innanför, följ ett utgående fartyg ut. 8 frön: bot med bara
  besättningens verktyg (`sundet_folj.py --följ`) klarar 3 (goda bilder i 6; omkört 2026-11-15 och
  2026-11-18: 5, bilder i 7), samma bot som läser sanningen (`sundet_folj.py` utan `--följ`) 5 (bilder i 8;
  inte omkört). `sundet.py --orakel`, som smyger genom skärmen utan fartyg, klarar 0 på 5 h (genom
  grinden i 1–2, före och efter slumpbytet);
  ja-boten och den som försöker smyga genom skärmen utan fartyg klarar 0. Botarna i scratchpad
  (`follow_bot.py`, `strait_bot.py`).
  Väntläget (första steget, `_harbor_watch`/`_wait_point`): före fotot och utanför nätet föreslår
  navigatören `smygmotor, väntläget`: 1,4 nm ut från nätet åt det håll kortet visar djupast vatten
  (farleden), 0,35 nm vid sidan åt vår sida, ≥ 40 m på kortet; ritas som känd plats `Väntläget`.
  `väntläget` styr dit (5 kn, 3 kn inom 5 nm från nätet) och håller läget i 1–2 kn; `kurs` eller `fart`
  avbryter. Resten (följ, foto, ut) föreslås inte. 8 frön, bara detta förslag: framme i 8 efter
  ~100 min, första fartyget in passerar 0,1–0,6 nm (oftast 0,3–0,55); patrullbåten får kontakt
  under passagen genom skärmen i 7 (passiv bot 3), oberoende av djup.
- Sundet in (`sundet-in`, `strait_scenario(short=True)`): 06:20, vakt 10 min (`smygmotor, väntläget`),
  ubåten startar ~1,4 nm utanför nätet 0,35 nm vid sidan, ett fartyg på väg in 3,0–3,2 nm från nätet vid start
  (passerar väntläget 3–5 min efter överlämnandet), inga fler in. Mål `PhotoGoal`: foto minst god ⇒
  `photo_taken` (ingen utväg). Tidsgräns 35 min efter överlämnandet. 8 frön: passiv 0, ja-boten 0 (följandet
  föreslås inte, kaptenens sak), grindboten (`turbin, djup 40, följ S-x` när fartyget passerat 0,2–0,45 nm,
  `kurs mot ankarplatsen, fart 4, periskopdjup` 0,6 nm innanför, `foto`) 6, på 18–33 min.
- Sundet ut (`sundet-ut`, `strait_scenario(out=True)`): 07:00, startläget byggt direkt: innanför nätet 1,0–1,2 nm,
  0,2 nm vid sidan av farleden på periskopdjup; vakten (4 min) tar `foto` (bilden via bussen) och går till 20 m
  på smygmotor. Ett fartyg ut startar 0,9–1,2 nm bakom oss (passerar 3–6 min efter överlämnandet), inga fler.
  Ute = söder om `Scenario.escape_y_below` (1 nm söder om nätet) och ingen har oss; navigatörens väg ut räknar
  mot linjen. Tidsgräns 30 min. 8 frön: passiv 0, ja-boten 0, utboten (periskoptitt var 60:e s, `turbin, djup 25,
  följ S-x` när fartyget passerat 0,2–0,45 nm, efter 1,2 nm söderut fart 10) 5, på 16–22 min
  (omkört 2026-11-15: 5, på 20–26 min).
- Konvojen (`konvoj`, `convoy_scenario`): 28 okt, krig, 06:30 (dagsljus). Konvoj (2 trupptransporter,
  1 tanker) och 2 eskorter, baskurs 190–230°, start 16–20 nm bort, vägen passerar oss på 1,5–5 nm;
  ordern ger läge (±2 nm) och kurs avrundad. Mål `StrikeGoal`: minst ett mål sänkt och ingen
  jägare har oss 10 min efter senaste sänkningen ⇒ `convoy_attacked`; alla mål > 8 nm och förbi oss
  ⇒ `convoy_missed`. Kuba-trafik och flyg finns kvar. Träffytan är skrovets ellips (`weapons.HULL_M`,
  halva längden och bredden per typ, plus `FUZE_M` 10 m; sedan 2026-11-22, förut en cirkel med halva längden). Salva (`salva S-x`, `eld tub 1-3 mot S-x`):
  raka torpeder i solfjäder, avstånd vid målet = lägesfelet (σ avstånd, fart, kurs under gångtiden)
  inom 0,08–0,25 nm; hel eller inte alls (alla tuber prövas före första avfyringen, `_refusal`),
  omvänt intervall (`3-1`) = samma tuber. Sonar håller isär okända pingare på en utjämnad bäring (grind 8° + 0,15°/s sedan förra pingen, högst 20°). 8 frön: passiv 0, ja-boten 0,
  bot med besättningens verktyg (periskop var 4:e min, `anfall`, salva mot klassad transport/tanker
  inom 3 nm, sedan djupt bort) 3 (och 1 neutral sänkt). Boten i scratchpad (`convoy_bots.py`).
- Konvojen kort (`konvoj-kort`): konvojen 13–15 nm bort, vakt 35 min (periskopdjup, fart 3, svep var
  4:e min), sedan 45 min. 8 frön: plottet har konvojen vid överlämnandet i alla, 5–9 nm bort, ingen
  eskort har oss; första förslag 0–3 min efter; ja-boten i skjutläge i 4 (9–34 min). Bot som skjuter
  `salva` (upprepad) mot klassad transport/tanker ≤ 3 nm med lösning ≥ osäker: sänker 1 på 28 min
  (samma bot i `konvoj`: 1, på 69 min). Uppvärmningen tar ~5–8 s. Efter plottets periskoprättelse:
  `konvoj` 2 av 8, `konvoj-kort` fortfarande 1 av 8 (omkört 2026-11-15 med `konvoj_salva.py`: `konvoj` 3
  av 8 på 57–60 min, `konvoj-kort` 2 av 8; `konvoj.py attack` 2 av 8); boten skjuter på gamla lösningar (titt var 4:e min,
  ben på 5–10 min). Titt före skottet (vakthavande, ≤ 3,5 nm, var 90:e s) byggd 2026-11-18. 8 frön 2026-11-18,
  efter processbruset för sicksack: `konvoj_salva.py` konvoj 2, konvoj-kort 0; med `titt` (skjuter bara efter
  en titt ≤ 60 s) 0 och 0 (eskortens radar håller oss oftast under periskopdjup); `konvoj.py attack` 1.
  Salvaboten skjuter mest på osäkra lösningar, med 1–4 nm avståndsfel.
- Konvojen motanfall (`konvoj-mot`, `convoy_counter_scenario`): ledpunkten 1–2 nm före tvärs, vi 1,8–2,4 nm
  vid sidan. Vakten (`_CounterattackWatch`): periskopdjup, titt var 60:e s, `salva` (två gånger) mot
  stort fartyg med lösning ≥ god, ≥ 60 s sedan senaste gir, titt ≤ 60 s gammal, fart ≤ 20 kn, ≤ 2,5 nm;
  överlämnar när torpedrummets gångtid − 45 s gått (2–4 min in) och sätter `patrol_end` +30 min. Har ingen
  eskort oss då ger närmaste eskort färsk kontakt (σ 0,1 nm, torpedbanorna). Eskortens koppel 6 nm.
  Eskorternas ping hittar oss på 1,3–1,9 nm även under skiktet, så att gömma vakten går inte.
  8 frön: vakten skjuter i 8 (frö 3 först sedan ett mål med neutralt fartyg i banan prövas igen efter 90 s;
  frö 0–15: 15, i frö 11 skadar en kollision periskopet och journalen säger ingen salva), träff i 6 (25–155 s efter överlämnandet); passiv 3, ja-boten 4,
  djupt och bort (turbin 12 kn, 200 m, bort från hotet) 6 (omkört 2026-11-15: passiv 5, ja 5, bort 6).
- Eskorter (alla konvojer): en eskort med egen kontakt ≤ 40 s gammal och < 0,8 × den jagandes avstånd till
  datumet tar över jakten (`_closer_than`); i anfall går eskorten `SPEED_CLOSE` tills den är 1 nm från
  datumet (förut anfallsfart 15 kn hela vägen, så den hann sällan fram innan kopplet släppte).
- Kvadrat 7 kort (`kuba-kort`, `kuba_short_scenario`): jagaren 3–4 nm bort i patrull (övningsbomber), vakt
  15 min (smygmotor 3 kn på 100 m, gir +70° efter 7 min), sambandstillfälle 5 min efter överlämnandet i 15 min,
  sedan 10 min. Flyget efter 5–10 min. Mål `ReportGoal`: rapport sänd inom fönstret (`last_report_t`)
  och, när fönstret stängt, ingen jägare med datum σ ≤ 0,5 nm på oss (`_hunting_us(max_sigma=...)`; pejlingen
  av sändningen, σ 1,5, räknas inte) ⇒ `reported`; ingen rapport ⇒ `report_missed`. Radion (`report_required`):
  väntar (`radio.wait`) så länge plottet har en hotkontakt ≥ osäker närmare än 5 nm (`RADIO_SAFE_NM`), föreslår
  antenndjup när den gått längre bort (`radio.clear`), sedan periskopdjup och `sänd rapport` (inte när vi är
  jagade). Förvarningar under vakten ges igen vid överlämnandet. Sonar föreslår inte skiktet medan radion
  behöver masten (`RadioStation.needs_mast`), utom när vi är jagade. 8 frön: plottet har jagaren vid
  överlämnandet i 7, passiv 0, ja-boten 4 (rapporten sänd i 7).
- Packis (`ice.py`): rutor 0,05 nm, flerårsis 2–4,5 m, kölar 8–25 m (6 % 30–45 m),
  170 råkar, 28 polynyor ⇒ ~4–5 % öppet vatten, en öppning ungefär var 30:e minut
  i 5 kn. Tornets topp 13 m och skrovets 8 m över kölen. Tunn is ≤ 1 m bryts i
  ≤ 2 kn på 40 s. Isdrift 0,25 kn mot 200°. Isbrus 50 dB (fast is) till 72 dB.
- Arktis: generatorn 142 dB, US-ubåt 125 + 1,5·fart med DT 0 och egenbrus 48 + fart.
  Mål: ytläge inom 1,5 nm från Nord-7. Ja-boten når målet i 9 av 12 frön (omkört 2026-11-15 efter
  plottets ärliga kvalitet; förut 7, ännu tidigare angivet ~10).
- Arktis kort (`arktis-kort`, `arctic_scenario(short=True)`): stationen 3,6–4,2 nm norrut vid start, vakt
  20 min (`kurs mot Nord-7, djup 60`), alltså 1,7–2,6 nm kvar vid överlämnandet; nödsignalens läge känt
  (σ 0,6). US-ubåten 5,5 nm från stationen vid start (2,5–5 nm från oss vid överlämnandet, oftast ohörd).
  Branden 5–12 min efter överlämnandet, tidsgräns 35 min. Navigatörens sökspiral runt stationen och
  maskinens förslag att ventilera vid en öppning tar inte över när vi är på väg upp (beordrat djup ≤
  periskopdjup). Uppstigning stilla ~0,25 m/s, därför 60 m. 8 frön: passiv 0, ja-boten 2.
- Brand (arktis, 40–110 min): rök 0,0009/s medan det brinner (7–13 min), sedan
  +0,2/h tills ventilation (−0,02/min på periskopdjup, −0,05/min i ytläge). Rök 1,0 = förlorad.
  Röken sänker `effective_skill()` med upp till 50 %.

