# Kön: det som återstår

Läget 2026-12-26: utläggning 1–14 är ute (den senaste `0f741c17`). Utläggning 15 byggs.
Uppdraget till den som bygger står i `docs/uppdrag/`; är det ute flyttas det till `docs/historik/uppdrag/`. Varje steg byggs, granskas på
nya frön, rättas och provas med hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här.

Main pushas bara på kaptenens ord, ett ja per utläggning. Villkor: hela sviten med bilderna grön på exakt den commit som ska ut,
`kalibrering/sparprov.py` mot den utlagda commiten felkod 0, säkerhetskopia av sparfilerna, och ingen sparad värld börjar om (annars
frågas kaptenen först). **Provköraren mot den utlagda versionen** (`skytt.py haven frön=1-4` på kandidaten och på `origin/main`, sedan jämförelsen)
ska ge felkod 0: vid 1 rättas det, eller kaptenen frågas. `BOATS` förblir 8 per hav. Processorgränsen är 150 % och ändras inte.

## Utläggning 15

`docs/uppdrag/utl15.md`: råden fram till skottet (AN1), sonarens pingtakt (AN2), marginalen under skiktet (AN3), felen bland nattens larm (LA1), kopian före
varje byte installerad på servern (ST4, kräver kaptenens ja), rapporten som väntar på helikoptern (HE1) och dokumentationen (DO1).

## Efter utläggning 15

**RB1, referensbilder bara från GitHub** (kaptenen: ja, 2026-12-26). `web/client/bilder/referens/darwin/` tas bort, och bildproven jämförs bara mot `linux/`, i Actions.
`npm run bilder` på en Mac säger det i stället för att falla eller göra nya bilder. Nya bilder hämtas ur körningens artefakt `bilder`, ses igenom och läggs in.
Rätta `web/README.md`, `docs/ARBETSSATT.md` och de tester som räknar bilderna. Raden om `npm run bilder` i CLAUDE.md ändras bara på kaptenens ja.

Föreslaget men inte beslutat: en provserver bredvid den riktiga (vänta).

## När kön är klar

Ladda upp `docs/bilder/social-preview.png` på GitHub (görs för hand), och städa arbetskopior och tillfälliga filer efter att ha frågat.
