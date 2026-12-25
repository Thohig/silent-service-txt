# Engelska som standard när webbläsaren inte är svensk, ryskan kvar (2026-12-19)

Kaptenens fråga: spelet på engelska för den som inte har webbläsaren på svenska, men ryskan i spelet ska vara kvar.
**Beslutat 2026-12-19:** byggs efter M7, i stegen E1–E6 nedan; *ändrat 2026-12-20:* efter bytet (M8), som flyttades före M7 (`docs/BYTET.md`, beslut 3), så att engelskan syns direkt på startsidan. **Byggt (E1–E5 2026-12-23) och påslaget för alla 2026-12-24.**
Hur det fungerar nu står under *Så är det byggt*; avsnitten *Hur det byggs*, *Mängden*, *Steg och kostnad* och *Rekommendation* är planen som den var.
Regeln i CLAUDE.md "allt spelaren ser är svenska" blev "allt spelaren ser finns på svenska och engelska".

**Ordlistan:** `docs/ENGELSKA_ORDLISTA.md` (2026-12-20) är facit för orderna, besättningens titlar, termerna och tonen. Följ den i E1–E6; fyra krockar (`status`, `trim`, `report`, `sound`) avgörs i E2.

## Vad som avgör språket

- **Klienten väljer** (`valtSprak` i `sprak.ts`): finns `sv`, `nb`, `nn`, `no` eller `da` bland `navigator.languages` ⇒ svenska,
  annars engelska. En rad i startmenyn och i Inställningar byter, och valet sparas i `localStorage` som färgerna.
- **Spelet räknar på samma sätt på båda språken.** Bara texten skiljer; inget i `sim/` får bero på språket utom
  textmallarna och talens format.
- **Textual-versionen** (verkstaden) förblir svensk.

## Det som är kvar på ryska

- Besättningens fasta ryska fraser (`sim/russian.py`, `ru("Jest")`) i texten, med betydelsen bredvid på spelarens
  språk (den engelska ur ordboken, `sim/en/`).
- *Ändrat 2026-12-23:* besättningens tal är inte kvar på ryska. Talet följer spelarens språk: svensk röst till svensk
  text, engelsk röst till engelsk text. Rösten väljs på en plats i klienten (`BESATTNINGEN` och `BESATTNINGEN_EN` i `tal.ts`), och `talText`
  (kurserna siffra för siffra) har en engelsk form (`talEngelska` i `ryska.ts`). De ryska fraserna läses inte upp (`utanRyska`); betydelsen, när
  hela repliken är rysk, tas ur ordlistan på spelarens språk.
- Radio Moskva (inspelad rysk röst i menyn, webbläsarens ryska röst i radiohytten) och sidhuvudets ryska; översättningen under på spelarens språk.
- Stämplarna (СЕКРЕТНО …), beredskapen (ПОСТОЯННАЯ …), К-114 och ordlistan i handboken.

## Hur det byggs

Rapporterna är redan `type` + `data` och blir text först vid leverans (`phrases.render`). Det gör det billigt:

1. **Språket i renderingen:** `phrases.register(…, lang="en")` och `render(report, clock, lang)`. Över nätet renderas
   rapporten per plats (`Seat`), så två kaptener på samma båt kan ha olika språk. `fmt` får språket: decimalpunkt
   på engelska, decimalkomma på svenska; kurserna tresiffriga på båda.
2. **Orderna på båda språken samtidigt:** `CommandSpec` får engelska mönster bredvid de svenska (`course 090`,
   `depth 60`, `speed 5`, `yes`/`no`, `y`/`n` …), så att orderraden förstår båda oavsett inställning. Inga order
   byter namn; "Menade ni …?" svarar på spelarens språk.
3. **Exporten:** `web/exportera.py` skriver `ord.json` med en del per språk (menyn, handboken, inställningarna,
   remsan, radions översättningar, ljudets texter); klienten läser den som valts.
4. **Testerna:** som för ryskan i dag: varje fras, order, scenariotext och menytext måste finnas på engelska (utom
   `NO_SPEECH` och det som är ryskt), och engelsk text får inte innehålla å, ä, ö eller kända svenska ord.
   Fingeravtrycket räknas på svenska och ska vara oförändrat (rapporternas data är densamma).

