## 2026-12-27 – Första uppdraget: starpom tiger inte efteråt, och frågan kommer igen (FT5)

- **Nej på påminnelsen** ("Det första uppdraget gäller ännu") är nu ett nej till uppdraget: rundturen frågas några minuter senare, förut först när ordern var 20 minuter gammal.
- **När genomgången gett upp** ("Den här gången kom vi inte ända fram") frågar starpom om rundturen efter omkring en minut. Förut teg han i upp till 13.
- **Manöverprovet** försvinner inte längre med rundturen medan sonar hör ett örlogsfartyg: har rundturen väntat i en kvart frågas provet först, och rundturen när jagaren inte hörs.
  Medan ett örlogsfartyg hörs hoppar provet över periskopdjupet och fixen: däruppe syns masterna.
- **Rundturen** frågas aldrig medan rapporten sänds, inte heller efter ett nej till genomgången.
- **Den som tiger i `tid 5`** får frågan om det första uppdraget en gång till om ett annat råd tog dess plats.
- **Slutordet** säger inte att två sjömil eller närmare ger en bättre bild när staben godtagit rapporten: avståndet valde starpom, inte kaptenen. Rådet om mörkret är kvar.
- **Var:** `FirstMissionOfficer.intercept`, `_stop` och `_better`, `_reported_s`, `HarborOfficer._at_sea` (`TOUR_WAITS_S`), `_answered` och `_again`, `ManeuverTrialOfficer.warship_heard`, `RadioStation.sending`. Nytt fält: `tour_waits_t`, med standardvärde på klassen.
- **Mätt** (serverns egen väg in, ja efter 8 s, frön 5101–5108, tre skeden, 24 spel per hav, före och efter): lösta 23, 24 och 22 i Karibien, Norska havet och Clyde, i båda fallen, och
  rapporten i samma sekund i alla 72. Mediantid 537, 559 och 536 s. Bildrådet sades i 14 av 72, nu i inget. Efter nej på påminnelsen (Karibien i fred, frön 5122 och 5123) kom rundturen efter
  413 och 407 s, förut 1301 och 1536. Efter att genomgången gett upp (Norska havet i kris, frön 5104–5107) dröjde den 57–60 s, förut 315–761. `tid 5` i krig, frö 5125: ordern efter 769 s, förut 1314.
- **Clyde på 75 minuter** (24 spel): varken rundturen eller provet i 5 (förut 8), där larmen aldrig höll upp i fem minuter; provet frågat i 14 (förut 11), rundturen i 15 (förut 16) och klar i 9 (förut 11).
- **Granskningen** (149 spel i Clyde, Karibien och Norska havet, sju slags kaptener): frågades provet genast före rundturen blev det aldrig klart, och i de 30 spel där det hände blev rundturen klar i 4
  mot 10 före ändringen. Med kvarten: 9 av 30, och över alla spel 74 mot 77. Rundturen frågades mitt i sändningen i 1 spel före, 3 utan rättningen och 0 nu. Medan en jagare hörs blir provet nästan
  aldrig klart (1 av 26): larm, eller ett annat råd som kaptenen följer, avbryter det.
- **Känt:** efter ett nej på påminnelsen frågas rundturen strax, medan radion ännu vill ha rapporten om fartyget. Då avbryts den oftare (13 av 30 mot 9 av 29 när den kom efter 20 minuter).
