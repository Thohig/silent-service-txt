## 2026-12-24 – Råd som inte tar ut varandra: passen, vägen hem, bombad i 6 knop och övningsduellen

- **I spel:**
  - **I passen i krig** sade starpom "sakta, det var troligen farten de hörde", och vakthavande strax därefter "turbin, fart 10", också till den som redan
    saktat. Nu säger starpom "håll farten nere" till den som saktat, och vakthavandes råd gäller bara djupet i en kvart från att vi senast gick fort.
    Faller laddningarna nära gäller farten bort från platsen ändå, i ett pass högst 10 knop också där det är för grunt att gå djupare.
  - **Vägen hem:** sonar fick ja till att lyssna akterut, och navigatören avbröt efter några sekunder med turbin och 8 knop. Nu väntar han tills det är tomt
    och kaptenen haft en minut på sig att svara på vägen tillbaka. Hemkallade ber sonar inte heller om 4 knop eller en gir mot en tappad kontakt, och vägen
    ut går aldrig så fort att propellern kaviterar på djupet (28 meter: 7 knop).
  - **Sjunkbomber nära i 6 knop** gav inget råd om det förra var färskt: gränsen var 5 knop, och språnget räknas först över 6.
  - **Övningsduellen** ges inte åt en båt som har stabens fråga om ett gemensamt uppdrag. Den andra kaptenen hade sagt ja och blev utan.
- **Var:** `EvasionMixin._slowed_down` och `SLOW_KN`, `PassageStation.was_loud`, `EngineeringStation.slip_away`, `BafflesMixin.listening_astern`,
  `ExitMixin._listening_astern`, `NorskaMixin._may_exercise`.
- **Mätverktyget:** `skytt.py haven skede=hem` löser krisen efter en kvart och kallar hem, så att vägen ut provkörs; med i snabbt och fullt läge.
- **Tester:** `tests/test_passet.py`, `tests/test_baffles_everywhere.py`, `tests/test_spaning.py`, `tests/test_norska_uppdrag.py`, `tests/test_orakel.py`.
