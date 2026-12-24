## 2026-12-24 – KM2: gemensamma uppdrag för två kaptener

- **I spel:** när två båtar i samma hav är utan uppdrag kan staben fråga om de tar ett tillsammans. Konvojen (i krig): den ena spanar, den andra
  ligger i dess väg och får spanarens rapporter genast på långvåg. Avledningen: den ena sänder en full rapport från en plats en bit bort så att
  fienden söker där, medan den andra närmar sig målet. Vakten: två poster som två delar av en spärr. Svaret är `staben ja` eller `staben nej`
  inom tio minuter; ett nej ger var och en ett vanligt uppdrag. Saknas spelare tar en medbåt den andra rollen. Går den ena bort får den andra
  veta det genast och kan göra klart sin del ensam.
- **Var:** `sim/samarbete.py` (staben), `sim/stations/radio/coop.py` (frågan, svaret, avledarens rapport), `Avledning` i `sim/botkapten/uppdrag.py`,
  `medbatar.give_way` (undantaget). Testerna i `tests/test_samarbete.py`.
- **Mätt:** `kalibrering/samarbete.py`, siffrorna i `kalibrering/README.md` (Gemensamma uppdrag).
