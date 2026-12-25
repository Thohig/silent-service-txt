"""Radion vill upp och lyssna utanför sambandstiderna (UT10 punkt 2, `stations/radio/listen.py`): skälen, faran som går före, att det
inte tjatas, och att besättningen inte vet mer än den hört."""
import pytest

from sim.advice import Wait
from sim.duellen import EXERCISE
from sim.epok import CRISIS, CRISIS_W, PEACE, WAR
from sim.events import Boarded, ChargeHeard, IceSounded, ReportDelivered
from sim.icemap import IceSoundingObs
from sim.reports import Quality
from sim.stations.navigation import NavigationStation
from sim.stations.radio import RadioStation
from sim.stations.radio.listen import BACK_S, CALM_S, DRILL_S, HEARD_S, OPEN_S, SOON_S
from test_epoken import _sea, _step


def _boat(phase=CRISIS, key="norska", depth=150.0):
    """En båt på djupet, krisen läst, mitt emellan två sambandstider: (hav, spel, radion, råden)."""
    sea, games, th = _sea(key, boats=2, seed=8)
    g, r = games[0], games[0].station(RadioStation)
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.bus.publish(Boarded(0))
    sea.rest(1)                                 # den andra båten vilar
    if phase == CRISIS:
        _step(sea.world, th, CRISIS_W)
        sea.world.time = 0
    g.knowledge.fleet.phase = phase
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = 4.0
    return sea, g, r, out


def _run(g, seconds):
    for _ in range(seconds):
        g.tick()


def _asked(out):
    return [r for r in out if r.type == "radio.suggest.listen"]


def _pass_window(g, r, out):
    """Kör förbi den första sambandstiden på djupet, tills radion bett om att få lyssna eller några minuter gått."""
    g.world.time = r.windows[0] + r.window_len - 5
    for _ in range(400):
        g.tick()
        if _asked(out):
            break


def test_a_missed_window_in_the_crisis_is_a_reason_to_go_up_and_listen():
    sea, g, r, out = _boat()
    _pass_window(g, r, out)
    (s,) = _asked(out)
    assert s.data["order"] == "antenndjup" and g.clock_str(r.windows[0])[:5] in s.text and "krisen" in s.text
    g.command("ja")
    _run(g, 900)
    assert g.boat.state.depth < 31 and len(_asked(out)) == 1
    (done,) = [x for x in out if x.type == "radio.listened"]
    assert "inte sagt något nytt" in done.text and done.data["depth"] == 150


def test_not_in_peace_and_not_once_the_war_is_known():
    for phase in (PEACE, WAR):
        sea, g, r, out = _boat(phase)
        if phase == WAR:
            g.knowledge.nuclear_orders.append((0, None, True, "telegram"))
        _pass_window(g, r, out)
        assert not _asked(out) and r._listen_why is None


def test_sharp_fire_is_a_reason_also_in_peace_but_not_until_it_is_over():
    sea, g, r, out = _boat(PEACE)
    r._reached_t = 0
    g.world.time = 1000
    g.knowledge.torpedo_t = g.knowledge.hunt_t = g.now
    _run(g, CALM_S - 20)
    assert not _asked(out)
    _run(g, 2400)
    (s,) = _asked(out)
    assert "skjutit skarpt" in s.text and "krig" in s.text


@pytest.mark.parametrize("no", ["nej", None])
def test_it_is_said_once_for_each_reason(no):
    sea, g, r, out = _boat()
    _pass_window(g, r, out)
    if no:
        g.command(no)
    _run(g, 2400)
    assert len(_asked(out)) == 1


def test_the_antenna_up_for_a_while_answers_the_question():
    sea, g, r, out = _boat(depth=28.0)
    r._need_to_listen("missed", 0)
    g.world.time = 1000
    _run(g, HEARD_S + 20)
    assert r._listen_why is None and not _asked(out)


