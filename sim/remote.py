"""Spelet på andra sidan en tråd: `GameHost` håller ett `Game` och svarar på frågor i JSON, och
`RemoteGame` är samma `GameView` (`sim/protocol.py`) för gränssnittet, byggt bara ur svaren.

Ett meddelande är en fråga {"op": ..., "a": [...]} och ett svar {"r": resultat, "ev": [händelser],
"s": läget}. Läget (slut, tidsskala, tid, uppvärmning och vyernas version) följer med varje svar,
och händelserna som gränssnittet lyssnar på (`UI_EVENTS`) samlas mellan svaren och publiceras på
`RemoteGame.bus` när svaret kommer fram. Vyerna hålls i `RemoteGame` tills versionen ändras, som i
`Game._view`. Transporten är en funktion text → text: i samma process `GameHost.handle`
(`RemoteGame.local`).

Över nätet driver rummet klockan (`sim/net.py`) och klienten frågar aldrig: `PushGame` får efter varje steg
det som hänt (händelserna, läget och de vyer vars version ändrats) och skickar bara order. Sjökortets delar
skickas en gång per anslutning och sedan som nummer (`ChartItems`, `ChartTable`): spåren och lodningarna är
nästan alla desamma från sekund till sekund (Clyde 4,3 MB per sjökort i JSON, några kB med numren). Långa spår går i
block om 32 punkter, så att bestickets sista bit, som är ny varje sekund, bara skickar sitt sista block, och tabellen
glömmer det som fallit ur vyn (en båt i världspatrullen efter 6 h: ~2 200 delar i stället för ~61 000). Sonarvyn
skickas som tillägg (`SonarItems`, `SonarTable`): bäringsspåren växer i slutet och tappar sin början efter en
timme, och transienterna kommer bara till (konvoj-kort efter 30 min: 268 kB hel, 15 kB per sändning, mest plottets
lösningar, som räknas om varje sekund). Djupprofilen går på samma sätt (`ProfileItems`, `ProfileTable`): vårt djup och
sjökortets djup växer med en punkt var 10:e s i tre timmar (clyde-in efter 45 min: 14 kB hel, några hundra byte per
sändning).
"""
from __future__ import annotations

import bisect
import dataclasses
import json
from collections import deque
from typing import TYPE_CHECKING, Any, Callable, Iterator, Mapping, Protocol

from . import events as ev_mod
from . import wire
from .chart import Track
from .events import EventBus
from .fmt import clock
from .logbook import citerbar
from .protocol import UI_EVENTS
from .telegrammen import Telegram
from .world_map import WorldMapView

if TYPE_CHECKING:
    from .chartfile import FixedChart

Transport = Callable[[str], str]


