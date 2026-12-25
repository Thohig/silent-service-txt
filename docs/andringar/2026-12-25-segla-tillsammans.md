## 2026-12-25 – Två som seglar ihop: staben ger paret gemensamma uppdrag (BK2)

- **Syns inte än.** Det här är uppdraget för två kaptener som valt varandra. Koden, menyn och platsen (BK1) byggs för sig, och tills dess når bara
  tester och mätningar det. Den som inte är i ett par får samma uppdrag som förut, och äldre sparfiler läses.
- **I spelet, när BK1 är inne:** båda får genast veta att de opererar tillsammans, med kamratens namn. Uppdraget kommer när båda är klara; den som väntar på en
  ny kamrats rundtur får veta när den senast är över. Vakten är alltid det första, sedan växlar vakten och avledningen, och i krig konvojen för två som inte var nya.
  Går inget att lägga ut får båda vanliga uppdrag, och staben försöker igen. Den som blir klar först väntar högst 40 min på den andra, sedan frågar staben båda om de vill fortsätta. Nästa post
  är alltid en annan än den förra. En kamrat som inget gör och inget svarar håller aldrig den andra. Den som blir ensam får veta det och har ett uppdrag.
- **Granskningen** (två granskare, samma dag) hittade 18 fel, och de i koden är rättade med prov som faller på det gamla: havet föll när en förlorad båts plats fick en ny båt, ordern lästes före
  kriget, konvojen gick förbi anfallens spärrar, kamraten fick veta om en skada inom en halv minut, staben frågade om man ville fortsätta med en sänkt båt, väntan kunde bli tre timmar, och posten låg
  ofta där båten redan var. Provkörarens två larm fanns på main sedan tidigare och är inte rörda.
- **Mätt** (96 spel, `kalibrering/README.md`): ordern inom 30 min i 92, ingen väntan över 45 min, vakten löst 104 av 104. **Avledningen löstes 0 av 10 gånger och konvojen 0 av 14**: botarna klarar dem inte,
  och om två kaptener gör det är inte visat. I 57 av de 104 vakterna hann den ena inte klart med sin del innan väntan var slut.
- **Det som sparas** om paret står i `docs/SERVER.md` § 3, på menyns sida *Det servern sparar* och i README.
- **Var:** `sim/paret.py` (ny: paret, gränssnittet för servern och reglerna), `sim/samarbete.py`, frågan ombord i `sim/stations/radio/coop.py`. Reglerna i
  `docs/system/scenarier.md`, gränssnittet i `docs/system/varlden.md`. **Tester:** `tests/test_paret.py`.
