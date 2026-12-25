"""Var i koden ett fel uppstod (ST2): felets sort och de sista anropen, till tjänstens logg och händelseloggen.

Bara platser i koden: fil, rad och funktion. Aldrig felets egen text, variablernas värden eller källraden: texten kan bära det en
kapten skrivit, en nyckel eller en adress (`int("…")` säger vad som stod där). Undantagen är två, som aldrig gör det:
systemets ord om en fil ("No space left on device", utan filens namn) och sparandets egna (`StateError`: en klass, ett fält eller
versionen), utan det som står inom citattecken eller <>.

`quiet()` lägger samma regel på det som annars skrivs utan att servern fångat det: Pythons egen spårning när processen dör, och
asyncios och websockets rader om en uppgift som kastat."""
from __future__ import annotations

import logging
import os
import re
import sys
import threading
import warnings
from collections import deque
from pathlib import Path

from sim.state import StateError

CALLS = 6                       # så många av de sista anropen
LINKS = 3                       # så många fel i en kedja (`raise … from e`)
ROOT = Path(__file__).resolve().parents[1]
_VALUE = re.compile(r"""['"].*['"]|<.*>""", re.DOTALL)      # så skriver `StateError` ett värde eller en nyckel (`!r`)
# … och ett namn ur filen, utan citattecken: det får stå bara om det är en klass eller konstant i koden (`sim.boats:Boat`)
_NAME = re.compile(r"^(?!sim(?:\.\w+)*:[\w.]+ |sparfilens version ).*?(?= (?:får inte läsas|finns inte|är |går inte att läsa))", re.DOTALL)


def _file(name: str) -> str:
    """Filen från repots rot (`server/omrade.py`), eller en annans mapp och namn (`asyncio/tasks.py`)."""
    try:
        return Path(name).resolve().relative_to(ROOT).as_posix() if ".venv" not in name else "/".join(Path(name).parts[-2:])
    except (ValueError, OSError, RuntimeError):         # RuntimeError: en ring av länkar
        return "/".join(Path(name).parts[-2:])


def calls(e: BaseException, n: int = CALLS) -> list[str]:
    """De sista `n` anropen, det innersta sist: `sim/net.py:512 Room.step`."""
    last: deque = deque(maxlen=n)
    tb = e.__traceback__
    while tb is not None:
        last.append((tb.tb_frame.f_code, tb.tb_lineno))
        tb = tb.tb_next
    return [f"{_file(code.co_filename)}:{line} {code.co_qualname}" for code, line in last]


def place(e: BaseException) -> str | None:
    """Raden där det kastades, eller None (ett fel som aldrig kastats)."""
    return next(iter(calls(e, 1)), None)


def kind(e: BaseException) -> str:
    """Felets sort, med orden som aldrig kan vara en spelares."""
    name = type(e).__name__
    if isinstance(e, OSError) and e.errno is not None:
        try:
            return f"{name}: {os.strerror(e.errno)}"
        except (ValueError, OverflowError, TypeError):
            return name
    if isinstance(e, StateError):
        return f"{name}: {' '.join(_NAME.sub('…', _VALUE.sub('…', str(e))).split())[:200]}"
    return name


def tell(e: BaseException) -> str:
    """En rad: sorten och de sista anropen, och samma sak för felet som orsakade det."""
    out, seen = [], set()
    x: BaseException | None = e
    while x is not None and id(x) not in seen and len(out) < LINKS:
        seen.add(id(x))
        out.append(kind(x) + (" i " + " > ".join(where) if (where := calls(x)) else ""))
        x = x.__cause__ or x.__context__            # också efter `from None`: det är platsen vi vill åt
    return "; efter ".join(out)


def _hook(kind_, e, tb) -> None:
    print(f"processen föll: {tell(e.with_traceback(tb))}", file=sys.stderr, flush=True)


def _thread_hook(args) -> None:
    if args.exc_value is not None and not isinstance(args.exc_value, SystemExit):
        print(f"en tråd föll: {tell(args.exc_value)}", file=sys.stderr, flush=True)


def _unraisable_hook(args) -> None:
    """Ett fel som Python inte kan kasta vidare (`__del__`, en svag referens): aldrig objektets `repr`."""
    if args.exc_value is not None:
        print(f"ett fel ingen tog emot: {tell(args.exc_value)}", file=sys.stderr, flush=True)


def _warning(message, category, filename, lineno, file=None, line=None) -> None:
    print(f"varning: {category.__name__} i {_file(filename)}:{lineno}", file=sys.stderr, flush=True)


class Quiet(logging.Handler):
    """Bibliotekens varningar (asyncio, websockets) med platsen och aldrig texten: den har uppgiftens och felets `repr`."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            e = record.exc_info[1] if record.exc_info else None
            where = tell(e) if e is not None else f"i {_file(record.pathname)}:{record.lineno} {record.funcName}"
            print(f"{record.name}: {record.levelname.lower()}: {where}", file=sys.stderr, flush=True)
        except Exception:
            pass


def quiet() -> None:
    """För en process som bara är servern: `server.app.run` och `server.omrade.main`. En gång räcker."""
    sys.excepthook, threading.excepthook, sys.unraisablehook = _hook, _thread_hook, _unraisable_hook
    warnings.showwarning = _warning
    root = logging.getLogger()
    if not any(isinstance(h, Quiet) for h in root.handlers):
        h = Quiet(logging.WARNING)
        root.addHandler(h)
