"""Havet: världen och båtarnas spel. `Sea` äger `World` och ett `Game` per båt (`World.boats`).

Ett tick: världen ett steg (som förut), sanningsloggen, sedan varje båts stationer, rapportkö och
förslag i båtarnas ordning (`Game._after_world`). Med en båt är `Sea` bara ett skal: `Game(scenario)`
skapar det själv och spelet är detsamma som förut (fingeravtrycket).

Med flera båtar går tiden i lås: ett `Game.tick()` är båtens begäran om nästa sekund, och världen går
ett steg först när alla båtar bett om det. Rummets takt blir då den lägsta någon önskat (tidskomprimeringen
är varje båts egen önskan), och ett larm som sänker en båts takt till 1× håller alla där. Uppvärmning
(`Scenario.warmup`) finns bara med en båt.

En båt kan vila (`rest`, `docs/historik/VARLDEN.md` § 7): kaptenen har loggat ut medan andra spelar och starpom har haft
befälet en stund (`sim/net.py`, `REST_AFTER_S`). Båten tas då ur havet (`World.resting`): den hörs inte, syns inte,
går inte att sänka och väntar ingen på; dess spel står still. `wake` lägger tillbaka den där den låg, eller på
närmaste säkra plats om ett fientligt fartyg eller en annan båt är inom `RETURN_CLEAR_NM`. Flytten är starpoms gång
dit: båtens spel får `Relocated`, och navigatörens bestick följer med (osäkrare), starpom säger det i lägesrapporten.
En båt på botten ligger kvar där; måste den undan för ett fartyg har den lättat och går fri från botten på den nya platsen.
Har den läckvatten ombord ligger den kvar bredvid fartyget: utan fart bär inget den, och över djupt vatten hade den sjunkit.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Callable

from .entry import RETURN_CLEAR_NM
from .geo import distance
from .ice import ceiling
from .seabed import CLEAR_M, keel_clearance
from .trim import CONTROL_LOST_T

if TYPE_CHECKING:
    from .game import Game
    from .ownship import OwnShip
    from .reports import Report
    from .truthlog import TruthLog
    from .world import World


RETURN_SEARCH_NM = 20       # … annars närmaste säkra plats inom så här långt, i ringar om en sjömil
RETURN_BEARINGS = 16
RETURN_KEEL_M = 20.0        # … där vattnet är så här mycket djupare än båten går
RETURN_LIFTED_M = 30.0      # en båt som lättat från botten: minst så djupt på den nya platsen (eller så djupt den låg)
RETURN_ICE_M = 10.0         # … och så långt under isen
STALE_S = 60                # det som legat i kön så länge genom en vila sägs inte, om det är ett råd, ett kvitto eller något om världen utanför (`_drop_stale`)
STALE_WORDS = ("sonar.", "plot.", "bridge.", "off.esm", "off.radar", "off.periscope", "xo.accept", "order.executing")
STILL_TRUE = ("sonar.record.", "sonar.nuclear", "sonar.breakup", "plot.maybe_ours", "bridge.lamp.")       # … utom det som sägs en gång och gäller också efteråt


class Sea:
    SAVE_SKIP = ("truth_log", "_renew")
    resting: tuple[int, ...] = ()       # båtarna som vilar (nummer); klassens värde: ett hav sparat före vilan
    _renew: tuple[int, OwnShip] | None = None     # medan `renew` skapar spelet för en ny båt på en plats

    def _after_load(self) -> None:
        self.truth_log = None

    def to_state(self) -> dict:
        """Havet med världen och alla båtarnas spel, som JSON-vänlig dict (`sim/state.py`)."""
        from .state import save
        return save(self)

    def state_text(self):
        """`to_state` som JSON-text i bitar, utan hela dicten i minnet (`sim.state.save_text`; servern sparar så)."""
        from .state import save_text
        return save_text(self)

    @staticmethod
    def from_state(state: dict, truth_log: TruthLog | None = None) -> Sea:
        """Havet ur `to_state`: världen och spelen går vidare som om de aldrig sparats."""
        from .state import StateError, load
        sea = load(state)
        if not isinstance(sea, Sea):
            raise StateError("sparfilen är inte ett hav")
        sea.truth_log = truth_log
        for g in sea.games:
            g.truth_log = truth_log
        return sea

    def __init__(self, world: World, truth_log: TruthLog | None = None) -> None:
        self.world = world
        self.truth_log = truth_log
        self.games: list[Game] = []
        self._wanted: dict[int, int] = {}            # båtens nummer → begärda sekunder
        self._delivered: dict[int, list[Report]] = {}

    def join(self, game: Game) -> int:
        """Ett spel för nästa båt i `World.boats`; dess nummer (index i båtarna). Under `renew` och `extend`: platsen de gäller."""
        if self._renew is not None:
            n = self._renew[0]
            if n < len(self.games):
                self.games[n] = game
            else:
                self.games.append(game)
            return n
        n = len(self.games)
        if n >= len(self.world.boats):
            raise ValueError("ingen båt kvar i världen")
        self.games.append(game)
        self._wanted[n] = 0
        self._delivered[n] = []
        return n

    def request(self, n: int) -> list[Report]:
        """Båt n vill ha nästa sekund. Världen går när alla bett om det; svaret är rapporterna båten
        fått sedan förra begäran (tomt om världen väntar på någon annan)."""
        self._wanted[n] += 1
        while self._ready():
            self.step()
        out, self._delivered[n] = self._delivered[n], []
        return out

    def _ready(self) -> bool:
        """Alla båtar har ett spel och har bett om nästa sekund (en båt som slutat eller vilar väntar ingen på), och
        någon båt är kvar i havet: förut gick världen utan slut när den sista båten i havet slutade medan de andra
        vilade (havets tid slut i ett område med lediga båtar), och områdets process stod still."""
        return len(self.games) == len(self.world.boats) + len(self.world.resting) and \
            all(w > 0 or self.games[k].over or k in self.resting for k, w in self._wanted.items()) and \
            any(not g.over and k not in self.resting for k, g in enumerate(self.games))

    def step(self) -> None:
        """En sekund för världen och alla båtar."""
        for k in self._wanted:
            self._wanted[k] = max(0, self._wanted[k] - 1)
        if all(g.over for g in self.games):
            return
        self.retire()
        self.world.tick(1)
        if self.truth_log:
            self.truth_log.tick(self.world)
        for n, g in enumerate(self.games):
            if not g.over and n not in self.resting:
                self._delivered[n] += g._after_world()
        self.retire()

    def retire(self) -> None:
        """Varje båt för sig (`World.separate`, M5.4): en båt vars patrull är slut (sänkt, hemma, avbruten) tas ur
        havet medan världen går vidare för de andra; den vilar för gott (`rest`)."""
        if not self.world.separate or self.world.outcome is not None:
            return
        for n, g in enumerate(self.games):
            if g.over and n not in self.resting:
                self.rest(n)

    # ------------------------------------------------------------------ vilan
    def rest(self, n: int) -> None:
        """Båt n vilar: ur havet, och världen väntar inte på den."""
        if n in self.resting:
            return
        boat = self.games[n].boat
        self.world.boats.remove(boat)
        self.world.resting.append(boat)
        self.resting = tuple(sorted({*self.resting, n}))
        self._wanted[n] = 0

    def wake(self, n: int, fresh: bool = False, stay: bool = False) -> None:
        """Båt n tillbaka i havet, där den låg om det är säkert, annars på närmaste säkra plats. `fresh`: en båt som
        ingen haft (ett område med lediga båtar, M5.4) går in nu: dess spel får `Boarded`, och staben väljer platsen
        efter var de andra är nu (`WorldTheatre.entry_place`, 7.9). `stay`: den som lagt båten där vill ha den där
        (`kalibrering/lage.py`)."""
        if n not in self.resting or self.games[n].over:
            return
        boat = self.games[n].boat
        self._really_lying(boat)
        self.world.resting.remove(boat)
        self.resting = tuple(k for k in self.resting if k != n)
        staff = next((sp for sp in self.world.spawners if hasattr(sp, "entry_place")), None) if fresh and not stay else None
        if boat.sys.moored:                         # vid kajen (7.6) ligger den kvar
            place = None
        elif staff is not None:
            place = staff.entry_place(self.world, boat)
            if place is not None:
                boat.state.course = boat.state.ordered_course = place[2]
        else:
            place = self.safe_place(boat)
        if place is not None:
            from .events import Relocated
            st, sys = boat.state, boat.sys
            why = "ships" if fresh or not self._alone(boat, st.x, st.y) else "shoal"
            lifted, depth = sys.on_bottom, self._depth(boat, *place[:2])
            dx, dy = place[0] - st.x, place[1] - st.y
            st.x, st.y = place[:2]
            if lifted or sys.settle:            # botten han låg på, eller var på väg till, är inte den här
                sys.on_bottom = sys.bottom_contact = sys.settle = False
                if depth is not None:
                    st.depth, st.ordered_depth = depth, math.floor(depth)
            game = self.games[n]
            game.bus.publish(Relocated(game.now, dx, dy, why, lifted))     # starpom förde den dit: besticket följer med
        # båtarnas ordning i världen är spelens
        at = sum(1 for k in range(n) if k not in self.resting)
        self.world.boats.insert(at, boat)
        if not fresh:                       # kaptenen kom tillbaka: sonar lyssnar på nytt (P1, `SonarRoom._entry_check`)
            self.world.mission.setdefault("woke_t", {})[boat.id] = self.world.time
            self._drop_stale(self.games[n])
            for sp in self.world.spawners:      # staben: gäller uppdraget än (L8, `vilan.py`)? Starpom säger det när han lämnar över
                if hasattr(sp, "woken") and (word := sp.woken(self.world, boat)) is not None:
                    from .stations.passage import PassageStation
                    self.games[n].station(PassageStation).back(word)
        if fresh:
            from .events import Boarded, PositionReported, TelegramReceived
            game = self.games[n]
            self.world.mission.setdefault("boarded_t", {})[boat.id] = self.world.time     # patrullen räknas härifrån
            if (staff := next((sp for sp in self.world.spawners if hasattr(sp, "brief")), None)) is not None:
                game.scenario = staff.brief(self.world, game.scenario)      # ordern efter läget nu (epoken, 7.8)
                game.secret_order = game.scenario.secret_order
                for mark in staff.marks(self.world):        # kartan också: märkena är från när havet började (K1)
                    game.bus.publish(PositionReported(game.now, *mark, "order"))
                # läget och de andra båtarna enligt ordern, till världskartan (V3)
                game.bus.publish(TelegramReceived(game.now, "", "order", 0, staff.order_word(self.world, boat)))
            for sp in self.world.spawners:
                if hasattr(sp, "boarded"):          # staben (`campaign.WorldTheatre`): det samlade är gammalt
                    sp.boarded(self.world, boat)
            game.bus.publish(Boarded(game.now))

    @staticmethod
    def _drop_stale(game: Game) -> None:
        """Det besättningen skulle ha sagt när båten gick till vila: bäringar, pingar, lösningar, kvitton och råd är timmar gamla och sägs inte. Det som sägs
        en gång (telegrammen, bandet är klart, "det kan vara en av våra") väntar kvar. Ett råd som släpps nådde aldrig kaptenen."""
        advice: list[Report] = []

        def stale(r: Report) -> bool:
            if game.now - r.t_due <= STALE_S:
                return False
            if r.kind == "suggest":
                advice.append(r)
            return r.kind == "suggest" or r.type.endswith(".ack") or (r.kind == "ack" or r.type.startswith(STALE_WORDS)) and not r.type.startswith(STILL_TRUE)
        game.queue.drop(stale)
        for r in advice:
            game._put_back(r)

    def renew(self, n: int, boat: OwnShip, make: Callable[[], Game], idle: bool = False) -> Game:
        """Båt n är slut (`retire`, också den som en frånvarande kapten övergett, 7.10), eller ligger kvar förtöjd vid
        kajen utan sin kapten (7.6, `server/omrade.py`, `Area._reclaim`) och har inget att förlora: en ny, ledig båt `boat` på dess plats, som väntar i vila tills någon tar den
        (M5.4, rättat: ett område har 8 båtar i havet samtidigt, inte 8 under havets livstid). `make` skapar dess spel
        (`Game(…, sea=self)`), som tar platsen n. Den gamla båten och dess spel är borta; dess utfall står kvar i
        `World.boat_outcomes` under sitt id, så den nya båten behöver ett eget. `idle`: båten på platsen är ledig, ingen har
        haft den (servern vet det), och en båt som kommer från ett annat område (7.7) får platsen."""
        old = self.games[n]
        if not old.over and old.boat.sys.moored:
            self.rest(n)
        elif n not in self.resting or not old.over and not idle:
            raise ValueError("bara en båt som är slut eller förtöjd kan ersättas")
        if any(b.id == boat.id for b in self.world.all_boats) or boat.id in self.world.boat_outcomes:
            raise ValueError(f"båten {boat.id} finns redan")
        i = next(i for i, b in enumerate(self.world.resting) if b is old.boat)
        self.world.resting[i] = boat
        self._renew = (n, boat)
        try:
            game = make()
        finally:
            self._renew = None
        self._wanted[n] = 0
        self._delivered[n] = []
        return game

    def extend(self, boat: OwnShip, make: Callable[[], Game]) -> Game:
        """En plats till, sist, medan havet går (medbåtarnas, M10.2): båten `boat` väntar i vila tills någon tar den, som efter
        `renew`. Platserna blir aldrig färre: en båt som är slut ersätts med `renew`."""
        if any(b.id == boat.id for b in self.world.all_boats) or boat.id in self.world.boat_outcomes:
            raise ValueError(f"båten {boat.id} finns redan")
        n = len(self.games)
        self._renew = (n, boat)
        try:
            game = make()
        finally:
            self._renew = None
        self.world.resting.append(boat)
        self.resting = (*self.resting, n)
        self._wanted[n] = 0
        self._delivered[n] = []
        return game

    def boat_for(self, n: int) -> OwnShip:
        """Båten åt spelet som tar plats n (`Game.__init__`)."""
        if self._renew is not None and self._renew[0] == n:
            return self._renew[1]
        return self.world.boats[n]

    @property
    def renewing(self) -> bool:
        return self._renew is not None

    def _alone(self, boat, x: float, y: float) -> bool:
        """Inget fientligt fartyg och ingen annan båt nära."""
        w = self.world
        if any(distance(x, y, v.state.x, v.state.y) < RETURN_CLEAR_NM for v in w.enemy_ships if not v.sunk):
            return False
        if any(b is not boat and not b.sunk and not b.sys.moored and distance(x, y, b.state.x, b.state.y) < RETURN_CLEAR_NM
               for b in w.boats):
            return False
        return True

    @staticmethod
    def _waterlogged(boat) -> bool:
        """Läckvatten ombord (eller en läcka öppen): båten går inte att hålla svävande utan fart, bara botten bär den."""
        return boat.sys.flooding > CONTROL_LOST_T or boat.sys.leak_rate > 0

    def _really_lying(self, boat) -> None:
        """En äldre sparfil: en väckning före rättelsen lämnade båten svävande men räknad som på botten. Den har lättat. En båt
        med läckvatten får vara: den sjönk om inget bar den."""
        st, sys, sb = boat.state, boat.sys, self.world.env.seabed
        if sys.on_bottom and sb is not None and not self._waterlogged(boat) and \
                keel_clearance(sb, st.x, st.y, st.course, st.depth) > CLEAR_M:
            sys.on_bottom = sys.bottom_contact = sys.settle = False

    def _depth(self, boat, x: float, y: float) -> float | None:
        """Djupet båten har på platsen, fri från botten, eller None: det går inte. Djupet är det den har; ligger den på
        botten (eller är på väg dit) lättar den, och får gå grundare där vattnet är det."""
        st, sb, ice = boat.state, self.world.env.seabed, self.world.env.ice
        lying = boat.sys.on_bottom or boat.sys.settle
        depth, room = st.depth, math.inf if sb is None else sb.depth_at(x, y) - RETURN_KEEL_M
        if lying:
            depth = min(depth, room)
            least = min(st.depth, RETURN_LIFTED_M)
            if ice is not None:
                least = max(least, ceiling(ice, x, y, st.course) + RETURN_ICE_M)
            return depth if depth >= least else None
        return depth if depth <= room else None

    def safe_place(self, boat) -> tuple[float, float] | None:
        """Den närmaste säkra platsen (None: där båten ligger går bra, eller ingen finns inom sökningen)."""
        x0, y0 = boat.state.x, boat.state.y
        lying = boat.sys.on_bottom or boat.sys.settle
        if lying and self._waterlogged(boat):
            return None                 # för tung för att lätta: kvar på botten, också bredvid ett fartyg
        if self._alone(boat, x0, y0) and (lying or self._depth(boat, x0, y0) is not None):
            return None                 # på botten, eller på väg dit: där ligger den bra
        for r in range(1, RETURN_SEARCH_NM + 1):
            for i in range(RETURN_BEARINGS):
                a = math.radians(i * 360 / RETURN_BEARINGS)
                x, y = x0 + r * math.sin(a), y0 + r * math.cos(a)
                if self._alone(boat, x, y) and self._depth(boat, x, y) is not None:
                    return x, y
        return None


def open_room(key: str, seed: int, truth_log: TruthLog | None = None) -> list[Game]:
    """Ett rum för flera spelare (`sim.scenario.ROOMS`): havet och ett `Game` per båt, i båtarnas ordning."""
    import random

    from .game import Game
    from .scenario import build_room
    scenarios = build_room(key, random.Random(seed))
    sea = Sea(scenarios[0].world, truth_log)
    return [Game(sc, seed=seed, truth_log=truth_log, sea=sea) for sc in scenarios]