class GameHost:
    """Serversidan: ett `Game` och de frågor som får ställas till det."""

    def __init__(self, game) -> None:
        self.game = game
        self._events: list = []
        # rapporterna som slutrapporten, starpom eller `förslag` kan citera som text: engelskan formulerar om dem (`en.Tolk`)
        self.citerbara: deque = deque(maxlen=2000)
        self._warmup: Iterator[int] | None = None
        for name in UI_EVENTS:
            game.bus.subscribe(getattr(ev_mod, name), self._collect)

    def _collect(self, event) -> None:
        self._events.append(event)
        if isinstance(event, ev_mod.ReportDelivered) and (citerbar(event.report) or event.report.kind == "suggest"):
            self.citerbara.append(event.report)

    def drain(self) -> list:
        """Händelserna sedan förra gången."""
        out, self._events = self._events, []
        return out

    def version(self) -> list:
        g = self.game
        return [g._version, g.bus.published]

    def views(self) -> dict:
        """Alla vyerna (det `PushGame` visar), i `VIEWS` ordning."""
        return {name: getattr(self, "op_" + name)() for name in VIEWS}

    # ------------------------------------------------------------------ frågorna
    def op_hello(self) -> dict:
        return {"secret_order": self.game.secret_order}

    def op_command(self, text: str, by: str = "captain") -> None:
        self.game.command(text, by=by)

    def op_tick(self) -> list:
        return self.game.tick()

    def op_warm_up(self) -> None:
        self.game.warm_up()

    def op_warm_up_start(self, every: int = 60) -> None:
        self._warmup = self.game.warm_up_steps(every)

    def op_warm_up_next(self) -> int | None:
        """Nästa bit av uppvärmningen; None när den är slut."""
        if self._warmup is None:
            return None
        try:
            return next(self._warmup)
        except StopIteration:
            self._warmup = None
            return None

    def op_clock(self, sim_t: int | None = None) -> str:
        return self.game.clock_str(sim_t)

    def op_status(self):
        return self.game.status()

    def op_chart(self):
        return self.game.chart()

    def op_profile(self):
        return self.game.profile()

    def op_sonar(self):
        return self.game.sonar()

    def op_systems(self):
        return self.game.systems()

    def op_overview(self):
        return self.game.overview()

    def op_rooms(self):
        return self.game.rooms()

    def op_world_map(self):
        return self.game.world_map()

    def op_telegrams(self) -> tuple:
        return self.game.telegrams()

    def op_pictures(self) -> tuple:
        g = self.game
        return (g.bridge_picture, g.periscope_picture, g.periscope_blocked)

    def op_heard(self) -> tuple:
        return self.game.heard_contacts()

    # ------------------------------------------------------------------ tråden
    def state(self) -> dict:
        g = self.game
        return {"over": g.over, "time_scale": g.time_scale, "now": g.now,
                "warmup_pending": g.warmup_pending, "v": self.version()}

    def handle(self, request: str) -> str:
        msg = json.loads(request)
        fn = getattr(self, "op_" + str(msg.get("op")), None)
        if fn is None:
            raise ValueError(f"okänd fråga: {msg.get('op')!r}")
        result = fn(*wire.decode(msg.get("a", [])))
        return wire.dumps({"r": result, "ev": self.drain(), "s": self.state()})


class RemoteGame:
    """Gränssnittets spel när spelet finns någon annanstans: samma namn som `Game` (`GameView`)."""

    def __init__(self, transport: Transport) -> None:
        self._send = transport
        self.bus = EventBus()
        self._state: dict[str, Any] = {}
        self._cache: dict[tuple, tuple[Any, Any]] = {}
        self.secret_order: str = self._call("hello")["secret_order"]

    @classmethod
    def local(cls, game) -> "RemoteGame":
        """Samma process, men allt går genom JSON (testerna, och vägen till en server)."""
        return cls(GameHost(game).handle)

    # ------------------------------------------------------------------ tråden
    def _call(self, op: str, *args) -> Any:
        reply = wire.loads(self._send(json.dumps({"op": op, "a": wire.encode(list(args))})))
        self._state = reply["s"]
        for e in reply["ev"]:
            self.bus.publish(e)
        return reply["r"]

    def _cached(self, op: str, *args) -> Any:
        key = (op, *args)
        hit = self._cache.get(key)
        if hit is not None and hit[0] == self._state.get("v"):
            return hit[1]
        value = self._call(op, *args)
        self._cache[key] = (self._state.get("v"), value)
        return value

    # ------------------------------------------------------------------ läget
    @property
    def over(self) -> bool:
        return self._state["over"]

    @property
    def time_scale(self) -> int:
        return self._state["time_scale"]

    @property
    def now(self) -> int:
        return self._state["now"]

    @property
    def warmup_pending(self) -> bool:
        return self._state["warmup_pending"]

    # ------------------------------------------------------------------ order och tid
    def command(self, text: str, by: str = "captain") -> None:
        self._call("command", text, by)

    def tick(self) -> list:
        return self._call("tick")

    def poll(self) -> None:
        """Ingenting att hämta: varje fråga har med sig det som hänt."""

    def warm_up(self) -> None:
        self._call("warm_up")

    def warm_up_steps(self, every: int = 60) -> Iterator[int]:
        self._call("warm_up_start", every)
        while (t := self._call("warm_up_next")) is not None:
            yield t

    # ------------------------------------------------------------------ vyerna
    def clock_str(self, sim_t: int | None = None) -> str:
        return self._cached("clock", sim_t)

    def status(self):
        return self._cached("status")

    def chart(self):
        return self._cached("chart")

    def profile(self):
        return self._cached("profile")

    def sonar(self):
        return self._cached("sonar")

    def systems(self):
        return self._cached("systems")

    def overview(self):
        return self._cached("overview")

    def rooms(self):
        return self._cached("rooms")

    def world_map(self):
        return self._cached("world_map")

    def telegrams(self) -> tuple:
        return self._cached("telegrams")

    @property
    def bridge_picture(self):
        return self._cached("pictures")[0]

    @property
    def periscope_picture(self):
        return self._cached("pictures")[1]

    @property
    def periscope_blocked(self):
        return self._cached("pictures")[2]

    def heard_contacts(self) -> tuple:
        return self._cached("heard")


