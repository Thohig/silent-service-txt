# Hopslagningen inför utläggning 6

Kaptenen har sagt ja till att en molnsession slår ihop delarna. Den egna grenen utgår från `bygg/varlden`, som redan har
9.4, världskartan och mobilvyn (granskade, hela sviten grön på `0144f00`).

## Delarna, i den ordning de blir klara
| Del | Gren | Får slås ihop när |
|---|---|---|
| Prioritetsordningen för råden | kommer på `bygg/varlden` | den finns där (commit som börjar "Prioritetsordningen") |
| 9.5 Barents | `claude/sharp-turing-mlytqi` (PR 13) | en commit efter `0abcb4a` rättat de nio punkterna och sviten är grön |
| 9.6 Norska havet | `claude/youthful-einstein-502e6d` | pull requesten är öppen mot `bygg/varlden` och sviten är grön |
| Passen (V4) | `claude/determined-johnson-m8z266` | pull requesten är öppen mot `bygg/varlden` och sviten är grön |

Engelskan (PR 12) ska INTE med: den slås ihop efter utläggningen.

Hämta grenarna med jämna mellanrum (vänta i bakgrunden, inte med korta frågor). Slå ihop en del så snart den är klar, och ta in
senare rättelser på samma gren. Kommer en del inte fram: slå ihop de andra och skriv vad som saknas. Prioritetsordningen kan komma
sist; gå inte i mål utan den, men arbeta vidare med resten.

## Att göra vid varje hopslagning
1. Lös krockarna så att båda sidors mening är kvar. `docs/ANDRINGAR.md`: båda styckena, nyast först.
2. Kontrollera hur delarna går ihop, inte bara att texten gör det:
   - Alla råd från 9.4, 9.5, 9.6 och passen får rätt nivå i prioritetsordningen (1 rädda båten, 2 undkomma, 3 uppdraget, 4 veta mer,
     5 rutin). Byggarna anger sina nivåer i pull requesterna. Avsiktliga kedjor får inte räknas som att besättningen ändrar sig.
   - En båt i ett pass på världskartan och i mobilvyn; kamrater på väg; menyn på dator och telefon.
   - Fiendens och kamraternas lägen avslöjas aldrig ombord.
   - Två uppdrag i `sim/uppdrag.py`, `sim/campaign.py`, `sim/dispatch.py` och `stations/radio/sending.py` samtidigt.
3. `uv run python tests/valj.py`, sedan `uv run python tests/ci.py namn=<kort namn> alla=1` på det hopslagna.

## På slutversionen
- Hela sviten med `alla=1 bilder=1`. `bilder` får falla bara på det som medvetet ändrats: skriv vilka, och förnya Linuxbilderna ur
  artefakten om det går. Mac-bilderna görs på kaptenens dator.
- `uv run python kalibrering/sparprov.py --fran 8f4df58`: felkod 0, och världarna får INTE behöva börja om (`EPOCH` höjs inte,
  `omrade.BOATS` är 8). Går det inte: stanna och skriv varför.
- `kontroll.py` (i Actions, `kalibrering.yml` eller `matning_ci.py`): inga förluster eller missade uppdrag utöver baslinjen som inte
  förklaras av en medveten ändring.
- Takten och förlusterna i alla fyra haven med ja-boten, 8 frön, 12 h, i krig, mot `bygg/varlden` före hopslagningen.
- Lasten med fyra hav och två pass mot serverns gräns (två kärnor, tjänsten högst 180 %).

## Får inte göras
Röra `main`, slå ihop någon pull request, pusha till andras grenar eller lägga ut något. Fråga inte kaptenen om miljöbyte,
nätåtkomst eller bevakning. Kräver något ett nytt beslut: gör allt som går utan det, och skriv frågan i slutmeddelandet.

## Klart
Pull request mot `bygg/varlden` med hela sviten grön, siffrorna ovan och en lista: vad som är inne (commit), vilka krockar som lösts
och hur, vad som inte är provat, och vad som återstår på kaptenens dator.
