"""Profilering: var simuleringens tid går, i millisekunder per spelsekund och båt för varje del.

Kör ett scenario (eller världspatrullen med N båtar i samma hav, som `varld_last.py`) en given speltid med ett fast
frö och ja-boten (ja 20 s efter varje förslag; i världen byter varje båt också kurs var 30:e spelminut). Vyerna
byggs och packas som servern gör för en spelare (`GameHost.views()`, sjökortets, sonarns och profilens delar som
nummer, `wire.dumps`) var `vyer`:e spelsekund (2,5: fyra i väggsekunden i tid 10, `net.VIEW_GAP_S`), och spelet
sparas (`Game.to_state`, JSON) var `spara`:e spelsekund (300: områdets process sparar var 5:e spelminut).

Mätningen sker utifrån: verktyget omsluter metoder och funktioner i `sim/` (inget i `sim/` ändras) och räknar
**egen tid** per del, så att delarna summerar till hela tiden: en del som anropar en annan omsluten del räknas utan
den (sonarstationen utan kunskapen den publicerar till, världens tick utan AI:erna). Delarna:

  värld: …     världens tick (`World.tick`): "rörelser m.m." är det som blir kvar i själva ticket (fartygen
               flyttas, strömmen, utfallet); vädret, isen, botten, kollisioner, egen ubåt, vapnen, lotsen, och
               varje AI och spawner per klass
  station: …   varje stations `update` per klass (sensorerna läser världen härifrån)
  kunskap      `Knowledge`s händelser på bussen; TMA (`tma.solve`, manöverprovet) för sig
  spelet       resten av båtens sekund (`Game._after_world`: kön, leveransen, fraserna, bussen)
  vy: …        `Game._build_*` (översikt, sjökort, sonar, profil, systemtavla), `GameHost.views` i övrigt,
               packningen och JSON
  spara        `Game.to_state` och JSON
  ordern       `Game.command` (botens ja och kurser)
  bot, övrigt  det som inte är omslutet (boten, slingan)

Sedan en andra körning med cProfile (samma frö, samma spel) och de 25 dyraste funktionerna, kumulativt och eget.
cProfile gör allt långsammare och mest det med många små anrop, så tabellen överst är från körningen utan.

    uv run python kalibrering/profil.py --scenario konvoj-kort [--minuter M] [--frö 1] [--vyer 2.5] [--spara 300]
    uv run python kalibrering/profil.py --varld 8 --minuter 120
    flaggor: --utan-cprofile (bara tabellen), --topp N (funktioner i listorna, 25), --json fil (tabellen som JSON)

Utan `--minuter`: scenariot till slutet (högst 4 h). Ett scenario med uppvärmning räknar den med (spelsekunderna och
tiden), som i ett riktigt spel.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import cProfile
import functools
import importlib
import inspect
import io
import json
import pkgutil
import pstats
import random
import sys
import time

_clock = time.perf_counter
_totals: dict[str, float] = {}
_calls: dict[str, int] = {}
_stack: list[list] = []          # [etikett, start, barnens tid]
_wrapped: dict = {}             # (id(ägaren), namn) -> (ägaren, namn, originalet)


def _timed(label: str, fn):
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        frame = [label, _clock(), 0.0]
        _stack.append(frame)
        try:
            return fn(*a, **kw)
        finally:
            _stack.pop()
            el = _clock() - frame[1]
            _totals[label] = _totals.get(label, 0.0) + el - frame[2]
            _calls[label] = _calls.get(label, 0) + 1
            if _stack:
                _stack[-1][2] += el
    wrapper._profil = True
    return wrapper


def wrap(owner, name: str, label: str) -> None:
    """Omslut `owner.name` (en klass eller en modul) en gång."""
    fn = owner.__dict__.get(name) if isinstance(owner, type) else getattr(owner, name, None)
    if fn is None or getattr(fn, "_profil", False) or (id(owner), name) in _wrapped:
        return
    if isinstance(fn, (staticmethod, classmethod)):
        return
    _wrapped[(id(owner), name)] = (owner, name, fn)
    setattr(owner, name, _timed(label, fn))


def unwrap() -> None:
    """Tillbaka till originalen (cProfile-körningen mäter spelet utan omslutningarna)."""
    for owner, name, fn in _wrapped.values():
        setattr(owner, name, fn)
    _wrapped.clear()


def instrument() -> None:
    """Omslut delarna. Före spelen skapas, så att bussens prenumerationer binder de omslutna metoderna."""
    import sim
    import sim.world as world
    from sim.game import Game
    from sim.knowledge import Knowledge
    from sim.ownship import OwnShip
    from sim.remote import GameHost
    from sim.stations.base import Station
    from sim import tma, wire
    from sim.environment import Environment

    for mod in pkgutil.walk_packages(sim.__path__, "sim."):
        importlib.import_module(mod.name)

    wrap(world.World, "tick", "värld: rörelser m.m.")
    for fn, label in (("ice_contact", "värld: isen"), ("ice_sounds", "värld: isen"),
                      ("bottom_contact", "värld: botten"), ("ship_contact", "värld: kollisioner"),
                      ("step_weapons", "värld: vapnen"), ("steer_clear", "värld: lotsen")):
        wrap(world, fn, label)
    wrap(world.World, "_check_outcome", "värld: utfallet och målen")
    wrap(OwnShip, "update", "värld: egen ubåt")
    wrap(Environment, "current_at", "värld: strömmen")
    # AI:er, spawners och vädret: varje klass i sim/ med en egen `step` (inte fartygens rörelse, `entities`/`ownship`)
    for name, mod in list(sys.modules.items()):
        if not name.startswith("sim.") or name in ("sim.entities", "sim.ownship", "sim.world", "sim.ship", "sim.sea"):
            continue
        for cls in list(vars(mod).values()):
            if isinstance(cls, type) and cls.__module__ == name and "step" in cls.__dict__ \
                    and inspect.isfunction(cls.__dict__["step"]) and not issubclass(cls, Station):
                kind = "vädret" if name == "sim.weather" else "AI/spawner"
                wrap(cls, "step", f"värld: {kind} {cls.__name__}")
    # stationerna, per klass
    def subclasses(c):
        for s in c.__subclasses__():
            yield s
            yield from subclasses(s)
    for cls in subclasses(Station):
        if "update" in cls.__dict__:
            wrap(cls, "update", f"station: {cls.__name__}")
    # kunskapen och TMA
    for name, fn in list(vars(Knowledge).items()):
        if inspect.isfunction(fn) and (name.startswith("_on_") or name in ("on_bearing", "resolve", "_settled")):
            wrap(Knowledge, name, "kunskap")
    # TMA: också där modulerna importerat funktionerna med namn (plottet, kunskapen)
    originals = {name: getattr(tma, name) for name in ("solve", "maneuver_statistic")}
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").startswith("sim."):
            for name, fn in originals.items():
                if mod.__dict__.get(name) is fn:
                    wrap(mod, name, "kunskap: TMA")
    # spelet och vyerna
    wrap(Game, "_after_world", "spelet (kö, leverans, fraser)")
    for v in ("overview", "chart", "sonar", "profile", "systems"):
        wrap(Game, f"_build_{v}", f"vy: {v}")
    wrap(GameHost, "views", "vy: övrigt (GameHost.views)")
    wrap(wire, "dumps", "vy: packa och JSON")
    from sim.remote import ChartItems, ProfileItems, SonarItems
    for cls in (ChartItems, SonarItems, ProfileItems):
        wrap(cls, "pack", "vy: packa och JSON")
    wrap(Game, "command", "ordern")
    wrap(Game, "to_state", "spara")


def build(args: dict):
    from sim.game import Game
    from sim.scenario import build_scenario
    seed = args["frö"]
    if args["varld"]:
        from sim.scenario.varld import world_patrol_room
        from sim.sea import Sea
        scs = world_patrol_room(random.Random(seed), boats=args["varld"])
        sea = Sea(scs[0].world)
        return [Game(sc, seed=seed, sea=sea) for sc in scs]
    return [Game(build_scenario(args["scenario"], random.Random(seed)), seed=seed)]


def play(args: dict) -> tuple[list, float]:
    """Spelet med boten, vyerna och sparandet. Ger spelen och väggtiden."""
    from sim import wire
    from sim.events import ReportDelivered
    from sim.remote import ChartItems, GameHost, ProfileItems, SonarItems
    t0 = _clock()
    games = build(args)
    hosts = [GameHost(g) for g in games]
    packs = [(ChartItems(), SonarItems(), ProfileItems()) for _ in games]
    due: list[list[int]] = [[] for _ in games]
    for k, g in enumerate(games):
        def on(e, k=k, g=g):
            if e.report.kind == "suggest":
                due[k].append(g.now + 20)
        g.bus.subscribe(ReportDelivered, on)
    start = games[0].now
    limit = start + int(args["minuter"] * 60) if args["minuter"] else 4 * 3600
    next_view = float(start)
    next_save = start + args["spara"]
    world = len(games) > 1
    while not all(g.over for g in games) and games[0].now < limit:
        for k, g in enumerate(games):
            if g.over:
                continue
            g.tick()
            if due[k] and g.now >= due[k][0]:
                due[k].pop(0)
                if g.active_suggestion():
                    g.command("ja")
            if world and g.now % 1800 == 900:
                g.command(f"kurs {(90 * (g.now // 1800) + 45 * k) % 360:03d}")
        now = max(g.now for g in games)
        if args["vyer"] and now >= next_view:
            next_view += args["vyer"]
            for g, h, (items, sonar, profile) in zip(games, hosts, packs):
                if g.over:
                    continue
                views = h.views()
                views["chart"] = items.pack(views["chart"])
                views["sonar"] = sonar.pack(views["sonar"])
                views["profile"] = profile.pack(views["profile"])
                wire.dumps({"push": {"ev": h.drain(), "s": h.state(), "views": views}})
        if args["spara"] and now >= next_save:
            next_save += args["spara"]
            json.dumps(games[0].to_state(), allow_nan=False)     # hela havet (Sea) en gång
    return games, _clock() - t0


def table(games: list, wall: float) -> dict:
    sec = max(1, max(g.now for g in games))
    boats = len(games)
    rows = dict(_totals)
    rows["bot, övrigt"] = max(0.0, wall - sum(_totals.values()))
    per = {k: 1000 * v / sec / boats for k, v in rows.items()}
    return {"spelsekunder": sec, "båtar": boats, "vägg_s": round(wall, 1),
            "ms_per_spelsekund_och_båt": round(1000 * wall / sec / boats, 3),
            "delar": {k: round(v, 4) for k, v in sorted(per.items(), key=lambda kv: -kv[1])},
            "anrop": dict(_calls),
            "utfall": [(g.world.boat_outcome(g.boat.id) or {}).get("outcome") for g in games]}


def print_table(t: dict) -> None:
    print(f"{t['båtar']} båt(ar), {t['spelsekunder']} spelsekunder, {t['vägg_s']} s: "
          f"{t['ms_per_spelsekund_och_båt']:.3f} ms per spelsekund och båt; utfall {t['utfall']}")
    total = t["ms_per_spelsekund_och_båt"]
    groups: dict[str, float] = {}
    for k, v in t["delar"].items():
        g = k.split(":")[0] if ":" in k else k
        groups[g] = groups.get(g, 0.0) + v
    print("  " + ", ".join(f"{g} {v:.3f}" for g, v in sorted(groups.items(), key=lambda kv: -kv[1])))
    print(f"  {'del':48} {'ms/s/båt':>9} {'andel':>6}")
    for k, v in t["delar"].items():
        if v >= 0.0005:
            print(f"  {k:48} {v:9.3f} {100 * v / total:5.1f}%")


def parse(argv: list[str]) -> dict:
    def opt(name, default, cast):
        return cast(argv[argv.index(name) + 1]) if name in argv else default
    a = {"scenario": opt("--scenario", None, str), "varld": opt("--varld", 0, int),
         "minuter": opt("--minuter", 0.0, float), "frö": opt("--frö", 1, int),
         "vyer": opt("--vyer", 2.5, float), "spara": opt("--spara", 300, int),
         "topp": opt("--topp", 25, int), "json": opt("--json", None, str),
         "cprofile": "--utan-cprofile" not in argv}
    if not a["scenario"] and not a["varld"]:
        raise SystemExit(__doc__)
    return a


def main() -> int:
    args = parse(sys.argv[1:])
    instrument()
    games, wall = play(args)
    t = table(games, wall)
    name = f"karibien × {args['varld']}" if args["varld"] else args["scenario"]
    print(f"== {name}, frö {args['frö']}, vyer var {args['vyer']} s, spara var {args['spara']} s")
    print_table(t)
    if args["json"]:
        _Path(args["json"]).write_text(json.dumps({"namn": name, **t}, ensure_ascii=False, indent=1))
    if args["cprofile"]:
        unwrap()
        prof = cProfile.Profile()
        prof.enable()
        play(args)
        prof.disable()
        for key, title in (("cumulative", "kumulativt"), ("tottime", "eget")):
            s = io.StringIO()
            pstats.Stats(prof, stream=s).strip_dirs().sort_stats(key).print_stats(args["topp"])
            lines = s.getvalue().splitlines()
            head = next((i for i, l in enumerate(lines) if l.lstrip().startswith("ncalls")), 0)
            print(f"\n-- cProfile, {title} (de {args['topp']} dyraste)")
            print("\n".join(lines[head:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
