# Uppdrag: beredskap och stridslarm (SL1), i en molnsession när utläggning 6 är ute (kaptenen: ja 2026-12-23)

I dag: `off.battle_stations` (stations/officer.py `_battle_watch`) går bara på `HuntSigns` efter 30 min lugn.
Nytt, två steg, ur kunskapen (plottet och hörseln), aldrig ur sanningen:

| Hot | Beredskap | Stridslarm |
|---|---|---|
| Jagare, örlogsfartyg på väg mot oss | ≤ 10 min till 1,5 nm | ≤ 5 min |
| Patrullbåt på väg mot oss | ≤ 10 min | ≤ 5 min eller inom 1,5 nm |
| Fientlig ubåt | lösning inom 4 nm | luckor eller torped |
| Flyg, helikopter | nära radar eller bojar | snabba pingar nära |
| Eget anfall | `anfall` beordrat | i skjutläge |

- Genast stridslarm: torped, sjunkbomber, eld, snabba pingar ≥ PING_NEAR_RL. Höjning från beredskap till stridslarm får komma när som helst;
  samma steg igen först efter 30 min lugn.
- Beredskap: lugn rapport utan larmljud, med skälet och minuterna ("Jagare på väg mot oss, 10 minuter. Klart till strid."). Den sänker inte tiden
  mer än en ny kontakt gör.
- Plottets kvalitet minst osäker, närmande > 4 kn. Undantag: civila, vänner, målet för vår egen uppgift (Polarisbåten som spelas in), mål vi
  själva följer, och i fred en jagare som bara följer oss.
- Passar rådens nivåer (`sim/advice.py`): larmet är en rapport, råden följer nivåerna. Starpom i befälet: beredskap ⇒ telefon, stridslarm ⇒ centralen.
- Avdelningarna rapporterar klart som förut efter larm. Webbens larmljud bara för stridslarm. Mobilvyn.

Mät med samma upplägg som `strid/mat.py` (skriv in det i `kalibrering/stridslarm.py`): ja-boten och passiv, kuba, konvoj-kort, krig-kort,
duell-kort, sundet, clyde-in, jagad-kort, svansen-kort, konvoj-mot (8 frön, 2 h) och tre hav (5 frön, 4 h), nya frön.
Utgångsläge: sjunkbomber median 294 s, < 5 min i 18 av 36; torped 20 s; 0,52 larm/h. Mål: beredskap median ≥ 10 min före
sjunkbomber, högst 0,7 stridslarm/h, inget larm för egna uppdragets mål, inga fler förluster. Hela sviten alla=1, README på båda språken.

Mätskriptet från förslaget ligger bredvid: `stridslarm_mat.py` och `stridslarm_las.py`. Gör `kalibrering/stridslarm.py` av dem och ta bort dem härifrån.
