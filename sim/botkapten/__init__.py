"""Botkaptenen (M10.1): kaptenen i en medbåt, en hel ubåt med egen besättning och utan spelare.

Han har det en spelare har: snittet mot spelet (`sim/protocol.py`, `GameView`) och de vanliga orderna i text. Han når
aldrig `World`, stationerna eller kunskapen direkt (`tests/test_botkapten.py` vaktar det). Stabens nya uppgift och dess
plats hör han som händelser på båtens buss (`TasksOrdered`, `PositionReported`), som inte går över nätet: han körs i
samma process som havet, inte genom `RemoteGame`. Besättningen räknar, rapporterar och föreslår; botkaptenen läser ordern, svarar med omdöme och
gör det lilla kaptenen själv beslutar.

    kapten = Botkapten.ny(frö, "B2")    # egen slump och stil ur fröet och båten
    kapten.ta_befal(game)               # lyssnar på rapporterna
    kapten.step(game)                   # efter varje tick; tänker var femte sekund
    kapten.lamna(game)                  # en spelare tar över, eller medbåten tas bort

Prenumerationen på rapporterna sparas med havet (`sim/state.py`) och kaptenen med den: `botkapten_i(game)` hittar honom
efter inläsningen, och han går vidare exakt lika. Medbåtarna i haven är M10.2.

- `lage.py`: läget så som han ser det (statusraden och översikten)
- `uppdrag.py`: stabens order; ett uppdrag per slag, ett nytt slag är en klass i `UPPDRAG`
- `omdome.py`: svaret på besättningens förslag och frågor
- `stil.py`: små lugna olikheter ur fröet
- `kapten.py`: `Botkapten`, som håller ihop det
"""
from .kapten import TANKE_S, Botkapten, botkapten_i
from .stil import Stil

__all__ = ["TANKE_S", "Botkapten", "Stil", "botkapten_i"]
