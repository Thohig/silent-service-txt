# Utredning: flera ubåtar i samma värld (2026-12-16)

> Fortsättning: en bestående gemensam värld i stället för scenarier, `docs/historik/VARLDEN.md`.
>
> **Byggd.** `sim/sea.py` (`Sea` äger världen, ett `Game` per båt), `World.boats`, rummet och takten i `sim/net.py`. Läge A blev världens hav
> (`server/omrade.py`), läge B rummet `duell-ovning` och övningsduellen i Norska havet; läge C byggdes inte. Rummen med kod går i lobbyns process,
> och en egen process har bara världens hav (jämför § 9). § 2 beskriver koden före ändringen.

Fortsättning på `docs/historik/FLERSPEL.md` (steg 4 där). Frågan: flera spelare, var och en med sin ubåt, i samma
hav; de får möta varandra men behöver inte. Servern står hos Hetzner. Den här utredningen ändrar ingen
kod. Den beskriver vad som måste ändras i `sim/`, hur "valfritt att interagera" kan se ut i spelet, hur
servern ska byggas och i vilken ordning. Inget ska byggas innan kaptenen sagt ja till en väg.

## 1. Kort svar

Det går, och det passar spelets idé bättre än en delad båt: varje spelare är kapten på sin egen båt med
sin egen besättning, och den andra spelaren är för besättningen bara ett ljud i hydrofonerna, ett
radiogram från staben eller en skugga i periskopet. Sanning och kunskap hålls isär precis som i dag:
varje båt har sin egen `Game`, `Knowledge`, rapportkö och sina egna stationer, och bara världen (`World`) är
gemensam.

Kostnaden ligger i sanningslagret, som i dag har exakt en egen ubåt, och i tiden, som är gemensam för hela
världen. Det är 4–6 steg i samma storlek som de större stegen hittills (som duellen eller trimmen).
Kalibreringen och fingeravtrycket visar efter varje steg att spelet för en ensam spelare är oförändrat.

## 2. Vad i koden som antar en enda ubåt

Räknat 2026-12-16: `world.own`/`w.own` förekommer på cirka 80 ställen i `sim/`, i dessa filer:

| Var | Vad det gör med egen ubåt | Ändringen |
|---|---|---|
| `world.py` (16) | rörelse, grund, is, ytläge, `tl_to_own`, `background_at_own`, slutet | `boats` i stället för `own`; akustiken tar mottagaren som argument (`tl_to(boat, …)`) |
| `weapons.py` (15) | avfyring, tråden, skenmål, fiendens målsökare väljer bland `[own]`, kärnladdningen | avfyrande båt som argument; målsökare väljer bland alla båtar; kärnladdningen träffar alla |
| `sonar.py` (7) | lyssnar från egen position, egna torpeder, döda sektorn | lyssnaren som argument; "egen torped" = avfyrad av den här båten |
| `enemy.py` (5) | jagaren lyssnar, ser master, pejlar radio, pingar mot `own` | alla båtar är mål (se avsnitt 5) |
| `theatre.py` (6) | krigsskådeplatsens uppgifter läggs ut kring oss | uppgifter per båt, eller gemensamma (avsnitt 4) |
| `goals.py` (6), `World._check_outcome` | målen och slutet gäller världen | mål och utfall per båt (avsnitt 6) |
| `air.py`, `helo.py`, `harbor.py`, `traffic.py`, `fishing.py`, `ice.py`, `seabed.py`, `collision.py`, `arctic.py` | flyg, helikopter, hamn, trafik och fiske kring oss, kollisioner, grund | närmaste båten eller alla båtar |
| `stations/base.py` | `Station.own` = `game.world.own` | `Station.own` = båtens `OwnShip`; stationerna själva ändras inte |
| scenarierna (~10) | startplatsen, kända positioner | startplatser per båt |
| `truthlog.py` | loggar egen ubåt | alla båtar |

Det är mest mekaniskt: där det står `world.own` ska det stå "den här båten" (ett argument) eller "alla
båtar" (en slinga). Stationerna når redan sin båt genom `Station.own`, så de ~25 stationsmodulerna
behöver nästan inte röras. `K-114` står 82 gånger i `sim/` (ordern, sluttexterna, fraser); med flera
båtar behöver båtens namn bli ett fält på `Scenario`, eftersom två spelare inte båda kan vara K-114.

