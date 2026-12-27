# Kön: det som återstår

Läget 2026-12-28: utläggning 1–19 är ute (den senaste `e497ff62`). Utläggning 20 slutprovas.
Uppdraget till den som bygger står i `docs/uppdrag/`; är det ute flyttas det till `docs/historik/uppdrag/`. Varje steg byggs, granskas på
nya frön, rättas och provas med hela testsviten i Actions. Det som blir gjort förs in i `docs/ANDRINGAR.md` och stryks här.

Main pushas bara på kaptenens ord, ett ja per utläggning. Villkor: hela sviten med bilderna grön på exakt den commit som ska ut,
`kalibrering/sparprov.py` mot den utlagda commiten felkod 0, säkerhetskopia av sparfilerna, och ingen sparad värld börjar om (annars
frågas kaptenen först). **Provköraren mot den utlagda versionen** (`skytt.py haven frön=1-4` på kandidaten och på `origin/main`, sedan jämförelsen)
ska ge felkod 0: vid 1 rättas det, eller kaptenen frågas. `BOATS` förblir 8 per hav. Processorgränsen är 150 % och ändras inte.

## Utläggning 20

Godkänd av kaptenen 2026-12-28, när proven är gröna och inget stort dyker upp. Mätdatabasen (MD1) och jämförelsen mot facit för botarnas spel (MD2), sonarens beteckningar
på den som pingar (PB1), och plottets goda lösningar med det osäkra beskedet på nära håll (GL1, GL2, kaptenens ja 2026-12-28).

Därefter är kön tom.
