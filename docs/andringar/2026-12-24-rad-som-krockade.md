## 2026-12-24 – Råd som drog åt var sitt håll, och en bot som stavar fel

- **I spel:** besättningen ber inte längre om två saker som tar ut varandra:
  - ingen fix på periskopdjup strax före Polarisbåten, och för radarn går vi till 40 meter när sonar har den som ska spelas in
  - inga sökben och inget ben åt plottet strax före kursen mot fraktfartyget, och ingen titt när periskopet nyss såg att sikten är för kort
  - en gir i taget för döda sektorn, och farten tillbaka efteråt kaviterar inte
  - plottet väntar fem minuter med sitt ben när navigatören nyss bett om en gir undan land eller grund
  - svarar kaptenen inte på "farten tillbaka" efter lyssnandet akterut påminner sonar en gång: båten blev kvar i 4 knop
  - två varningar om samma grund ger samma gir
  - radion ber inte om periskopdjup under is utan öppning, eller medan navigatören mäter en
  - `kurs mot vrak` upprepas inte när vi går dit, och samma undanmanöver först efter tio minuter till den som sagt nej (faller laddningar genast)
- **Mindre fel:** `eld mot S-4` utan en S-4 nekas genast också när båten lutar; `direktiv normal` höjer farten en gång under en dykning; en förlorad
  båts namn står en gång i båtraden; telegrafen och mottagna telegram klipps inte i 1440×900.
- **Provköraren** har boten `stavfel`: varannan order har ett skrivfel, också i hytten med starpom i befälet. Ett undantag i klockan är ett larm.
- **Var:** `baffles.py`, `plot.py` (`_land_ahead`), `freighter.py`, `evasion.py`, `officer.py` (`_radar_depth`), `navigation/`, `radio/`, `kalibrering/skytt.py` (`Typist`, `KNOWN`).
- **Prov:** `tests/test_rad_krockar.py`, `tests/test_orakel.py`. Siffrorna: `kalibrering/README.md`, Felen till utläggning 8.
