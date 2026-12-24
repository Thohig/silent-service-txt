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

### 3. Avledningen blir nästan aldrig av i Norska havet, fast båda säger ja
- **Spelaren:** staben frågar om avledningen, båda svarar ja inom en halv minut, och 10 s senare kommer "DET BLIR INGET
  GEMENSAMT UPPDRAG". Nästa fråga kommer tidigast tre timmar senare. I fred är avledningen det staben frågar om först i
  Norska havet (konvojen finns bara i krig), så det första de två kaptenerna möter där är nästan alltid ett avslag.
- **Återskapas:** `skript/avled2.py` (norska, fred, frö 31 och 35; 14 sjömil isär). `skript/blir_det.py 21-26 3` räknar:
  Norska havet 23 av 24 frågor utan uppdrag, Karibien 4 av 24. Vakten blev av varje gång den frågades.
- **Orsak:** `_coop_possible` (`sim/samarbete.py:138-153`) prövar bara att ett upplägg kunde läggas ut, inte att avledaren
  får en plats. Styrkan läggs 13–15 sjömil bort, ofta på andra sidan huvudbåten och 27–29 från avledaren, och
  `_decoy_place` når högst 10 + 16 = 26. I andra frön går upplägget inte att lägga ut alls (`_setup_task` ger None).
- **Rättelse:** pröva platsen innan staben frågar, lägg styrkan så att avledaren når, eller ta ett annat gemensamt
  uppdrag (vakten) när det valda inte går.
