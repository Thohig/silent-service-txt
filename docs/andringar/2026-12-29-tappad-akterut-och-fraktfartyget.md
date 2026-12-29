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
