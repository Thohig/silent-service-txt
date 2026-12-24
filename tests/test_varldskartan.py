"""Världskartan (V3): menyns källa (`/k114/omraden`) och den ombord (`sim/world_map.py`) hålls isär. Menyn säger båtarnas namn
och hav, aldrig vems de är; ombord bara det som stått i ordern eller kommit i ett telegram."""
import json
import time


from server.omrade import WORLD_AREAS, Areas
from server.overfarter import Crossings
from server.spelare import new_key, owner
from server.varldslaget import GONE_HIDDEN_S, WorldState
from sim import remote, state, wire, world_map
from sim.campaign import COMRADE_GONE_S, FriendlyBoat
from sim.ownship import boat_id
from sim.stations import RadioStation
from sim.overfart import AREA_NAMES
from sim.world_map import FleetBoat, FleetWord, WorldPicture, fleet_text
from test_varldsdatum import World2, _boat


class Sea2(World2):
    """Med överfarter: `sail` lägger en båt på väg, som lobbyn gör när havet lämnat den."""

    def __init__(self, root, *keys, **kw):
        super().__init__(root, *keys, **kw)
        self.ws.crossings = Crossings(root)

    def game(self, key, player):
        return _boat(self.seas[key], owner(player))

    def hear(self, key, player):
        """Sambandstillfället: det staben har till båten nu, genom radion."""
        g = self.game(key, player)
        radio = g.station(RadioStation)
        before = len(radio.delivered)
        radio._deliver(-1)
        return radio.delivered[before:]

    def sail(self, frm, to, player, name, moved=False, id="o1"):
        self.ws.crossings.add({"id": id, "owner": owner(player), "bag": {
            "from": frm, "to": to, "hours": 24, "name": name, "mode": None, **({"moved": 1.0} if moved else {})}})
        self.ws.boats.get(frm, {}).pop(owner(player), None)
        self.tell()


def _two(tmp_path):
    """En båt i Karibien och en i Norska havet, som gick in först."""
    w = Sea2(tmp_path, "norska", "karibien")
    _, far = w.enter("norska", 1)
    w.sync(), w.tell()
    _, me = w.enter("karibien", 1)
    w.sync(), w.tell()
    w.game("karibien", me).world.spawners[0].assignment(w.game("karibien", me).boat).entry = False     # första uppgiften har kommit
    return w, me, far


# ---------------------------------------------------------------------- ombord
def test_the_order_says_where_the_other_boats_are_and_the_map_shows_it(tmp_path):
    w, me, far = _two(tmp_path)
    g, name = w.game("karibien", me), w.game("norska", far).scenario.boat_name
    assert f"VÅRA ANDRA BÅTAR:\n{name} PATRULLERAR NORSKA HAVET." in g.secret_order
    m = g.world_map()
    assert (m.area, m.own, m.date, m.phase) == ("karibien", g.scenario.boat_name, "21 oktober 1962", "fred")
    assert [(b.name, b.area, b.to) for b in m.boats] == [(name, "norska", None)]
    assert m.boats[0].told.startswith("den 21, kl. ") and m.phase_told == m.boats[0].told
    assert not g.knowledge.telegrams and not g.knowledge.friendly_boats      # ordern är inget telegram, och båten är inte här
    # den som gick in först vet inget än: bara ordern, tills ett telegram kommer
    assert w.game("norska", far).world_map().boats == ()


def test_a_boat_without_reception_sees_nothing_new_and_one_telegram_says_it_all(tmp_path):
    w, me, far = _two(tmp_path)
    g, name = w.game("karibien", me), w.game("norska", far).scenario.boat_name
    _, third = w.enter("norska", 2)
    w.sync(), w.tell()
    other = w.game("norska", third).scenario.boat_name
    w.sail("norska", "clyde", far, name, moved=True)
    before = g.world_map()
    for _ in range(120):
        g.tick()
    assert g.world_map().boats == before.boats
    texts = [t for t in w.hear("karibien", me) if name in t or other in t]
    assert len(texts) == 1 and "OMPLACERA" not in texts[0]
    assert f"{name} ÄR PÅ VÄG FRÅN NORSKA HAVET TILL FIRTH OF CLYDE." in texts[0]
    assert f"{other} PATRULLERAR NORSKA HAVET." in texts[0]
    assert {b.name: (b.area, b.to) for b in g.world_map().boats} == {name: ("norska", "clyde"), other: ("norska", None)}
    assert not any(name in t for t in w.hear("karibien", me))       # inget nytt: inget telegram till