Vad som blir över när en båt läggs in i världen: `OwnShip` har system (reaktor, trim, skador, läckor) som
andra fartyg saknar, och det ska den andra spelarens båt också ha. Båda är därför `OwnShip`, och för den
andra båtens besättning är den ett vanligt mål: den strålar ljud (`radiated_level`), har målstyrka för
pingar, kan sänkas och kan kollidera.

## 3. Ny uppdelning: `Sea` äger världen, `Game` äger en båt

I dag äger `Game` sin värld och tickar den. Med flera båtar:

- **`Sea`** (ny, tunn, i `sim/`): äger `World` och båtarnas `Game`. Ett tick: världen ett steg (som i
  dag), sedan varje båts stationer och rapportkö i fast ordning (anslutningsordning), sedan utfallen.
- **`Game`** blir båtens samordnare: kunskap, buss, stationer, förslag, loggbok, vyer. Allt som `ui/`
  använder finns kvar där. Med en enda båt är `Sea` bara ett skal runt `Game`, och spelet ska ge samma
  rapporter för samma frö (`kalibrering/fingeravtryck.py`).
- **Slumpen:** världens ström som i dag, och stationernas strömmar (`rng_for`) per båt med båtens nummer
  i nyckeln. Ordrarna loggas med tick och båt; samma frö + samma orderlogg ⇒ samma spel. Det gör
  `skillnad.py` och oraklet användbara också för spel med flera båtar.

## 4. "Valfritt att interagera": tre lägen för ett rum

Den som öppnar ett rum väljer läge. Inom läget är mötet frivilligt på det sätt havet gör det frivilligt:
den som vill undvika den andra båten kan göra det med fart, djup och avstånd.

### A. Samma hav, egna order (förslaget att börja med)
Alla båtar är sovjetiska, i samma scenario och område men med var sin startplats och var sin order
(samma scenario kan ge olika uppgifter: den ena spanar, den andra anfaller konvojen).

- **De hör varandra.** Sonar klassar den andra båten som en ubåt i undervattensläge, som vilken ubåt som
  helst: "Ubåt i bäring 245, okänd nationalitet". Besättningen vet inte att det är en kamrat förrän
  staben säger det. Ingen spelares namn finns någonsin i en rapport (princip 3).
- **Samarbete går genom staben.** Den som sänder en kontaktrapport (`dispatch.py`) får den vidare till de
  andra båtarna vid deras nästa sambandstillfälle, som ett telegram och en känd position
  (`PositionReported`, finns redan för orderns positioner), med den kvalitet rapporten hade och med
  fördröjningen sambandet ger. Staben kan också säga var en egen båt opererar ("B-xx i kvadrat 8"),
  med samma osäkerhet. Det är realistiskt, ingen ny order och inget nytt system: radion och huvudstaben
  finns. Undervattenstelefonen används *inte* för det (avslaget: "undervattenstelefon i fler scenarier").
- **Fienden är gemensam.** Den som anfaller väcker jagarna för alla: en jagare som jagat en båt är redan
  vaksam när nästa kommer. Det är där samarbetet och tävlingen märks mest.
- **Vådaskott är möjligt.** En torped mot "okänd ubåt" kan träffa kamraten. Torpedrummet frågar en gång
  före skott mot en ubåt som plottet inte identifierat (`confirm_once`, samma mekanism som i fredstid).
  Det är spelarens beslut, inte besättningens förslag (princip 5).

### B. Övningsduell (båt mot båt, utan skarpa vapen)
Två sovjetiska båtar på övning mot varandra, med övningstorpeder (`TorpedoSpec "övning"`, ingen
stridsspets, går under målet; `passed` håller redan närmaste passage per fartyg). Övningsledningen
(staben) räknar en passage inom en viss sträcka som träff. Ingen amerikansk sida behövs, och scenariot
`ovning` har redan mål och slutrapport för torpedövning. Det är den billigaste riktiga duellen.

### C. Skarp duell, sovjetisk mot amerikansk
Den ena spelaren i en amerikansk ubåt. Det kräver en amerikansk besättning: samma stationer men andra
fraser (engelska i stället för ryska i talet), andra vapen (Mk 37), andra sensorer och en annan order.
Mycket arbete för en enda konstellation; utanför detta förslag.

### Inget av: osynliga spöken
"Samma hav men de andra syns inte" är inte samma värld, bara parallella spel. Och "skilda tider när
båtarna är långt isär, sammanfogade när de möts" (tidsbubblor) blir orimligt i en värld där fiendens
jagare, väder och trafik är gemensamma. Båda avstås.

## 5. Fienden med flera båtar att jaga