# ---------------------------------------------------------------------- push (servern äger klockan)
# (telegrammen är ingen vy som skickas om: de går en gång per anslutning, `net.Seat.connect`)
VIEWS = ("status", "chart", "profile", "sonar", "systems", "overview", "rooms", "pictures", "heard", "world_map")
PROTOCOL = 6                    # höjs när servern och sidan inte längre förstår varandra


class _ById:
    """Numren efter objektet självt (id), framför tabellen efter värdet: vyernas delar är oftast samma objekt
    från sändning till sändning (stationerna bygger om dem bara när de ändrats), och värdets hash räknas om
    varje gång (sjökortets spår med alla sina punkter). Bara en genväg: ett objekt som inte finns här slås upp
    efter värdet som förut, så numren blir desamma. Töms när tabellen glömmer delar (`pruned`, `reset`), och
    när den vuxit sig större än tabellen (nya objekt med samma värde)."""

    def __init__(self) -> None:
        self.map: dict[int, tuple[Any, int]] = {}

    def number(self, item) -> int | None:
        hit = self.map.get(id(item))
        return hit[1] if hit is not None and hit[0] is item else None

    def put(self, item, i: int) -> None:
        self.map[id(item)] = (item, i)       # objektet hålls kvar: dess id kan inte återanvändas medan det står här

    def trim(self, limit: int) -> None:
        if len(self.map) > 2 * limit:
            self.map.clear()

    def clear(self) -> None:
        self.map.clear()


