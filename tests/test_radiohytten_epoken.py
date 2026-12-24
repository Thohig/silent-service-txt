"""Radiohytten i världens hav: högtalaren tar Moskva ur krisens dag (`krisdagar.moscow`), också när kaptenen sitter där."""
import pytest

from engelsk_patrull import oppna
from sim.stations.starpom import FirstOfficer


@pytest.mark.parametrize("fas", ["fred", "kris", "krig"])
def test_the_captain_can_sit_in_the_radio_room_in_the_epoch(fas):
    spelen = oppna("karibien", fas, 1)
    g = spelen[0]
    g.station(FirstOfficer).captain_at = "radiohytt"
    g.boat.state.depth = 15.0
    for _ in range(3):
        for s in spelen:
            s.tick()
    assert any(getattr(x, "text", "").startswith("Ur högtalaren") for x in g.rooms().lines)