def test_a_boat_that_is_gone_is_said_so_only_when_it_stays_gone(tmp_path):
    w, me, far = _two(tmp_path)
    g, name = w.game("karibien", me), w.game("norska", far).scenario.boat_name
    w.ws.boats["norska"].clear()
    w.tell()
    assert not any(name in t for t in w.hear("karibien", me))       # mellan två hav kan den saknas ett ögonblick
    g.world.time += COMRADE_GONE_S
    assert any(f"STABEN HAR INGEN UPPGIFT LÄNGRE OM {name}." in t for t in w.hear("karibien", me))
    assert g.world_map().boats == ()


def test_the_crisis_reaches_the_map_with_the_telegram(tmp_path):
    w, me, _ = _two(tmp_path)
    g = w.game("karibien", me)
    w.ws._step("kris", 100, [])
    w.tell()
    assert g.world.epoch.phase == "kris" and g.world_map().phase == "fred"
    w.hear("karibien", me)
    assert g.world_map().phase == "kris"


def test_boats_in_the_same_sea_come_with_their_own_telegram(tmp_path):
    w, me, _ = _two(tmp_path)
    g = w.game("karibien", me)
    _, mate = w.enter("karibien", 2)
    w.sync(), w.tell()
    name = w.game("karibien", mate).scenario.boat_name
    assert name not in [b.name for b in g.world_map().boats]
    g.world.spawners[0]._staff(g.world)
    texts = w.hear("karibien", me)
    assert sum(name in t for t in texts) == 1
    assert (name, "karibien", None) in [(b.name, b.area, b.to) for b in g.world_map().boats]
    # … och den som gick in sist har den första i sin order
    assert g.scenario.boat_name in w.game("karibien", mate).secret_order


def test_the_map_is_sent_only_when_it_changed_and_never_outside_the_world(tmp_path):
    w, me, far = _two(tmp_path)
    a = w.seas["karibien"]
    g = w.game("karibien", me)
    seat = a.room.seats[a.room.games.index(g)]
    seat.connect()
    first = json.loads(seat.push())["push"]["views"]
    assert first["world_map"]["area"] == "karibien" and '"__c"' not in json.dumps(first["world_map"])
    sizes = []
    for _ in range(5):
        g.tick()
        sizes.append("world_map" in json.loads(seat.push())["push"]["views"])
    assert not any(sizes)
    assert world_map.WorldMapView.from_plain(wire.decode(first["world_map"])) == g.world_map()
    assert remote.PROTOCOL == 6

    from sim.net import Room
    alone = Room.scenario("ovning", 1)
    assert alone.games[0].world_map() is None
    alone.seats[0].connect()
    assert "world_map" not in json.loads(alone.seats[0].push())["push"]["views"]


def test_a_save_from_before_the_map_opens_and_the_next_telegram_fills_it(tmp_path):
    """En båt ur en sparfil från före V3: fälten fylls i, kartan är tom tills staben säger något."""
    w, me, far = _two(tmp_path)
    g = w.game("karibien", me)
    n = w.seas["karibien"].room.games.index(g)
    raw = json.loads(json.dumps(g.sea.to_state() if hasattr(g.sea, "to_state") else g.to_state()))
    text = json.dumps(raw)
    assert "sim.world_map:WorldPicture" in text
    for o in raw["objects"]:
        s = o.get("s")
        if not isinstance(s, dict):
            continue
        for field in ("comrades", "comrades_gone"):
            if "names_away" in s or "boats_told" in s:
                s.pop(field, None)
        if "friendly_boats" in s:
            s.pop("fleet", None)
    back = state.load(raw)
    games = back.games if hasattr(back, "games") else [back]
    old = games[n] if len(games) > n else games[0]
    assert old.world_map().boats == () and old.world_map().phase == "fred"      # läget står i ordern
    theatre = old.world.spawners[0]
    theatre.comrades = [list(b) for b in g.world.spawners[0].comrades]
    old.station(RadioStation)._deliver(-1)
    assert [b.area for b in old.world_map().boats] == ["norska"] and old.world_map().phase == "fred"


