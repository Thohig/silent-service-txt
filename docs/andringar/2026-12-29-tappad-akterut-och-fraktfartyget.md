## 2026-12-29 – Kursen mot fraktfartyget väntar på giren mot en kontakt som tappats akterut

- **I spelet:** har kaptenen sagt ja till sonars "S-5 ligger akterut nu … Föreslår kurs 056, så hör vi den igen" ger vakthavande inte kursen mot
  fraktfartyget förrän sonar hört kontakten igen, och högst tio minuter efter jaet. Förut kom "Vi avbryter lyssnandet akterut … Föreslår kurs 344,
  fart 5" tre minuter och fyrtio sekunder efter jaet, två och en halv minut in på den nya kursen, innan giren gett något. När kontakten hörs igen
  kommer kursen dit utan orden om att lyssnandet avbryts: det är gjort. Sonars råd, orderna och fraserna är desamma.
- **Regeln:** `freighter._sonar_listens` gäller nu också giren mot en tappad kontakt (`ASTERN_LOST`): den pågår så länge rådet står bland de följda
  (`Game.followed`, kursen), är yngre än `advice.HOLD_S` och kontakten inte är hållen eller har fått en bäring sedan jaet (`_heard_since`; en kontakt
  plottet strukit väntar ingen på). Rådet om kursen anger giren som steget före (`follows`), så det bryter inget när det väl ges. `Game`, `World`,
  `sim/advice.py` och `baffles.py` är orörda.
- **Oraklet:** larmet `råd_vänds` var sant, en vändning mitt under lyssningen, och står kvar för den. Det som är nytt i spelet, kursen mot
  fraktfartyget strax efter "S-5 hörs igen", är nästa steg: `HavsOrakel` minns sonars senaste gir mot en tappad kontakt (`lost_astern`) och när
  varje kontakt senast sades höras igen (`heard_again`), och paret är planerat bara när just den kontakten hörts igen sedan just den giren följdes
  (`HEARD_AGAIN`, prövat i `_elsewhere`; för två givna råd också att giren följdes, `given`). En annan kontakt, eller ett besked från före giren,
  räknas inte.
- **Var:** `sim/stations/freighter.py`, `kalibrering/orakel.py`. `tests/test_utl18_raden.py` (två nya test, som faller utan rättningen),
  `tests/test_orakel.py` (två nya, fem fall). `docs/system/besattning.md` (Rådens ordning d), `docs/system/scenarier.md`, `kalibrering/README.md`.
- **Fyndet:** den fulla provkörningen på grenen `larm-362` (frö 363 i övergångarna), larm `råd_vänds`: "OWN2: sonar.suggest.astern_lost (kurs 356 ⇒
  56), 3 min senare off.suggest.freight_course 'kurs 344, fart 5'". Spelet är övergången frakt karibien kris råd vila 363, kamratens båt (båt 2,
  ja-boten), kl. 07:42:04–07:46:04; inte "karibien fred borta 2", som spelat om här går utan larm. Sonar hade inte sagt något mellan giren och
  kursen: S-5 hördes igen först 07:53:26.
- **Mätt** (i en molnsession, Linux, två spel åt gången, samma frön före och efter): larmspelet 1 larm ⇒ 0: giren följs 07:42:24, "S-5 hörs igen,
  bäring 172" 07:50:25, och 07:50:34 "Fraktfartyget bör vara cirka 3,9 sjömil bort i bäring 012. Föreslår kurs 299, fart 5", utan "Vi avbryter".
  18 spel i Karibien på sex timmar (fred och kris, ja-boten, stavfel och två båtar, frö 1–3): alla lika spel för spel, 0 larm ⇒ 0, ingen båt
  förlorad (0 ⇒ 0), 3 klara uppgifter ⇒ 3, 105 490 s som jagad och 811 råd på båda sidor (måtten finns för de 12 spelen med en båt). 65
  övergångar med fraktuppdraget i kris (frö 361, 362, 364, 365, alla skeden och sätt): samma utfall, samma minuter och samma två äldre larm på
  båda sidor (`samma_råd` på `trim.heave` frö 362, `råd_vänds` `off.suggest.down` och `radio.suggest.air_clear` frö 365; inte det här stegets).
