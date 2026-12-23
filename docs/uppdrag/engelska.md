# K-114: engelskan, grunden och det som redan är skrivet

## Bakgrund

Kaptenen har beslutat (2026-12-19 och 2026-12-23) att spelet ska finnas på engelska, standard för alla utom svenska,
norska och danska webbläsare, med ryskan kvar. Läs `CLAUDE.md`, `docs/ENGELSKA.md` och `docs/ENGELSKA_ORDLISTA.md`
(facit för order, titlar, termer och ton). Samtidigt bygger andra: 9.4–9.6 och en prioritetsordning för besättningens
förslag (`sim/game.py`, `sim/stations/`, `sim/uppdrag.py`, `sim/campaign.py`), världskartan och mobilvyn
(`web/client/`), och de spelbara passen (`sim/`, `server/`). Alla grenar slås ihop på kaptenens dator.

## Regeln om egna filer

Engelsk text läggs i EGNA filer, inte bredvid den svenska i stationernas moduler: förslagsvis ett paket `sim/en/` med en
modul per station eller del, och `web/client/src/ord.en.json` (eller motsvarande ur `web/exportera.py`). Ändra befintliga
filer så lite som möjligt, helst bara på ett fåtal ställen där språket väljs. Formatera inte om, flytta inte och byt inte
namn på något svenskt. Så går grenen att slå ihop med de andra.

## Bygg, i den här ordningen, med commit och push efter varje

1. **E1, grunden:** språket i `phrases.render` och `fmt` (decimalpunkt på engelska), språket per plats i rummet (`Seat`), så att
   två kaptener kan ha olika språk, klientens val ur `navigator.languages` och en rad i menyn och Inställningar
   (`localStorage`). PROTOCOL höjs bara om det inte går att undvika; en gammal klient ska fungera och få svenska.
   Inget i spelet får bero på språket utom text och talformat.
2. **Avstängt för spelarna:** engelskan syns bara med en flagga (till exempel `?sprak=en` i adressen) tills den är
   komplett. Utan flaggan är allt svenskt för alla, utan rad i menyn. En enda konstant slår på standardvalet senare.
3. **E2, orderna:** engelska mönster bredvid de svenska, båda förstås oavsett inställning; "Menade ni …?" och `hjälp` på
   spelarens språk. De fyra krockarna i ordlistan (`status`, `trim`, `report`, `sound`) avgörs här; skriv hur. Vapen
   föreslås aldrig. Svenska order får aldrig byta betydelse.
4. **E3, fraserna** som finns i dag, station för station. Militär rapportstil 1962, korta trovärdiga repliker, inte modern engelska
   och inte ordagrant. Ryska ord (`ru(...)`) står kvar med engelsk betydelse. Bygg INTE krisen dag för dag: den ändrar
   spelet och görs på kaptenens dator.
5. **E4:** scenariernas order, beskrivningar och sluttexter, stabens telegram, slutrapporten.
6. **E5, det som finns i dag:** menyn, inledningen, handboken, inställningarna, datorns vyer, serverns meddelanden, talet med
   webbläsarens engelska röst. INTE världskartan, mobilvyns etapp 2 och 3 eller passen.

**Testet** listar varje fras, order, scenariotext och klienttext som saknar engelska, och faller på nytt som tillkommer utan att
stå i en kort lista över det som medvetet väntar. Engelsk text har inga å, ä, ö eller kända svenska ord, och samma
fält ur `data` som den svenska (inget tappat, inget extra). Kontrollera att längre ord ryms i knappar och rader.

## Regler

Terminalversionen (`ui/`) förblir svensk. Scenariernas fingeravtryck är oförändrat. Sanning och kunskap hålls isär: engelskan får
inte avslöja mer än svenskan. `sim.state.EPOCH` höjs inte. Uppdatera regeln om språk i `CLAUDE.md` och `docs/ENGELSKA.md`.

## Klart

Granska språket i en egen omgång med friska ögon: samma ord för samma sak överallt, mot ordlistan, och läs hela spelade
utskrifter på engelska från minst tre scenarier och ett hav i världen. `uv run python tests/valj.py`, `npm run check` och
hela sviten i Actions (`tests/ci.py` med `alla=1`; grenar `test/*` får pushas, ta bort dina egna efteråt om det går) är gröna.
En pull request mot `bygg/varlden`, ALDRIG mot main: en sammanslagning till main lägger ut spelet hos spelarna. Slå inte
ihop något. Avsluta med vad som är översatt, vad som väntar, exempel på repliker och vad som är osäkert i språket.

Kräver något ett nytt beslut av kaptenen: bygg det som går utan det och fråga. Avsluta commits med raden:
Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
