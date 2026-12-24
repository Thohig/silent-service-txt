"""Medbåtarnas botkapten läser vyernas svenska ord (`botkapten.lage.las`): hans syn är svensk också när kaptenerna i havet har engelska."""
import dataclasses
import json

from sim.epok import WAR
from sim.botkapten.lage import las
from sim.remote import GameHost
from test_medbatar import _run, _sea


def _spelat(engelska: bool):
    """Tio minuter med en kapten (båt 0) och en medbåt (1): medbåtens läge varje minut, och kaptenens vyer."""
    from sim.en import Tolk
    sea, games, _, bots = _sea("norska", seed=3, boats=2, phase=WAR, staff=(1,))
    hosts = [GameHost(g) for g in games]
    games[0].registry.engelska = engelska
    tolk = Tolk(hosts[0]) if engelska else None
    syn, texter = [], []
    for _ in range(10):
        _run(games, bots, 60)
        handelser = hosts[0].drain()
        vyer = hosts[0].views()
        if tolk is not None:
            handelser, vyer = [tolk.event(e) for e in handelser], tolk.vyer(vyer)
        texter += [e.report.text for e in handelser if hasattr(e, "report")]
        syn.append(repr(dataclasses.astuple(las(games[1]))))
        syn.append(repr([(x.panel, x.label, x.text) for g in games for x in g.overview().lines]))
    return syn, texter, json.dumps(games[0].to_state(), default=str)


def test_the_staff_boats_captain_reads_swedish_when_the_captains_play_in_english():
    svensk, engelsk = _spelat(False), _spelat(True)
    assert svensk[0] == engelsk[0] and svensk[2] == engelsk[2]          # samma syn och samma hav
    assert "Ordern" in svensk[0][1] and "Samband" in svensk[0][1]       # de svenska ord han läser finns i den
    assert len(svensk[1]) == len(engelsk[1]) > 0 and svensk[1] != engelsk[1]


def test_a_staff_boat_in_a_place_an_english_captain_left_is_swedish_again():
    """Rummets plats: `net.Seat.speak` rör bara vägen till klienten, och den som tar över platsen får sitt eget språk."""
    from sim.net import Room
    from sim.scenario import ROOMS
    seat = Room(next(iter(ROOMS)), 1).seats[0]
    fore = repr(seat.host.game.overview())
    seat.speak("en")
    assert repr(seat.host.game.overview()) == fore
    seat.speak(None)
    assert seat.tolk is None and not seat.host.game.registry.engelska
