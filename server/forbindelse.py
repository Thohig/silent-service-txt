"""Förbindelsen med en klient: numrerade sändningar, order som kommer för sent, kvittenser och livstecknet (MV1).

En order som fastnat i en död förbindelse kan komma fram när nätet är tillbaka, minuter efter att kaptenen skrev den,
också `eld`. Lobbyn (`server/app.py`) avgör det med sin egen klocka och litar aldrig på klientens:

- Varje sändning efter att klienten gått in har ett nummer (`nr`), och lobbyn minns när den gick.
- Klienten skickar i ordern numret på den senaste sändning den fått (`sedd`) och ett eget löpnummer (`lop`). Har det
  gått mer än `LATE_S` sedan den äldsta sändning den inte sett gick ut är ordern för gammal och kastas. En order efter
  en lång tystnad från servern är alltså inte gammal, och ett nät med 2–3 s åt varje håll är långt från gränsen.
- Den första sändningen bär förbindelsens namn (`forb`). Klienten som går in igen skickar det (`ersatter`), och en order
  som sedan kommer på den gamla förbindelsen kastas. Bara samma kapten kan ersätta en förbindelse.
- De verkställda ordernas löpnummer står i nästa sändning (`kvitto`), och de kastade orderna också (`kastade`,
  `[[lop, order, sekunder sedan den kastades], …]`), tills klienten visat att den fått det, på en ny förbindelse om den gamla
  dog. Klienten visar det genast med ett eget meddelande (`{"op": "sedd", "sedd": nr}`, `seen_text`), annars sades det
  igen efter varje omladdning av sidan.
- Den som inte hört något på `LIFE_S` får ett livstecken: en sändning med bara `nr`. I världen betyder det att havet
  lever, inte bara lobbyn: det skickas inte när områdets process varit tyst (`Link.alive`, `omrade.AreaProcess.alive`).
- På väg till ett annat hav har klienten inte gått in än, och inget är numrerat: då är livstecknet `VOYAGE_LIFE` (`Link.voyage`),
  också medan havet öppnas. `liv` i beskedet om resan säger klienten att det kommer.
- En order kan också bli liggande i röret till ett områdes process som hänger. Lobbyn skickar med när den tog emot
  ordern, och området kastar den efter `LATE_S` på samma sätt (`omrade.Area.message`, ramen `s`, `Links.drop`).

Allt ligger bredvid `hello` och `push` i meddelandet, och en kastad order når aldrig rummet: varken spelet, journalen
eller sparfilen vet av det här. Saknar ordern fälten (en sida laddad före MV1, `remote.PushGame`, botarna) gäller den
alltid, och de som inte känner fälten i sändningarna bryr sig inte om dem.
"""
from __future__ import annotations

import json
import secrets
import time
from collections import deque
from collections.abc import Callable

LATE_S = 10.0                  # så länge efter den äldsta sändning klienten inte sett gäller en order
LIFE_S = 10.0                  # så länge är servern högst tyst (klientens LIV_S)
VOYAGE_LIFE = '{"liv": true}'  # livstecknet under en överfart; en klient som inte känner det gör inget av det
LIFE_CHECK_S = 0.5             # så ofta ser lobbyn efter (kvittenser utan sändning går då också)
DROPPED_KEPT = 10              # kastade order som väntar på att en kapten ska få veta det
DROPPED_KEPT_S = 600.0         # … och så länge


def order_fields(msg) -> tuple[int | None, int | None]:
    """(`sedd`, `lop`) i en order som `sim.net.order_text` redan godtagit; None för det som saknas eller inte är ett tal."""
    d = json.loads(msg)
    return tuple(v if type(v := d.get(k)) is int and v >= 0 else None for k in ("sedd", "lop"))     # type: ignore[return-value]


SEEN_OP = "sedd"               # klientens kvittens av de kastade orderna


def seen_text(msg) -> int | None:
    """Numret i klientens kvittens (`{"op": "sedd", "sedd": 12}`), eller None: ett annat meddelande."""
    if len(msg) > 64:
        return None
    try:
        d = json.loads(msg)
    except (ValueError, RecursionError):
        return None
    if not isinstance(d, dict) or d.get("op") != SEEN_OP:
        return None
    nr = d.get("sedd")
    return nr if type(nr) is int and nr >= 0 else None


def seen_end(msg) -> bool:
    """Säger klientens kvittens också att kaptenen läst slutet till sista bladet (`{"op": "sedd", "sedd": 12, "slut": true}`, SF1)?
    En äldre server läser den som en vanlig kvittens."""
    return seen_text(msg) is not None and json.loads(msg).get("slut") is True


class Dropped:
    """En kastad order, och i vilken sändning på vilken förbindelse kaptenen fick veta det."""

    __slots__ = ("t", "lop", "text", "told")

    def __init__(self, t: float, lop: int | None, text: str) -> None:
        self.t, self.lop, self.text = t, lop, text
        self.told: dict[str, int] = {}


