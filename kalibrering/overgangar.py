"""Övergångarna mitt i varje uppdrag (ST7, 2026-12-25): kaptenen går till hytten, loggar ut, låter båten vila, eller havet sparas
och läses in, i ett bestämt skede av uppdraget.

En del av provköraren, inget eget verktyg: spelen, rapporten och de kända fynden är `skytt.py haven`, rummet med två båtar och
reglerna per båt är `varldsorakel.py`. Här ligger det som saknades: skedet är valt, inte draget ur fröet.

    PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven övergång=alla [uppdrag=…] [steg=order,råd,framme,svar] [hav=…] [skede=…]
        [frön=1] [läge=snabbt|fullt] [mot=<commit>] [ut=fil.json]

Ett spel är ett uppdrag i ett hav (`UPPDRAG`: staben ger det till båt 1, och kamraten på båt 2 håller havet i gång). Stammen spelas
utan övergång. När uppdraget når ett skede sparas havet i minnet, och varje övergång spelas därifrån på en egen kopia:

  order    en minut efter att ordern kom
  råd      besättningen har just gett ett råd om uppdraget (kommer inget på `ANY_ADVICE_S`: vilket råd som helst), och kaptenen har inte svarat
  framme   vid platsen eller målet i ordern (`FRAMME_NM`)
  svar     en rapport är just sänd (också en vanlig lägesrapport), eller uppdraget just avgjort, och inget telegram har kommit

  hytten   `gå hytten` i `CABIN_S`, och tillbaka till centralen
  ut       utloggad: starpom tar befälet, kaptenen är tillbaka efter `OUT_S`, före vilan
  vila     utloggad: båten vilar i `REST_S`, och väcks
  spara    havet sparat och läst: stammen och kopian ska säga samma sak, sekund för sekund, i `SAME_S`

Efter övergången spelas `AFTER_S` till. `läge=snabbt` gör en övergång per skede (de går runt över uppdrag, skeden och frön), `fullt` alla fyra.
Ett skede som uppdraget aldrig nådde, och ett uppdrag som staben inte kunde ge, är inget larm men räknas upp i rapporten.

Reglerna utöver havens (`orakel.HavsOrakel`) och rummets (`varldsorakel.WorldOrakel`):

- gammal_rad: en rapport som skulle ha sagts mer än `OLD_S` tidigare (den låg i kön när båten gick till vila). Inte telegrammen, det som
  bara sägs en gång och det som gäller båten själv (`ONCE`, "djup 40 meter", "tub 7 laddad"): det är sant också efteråt.
- havet_står: havets klocka går inte fast båten är med. Då är övergången inte prövad.
- gammalt_samband: ett ord om en sambandstid (`WINDOW_WORDS`) när ingen är öppen eller nära, strax efter att kaptenen är tillbaka.
- råd_om_slut: ett råd om ett uppdrag som ordern ombord inte har längre.
- uppdraget_oense: staben har brutit uppdraget under vilan och besättningen har det kvar, eller staben har det kvar och ordern ombord
  har det inte, fast ingen sagt att det är klart.
- fel_befäl: starpom har inte befälet när kaptenen är borta, eller kaptenen inte när han är tillbaka.
- samma_telegram: ett radiogram som tas emot en gång till.
- annan_fortsättning: det sparade och inlästa havet går en annan väg än det som aldrig sparades.

Kvar att pröva: servern som startas om (`server/omrade.py`, `_resume`), då alla är frånkopplade och starpom har befälet. Här sitter båda
kaptenerna kvar när havet läses in.
"""
from __future__ import annotations

import copy
import json
import traceback

from sim.events import Relocated, ReportDelivered
from sim.geo import distance
from sim.net import GRACE_S, REST_AFTER_S, Room
from sim.sea import Sea
from sim.stations.radio import RadioStation
from sim.stations.starpom import FirstOfficer
import varldsorakel as rum

