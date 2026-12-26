## 2026-12-26 – Råden fram till skottet, och fara utan råd

**I spel.** Har du order att anfalla, eller har du i krig själv valt målet, och är skottet nära, säger vakthavande "skjut först, vik undan sedan" i stället för att ta båten till 220 meter när
eskorten börjar pinga. Han säger vad som fattas för skottet: djupet, farten, kursen eller en ping för avståndet. Båten går ändå före: laddningar, en torped, öppnade luckor eller en jagare inom
0,8 sjömil ger undanmanövern direkt, och säger du nej medan han håller ut viker han undan resten av jakten. Bara ett stort fartyg räknas som mål. När torpederna är ute kommer rådet undan.

Bombas båten på botten på grunt vatten föreslår maskin nu att lätta också där, och navigatören föreslår varken botten eller vraket så länge laddningar fallit de senaste fem minuterna.

**Siffrorna** (`kalibrering/README.md`, Anfallet före undanmanövern och Fara utan råd). 180 anfall med samma frön: 27 ⇒ 55 skott, 7 ⇒ 18 sänkta, 0 ⇒ 2 förlorade båtar (för få för en slutsats),
och båten jagad 25 ⇒ 36 minuter. Den som skjuter blir jagad. Av åtta larm om fara utan råd var fyra falska, och oraklet är rättat; de andra fyra är borta. En gir ur bombmönstret är
prövad på 240 förlopp och gav ingen vinst.

**Inte infört.** Att rapporten väntar medan en helikopter letar nära (HE1): i 600 spel kom lika många rapporter fram, i median tio minuter senare, och båten jagades lika länge
(`kalibrering/README.md`, Sändningarna och jagarna).

**Var det bor.** `sim/stations/attack_hold.py`, `evasion.py`, `officer.py`, `engineering.py` (`_shallow_lift`), `navigation/bottom.py` (`CHARGED_LATELY_S`), `kalibrering/orakel.py`,
`kalibrering/anfallsrad.py` (parat mot en commit, `matning_ci.py anfall`).