class ChartItems:
    """Serversidan, en per anslutning: sjökortets delar får ett nummer första gången de skickas, och sedan går bara
    numren (som sträckor, `_runs`).

    Ett spår med fler än `BLOCK` punkter (besticket, djupkurvorna) skickas som ett huvud utan punkter och numren på
    sina block om `BLOCK` punkter; ett block får sitt nummer efter innehållet, i en egen följd (`blocks` i paketet).
    Bestickets sista bit sedan fixen är ett nytt spår varje sekund, men dess fulla block är desamma: bara det sista
    blocket och huvudet går. `new` i paketet: [nummer, del] eller [nummer, huvud, blockens sträckor].

    Numren tas ur räknare och återanvänds aldrig. Delar som fallit ur vyn (egen position, etiketterna, lösningarna,
    bestickets gamla bitar) glöms när tabellen blivit mer än dubbelt så stor som vyn (`PRUNE_SLACK` därtill; kortet ur
    `fixed` räknas inte), och blocken som inget kvarvarande spår pekar på med dem: `pruned` i paketet säger att bara
    paketets delar (och deras block) finns kvar, och klienten glömmer då resten, som `SonarItems`. `reset` när numren
    nått `LIMIT`: båda tömmer och numren börjar om från 0.

    `fixed` (planens 7.5): klienten har områdets fasta kort ur en statisk fil (`sim/chartfile.py`), så dess delar har
    redan numren 0, 1, 2 … och skickas aldrig; det gäller också efter `reset`. Numren (`base`) och genvägen dit (`shared`)
    är kortets egna och delas av alla båtar i havet: de ändras aldrig här, och `ids` har bara det som är båtens (UT3)."""
    LIMIT = 200_000
    PRUNE_SLACK = 256
    BLOCK = 32

    def __init__(self, fixed: FixedChart | None = None) -> None:
        self.fixed = fixed
        self.by_id = _ById()
        self._start()

    def _start(self) -> None:
        self.base: Mapping[Any, int] = {} if self.fixed is None else self.fixed.ids             # delas, bara till läsning
        self.shared: Mapping[int, tuple[Any, int]] = {} if self.fixed is None else self.fixed.by_object
        self.ids: dict[Any, int] = {}                       # båtens egna delar
        self.looked = 0                                     # så många delar i förra paketet som inte stod i `shared`
        # nästa nummer, aldrig ett som använts
        self.next = 0 if self.fixed is None else len(self.fixed.items)
        self.blocks: dict[tuple, int] = {}                  # punkterna → blockets nummer
        self.bnext = 0
        self.track_blocks: dict[int, list[int]] = {}        # spårets nummer → blockens
        self.by_id.clear()

    def pack(self, chart) -> dict:
        reset = self.next + len(chart.items) > self.LIMIT or self.bnext > self.LIMIT
        if reset:
            self._start()
        ids, new, blocks, used, of_chart = [], [], [], set(), set()       # båtens egna nummer, och kortets, i paketet
        by_id, shared, base = self.by_id, self.shared, self.base
        by_id.trim(max(len(self.ids), self.looked) + self.PRUNE_SLACK)
        self.looked = 0
        known = by_id.map                               # `_ById.number` utan anropet: sjökortets ~1700 delar (Clyde ~32 000)
        for item in chart.items:
            hit = shared.get(id(item))
            if hit is not None and hit[0] is item:
                of_chart.add(hit[1])
                ids.append(hit[1])
                continue
            self.looked += 1
            hit = known.get(id(item))
            if hit is not None and hit[0] is item:
                i = hit[1]
            elif (i := self.ids.get(item)) is not None:
                by_id.put(item, i)
            elif (i := base.get(item)) is not None:     # kortets del i ett annat objekt (vraken, fyrarna)
                by_id.put(item, i)
            else:
                i = self.ids[item] = self.next
                self.next += 1
                if isinstance(item, Track) and len(item.points) > self.BLOCK:
                    b = [self._block(item.points[k:k + self.BLOCK], blocks)
                         for k in range(0, len(item.points), self.BLOCK)]
                    self.track_blocks[i] = b
                    new.append([i, dataclasses.replace(item, points=()), _runs(b)])
                else:
                    new.append([i, item])
                by_id.put(item, i)
            (of_chart if i < len(base) else used).add(i)
            ids.append(i)
        pruned = len(self.ids) > 2 * len(used) + self.PRUNE_SLACK
        if pruned:
            by_id.clear()
            if len(of_chart) < len(base):                   # klienten glömmer också kortets delar som inte är med
                self.ids = {**base, **self.ids}
                self.base, self.shared, used = {}, {}, used | of_chart
            for item in [item for item, i in self.ids.items() if i not in used]:
                del self.ids[item]                          # bara de gamla hashas om
            self.track_blocks = {i: b for i, b in self.track_blocks.items() if i in used}
            live = {j for b in self.track_blocks.values() for j in b}
            for points in [p for p, j in self.blocks.items() if j not in live]:
                del self.blocks[points]
        return {"view": dataclasses.replace(chart, items=[]), "ids": _runs(ids), "new": new, "blocks": blocks,
                "reset": reset, "pruned": pruned}

    def _block(self, points: tuple, out: list) -> int:
        j = self.blocks.get(points)
        if j is None:
            j = self.blocks[points] = self.bnext
            self.bnext += 1
            out.append([j, points])
        return j


def _runs(ids: list[int]) -> list[list[int]]:
    """Numren som sträckor [första, antal]: de ligger nästan alltid i följd (lodningarna, spåren)."""
    out: list[list[int]] = []
    for i in ids:
        if out and out[-1][0] + out[-1][1] == i:
            out[-1][1] += 1
        else:
            out.append([i, 1])
    return out


