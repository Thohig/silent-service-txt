## 2026-12-27 – Första uppdraget: en ändrad takt är inget svar (TK1)

- **I spel:** en ny kapten som inte svarar på frågan om det första uppdraget får det av staben efter en minut, också när han ändrat klockans takt (`tid 5`). Förut räknades det som ett ord:
  då kom inget, och en vanlig uppgift först efter en kvart eller mer. Alla andra ord stoppar det som förut.
- **Minuten** är en verklig minut också när takten ändras medan frågan står, upp och ned och flera gånger. I `tid 10` står frågan kvar hela minuten (andra förslag går ut efter en halv), så att ett `ja` eller `nej` alltid gäller den.
- **En omladdad sida** är inget svar: minuten går vidare, också för den som är ensam i havet. Förut räknades rummets eget `jag har befälet` som kaptenens ord, och det blev en vanlig uppgift efter en kvart.
  Drogs frågan tillbaka medan starpom hade båten kommer den en gång till.
- **Oförändrat:** under isen, med starpom i befälet och för den som seglar ihop med någon. Ingen rundtur mitt i uppdraget, och den väntar medan sonar hör en jagare.
- **Var:** `Game.last_word_t` (senaste inmatning som inte bara ändrar takten), `HarborOfficer._silence`, `_no_answer`, `_answered` och `welcome`, `Seat.connect`. Två nya fält med standardvärde på klassen; en äldre sparfil räknar den senaste inmatningen som ett ord.
- **Mätt** (`kalibrering/tyst_kapten.py`, serverns väg in, Karibien, 24 spel per rad): `tid 5` strax efter eller sent efter frågan gav uppdraget i 0 av 24, nu i 24 av 24, efter 60 verkliga sekunder i median. Clyde och
  Norska havet 0 ⇒ 6 av 6 per hav och rad, Barents 0 före och efter. Den som tiger helt, svarar ja eller nej eller ger en annan order får samma rapporter i samma sekund (132 spel).
- **Känt:** håller en annan kapten eller världens tak havet långsammare än takten han valt tar det längre än en minut (`tid 5` i ett hav som går i tid 1: 277 s).
  Den som tigit i `tid 1` i över fem minuter innan frågan kommer, medan en annan kör `tid 10`, får uppdraget efter omkring 6 s: han räknas inte när havets takt bestäms.
