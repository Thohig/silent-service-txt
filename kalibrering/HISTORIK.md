# Kalibreringens historik

Äldre mätningar ur `kalibrering/README.md`, flyttade hit ordagrant 2026-12-26 i samma ordning, med samma rubriker och datum. Värdena som
gäller, varför, och de senaste siffrorna står i `README.md`; säger en text här något annat är det `README.md` och koden som gäller. "Ovan" och
"nedan" kan syfta på den filen. Siffrorna räknas inte om. De kursiva raderna är
tillagda vid flytten, där en tabell annars stod utan sin inledning.

## Kalibreringsbotar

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

*Världsoraklet (`varldsorakel.py`):*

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

Provspel 2026-11-25: `kaos.py` alla 22 scenarier, frön 101–102, 90 min (inga anmärkningar; loggarna lästa för
hand gav nödblåsningen under is och sonar mot land i Clyde), `skytt.py lyssna alla 101-102 150` (inga larm).

Provkörda 2026-11-15 med ett frö var. Alla gick utan fel. `konvoj.py` och `kuba_jakt.py`
kördes bara 45 s utan fel, eftersom de har fasta frön och tar lång tid.

## Snabbmätningen och dötiden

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

Mätt 2026-12-21 (ja-boten, frön 1–2, 6 h, speltid och inom parentes väggtid i tid 10):

| Område | Median | p95 | Längsta | Utan vikt: p95, längsta | Händelser (12 h) |
|---|---|---|---|---|---|
| karibien | 2 min (0:13) | 14 min (1:22) | 28 min (2:46) | 47 min, 82 min | kontakt 19, order 3, telegram 19, förslag 64, larm 71, vikt 340 |
| clyde | 3 min (0:18) | 18 min (1:47) | 78 min (7:49) | 59 min, 85 min | kontakt 11, order 0, telegram 7, förslag 56, larm 54, vikt 252 |

Clydes längsta lucka var 78 min speltid (nästan 8 min väggtid) i frö 1, där båten var jagad bara 5 % av tiden.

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

## Profilering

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

## Beredskap och stridslarm

*SL1 (`stridslarm.py`), ja-boten och den passiva, nio korta scenarier 2 h (frön 200–207) och tre hav 4 h (200–204):*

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

## Siffrorna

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

*Riktmärkets utgångsläge (M3b, 2026-12-17, `varld.py riktmärke`, frön 1–8; karibien 24 h, krig 14 h; måtten förklaras i `README.md`):*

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

**Stampvinkeln (2026-11-24, baslinjens commit 70832d5):** `kontroll.py` (35 min): krig ja hemma 4 ⇒ 7 av 8 (frön 0, 4, 5;
förlorad median 513 ⇒ 337 min, ett frö), jagad ja undkom 6 ⇒ 7, duell ja undkom 3 som förut men median 54 ⇒ 93 min,
duell-kort ja förlorad 4 ⇒ 5 (3 i en körning med brant vinkel också uppåt: brus). Första versionen gick brant också uppåt:
konvoj-mot ja anfallet 4 ⇒ 2 (frö 0: uppåt mot periskopdjupet 21°, slammer, eskorten hörde oss och salvan kom aldrig
iväg; `skillnad.py konvoj-mot 0`); med brant bara nedåt 4 som förut. Baslinjen sparad (commit 3b5637c).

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

**Sjögången och vädret (2026-11-19, V1–V5, `kontroll.py`, 8 frön):** alla scenarier som baslinjen utom
konvojerna, som nu går i Beaufort 5 (4–6 med vädret): `konvoj` ja convoy_missed median 112 ⇒ 149 min (alla
8 missar som förut), `konvoj-mot` passiv convoy_attacked 4 ⇒ 2 och patrol_end 1 ⇒ 4, ja convoy_missed median
21 ⇒ 28 min. Kuba med vädret (3 → 4 efter 2 h), jagad, övning, sundet, arktis och duell oförändrade (B ≤ 3
ger samma brus, radar och σ som förut; övning och sundet fick background_noise +2,5 dB för att vara det vid
2). Baslinjen sparad för konvoj, konvoj-kort och konvoj-mot. `konvoj_salva.py konvoj-kort 8`: 1 sänkt
(frö 2), 1 neutralt (frö 4, som förut), mot 0–2 förut. Ja-boten i konvoj-kort (4 frön): trimmaren
föreslår fart 6 på väg upp till periskopdjup i 3 av 4; med ja bröt tornet aldrig ytan
(utan förslaget före djupet bröt det i 2 av 4).

**Trim (2026-11-18, TR4):** efter trimmen (`sim/trim.py`, trimmaren) ger `kontroll.py` samma utfall som
baslinjen i alla scenarier (passiv och ja-boten, 8 frön; inget flyttat ≥ 2 av 8 eller ≥ 25 % i tid).
Arktis med ja-boten (`test_icemap`, 6 h): drivstationen 5–6 av 8 och öppet vatten 8 av 8, mot 5 och 8 utan
trim; utan regeln att barlasten bär lodräta djupändringar i låg fart och att trimmaren väntar med sina
förslag när ett annat väntar blev det 2 av 8 och två kvävda (uppstigningarna under öppningarna gick för
långsamt, och trimmarens förslag tog platsen för navigatörens).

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