Jagaren (`DestroyerAI`) håller ett datum, inte en båt: den vet bara var något hördes eller sågs.
Det är bra, för det betyder att den inte behöver veta vilken båt den jagar. Ändringen:

- Passivt, master, radar, radiopejling och pingar prövas mot alla båtar (`_passive`, `_masts`,
  `_emissions`, `_ping` har listan `[world.own, *skenmål]`; den blir `[*båtarna, *skenmål]`).
- Ett nytt datum ersätter ett gammalt bara om det är bättre eller nyare (`_set_datum` gör så redan).
  Två båtar nära varandra kan då dra jagaren mellan sig, vilket är realistiskt och kan utnyttjas.
- `World._hunting_us(ai)` blir "jagar den här båten": datumet ligger nära den (`HUNT_NEAR_NM`).
  Stridslarmet och tystnaden i båten bygger på besättningens egen kunskap och ändras inte.
- Fiendens torped (Mk 37) söker den båt den hör bäst.
- Sjunkbomber skadar alla båtar inom räckvidd; en båt som ligger tyst nära en jagad kamrat kan få bomber.

Kalibreringen för en båt ändras inte; för två båtar behövs nya riktmärken (hur ofta jagaren tappar
båda, hur ofta den sänker någon) med samma botar i `kalibrering/`.

## 6. Mål, slut och den som sjunker

- **Utfall per båt.** `World.end` sätter i dag ett utfall för världen. Det blir ett utfall per båt
  (`Sea` frågar målen per båt), och världen går vidare tills alla båtar har slutat, eller patrulltiden
  är slut (`patrol_end` gäller alla).
- **Världens slut** som gäller alla: kärnladdningen (`NuclearFired`), sänkt neutralt fartyg (patrullen
  avbryts för alla; staben kallar hem) och i fredstid den första sänkta fienden (`PeaceBroken`).
  Det betyder att en spelare kan avsluta spelet för de andra. Det är ärligt mot 1962 och står i rummets
  beskrivning; den som inte vill det väljer läge B.
- **Sänkt eller tvingad till ytan:** spelaren ser slutrapporten och kan stanna och lyssna (loggboken och
  översikten) men inte ge order, eller lämna rummet.
- **Kärnladdningen:** träffar alla båtar inom räckvidd, också kamraterna. Kärnvapenrådet bör säga det
  ("B-xx kan vara i området"), men bara om staben sagt var den är.

## 7. Tiden

Världen har en klocka. Tidskomprimeringen (1–60×) och sömnen i hytten gäller alla båtar.

- **Rummets skala är den lägsta som någon spelare begärt.** Kaptenens `tid 10` blir en önskan; servern
  kör i den lägsta. Huvudraden visar både den egna önskan och rummets tid ("TID 10 (rummet 1)").
- **Ett larm hos någon sänker till 1× för alla.** Det är redan så för en båt (`set_time_scale(1, "larm")`).
  Med flera båtar betyder det att den som är jagad bestämmer takten, vilket är rätt.
- **Sömnen:** kaptenen kan gå till hytten och sova som i dag (starpom har befälet), men snabbspolningen
  gäller bara när alla sover eller har önskat hög tid. Annars sover han i realtid.
- **Följd:** långa scenarier (konvoj, krig, Arktis) tar timmar i realtid när någon är jagad. De korta
  varianterna (`-kort`, 20–40 min) passar bättre som första rum.
- **Uppvärmningen** (`Warmup`) körs för alla båtar samtidigt innan rummet startar, med en pilot per båt.
  Den som ansluter sent får en båt vid områdets kant utan uppvärmning, som en lång variant börjar.

## 8. Den som tappar anslutningen

Starpom finns redan och kan ha befälet (`FirstOfficer.in_command`, `sim/stations/starpom.py`). När en spelare tappar
anslutningen tar starpom befälet, som när kaptenen går till hytten, och besluten fattas som då
(`on_suggestion`). När spelaren kommer tillbaka får hen lägesrapporten (`off.briefing`) och befälet.
Efter 15 min utan anslutning går båten ut ur området (navigatörens utväg) eller ligger kvar; det är
rummets inställning.

## 9. Servern hos Hetzner

Samma grund som i `docs/historik/FLERSPEL.md` (servern äger spelet, webbsidan på GitHub Pages ritar, ljud och tal
i webbläsaren). Med flera båtar tillkommer:

