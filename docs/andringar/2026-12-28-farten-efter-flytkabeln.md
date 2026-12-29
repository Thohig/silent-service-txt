## 2026-12-28 – Farten efter lyssningen akterut kommer tillbaka också när flytkabeln var ute

- **I spelet:** lyssnar sonar akterut i 4 knop medan båten går upp till flytkabelns djup för ett sambandstillfälle, ber sonar inte om den gamla
  farten förrän radion är klar. Den påminnelsen kom aldrig i två lägen, och båten blev liggande i 3–4 knop utan att någon sade något. Nu säger
  sonar "Vi lyssnar inte akterut längre. Föreslår fart 7 igen" några sekunder efter att radiogrammen tagits emot (den gamla farten, eller den
  högsta utan kavitation på djupet). Ingen ny fras, ingen ny order, och bara i världen ändras något (se granskningens rättelse nedan: den första versionen ändrade också scenarierna).
- **Felet, två vägar** (`sim/stations/baffles.py`):
  1. *Svansen frö 6:* med kabeln ute säger sonar "Akterut är tomt. Föreslår kurs 306 och fart 4 igen" (kursen tillbaka, farten som den är).
     Kaptenens ja till det rådet stod sedan bland de följda råden som ett råd om farten, och `_back_speed` tog det för "ett annat råd om farten
     har följts" (maskins eller vakthavandes): när radion var klar ströks påminnelsen. Nu räknas sonars egna råd (`OWN_SPEED`: giren och vägen
     tillbaka) inte som ett annat råd.
  2. *Jagad frö 17:* långvågen kom in stympad och radion bad om "fart 3" för kabeln. Påminnelsen ströks för att den beordrade farten inte längre
     var lyssningsfarten 4, och båten gick i 3 knop i en timme och tre kvart, till spelets slut. Nu är radions lägre fart för kabeln
     (`CABLE_SPEED`: `radio.garbled`, `radio.cable.fast`), följd sedan sonar bad om giren, också lyssningsfarten (`_still_slow`), och sonar minns
     det (`_back_low`) också när det följda rådet glömts efter tio minuter. Kaptenens egen lägre fart, en högre fart och andra råd om farten
     (maskins för kavitationen) stryker påminnelsen som förut, och ett nej likaså.
- **Granskningens tre vägar:** väg 2 (påminnelsen stryks i `_back_speed` och `_back_again`) gällde i båda spelen, efter väg 3 (kabeln ute: ingen
  fart, bara påminnelsen). Väg 1 (något nytt hört under lyssningen) gällde inte här. Båda larmen var äkta, oraklet är orört.
- **Var:** `sim/stations/baffles.py` (`_back_speed`, `_back_again`, `_still_slow`; `Game` och `World` orörda). `tests/test_farten_efter_lyssningen.py`
  (tre test, sex fall; tre faller utan rättningen). `docs/system/scenarier.md` (Lyssna akterut).
- **Fyndet:** provköraren natten till 2026-12-28, larmet `låg_fart_kvar` i "jagad krig ja 17" (fart 3) och "svansen krig ja 6" (fart 4).
- **Mätt** (på en Mac, två spel åt gången, samma frön före och efter): de två larmspelen igen, utan larm. Jagad frö 17: "Föreslår fart 7 igen"
  16:26:05, två sekunder efter radiogrammen (förut 3 knop till slutet 18:06); svansen frö 6: samma råd 22:43:05. Tiden i högst 4 knop utan jakt
  och på turbin: 103 ⇒ 99 min och 44 ⇒ 32 min (sonar ber senare om fart 4 för att höra, "Vi hör dåligt i 7 knop", och den farten är menad att stå
  kvar). Och 91 andra spel med ja-boten i krig: uppdragen jagad (frö 1–16, 18–36), svansen (frö 1–5, 7–36) och linjen (frö 1–12) från provkörarens
  sparade läge, fyra timmar med uppdraget, och haven Karibien, Norska havet och nord3 (frö 1–3, tre timmar). Alla 91 har samma rapporter före och
  efter, sekund för sekund. Med larmspelen, 93 spel: förlorade båtar 1 ⇒ 1, tid som jagad 292 260 s ⇒ 292 260 s, klara uppgifter 8 ⇒ 8, råd
  3 482 ⇒ 3 487, larm 4 ⇒ 2 (kvar på båda sidor: `samma_råd` om `trim.heave` och `säker_men_fel`, båda kända i `skytt.KNOWN`).
- **Vad mätningen inte visar:** läget är sällsynt (två av nattens 769 spel, inget av de 91 andra nådde det), så siffrorna säger mest att inget
  annat flyttade. Att farten tillbaka är rätt i själva läget vilar på de två spelen och testen.
- **Rättat efter granskningen (2026-12-29):** undantaget för radions fart i `_back_speed` gällde först överallt, men sonar väntar på radion bara i
  världen (`_cable_out`). I ett scenario bad sonar därför om den gamla farten medan kabeln var ute och radions "fart 3" just följts: "kurs 270 och
  fart 7 igen", kabeln drogs under, radion sade inget mer under fönstret och radiogrammen kom först på periskopdjup. Nu gäller undantaget bara i
  världen; i scenarierna säger sonar "kurs 270 och fart 3 igen" som före steget. Spelat om: karibien frö 2 med riktiga stationer och ja efter 20 s
  (kaptenen på djup 40 i 7 knop tio minuter före sambandstillfället, sonars gir ställd 30 s före fönstret): med felet "fart 7" 07:32:48 och
  radiogram 1–2 först 07:44:43 på periskopdjup; nu "fart 3" 07:32:48 och radiogrammen på långvåg 07:35:31, som före steget. Ett spel, och läget
  är framtvingat: testet (`test_in_a_scenario_the_radios_speed_stands_when_astern_is_clear`, två fall, faller utan rättningen) bär resten. I
  världen är koden densamma som i den första versionen, så de 93 spelen ovan är inte spelade om.
- **Kvar, antecknat i `docs/TODO.md`:** ett ja inom fem sekunder när radions "fart 3" följts före "Akterut är tomt" stryker påminnelsen, och den
  övergivna giren (kaptenen tog en annan kurs) frågar fortfarande bara efter fart 4.