class Link:
    """En anslutning som gått in. `captain`: platsens nyckel (ett rum) eller spelarens (världen)."""

    def __init__(self, links: Links, captain: str) -> None:
        self.links, self.captain = links, captain
        self.id = secrets.token_hex(8)
        self.replaced = False
        self.alive: Callable[[], bool] = lambda: True      # går havet? (världen: hörs områdets process?)
        self.voyage = False                     # båten är på väg till ett annat hav (7.7), och klienten har inte gått in
        self.busy = False                       # ett livstecken är på väg ut
        self.nr = 0
        self.last_t = links.clock()             # när något senast gick ut
        self._sent: deque[tuple[int, float]] = deque()      # de senaste `LATE_S`: (nummer, när den gått ut)
        self._old = 0                           # det högsta numret som gick ut för mer än `LATE_S` sedan
        self._done: list[int] = []

    def wrap(self, text: str = "{}") -> str:
        """Nästa sändning, numrerad: `text` (ett JSON-objekt) med det kaptenen ska veta framför."""
        self.nr += 1
        head: dict = {"nr": self.nr}
        if self.nr == 1:
            head["forb"] = self.id
        if self._done:
            head["kvitto"], self._done = self._done, []
        if self.nr > 1 and (news := self._news()):          # inte i hälsningen: klienten har ingen skärm än
            head["kastade"] = [[d.lop, d.text, round(self.links.clock() - d.t)] for d in news]
            for d in news:
                d.told[self.id] = self.nr
        rest = text[1:].lstrip()
        return json.dumps(head, ensure_ascii=False)[:-1] + ("" if rest == "}" else ", ") + rest

    def sent(self, nr: int) -> None:
        """Sändningen `nr` har gått ut."""
        self.last_t = self.links.clock()
        self._sent.append((nr, self.last_t))
        self._age(self.last_t)                  # listan har aldrig mer än `LATE_S` sekunders sändningar

    def _age(self, now: float) -> None:
        while self._sent and now - self._sent[0][1] > LATE_S:
            self._old = max(self._old, self._sent.popleft()[0])

    def _news(self) -> list[Dropped]:
        return [] if self.replaced else [d for d in self.links.dropped.get(self.captain, ()) if self.id not in d.told]

    def takes(self, sedd: int | None, lop: int | None, text: str) -> bool:
        """Gäller ordern? Annars är den kastad, och kaptenen får veta det i nästa sändning."""
        now = self.links.clock()
        if sedd is not None:
            self.links.heard(self, sedd)
            self._age(now)
        if not self.replaced and (sedd is None or sedd >= self._old):
            return True
        self.links.drop(self.captain, lop, text)
        return False

    def done(self, lop: int | None) -> None:
        """Ordern med löpnumret är verkställd."""
        if lop is not None:
            self._done.append(lop)

    @property
    def due(self) -> bool:
        """Något ska sägas nu utan att vänta på havet: en kvittens, en kastad order eller livstecknet."""
        if self.nr == 0:
            return self.voyage and not self.busy and self.links.clock() - self.last_t >= LIFE_S
        return not self.busy and bool(
            self._done or self._news() or (self.links.clock() - self.last_t >= LIFE_S and self.alive()))


class Links:
    """Förbindelserna i lobbyn, och de kastade orderna per kapten."""

    def __init__(self, clock=time.monotonic) -> None:
        self.clock = clock
        self.open: dict[object, Link] = {}              # websocketen → förbindelsen
        self.dropped: dict[str, list[Dropped]] = {}

    def enter(self, ws, captain: str) -> Link:
        link = self.open[ws] = Link(self, captain)
        return link

    def leave(self, ws) -> None:
        self.open.pop(ws, None)

    def replace(self, id, captain: str) -> None:
        """Klienten har lämnat förbindelsen `id` för en ny: det som ännu kommer på den gäller inte."""
        for link in self.open.values():
            if link.id == id and link.captain == captain:
                link.replaced = True

    def drop(self, captain: str, lop: int | None, text: str) -> None:
        """Ordern gavs inte: kaptenen får veta det i nästa sändning, på den förbindelse han då har."""
        kept = self.dropped.setdefault(captain, [])
        kept.append(Dropped(self.clock(), lop, text))
        del kept[:-DROPPED_KEPT]

    def heard(self, link: Link, sedd: int) -> None:
        """Klienten har fått sändningen `sedd`: det som sades till och med den är sagt."""
        kept = self.dropped.get(link.captain)
        if kept is None:
            return
        kept[:] = [d for d in kept if d.told.get(link.id, sedd + 1) > sedd]
        if not kept:
            del self.dropped[link.captain]

    def tend(self) -> None:
        """Glöm de kastade orderna som ingen kapten kommit tillbaka för."""
        now = self.clock()
        for k, kept in list(self.dropped.items()):
            kept[:] = [d for d in kept if now - d.t < DROPPED_KEPT_S]
            if not kept:
                del self.dropped[k]
