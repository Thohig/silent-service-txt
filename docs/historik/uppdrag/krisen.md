# Uppdrag: krisen dag för dag, nyheterna om kamraterna, tiden och slutet (E3, KM1, KM4, SF1)

Ordning: E3, KM1, KM4, SF1. En commit per del.

## E3 Krisen dag för dag
Engelskan för det som fanns 2026-12-23 byggs i en molnsession (docs/historik/uppdrag/engelska.md på origin bygg/varlden); här byggs bara krisen, på svenska med rysk fras, och på engelska om grenen är inne i lokala main. BERÄTTELSEN I KRISEN (kaptenen 2026-12-21): (1) krisens tidslinje: världen följer de verkliga dagarna 22–28 oktober 1962 och varje dag får en händelse som når båten vid sambandstillfället som ett kort stabstelegram och en nyhet på Radio Moskva när båten är uppe (22/10 Kennedys tal och blockaden, 24/10 karantänen, 26/10 Chrusjtjovs första brev, 27/10 den svarta lördagen med U-2 nedskjutet, 28/10 överenskommelsen); händelserna påverkar epoken och beredskapen så att krisen märks i havet (fler jagare och skarpare order mot 27/10, lugnet efter 28/10). Ny text i radions BULLETINS kräver ny inspelning (web/spela_in_radio.py) om ljudet finns, annars bara text. (2) Vändpunkten är gemensam: när epoken avgörs (fred 28/10 eller krig) får alla kaptener i området samma telegram samtidigt (hemfärd och starpoms korta lättade rad, eller allvarligt krigstelegram och ändrade regler), och världen börjar om med en ny epok som nästa kapitel. Ryska fraser för alla nya rader.

**Ändrat sedan texten skrevs:** Skriv på svenska; engelskan läggs till senare. Besättningen talar svenska i klienten, och Radio Moskva är det enda ryska talet; nya sändningar spelas in på kaptenens Mac, så här bara texten och en lista över vad som ska spelas in. Jämför först med `sim/crisis_story.py` och `sim/epok.py`: bygg vidare, inte bredvid. Krisen får fortfarande tippas av spelarna.

## KM1 och KM4
Läs `docs/historik/uppdrag/kamraterna.md`: bara KM1 och KM4 här. KM2, KM3 och signallampan byggs senare.

## SF1 Slutet
Läs `docs/historik/uppdrag/slutet.md`, hela. Reglerna om en ny båt rör samma filer som PR 17 (`server/`): lägg dem i en egen modul. Referensbilderna förnyas lokalt.

## Så här arbetar du (molnsessionen)
- Utgå från `claude/elegant-goodall-dg6372` (allt till utläggning 6 utom rådens ordning). Egen gren, pull request mot `bygg/varlden`.
- Aldrig main (en sammanslagning dit lägger ut spelet hos spelarna), ingen merge av någon pull request, inget raderas på GitHub, ingen anslutning
  till den riktiga servern.
- **Rådens ordning** byggs samtidigt på kaptenens dator (`sim/advice.py`, `sim/stations/evasion.py`, `level=` och `follows=` i `suggest`): rör inte de
  befintliga råden, och ge nya råd en nivå i texten till pull requesten (1 rädda båten, 2 undkomma, 3 uppdraget, 4 veta mer, 5 rutin), så läggs de in vid hopslagningen.
- **Samtidigt byggs** i andra sessioner: PR 17 (spelarnas text, båtflytten, fullt hav: `server/`, menyn), verktygen (`kalibrering/`) och det andra av
  uppdragen `medbatarna.md` och `krisen.md`. Håll ändringarna i delade filer små och samlade i nya moduler där det går. Hämta inte in deras grenar.
- Actions har kö: bara snabba och riktade tester, och högst en mätning i taget, tills den lokala sessionen säger att utläggning 6 är ute. Hela sviten
  (`tests/ci.py alla=1`) sist.
- Ställ inga frågor till kaptenen i natt: välj det rimligaste och skriv valet i pull requesten. Inget byte av miljö, ingen bevakning av pull request.
- Sparfilerna från den utlagda versionen ska gå att läsa: `kalibrering/sparprov.py --fran 8f4df58`, felkod 0. `omrade.BOATS` förblir 8, `EPOCH` rörs inte.
- Pröva med nya frön, inte bara dem du ställt in med. Pusha efter varje delsteg. Slutmeddelandet: vad som är klart, siffror, vad som inte är provat.