class ChartTable:
    """Klientsidan: delarna och blocken efter nummer, och sjökortet tillbaka ur ett paket från `ChartItems`.
    `fixed`: delarna i områdets fasta kort, om servern fått veta att klienten har dem."""

    def __init__(self, fixed: tuple = ()) -> None:
        self.fixed = fixed
        self.items: dict[int, Any] = dict(enumerate(fixed))
        self.blocks: dict[int, tuple] = {}
        self.track_blocks: dict[int, list[int]] = {}

    def unpack(self, packed: dict):
        if packed["reset"]:
            self.items, self.blocks, self.track_blocks = dict(enumerate(self.fixed)), {}, {}
        for j, points in packed.get("blocks", ()):
            self.blocks[j] = points
        for entry in packed["new"]:
            if len(entry) == 3:
                i, head, runs = entry
                b = self.track_blocks[i] = list(_expand(runs))
                self.items[i] = dataclasses.replace(head, points=tuple(p for j in b for p in self.blocks[j]))
            else:
                i, item = entry
                self.items[i] = item
        order = list(_expand(packed["ids"]))
        view = dataclasses.replace(packed["view"], items=[self.items[i] for i in order])
        if packed.get("pruned"):                   # servern har glömt allt utom paketets delar och deras block
            self.items = {i: self.items[i] for i in order}
            self.track_blocks = {i: b for i, b in self.track_blocks.items() if i in self.items}
            live = {j for b in self.track_blocks.values() for j in b}
            self.blocks = {j: p for j, p in self.blocks.items() if j in live}
        return view


def _expand(runs) -> Iterator[int]:
    for first, n in runs:
        yield from range(first, first + n)


class SonarItems:
    """Serversidan, en per anslutning: sonarvyn som det som ändrats sedan förra sändningen.

    Det som har punkter (bäringsspår, torpeder, plottets lösning, vår kurs) är en serie per kontakt: klienten
    får hur många punkter i början som fallit bort, hur många i slutet som kapats och de nya i slutet, och resten
    av fälten bara när de ändrats. Kapningen är punkten för just nu (vår kurs, plottets lösning), som byts varje
    sekund. Ändras punkterna i början (plottets lösning räknas om) skickas serien hel. Allt annat (transienterna,
    girarna, raderna) får ett nummer första gången, som sjökortets delar, och numren går som sträckor.
    `items` i paketet: [första, antal] för numrerade delar, [serie, bort, kapa, nya, fälten eller None] för en
    serie.

    Numren tas ur en räknare och återanvänds aldrig. Delar som fallit ur vyn (sonarens hörda ljud efter tre timmar,
    pingarna) glöms när tabellen blivit mer än dubbelt så stor som det vyn använder (`PRUNE_SLACK` därtill):
    `pruned` i paketet säger att bara paketets delar finns kvar, och klienten glömmer då resten. En klient som inte
    läser `pruned` behåller allt och packar ändå upp rätt (numren återanvänds aldrig). `reset` slår till när numren
    nått `LIMIT` (räknaren, inte tabellen, som gallringen håller liten): då tömmer också en sådan klient sitt, och
    numren börjar om från 0.

    Bruset i vattenfallet (`SonarView.noise`, SB1) går i ett eget fält `noise`: [bort, kapa, nya], som en serie. Inte som en ny
    klass bland delarna: en sida som är öppen när servern byts känner den inte och stannar (`wire.ts`), men ett okänt fält låter
    den vara."""
    LIMIT = 50_000
    PRUNE_SLACK = 256

    def __init__(self) -> None:
        self.ids: dict[Any, int] = {}
        self.next = 0                                          # nästa nummer, aldrig ett som använts
        self.series: dict[tuple, tuple[Any, tuple]] = {}      # nyckel → (fälten utan punkter, punkterna)
        self.keys: dict[tuple, int] = {}
        self.by_id = _ById()
        self.noise: tuple = ()                                 # brusets punkter som skickats (sonarvyn)

    def pack(self, view) -> dict:
        reset = self.next + len(view.items) > self.LIMIT
        if reset:
            self.ids, self.series, self.keys, self.next, self.noise = {}, {}, {}, 0, ()
            self.by_id.clear()
        out, new, seen, used = [], [], set(), {}
        by_id = self.by_id
        by_id.trim(len(self.ids) + self.PRUNE_SLACK)
        known = by_id.map                       # bara delar utan punkter står där (en serie prövas alltid)
        for item in view.items:
            hit = known.get(id(item))
            if hit is not None and hit[0] is item:
                i = hit[1]
                used.setdefault(i, item)                # numret efter värdet: samma delar som en tabell efter värdet
                if out and len(out[-1]) == 2 and out[-1][0] + out[-1][1] == i:
                    out[-1][1] += 1
                else:
                    out.append([i, 1])
                continue
            points = getattr(item, "points", None)
            key = (type(item).__name__, getattr(item, "designation", None), getattr(item, "label", None))
            if points is None or key in seen:
                i = self.ids.get(item)
                if i is None:
                    i = self.ids[item] = self.next
                    self.next += 1
                    new.append([i, item])
                if points is None:
                    by_id.put(item, i)
                used.setdefault(i, item)
                if out and len(out[-1]) == 2 and out[-1][0] + out[-1][1] == i:
                    out[-1][1] += 1                     # numren som sträckor [första, antal]
                else:
                    out.append([i, 1])
                continue
            seen.add(key)
            k = self.keys.setdefault(key, len(self.keys))
            head = dataclasses.replace(item, points=())
            old_head, sent = self.series.get(key, (None, ()))
            drop, cut, add = _tail(sent, points)
            self.series[key] = (head, points)
            out.append([k, drop, cut, add, head if head != old_head else None])
        for key in [k for k in self.series if k not in seen]:
            del self.series[key]
        pruned = len(self.ids) > 2 * len(used) + self.PRUNE_SLACK
        if pruned:
            self.ids = {item: i for i, item in used.items()}
            by_id.clear()
        packed = {"view": dataclasses.replace(view, items=[]), "items": out, "new": new, "reset": reset, "pruned": pruned}
        if hasattr(view, "noise"):              # sonarvyn (djupprofilen packas också här)
            packed["view"].noise = ()
            drop, cut, add = _tail(self.noise, view.noise)
            packed["noise"] = [drop, cut, [list(p) for p in add]]
            self.noise = view.noise
        return packed


