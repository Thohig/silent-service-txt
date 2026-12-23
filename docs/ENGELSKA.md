# Engelska som standard när webbläsaren inte är svensk, ryskan kvar (2026-12-19)

Kaptenens fråga: spelet på engelska för den som inte har webbläsaren på svenska, men ryskan i spelet ska vara kvar.
**Beslutat 2026-12-19:** byggs efter M7, i stegen E1–E6 nedan; *ändrat 2026-12-20:* efter bytet (M8), som flyttades före M7 (`docs/BYTET.md`, beslut 3), så att engelskan syns direkt på startsidan. Inte byggt än. Det bryter mot regeln i CLAUDE.md "allt spelaren ser är svenska", som då ändras till
"allt spelaren ser finns på svenska och engelska".

**Ordlistan:** `docs/ENGELSKA_ORDLISTA.md` (2026-12-20) är facit för orderna, besättningens titlar, termerna och tonen. Följ den i E1–E6; fyra krockar (`status`, `trim`, `report`, `sound`) avgörs i E2.

## Vad som avgör språket

- **Klienten väljer:** `navigator.languages` börjar med `sv` (eller `nb`, `da`, som läser svenska bra) ⇒ svenska,
  annars engelska. En rad i startmenyn och i Inställningar byter, och valet sparas i `localStorage` som färgerna.
- **Spelet räknar på samma sätt på båda språken.** Bara texten skiljer; inget i `sim/` får bero på språket utom
  textmallarna och talens format.
- **Textual-versionen** (verkstaden) förblir svensk, med en flagga `--lang en` för att prova.

## Det som är kvar på ryska

- Besättningens fasta ryska fraser (`sim/russian.py`, `ru("Jest")`) i texten, med betydelsen bredvid på spelarens
  språk i stället för svenska: `WORDS` får en engelsk betydelse som fjärde fält.
- *Ändrat 2026-12-23:* besättningens tal är inte kvar på ryska. Talet följer spelarens språk: svensk röst till svensk
  text, engelsk röst till engelsk text. Rösten väljs på en plats i klienten (`BESATTNINGEN` i `tal.ts`), och `talText`
  (kurserna siffra för siffra) behöver en engelsk form. De ryska fraserna läses inte upp (`utanRyska`); betydelsen, när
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
| E6 | README och Spela på engelska, med länk till den svenska (*README gjord 2026-12-21:* `README.md` engelsk, `README.sv.md` svensk; Spela kvar) | 1 steg |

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