- **En process per rum.** En lobbyprocess (aiohttp) tar emot `wss://`, sköter rumskoder och startar ett
  rum som en egen Python-process; anslutningarna förmedlas över en lokal socket. Skälen: ett rum med fyra
  båtar i 60× kör ~240 båttick i sekunden, och Pythons GIL låter bara en kärna arbeta per process; ett
  fel i ett rum fäller inte de andra; och en ny version kan driftsättas utan att avbryta pågående rum
  (nya rum får den nya koden, gamla rum kör klart på sin).
- **Kapacitet:** mätt på Macen 0,2–2 ms per båttick. Räkna 3–4× långsammare på en delad vCPU. En CAX11
  (2 vCPU ARM, 4 GB) eller motsvarande räcker för ett tiotal rum med några båtar var i realtid. Priserna
  och tillgången: se `docs/historik/FLERSPEL.md` (CAX11 5,99 €/mån exkl. moms och IPv4 sedan juni 2026; de
  billigaste planerna har periodvis inte gått att beställa).
- **Protokollet:** per båt som i `FLERSPEL.md` (`RemoteGame`: ordrar in, ögonblicksbild, vyer, rapporter
  och ljudhändelser ut). Servern skickar bara det spelarens `Game` bygger ur kunskapen; ett test vaktar
  att inga sanningens id:n eller andra båtars namn går ut.
- **Orderloggen** sparas per rum (båt, tick, text) tillsammans med fröet. Det räcker för att spela om ett
  rum lokalt, felsöka med `skillnad.py` och sanningsloggen, och den innehåller inga personuppgifter.
- **Rummet** har ingen spelarlista med namn i spelet: båtarna har skrovnummer (K-114, B-xx …) som servern
  delar ut. Rumskoden ges vidare utanför spelet.
- **Menyn:** huvudmenyn får "Gemensamt hav" med skapa/anslut och rumskod. Ingen ny vy.

## 10. Vad som krockar med reglerna i CLAUDE.md

- **Princip 1–5** håller: varje spelare har sin besättning, kunskapen byggs bara av sensorerna, inga
  vapenförslag. Torpedrummets fråga före skott mot en oidentifierad ubåt är en fråga, inte ett förslag.
- **Princip 6:** fast tidssteg och seedad slump håller; spelet blir reproducerbart med orderloggen i
  stället för bara fröet.
- **Riktlinjen "högst en ny order per system":** inga nya order behövs i läge A och B. `tid` ändrar
  betydelse (en önskan).
- **"Inga nya vyer"** håller. Rummet är en del av huvudmenyn.
- **Avslaget "undervattenstelefon i fler scenarier":** används inte för samarbete; staben förmedlar.
- **Avslaget "tjänsteblad":** inga resultat sparas mellan rum.

## 11. Förslag till ordning

1. **Gränssnittets protokoll** (byggt 2026-12-17) (steg 1 i `FLERSPEL.md`): `RemoteGame`, läckan i `ui/app.py`. Behövs
   oavsett.
2. **`Sea` och båten som argument, med en båt.** (byggt 2026-12-17) `World.boats` med en båt, akustik och vapen med
   mottagare/avfyrare som argument, `Game` slutar äga världen. Fingeravtrycket och baslinjen oförändrade.
   Störst och tråkigast, men utan risk för spelet.
3. **Två båtar lokalt** (byggt 2026-12-17 som läge B, övningsduellen `duell-ovning`, med server på samma dator:
   `server.py`, `main.py --anslut`; läge A med fienden mot båda återstår). **Läge A.** Startplatser per båt, båtens namn i scenariot, utfall per båt, fienden
   jagar alla, tiden som lägsta önskan. Två `Game` i samma process och en bot på var sida; nya larm i
   oraklet (vådaskott, jagaren tappar båda, en båt som avslutar för den andra). Provas med `konvoj-kort`.
4. **Staben förmedlar** (byggt, `campaign._relay`, `sim/svaret.py`) rapporter och egna båtars positioner till de andra båtarna.
5. **Servern hos Hetzner** (byggt, `docs/SERVER.md`)**:** lobby, rum som processer, rumskod, starpom vid tappad anslutning, Caddy,
   driftsättning från GitHub Actions.
6. **Läge B, övningsduellen**, som eget scenario med övningstorpeder (byggt 2026-12-17, se steg 3).

Steg 1–2 lönar sig även om resten inte byggs: gränssnittet och sanningslagret blir tydligare. Efter
steg 3 syns om två båtar i samma hav är roligt utan nät; det bör avgöra om steg 5 görs.
