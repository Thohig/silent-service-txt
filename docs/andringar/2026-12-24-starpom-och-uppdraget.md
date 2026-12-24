## 2026-12-24 – Starpom håller fast vid uppdraget

- **Kaptenens fall:** starpom sade ja till titten mot fraktfartyget och samma minut till djup 120, under skiktet, för en jagare på nio sjömil som inte
  hade oss. Felet låg i rådet, inte i starpom: att ett följt råd står fast gällde i tio minuter, och varje hot i plottet gjorde försiktigheten till en fara.
- **Uppdragets pågående steg skyddar det som det behöver**, så länge det pågår: masterna för titten, fotot, fyrarna och rapporten, kursen och farten
  på vägen dit, väntläget och posten. Plottets ben om andra fartyg, sökbenen, skiktet, smygmotorn och botten väntar, också för en kapten som har befälet själv.
- **En verklig fara går före som förut** (jakt, flyg, stark radar, skador, ett örlogsfartyg inom 5 sjömil). Starpom säger då varför: "Vi lämnar
  fraktfartyget så länge, de jagar oss.", och när det varit lugnt: "Faran är över. Vi tar upp fraktfartyget igen." Uppdragets råd kommer då genast.
- **Till botten utan en fara** är att ge upp uppdraget: då ringer han. Är kaptenen utloggad blir det en lapp, och uppdraget går vidare.
- **Var:** `sim/advice.py` (regel f, `Step`), `sim/stations/steps.py`, `Station.precaution`, `Game.danger_now`, `sim/stations/starpom.py`, `docs/system/besattning.md`.
- **Mätt** (`kalibrering/starpom_uppdrag.py`, alla slags uppdrag i de fyra haven, siffrorna i `kalibrering/README.md`): beslut som bröt uppdraget utan fara
  122 ⇒ 38 på 138 patruller, i krig 49 ⇒ 19 på 30, och ingen fler förlorad (0 ⇒ 0 och 1 ⇒ 0). Kvar är mest plottets ben om fartygen vi ska följa och att
  lyssna akterut i tre minuter på vägen. Scenariernas fingeravtryck är detsamma.
- **Starpom fotograferar när ordern kräver det** (kaptenens beslut; `ORDER_MANDATE`): också med kaptenen i hytten eller utloggad. Att sända
  röjer båten och är fortfarande kaptenens.