STEG = ("order", "råd", "framme", "svar")
SÄTT = ("hytten", "ut", "vila", "spara")
# uppdragen: (havet, skedet det prövas i när inget annat sägs, boten). `tests/test_overgangar.py` kräver att varje slag staben kan ge står här
UPPDRAG = {
    "anfall": ("norska", "krig", "verktyg"), "spaning": ("karibien", "kris", "ja"), "foto": ("karibien", "fred", "ja"),
    "följ": ("karibien", "kris", "ja"), "bevakning": ("clyde", "fred", "ja"), "frakt": ("karibien", "kris", "ja"),
    "linjen": ("karibien", "krig", "ja"), "jagad": ("karibien", "krig", "ja"), "inspelning": ("clyde", "krig", "ja"),
    "fyrar": ("clyde", "fred", "ja"), "råken": ("nord3", "krig", "ja"), "första": ("karibien", "fred", "ja"),
    "svansen": ("norska", "krig", "ja"), "duell": ("norska", "krig", "ja"), "övningsduell": ("norska", "fred", "ja"),
    "spanaren": ("norska", "krig", "ja"), "avledning": ("karibien", "kris", "ja"),
}
# rörelserna i havet som har ett namn men aldrig blir ett uppdrag (`campaign.NAME`)
INGA_UPPDRAG = ("ssbn", "jagare", "jaktubåt")
OPRÖVADE: dict[str, str] = {}   # uppdrag som får gå utan en enda prövad övergång → skälet
FRAMME_NM = {"bevakning": 1.5, "fyrar": 1.5, "råken": 2.0, "avledning": 2.5, "inspelning": 1.5, "duell": 4.0, "övningsduell": 3.0,
             "jagad": 4.0, "svansen": 1.5, "spanaren": 7.0}
NEAR_NM = 6.0                   # … och för de andra
# uppdragets egna råd (typens början); platsen i ordern känns igen på sitt namn
EGNA_RÅD = {"frakt": ("off.suggest.freight",), "duell": ("off.suggest.duel",), "svansen": ("off.suggest.tail",),
            "inspelning": ("nav.suggest.record", "sonar.suggest.record"), "fyrar": ("nav.suggest.lights", "radio.suggest.lights"),
            "avledning": ("radio.suggest.decoy",), "anfall": ("off.suggest.convoy", "nav.suggest.attack"), "första": ("first.",)}
ALLA_FARTYG = ("off.suggest.convoy_up", "off.suggest.convoy_look")     # gäller alla stora fartyg som hörs, också utan uppdraget
SAMMA_SEKUND = "samma sekund som det blev klart"           # `skytt.KNOWN`
ORD = {"spaning": "rapport", "spanaren": "rapport"}        # uppdraget i ordern ombord (`Knowledge.order_tasks`), annars slaget självt

DAY_W = {"frakt": 12 * 3600}    # uppdragen som ges i dagsljus: så mycket senare på dygnet börjar havet
GIVE_S = 3 * 3600               # så länge försöker staben ge uppdraget
TRUNK_S = 4 * 3600              # … och så länge efter ordern väntas skedena in
ANY_ADVICE_S = 45 * 60          # så länge väntas ett råd om just uppdraget
ADVICE_S = 90                   # rådet som blir skedet: så långt efter ordern, tidigast
CABIN_S, OUT_S = 40 * 60, 8 * 60
REST_S = 2 * 3600
AFTER_S = 40 * 60
SAME_S = 40 * 60
OLD_S = 60
# det som är sant också efter vilan: posten, det som sägs en gång, och båtens eget (hon stod still i tiden)
ONCE = ("torp.loaded", "repaired", "radio.message", "plot.maybe_ours", "sonar.record.", "sonar.nuclear", "sonar.breakup", "off.flag", "bridge.lamp.")
BACK_S = 10 * 60                # så länge efter återkomsten prövas orden om sambandet
AGREE_S = 5 * 60                # … och när staben och besättningen ska vara ense
PAIR_NM = 12.0                  # kamraten läggs så långt bort i uppdragen för två


def _window_rules() -> tuple[tuple[str, ...], int]:
    """Orden om en sambandstid och förvarningen, också på en commit som inte har namnen."""
    try:
        from sim.stations.radio.common import PREWARN_S
    except ImportError:
        PREWARN_S = 600
    return ("radio.prewarn", "radio.window_open", "radio.opening_now", "radio.wait", "radio.clear", "radio.closing", "radio.missed",
            "radio.nothing"), PREWARN_S


WINDOW_WORDS, PREWARN_S = _window_rules()