def test_the_war_that_came_while_we_were_deep_is_heard_after_the_advice():
    sea, g, r, out = _boat()
    _pass_window(g, r, out)
    th, w = sea.world.spawners[0], sea.world
    w.epoch._begin(w, th, WAR, [], "luftvarnet")
    assert not g.knowledge.at_war()[0] and "krig med" not in _asked(out)[0].text.lower()
    g.command("ja")
    _run(g, 600)
    assert g.knowledge.at_war()[0] and not [x for x in out if x.type == "radio.listened"]


def test_the_words_are_the_same_whether_the_war_has_come_or_not():
    texts = []
    for war in (False, True):
        sea, g, r, out = _boat()
        if war:
            sea.world.epoch._begin(sea.world, sea.world.spawners[0], WAR, [], "luftvarnet")
        _pass_window(g, r, out)
        texts.append([(x.t if hasattr(x, "t") else 0, x.text) for x in _asked(out)])
    assert texts[0] == texts[1] and texts[0]


def test_it_never_happens_in_a_pass_or_in_a_scenario():
    sea, g, r, out = _boat()
    r.theatre.adef = type("A", (), {"key": "giuk"})()
    r._need_to_listen("missed", 0)
    assert not r._listen_calm()
    r.__dict__.pop("_listen_why")
    g.world.epoch = None
    g.world.time = 1000
    r._listen_watch()
    assert r._listen_why is None


# --- granskningen av UT10 punkt 2 ---------------------------------------------------------------------------------------------

def _shot(g, r, t=1000):
    r._reached_t = 0
    g.world.time = t
    g.knowledge.torpedo_t = g.knowledge.hunt_t = g.now


def _until_asked(g, out, n=1, seconds=2400):
    for _ in range(seconds):
        g.tick()
        if len(_asked(out)) >= n:
            return
    raise AssertionError("rådet kom aldrig")


def test_one_shot_is_not_asked_about_again_after_every_missed_window():
    """Skott, nej, missad sambandstid: rådet om samma skott kom igen efter varje, fyra timmar i sträck, och den missade tiden nämndes aldrig."""
    sea, g, r, out = _boat()
    r._handled.update(range(len(r.windows)))
    _shot(g, r)
    _until_asked(g, out)
    g.command("nej")
    for w0 in r.windows[1:3]:
        g.world.time = w0 + r.window_len + 10
        r._missed_window(w0)
        _run(g, 2400)
        g.command("nej")
    assert [x.data["why"] for x in _asked(out)] == ["shot", "missed", "missed"]


def test_a_new_shot_is_a_new_reason():
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    _shot(g, r)
    _until_asked(g, out)
    g.command("nej")
    _run(g, 2000)
    g.knowledge.torpedo_t = g.knowledge.hunt_t = g.now
    _until_asked(g, out, 2)


def test_a_boat_from_an_older_save_does_not_ask_about_an_old_shot():
    """`_reached_t` finns inte i filen: antennen kan ha varit uppe flera gånger sedan skottet."""
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    g.world.time = 12_000
    g.knowledge.torpedo_t = g.knowledge.hunt_t = 1000
    _run(g, 600)
    assert not _asked(out)


def test_he_says_nothing_about_listening_when_the_advice_was_not_followed():
    """Kaptenen sade nej och gick senare upp för något annat: "vi har lyssnat" hörde inte dit."""
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    _shot(g, r)
    _until_asked(g, out)
    g.command("nej")
    _run(g, 60)
    g.command("antenndjup")
    _run(g, 900)
    assert g.boat.state.depth < 31 and r._reached_t > 1000 and not [x for x in out if x.type == "radio.listened"]


def test_he_waits_until_the_speech_is_over():
    """Krisen kom medan vi låg djupt: Kennedys tal hörs i högtalaren, och mitt i det föreslog radion djup 150."""
    from sim.kennedy import CLIP_S
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    _shot(g, r)
    _run(g, 200)
    sea.world.epoch._begin(sea.world, sea.world.spawners[0], CRISIS, [])
    _until_asked(g, out)
    g.command("ja")
    _run(g, 900)
    (speech,) = [x for x in out if x.type.startswith("radio.kennedy")]
    (done,) = [x for x in out if x.type == "radio.listened"]
    assert done.t_due - speech.t_due >= CLIP_S - 5 and "inte sagt något nytt" in done.text


