## 2026-12-24 – Slutgranskningen inför utläggning 7: radiohytten i haven, och kaptenens felstavade order

- **Radiohytten på antenndjup** fällde havets klocka i de hav som har krisen dag för dag (`moscow` var inte importerad i
  `sim/stations/radio/cabin.py`; aldrig utlagt). Prov i alla fyra haven, och `tester.yml` letar nu efter odefinierade namn (ruff F821).
- **"Menade ni …?"** på en felstavad order verkställs aldrig av starpom, inte heller inom hans mandat: bara kaptenens ja gör det.
- **"Förbindelsen är tillbaka."** står i loggen med tiden nu och inte havets startklocka.