def _tail(sent: tuple, points: tuple) -> tuple[int, int, tuple]:
    """Hur många punkter i början av `sent` som fallit bort, hur många i slutet som kapats (punkten för just nu,
    som byts) och vad som kommit till i slutet; har inget i början stått kvar: alla bort, alla nya."""
    if sent and points:
        d = bisect.bisect_left([p[0] for p in sent], points[0][0])
        kept = len(sent) - d
        for cut in (0, 1):                      # det vanliga: bara nya, eller punkten för just nu bytt
            n = kept - cut
            if n > 0 and points[:n] == sent[d:d + n]:
                return d, cut, points[n:]
        n, top = 0, min(kept, len(points))
        while n < top and points[n] == sent[d + n]:
            n += 1
        if n:
            return d, kept - n, points[n:]
    return len(sent), 0, points


class SonarTable:
    """Klientsidan: sonarvyn tillbaka ur paketen från `SonarItems`."""

    def __init__(self) -> None:
        self.items: dict[int, Any] = {}
        self.series: dict[int, tuple[Any, tuple]] = {}
        self.noise: tuple = ()

    def unpack(self, packed: dict):
        if packed["reset"]:
            self.items, self.series, self.noise = {}, {}, ()
        for i, item in packed["new"]:
            self.items[i] = item
        items, live, used = [], {}, {}
        for entry in packed["items"]:
            if len(entry) == 2:
                first, n = entry
                for i in range(first, first + n):
                    used[i] = self.items[i]
                    items.append(used[i])
                continue
            k, drop, cut, add, head = entry
            old_head, points = self.series.get(k, (None, ()))
            head = head if head is not None else old_head
            points = tuple(points[drop:len(points) - cut]) + tuple(add)
            live[k] = (head, points)
            items.append(dataclasses.replace(head, points=points))
        self.series = live
        if packed.get("pruned"):                   # servern har glömt allt utom paketets delar
            self.items = used
        view = dataclasses.replace(packed["view"], items=items)
        if "noise" in packed:
            drop, cut, add = packed["noise"]
            view.noise = self.noise = self.noise[drop:len(self.noise) - cut] + tuple(tuple(p) for p in add)
        return view


# Djupprofilen är byggd likadant: vårt djup och sjökortets djup är serier (`points`), nivåerna, lodningarna, isen och
# ljuden får nummer. Samma packning, ett eget namn i `Seat` och `PushGame`.
ProfileItems = SonarItems
ProfileTable = SonarTable


