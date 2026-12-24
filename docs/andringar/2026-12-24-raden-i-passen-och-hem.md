## 2026-12-24 – Råd som inte tar ut varandra: passen, vägen hem, bombad i 6 knop och övningsduellen

- **I spel:**
  - **I passen i krig** sade starpom "sakta, det var troligen farten de hörde", och vakthavande strax därefter "turbin, fart 10", också till den som redan
    saktat. Nu säger starpom "håll farten nere" till den som saktat, och vakthavandes råd gäller bara djupet i en kvart från att vi senast gick fort.
    Det gäller också rådet som redan låg i kön när kaptenen saktade. Är vi redan djupt nog föreslår han en kurs bort från den som pingar, i stället för ingenting.
    Faller laddningarna nära gäller farten bort från platsen ändå, i ett pass högst 10 knop också där det är för grunt att gå djupare.
  - **Vägen hem:** sonar fick ja till att lyssna akterut, och navigatören avbröt efter några sekunder med turbin och 8 knop. Nu väntar han tills det är tomt
    och kaptenen haft en minut på sig att svara på vägen tillbaka. Hemkallade ber sonar inte heller om 4 knop eller en gir mot en tappad kontakt, och vägen
    ut går aldrig så fort att propellern kaviterar på djupet (28 meter: 7 knop, 18 meter: 6). Kom rådet om vägen ut och sonars gir samma sekund ville sonar efteråt
    tillbaka till den gamla kursen, bort från vägen ut: nu väntar sonar medan ett råd om kursen står. Vakthavande vill inte upp för en titt på fartyg.
  - **Sjunkbomber nära i 6 knop** gav inget råd om det förra var färskt: gränsen var 5 knop, och språnget räknas först över 6.
  - **Övningsduellen** ges inte åt en båt som har stabens fråga om ett gemensamt uppdrag. Den andra kaptenen hade sagt ja och blev utan.
  - **Efter svåra skador** låg båten kvar i 1,5 knop i timmar fast reaktorn och framdrivningen var lagade, för farten som skadan sänkte höjdes aldrig igen och
    ingen sade något. Nu föreslår maskin den gamla farten när den går, om kaptenen inte själv valt en annan.
- **Var:** `EvasionMixin._slowed_down`, `_slow_holds`, `_away_course`, `EngineeringStation._note_cut` och `_speed_back`, `SLOW_KN`, `PassageStation.was_loud`, `EngineeringStation.slip_away`, `BafflesMixin.listening_astern` och `_course_asked`,
  `ExitMixin._listening_astern`, `NorskaMixin._may_exercise`.
- **Mätverktyget:** `skytt.py haven skede=hem` löser krisen efter en kvart och kallar hem, så att vägen ut provkörs; med i snabbt och fullt läge. Oraklet räknar inte
  samma kurs sagd igen som ett råd åt andra hållet, och inte radions kabel på väg hem (sambandstiden).
- **Mätt:** `skede=hem`, alla hav, ja, nej och slump, frön 2–4 (36 spel): 15 nya larm på main, 0 nu.
- **Tester:** `tests/test_passet.py`, `tests/test_baffles_everywhere.py`, `tests/test_damage.py`, `tests/test_spaning.py`, `tests/test_norska_uppdrag.py`, `tests/test_orakel.py`,
  `tests/test_convoy_look_after_aircraft.py`.