- **Inte visat:** följden är sällsynt. Bara larmspelet nådde den; i de 83 andra spelen ändrades ingenting, så de visar att inget annat flyttade,
  inte vad väntan kostar uppdraget. I larmspelet gick fraktfartyget från 5,2 till 3,9 sjömil under väntan, och jagarna hade båten igen 07:55:33 i
  båda fallen. Fraktuppdraget efter staben (`skytt.py haven uppdrag=frakt`, frö 1–8) gick inte att ge, som förut (`docs/TODO.md`). Fallet där
  kontakten aldrig hörs igen (kursen efter tio minuter) är bara prövat i test.
- **Sett på vägen:** kontakten sonar ville höra igen var en pingande jagare som bara var klassad "ytfartyg", fem minuter efter att vi skakat av
  oss den. Det är `baffles._dangerous`, och står i `docs/TODO.md` (Utreda); inte rättat här.
- **Motgranskat och rättat (samma dag, tre fynd, alla tre stämde):**
  - *Väntan kostade uppdraget.* Frakt karibien kris frö 443 (två ja-botar, fem timmar): giren mot S-10 följs 08:22:55, fraktfartyget S-1 hörs igen
    08:24:40, 2,3 sjömil bort och på väg ifrån oss, och kursen dit hölls i 545 s. Den kom aldrig, och fraktfartyget missades; före steget
    fotograferades det 08:44:42. Nu väntar kursen inte när vägen dit är en upphinnare (fortare än tyst fart, `way[1] > APPROACH_KN[0]`): uppdraget
    går före att veta mer. Giren är då inte steget före utan bryts, och rådet säger varför med sitt eget skäl (`data["news"]`, `freighter.AWAY`,
    `phrases.WHY["away"]`): "Kapten, vakthavande. Fraktfartyget går ifrån oss. Fraktfartyget är S-1 cirka 2,3 sjömil bort i bäring 124. Föreslår
    kurs 059, fart 12, så hinner vi ikapp det." Mötet i tyst fart väntar som i steget, och blir det under väntan en upphinnare kommer kursen då.
    Oraklet larmar inte på ett råd som säger sitt skäl (`change.why`).
  - *Kursen kom före "S-5 hörs igen".* `_heard_since` slog om vid detektionen, men sonar samlar raden i tjugo sekunder (`LOST_BATCH_S`). Nu väntar
    kursen tills raden är sagd (`SonarRoom.regain_unsaid`, en ny liten metod som läser `_regained_batch`).
  - *Oraklets undantag var för snävt.* `HEARD_AGAIN` räknar nu också den samlade raden (`sonar.regained.many`, `data["contacts"]`) och "Konvojen
    hörs igen" (`sonar.convoy.regained`: dem av konvojens fartyg som hörs just då, ur plottets konvoj; `HavsOrakel._heard`).
  - **Var:** `sim/stations/freighter.py`, `sim/stations/sonar_room.py` (metoden), `sim/phrases.py` och `sim/en/fras_allmant.py` (skälet, på
    svenska, ryska och engelska), `kalibrering/orakel.py`. `tests/test_utl18_raden.py` (två nya test), `tests/test_orakel.py` (fyra nya fall);
    alla faller utan rättningen. `Game`, `World` och `sim/advice.py` är orörda.
  - **Spelat om** (Mac, ett spel i taget): frö 443 är nu lika med spelet före steget rad för rad, utom orden i rådet 08:26:32 ("Fraktfartyget
    går ifrån oss" i stället för "Vi avbryter lyssnandet akterut"), och fraktfartyget fotograferas 08:44:42. Larmspelet (övergången frakt
    karibien kris råd vila 363) som i steget: "S-5 hörs igen" 07:50:25, kursen 07:50:34, inget larm. Tvingat genom spelet med oraklet
    (granskarens `tvinga.py`): kontakten hörd 14, 20 och 26 s in i vakthavandes halvminut ger "hörs igen" först och kursen sedan, 0 larm (förut
    kursen nio sekunder före och larm `råd_vänds`); den samlade raden 0 larm (förut 1); en upphinnare under giren ger kursen efter två minuter
    (`advice.APART_S`) med skälet, 0 larm.
  - **Inte visat:** hur ofta en upphinnare möter giren är inte mätt (ett spel av 47 hos granskaren). Konvojens rad är bara prövad i test, inte
    spelad. Två kanter står i `docs/TODO.md`: en kontakt som hörs och tappas igen innan sonar hunnit säga det, och "Vi hör N av M" om konvojen.
