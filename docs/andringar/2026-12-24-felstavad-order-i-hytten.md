## 2026-12-24 – En felstavad order i hytten stoppar inte längre havet

- **För spelarna:** skrev kaptenen till exempel `lägesraport` medan starpom hade befälet föll spelets klocka, och på servern kopplades alla
  kaptener i havet ned (de kom tillbaka när de anslöt igen). Nu står navigatörens "Menade ni …?" i loggen som vanligt, och ingen ringer om det.
- **Var:** `FirstOfficer.on_suggestion` och `suggestion_why` i `sim/stations/starpom.py`. Hittat när kaptenens hytt granskades; felet är äldre.
