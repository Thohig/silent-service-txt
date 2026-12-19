# K-114 – att göra

Konkreta öppna uppgifter: sådant som behöver köras om, provas, utredas eller beslutas. Idéer som
inte är beställda står i `docs/IDEER.md`. Uppdaterat 2026-11-26. Ta bort det som blir gjort
och för in det i rätt dokument (CLAUDE.md, `docs/system/`, `kalibrering/README.md`).

## Köra om

Inget just nu.

## Prova för hand (riktig terminal, macOS)

Webbversionen provad av kaptenen 2026-11-22: fungerar bra. Byggt 2026-11-24 och bara provat huvudlöst
(`run_test`, skärmbilder):
- Loggboken som lager (2026-11-25): PageUp/PageDown/Esc i Terminal på macOS och i webbläsaren (bläddrar sidan i
  stället, eller når tangenten spelet?). Räcker loggremsan med 7 rader under översikten i 80 × 24?
- Utsikten (2026-11-25): bryggans panorama, ↓ kikarens okular och ↑ tillbaka i ytläge; periskopbilden under ytan.
- Bandet i Clyde (2026-11-26): "kurs … för att skära av den" och "vi hinner inte ikapp"; känns det rätt, och borde
  sonar då föreslå något (vänta vid farleden)?
- Torpedlarmet (2026-11-26): en torped som tystnar tidigt håller larmet i upp till 12 min ("håll farten"); blir det
  för länge i 28 knop när den faktiskt är borta?
- Radion i kuba-kort och konvoj-kort (2026-11-25): "väntar på djupet" på en jagare med dålig lösning, och
  `radio.closing` 5 min före stängning; för försiktig, eller lagom?
- Huvudskärmen: översikten med loggremsan (9 rader) i ett vanligt terminalfönster och i webbläsaren. Räcker
  remsan för att följa rapporterna, eller behövs fler rader? Är sjökortet i översikten lagom inzoomat?
- Centralen i helskärm (`central`, Tab): instrumenten och lutningsmätaren i fart, snabbtelefonens lampor när
  stationerna talar.
- Talnivån med Milena: blir `tal viktigt` lagom, saknas något som borde höras (ändra `ROUTINE_TYPES` i
  `ui/audio.py`), och låter "Есть" som kvittens rätt? Mät före och efter med `kalibrering/talniva.py --typer`
  (i jagad-kort läses sonarens "pingarna mycket starka" och maskins slammer mest på nivån viktigt).
- Stampvinkeln i spel: lutningen vid djupbyte, "Brant vinkel" och slammer under jakt.
- Skadekontrollen (2026-11-25, bara huvudlöst): läckor, länsning i tystnad, `reparera`, fastnat djuproder och
  det sänkta provdjupet under en riktig sjunkbombning (jagad, krig). Blir det för mycket larm i följd?
- Genomskärningen med vatten i avdelningarna och de gula skotten, centralen som text i 80 × 24.
- Ljudet ombord: läckan, droppet, pumparna, reparationens slag och den tysta filningen; lagom starka i mixern
  och i webbläsaren?
- Livet i världen: regn (sonars smatter), dimma (periskopet, bryggan, mistlurarna), vraket (fix med ekolodet,
  gömma sig bredvid), trålen (`trawl.caught`), helikoptern (`sonar.dip`), B-36 i kuba. Kollisionen på
  periskopdjup och jagarens ramning.

## Utreda