# ---------------------------------------------------------------------- rummet
class Play:
    """Rummet med de två båtarna, deras botar och klockan."""

    def __init__(self, room: Room, bots: list, now: float = 0.0):
        self.room, self.bots, self.now = room, bots, now
        self.oracle: rum.WorldOrakel | None = None
        self.stopped = ""                           # varför `step` gav falskt: "över", "kamraten" eller "står" (`_halted`)
        for n in (0, 1):
            self.game(n).bus.subscribe(ReportDelivered, rum._Feed(bots[n], room.seats[n], self.game(n)))

    @classmethod
    def build(cls, area: str, phase: str, seed: int, kind: str) -> Play:
        import varld
        bot, later, before = UPPDRAG[kind][2], DAY_W.get(kind, 0), dict(varld.PHASE_W)
        varld.PHASE_W[phase] += later
        try:
            room = rum.build_room(seed, 2, area, phase)
        finally:
            varld.PHASE_W.update(before)
        play = cls(room, [rum.make_bot(b, 0)[0] for b in (bot, "ja")])
        for n, seat in enumerate(room.seats):
            room.take(token=seat.token)
            play.bots[n].begin(room.games[n])
        return play

    @property
    def world(self):
        return self.room.games[0].world

    def game(self, n: int = 0):
        return self.room.games[n]

    @property
    def staff(self):
        return self.game().scenario.theatre

    @property
    def order(self):
        """Stabens order till båt 1 (`campaign.Assignment`)."""
        return self.staff.assignment(self.game().boat)

    def step(self) -> bool:
        """En sekund i havet. Falskt: det går inte längre, och `stopped` säger varför."""
        w, room = self.world, self.room
        t = w.time
        limit = self.now + GRACE_S + 20             # havet väntar på den som nyss försvann
        while self.now < limit:
            room.tend(self.now)
            dt = 1.0 / max(1, room.scale())
            self.now += dt
            room.advance(dt)
            if w.time != t:
                break
            if room.manned and self._stuck():
                return self._halted()
        else:
            return self._halted()
        for n, seat in enumerate(room.seats):
            g = self.game(n)
            if seat.connected and not g.over:
                self._answer_phone(g)
                self.bots[n].step(g)
        if self.oracle is not None:
            self.oracle.after_step()
        return not self.game().over or self._halted()

    def _halted(self) -> bool:
        """Båten är slut, kamraten är slut medan kaptenen är borta (då har havet ingen kvar), eller klockan står fast någon spelar."""
        self.stopped = "över" if self.game().over else "kamraten" if self.game(1).over and not self.room.seats[0].connected else "står"
        return False

    def _stuck(self) -> bool:
        sea = self.game().sea
        return all(g.over or n in sea.resting for n, g in enumerate(self.room.games))

    @staticmethod
    def _answer_phone(g) -> None:
        """I hytten: starpom ringer, kaptenen svarar."""
        xo = g.station(FirstOfficer)
        if xo.ring_t is not None and g.now - xo.ring_t >= 10:
            g.command("svara")

    def go(self, seconds: int) -> bool:
        end = self.world.time + seconds
        while self.world.time < end:
            if not self.step():
                return False
        return True

    def saved(self) -> dict:
        """Havet som servern sparar det, och det som är rummets och botarnas."""
        return {"sea": "".join(self.game().sea.state_text()), "bots": copy.deepcopy(self.bots), "now": self.now, "key": self.room.key,
                "seed": self.room.seed}

    @classmethod
    def load(cls, s: dict) -> Play:
        """En egen kopia av det sparade, med båda kaptenerna kvar vid skärmen."""
        room = Room(s["key"], s["seed"], games=Sea.from_state(json.loads(s["sea"])).games)
        for seat in room.seats:
            seat.claimed = seat.connected = True
        return cls(room, copy.deepcopy(s["bots"]), s["now"])


# ---------------------------------------------------------------------- uppdraget ges
def _coop(play: Play, kind: str):
    """De gemensamma: båda har sagt ja, och båt 1 har rollen `kind`."""
    from sim.samarbete import CONVOY, DIVERT, Pair
    th, w = play.staff, play.world
    me, mate = play.game(0).boat, play.game(1).boat
    p = Pair(len(th.pairs) + 1, CONVOY if kind == "spanaren" else DIVERT, [mate.id, me.id], w.time)
    p.said = {me.id: True, mate.id: True}
    p.heard = {me.id: w.time, mate.id: w.time}
    for g in (play.game(0), play.game(1)):
        a = th.assignment(g.boat)
        if a.task is not None:
            th._resolve_for(w, a, "utbytt")
        a.queue = []
    th.pairs.append(p)
    if not th._coop_begin(w, p, mate, me) or play.order.task is None or play.order.task.kind != kind:
        p.state = "slut"            # det blev något annat, eller andra roller: ett nytt försök senare
        for g in (play.game(0), play.game(1)):
            a = th.assignment(g.boat)
            if a.task is not None:
                th._withdraw(a)
            a.queue = []
        return None
    a = th.assignment(mate)
    for m in th.deliver(w, mate) if a.queue else ():
        play.game(1).station(RadioStation).relayed(m)
    return play.order.task


