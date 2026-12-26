## 2026-12-26 – Kopian av världen före varje byte är installerad på servern (ST4)

- **Vad det betyder:** inget ändras för spelaren. Skripten som tar en kopia av världen före varje byte ligger på servern sedan 2026-12-26, och nästa byte tar den första. En kort checklista säger hur de läggs dit, kontrolleras och tas tillbaka
  (`docs/SERVER.md` § 5, Bytet och backningen).
- **`deploy/prova.sh`** (ny) provar bytet, kopian, en version som inte svarar och backningen med datorns egna verktyg i en tillfällig mapp. `installera.sh` kör den först, och avbryter innan något ändrats om den faller: servern har
  Ubuntu 26.04 med andra grundverktyg än behållaren som skripten provades i.
- **`installera.sh`** byter varje fil i ett steg (ett byte som redan kör läser klart sin gamla), säger nej till mer än en nyckel (den andra raden hade blivit en nyckel utan spärrar), och säger att tjänsten inte är omstartad.
- **Checklistan** går att köra om: kopian av de gamla skripten skrivs aldrig över, och återgången stannar om den inte går att läsa (förut togs `k114-gemensamt` bort ändå, och varje byte därefter föll).
- **Bytet** (`k114-byt`): en server som inte hinner svara på 3 s räknas inte som nere förrän femte gången i rad, för någon kan vara inne; den gamla versionen startar också när disken inte tar emot en ny länk; och en kopia
  som väntar på att läggas tillbaka tas inte bort för sin ålder.
- **Gränserna:** `MemoryMax` 1,5 GB och `CPUQuota` 150 % är oförändrade i filen. De gäller genast vid installationen, så checklistan jämför dem med serverns först.
- **Python 3.15.3 till 3.12:** sparfilerna går att läsa och spela vidare åt båda hållen (tre frön, alla hav och pass, och lobbyn), och hela kedjan från de gamla skripten till de nya och tillbaka är provad med riktig server på en Mac.
  `kalibrering/sparprov.py --python-gammal` bygger de gamla filerna med den Python servern går på.
- **Tester:** `tests/test_deploy.py` (installationen mot en låtsad server som går, och checklistans egna kommandon, körda två gånger, avbrutna och tillbaka), `tests/test_sparprov.py`.