def _ice(g, t, thickness):
    """En lodning vid t."""
    nav = g.station(NavigationStation)
    g.bus.publish(IceSounded(t, IceSoundingObs(t, nav.est_x, nav.est_y, thickness, 5.0 * thickness)))


def test_among_the_ice_only_in_open_water_or_still_under_it():
    """nord3: rådet kom under en råk vi gled förbi, och tio av tolv gånger tog navigatören ned oss inom två minuter."""
    sea, g, r, out = _boat(depth=60.0)
    g.world.time = now = 10_000
    st = g.boat.state
    assert r._open_above()                      # inget isekolod har sett is: som i de andra haven
    _ice(g, now - 600, 2.0)
    _ice(g, now, 0.0)
    assert not r._open_above()                  # en råk, och vi går vidare
    st.speed = st.ordered_speed = 0.0
    assert r._open_above()                      # stilla under den
    _ice(g, now, 0.2)
    assert not r._open_above()                  # nyis: antennen går inte igenom
    st.speed = st.ordered_speed = 6.0
    g.knowledge.ice.soundings.clear()
    for t in range(now - OPEN_S, now + 1, 60):
        _ice(g, t, 0.0)
    assert r._open_above()                      # öppet vatten en halvtimme
    g.knowledge.ice.soundings.pop(0)
    assert not r._open_above()


def test_advice_that_the_ice_broke_off_comes_again():
    """Vi följde rådet och navigatören tog ned oss för isen: vi har inte lyssnat, och skälet står kvar."""
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    _shot(g, r)
    _until_asked(g, out)
    g.command("ja")
    _run(g, 20)
    nav = g.station(NavigationStation)
    nav.suggest("ice_closing", "nav.suggest.ice_closing", {"depth": 60}, order="djup 60", cooldown=120, alarm=True, level=1)
    g.command("djup 150")
    _run(g, 30)
    assert r._listen_why is not None and r._listen_back is None
    _until_asked(g, out, 2)


# --- granskningen av utläggning 13 --------------------------------------------------------------------------------------------

@pytest.mark.slow
@pytest.mark.parametrize("miss", [False, True])
def test_a_comrades_practice_torpedo_is_not_sharp_fire(miss):
    """Övningsduellen i fred: kamratens övningstorped gav "De har skjutit skarpt på oss", efter en träff och mitt i övningen efter en miss."""
    from test_ovningstorpeder import _drill, _plot
    sea, games, th, heard = _drill()
    g, o = games
    r = o.station(RadioStation)
    for x in games:
        x.station(RadioStation)._handled.update(range(len(r.windows)))
    _plot(g, o.boat)
    if miss:
        o.boat.state.x += 0.4
    t0 = g.now
    g.command("eld S-9")
    for _ in range(2400):
        for x in games:
            x.tick()
    assert o.knowledge.torpedo_t > t0 and (EXERCISE in o.knowledge.order_tasks) == miss
    assert not _asked(heard[1])


def test_sharp_fire_during_and_after_the_exercise_still_counts():
    sea, g, r, out = _boat(PEACE)
    k = g.knowledge
    r._reached_t, g.world.time = 0, 1000
    k.order_tasks = frozenset({"rapport", EXERCISE})
    r._listen_watch()
    k.torpedo_t = 1000
    assert r._shot_at_t() < 0
    k.charges.append(ChargeHeard(1000, True, Quality.GOD, True, "sonar", 10.0))     # sjunkbomber finns inte i övningen
    assert r._shot_at_t() == 1000
    k.charges.clear()
    k.shelled_t = 1000
    assert r._shot_at_t() == 1000
    k.shelled_t = -10**9
    k.order_tasks = frozenset({"patrull"})
    k.torpedo_t = 1000 + DRILL_S                # kamraten har kanske inte hört att övningen är slut
    assert r._shot_at_t() < 0
    k.torpedo_t += 1
    assert r._shot_at_t() == k.torpedo_t