class Channel(Protocol):
    """Tråden till servern utan väntan: `send` skickar en rad, `receive` ger det som kommit sedan sist."""

    def send(self, text: str) -> None: ...

    def receive(self) -> list[str]: ...


class PushGame:
    """Gränssnittets spel när rummet på servern äger klockan: `GameView` ur det servern skickat.

    `poll()` läser det som kommit (gränssnittet gör det varje bildruta), `tick()` gör inget annat. Order går
    iväg utan att vänta; svaret ("Jest …") kommer med nästa sändning. `ready` när första sändningen kommit."""

    def __init__(self, hello: dict, channel: Channel) -> None:
        self.hello = hello
        self.secret_order: str = hello["secret_order"]
        self._start_clock: int = hello["start_clock"]
        self._ch = channel
        self.bus = EventBus()
        self._state: dict[str, Any] = {}
        self._views: dict[str, Any] = {}
        self._chart = ChartTable()
        self._sonar = SonarTable()
        self._profile = ProfileTable()

    @property
    def ready(self) -> bool:
        return bool(self._views)

    # ------------------------------------------------------------------ tråden
    def poll(self) -> None:
        for line in self._ch.receive():
            msg = wire.loads(line)
            if "error" in msg:
                raise ConnectionError(msg["error"])
            push = msg.get("push")
            if push is None:
                continue
            self._state = push["s"]
            views = push["views"]
            if "chart" in views:
                views["chart"] = self._chart.unpack(views["chart"])
            if "sonar" in views:
                views["sonar"] = self._sonar.unpack(views["sonar"])
            if "profile" in views:
                views["profile"] = self._profile.unpack(views["profile"])
            self._views.update(views)
            for e in push["ev"]:
                self.bus.publish(e)

    def _send(self, op: str, *args) -> None:
        self._ch.send(json.dumps({"op": op, "a": wire.encode(list(args))}))

    # ------------------------------------------------------------------ läget
    @property
    def over(self) -> bool:
        return self._state.get("over", False)

    @property
    def time_scale(self) -> int:
        return self._state.get("time_scale", 1)

    @property
    def now(self) -> int:
        return self._state.get("now", 0)

    @property
    def room_scale(self) -> int:
        """Takten rummet går i: den lägsta någon kapten valt."""
        return self._state.get("room_scale", 1)

    warmup_pending = False                      # rum med flera båtar har ingen uppvärmning

    # ------------------------------------------------------------------ order och tid
    def command(self, text: str, by: str = "captain") -> None:
        self._send("command", text, by)

    def tick(self) -> list:
        self.poll()
        return []

    def warm_up(self) -> None:
        pass

    def warm_up_steps(self, every: int = 60) -> Iterator[int]:
        return iter(())

    # ------------------------------------------------------------------ vyerna
    def clock_str(self, sim_t: int | None = None) -> str:
        return clock(self._start_clock + (self.now if sim_t is None else sim_t))

    def status(self):
        return self._views["status"]

    def chart(self):
        return self._views["chart"]

    def profile(self):
        return self._views["profile"]

    def sonar(self):
        return self._views["sonar"]

    def systems(self):
        return self._views["systems"]

    def overview(self):
        return self._views["overview"]

    def rooms(self):
        return self._views["rooms"]

    def world_map(self):
        plain = self._views.get("world_map")    # skickas bara i världen, och bara när den ändrats, som ren JSON
        return WorldMapView.from_plain(plain) if plain is not None else None

    def telegrams(self) -> tuple:
        """De som kommit före anslutningen: servern skickar dem en gång, som ren JSON (`net.Seat.push`). Sedan kommer de som rapporter."""
        return tuple(Telegram(**d) for d in self._views.get("telegrams", ()))

    @property
    def bridge_picture(self):
        return self._views["pictures"][0]

    @property
    def periscope_picture(self):
        return self._views["pictures"][1]

    @property
    def periscope_blocked(self):
        return self._views["pictures"][2]

    def heard_contacts(self) -> tuple:
        return self._views["heard"]


def local_remote_game(scenario, **kw) -> RemoteGame:
    """Som `Game(scenario, **kw)`, men gränssnittet når det bara genom JSON (`SubApp(game_factory=...)`)."""
    from .game import Game
    return RemoteGame.local(Game(scenario, **kw))
