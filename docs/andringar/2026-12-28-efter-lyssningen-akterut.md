## 2026-12-28 – Efter lyssningen akterut är kursen mot fraktfartyget nästa steg

- **I spelet:** när sonar lyssnat klart akterut och sagt "Akterut är tomt, ingenting i kölvattnet" ger vakthavande kursen mot fraktfartyget utan
  att säga "Vi avbryter lyssnandet akterut". Förut kom de orden nio sekunder efter sonars besked, fast lyssningen just var gjord. Bryter rådet
  något annat som kaptenen följt (smygmotorn: "Vi avbryter smygandet") sägs det som förut. Inget annat ändras: samma råd, samma order, samma tid.
- **Regeln:** giren står kvar bland de följda råden i tio minuter (`Game.followed`, `advice.HOLD_S`) också när lyssningen är klar. Vakthavandes
  råd anger nu sonars gir som steget före (`follows`, `freighter.ASTERN`), och ett råd som är nästa steg bryter inget (rådens ordning d). Det är
  rätt i alla lägen där rådet ges, för medan sonar lyssnar på kaptenens ja ges det inte alls (`_sonar_listens`). `Game`, `World` och
  `sim/advice.py` är orörda, ingen ny fras.
- **Oraklet:** provköraren larmade `råd_vänds` på följden sonars gir, "Akterut är tomt" och kursen mot fraktfartyget. Den är den avsedda sedan
  2026-12-27 (`baffles._freight_next`: sonar ber inte om den gamla kursen och farten när vakthavandes råd står på tur). `HavsOrakel` minns nu när
  sonar senast sade att det är tomt (`astern_clear_t`), och paret är planerat bara när det beskedet kommit efter att giren följdes
  (`LISTENED_ASTERN`, prövat i `_elsewhere`, för kursen och farten). Kursen mot fraktfartyget mitt under lyssningen larmar som förut, och ett
  "tomt" från en tidigare lyssning räknas inte.
- **Var:** `kalibrering/orakel.py`, `sim/stations/freighter.py`. `tests/test_orakel.py` (två nya test, tre fall), `tests/test_utl18_raden.py`
  (ett nytt, två fall). `docs/system/besattning.md` (Rådens ordning d), `docs/system/scenarier.md`, `kalibrering/README.md`.
- **Fyndet:** provköraren natten till 2026-12-28, två larm `råd_vänds`: "karibien fred stavfel 2" (14:44:32, kurs 0 ⇒ 60 och tre minuter senare
  "kurs 317, fart 5") och "karibien fred borta 2" (kurs 97 ⇒ 37 och "kurs 105, fart 8").
- **Mätt** (på en Mac, två spel åt gången, sex timmar per spel): de två spelen igen, utan larm och med orden rätta, och 22 andra spel i Karibien
  på samma frön före och efter: ja-boten och stavfel i fred och kris på frö 1–5 (frö 2 i fred med stavfel är larmspelet), och två båtar
  (`borta`) i fred frö 1 och kris frö 1–2. Alla 24 har samma utfall före och efter, ingen båt förlorad (0 ⇒ 0), och de 20 spelen med en båt har samma
  mått spel för spel: 185 430 s som jagad på båda sidor, 1 335 råd, 729 uppdragsråd, 4 klara uppgifter (spelen med två båtar ger bara utfall
  och larm). Larm 2 ⇒ 0, inget nytt.
- **Efter granskningen (2026-12-29):** undantaget i oraklet var för brett för `råd_mot_varandra`, där det första rådet i paret är det senast givna
  och inte det följda: en gammal följd gir och dess "tomt" (de står kvar tills något annat följs på axeln) ursäktade en ny gir som ingen svarat på
  och kursen mot fraktfartyget inom minuten, det som spelets spärrar (`_course_asked`, `freight_course_due`) ska hindra. Nu krävs att det följda
  rådet är giren, och för två givna råd att just den giren följdes (`given` i `_elsewhere`). Sett bara i oraklet, inte i spel; ett nytt test, två
  fall. Mätningen ovan visar mest att inget annat flyttade: följden själv är sällsynt (ett spel av granskarens 62 på nya frön nådde den, karibien
  fred stavfel frö 21) och vilar på de två larmspelen, testen och det spelet; i kris är den inte prövad efter staben (`docs/TODO.md`, Utreda).
  Spelat om med det snävare oraklet, två spel åt gången: karibien fred stavfel frö 2 (larmspelet) och frö 21 går följden utan larm och utan "Vi
  avbryter lyssnandet akterut", frö 10 och 23 utan larm. Ett annat, äldre fel sågs: "Vi avbryter smygandet" utan skäl (frö 8, i `docs/TODO.md`).
