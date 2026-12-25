## 2026-12-25 – Sonars lyssningsgir och plottets ben för oss inte ut ur havet (UT5)

- **Vad det betyder:** nära kanten kunde sonar be om en gir utåt för att lyssna akterut, eller plottet om ett ben åt det hållet, och strax efter sade navigatören att vi var på väg ut. Nu
  väljer de sidan som har minst 1,5 sjömil kvar till linjen där navigatören ber oss vända, också på vägen tillbaka efter lyssningen. Går ingen sida blir det inget råd. Hemkallade, eller på väg
  till nästa hav, gäller ingen kant. Bara i världen.
- **Var:** `leg_ok` och `inside` i `sim/stations/navigation/bottom.py`, `baffles.py`, `plot.py`. **Tester:** `tests/test_utl12_raden.py`.