def _old_save(sea):
    """Havet sparat och läst som en fil från före V3 (utan `fleet` och `comrades`)."""
    raw = json.loads(json.dumps(sea.to_state()))
    for o in raw["objects"]:
        if isinstance(s := o.get("s"), dict):
            if "names_away" in s or "boats_told" in s:
                s.pop("comrades", None), s.pop("comrades_gone", None)
            if "friendly_boats" in s:
                s.pop("fleet", None)
    return state.load(raw)


def _mate(w, me):
    """En kamrat som går in i samma hav, och telegrammet om den. Namnet och spelarens nyckel."""
    _, mate = w.enter("karibien", 2)
    w.sync(), w.tell()
    g = w.game("karibien", me)
    g.world.spawners[0]._staff(g.world)
    w.hear("karibien", me)
    return w.game("karibien", mate).scenario.boat_name, mate


def test_an_old_save_remembers_what_the_staff_had_already_said(tmp_path):
    w, me, _ = _two(tmp_path)
    name, _ = _mate(w, me)
    g = w.game("karibien", me)
    n = w.seas["karibien"].room.games.index(g)
    told = {b.name: b.told for b in g.world_map().boats}[name]
    w.ws._step("kris", 100, []), w.tell()
    waiting = _old_save(g.sea).games[n].world_map()             # kristelegrammet har inte kommit än
    assert waiting.phase == "fred" and (name, "karibien", told) in [(b.name, b.area, b.told) for b in waiting.boats]
    w.hear("karibien", me)
    m = _old_save(g.sea).games[n].world_map()
    assert (m.phase, m.phase_told) == ("kris", g.world_map().phase_told)


def test_a_boat_that_came_here_and_went_back_is_on_the_map_again(tmp_path):
    w, me, far = _two(tmp_path)
    g, name = w.game("karibien", me), w.game("norska", far).scenario.boat_name
    staff = g.world.spawners[0]
    a = staff.assignment(g.boat)
    assert a.comrades == {name: ["norska", None]}
    g.knowledge.fleet.here(g.now, name, True)                   # den har varit här, och har gått tillbaka
    a.comrades[name] = ["karibien", None]
    a.queue.append(FriendlyBoat(boat_id(name), present=False))
    w.hear("karibien", me)
    assert (name, "norska", None) in [(b.name, b.area, b.to) for b in g.world_map().boats]


def test_a_mate_said_to_be_leaving_is_missed_when_it_is_sunk_on_the_way(tmp_path):
    """Lobbyn har sagt överfarten men staben inte räknat än: först "på väg", sedan "har lämnat", och sedan försvinner den."""
    w, me, _ = _two(tmp_path)
    name, _ = _mate(w, me)
    g = w.game("karibien", me)
    staff = g.world.spawners[0]
    mate = next(b for b in g.world.all_boats if b.id == boat_id(name))

    def rows():
        return [(b.area, b.to) for b in g.world_map().boats if b.name == name]
    mate.sunk = True                                            # borta ur havet (för staben: ute), och lobbyn har den på väg
    staff.comrades = [*staff.comrades, [name, "karibien", "norska"]]
    w.hear("karibien", me)
    assert rows() == [("karibien", "norska")]
    staff.comrades = [b for b in staff.comrades if b[0] != name]    # sänkt på vägen, före nästa telegram
    staff._staff(g.world)
    assert any("HAR LÄMNAT" in t for t in w.hear("karibien", me))
    staff._staff(g.world)
    g.world.time += COMRADE_GONE_S
    assert any(f"INGEN UPPGIFT LÄNGRE OM {name}" in t for t in w.hear("karibien", me))
    assert rows() == []


