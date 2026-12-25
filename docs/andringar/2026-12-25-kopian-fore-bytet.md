## 2026-12-25 – Bytet på servern tar en kopia av världen, och backningen är ett skript (ST4)

- **Vad det betyder:** måste en utläggning backas får kaptenerna tillbaka sina båtar som de var före den. Förut skulle kopian tas för hand, fast bytet sker av sig
  självt när ingen spelar. **Inte installerat på servern:** det gör kaptenen med kommandona i `docs/SERVER.md` § 5, Bytet och backningen.
- **Bytet** (`deploy/k114-byt`) stoppar tjänsten, packar haven, båtarna på väg och världens läge till `/opt/k114/kopior` (bara root läser), byter och startar. Går något fel på
  vägen startas den förra versionen och skälet står i läget: full disk, en trasig kopia, en packning som hänger, en tjänst som inte startar, ett skript som dödas mitt i.
- **Kopiorna** är högst tre, en per version, och högst 15 dygn gamla: med ordernas 15 dygn i filerna blir det de 30 som gäller för spelarnas text (§ 3). Sidan
  **Det servern sparar** och README säger det.
- **`k114-backa`** visar vad som försvinner och gör inget; med `--ja` packar det först det som går nu, lägger tillbaka den förra versionen med dess värld, och ångrar allt om något går fel.
- **Efter granskningen:** skripten går som root i en mapp som tjänsten skriver i. De följer inga länkar där, tar bara världens egna filer, och packar upp i `/opt/k114/backning`. En
  backning som dödas i sista stund förblir gjord; går världen inte att lägga tillbaka står tjänsten still i stället för att gå på en halv, också om datorn startar om (`/opt/k114/flyttar`);
  svarar en ny version inte får den förra sin värld från före bytet; en för stor värld eller en nästan full disk packas inte; och `k114-backa` säger om en ännu nyare version stoppas.
- **Var:** `deploy/k114-gemensamt` och `deploy/k114-backa` (nya), `k114-byt`, `k114.service` (startar inte på en halv värld), `k114-byt.service` (fem minuters gräns, får skriva i datamappen), `installera.sh`. **Tester:**
  `tests/test_deploy.py`. Prövat också med ett hav sparat av version 6: samma båtar och ägare efter bytet, den nya koden och backningen.
- **Prövat på Linux under systemd** (en behållare; vad som inte gick att pröva står i `docs/SERVER.md` § 5): bytet, full disk, 120 slumpade avbrott, strömavbrott mitt i flytten, backningen och
  installationen en gång till. **Två fel rättade:** ett hav som öppnats först efter kopian kom tillbaka ur sina egna säkerhetskopior efter en backning, så att en båt kunde finnas på två ställen;
  och `installera.sh` lägger enheterna före skripten, så att timern aldrig kör det nya bytet utan rätten att skriva i datamappen.
- **Efter granskningen på Linux:** en halv värld byts aldrig ut, packas aldrig och startas aldrig (förut kunde en förlorad anteckning ge det); den nytagna kopian är aldrig den som gallras, också om
  klockan gått bakåt; en ångrad backning lägger tillbaka havens egna kopior; bytet frågar efter rum en gång till precis före stoppet; och en enda missad fråga ångrar inte en lyckad backning.
- **Pythons version** (kaptenens beslut 2026-12-25): `k114-deploy` lägger ut med den som står i `.python-version`, 3.12, och nekar en annan. Förut tog uv den nyaste som fanns: 3.15 i Linuxprovet.
