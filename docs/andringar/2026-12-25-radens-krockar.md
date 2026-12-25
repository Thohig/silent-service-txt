## 2026-12-25 – Råden: faror utan råd, råd åt var sitt håll och samma råd igen

- **Pingare nära över skiktet:** har båten gått upp igen och jagare pingar inom tre sjömil föreslår sonar skiktet på nytt. Förut kom rådet bara för en ny pingare,
  och båten låg kvar på 25–40 meter mitt bland dem utan att någon sade något. Ligger vi uppe för flytkabeln avbryts den. Ett ärende vid masterna får gå klart.
  Också sjunkbomber som faller nära utan att sonar hört plaskat ger vakthavandes råd.
- **Två minuter mellan råd åt var sitt håll** (regel *g* i Rådens ordning): ett nytt råd på nivå 3–5 som vänder djupet, farten eller kursen i ett råd som gavs för
  mindre än två minuter sedan väntar, också när det rådet inte är besvarat. Faror och frister väntar inte, inte heller navigatörens "stanna här" under en öppning
  i isen, och inte hans väg bort från havets kant när en fara är nära.
- **Samma mätben tjatas inte:** säger kaptenen nej till plottets kurs, eller gör något annat, kommer samma kurs inte tillbaka för nästa kontakt på en halvtimme, och
  aldrig mer än tre gånger på en timme.
- **Efter lyssningen akterut:** hörde sonar något nytt, eller fick de oss, påminner sonar om den gamla farten när det är lugnt. Förut blev båten kvar i 4 knop.
  Har navigatören just vänt båten undan kanten eller land ber sonar inte om den gamla kursen.
- **Farten till duellens ruta** är aldrig högre än den som är tyst på djupet: maskin bad annars om lägre fart 20 sekunder senare, om och om igen.
- **Ankarplatsen, fraktfartyget, ryggen och fixen:** ingen ny titt när den förra visade att det är för långt; kursen till fraktfartyget väntar medan sonar lyssnar;
  navigatören går inte ned igen strax efter en rygg; och vägen till nästa plats väntar tills fixen är tagen.
- **På väg ned ur råken:** har kaptenen sagt ja till radions 100 meter ber navigatören inte om 60 på vägen, utan ger kursen till nästa plats när båten är under kölarna.
- **Flytkabeln och sonars fart:** medan kabeln är ute ber sonar inte om marschfarten igen; den kommer när radion är klar, också när
  navigatören under tiden bett om en gir.
- **Skadad båt:** föreslår besättningen en fart båten inte längre orkar går hon så fort hon kan. Förut blev det nej, och samma råd igen.
- **Stilla båt:** plottet ber inte om ett mätben när båten ligger stilla (det ger inget, och trängde undan navigatörens råd om fart); turbinen till duellens ruta
  föreslås inte strax efter smygmotorn; och samma titt mot ankarplatsen kommer inte igen förrän båten flyttat sig en halv sjömil eller tjugo minuter gått.
- **Duellen och öppningen som drivit iväg:** har kaptenen just gått mot den tappade ubåten väntar nästa sökben tio minuter; och är flytkabeln ute när en öppning saknas
  söker navigatören vidare på kabelns djup i stället för att ta båten ned till 60 meter: sakta, i 3 knop, för de djupaste kölarna når dit. När radion är klar
  föreslår han 5 knop på 60 meter.
- **Starpoms uppgång för en rapport:** två rapporter samtidigt håller nu var sin räkning, frågan kan inte hålla båten uppe hur länge som helst, och kaptenens nej gäller
  den rapport som han svarade på. Tar starpom befälet medan en fråga står obesvarad räknas gränsen från överlämnandet, också för nästa fartyg.
- **B-36 som hålls nere:** staben säger det högst en gång på sex timmar per båt.
- Allt utom starpoms uppgång gäller bara i världen (`Station.in_world`); scenarierna är som förut.
- **Provköraren** räknar nu också jagad tid, råd per timme, råd som jakten drar undan och klara uppgifter, så att samma frön går att jämföra före och efter.
  Oraklet skiljer på besättningens råd och kaptenens egna order efter "Menade ni …?", räknar skälet också mellan rådet och kaptenens ja, och larmar inte om bomber när båten
  varken kan gå djupare eller fortare, eller gör det besättningen nyss föreslog (inte i smygfart, och högst tio minuter; mätningen nedan gjordes med ett vidare undantag).
- **Mätningen** (provköraren i fullt läge i Actions, samma frön före och efter, 3 138 speltimmar): 60 nya larm före, 6 efter; `fara_utan_råd` 10 ⇒ 1. Fler frön (384 spel per
  arm, frön 21–28): förlorade båtar 21 ⇒ 18, klara uppgifter 289 ⇒ 295, tiden som jagad oförändrad (30,0 ⇒ 29,5 %), råd per spel 58 ⇒ 57.
  Sju av de gamla farorna larmar än på den gamla koden med det nya oraklet, så rättelserna i oraklet döljer dem inte.
- **Prövat och lämnat:** att låta jakten hålla uppdragsråden åtta minuter till (fler undandragna råd, inte färre), att ta bort rådet om vraket under jakt (ingen skillnad i
  förluster), och två sätt att få starpom utloggad att gira mindre (närmare eskorten). Siffrorna står i `docs/TODO.md`.
- **Var:** `sim/advice.py` (`apart`), `Game.lately`, `stations/sonar_room.py` (`_near_pinger_watch`), `baffles.py`, `plot.py` (`_leg_worn`), `duel.py`, `officer.py`,
  `freighter.py`, `passage.py`, `navigation/` (`station.py`, `exit_route.py`, `ice.py`), `report_ascent.py`, `sim/subpatrol.py`, `kalibrering/orakel.py`, `skytt.py`. **Tester:** `tests/test_utl12_raden.py`, `test_starpom_rapport.py`,
  `test_orakel.py`.
