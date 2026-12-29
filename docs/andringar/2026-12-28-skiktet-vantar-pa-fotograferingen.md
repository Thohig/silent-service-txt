## 2026-12-28 – Skiktrådet för det som inte är ett hot väntar medan fotograferingen pågår

- **I spelet:** uppe vid masterna för titten och bilderna föreslår sonar inte längre "S-1 är ny … Föreslår djup 110" om ett handelsfartyg, ett fartyg
  under sovjetisk flagg eller någon som pingar långt bort. Rådet väntar tills steget är klart, som det gjorde förut, men nu också när periskopet ser
  ett örlogsfartyg inom fem sjömil. Då är det vakthavande som säger varför vi går ned och hur djupt: "S-5 är nära. Föreslår djup 60". Den som jagar
  oss, någon som pingar nära och en kontakt som är ett hot ger rådet om skiktet genast, som förut.
- **Orsaken** (spelat om, Karibien i fred, frö 362, övergången "foto framme vila"): regel (f) höll rådet två gånger (17.07.01 och 17.07.10,
  `Wait("step", "fotograferingen")`). Under svepet såg periskopet patrullbåten S-5 på 4,4 sjömil. Ett örlogsfartyg inom 5 nm tar masterna ur steget
  (`StepMixin.step_now`: "rådet ned får komma"), och strax efter (17.07.24) kom sonars väntande råd på nivå 4, med skälet det hade när det gjordes: S-1,
  som periskopet åtta sekunder tidigare sett föra sovjetisk flagg. Ja-boten gick till 110 meter. Åtta minuter senare, 3,5 sjömil från ankarplatsen där
  gränsen för patrullbåten är 3 sjömil (`PHOTO_SAFE_NM`), bad vakthavande om periskopdjup igen: "Vi lämnar djupet vi höll". Granskningens gissning
  (`follows=""` under ett mastärende) var inte orsaken: inget mastärende gällde (`mast_errand()` var tomt).
- **Regeln:** `SonarRoom._layer_waits` (`sim/stations/sonar_room.py`): är det nya som rådet gäller inget hot (`_layer_threat`, samma prövning som
  nivån redan gjorde), och behöver uppdraget masterna (`Game.mission_step().up`, steget som det är utan örlogsfartyget) medan vi är uppe, ges rådet
  inte nu utan prövas igen (`later`). Inte när vi är jagade, har torpedlarm eller någon pingar nära. Ingen ny fras, `Game`, `World` och `sim/advice.py` orörda.
- **Var:** `sim/stations/sonar_room.py` (`_layer_threat`, `_layer_waits`, `_suggest_layer`), `tests/test_uppdragssteg.py` (tre nya test, ett faller
  utan rättningen), `docs/system/besattning.md` (Rådens ordning, *Skiktet för det som inte är ett hot väntar ändå*).
- **Fyndet:** provköraren natten till 2026-12-28 (`e2f73192`), larmet `råd_vänds` i "foto karibien fred framme vila 362".
- **Mätt** (på en Mac, `overgangar.run`, ja-boten, två spel åt gången, före och efter på samma frön): samma spel igen utan larmet. Nu säger vakthavande
  "S-5 är nära. Föreslår djup 60" elva sekunder efter svepet, och vägen upp kommer tio minuter senare med navigatörens fix. Därtill foto i Karibien i
  fred frö 1–16 (skedena framme och svar med hytten, ut och vila), fyrar i Clyde i fred frö 1–4 och frakt i Karibien i kris frö 1–4 (framme med ut och
  vila): 25 stammar, 103 prövade övergångar, 5 som inte nåddes. 125 av 133 rader är lika rad för rad. Larmen 11 ⇒ 10 (bara det rättade borta, inget
  nytt), klara uppgifter 10 ⇒ 10, bilder 7 ⇒ 7, ingen båt förlorad på någon sida, jagade sekunder 46 917 ⇒ 46 899, stridslarm 45 ⇒ 45, råd om skiktet
  25 ⇒ 23, vakthavandes råd ned 84 ⇒ 85. Två av skillnaderna är samma fel utan larm, borta nu: foto frö 14 (stammen: "Någon pingar långt bort … djup
  110" och 2,5 minuter senare "Vi lämnar djupet vi höll … periskopdjup") och frakt frö 3 (stammen: djup 130 för en avlägsen pingare med fraktfartyget
  0,9 sjömil bort, och periskopdjup igen efter 2,5 minuter); övergångarna efter de två stammarna följer med. Foto frö 8 framme vila (ett stridslarm
  till, 322 ⇒ 343 jagade sekunder) och fyrar frö 1 framme ut skiljer sig också, men de två spelen ger inte samma rapporter två gånger med samma kod
  (båda spelade om en gång till efter rättningen, med en tredje följd av rapporter), så de skillnaderna säger inget om rättningen.
- **Kvar** (i `docs/TODO.md`): vakthavandes egna gränser pendlar på samma sätt, 5 sjömil för patrullbåten utanför 3,5 sjömil från ankarplatsen och
  3 innanför. I frö 362 kom vägen upp nu efter tio minuter i stället för åtta, så oraklet larmar inte, men båten går fortfarande ned och upp.
  Och övergångarna vila och ut som inte går att spela om lika.
