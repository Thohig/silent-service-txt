## 2026-12-24 – Starpom håller fast vid uppdraget

- **Kaptenens fall:** starpom sade ja till titten mot fraktfartyget och samma minut till djup 120, under skiktet, för en jagare på nio sjömil som inte
  hade oss. Felet låg i rådet, inte i starpom: att ett följt råd står fast gällde i tio minuter, och varje hot i plottet gjorde försiktigheten till en fara.
- **Uppdragets pågående steg skyddar det som det behöver**, så länge det pågår: masterna för titten, fotot, fyrarna och rapporten, kursen och farten
  på vägen dit, väntläget och posten. Plottets ben om andra fartyg, sökbenen, skiktet, smygmotorn och botten väntar, också för en kapten som har befälet själv.
- **Platsen hålls tills uppgiften där är gjord**, också de sista sjömilen och mot en styrka som går: inga sökben, inga ben om fartygen till ankars, inget vrak,
  och går vi ändå bort tar navigatören oss tillbaka. Har kaptenen själv styrt bort är det hans sak.
- **En verklig fara går före som förut** (jakt, flyg, stark radar, skador, ett örlogsfartyg inom 5 sjömil). Starpom säger då varför: "Vi lämnar
  fraktfartyget så länge, de jagar oss.", och när det varit lugnt: "Faran är över. Vi tar upp fraktfartyget igen. Upp till masterna går vi tidigast
  om 19 minuter." Tar kaptenen befälet, eller är uppgiften gjord, sägs det inte.
- **Medan rapporten sänds** avbryter inte skiktet den, och efter att ha lyssnat akterut går vi upp i fart igen också när den gamla kursen leder bort.
- **En patrullbåt är ett örlogsfartyg**, också när bara periskopet sett henne och plottet saknar avstånd. Uppe för fotot är vi inte med ett inom 3 sjömil.
- **Till botten utan en fara** är att ge upp uppdraget: då ringer han. Är kaptenen utloggad blir det en lapp, och uppdraget går vidare.
- **Var:** `sim/advice.py` (regel f, `Step`), `sim/stations/steps.py`, `Station.precaution`, `Game.danger_now`, `sim/stations/starpom.py`, `docs/system/besattning.md`.
- **Mätt** (`kalibrering/starpom_uppdrag.py`, alla slags uppdrag i de fyra haven, siffrorna i `kalibrering/README.md`): beslut som bröt uppdraget utan fara
  90 ⇒ 33 på 75 patruller och minuter på väg bort 659 ⇒ 503 (422 av dem är första uppdraget, som inte har något steg); i krig 53 ⇒ 24 och 255 ⇒ 34 på 24.
  Minuter på mastdjup nära örlogsfartyg 132 ⇒ 53, i krig 49 ⇒ 20. Inga förluster. Kvar är mest plottets ben och att lyssna akterut. Scenariernas
  fingeravtryck är detsamma.
- **Starpom fotograferar när ordern kräver det** (kaptenens beslut; `ORDER_MANDATE`): också med kaptenen i hytten eller utloggad. Att sända
  röjer båten och är fortfarande kaptenens.