def _make(play: Play, kind: str):
    """Uppdraget av slaget `kind` åt båt 1, eller None: det går inte här och nu."""
    from skytt import TASKS
    th, w, g = play.staff, play.world, play.game()
    boat, a = g.boat, play.order
    if kind in TASKS:
        make = getattr(th, TASKS[kind][1])
        if kind in ("svansen", "duell", "jagad"):
            return make(w, boat)
        return make(w, boat, a, now=True) if kind == "inspelning" else make(w, boat, a)
    if kind in ("anfall", "spaning", "foto"):
        return th._choose(w, boat, a, (kind,)) or th._setup_task(w, boat, (kind,), asked=True)
    return {"följ": th._follow_task, "bevakning": th._post_task, "övningsduell": th._exercise_task}[kind](w, boat, a)


def give(play: Play, kind: str) -> bool:
    """Staben ger uppdraget nu, och telegrammet kommer genast."""
    th, w, g, a = play.staff, play.world, play.game(), play.order
    if kind in ("spanaren", "avledning"):
        if _coop(play, kind) is None:
            return False
    elif kind == "första":                          # kaptenens egen order, genom starpom
        g.command("första uppdraget")
        play.go(5)
    else:
        t = _make(play, kind)
        if t is None:
            return False
        th._give(a, t)
    for m in th.deliver(w, g.boat):
        g.station(RadioStation).relayed(m)
    if kind == "övningsduell":
        for m in th.deliver(w, play.game(1).boat):
            play.game(1).station(RadioStation).relayed(m)
    return a.told_t is not None and a.task is not None and a.task.kind == kind


def _hold(play: Play) -> None:
    """Inga andra uppdrag så länge staben försöker, inte heller åt kamraten: han kunde få just det här."""
    for g in play.room.games[:2]:
        a = play.staff.assignment(g.boat)
        a.entry, a.next_at = False, 10**9


def _bring_mate(play: Play) -> None:
    """Uppdragen för två: kamraten nära nog (`PAIR_NM`), i djupt vatten. Besticket följer med, som när starpom flyttar en båt."""
    import math
    g, w = play.game(1), play.world
    me, o = play.game(0).boat.state, g.boat.state
    for k in range(36):
        x, y = me.x + PAIR_NM * math.sin(math.radians(10 * k)), me.y + PAIR_NM * math.cos(math.radians(10 * k))
        if play.staff._inside(x, y, -3.0) and play.staff._deep(w, x, y, 150.0) and g.sea._alone(g.boat, x, y):
            dx, dy = x - o.x, y - o.y
            o.x, o.y = x, y
            g.bus.publish(Relocated(g.now, dx, dy, "ships", False))
            play.staff.assignment(g.boat).known = (x, y, 0.0, w.time)
            return


def about(kind: str, name: str, r) -> bool:
    """Gäller rådet uppdraget: ett av dess egna, eller vägen till platsen i ordern?"""
    return r.type.startswith(EGNA_RÅD.get(kind, ("\0",))) or f"mot {name}".lower() in r.data["order"].lower()


def stands(play: Play, said: list[tuple], where: str) -> dict:
    """Larmet när havets klocka stannat fast båten är med: inget efteråt är prövat."""
    return {"typ": "havet_står", "klocka": play.game().clock_str(), "text": f"havets klocka står {where}",
            "sammanhang": [f"{t} {typ}: {(txt or '')[:140]}" for t, typ, txt in said[-8:]]}


