"""Spelarna vars plats i världen gått till en annan kapten (7.10, kaptenens beslut 2026-12-21).

Är ett hav fullt får den som vill in platsen vars kapten varit borta längst, om det är minst `omrade.ABANDONED_S`
(`Area._reclaim`). Den som förlorat platsen får veta det nästa gång han går in någonstans i världen: lobbyn svarar med
beskedet i stället för att släppa in honom (`app.LostPlace`), klienten visar det i menyn, och staben ger honom en ny båt när han går in. Har han en
levande båt då är beskedet gammalt och stryks (`app.Server._lost_place`).

Områdets process säger till med en ram (`t`), när den sparat havet utan hans båt, och stryker honom ur sin fil när lobbyn
kvitterat. Varje besked har ett eget nummer: det som skickas en gång till (processen stängde före kvittensen) känns igen
(`done`), så att ingen får det två gånger och tror att hans nya båt är borta. Filen, `<datamapp>/overgivna.json` (0600), överlever en omstart, och lobbyn är dess enda skrivare. Spelaren står bara
som nyckelns SHA-256 (`spelare.owner`), och stryks när han fått beskedet. Patrullen dag för dag (LB4) ligger i en egen fil per besked
(`berattelser.py`) och går med det: när det är läst, ersatt av ett nyare, gammalt eller faller bort.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import felplats
from .berattelser import Stories

FILE = "overgivna.json"
KEPT = 500                      # så många som inte kommit tillbaka, och så många nummer, minns lobbyn (de äldsta faller bort)


def valid(post) -> bool:
    return isinstance(post, dict) and all(isinstance(post.get(k), str) for k in ("id", "omrade", "bat"))


class Abandoned:
    def __init__(self, root: Path) -> None:
        self.path = Path(root) / FILE
        self.stories = Stories(self.path.parent)
        self.owed: dict[str, dict] = {}             # ägaren → {id, omrade, bat}, i den ordning platserna togs
        self.done: list[str] = []                   # numren på beskeden som lämnats
        try:
            raw = json.loads(self.path.read_text())
            if isinstance(raw, dict):
                owed, done = raw.get("vantar"), raw.get("klara")
                self.owed = {h: p for h, p in owed.items() if valid(p)} if isinstance(owed, dict) else {}
                self.done = [i for i in done if isinstance(i, str)] if isinstance(done, list) else []
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"{self.path}: {felplats.tell(e)}", file=sys.stderr)
            return                                  # filen finns men gick inte att läsa: rör inte berättelserna
        self.stories.sweep({p["id"] for p in self.owed.values()})

    def add(self, id: str, owner: str, area: str, boat: str, end: str | None = None, facit: dict | None = None,
            aboard: bool = False, days: str | None = None, world: str | None = None) -> bool:
        """Ägarens plats i området är en annans, eller båten slutade medan han var borta (`end`, `Area._lost_away`; `facit`: slutrapportens, SF1; `aboard`: han var
        ombord när den slutade, men läste inte klart; `days`: patrullen dag för dag, `berattelser.pack`; `world`: hela världen slutade, och varför, VS1). Sant när det står i filen: området får stryka honom ur sin."""
        if id in self.done:
            return True
        old = self.owed.pop(owner, None)
        if old is not None and old["id"] != id:
            self._finished(old["id"])
        if days is not None:
            self.stories.keep(id, days)             # före beskedet: dör lobbyn emellan städas filen när den startar
        self.owed[owner] = {"id": id, "omrade": area, "bat": boat, **({"slut": end} if end else {}), **({"varld": world} if world else {}), **({"ombord": True} if aboard else {}),
                            **({"facit": facit} if isinstance(facit, dict) else {})}
        for h in list(self.owed)[:-KEPT]:
            self.stories.drop(self.owed.pop(h)["id"])
        return self._saved()

    def of(self, owner: str) -> dict | None:
        """Platsen som ägaren förlorat och inte fått veta om."""
        return self.owed.get(owner)

    def told(self, owner: str, read: str | bool = True) -> None:
        """Beskedet är läst eller gammalt. read: numret på det han läst (`app.read_end`); är det som väntar ett annat ligger det kvar. True: vilket det än är."""
        post = self.owed.get(owner)
        if post is not None and (read is True or read == post["id"]):
            del self.owed[owner]
            self._finished(post["id"])
            self._saved()

    def days(self, id: str, sprak: str) -> list[dict] | None:
        """Patrullen dag för dag till beskedet, på spelarens språk, om det har någon."""
        return self.stories.read(id, sprak)

    def _finished(self, id: str) -> None:
        self.stories.drop(id)
        self.done = [*self.done, id][-KEPT:]

    def _saved(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                json.dump({"vantar": self.owed, "klara": self.done}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            return True
        except OSError as e:
            print(f"{self.path}: {felplats.tell(e)}", file=sys.stderr)
            return False
