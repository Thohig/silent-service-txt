## 2026-12-28 – Radions råd om det stympade telegrammet prövas som andra råd

- **I spelet:** kommer långvågen in stympad och rådet om djup 40 och fart 3 skulle gå emot det som gäller då (jakten, ett råd kaptenen nyss följt,
  ett råd åt ett annat håll minuten innan), säger radion bara beskedet: "Långvågen kom in stympad, farten över 3 knop och djupare än 40 meter. Vi lyssnar
  vidare på omsändningen." Inget förslag och inget att svara ja på. Förut kom "Föreslår djup 40 och fart 3" tolv sekunder efter att kaptenen följt
  vakthavandes "djup 130" mot pingarna.
- **Också utan en fara just då** (granskningen): det första steget prövade rådet bara medan en fara var registrerad (`Game.danger_now`). I ungefär vart
  tionde följt jaktråd är ingen det tolv sekunder senare (15 av 113 i Karibien, kris, frö 121–130), och då kom rådet som förut: "djup 40 och fart 3" elva
  sekunder efter ett följt "djup 200" mot jagarna (frö 108), med ja-boten på väg upp bland signalsjunkbomberna. Nu avgör rådens vanliga prövning ensam.
  Det gäller också radions eget "lämna platsen, djup 100" efter en sänd rapport, och i världen "vi har lyssnat, djup 280" och sonars skikt minuten innan (g).
- **Oförändrat:** utan ett råd som står fast kommer rådet som förut, också efter radions egna steg mot kabeln (`ANY` när det väl getts) **och också medan en
  fara pågår som inget spärrar** (ekot, radarn, ett nära fartyg): då föreslår radion fortfarande djup 40 och fart 3 mitt under pingarna (Karibien, kris,
  frö 106; krig frö 102). Det följer Rådens ordning och är antecknat som en fråga i `docs/TODO.md`. Kaptenens egen order stryker det följda rådet på den
  axeln, så efter hans eget "djup 45" kommer rådet. Remsan med de oläsbara grupperna, omsändningen och en gång per fönster är som förut. Ingen ny fras:
  det är den som redan sades när djupet och farten var beordrade.
- **Varför så:** rådet kan inte vänta som andra råd (det sägs en gång per fönster, och omsändningen kommer ändå), och bara råden väntar, aldrig rapporterna
  (Rådens ordning). Under jakt sades förut ingenting alls när rådet gällde djupet: vakthavandes veto (`HUNTED_UP_DEPTH`) tog hela förslaget med beskedet. Nu sägs beskedet.
- **Var:** `ReceptionMixin._garbled_yields` (`sim/stations/radio/reception.py`): rådets vanliga prövning utan `ANY` (`Game.advice_wait`, reglerna a, c
  och g). `tests/test_radio_vlf.py`. `Game` och `sim/advice.py` är orörda.
- **Fyndet:** provköraren 2026-12-28, Karibien i kris, två båtar, frö 1: `råd_vänds` och `råd_mot_varandra`. Faran var ekot (`echo`), som inget spärrar,
  så det var de följda rådens regler (c, g) som `ANY` gick förbi, inte (a).
- **Mätt, första steget** (`varldsorakel.run`, två båtar, ja-boten, 6 h, två spel åt gången): samma spel utan de två larmen, inga nya, båda båtarna kvar; 78 svar på
  förslag blev 75 och vakthavandes jaktråd 20 blev 19. Tjugo andra spel (Karibien kris frö 2–13, Karibien krig frö 1–4, Norska havet kris frö 1–4) är
  oförändrade: utfall, larm, antal rapporter och svar lika. Inga båtar förlorade före eller efter. Ett stympat telegram kom i ett av de tjugo (krig frö 3),
  utan fara, med rådet som förut. Fingeravtrycket (scenarierna) är oförändrat.
- **Mätt, rättningen efter granskningen** (en båt, ja-boten, `HavsOrakel`, två spel åt gången; granskarens riktade spel, där båten sätts på 42 m och
  mottagningen blir klar 8–15 s efter ett följt djupråd utan registrerad fara): Karibien kris frö 101–120, stympat i 13 spel. Före (granskarens körning; frö 108 spelat om
  med samma utfall): förslaget i 13 av 13 och larm (`råd_vänds`, `råd_mot_varandra`) i 8. Efter: beskedet utan förslag i 13 av 13 och inga larm. Kontrollerna är lika före och efter: i lugn utan
  följt råd (kris frö 101, 103, 105, 106) kommer förslaget, och med ekot, radarn eller ett nära fartyg utan följt råd likaså (kris 101, 103, 106, krig 102).
  Omanipulerat: tolv av första stegets spel spelade om (Karibien kris 1–6, krig 1–4, Norska havet kris 1–2) är lika rad för rad (utfall, larm, svar,
  antal rapporter), och ingen båt förlorad. Luckan är alltså bara sedd stängas i de riktade spelen, inte i ett omanipulerat.