# ---------------------------------------------------------------------- skedet
class Trunk:
    """Stammen: uppdraget utan övergång. `reached`: skedet → det sparade havet; `said`: båtens rapporter, till jämförelsen."""

    def __init__(self, play: Play, kind: str):
        self.play, self.kind = play, kind
        a = play.order
        self.n, self.t0, self.task = a.n, play.world.time, a.task
        self.done0 = len(a.done)
        self.reached: dict[str, dict] = {}
        self.said: list[tuple] = []
        self.later: dict[int, str] = {}             # klockslagen `SAME_S` efter skedena → havet då, till jämförelsen med det inlästa
        self.advice = ""                            # rådet som just kom, om det duger för skedet `råd`
        self.larm: list[dict] = []
        self.closest = 999.0                        # så nära platsen eller målet båten varit (sjömil)
        play.game().bus.subscribe(ReportDelivered, self._heard)

    def _heard(self, e) -> None:
        r = e.report
        self.said.append((self.play.world.time, r.type, r.text))
        since = self.play.world.time - self.t0
        if r.kind == "suggest" and r.data.get("order") and since >= ADVICE_S:
            self.advice = r.type if since >= ANY_ADVICE_S or about(self.kind, self.task.name, r) else ""

    def _at(self, step: str) -> bool:
        play, a, now = self.play, self.play.order, self.play.world.time
        if step == "order":
            return now - self.t0 >= 60
        if step == "råd":
            return bool(self.advice) and play.game().active_suggestion() is not None
        if step == "framme":
            return now - self.t0 > 120 and self._near()
        boat = play.game().boat.id
        return len(a.done) > self.done0 or any(r["t"] >= self.t0 and r.get("boat") == boat
                                               for r in play.world.mission.get("report_truth", [])[-3:])

    def _near(self) -> bool:
        t, o = self.task, self.play.game().boat.state
        places = [t.at] if t.at is not None else []
        if t.at is None or self.kind in ("duell", "linjen"):
            places += [(v.state.x, v.state.y) for v in t.targets if not v.sunk]
        r = min((distance(o.x, o.y, *p) for p in places), default=999.0)
        self.closest = min(self.closest, r)
        return r <= FRAMME_NM.get(self.kind, NEAR_NM)

    def run(self, steps: tuple[str, ...]) -> None:
        """Spela tills alla skeden är nådda (och så långt till att `spara` går att jämföra), eller tiden är ute."""
        play, left = self.play, [s for s in STEG if s in steps]
        end = self.t0 + TRUNK_S
        while play.world.time < end:
            for s in [s for s in left if self._at(s)]:
                left.remove(s)
                self.reached[s] = {**play.saved(), "t": play.world.time, "step": s, "task": self.note(),
                                   "why": self.advice if s == "råd" else self.said[-1][1] if self.said else ""}
                if not left:
                    end = play.world.time + SAME_S
            if not play.step():
                if play.stopped == "står":
                    self.larm.append(stands(play, self.said, "i stammen"))
                break
            self.keep()
        self.keep(last=True)

    def keep(self, last: bool = False) -> None:
        """Havet som det är `SAME_S` efter ett skede, och när stammen slutar."""
        if (t := self.play.world.time) in [s["t"] + SAME_S for s in self.reached.values()] or last:
            self.later[t] = "".join(self.play.game().sea.state_text())

    def note(self) -> dict:
        a = self.play.order
        return {"n": self.n, "name": self.task.name, "kind": self.kind, "open": a.task is not None and a.n == self.n}


