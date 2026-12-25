## 2026-12-25 – Det billiga prövas före en svit i Actions

- **I spel:** ingenting. Ett slutprov i utläggning 11 föll efter 25 minuter på att ändringsloggen inte var i takt, ett annat på ett odefinierat
  namn. Båda går att se på ett par sekunder.
- **Var:** `tests/forkontroll.py`. `tests/ci.py` kör ruff (F821, F823) och ändringsloggens test innan något pushas och stannar om något faller, med
  allt som är fel på en gång. Med `alla=1` stannar den också om en post väntar på att byggas in, och alltid om en inbyggd posts fil är
  ospårad (den följer inte med pushen). `tests/valj.py` kör samma ruff före testerna när Python ändrats.
- **Ruffs version** står bara i `tester.yml`: kommandot läses därifrån, och ett test vaktar det. Går ruff inte att hämta blir det en varning;
  finns versionen inte stannar den.
- **Ospårat som inte följer med pushen** stannar inget: ett utkast till en post blir en varning.
- **Provat:** kontrollerna tar ett par sekunder; planterade fel stannar före pushen (`tests/test_forkontroll.py`). Reglerna i `urval.far_valja` är orörda.
