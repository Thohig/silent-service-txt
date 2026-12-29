## 2026-12-29 – Still under isen efter löst uppgift: navigatören föreslår farten utan den lösta platsen

- **I spelet:** ligger båten still under isen efter att uppgiften är löst säger navigatören "Vi ligger still under isen. Föreslår fart 5" (fart 3
  grundare än 45 m). På grenen sa han ingenting: båten blev liggande på 60 m i över en timme fast kaptenen sa ja till allt. På den utlagda versionen
  kom rådet, men med vägen till den lösta platsen ("kurs mot råkplatsen 1, 4,5 sjömil i 222, fart 5"), som var larmet `råd_om_slut`.
- **Orsaken, bekräftad i omspelningen:** `_still_watch` (`sim/stations/navigation/ice.py`) byggde ordern "kurs mot råkplatsen 1, fart 5" så länge
  `Knowledge.task_place` stod kvar, och den står kvar på kortet efter "Uppgiften är löst". Sedan 2026-12-28 får varje råd som börjar med kursen mot
  en löst uppgifts plats navigatörens eget veto (`_task_course_vetoed`). Rådet gjordes om i varje tick och fick vetot varje gång (nord3 fred ja 2:
  från 22.45.28 och så länge omspelningen följdes, till 23.54; `_task_order` ("råkplatsen 1", 90), `order_tasks_t` 3920). Samma sekund i samma spel på den utlagda koden: rådet
  sades 22.45.31 med platsen.
- **Rättningen:** `_still_watch` frågar `_task_over` innan platsen tas med. Är uppgiften löst, bruten eller ersatt av en utan plats ges rådet som när
  ingen uppgift finns: bara farten. Vetot är orört, så vägen mot en löst plats kommer inte tillbaka. Ingen ny fras (`nav.suggest.still` hade redan
  formen utan plats), `Game` och `World` orörda.
- **En följd att känna till:** nära en plats (inom `STILL_NEAR_NM`) föreslogs förut "fart 3" utan kurs också efter att uppgiften var löst, eftersom
  platsen räknades som uppgiftens. Nu räknas den inte, och rådet är "fart 5" på djupet som utan uppgift (nord3 kris ja 1, krig ja 1, råken krig ja 8).
- **Var:** `sim/stations/navigation/ice.py` (`_still_watch`). `tests/test_barents_uppdrag.py`
  (`test_a_boat_lying_still_under_the_ice_after_a_solved_task_is_offered_the_speed_alone`, faller utan rättningen: inget råd alls).
  `docs/system/scenarier.md` (Vidare ur råken), `docs/system/besattning.md` (*Vägen hör till sin order*).
- **Fyndet:** provköraren på grenen larm-362 (`.matning/larm-362-fullt/rapport.txt`), larmet `stilla` i "nord3 fred ja 2" och "råken krig ja 9":
  "still på 60 m i 10 min, beordrad fart 0, uppdrag patrull".
- **Mätt** (på en Mac, `skytt._job` med ja-boten, ett spel i taget per sida, samma frön före och efter; före är grenen utan rättningen):
  - De två spelen: före larmet `stilla` i båda (22.51.50 och 22.00.30); efter inget larm, rådet "fart 5" 22.45.31 respektive 21.47.04, ja-boten
    svarar och båten går vidare. Råken krig ja 9 på den utlagda koden: "kurs mot råkplatsen 1, fart 5" 21.47.04.
  - 28 andra spel under isen, 4 timmar var: nord3 i fred, kris och krig frö 1 och 3–9 (fred), 1–3 och 6–9 (kris, krig), och uppdraget råken i krig
    frö 1–4, 8 och 10 (med och utan uppdraget). 22 är lika rapport för rapport (kontrollsumma), 6 skiljer: i tre kommer rådet där inget sades förut ("fart 5" i
    nord3 fred 4 och 5, "fart 3" i råken 10), i ett är "fart 3" nu "fart 5" (råken 8), och i två sägs still-rådet färre gånger (kris ja 1:
    två blev ett, krig ja 1: tre blev två). Ingen båt förlorad och inget larm från oraklet på någon sida i de 28, och 28 klara uppgifter på båda.
    Rapporterna är 6537 före och 6516 efter.