- Förlusterna i världspatrullen efter M3b 3.11 (2026-12-19, kaptenen sa kör på; tas efter 3.13, före eller efter
  slutmätningen 3.14): ja- och verktygsboten förlorar 10 av 16 på 24 h (3.10: 4 och 8), mest i jaktgruppernas sökande.
  Utred om det är botarna som flyr dåligt (ja-boten säger ja till allt) eller jakten som är för hård, och mät om
  riktmärket ska räkna en lång jakt som dötid. Siffrorna i `.matning/3-11-ratt` och `kalibrering/README.md`.
  Efter 3.12 (`.matning/3-12-slut2`): ja 8, verktyg 12 av 16 (andra frön); jaktubåten sköt aldrig.
  Efter 3.13 (`.matning/3-13-slut`): ja 12, verktyg 8 av 16; jakten är 48 och 66 % av speltiden, mest av områdets
  patrulljagare (`PD`, flera samtidigt; lokalt verktyg frö 11 jagad 1 379 av 1 440 min), några timmar av
  blockadlinjens jagare. Det är det som står mellan riktmärket och målet (30 %, 20–30 min).
  Slutmätningen 3.14 (`.matning/3-14-botar`, frön 1–8): ja förlorad 5, verktyg 3 av 8; jakten är 47 och 76
  procentenheter av den långa dötiden (62 och 80 %), beredskapen "stark" från 10–12 h.

- B-36 som hålls nere i världspatrullen (M3b 3.12): i två spel av 32 hölls den nere 7 gånger på ett dygn, och staben
  säger det varje gång. Pröva för hand om telegrammen blir tjat (en gång per nedhållning, eller bara den första på
  några timmar) och om B-36 borde gå ifrån platsen där den hölls innan den snorklar igen.

- Flerspelsklientens loggbok efter en omladdad sida (M4.14): bara ordern kommer tillbaka, för `hello` bär ingen
  historik och loggen bor i sidan. Minst telegrammen (`Knowledge.telegrams`, utan våra egna rapporter) kunde gå genom
  `GameView`; hela loggboken hör ihop med att patrullens loggbok sparas (M5).

- Övningsduellen (`sim/scenario/duell_ovning.py`): ordern ger det sanna avståndet och väderstrecket till den
  andra båten. Stabens startplats (`known_positions`, σ 1,5 nm per axel) kan ändå hamna nästan på oss, sett
  2026-12-17 som "0,3 sjömil ± 1,6". Navigatören föreslår då kurs mot vår egen position. Antingen dras felet så att
  platsen stämmer med ordern, eller så säger ordern också "osäkert". Vänta tills M2 (spara världen) är inne, eftersom
  den rör `sim/`.

## Beslut som väntar på kaptenen

- Världspatrullens dötid efter M3b (3.14, `docs/PLAN_VARLDEN_D3.md`, rapporten efter M3b): målet (30 %, 20–30 min) är
  inte nått, och nästan allt är jakt. Förslagen: (1) räknas jakten som dötid (jakttecknen som stunder, eller dötiden
  mätt utanför jakten: ja 15 %, verktyg 4 %)? (2) patrulljagaren i anfall ger upp efter en tid utan att komma närmare,
  och beredskapen sjunker mot golvet efter lugna timmar; (3) en bot som undviker, för mätningen; (4) stabens
  sändningar på fasta tider också på natten. Inget byggt.

- Flerspel via en Hetzner-server (`docs/FLERSPEL.md`): vilken väg, delad båt eller båt mot båt, och ska
  steg 1 (gränssnittets protokoll, utan nät) göras ändå? Flera ubåtar i samma hav (`docs/FLERA_UBATAR.md`):
  läge A (samma hav, egna order) eller B (övningsduell) först, och tiden som rummets lägsta önskan?
  En bestående gemensam värld i stället för scenarierna (`docs/VARLDEN.md`): sparas båten (krockar med
  avslaget tjänsteblad), finns en egen värld lokalt som reserv, och ska steg 3–4 där (spara världen, Norska
  havet som värld för en båt) provas före nätet?

- Helikopterns Mk 44 (`HeloDef.torpedo`) är av: med den förlorade ja-boten 6 av 8 i krig. Ska den på med en
  mildare regel (t.ex. två eko i rad, eller bara i krig-kort)?
- Snorkel: K-114 har ingen i spelet. Hade den riktiga 627A en (för dieselgeneratorerna)? I så fall kan det bli
  ett system (batteriet laddas på snorkeldjup när reaktorn står; hörs och syns), en order.

## Små brister i bilden

Inget just nu.
