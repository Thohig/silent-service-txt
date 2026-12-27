## 2026-12-27 – "God lösning" sägs senare, och är mer sällan fel

- **I spelet:** plottet säger "god" först efter tio minuters bäringar, om inget avstånd mätts med periskop, radar eller aktiv sonar. Till dess är lösningen högst osäker. Förut kunde en jagare på 4,2 sjömil sägas ligga
  på 0,6 (god) några minuter efter vår gir, och torpedrummet sa "vi har skjutlösning" direkt efteråt. Det beskedet kommer nu
  mer sällan: ungefär 30 procent färre gånger för en bot som skjuter på det, 40 för ja-boten. Till en del kontakter kommer det aldrig.
- **Svårare eller lättare** (utan det osäkra beskedet nedan): svårare i krig för den som väntar på "vi har skjutlösning". En bot som bara skjuter då sänkte 54 fartyg i stället för 72 (194 par spel, tre omgångar frön), en fjärdedel färre. Ungefär hälften av
  beskeden som försvann i en granskad omgång var rätta, och också skott på fel avstånd träffade ofta. Förlorade båtar 9 ⇒ 10: ingen skillnad att tala om. Två av spelen före ändringen slutade med ett sänkt neutralt fartyg, inget efter; för få för en slutsats.
- **Hur ofta beskedet är fel:** "vi har skjutlösning" var grovt fel 26 procent av gångerna förut och 13 procent nu (24 av 93 ⇒ 8 av 62). Det är oftare än för goda lösningar i allmänhet. Mät avståndet om du vill vara säkrare.
- **Den mildare varianten, byggd och mätt:** i krig säger torpedrummet till också när lösningen är osäker, om ett klassat örlogsfartyg som plottet har inom 3 sjömil: "Plottet tror att S-1 är ungefär 2 sjömil bort, men lösningen är
  osäker och avståndet kan vara helt fel. Skjuter vi nu blir det tub 7 med 53-62T. Ett mätt avstånd eller ett ben till kan göra lösningen säkrare." Det sägs en gång per kontakt, utan ja-order, inte medan de jagar oss eller någon annan
  fara pågår, och inte med ett känt handelsfartyg eller en fiskebåt åt samma håll. Ligger båten djupare än 100 meter säger det i stället att vi är för djupt för att skjuta.
- **Vad den ger och kostar** (240 spel i krig per version, en bot som skjuter på varje besked): sänkta 98 före ändringen, 67 med bara tiominutersregeln, 117 med det osäkra beskedet. Förlorade båtar 9, 7 och 12, för få för en
  slutsats. Spel som slutade med ett sänkt neutralt fartyg: 3, 3 och 2. Den första versionen, utan villkoren om fara och neutrala fartyg, fick fyra fler sådana slut än de andra på 180 spel. Hälften av de osäkra beskeden var
  grovt fel (66 av 128). En varsammare bot, som inte skjuter på en dålig lösning eller efter en varning, sänkte lika många som före ändringen (22 mot 21, 60 spel).
- **Första uppdraget:** benet är för kort för en god lösning. Starpom berömmer det nu också när plottet vet mer än före giren; det blev så i 15 av 60 provspelade uppdrag.
- **Orsaken:** girade målet strax efter att vi själva girat tog plottet dess rörelse för vår parallax, och avståndet blev för kort. På så kort tid kan plottet inte pröva om målet girat. Dessutom räknades osäkerheten på
  korta fönster ur ett annat, längre avstånd än det plottet sa, och blev för liten.
- **Mätt** (ja-boten, sex hav, 121 spel på nya frön): goda lösningar grovt fel 22 ⇒ 7 procent, för nära 42 ⇒ 5 stycken, i Norska havet 30 av 57 ⇒ 3 av 30. I samma spel blev de rätta goda lösningarna 10 procent färre (225 ⇒ 202).
  440 anfall: genomförda 48 ⇒ 46, förlorade båtar 3 ⇒ 2, en skillnad som kan vara slump. Scenarierna: samma utfall.
- **Var:** det osäkra beskedet är `torp.ready_unsure` (`_say_unsure`, `_neutral_at_risk` i `sim/stations/torpedo_room/`). `GOOD_MIN_SPAN_S` i `sim/knowledge.py` (`_settled`), kovariansen i `sim/tma.py` (`_fit`). Siffrorna: `kalibrering/README.md` (Goda lösningar som var för nära). `EPOCH` är oförändrad, ingen migrering.
