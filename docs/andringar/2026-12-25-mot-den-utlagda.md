## 2026-12-25 – Provköraren jämför kandidaten med den utlagda versionen (ST6)

- **Vad:** inför en utläggning spelas samma spel på kandidaten och på `origin/main`, och bara det som blivit sämre är rött: ett slags larm som aldrig kommer av
  slumpen, ett nytt slag i fem lägen (en fara utan råd i tre), tydligt fler än förut, fler förlorade båtar (också den ena av
  två i samma rum), spel som slutar i förtid eller oftare med ett annat utfall, och övergångar som inte
  längre prövas. De kända larmen skrivs ut men ger aldrig rött. Förut var provet rött för minsta nya larm, och utläggningen gick vidare ändå.
- **Gränserna** kommer ur samma version mot sig själv med olika frön. Med två frön eller fler per sida blir en version röd mot sig själv i högst 5 % av fallen, och
  i 0–1 % med fyra botar och tre skeden. Tabellen står i `kalibrering/README.md`.
- **Provat:** utläggning 13:s bas mot utläggning 11, och den här grenen mot utläggning 12: grönt (184 spel mot 184, frön 1–4). Ett planterat råd som kommer för
  tidigt ger rött, sex slag över gränsen. En planterad klocka som
  stannar efter vilan och en stab som inte kan ge uppdraget gör provet av övergångarna rött.
- **Kraschar ett uppdrag** innan övergångarna är det ett rött undantag, och har kandidaten rättat kraschen är det grönt. `läge=fullt mot=…` kräver `frön=`.
- **Ser inte:** ett fel som kommer en gång på hundra timmar. Det som inte är rött skrivs ut och ska läsas.
- **Var:** `kalibrering/jamforelse.py`, `skytt.py haven ihop ny.json ute=ute.json`, `docs/ARBETSSATT.md`. Görs för hand och är inte kopplat till `pages.yml`.