# ---------------------------------------------------------------------- övergången
class Watch:
    """Reglerna för övergången, på båt 1."""

    def __init__(self, play: Play, task: dict):
        self.play, self.task = play, task
        self.larm: list[tuple] = []
        self.said: list[tuple] = []
        self.keys: set = set()
        self.back_t: int | None = None              # när kaptenen kom tillbaka
        self.disagreed = False
        self.called = False                         # kaptenen är tillbaka: starpom har lämnat ifrån sig befälet (också kallad i högtalaren)
        self.crew_done = False                      # besättningen har själv sagt att uppdraget är klart
        self.done_t: int | None = None              # … och när
        self.twice = self._twice()
        self.radio = play.game().station(RadioStation)
        self.agreed = False
        play.game().bus.subscribe(ReportDelivered, self._heard)

    def flag(self, kind: str, text: str, key: str | None = None) -> None:
        if (k := (kind, key or text)) in self.keys:
            return
        self.keys.add(k)
        self.larm.append({"typ": kind, "klocka": self.play.game().clock_str(), "text": text,
                          "sammanhang": [f"{t} {typ}: {(txt or '')[:140]}" for t, typ, txt in self.said[-8:]]})

    def _heard(self, e) -> None:
        r, now = e.report, self.play.world.time
        k = self.play.game().knowledge
        self.said.append((now, r.type, r.text))
        if r.type in ("radio.task_done", "radio.post_done", "off.shaken"):
            self.crew_done, self.done_t = True, now
        if r.type == "xo.handback":
            self.called = True
        made = r.data.get("made_t", r.t_due) if r.kind == "suggest" else r.t_due
        # ett råd får vänta på sin tur (`game.HELD_MAX_S`), en rapport inte
        if not r.type.startswith(ONCE) and not r.type.endswith(".done") and now - made > (OLD_S + 180 if r.kind == "suggest" else OLD_S):
            self.flag("gammal_rad", f"{r.type}, {(now - made) // 60} min gammal: {(r.text or '')[:140]}", key=r.type)
        if self.back_t is not None and now - self.back_t <= BACK_S and r.type.startswith(WINDOW_WORDS) and not self._window_near(now):
            self.flag("gammalt_samband", f"{r.type} {now - self.back_t} s efter återkomsten: {(r.text or '')[:140]}", key=r.type)
        if r.kind == "suggest" and r.data.get("order") and ORD.get(self.task["kind"], self.task["kind"]) not in k.order_tasks:
            if about(self.task["kind"], self.task["name"], r) and r.type not in ALLA_FARTYG and not self._any_ship(r):
                same = f" ({SAMMA_SEKUND})" if self.done_t == now else ""
                self.flag("råd_om_slut", f"{r.type} '{r.data['order']}' om {self.task['name']}, ordern ombord är {', '.join(sorted(k.order_tasks))}{same}", key=r.type)
        for text in self._twice() - self.twice:
            self.flag("samma_telegram", text[:140])

    def _any_ship(self, r) -> bool:
        """I krig föreslår navigatören anfall på varje stort fartyg vi ligger framför (`_convoy_watch`), vilken order som
        än gäller. Därför också på det indragna uppdragets egna: det är fienden, och rådet är inte ett råd om uppdraget."""
        return r.type == "nav.suggest.attack" and self.play.game().knowledge.at_war()[0]

    def _twice(self) -> set[str]:
        """Stabens order som finns två gånger bland radiogrammen ombord."""
        orders = [t.text for t in self.play.game().knowledge.telegrams if t.text.startswith("FRÅN HUVUDSTABEN. UPPGIFT")]
        return {x for x in orders if orders.count(x) > 1}

    def _window_near(self, now: int) -> bool:
        """Är en sambandstid öppen, nyss stängd eller på väg?"""
        return any(w - PREWARN_S - 60 <= now <= w + self.radio.window_len + 180 for w in self.radio.windows)

    def command(self, away: bool) -> None:
        """Har rätt man befälet?"""
        play = self.play
        g, seat = play.game(), play.room.seats[0]
        xo = g.station(FirstOfficer)
        if g.over:
            return
        coming = any(q.type == "xo.handback" for *_, q in g.queue._heap)        # kallad nyss: han är i centralen, lägesrapporten är på väg
        if away and not xo.in_command and not self.called and not coming:
            self.flag("fel_befäl", "kaptenen är borta och starpom har inte befälet")
        if not away and (xo.in_command or xo.captain_at != "central" or seat.who != "kapten" or g.boat not in play.world.boats):
            self.flag("fel_befäl", f"kaptenen är tillbaka: starpom i befäl {xo.in_command}, kaptenen i {xo.captain_at}, platsen {seat.who}")

    def back(self) -> None:
        self.back_t = self.play.world.time

    def agree(self) -> str:
        """Är staben och besättningen ense om uppdraget? Svaret säger hur de är oense."""
        play, t = self.play, self.task
        a, k = play.order, play.game().knowledge
        word = ORD.get(t["kind"], t["kind"])
        done = next((d for d in reversed(a.done) if d["n"] == t["n"]), None)
        if done is not None and done["result"] == "avbruten" and word in k.order_tasks and a.task is None:
            return f"staben bröt uppdrag {t['n']} ({t['kind']}) under vilan, ordern ombord är {', '.join(sorted(k.order_tasks))}"
        if a.task is not None and a.told_t is not None and a.n == t["n"] and word not in k.order_tasks and not self.crew_done and t["open"]:
            return f"staben har kvar uppdrag {t['n']} ({t['kind']}), ordern ombord är {', '.join(sorted(k.order_tasks)) or 'ingen'}"
        return ""

    def stands(self, where: str) -> str:
        """Varför spelet slutade, till raden (`saknas`): inget när båten är slut, och ett larm när klockan står."""
        if self.play.stopped == "står":
            self.larm.append(stands(self.play, self.said, where))
            return "havets klocka stod"
        return "kamraten är slut, och havet står still" if self.play.stopped == "kamraten" else ""

    def after(self, seconds: int) -> str:
        """Tiden efter återkomsten. Svarar varför den inte spelades (tomt: den spelades, eller båten är slut)."""
        for _ in range(seconds):
            if not self.play.step():
                return self.stands("efter återkomsten")
            if self.back_t is not None and self.play.world.time - self.back_t in (AGREE_S, AGREE_S + 60):
                now = self.agree()                  # två gånger: blev uppdraget klart just nu får båda en minut på sig
                if now and self.disagreed:
                    self.flag("uppdraget_oense", now)
                self.disagreed = bool(now)
        return ""


