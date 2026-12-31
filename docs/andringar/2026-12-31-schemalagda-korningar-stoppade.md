## 2026-12-31 – De schemalagda körningarna i Actions är stoppade, och vad de kommit fram till

- **I spelet:** inget ändras.
- **Stoppat tills vidare, på kaptenens ord:** `provkorare` (varje natt 01.20 UTC) och `kalibrering` (söndagar 03.17 UTC) är avstängda i GitHub, med allt de startas av. Nattschemat i `tester.yml`
  (03.00 UTC) är bortkommenterat; flödet självt är på, för utläggningen väntar på det (`pages.yml`). Testerna går som förut vid push till main, på pull requests och ur `tests/ci.py`. Hur man slår på: `docs/TODO.md`, Köra om.
- **Provköraren, sju nätter, röd alla sju** (den är röd så fort något nytt larmar). Larmen har minskat, från 0,38 till 0,03 per 20 speltimmar:

  | Natt | Commit | Spel | Speltimmar | Nya larm | Flest |
  |---|---|---|---|---|---|
  | 25 dec | `5cd728a0` | 492 | 3 138 | 60 | `råd_vänds` 24, `råd_mot_varandra` 13, `fara_utan_råd` 10 |
  | 26 dec | `b7704a48` | 766 | 3 558 | 36 | `råd_vänds` 13, `fara_utan_råd` 8 |
  | 27 dec | `30173ae6` | 772 | 3 577 | 16 | `råd_vänds` 6 |
  | 28 dec | `e2f73192` | 769 | 3 574 | 17 | `råd_vänds` 8, varav 4 smygmotorn mot väntläget |
  | 29 dec | `e2f73192` | 778 | 3 586 | 30 | `råd_vänds` 19, varav 13 smygmotorn mot väntläget |
  | 30 dec | `f837fe85` | 778 | 3 579 | 5 | fem olika, ett av varje |
  | 31 dec | `f837fe85` | 769 | 3 575 | 5 | `råd_vänds` 3 |

  Övergångarna får ett nytt frö varje natt, så talen svänger också utan att koden ändrats: 28 och 29 december är samma commit. Första natten hade färre spel än de andra.
- **Kvar de två sista nätterna:** linjen karibien krig sänder 2, löst ombord men inte hos staben, kom alla fyra nätterna 28–31 december och är redan känd. Det som inte stod i `docs/TODO.md` är infört där:
  sonars fart 4 som vänds efter två till tre minuter (båda nätterna), vraket fyra gånger på en timme (båda), radions upp efter dykningen undan radarn, och en jagare utan råd i en minut.
- **Uppdragen gör inte båten mer utsatt** (24 par per uppdrag, ja-boten i krig, natten 31 december; förlorade med uppdraget mot utan): fyrarna 1 mot 2, inspelningen 0 mot 2, Svansen 1 mot 0, duellen, jagad,
  linjen och råken 0 mot 0. Ingen skillnad är större än slumpen, någon av de sju nätterna. Frakten i kris gick inte att ge i något av de 24 paren, så den är inte mätt.
- **Det besättningen sade mot facit** (samma natt, 264 spel i haven): avståndet grovt fel i 62,6 % av de dåliga lösningarna, 28,7 % av de osäkra, 5,2 % av de goda och 1,6 % av de säkra. Kvaliteten betyder alltså något.
  I de 168 uppdragsspelen är goda och säkra sämre: 13,0 % och 9,6 % grovt fel. Skillnaden mellan säker och god kan vara slump i båda. Inget hot som gick att höra missades (986 och 672 möten).
- **Kalibreringen, två söndagar (20 och 27 december): som baslinjen.** Inget utfall hade flyttat sig oavsiktligt. Utfallen per scenario står i `kalibrering/baslinje.json`.
- **Testerna, tio nätter (22–31 december): åtta gröna.** 25 december föll `e2e/flytt.spec.ts:23` i WebKit, 30 december `npm run check` på en timer som `test/kamrat.test.ts` lämnat efter sig. Båda var gröna natten efter,
  den senare på samma commit, och står i `docs/TODO.md`.
- **GitHub startade körningarna sent:** omkring sex till sju och en halv timme efter schemat.
- **Var:** `.github/workflows/tester.yml`, `tests/test_urval.py`, `docs/TODO.md`, `docs/ARBETSSATT.md`. Loggarna är källan; GitHub tar bort dem efter en tid, och nätternas spel (`del-*`) efter fjorton dygn.
