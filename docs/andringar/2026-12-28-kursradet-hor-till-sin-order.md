## 2026-12-28 – Kursrådet mot uppgiftens plats släpps när uppgiften är löst

- **I spelet:** när radion sagt "Uppgiften är löst" föreslår navigatören inte längre "Staben har gett en ny uppgift … kurs mot fyrplatsen 1". Förut
  kunde rådet komma tjugo sekunder efter beskedet, med ordern ombord tillbaka på patrull. Ett kursråd som redan står obesvarat när uppgiften blir löst
  dras tillbaka som andra råd som inte gäller längre ("Förslaget gäller inte längre"). Platsen står kvar på kortet, och kaptenen kan själv styra dit.
- **Regeln:** vägen hör till sin order. Navigatören minns vilken order platsen kom med (`_task_order`: platsens namn och `Knowledge.order_tasks_t`
  när staben gav den). Har ordern bytts sedan dess utan en ny plats är uppgiften löst, bruten eller ersatt (`_task_over`), och då
  (1) släpps det uppskjutna kursrådet (`_task_course_again`, som förut bara frågade om platsen fanns kvar bland lägena), (2) görs inget nytt
  (`_suggest_task_course`), och (3) får ett råd som redan gjorts navigatörens veto (`_task_course_vetoed` i `vetoes`): det sägs inte, och står det
  redan dras det tillbaka. En ny uppgift med plats kommer med sin egen order och får sitt råd som förut. Bara kunskapen frågas (ordern ombord), inte sanningen.
- **Orsaken var inte bara den uppskjutna prövningen:** i spelet från provköraren gjordes rådet fyra sekunder *före* beskedet, medan uppgiften ännu
  stod (sekund 10520, ur `_task_course_again`), och väntade sedan bakom radions och navigatörens andra råd tills ja-boten svarat (10545). Därför
  räckte det inte att pröva ordern när rådet görs: vetot tar det som redan ligger i kön.
- **Var:** `sim/stations/navigation/station.py` (`_task_order`, `_task_over`, `_task_course_vetoed`). `tests/test_advice.py` (tre nya test).
  `docs/system/besattning.md` (Rådens ordning, *Vägen hör till sin order*). `Game`, `World` och `sim/advice.py` är orörda, ingen ny fras.
- **Fyndet:** provköraren natten till 2026-12-28, larmet `råd_om_slut` i övergången "fyrar clyde fred råd vila 362" (`kalibrering/overgangar.py`).
- **Mätt** (på en Mac, `overgangar.run`, ja-boten, två spel åt gången): samma spel igen utan larmet, 88 rapporter blev 85, inget nytt larm. Sexton andra
  uppdrag med en plats, före och efter på samma frön, skedena råd och svar med övergångarna vila och ut: fyrar i Clyde i fred frö 1–8, bevakning i Clyde
  i fred frö 1–4, foto i Karibien i fred frö 1–4, 16 stammar och 63 övergångar (en nåddes inte, foto frö 1 svar). Alla 79 är lika rad för rad före och
  efter: samma rapporter (kontrollsumma), samma utfall, samma fem larm (tre `råd_vänds`, ett `råd_mot_varandra`, ett `samma_råd`, som fanns förut),
  58 klara uppgifter och ingen båt förlorad på någon sida. Regeln slår alltså bara till i det spel där felet fanns.