def _away(play: Play, watch: Watch, way: str) -> str:
    """Kaptenen går, och kommer tillbaka. Svarar varför övergången inte blev av (tomt: den blev det)."""
    lost = lambda: watch.stands("medan kaptenen är borta") or "förlorad"       # noqa: E731
    room, g, seat = play.room, play.game(), play.room.seats[0]
    if way == "hytten":
        g.command("gå hytten")
        if not play.go(15):                         # så att överlämningen hinner sägas om stridslarmet kallar tillbaka honom direkt
            return lost()
        watch.command(away=True)
        if not play.go(CABIN_S):
            return lost()
        if g.station(FirstOfficer).captain_at != "central":     # kallad i högtalaren är han där redan
            g.command("gå centralen")
    else:
        room.release(seat, now=play.now)
        if not play.go(5):
            return lost()
        watch.command(away=True)
        limit = OUT_S if way == "ut" else REST_AFTER_S + 60
        for _ in range(limit):
            if not play.step():
                return lost()
            if seat.resting:
                break
        if way == "vila":
            if not seat.resting:
                return "vilade aldrig"
            for _ in range(REST_S):                 # båten är ur havet: `step` svarar för den, som inte är slut
                t = play.world.time
                play.step()
                if play.world.time == t:
                    return watch.stands("medan båten vilar")
        room.take(token=seat.token)
    play.bots[0].due[:] = [play.world.time + 20]       # rådet som står när han kommer in svarar han på
    watch.back()
    if not play.go(3):
        return watch.stands("när kaptenen är tillbaka") or "förlorad"
    watch.command(away=False)
    return ""


def _first_difference(a: str, b: str) -> str:
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f"…{a[max(0, i - 60):i + 40]}… mot …{b[max(0, i - 60):i + 40]}…"


def _saved_again(trunk: Trunk, snap: dict, watch: Watch) -> str:
    """Kopian ska säga detsamma som stammen (och havet se likadant ut) i `SAME_S`. Svarar varför det inte gick att jämföra."""
    play, t0 = watch.play, snap["t"]
    until = min(t0 + SAME_S, trunk.play.world.time)
    if until - t0 < 60:
        return "stammen slutade"
    while play.world.time < until:
        if not play.step():
            if why := watch.stands("efter inläsningen"):
                return why
            break
    mine = [x for x in watch.said if x[0] <= until]
    trunk_said = [x for x in trunk.said if t0 < x[0] <= until]
    for x, y in zip(trunk_said + [None], mine + [None]):
        if x != y:
            at = (x or y)[0]
            watch.flag("annan_fortsättning", f"{at - t0} s efter inläsningen: {x and x[1:]} utan sparandet, {y and y[1:]} med")
            return ""
    if (sea := trunk.later.get(play.world.time)) is None:
        return "havet gick inte att jämföra"
    if (mine := "".join(play.game().sea.state_text())) != sea:
        watch.flag("annan_fortsättning", f"samma rapporter men inte samma hav {until - t0} s efter inläsningen: {_first_difference(sea, mine)}")
    return ""


def _log(name: str, said: list[tuple], larm: list[dict]) -> None:
    """Båtens rapporter i filen, som för de andra spelen."""
    from skytt import OUT
    folder = OUT / "haven"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / f"{name}.jsonl", "w") as f:
        for x in (*said, {"larm": larm}):
            print(json.dumps(x, ensure_ascii=False, default=str), file=f)


