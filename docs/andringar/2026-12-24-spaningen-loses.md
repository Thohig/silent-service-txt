## 2026-12-24 – Spaningen löses igen, och båten blir inte liggande efter botten

- **I spel:**
  - **Titten mot styrkan** väntar inte på att eskorten slutar pinga (det gör den aldrig). Vakthavande föreslår den när plottet inte har ett
    örlogsfartyg inom 5 sjömil, och säger att staben väntar på kurs och fart.
  - **Rapporten om styrkan** går med eskorten ned till 3 sjömil, och radion säger risken: "Obs, S-2 på 4,0 sjömil: de kan höra och pejla oss."
    Transporterna själva håller oss inte längre på djupet. Stark radar, flyg och jakt stänger som förut.
  - **Lösningen antecknas:** blir vi jagade innan rapporten är sänd kan den gå upp till en timme senare, med åldern utsagd.
  - **Har de drivit ned oss** väntar nästa titt och rapport tio till trettio minuter, inte tre.
  - **Anfall föreslås först när rapporten är sänd**, som stabens order säger.
  - **Lättar vi från botten utan fart** ber navigatören om fart 4 efter en halv minut. Förut kunde båten bli liggande i över en timme.
- **Varför det gick sämre:** titten hölls inne av väntan efter en nära ping, och varje ny ping började om den. Förut kom båten ofta upp av en
  annan orsak och låg redan uppe när lösningen kom.
- **Var:** `radio/sending.py` (`scouting`, `warship_near`, `_threat_to_report`, `_keep_force`), `OfficerStation._convoy_watch`, `Game.driven_lately`,
  `SteeringMixin._report_first`, `BottomMixin._lifted_watch`.
- **Mätt** (ja-boten, 480 h på frön som inte använts vid inställningen): rapporterade 7 av 73 ⇒ 22 av 75 (före rådens ordning 14 av 72).
  **Priset:** upp-och-strax-ned-igen 144 ⇒ 182 (före rådens ordning 422), en fjärdedel till en tredjedel fler. `kalibrering/README.md`, Spaningen.
- **Tester:** `tests/test_spaning.py`. Mätningen: `kalibrering/spaning.py`.
