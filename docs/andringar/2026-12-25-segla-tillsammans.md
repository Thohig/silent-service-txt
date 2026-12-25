## 2026-12-25 – Två som seglar ihop: staben ger paret gemensamma uppdrag (BK2)

- **Syns inte än.** Det här är uppdraget för två kaptener som valt varandra. Koden, menyn och platsen (BK1) byggs för sig, och tills dess når bara
  tester och mätningar det. Den som inte är i ett par får samma uppdrag som förut, och äldre sparfiler läses.
- **I spelet, när BK1 är inne:** båda får genast veta att de opererar tillsammans, med kamratens namn. Uppdraget kommer när båda är klara; den som väntar på en
  ny kamrats rundtur får veta när den senast är över. Är någon ny blir det vakten, annars växlar vakten och avledningen, och i krig konvojen.
  Går inget att lägga ut får båda vanliga uppdrag, och staben försöker igen. Efteråt frågar staben om de vill fortsätta. Den som blir ensam får veta det och har ett uppdrag.
- **Var:** `sim/paret.py` (ny: paret, gränssnittet för servern och reglerna), `sim/samarbete.py`, frågan ombord i `sim/stations/radio/coop.py`. Reglerna i
  `docs/system/scenarier.md`, gränssnittet i `docs/system/varlden.md`. **Tester:** `tests/test_paret.py`.
