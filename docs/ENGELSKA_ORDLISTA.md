# Engelska ordlistan

Underlag för engelskan i `docs/ENGELSKA.md`, skrivet 2026-12-20 innan något var byggt; E1–E5 följer den. Ordlistan gör översättningen
enhetlig: samma svenska ord blir alltid samma engelska ord, i orderna, fraserna, handboken och menyn. Ändras ett val
här under E2–E5 ändras det här först.

**Stilen:** amerikansk och brittisk ubåtsengelska kring 1962, kort och saklig. Inga moderna uttryck (inget
"copy that", "roger that" som bekräftelse till kaptenen, "make it so", "sitrep", "Sierra-1", "ownship",
"COMSUBLANT"-förkortningar). Båten är sovjetisk: djupet står i **meter**, farten i knop, avstånden i sjömil. Där
amerikanska och brittiska skiljer väljs det som är tydligast för den som inte är sjöman, och det andra blir alias
i orderna.

Ordets kolumn "krockar" säger om den engelska formen redan betyder något annat i orderraden, där båda språken
gäller samtidigt (E2: orderraden förstår båda oavsett inställning).

## 1. Orderna

Mönstren står i `sim/orders.py` (tid, svar, förslag, avbryt, hjälp) och i `COMMANDS` i `sim/stations/**`. Den
första engelska formen är den som står i handboken och i "Menade ni …?"; resten är alias.

### Svar och förslag (`sim/orders.py`)

| svenska | engelska | krockar |
|---|---|---|
| `ja`, `j`, `verkställ`, `gör så`, `utför` (`aye`, `jest` finns redan) | `yes`, `y`, `aye`, `aye aye`, `carry out`, `execute` | – |
| `nej`, `n`, `avslå`, `avvakta` | `no`, `n`, `negative`, `belay that`, `not now` | `n` är `nej` på båda språken: bra. Inte `wait` eller `hold` (se väntläget, periskopet) |
| `förslag`, `vad föreslår ni` | `recommendation`, `recommendations`, `any recommendations`, `suggestion` | – |
| `annat förslag`, `nästa förslag` | `other recommendation`, `next recommendation` | – |
| `förslag från sonar` | `recommendation from sonar`, `sonar recommendation` | stationsnamnet efter: se avsnitt 2 |
| `tid 5` (`tidskomprimering`) | `time 5`, `time compression 5` | – |
| `avbryt uppdraget`, `avsluta patrullen` (+ `bekräftat`) | `abort mission`, `abort patrol`, `end patrol` (+ `confirmed`) | – |
| `hjälp`, `?`, `order` | `help`, `?`, `orders` | – |

