## 2026-12-26 – De första tio minuterna: det första uppdraget kommer först och tar tio minuter (FT1–FT2)

- **I spelet:** starpom frågar om det lugna första uppdraget ungefär 25 sekunder efter inträdet, före rundturen och manöverprovet. Säger kaptenen ja kommer
  stabens order inom tio sekunder, och uppgiften är det första telegrammet. Det om stabens egna ubåtar kommer i ett nyöppnat hav först med svaret på rapporten: de går in en minut efter kaptenen. Båten visas efteråt, aldrig mitt i uppdraget.
  Ett nej ger rundturen strax, och nej till allt ett vanligt uppdrag, som förut. Under isen är ordningen som den var, för där tar uppdraget en timme eller mer.
- **Kortare:** fartyget börjar 4–5 sjömil bort i stället för 6–8, och benen är kortare. Såg periskopet inget, oftast i mörker, men plottet har en lösning går vi till
  rapporten efter en titt i stället för tre. Kvaliteten kommer ur datan som förut. Starpom säger "tio till femton minuter".
- **Var:** `HarborOfficer.OFFERS`, `OFFERS_ICE` och `_at_sea`, `PassageStation.update` (`FIRST_ORDERS_S`) och `_shown_around`, `FirstTaskMixin.first_orders`,
  `ERBJUDANDEN` i `minbat.ts`. Tiderna: `FIRST_NM` och
  `FIRST_WIDE_NM` i `sim/forsta.py`, `FIRST_LEG_S`, `LEG_S`, `LEG_MOST_S` och `UNSEEN_S` i `stations/first_mission.py`. Inga nya sparade fält.
- **Mätt** (Karibien genom serverns egen väg in, `tid 1`, ja efter 8 s, 16 frön i fred, kris och krig): första kontakten inom 127 s i alla 48 och rapporten sänd efter 529 s
  i median, inom tio minuter i 42 och senast efter 707 s; förut sändes ingen inom tio minuter och 9 av 48 inom en halvtimme. Alla 48 löstes med slutord och ingen båt gick förlorad.
  Svarar kaptenen först efter 20 s är medianen 625 s. Clyde och Norska havet löstes i 48 av 48 (förut 47), tiden till rapporten gick från 17–21 till 8–9 minuter, och i Clyde i krig
  gick tre av åtta båtar förlorade förut och ingen nu. På sexton nya frön var det ingen förut och en nu: förlusterna är alltså inte visat färre, och jakten är i stort sett lika lång. Barents hav är oförändrat, spel för spel.
- **Känt:** tippar världen till krig under den första minuten avbryter telegrammet genomgången efter ungefär två minuter; uppdraget gäller, och `första uppdraget` tar upp den igen.
  Hör sonar en ny kontakt just före ett nej kommer rundturen först när det varit lugnt i fem minuter, som förut. Den som svarar långsamt hinner oftast inte rapportera på tio minuter.
