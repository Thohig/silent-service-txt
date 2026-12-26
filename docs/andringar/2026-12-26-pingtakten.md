## 2026-12-26 – Pingtakten gäller en och samma jagare, och marginalen under skiktet är mätt

- **I spel:** sonar ropar "Pingtakten har ökat kraftigt" när en och samma jagare pingar tätare, inte när två eskorter i nästan samma bäring pingar om vartannat (AN2). De falska
  larmen blev en tredjedel till hälften så många. Den som verkligen anfaller larmas som förut: nästan alltid på samma ping, någon gång på nästa, och i enstaka fall 15–70 s senare när han är långt borta. En patrullbåt som
  ligger några hundra meter bort när anfallet börjar larmas också i tid (rättat efter slutgranskningen).
- **Det sonar hör:** styrkan skiljer dem åt. Hörs två eskorter lika starkt i samma bäring går det inte, och då kan larmet fortfarande vara falskt.
- **Bieffekt:** ett falskt larm fick båten att gå undan innan någon hittat henne. Utan det har jagarna oss 3,5 ± 0,8 procentenheter längre i Norska havet och Karibien i krig. Förlusterna
  skiljer sig inte säkert (2 ⇒ 4 på 256 par spel).
- **Marginalen under språngskiktet** i råden ned undan radarn och flyget är som förut (AN3): 15 och 20 meter gav ingen vinst i Norska havet och Karibien. I Clyde i krig är det inte avgjort (44 ⇒ 25 förlorade på 144 par, mäts om på nya frön). Hinner skiktet förbi säger sonar till.
- **Scenarierna** har samma utfall som baslinjen. Sparfiler läses som förut.
- **Mätt:** `kalibrering/README.md` (Pingtakten och en och samma sändare; Marginalen under skiktet i djupråden).
- **Var:** `_pace_up` i `sim/stations/sonar_room.py`; mätningarna `kalibrering/pingtakt.py` och `skiktmarginal.py`, också i Actions (`matning_ci.py pingtakt`, `skiktet`). **Tester:** `tests/test_pingtakt.py`.