## Så är det byggt (2026-12-23, E1–E5)

Det blev inte `lang=` i varje frasregister (punkt 1–3 ovan var planen) utan egna filer, så att svenskan kan byggas vidare
utan krockar. Spelet räknar och minns på svenska; engelskan görs på vägen ut till den plats som valt den.

- **Rapporterna** (`sim/en/fras_*.py`, `PHRASES`): en engelsk fras per rapporttyp ur samma `data`. `net.Seat` har en `Tolk`
  (`sim/en/__init__.py`) när spelaren valt engelska. Två kaptener i samma hav kan ha var sitt språk.
- **Ordboken** (`sim/en/ord_*.py`, `ORD`): allt annat, svensk text till engelsk. `{}` är vad som helst, `{n}` ett tal (också 9 000,
  som blir 9,000), `{b}` en beteckning (S-3), `{k}` ett rums kod, `{1}` byter ordning. Tre mellanslag skiljer bitar av en rubrik. `web/exportera.py` skriver den till `web/client/src/ord.en.json`; klienten översätter det den visar med `T()`
  (`ordbok.ts`, samma regler som `sim/en/ordbok.py`, hållna lika av `test/ord.en.prov.json`). `el`, `svg` och `text` gör det själva;
  skrivs en sträng direkt i `replaceChildren` eller `append` behövs `T()`. `ra(text)` är text som inte ska översättas.
  Ett ord med två betydelser får ett sammanhang: `Ti("Drift", "baring")` slår upp `"Drift|baring"`. En order på en knapp visas i
  loggen på engelska (`ordern()`); det kaptenen skrivit själv står som skrivet.
- **Citaten:** en text som citerar en rapport (starpoms skäl, slutrapportens händelser, vakthavandes kallelse) får den omformulerad
  ur rapporten själv. Efter en omstart av servern finns gamla rapporter inte kvar: raden utelämnas då i slutrapporten.
- **Stympade telegram:** samma ord och siffror är borta på båda språken. Radion sparar den hela texten när rapporten skapas
  (`RadioStation._garbled_whole`) och `sim/en/telegramord.py` säger vilka engelska ord som svarar mot vilka svenska: ett nytt ord i
  ett telegram läggs där (testet säger vilket). Originalet går aldrig till klienten.
- **Orderna** (`sim/en/order.py`, `ord_order.py`): orderraden förstår båda språken alltid. "Menade ni …?" gissar på engelska bara för
  den som valt engelska (`CommandRegistry.engelska`; journalens rad `sprak` för uppspelningen).
- **Bredderna:** där engelskan är längre än rutan står regeln sist i `stil.css` under `:lang(en)`. Svenskan är orörd.
- **Påslaget:** `ENGELSKAN_FOR_ALLA = true` i `sprak.ts`: webbläsarens språk väljer, och raden Språk står i menyn och inställningarna för
  alla. `?sprak=en` eller `?sprak=sv` i adressen gäller tills spelaren valt själv.

**Vyerna:** `web/client/test/engelska.test.ts` går genom datorns och telefonens alla vyer, menyn och slutrapporten på engelska och
faller på varje text som ordboken saknar, också text satt ihop av flera värden och skärmläsarens ord.

**Ny text:** kör `uv run pytest -n0 tests/test_engelska.py`. Den faller på varje fras, order och spelartext utan engelska, på
fält ur `data` som skiljer och på svenska ord i engelskan. Det som aldrig visas (nycklar, bitar av en mening som ordboken har
hel) står i `tests/engelska_undantag.json`. `uv run python tests/engelska_kalla.py --saknas <fil>` skriver raderna att fylla i, och
`k114Ordbok.saknade` i webbläsarens konsol visar vad skärmen saknat.

**Prov som spelar:** `tests/engelsk_patrull.py` låter en bot spela en hel patrull på engelska och läser rapporterna, vyerna och
slutrapporten; `tests/test_engelsk_patrull.py` faller på svenska ord där (alla hav och skeden med `--slow`). `tests/test_engelska_text.py`
har de hela raderna från servern och staben. `tests/test_engelska_medbatar.py` vaktar att medbåtarnas botkapten, som läser vyernas svenska
ord, alltid får dem på svenska. `web/client/e2e/engelska.spec.ts`: ordboken hämtas bara av den som valt engelska, också över en långsam
förbindelse, språket kan bytas mitt i spelet, och ingen text klipps där den svenska ryms (`e2e/klippt.ts`).