def test_a_mate_from_our_order_that_is_sunk_gives_one_telegram(tmp_path):
    w, me, _ = _two(tmp_path)
    _, mate = _mate(w, me)
    g, other = w.game("karibien", me), w.game("karibien", mate)
    staff = g.world.spawners[0]
    hers = staff.assignment(other.boat)                         # den som gick in sist har den första i sin order
    first = g.scenario.boat_name
    assert hers.comrades[first] == ["karibien", None]
    g.world.time += 60
    staff._staff(g.world), w.hear("karibien", mate)
    g.boat.sunk = True
    staff._staff(g.world)
    texts = [t for t in w.hear("karibien", mate) if first in t]
    assert len(texts) == 1 and "HAR LÄMNAT" in texts[0]
    g.world.time += COMRADE_GONE_S
    assert not any(first in t for t in w.hear("karibien", mate))


def test_a_mate_from_our_order_lost_before_its_telegram_is_missed_only_after_a_while(tmp_path):
    w, me, _ = _two(tmp_path)
    _, mate = w.enter("karibien", 2)
    w.sync(), w.tell()
    g, first = w.game("karibien", me), w.game("karibien", me).scenario.boat_name
    staff = g.world.spawners[0]
    g.boat.sunk = True                                          # innan staben hunnit skriva att den är här
    staff._staff(g.world)
    assert not any("INGEN UPPGIFT" in t for t in w.hear("karibien", mate))
    g.world.time += COMRADE_GONE_S
    staff._staff(g.world)
    assert any(f"INGEN UPPGIFT LÄNGRE OM {first}" in t for t in w.hear("karibien", mate))
    assert first not in [b.name for b in w.game("karibien", mate).world_map().boats]


def test_the_words_of_the_telegram():
    boats = (FleetBoat("B-59", "clyde"), FleetBoat("B-4", "clyde"), FleetBoat("B-36", "norska"), FleetBoat("B-130", "norska"))
    told = {"B-36": ["clyde", "norska"], "B-130": ["clyde", None]}
    assert fleet_text(boats, ("B-88", "B-7"), told) == (
        "B-130 HAR GÅTT TILL NORSKA HAVET. B-36 ÄR FRAMME I NORSKA HAVET. B-4 OCH B-59 PATRULLERAR FIRTH OF CLYDE. "
        "STABEN HAR INGEN UPPGIFT LÄNGRE OM B-7 OCH B-88.")


def test_the_picture_forgets_a_boat_that_left_our_sea_but_not_one_that_is_elsewhere():
    p = WorldPicture()
    p.here(10, "B-4", True), p.hear(20, FleetWord("kris", (FleetBoat("B-36", "clyde", "norska"),)))
    m = world_map.build(p, "karibien", "B-59", 31, 23 * 3600, 3600)
    assert m.date == "1 november 1962" and [(b.area, b.to) for b in m.boats] == [("clyde", "norska"), ("karibien", None)]
    p.here(30, "B-36", False), p.here(30, "B-4", False)
    assert list(p.boats) == ["B-36"]


# ---------------------------------------------------------------------- menyn
def _areas(tmp_path, ws):
    async def none(*_):
        return None
    return Areas(tmp_path, none, world=ws)


def test_the_menu_shows_names_and_seas_and_nothing_else(tmp_path):
    w, me, far = _two(tmp_path)
    name = w.game("norska", far).scenario.boat_name
    mine = w.game("karibien", me).scenario.boat_name
    w.sail("norska", "clyde", far, name, moved=True)
    for a in w.seas.values():
        a.save()
    areas = _areas(tmp_path, w.ws)
    out = areas.status()
    assert not areas.open                                       # inget hav öppnades
    rows = {r["nyckel"]: r for r in out["omraden"]}
    assert rows["karibien"]["batar"] == [{"namn": mine, "slag": "spelare"}] and rows["norska"]["batar"] == []
    assert out["pa_vag"] == [{"namn": name, "slag": "spelare", "fran": "norska", "till": "clyde"}]
    text = json.dumps(out)
    for secret in (me, far, owner(me), owner(far), "OWN", "moved", "omplacera", "o1", '"x"', '"y"'):
        assert secret not in text
    assert set(rows) <= set(AREA_NAMES)


