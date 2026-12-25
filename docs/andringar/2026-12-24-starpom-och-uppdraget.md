## 2026-12-24 – Starpom håller fast vid uppdraget

- **Kaptenens fall:** starpom sade ja till titten mot fraktfartyget och samma minut till djup 120, under skiktet, för en jagare på nio sjömil som inte
  hade oss. Felet låg i rådet, inte i starpom: att ett följt råd står fast gällde i tio minuter, och varje hot i plottet gjorde försiktigheten till en fara.
- **Uppdragets pågående steg skyddar det som det behöver**, så länge det pågår: masterna för titten, fotot, fyrarna och rapporten, kursen och farten
  på vägen dit, väntläget och posten. Plottets ben om andra fartyg, sökbenen, skiktet, smygmotorn och botten väntar, också för en kapten som har befälet själv.
- **Platsen hålls tills uppgiften där är gjord**, också de sista sjömilen och mot en styrka som går: inga sökben, inga ben om fartygen till ankars, inget vrak,
  och går vi ändå bort tar navigatören oss tillbaka. Har kaptenen själv styrt bort är det hans sak.
- **En verklig fara går före som förut** (jakt, flyg, stark radar, skador, ett örlogsfartyg inom 5 sjömil). Starpom säger då varför: "Vi lämnar
  fraktfartyget så länge, de jagar oss.", och när det varit lugnt: "Faran är över. Vi söker upp fraktfartyget igen. Upp till masterna går vi tidigast
  om 19 minuter." Tar kaptenen befälet, eller är uppgiften gjord, sägs det inte.
- **Medan rapporten sänds** avbryter inte skiktet den, och efter att ha lyssnat akterut går vi upp i fart igen också när den gamla kursen leder bort.
- **En patrullbåt är ett örlogsfartyg**, också när bara periskopet sett henne och plottet saknar avstånd. Vet besättningen om ett inom 3 sjömil är vi inte
  uppe för fotot. Hon glöms inte när sonar tappar henne utan räknas i 20 minuter, men sedan inte längre: förut låste en patrullbåt som bara setts i
  periskopet uppdraget i timmar.
- **En mycket stark radar är ett örlogsfartyg nära** i en halvtimme, en timme när det händer igen. Starpom sade "Faran är över" och gick upp intill bevakaren.
- **Fraktfartyget som gått ifrån oss:** på turbinen ikapp det om det går inom en timme. Annars säger vakthavande "Vi hinner inte ikapp det." och
  slår av på farten, i stället för att starpom sade att vi tog upp det.
- **Vakthavande säger varför titten väntar:** "Fraktfartyget är nära, men någon pingar. Vi väntar på djupet." I grov sjö håller trimmaren periskopdjupet
  för en kort titt på fyra minuter, om ingen fara är nära.
- **Botten mitt i uppdraget** kräver en fara som gäller oss: mot ett fartyg som bara är nära räcker djupet. Navigatörens väg runt ett grund stoppas aldrig av uppdraget.
- **Till botten utan en fara** är att ge upp uppdraget: då ringer han. Är kaptenen utloggad blir det en lapp, och uppdraget går vidare.
- **Var:** `sim/advice.py` (regel f, `Step`), `sim/stations/steps.py`, `Station.precaution`, `Game.danger_now`, `sim/stations/starpom.py`, `docs/system/besattning.md`.
- **Mätt** (`kalibrering/starpom_uppdrag.py`, alla slags uppdrag i de fyra haven, siffrorna i `kalibrering/README.md`): beslut som bröt uppdraget utan fara
  90 ⇒ 33 på 75 patruller och minuter på väg bort 659 ⇒ 503 (422 av dem är första uppdraget, som inte har något steg); i krig 53 ⇒ 24 och 255 ⇒ 34 på 24.
  Minuter på mastdjup nära örlogsfartyg 132 ⇒ 53, i krig 49 ⇒ 20. Inga förluster. Kvar är mest plottets ben och att lyssna akterut. Scenariernas
  fingeravtryck är detsamma.
- **Efter granskningen** (foto, 12 patruller var, före ⇒ efter): minuter på mastdjup inom 3 sjömil från ett örlogsfartyg 35 ⇒ 4 i kris, 21 ⇒ 4 i krig, 12 ⇒ 8 i fred;
  "Faran är över" med ett inom 3 sjömil 18 ⇒ 5, 5 ⇒ 3 och 18 ⇒ 6; på botten 171 ⇒ 0 min; fotograferade 3 ⇒ 7 av 36. Inga förluster.
- **Priset i anfall i krig:** att hålla vägen mot konvojen ger mer jakt, och det är inte slump: 926 ⇒ 1396 jagade minuter på 28 patruller (+17 min var, 95 % 5–29),
  sjunkbomber 0 ⇒ 28, en träff, ingen förlust och inget sänkt, för starpom skjuter inte utan kaptenen. Om han då ska hålla större avstånd är kaptenens beslut.
- **Starpom fotograferar när ordern kräver det** (kaptenens beslut; `ORDER_MANDATE`): också med kaptenen i hytten eller utloggad. Att sända
  röjer båten och är fortfarande kaptenens.