"Föreslår …" i besättningens mun blir **"Recommend …"** (amerikansk ubåtsstil: "Captain, sonar, recommend speed
4"). Därför heter förslagen *recommendations* i handboken; `suggestion` tas bara emot.

### Navigatören (`sim/stations/navigation/station.py`)

| svenska | engelska | krockar |
|---|---|---|
| `kurs 090`, `k 090`, `styr 090` | `course 090`, `c 090`, `steer 090` | – |
| `babord 30`, `bb 30`, `styrbord 30`, `sb 30` (gir från beordrad kurs) | `port 30`, `starboard 30`, `stbd 30`, `come left 30`, `come right 30` | Inte `left 30`/`right 30` ensamt: i amerikansk stil är det rodervinkel, inte gir. Inte `s 30`: blir kontakten S-30 |
| `fart 5`, `f 5` | `speed 5`, `sp 5`, `make 5 knots` | **Ingen enbokstavsform:** `s 5` är kontakten S-5 i plottets mönster |
| `stopp`, `stopp i maskin` | `all stop`, `stop`, `stop engines` | – |
| `back 3` (knop) | `astern 3`, `back 3` | `back` betyder samma sak på båda språken: bra |
| `back`, `sakta back` | `slow astern`, `astern`, `back slow` | – |
| `halv back` | `half astern`, `back half` | – |
| `full back` | `full astern`, `back full` | – |
| `djup 100`, `d 100` | `depth 100`, `d 100`, `make depth 100` | – |
| `periskopdjup`, `pd` | `periscope depth`, `pd` | `pd` lika på båda: bra |
| `antenndjup` | `antenna depth` | – |
| `ytläge`, `till ytan` | `surface`, `take her up`, `bring her to the surface` | – |
| `fix` | `fix`, `take a fix` | lika |
| `stjärnfix`, `sextant` | `star fix`, `star sight`, `sextant` | – |
| `bottenfix`, `fix mot botten` | `bottom fix`, `depth fix` | – |
| `position`, `var är vi?`, `pos` | `position`, `where are we?`, `pos` | lika |
| `ström` | `current` | Inte `set and drift`: orderraden delar på `and` |
| `ekolod`, `loda` | `sounding`, `fathometer`, `take a sounding` | **Inte `sound`:** gränssnittets ljudord (`ljud` ⇒ `sound`) |
| `isekolod`, `isläge` | `ice sounding`, `ice picture`, `upward sounder` | – |
| `vak`, `gå till vaken`, `öppningen` | `polynya`, `go to the polynya`, `lead`, `opening` | – |
| `vak 2` (Ö2 på kortet) | `opening 2`, `O2`, `go to O2`, `opening no 2`, `course O2`, `take us to O2`, `back to O2` | O2 på kortet, "opening 2" i rapporterna |
| `drivstationen`, `nord-7` | `drift station`, `north-7`, `go to the drift station` | **Inte `station` ensamt:** förväxlas med stationerna och `battle stations` |
| `anfall S-1`, `anfallsläge S-1` | `attack S-1`, `attack position S-1` | – |
| `väntläget`, `gå till väntläget` | `waiting position`, `go to waiting position` | **Inte `wait`:** det betyder avvakta, alltså `nej` |
| `farleden`, `fjorden`, `lotsa` | `fairway`, `the channel`, `pilot out`, `take the channel` | – |
| `följ S-1` | `trail S-1`, `follow S-1` | – |
| `kurs mot <plats>`, `styr mot <plats>` | `course for <place>`, `steer for <place>`, `head for <place>` | `course` följt av siffror är kursen; som på svenska |
| `botten`, `lägg oss på botten` | `bottom`, `settle on the bottom` | – |

### Maskin (`sim/stations/engineering.py`)

| svenska | engelska | krockar |
|---|---|---|
| `smygmotor`, `elmotor`, `smyg` | `creep motor`, `creep`, `electric motor` | – |
| `turbin`, `huvudmaskin` | `turbine`, `main engines` | – |
| `starta reaktorn` | `start the reactor`, `reactor startup` | – |
| `stäng reaktorn`, `reaktor av` | `shut down the reactor`, `reactor shutdown` | **Inte `scram`:** det är snabbstoppet, en händelse, inte en order |
| `nödblåsning`, `blås alla tankar` | `emergency blow`, `blow all main ballast`, `blow all tanks` | – |
| `maskin`, `skaderapport`, `skador`, `status` | `engine room`, `engineering report`, `damage report` | **`status` är maskinrapporten på båda språken** (beslut i E2: ingen svensk order byter betydelse); läget är `situation` |
| `ventilera`, `vädra` | `ventilate`, `ventilate the boat` | – |

### Sonar (`sim/stations/sonar_room.py`)

| svenska | engelska | krockar |
|---|---|---|
| `aktiv sonar`, `pinga`, `ping` | `active sonar`, `ping`, `go active` | `ping` lika |

### Vakthavande, periskop och radar (`officer.py`, `periscope.py`)

| svenska | engelska | krockar |
|---|---|---|
| `radar`, `radarsvep` | `radar`, `radar sweep` | lika |
| `läget`, `hur är läget?`, `situationen` | `situation`, `what's the situation?`, `report` | `report` ensamt är inte `sänd rapport`; se radion |
| `foto`, `fotografera`, `kamera` | `photograph`, `photo`, `take pictures` | – |
| `periskop`, `titta` (svep) | `periscope`, `look`, `up periscope` | – |
| `periskop S-3`, `periskop 047` (kort titt) | `periscope S-3`, `look at S-3`, `periscope 047`, `look 047` | – |
| `periskop upp`, `håll periskopet uppe` | `keep the periscope up`, `periscope up` | Inte `hold`: se `nej` |
| `periskop ned`, `fäll periskopet` | `down periscope`, `periscope down`, `lower the periscope` | – |
| `hög förstoring`, `låg förstoring` | `high power`, `low power` | – |
| `vrid periskopet mot S-3`/`047` | `train the periscope on S-3`/`047`, `train 047` | – |

### Radion (`sim/stations/radio/station.py`)

| svenska | engelska | krockar |
|---|---|---|
| `sänd kort rapport`, `kort rapport` | `send short report`, `short report` | – |
| `sänd rapport om S-1`, `rapportera S-1` | `send report on S-1`, `report S-1` | – |
| `sänd rapport`, `rapportera`, `sänd` | `send report`, `transmit`, `send` | **`report` ensamt sänder inte:** att sända röjer oss, så det ska stå `send`/`transmit` |
| `radio`, `meddelanden` | `radio`, `radio traffic` | Inte `messages`: förväxlas med telegrammen (gränssnittets ord) |
| `avlyssna`, `radiospaning`, `lyssna på trafiken` | `monitor traffic`, `listen to traffic`, `radio intercept` | Inte `intercept` ensamt: låter som att navigera mot ett mål |
| `radio moskva`, `lyssna på moskva` | `radio moscow`, `listen to moscow` | – |
| `kennedys tal`, `spela bandet` | `kennedy's speech`, `play the tape` | Talets text är originalets ord, aldrig en återöversättning |

### Plottet (`sim/stations/plot.py`)

| svenska | engelska | krockar |
|---|---|---|
| `S-1`, `S-1?` | `S-1`, `S-1?` | lika |
| `läge S-1`, `lösning S-1` | `solution S-1`, `plot S-1` | – |
| `plott`, `plotten` | `plot` | lika |

### Torpedrummet (`sim/stations/torpedo_room/station.py`)

| svenska | engelska | krockar |
|---|---|---|
| `eld S-1`, `avfyra`, `fyr`, `skjut` | `fire S-1`, `fire at S-1`, `shoot S-1` | **Aldrig `f` för fire:** `f` är fart på svenska |
| `eld tub 1 mot S-1` | `fire tube 1 at S-1`, `fire one at S-1` | – |
| `eld tub 1 kurs 045` | `fire tube 1 course 045` | – |
| `eld tub 1-2 mot S-1` | `fire tubes 1-2 at S-1` | – |
| `salva S-1` | `salvo S-1`, `spread S-1`, `fire a spread at S-1` | – |
| `ladda tub 7 SET-53` | `load tube 7 SET-53`, `load tube 7 with SET-53` | Torpedtyperna heter som på svenska |
| `torped`, `torpedrummet`, `tuber` | `torpedo room`, `tubes` | – |
| `torpeder`, `torpeder i vattnet` | `torpedoes`, `torpedoes in the water`, `weapons running` | – |
| `skjutlösning S-1`, `eldlösning` | `firing solution S-1`, `fire control solution S-1` | – |
| `skenmål`, `motmedel` | `decoy`, `launch decoy`, `countermeasure` | – |
| `kapa tråden (på tub 1)` | `cut the wire (on tube 1)`, `cut wire` | – |

### Starpom och hytten (`sim/stations/starpom.py`, `cabin.py`, `directives.py`)

| svenska | engelska | krockar |
|---|---|---|
| `starpom har befälet`, `överlämna befälet` | `starpom has the conn`, `starpom take command`, `hand over command` | – |
| `jag har befälet`, `till centralen` | `I have the conn`, `I have command`, `to the control room` | `control` är också vyordet för centralen; `to the control room` är order |
| `lägesrapport`, `ring centralen` | `call control`, `call the starpom`, `status report` | – |
| `svara`, `lyft luren` | `answer`, `answer the phone` | **Inte `pick up`:** det betyder också att plocka upp |
| `väck mig 04:30` | `call me at 04:30`, `wake me at 0430` | `call me` är sjöspråk för väckning; ta emot både `04:30` och `0430` |
| `direktiv posten`, `tyst`, `följ S-1`, `ring fara` | `directive post`, `silent`, `trail S-1`, `call danger` | – |
| `tid till samband`, `tid till målet`, `tid till kontakt` | `time to radio schedule`, `time to destination`, `time to contact` | – |
| `fortsätt` | `carry on` | – |

*Ändrat 2026-12-24:* mässen, sömnen och kortspelet är borta ur spelet; `sleep`, `call me at 04:30` och `wardroom` får svaret att de är borta, som på svenska.

### Trim och skadekontrollen (`trim.py`, `damage_control.py`, `council.py`)

| svenska | engelska | krockar |
|---|---|---|
| `trimma`, `trimma båten` | `trim the boat`, `catch a trim` | **`trim` ensamt är trimrapporten på båda språken** (beslut i E2); att trimma är `trim the boat` |
| `trim`, `trimrapport`, `trimläge` | `trim report`, `trim` | se ovan |
| `trim stopp`, `stoppa pumparna` | `stop trimming`, `secure the pumps` | – |
| `ligg still`, `hovra` | `hover`, `hold her steady` | – |
| `länsa`, `starta länspumparna` | `pump the bilges`, `start the bilge pumps`, `pump out` | – |
| `läns stopp`, `stoppa länspumparna` | `secure the bilge pumps`, `stop pumping` | – |
| `reparera roder` (rodret, djuprodren, framdrivning, sonar, tuber, periskop, radio, antenn) + `först` | `repair rudder`/`planes`, `propulsion`, `sonar`, `tubes`, `periscope`, `radio`, `antenna` + `first` | `roder` täcker både roder och djuproder på svenska; `rudder` och `planes` tas båda emot |
| `kärnvapenråd`, `vrid nycklarna` | `nuclear council`, `turn the keys`, `prepare the special weapon` | Vapenorder: aldrig föreslagen, aldrig gissad (som på svenska) |

### Gränssnittets ord (`ui/views.py`, `ui/app.py`)

| svenska | engelska | krockar |
|---|---|---|
| `översikt`, `lägesbild` | `overview` | Inte `situation`: det är `läget` |
| `central`, `centralen` | `control`, `control room` | se `to the control room` |
| `sjökort`, `kort`, `karta` | `chart` | – |
| `sonar`, `vattenfall`, `hydrofon` | `sonar`, `waterfall` | – |
| `ubåt`, `båten`, `profil` | `boat`, `profile` | – |
| `utsikt`, `brygga`, `periskopbild` | `lookout`, `bridge`, `periscope view` | Inte `periscope` ensamt: det är ordern |
| `logg`, `loggboken` | `log`, `logbook` | – |
| `telegram`, `radiogram` | `signals`, `telegrams` | Inte `messages` (se radion) |
| `hytt`, `hytten` | `cabin` | – |
| `ljud`, `ljud av`/`på` | `sound`, `sound off`/`on` | se `ekolod` |
| `tal ryska`/`tal svenska` | – | Borta 2026-12-23: talet följer spelarens språk, orden ger bara ett besked |
| `tal allt`/`viktigt`/`larm`/`av` | `speech all`/`important`/`alarms`/`off` | – |

### Så blev det i E2

Tabellen är `sim/en/order.py`: engelskt mönster ⇒ den svenska ordern, prövad först när ingen svensk order passar. Därför
kan en svensk order aldrig byta betydelse, och stationerna är orörda. Krockarna: `status` och `trim` är rapporterna, som på
svenska; `report` ensamt är läget och sänder aldrig (att sända är `send report` eller `transmit`); `sound` är ljudet i
gränssnittet och ekolodet `sounding`. "Menade ni …?" prövar det svenska ordförrådet först och sedan det engelska, och
gissar aldrig en vapenorder eller ett ja på något av språken. `docs/ENGELSKA.md` har resten.

### Att se upp med i E2

- `CommandRegistry.guess` bygger ordförrådet ur alla mönster. Med båda språken i samma register kan ett engelskt
  felskrivet ord gissas till ett svenskt (`stop` ⇒ `stopp` är bra, men `trim`, `status`, `report` ovan kräver
  att gissningen väljer ord på spelarens språk först).
- Kontaktmönstret `s\s*-?\s*\d+` gör `s` + siffra till en kontakt. Ingen engelsk förkortning får börja med `s` och
  följas av ett tal (`s 5`, `s 30`).
- `f` får aldrig betyda något nytt på engelska (fart på svenska, och "fire" vore en vapenorder).

## 2. Besättningen och stationerna

Rollerna står i `sim/crew.py` (`ROLE_LABEL`); rapporternas tilltal "Kapten, sonar." blir **"Captain, sonar."**:
mottagaren först, sedan den som talar, som på svenska.

| svenska | engelska i texten | anmärkning |
|---|---|---|
| Kaptenen, Kamrat kapten | Captain, Comrade Captain | `Tovarisjtj komandir` står kvar på ryska i texten |
| Vakthavande | Officer of the watch (kort: OOW) | вахтенный офицер; "Captain, officer of the watch." Amerikanska "OOD" är alias i orderna |
| Starpom | Starpom (executive officer) | Står kvar som titel, som på svenska; handboken förklarar "XO". `xo` tas emot i orderna |
| Navigatören | Navigator | "Captain, navigator." |
| Sonar | Sonar | Operatören: "sonar operator" |
| Plottet (plottlaget) | Plot | "Captain, plot." Plottbordet: "the plot" |
| Torpedrummet, Torped | Torpedo room | "Captain, torpedo room." |
| Minören | Torpedo officer | минёр |
| Maskin | Engine room | "Captain, engine room." Inte "Maneuvering" (för amerikanskt) |
| Skadekontrollen | Damage control | Rapporterar som maskin, som på svenska |
| Radion | Radio | "Captain, radio." Radisten: "radioman" |
| Trim (trimmaren) | Trim (trim operator) | трюмный |
| Zampolit | Zampolit (political officer) | Står kvar som titel |
| Ordonnansen | Messenger | "There's a knock. The messenger: …" |
| Utkiken | Lookout | |
| Lotsen | Pilot | |
| Huvudstaben | Naval Main Staff | Главный штаб ВМФ; kort "Main Staff", "HQ" i telegrammens rubrik |
| Staben | Staff | |
| Kärnvapenrådet | Nuclear council | Kaptenen, starpom och zampoliten med var sin nyckel |
| Besättningen | Crew | "all hands" i larmen |

## 3. Termer och stil

### Kvaliteten (`Quality` i `sim/reports.py`)

| svenska | engelska | varför |
|---|---|---|
| dålig | **poor** | |
| osäker | **fair** | Ett steg under god och kort som de andra. "Uncertain" är alias i hjälptexten |
| god | **good** | |
| säker | **firm** | "Certain" lovar mer än lösningen kan hålla (designprincip 2); "firm solution" är sjömansmässigt och kort |

Ordningen poor < fair < good < firm ska stå i handboken. Kvalitetsordet följer alltid "solution": "Solution is
fair", "Quality good".

### Tal, enheter och tid (`sim/fmt.py`)

- **Decimalpunkt:** `6.2`, inte `6,2`. Tusental utan avgränsare i texten (`1200 m`).
- **Avstånd:** sjömil. I meningar **miles** ("range 6.2 miles"), i tabeller och kolumner `nm`. Inte yards.
- **Fart:** knots, `kn` i tabeller ("speed 12 knots", "12 kn").
- **Djup:** meter, `m` ("depth 100 meters", "100 m"). Båten är sovjetisk; inga fot.
- **Kurs och bäring:** alltid tresiffriga, utan gradtecken i meningar: "course 090", "bearing 047". "Bäring 047"
  blir "bearing 047", aldrig "bearing of 47 degrees".
- **Tid:** klockan som i gränssnittet `04:30` ("radio schedule at 04:30"); orderna tar emot `0430`. Tidslängder
  "2 minutes", "about 30 seconds". Datum "22 October 1962".
- **Vikt:** tons ("2 tons of water in the bilge").
- **Ljud:** `dB` som på svenska.

### Återkommande ord i fraserna

| svenska | engelska | anmärkning |
|---|---|---|
| kontakt, ny kontakt | contact, new contact | |
| bäring | bearing | |
| tappat S-1 / hörs igen | lost S-1 / regained S-1 | "Lost contact on S-1" |
| lösning, bästa gissning | solution, best estimate | |
| ben (TMA), nytt ben | leg, new leg | |
| kursbyte, kursändring | course change | |
| manöver (målet har girat) | zig, target has maneuvered | "S-1 has probably changed course or speed" |
| sicksack | zigzag | |
| solfjädern | the fan | lösningens möjliga banor på kortet |
| klassas som | classified as | |
| ytfartyg / jagare / handelsfartyg / patrullbåt / bevakningsfartyg / ubåt i undervattensläge | surface ship / destroyer / merchant / patrol boat / patrol vessel / submerged submarine | |
| tvåskruv, enskruv, två axlar | twin-screw, single-screw, two shafts | |
| trolig / troligt | probable | "probable destroyer" |
| ångturbiner | steam turbines | |
| konvoj, eskort | convoy, escort | |
| språngskiktet, skiktet | the layer | Inte "thermocline" i besättningens mun; handboken får förklara |
| under / ovanför skiktet | below / above the layer | |
| döda sektorn | the baffles | "clear the baffles" (amerikanskt, 1950-talet) |
| kavitera | cavitate | "We're cavitating" |
| smygmotorn | the creep motor | |
| turbindrift | on the turbine | |
| snabbstopp (reaktorn) | scram | Bara händelsen; ordern är `shut down the reactor` |
| reaktorn i drift | reactor critical, reactor on line | |
| nödblåsning | emergency blow | |
| periskopdjup, antenndjup | periscope depth, antenna depth | |
| provdjup, krossdjup | test depth, crush depth | |
| krigsfara (menyns beredskap) | military danger | den sovjetiska nivån; constant, raised, full |
| SAMBAND (tavlan) | RADIO | "communications" ryms inte |
| passet, passen | the passage, the passages | Björnöpassagen: the Bear Island passage |
| skuggaren (uppdraget) | the shadow | |
| de gemensamma nyheterna: "har gått hem" | "is going home" | aldrig vem som för båten |
| gemensamt uppdrag | joint mission | konvojen, avledningen, vakten: the convoy, the diversion, the picket |
| spärr, avledningsplats | barrier, diversion position | |
| signallampan | signal lamp | "Bridge: we're calling S-3 with the signal lamp." |
| signalerna: jagad, behöver hjälp, kommer till er, konvoj i sikte, jag anfaller, håll undan, klart, tack | hunted, need help, coming to you, convoy in sight, attacking, keep clear, done, thanks | i telegram "WE ARE BEING HUNTED", "I AM ATTACKING" |
| under stabens befäl (medbåten) | under staff command | |
| övningstorped, övningsstridsdel | exercise torpedo, exercise head | |
| stampvinkel, lutning | down angle / up angle | |
| skrovknak | hull popping | |
| jakt, jagade, "de har oss" | hunt, being hunted, "they have us" / "they have contact on us" | |
| jakttecken | signs of attack | |
| pingtakt | ping rate | "The ping rate has gone up sharply" |
| sjunkbomber | depth charges | |
| stridslarm | battle stations | `Boevaja trevoga` står kvar före |
| haverilarm | emergency alarm | `Avarijnaja trevoga` står kvar före |
| tystnad i båten | rig for silent running / ultra-quiet | "Silence in the boat" går också, men "rig for silent running" är idiomatiskt |
| pejl, pejla, pejlnät | DF, take a DF bearing, DF net | "huff-duff" bara i handboken |
| sambandstillfälle | radio schedule | "sked" är för slangigt |
| femsiffergrupper | five-figure groups | |
| kortvåg / långvåg | HF / VLF | |
| flytkabel | floating wire | |
| telegram, radiogram | signal | "Signal from Main Staff" |
| avlyssning, radiospaning | intercept, radio intelligence | |
| radarvarnare | radar warning receiver | 1962 också "search receiver" |
| bestick | dead reckoning, the DR | "The DR is good to 0.4 miles" |
| fix, lägeslinje | fix, line of position | |
| strömmen | the current, set and drift | |
| skjutläge | firing position | |
| skjutlösning | firing solution | |
| gångtid | run time | |
| armeringssträcka | arming distance | |
| målsökande, rak, trådstyrd | homing, straight-running, wire-guided | |
| blindgångare, förtidsdetonation | dud, premature | |
| förhåll | lead angle | |
| tub, omladdning | tube, reload | |
| skenmål | decoy | |
| undervattenstelefon | underwater telephone | amerikanska "Gertrude" bara i handboken |
| sonobojar | sonobuoys | |
| läcka, packbox, svetsfog | leak, packing gland, weld seam | |
| avdelning | compartment | |
| länspumpar, länsvatten | bilge pumps, bilge water | |
| utjämningstank | compensating tank | |
| tung / lätt (trim) | heavy / light | "The boat is 2 tons heavy" |
| vak, råk, nyis | polynya, lead, new ice | |
| beredskap (fiendens) | readiness | Stämpeln `ПОСТОЯННАЯ` står kvar |
| sjögång | sea state | "Sea state 5" (Beaufort i handboken) |
| Kvadrat 7 | Square 7 | |
| uppdraget, patrullen | the mission, the patrol | |
| order (kaptenens) | order | |
| förslag | recommendation | se avsnitt 1 |
| verkställer | carrying out | |
| uppfattat | understood | Inte "roger" eller "copy" |
| kapten? (förstod inte) | Captain? | |

### Val gjorda i E3–E5 (2026-12-23)

| svenska | engelska | anmärkning |
|---|---|---|
| signalladdning, övningsladdning (jagarens) | signal charge | aldrig "practice charge"; övningstorped = exercise torpedo, skarp = war-shot |
| uppdrag (stabens) / uppgift (numrerad) | mission / task | |
| bevakning (uppdraget) | surveillance | `barrier` förstås också |
| Kvadrat 7, 12, 14 | Square 7 | aldrig "Grid Square"; "area North-3", "North-7" |
| telegram | signal | "Signal number 3 from the staff" |
| Kolafjorden, fjorden / mynningen | the Kola Inlet, the inlet / the mouth | Guantánamos inlopp: the entrance |
| kajen | the pier | |
| bilder | pictures | |
| tornet | the tower (rummet, `go to the tower`) / the sail (skrovdelen, luckan) | |
| depåfartyg | depot ship (sovjetiskt) / tender (Holy Loch) | |
| packisen | the pack ice | |
| 22 oktober | 22 October | |
| provtur / manöverprov | sea trial / handling trials | |
| det första uppdraget | first mission | ordet är `first mission` |
| lägesrapport till staben / starpoms läge | position report / status report | |
| (jagaren) har er | holds contact on you | |
| marinens huvudstab | Naval Main Staff; the staff i löptext | |
| flytkabel, långvåg, pejla | floating wire, VLF, DF | |
| sambandstillfälle | radio schedule | "Schedule" på instrumenten |
| isskruvning, isbrus | ice ridging, ice noise | |
| packbox, tätning | packing gland | |
| djuproder, sidoroder | planes, rudder | |
| framdrivning (telegrafens mätare) | DRIVE | ryms i mätaren |
| julgranen | Christmas tree | luckornas lampor |
| provdjup, krossdjup | test depth, crush depth | |
| krigsfara (menyns beredskap) | military danger | den sovjetiska nivån; constant, raised, full |
| SAMBAND (tavlan) | RADIO | "communications" ryms inte |
| passet, passen | the passage, the passages | Björnöpassagen: the Bear Island passage |
| skuggaren (uppdraget) | the shadow | |
| de gemensamma nyheterna: "har gått hem" | "is going home" | aldrig vem som för båten |

Ryska namn i löpande text skrivs på engelskt vis (Shcherbakov, Zaytsev, Polyarny); de fasta fraserna behåller den svenska
translittereringen. Klockslag i telegram har punkt (07.30), annars kolon. Stavningen är amerikansk (canceled, harbor).

### Kvittenser

Svenskan kvitterar ofta med `Jest` (står kvar på ryska) och sedan ordern: "Jest, turbindrift." ⇒ "Jest, on the
turbine." Där svenskan säger "Uppfattat" blir det "Understood"; där den säger "Verkställer: …" blir det
"Carrying out: …". Engelskan lägger aldrig till "aye aye, sir" efter `Jest`: det säger samma sak två gånger.

## 4. Tonen

Kort, saklig, i presens och utan pronomen där sjöspråket släpper dem. Besättningen talar till kaptenen, inte till
spelaren; rapporten säger vad som hörs och vad det troligen betyder, aldrig mer än datan bär.

| svenska | engelska |
|---|---|
| Tovarisjtj komandir, sonar! Ny kontakt i bäring 047. | Tovarisjtj komandir, sonar! New contact, bearing 047. |
| Kapten, plottet! S-1 har troligen ändrat kurs eller fart, bäringarna stämmer inte längre. Vi börjar om lösningen. | Captain, plot! S-1 has probably changed course or speed; the bearings no longer fit. Starting the solution over. |
| S-1: lösningen är dålig. Bästa gissning: … Vi behöver ett kursbyte för att få avstånd. | S-1: solution is poor. Best estimate: … We need a course change to get the range. |
| Kapten, sonar. Vi hör dåligt i 12 knop. Föreslår fart 4. | Captain, sonar. We're hearing poorly at 12 knots. Recommend speed 4. |
| Pingarna är mycket starka nu, kapten. Jag hör dem genom skrovet. | Pings are very strong now, Captain. I can hear them through the hull. |
| Brytningsljud i bäring 210. Skott som ger vika. Ett fartyg sjunker, kapten. | Breaking-up noises, bearing 210. Bulkheads going. A ship is sinking, Captain. |
| Jest, länspumparna stopp. Jag startar dem bara om vattnet blir farligt. | Jest, bilge pumps secured. I'll start them again only if the water gets dangerous. |
| Kapten, vi missade sambandstillfället. | Captain, we missed the radio schedule. |
| Torpeda vysjla! Tub 1 avfyrad, SET-53, kurs 045. | Torpeda vysjla! Tube 1 fired, SET-53, course 045. |
| Det knackar. Ordonnansen: Kamrat kapten, starpom ber er komma till centralen. | A knock at the door. The messenger: Comrade Captain, the starpom asks you to come to the control room. |
| Kapten? Menade ni "kurs 090"? | Captain? Did you mean "course 090"? |
| Det finns inget förslag att verkställa, kapten. | No recommendation to carry out, Captain. |

## 5. Det som inte översätts

- **Ryskan** (`sim/russian.py`): de fasta fraserna i `WORDS` står kvar i texten i translitterering och läses av den
  ryska rösten; bara betydelsen får ett engelskt fält (E1). Förslag till betydelserna:

  | translitterering | engelsk betydelse |
  |---|---|
  | Jest | aye, will do (acknowledging an order) |
  | Tovarisjtj komandir | comrade commander (addressing the captain) |
  | Boevaja trevoga | battle stations |
  | Avarijnaja trevoga | emergency alarm |
  | Torpeda vysjla | torpedo away (has left the tube) |
  | Torpeda | torpedo (in the water) |
  | Komandovanie prinjal | I have command (starpom takes the watch) |
  | Komandovanie sdal | command handed over (back to the captain) |
  | Malyj nazad | slow astern |
  | Srednij nazad | half astern |
  | Polnyj nazad | full astern |
  | Komandir, v tsentralnyj | captain to the control room |

  Translittereringen är svensk (`sj`, `tj`, `j`). Den byts inte mot engelsk (`sh`, `ch`, `y`) i E1: den är ett
  namn på frasen och nyckeln i `WORDS`, och samma stavning på båda språken gör handbokens ordlista gemensam.
  Ett eget beslut om det ska ändras senare.
- **Det ryska talet** (`RU_PHRASES`, `phrases.register_ru`): oförändrat. Det som i dag läses på svenska läses på
  engelska.
- **К-114** (med kyrilliskt К där det står så i dag) och båtens namn.
- **Stämplarna**: СЕКРЕТНО, СОВЕРШЕННО СЕКРЕТНО, beredskapens ПОСТОЯННАЯ … och sidhuvudets ryska.
- **Radio Moskva**: den inspelade rösten (Milena, `ui/radio`) och de ryska bulletinerna; översättningen under
  dem skrivs på engelska.
- **Torpedtyperna och klassbeteckningarna**: SET-53, 53-62T, T-5, Projekt 627A, Mk 37.
- **Kontaktbeteckningarna**: `S-1`, `S-2` … (inte "Sierra 1", som är senare).
- **Scenariernas nycklar** (`kuba`, `konvoj-kort`, `varld` …) i `--scenario` och koden; bara namnen i menyn
  översätts.

## De svåra valen

- **säker ⇒ firm, osäker ⇒ fair.** "Certain" lovar för mycket, "uncertain" är långt och negativt där svenskan är
  ett steg på en skala.
- **förslag ⇒ recommendation, föreslår ⇒ recommend.** Så talar en amerikansk besättning till kaptenen; "suggest"
  låter civilt.
- **vakthavande ⇒ officer of the watch.** Ligger närmast вахтенный офицер; "OOD" är för amerikanskt för en
  sovjetisk båt.
- **starpom och zampolit står kvar** som titlar, som på svenska, med förklaringen i handboken.
- **maskin ⇒ engine room**, inte "Maneuvering", som är amerikanska kärnubåtars ord.
- **babord/styrbord ⇒ port/starboard 30 eller come left/right 30**, aldrig `left 30`: i amerikansk stil är det
  rodervinkel.
- **fart har ingen enbokstavsform** på engelska (`s 5` är kontakten S-5).
- **Fyra krockar som E2 måste avgöra:** `status` (maskinrapport på svenska), `trim` (trimrapport på svenska, låter
  som "trimma" på engelska), `report` (får inte sända), och `sound`/`ekolod`. Förslaget är att svenska betydelser
  står kvar och att handboken visar de entydiga engelska formerna.
- **Meter och sjömil**, inte fot och yards: båten är sovjetisk.
- **Translittereringen förblir svensk** tills vidare.
