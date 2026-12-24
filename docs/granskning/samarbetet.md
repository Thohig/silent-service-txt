# Granskning: gemensamma uppdrag, signaler, signallampan och övningstorpeder

Grenen `claude/cool-rubin-nsnlc3` (`56fb8e5`; klientens sista ändring `6572fc4`) mot `bygg/varlden` (`c4fdf12`).
**Pågår.** Skripten ligger i `skript/`; kör dem från roten av en kopia av byggarens gren:
`PYTHONHASHSEED=0 PYTHONPATH=<den här mappen>/skript uv run python <den här mappen>/skript/<fil>.py`.

## Stora fynd hittills

### 1. Lampan på natten: rådet röjer sanningen, och ja går inte att utföra
- **Spelaren:** i mörkret ser utkiken bara lanternor och plottet säger "ytfartyg", men vakthavande säger "S-2 är en
  sovjetisk atomubåt i ytläge, som vi. Föreslår att vi anropar henne med signallampan." `ja` ger "Kan inte signalera med
  lampan, kapten: utkiken har ingen ubåt i ytläge i S-2." Designprincip 3 bryts, och lampan går inte att använda i mörker.
- **Återskapas:** `skript/natten.py` (karibien, fred, frö 1, midnatt, 1,5 sjömil; ja efter 12 s).
- **Orsak:** `sim/stations/bridge.py:462` skickar `v.kind` (sanningen) till `_lamp_sighted`, som avgör på den
  (`sim/stations/lamp.py:174-187`). Ordern prövas däremot mot plottets klass (`lamp.py:103-104`).
- **Rättelse:** låt rådet utgå från det utkiken såg (typen den angav, eller plottets klass). Ska lampan gå att använda i
  mörker behöver ordern få gälla ett okänt fartyg med lanternor.

### 2. Ja till det gemensamma uppdraget blir en röst om att flytta en annan kapten
- **Spelaren:** radion föreslår "vakten tillsammans med B-130". Innan kaptenen svarat kommer stabens fråga om att
  omplacera B-75. `ja` på förslaget ger "Jag svarar staben ja om B-75": en röst för att flytta någon, och frågan
  om uppdraget står obesvarad. Klientens "Ja till staben" gör samma sak.
- **Återskapas:** `skript/omrostning.py` (frågan t=0, omröstningen t=33, `ja` t=63).
- **Orsak:** båda använder ordern `staben ja`; `sim/stations/radio/moves.py`, `_answer_staff`, tar alltid omröstningen först.
- **Rättelse:** skilj svaren åt: förslagets order namnger det den gäller, eller radion frågar vilken när båda väntar.
