# Kön: det som återstår

Läget 2026-12-26: utläggning 1–16 är ute (den senaste `039c9349`). Utläggning 17 byggs.
Uppdraget till den som bygger står i `docs/uppdrag/`; är det ute flyttas det till `docs/historik/uppdrag/`. Varje steg byggs, granskas på
nya frön, rättas och provas med hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här.

Main pushas bara på kaptenens ord, ett ja per utläggning. Villkor: hela sviten med bilderna grön på exakt den commit som ska ut,
`kalibrering/sparprov.py` mot den utlagda commiten felkod 0, säkerhetskopia av sparfilerna, och ingen sparad värld börjar om (annars
frågas kaptenen först). **Provköraren mot den utlagda versionen** (`skytt.py haven frön=1-4` på kandidaten och på `origin/main`, sedan jämförelsen)
ska ge felkod 0: vid 1 rättas det, eller kaptenen frågas. `BOATS` förblir 8 per hav. Processorgränsen är 150 % och ändras inte.

## Utläggning 17

Godkänd av kaptenen 2026-12-26, när proven är gröna: Radio Moskvas tio sändningar om krigets utbrott (inspelade), de första tio minuterna för en ny kapten (`docs/uppdrag/forsta-tio.md`)
(mäts och byggs) och patrullens loggbok (LB1–LB3, `docs/uppdrag/loggboken.md`; inslagen från utläggning 18 samma kväll).

## Utläggning 18

`docs/uppdrag/utl18.md`: råden som säger emot varandra (RK1), två rättelser i de gemensamma uppdragen (GU1, GU2) och sonarens brus (SB1).
Utläggningen kräver kaptenens ja.

## När kön är klar

Ladda upp `docs/bilder/social-preview.png` på GitHub (görs för hand), och städa arbetskopior och tillfälliga filer efter att ha frågat.
