"""Båtarna på väg mellan världens områden (7.7, `sim/overfart.py`): lobbyns fil och klocka.

En båt som lämnat ett område (utfallet `transferred`) packas av områdets process (`Area._departures`), står i områdets
sparfil tills lobbyn kvitterat, och kommer hit i en ram (`f`). Resan tar `trip_s` i verklig tid, ungefär en till två minuter:
kaptenen är i hytten så länge (klienten), eller borta. Sedan går båten in i nästa område när kaptenen är där: lobbyn
skickar packningen med `enter`, och områdets process kvitterar (`k`) när den sparat havet med båten. Är området fullt
(`w`) väntar båten vid kanten, och lobbyn försöker igen var `EDGE_RETRY_S`. Väntan har ingen övre gräns, så kaptenen
kan lämna båten i menyn, och staben ger honom en ny i ett annat hav (H2 och UT9, `drop`): båten på väg är spelarens båt, och han har bara en.

Båten försvinner aldrig och blir aldrig två: varje överfart har ett eget nummer. Den som skickas en gång till (lobbyn eller
processen dog före kvittensen) känns igen, av lobbyn här (`done`) och av området (`Area.arrived`).

Filen, `<datamapp>/overfarter.json` (0600), överlever en omstart. Lobbyn är dess enda skrivare. Spelaren står bara som
nyckelns SHA-256 (`spelare.owner`), aldrig nyckeln eller adressen.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

from sim.overfart import AREA, PASS_AREAS, leg, past, trip_lines

from . import felplats

FILE = "overfarter.json"
TRIP_BASE_S = 60.0              # hytten under överfarten: så länge …
TRIP_PER_DAY_S = 5.0            # … och så mycket till per dygn i spelets tid …
TRIP_MAX_S = 120.0              # … högst två minuter (kaptenens beslut 2026-12-20)
EDGE_RETRY_S = 10.0             # fullt område: så ofta försöker lobbyn igen
DONE_KEPT = 500                 # så många avslutade överfarters nummer minns lobbyn


def trip_s(hours: float) -> float:
    """Resan i verklig tid för `hours` timmar i spelets."""
    return min(TRIP_MAX_S, TRIP_BASE_S + TRIP_PER_DAY_S * hours / 24.0)


def valid(post) -> bool:
    """Har en överfart från områdets process (eller ur filen) rätt form?"""
    if not isinstance(post, dict) or not all(isinstance(post.get(k), str) for k in ("id", "owner")):
        return False
    bag = post.get("bag")
    if isinstance(bag, dict) and bag.get("to") in PASS_AREAS and leg(bag.get("from"), bag.get("final")) is None:
        return False
    return isinstance(bag, dict) and leg(bag.get("from"), bag.get("to")) is not None and \
        isinstance(bag.get("hours"), (int, float)) and isinstance(bag.get("name"), str) and \
        isinstance(bag.get("moved", 0), (int, float))


class Crossings:
    def __init__(self, root: Path, clock=time.time) -> None:
        self.path = Path(root) / FILE
        self.clock = clock
        self.posts: dict[str, dict] = {}            # numret → {id, owner, bag, left, due, full}, i den ordning de gick
        self.done: list[str] = []                   # numren på de som kommit fram
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            print(f"{self.path}: {felplats.tell(e)}: inga överfarter", file=sys.stderr)
            return
        if not isinstance(raw, dict):
            return
        for p in raw.get("overfarter") or []:
            if valid(p) and all(isinstance(p.get(k), (int, float)) for k in ("left", "due")):
                self.posts[p["id"]] = p
        self.done = [i for i in raw.get("framme") or [] if isinstance(i, str)]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"overfarter": list(self.posts.values()), "framme": self.done}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def add(self, post: dict) -> bool:
        """En båt har lämnat ett område. Sant när den står i filen (eller redan har gjort det): området får kvittera.
        En fil som inte går att skriva: falskt, och området skickar den igen nästa gång det öppnas."""
        if not valid(post):
            print(f"{self.path}: en överfart med fel form", file=sys.stderr)
            return False
        if post["id"] in self.done:
            return True
        if post["id"] not in self.posts:
            now = self.clock()
            self.posts[post["id"]] = {"id": post["id"], "owner": post["owner"], "bag": post["bag"], "left": now,
                                      "due": now + trip_s(post["bag"]["hours"])}
        return self._saved()

    def arrived(self, id: str) -> None:
        """Båten är inne i nästa område, och havet med den är sparat."""
        if self.posts.pop(id, None) is not None:
            self.done = [*self.done, id][-DONE_KEPT:]
            self._saved()

    def drop(self, owner: str, area: str) -> None:
        """Ägaren har lämnat sin båt på väg till `area` för ett annat hav (H2): överfarten går inte in någonstans, och
        numret är använt."""
        gone = [i for i, p in self.posts.items() if p["owner"] == owner and p["bag"]["to"] == area]
        for i in gone:
            del self.posts[i]
        if gone:
            self.done = [*self.done, *gone][-DONE_KEPT:]
            self._saved()

    def __contains__(self, id: str) -> bool:
        """Har lobbyn överfarten, på väg eller framme?"""
        return id in self.posts or id in self.done

    def of(self, owner: str) -> list[dict]:
        """Ägarens överfarter."""
        return [p for p in self.posts.values() if p["owner"] == owner]

    def _saved(self) -> bool:
        try:
            self.save()
            return True
        except OSError as e:
            print(f"{self.path}: {felplats.tell(e)}", file=sys.stderr)
            return False

    def find(self, owner: str, area: str) -> dict | None:
        """Överfarten som gäller när ägaren vill in i `area`: till området, eller därifrån (båten han lämnade det med; inte
        om den väntar på en plats i ett fullt område: då är frågan om han lämnar den, `app.Server._elsewhere`)."""
        mine = [p for p in self.posts.values() if p["owner"] == owner]
        return next((p for p in mine if p["bag"]["to"] == area), None) or \
            next((p for p in mine if p["bag"]["from"] == area and not p.get("full")), None)

    def wait(self, post: dict, why: str) -> None:
        """Båten väntar vid kanten: starpom säger det i lägesrapporten. why: `overfart.AREA` eller `WORLD`."""
        full = why == AREA
        if post["bag"].get("waited") and bool(post.get("full")) == full:
            return
        post["bag"]["waited"], post["full"] = True, full
        if post["id"] in self.posts:
            self._saved()

    def past(self, post: dict) -> bool:
        """Passet båten är på väg till är fullt, eller spelas inte (minnet): starpom tar den igenom med dagens uträknade pass
        (`overfart.past`, V4), hela vägen till nästa hav. Samma nummer, så att det är samma båt; bara när passet säkert inte
        har tagit emot den. Falskt om det redan är gjort."""
        if post["bag"]["to"] not in PASS_AREAS:
            return False
        now = self.clock()
        post["bag"] = past(post["bag"])
        post["full"], post["left"] = False, now
        post["due"] = now + trip_s(post["bag"]["hours"]) / 2        # halva vägen är redan gjord
        self._saved()
        return True

    def freed(self, post: dict) -> None:
        """En plats har blivit ledig i det fulla området: båten är på väg dit som andra (märket `full` bort)."""
        if post.get("full"):
            post["full"] = False
            self._saved()

    def left_s(self, post: dict) -> float:
        return max(0.0, post["due"] - self.clock())

    def message(self, post: dict, waiting: str | None = None) -> str:
        """Det klienten får medan båten är på väg: inget om vad som hänt i passet, det säger starpom framme."""
        b = post["bag"]
        return json.dumps({"overfart": {
            "fran": b["from"], "till": b["to"], "bat": b["name"],
            # för en sida som laddades före V2 (samma PROTOCOL): den räknar resans dygn. Tas bort en utläggning senare
            "dygn": math.ceil(b["hours"] / 24.0),
            "resa_s": round(max(1.0, post["due"] - post["left"]), 1), "kvar_s": round(self.left_s(post), 1),
            **({"omplacerad": {"omrade": b["from"], "till": b["moved"]}} if b.get("moved") else {}),      # A4
            "vantar": waiting is not None, **({"lamnas": True} if waiting == AREA else {}), "liv": True, "rader": trip_lines(b, waiting)}}, ensure_ascii=False)
