## 2026-12-25 – Radion väntar i råken på sambandstiden

Två förslag ur UT8 (del 1 och 3) byggdes och mättes. Inget av dem klarade sitt krav. Kaptenen beslutade att ta med det första ändå; det andra är inte infört.
Siffrorna i `kalibrering/README.md` ("Radion efter klockan").

- **Radion i råken** (packisen, införd): radion sade "djup 100" efter rapporten ur råken, och fem minuter senare ville den stoppa i samma råk för sambandet. Är nästa sambandstid
  närmare än 15 minuter säger den nu att vi ligger kvar i öppningen tills vi tagit emot, och föreslår djupet därefter. Vill kaptenen ned genast ger han djupet själv, och
  beskedet säger vilket. En fara går före: jakt, flyg, radar, torped, eller ett örlogsfartyg eller en okänd ubåt nära eller nyss tappad. Då är väntan slut, och rådet att gå
  ned kommer ändå, också om kaptenen sagt nej till vakthavandes eller om radion går sönder. Väntan är inget skäl att vända på ett råd han följt, eller att fråga igen efter ett nej.
  - På 192 spel föll vändorna från 39 till 7. Missade sambandstider 108 ⇒ 111 av 576, och ingen båt förlorad. **Kravet föll:** på dess 72 spel blev de missade 44, och gränsen var 38
    (36 utan ändringen). På de 120 andra spelen gick de åt andra hållet, 72 ⇒ 67. Ingen sambandstid som båten låg kvar för missades (0 av 62).
  - Båtarna blev aldrig jagade i de spelen, så det som händer vid en fara är prövat i testerna, inte i mätningen.
  - Koden: `RadioStation._stay_window`, `_stay_danger`, `_stay_watch`, `_leave_after_radio`; `Concern.waits` i `sim/advice.py`.
- **Sambandet i duellen** (inte infört): arbetade plottet på en kontakt som kunde vara ubåten i ordern fick sambandet vänta, högst 15 minuter. Ubåten rapporterades då i 62 av
  128 spel mot 63. Väntan kom bara i 20 av 128 spel: oftast finns ingen kontakt när sambandstiden förvarnas.
