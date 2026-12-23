# Uppdrag: tre verktyg (VK1–VK3), i molnet direkt efter utläggning 6, FÖRE stridslarmet, hytten och medbåtarna (kaptenen: ja 2026-12-23)

- **VK1 Provköraren för haven.** Bygg ut `kalibrering/orakel.py`/`skytt.py` (inte ett nytt system): världens fyra hav och passen med epoken
  (fred, kris, krig), botarna ja, nej, passiv, slump (egna order) och frånkopplad kapten. Nya larm mot sanningen, ur det granskarna
  hittat för hand 22–23 december (läs .md i docs/ANDRINGAR.md för 9.2–9.6, V1–V4, rådens ordning):
  båten stilla > 10 min under färd fast kaptenen sagt ja; råd som vänds inom 10 min utan skäl; samma råd > 3 gånger i timmen; två råd
  om samma axel åt var sitt håll inom 1 min; råd som inte går att följa (djup under botten, mast för djupt); ombord och staben oeniga om
  ett uppdrag > 5 min; uppdrag som inte går att klara i tid; fiende inom 6 nm < 5 min efter inträdet; ny order under pågående; fara (torped,
  sjunkbomb, jagare < 3 nm närmande) utan råd inom 60 s; ett förslag som läcker sanningens id; undantag.
  Uppdraget mot utan uppdraget från samma läge: förlustskillnad (så hittades duellen i krig, 12/24 mot 0/24).
  Bevisa verktyget: kör det på commits före rättelserna (t.ex. 9.5 `02d7c5b` stilla under isen, 9.6 `c7e1b53` skuggaren vid inträdet) och visa att
  det larmar där och inte efter. Falska larm: högst 1 per 20 speltimmar på den utlagda versionen. Snabbt läge ≤ 5 min i Actions, fullt läge på natten.
- **VK2 Rapporterna till grenen.** Molnsessioner når inte artefakter. `matning_ci.py`, `tests/ci.py` och `kontroll.py` i Actions skriver rapporten i
  jobbloggen (läsbar med `gh run view --log`) och som en commit på mätgrenen, som startaren hämtar med git. Också fallna tester kort. Inget på main.
- **VK3 Ändringsloggen i småfiler.** `docs/andringar/ÅÅÅÅ-MM-DD-namn.md`, ett skript bygger `docs/ANDRINGAR.md` (nyast först) och ett test vaktar
  att den är i takt; gamla poster rörs inte. CLAUDE.md:s arbetssätt ändras. Krock mellan två grenar ska inte längre uppstå: visa det.
Hela sviten, dokumentation i kalibrering/README.md och CLAUDE.md. PR mot grenen den lokala sessionen anger, aldrig main.