def branch(trunk: Trunk, snap: dict, way: str, log=None) -> dict:
    """En övergång från det sparade skedet, och `AFTER_S` efter den."""
    play = Play.load(snap)
    w0 = play.world.time
    watch = Watch(play, snap["task"])
    why = ""
    if way == "spara":
        try:
            why = _saved_again(trunk, snap, watch)
        except Exception:
            _exception(watch)
        larm = watch.larm
    else:
        play.oracle = rum.WorldOrakel(play.room, log)
        for o in play.oracle.orakel.values():
            o.entered_t = -10**9
        play.oracle.yes = {0, 1} if play.bots[0].bot == "ja" else {1}
        try:
            why = _away(play, watch, way)
            if not why:
                why = watch.after(AFTER_S)
        except Exception:
            _exception(watch)
        play.oracle.boat_larm()
        larm = watch.larm + [{**a, "text": f"{a['båt']}: {a['text']}" if a.get("båt") else a["text"]} for a in play.oracle.larm]
    out = (play.world.boat_outcome(play.game().boat.id) or {}).get("outcome") or "pågår"
    return {"out": out, "why": why, "mins": (play.world.time - w0) // 60, "larm": larm, "said": watch.said}


def _exception(watch: Watch) -> None:
    lines = traceback.format_exc().splitlines()
    watch.flag("undantag", lines[-1])
    watch.larm[-1]["sammanhang"] = lines[-12:]


def ways_of(kind: str, step: str, seed: int, full: bool, ways: tuple[str, ...]) -> tuple[str, ...]:
    """Övergångarna i ett skede: alla, eller (snabbt) en som går runt, så att varje frö ger varje uppdrag alla fyra i var sitt skede."""
    if full or len(ways) == 1:
        return ways
    return (ways[(list(UPPDRAG).index(kind) + STEG.index(step) + seed) % len(ways)],)


def run(job: tuple) -> list[dict]:
    """Ett uppdrag (`job`: slag, hav, skede, frö, stegen, sätten, fullt): en rad per övergång, som `skytt.run_sea`."""
    kind, area, phase, seed, steps, ways, full = job
    base = {"seed": seed, "shots": [], "larm": [], "mins": 0, "över": True}
    head = f"{kind} {area} {phase}"
    play = Play.build(area, phase, seed, kind)
    pair = kind in ("spanaren", "avledning", "övningsduell")
    _hold(play)
    if pair:
        _bring_mate(play)
    given = False
    while play.world.time < GIVE_S and play.go(300):
        if give(play, kind):
            given = True
            break
        _hold(play)
    if not given:
        larm = [stands(play, [], "innan uppdraget givits")] if play.stopped == "står" else []
        return [{**base, "key": head, "out": "gick inte att ge", "saknas": "gick inte att ge", "mins": play.world.time // 60, "larm": larm}]
    for g in play.room.games[:2]:                   # nästa uppdrag kommer som det brukar
        a = play.staff.assignment(g.boat)
        a.next_at = None if a.next_at == 10**9 else a.next_at
    trunk = Trunk(play, kind)
    trunk.run(steps)
    _log(f"{kind}-{area}-{phase}-stammen-{seed}", trunk.said, [])
    rows = [{**base, "key": f"{head} stammen", "out": "pågår", "mins": play.world.time // 60, "larm": trunk.larm}]
    for step in (s for s in STEG if s in steps):
        if step not in trunk.reached:
            why = "nåddes inte" + (f", som närmast {trunk.closest:.1f} nm" if step == "framme" else "")
            rows.append({**base, "key": f"{head} {step}", "out": "nåddes inte", "saknas": why})
            continue
        for way in ways_of(kind, step, seed, full, ways):
            r = branch(trunk, trunk.reached[step], way)
            _log(f"{kind}-{area}-{phase}-{step}-{way}-{seed}", r["said"], r["larm"])
            rows.append({**base, "key": f"{head} {step} {way}", "out": r["why"] or r["out"], "mins": r["mins"], "larm": r["larm"], "vid": trunk.reached[step]["why"],
                         **({"saknas": r["why"]} if r["why"] else {})})
    return rows


def plan(kinds: list[str], areas: list[str], phases: list[str], steps: list[str], ways: list[str], seeds: list[int], full: bool) -> list[tuple]:
    """Spelen, ett per uppdrag, skede i världen och frö. `areas`: bara uppdragen som hör till haven."""
    return [("över", k, UPPDRAG[k][0], ph, s, tuple(steps) or STEG, tuple(ways) or SÄTT, full) for k in kinds or UPPDRAG
            if not areas or UPPDRAG[k][0] in areas for ph in phases or [UPPDRAG[k][1]] for s in seeds]


def tried(r: dict) -> bool:
    """Är raden en övergång som verkligen prövades?"""
    return bool(r.get("över")) and "saknas" not in r and not r["key"].endswith("stammen")


def missing(rows: list[dict]) -> int:
    """Skriver det som aldrig prövades: skedet nåddes inte, eller uppdraget gick inte att ge. Svarar antalet uppdrag där inget alls prövades
    (rött: provet säger då inget om uppdraget), utom dem i `OPRÖVADE`."""
    rows = [r for r in rows if r.get("över")]
    if not rows:
        return 0
    did = [r for r in rows if tried(r)]
    print(f"\n## övergångarna: {len(did)} prövade")
    for r in rows:
        if "saknas" in r:
            print(f"   inte prövad: {r['key']} frö {r['seed']}: {r['saknas']}")
    none = sorted({r["key"].split()[0] for r in rows} - {r["key"].split()[0] for r in did})
    for k in none:
        print(f"   {k}: " + (f"inget prövat, och det är väntat: {OPRÖVADE[k]}" if k in OPRÖVADE else "INGET PRÖVAT (rött)"))
    return len([k for k in none if k not in OPRÖVADE])
