# Kön: det som återstår

Läget 2026-12-29: utläggning 1–20 är ute (den senaste `e2f73192`). Utläggning 21 slutprovas.
Uppdraget till den som bygger står i `docs/uppdrag/`; är det ute flyttas det till `docs/historik/uppdrag/`. Varje steg byggs, granskas på
nya frön, rättas och provas med hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här.

Main pushas bara på kaptenens ord, ett ja per utläggning. Villkor: hela sviten med bilderna grön på exakt den commit som ska ut,
`kalibrering/sparprov.py` mot den utlagda commiten felkod 0, säkerhetskopia av sparfilerna, och ingen sparad värld börjar om (annars
frågas kaptenen först). **Provköraren mot den utlagda versionen** (`skytt.py haven frön=1-4` på kandidaten och på `origin/main`, sedan jämförelsen)
ska ge felkod 0: vid 1 rättas det, eller kaptenen frågas. `BOATS` förblir 8 per hav. Processorgränsen är 150 % och ändras inte.

## Utläggning 21

Kaptenens ja 2026-12-29, när slutprovet är grönt. Nattens larm (grenen `larm-362`): radions råd om det stympade telegrammet under fara,
haverilarmet en gång per anfall och "Fler skador" högst tre gånger i minuten, kursrådet som hör till sin order, farten efter lyssningen
akterut, skiktrådet under fotograferingen, still under isen, anfallsordern när målet är tvärs, kursen mot fraktfartyget efter en tappad
kontakt, och sonar som inte söker upp en som haft oss. Inget sparat format, ingen epok och inget i klienten ändras. Frågorna som blev kvar
står i `docs/TODO.md` (*Beslut som väntar på kaptenen*).

Därefter är kön tom.