**Går ordboken inte att hämta** (`main.ts` `hamtaOrdboken`: tre försök, högst 12 s) är spelet på svenska, och menyn säger det på engelska
(`UTAN_ENGELSKA`); raden Språk väljer då engelskan igen.

**Två fällor:** text som redan är på engelska (rapporterna, starpoms motivering, lapparna) visas med `ra()`, aldrig genom ordboken igen; och en rad
som delas i bitar (båtnamnen, `medNamn`) översätts hel före delningen.

**Att stänga av engelskan igen:** ta tillbaka commiten "Engelskan påslagen för alla" (`git revert`). Påslagen väljer webbläsarens språk (svenska om sv, nb, nn, no
eller da finns bland webbläsarens språk, annars engelska), och spelarens eget val går före.

Signalernas engelska ord står i `sim/en/order.py` (`SIGNAL`). Spela på engelska är
`docs/PLAYING.md` (orderna där prövas i `tests/test_engelska.py`). Verkstaden (`ui/`) förblir svensk; flaggan `--lang en` byggdes aldrig.

## Mängden

Ungefär: 485 fraser (och 479 ryska som står kvar), ~90 order med hjälptexter, 14 scenarier med order, beskrivningar
och sluttexter, stabens telegram och slutrapporten (`goals`, `theatre`, `headquarters`), handboken, menyn,
fjärrskrivarens ~30 meddelanden och Radio Moskvas översättningar, och klientens egna texter. Översättningen görs
med fraserna som förlaga, en station i taget, och läses igenom för ton: militär rapportstil 1962, inte modern
engelska.

## Steg och kostnad

| steg | vad | ungefär |
|---|---|---|
| E1 | språket i `render`, `fmt`, `Seat`, `ord.json` per språk, klientens val och menyraden; engelska = svenska tills vidare, testerna listar det som saknas | 1 steg |
| E2 | orderna på engelska bredvid de svenska, "Menade ni" på spelarens språk | 1 steg |
| E3 | fraserna, station för station | 2–3 steg |
| E4 | scenarierna, telegrammen, slutrapporten | 1–2 steg |
| E5 | menyn, inledningen (`ui/menutext.py` `PROLOGUE`, 7.6), handboken, remsan, radion, klientens texter; talet på engelska (webbläsarens röst) | 1 steg |
| E6 | README och Spela på engelska, med länk till den svenska (*README gjord 2026-12-21:* `README.md` engelsk, `README.sv.md` svensk; *Spela gjord 2026-12-24:* `docs/PLAYING.md`) | 1 steg |

Ungefär 7–9 steg, 15–25 timmar. Varaktig kostnad: varje ny fras skrivs på tre språk (svenska, engelska, ryska),
och testerna håller ordning på det.

## Rekommendation

Efter M7, före M8 (bytet), som en egen milstolpe (rekommendationen 2026-12-19; bytet gjordes sedan före M7, se besluten). M5 och M7 lägger till många nya texter (hytten, hamnen,
överfarten, områdena), och översätts de efteråt görs det en gång. E1 och E2 kan ändå göras tidigt om engelska
spelare ska kunna prova flerspelet innan dess: då syns svenska där översättningen saknas.

## Besluten (2026-12-19)

1. Engelska blir standard för alla utom svenska, norska och danska webbläsare.
2. ~~Efter M7, före M8 (bytet).~~ *Ändrat 2026-12-20:* efter M7 och efter bytet. Bytet (M8) görs efter M6 och 5.6, före M7
   och M7b (`docs/BYTET.md`, beslut 3), så engelskan är inget villkor för bytet och kommer i klienten på startsidan.
   E6 (README och Spela på engelska) skrivs efter bytet, i den README som bytet gav (8.4).
3. Regeln i CLAUDE.md ändras till svenska och engelska i E1; Textual-versionen förblir svensk.