def test_an_absent_captains_boat_is_dimmed_for_a_day_and_then_gone(tmp_path):
    w, me, far = _two(tmp_path)
    now = time.time()
    w.ws.boats["norska"][owner(far)][1] = now - 3600
    assert w.ws.map_boats()[0]["norska"][0]["borta"] is True
    w.ws.boats["norska"][owner(far)][1] = now - GONE_HIDDEN_S - 5
    assert w.ws.map_boats()[0]["norska"] == []
    w.sail("norska", "clyde", far, "B-4")
    post = w.ws.crossings.posts["o1"]
    assert "borta" not in w.ws.map_boats()[1][0]
    post["due"] = now - 3600
    assert w.ws.map_boats()[1][0]["borta"] is True
    post["due"] = now - GONE_HIDDEN_S - 5
    assert w.ws.map_boats()[1] == []


def test_a_boat_on_its_way_stands_there_only(tmp_path):
    """Havet har inte släppt båten än (kvittensen dröjer) men lobbyn har den på väg: bara på väg."""
    w, me, far = _two(tmp_path)
    name = w.game("norska", far).scenario.boat_name
    boats = dict(w.ws.boats["norska"])
    w.sail("norska", "clyde", far, name)
    w.ws.boats["norska"] = boats
    assert w.ws.map_boats()[0]["norska"] == [] and len(w.ws.map_boats()[1]) == 1
    assert [b for b in w.ws.comrades("karibien") if b[0] == name] == [[name, "norska", "clyde"]]


def test_boats_from_an_older_world_are_not_on_the_menus_map(tmp_path):
    w, me, far = _two(tmp_path)
    for a in w.seas.values():
        a.save()
    w.ws._new_world("krigsslut"), w.ws.save()
    assert all(not b for b in w.ws.map_boats()[0].values())
    again = WorldState(tmp_path, WORLD_AREAS)                    # och lobbyn som startar om läser bara världens egna
    assert again.number == w.ws.number and all(not b for b in again.map_boats()[0].values())


# ---------------------------------------------------------------------- passen (V4)
def _up(v, key):
    """Det havet säger lobbyn: tiden, händelserna och båtarna."""
    for _, _, text in v.area(key).world_up(now=True):
        v.world.heard(key, json.loads(text))


def test_a_boat_in_a_pass_goes_through_it_and_the_menu_has_it(tmp_path):
    from test_passen_pa_servern import Voyage, _sail
    v, me, other = Voyage(tmp_path), new_key(), new_key()
    v.enter("norska", other)
    _up(v, "norska")
    _, c = v.enter("nord3", me)
    _sail(v, "nord3", c, "norska")
    _, c = v.enter("bjorno", me, v.crossings.of(owner(me))[0])
    a = v.area("bjorno")
    g = a.room.games[a.conns[c].n]
    _up(v, "bjorno")
    mate = v.area("norska").room.games[v.area("norska")._boat_for(owner(other))].scenario.boat_name

    # ordern in i passet säger var de andra är, och kartan ombord visar det och passet vi är i
    assert f"VÅRA ANDRA BÅTAR:\n{mate} PATRULLERAR NORSKA HAVET." in g.secret_order
    m = g.world_map()
    assert (m.area, [(b.name, b.area) for b in m.boats]) == ("bjorno", [(mate, "norska")])

    # inget samlat telegram på långvåg: bara det viktiga
    theatre = g.scenario.theatre
    theatre.comrades = [[mate, "norska", "clyde"]]
    assert theatre.urgent(g.world, g.boat) == [] and theatre.pending(g.world, g.boat) == []

    # de andra får veta att vi går genom passet, inte att vi patrullerar det
    name = g.scenario.boat_name
    assert [name, "bjorno", None] in v.world.comrades("norska")
    # … och menyns karta har båten i passet, som inte är ett hav i listan
    out = _areas(tmp_path, v.world).status()
    assert out["i_pass"] == [{"nyckel": "bjorno", "batar": [{"namn": name, "slag": "spelare"}]}]
    assert "bjorno" not in {r["nyckel"] for r in out["omraden"]}


def test_the_words_about_a_boat_in_a_pass():
    boats = (FleetBoat("B-59", "bjorno"), FleetBoat("B-4", "bjorno", "norska"))
    assert fleet_text(boats, told={"B-59": ["nord3", "bjorno"]}) == (
        "B-4 ÄR PÅ VÄG FRÅN BJÖRNÖPASSAGEN TILL NORSKA HAVET. B-59 GÅR GENOM BJÖRNÖPASSAGEN.")