@pytest.mark.parametrize("quality", list(Quality))
def test_a_charge_is_sharp_only_when_sonar_is_sure_enough(quality):
    """Samma krav som zampoliten: en signalladdning med dålig bedömning blev annars ett skarpt anfall."""
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    r._reached_t, g.world.time = 0, 1000
    g.bus.publish(ChargeHeard(g.now, True, quality, True, "sonar", 10.0))
    _run(g, 700)
    assert len(_asked(out)) == (1 if quality >= Quality.GOD else 0)


def _yes(g, out, seconds):
    """En kapten som bara följer radion."""
    n = len(out)
    for _ in range(seconds):
        g.tick()
        for x in out[n:]:
            if x.kind == "suggest" and x.data.get("order") and x.type.startswith("radio."):
                g.command("ja")
        n = len(out)


@pytest.mark.slow
@pytest.mark.parametrize("key", ["norska", "karibien", "clyde"])
@pytest.mark.parametrize("starpom", [False, True])
def test_the_way_down_again_waits_its_turn_from_sixty_metres(key, starpom):
    """Från 60 meter tog vägen upp och lyssnandet mindre än de två minuter som råd åt motsatt håll väntar: båten blev kvar på antenndjup."""
    sea, g, r, out = _boat(PEACE, key=key, depth=60.0)
    r._handled.update(range(len(r.windows)))
    r._closed.update(range(len(r.windows)))
    _shot(g, r)
    if starpom:
        _run(g, 150)
        g.command("starpom har befälet")
        _run(g, 750)
    else:
        _yes(g, out, 900)
    (done,) = [x for x in out if x.type == "radio.listened"]
    assert done.data["order"] == "djup 60" and g.boat.state.ordered_depth == 60


def test_the_answer_comes_at_last_even_if_the_way_down_never_may():
    sea, g, r, out = _boat(PEACE)
    r._handled.update(range(len(r.windows)))
    g.boat.state.depth = g.boat.state.ordered_depth = 28.0
    g.world.time = 5000
    said = []
    r.say = lambda type_, data=None, **kw: said.append((type_, data))

    def waits(*a, **kw):
        r.waits = Wait("danger", "ship")
        return False
    r.suggest = waits
    r._reached_t, r._listen_up, r._listen_back = 5000, True, (4900, 60.0, r.speech)
    r._listen_after(False)
    assert not said and r._listen_back is not None
    g.world.time = 4900 + BACK_S + 10
    r._listen_after(False)
    assert [(t, d["depth"]) for t, d in said] == [("radio.listened", None)] and r._listen_back is None


@pytest.mark.slow
@pytest.mark.parametrize("key", ["norska", "karibien", "nord3"])
def test_he_stays_up_when_the_next_window_is_near(key):
    """Rådet kom en kvart före en sambandstid: "djup 150 igen", och 84 sekunder senare antenndjup för den."""
    sea, g, r, out = _boat(PEACE, key=key, depth=60.0 if key == "nord3" else 150.0)
    r._handled.add(0)
    r._closed.add(0)
    w0 = r.windows[1]
    if key == "nord3":
        sea.world.env.ice.thickness_at = lambda x, y: 0.0
        g.boat.state.speed = g.boat.state.ordered_speed = 0.0
    _shot(g, r, w0 - SOON_S - 5 - 310)
    _until_asked(g, out)
    g.command("ja")
    asked = g.now
    _yes(g, out, w0 - g.now)
    assert w0 - asked > SOON_S - 60 and g.boat.state.ordered_depth <= 28
    (done,) = [x for x in out if x.type in ("radio.listened", "radio.stay")]
    assert not done.data.get("order") and "ligger kvar" in done.text and "Vi har lyssnat" in done.text and g.clock_str(w0)[:5] in done.text
    assert "Rapporten är sänd" not in done.text
    _yes(g, out, 900)                           # tiden är avklarad: ned igen, och bara ett råd om det
    down = [x for x in out if x.kind == "suggest" and x.type.startswith("radio.") and x.data["order"].startswith("djup")]
    assert len(down) == 1 and g.boat.state.ordered_depth == (100 if key == "nord3" else 150)
