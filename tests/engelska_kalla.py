"""Den svenska texten som spelaren kan se, ur källan: underlaget för `tests/test_engelska.py`.

    uv run python tests/engelska_kalla.py              # det som saknar engelska, per fil
    uv run python tests/engelska_kalla.py fil [...]    # all text i filerna

Python läses med `ast`: varje sträng och f-sträng (värdena blir `{}`), utom kommentarer, undantagens texter, loggen
(`log`, `note`) och de svenska och ryska fraserna (de har egna engelska fraser, `sim/en/`). Klientens TypeScript läses
med en liten tolk för strängar och mallar.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RYSKA = re.compile(r"[а-яёА-ЯЁ]")
ORD = re.compile(r"[A-Za-zÅÄÖåäö]{2,}")
# anrop vars strängar aldrig når spelaren
TYSTA = {"log", "note", "print", "compile", "getLogger", "add_argument", "ArgumentParser", "rng_for", "_rng", "ru",
         "write", "warn", "strftime", "NewType", "getattr", "setattr", "hasattr", "TypeVar", "Random", "import_module"}
FRASBOCKER = re.compile(r"^(RU_)?(\w+_)?PHRASES$|^RU_\w+$|^PHRASES_\w+$")


def skelett(n: ast.AST) -> str | None:
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
    return None


def _namn(n: ast.AST) -> set[str]:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} | \
        {x.attr for x in ast.walk(n) if isinstance(x, ast.Attribute)}


def _frasernas(tree: ast.Module) -> set[int]:
    """Noderna i frasböckerna och i funktionerna som bara de använder."""
    funk = {f.name: f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
    tabeller = {t.id: a for a in tree.body if isinstance(a, (ast.Assign, ast.AnnAssign))
                for t in (a.targets if isinstance(a, ast.Assign) else [a.target]) if isinstance(t, ast.Name)}
    rotter = [a for n, a in tabeller.items() if FRASBOCKER.match(n)]
    rotter += [c for c in ast.walk(tree) if isinstance(c, ast.Call) and
               (getattr(c.func, "attr", None) or getattr(c.func, "id", "")) in ("register", "register_ru")
               and c.args and isinstance(c.args[0], ast.Dict)]
    med: set[str] = set()
    ko = list(rotter)
    while ko:
        for namn in _namn(ko.pop()):
            if namn in funk and namn not in med:
                med.add(namn)
                ko.append(funk[namn])
    # en hjälpfunktion som också används utanför fraserna hör till vyerna
    while True:
        inne = {id(x) for r in rotter for x in ast.walk(r)} | {id(x) for n in med for x in ast.walk(funk[n])}
        ute = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and id(x) not in inne}
        if not (bort := med & ute):
            return inne
        med -= bort


def python_text(p: Path) -> list[tuple[int, str]]:
    tree = ast.parse(p.read_text(encoding="utf-8"))
    bort = _frasernas(tree)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and \
                isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            bort.add(id(n.body[0].value))
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            bort.add(id(n.value))
        elif isinstance(n, ast.JoinedStr):
            for v in n.values:
                bort.add(id(v))
                if isinstance(v, ast.FormattedValue) and v.format_spec is not None:
                    bort |= {id(x) for x in ast.walk(v.format_spec)}
        elif isinstance(n, (ast.Raise, ast.Assert)):
            bort |= {id(x) for x in ast.walk(n)}
        elif isinstance(n, ast.Call):
            f = getattr(n.func, "attr", None) or getattr(n.func, "id", "")
            if f in TYSTA:
                bort |= {id(x) for x in ast.walk(n)} - {id(n)}
            elif f == "CommandSpec" and n.args:
                bort |= {id(x) for x in ast.walk(n.args[0])}
        elif isinstance(n, ast.Subscript):
            bort.add(id(n.slice))
    return sorted({(n.lineno, s) for n in ast.walk(tree) if id(n) not in bort and (s := skelett(n)) and synlig(s)})


def synlig(s: str) -> bool:
    """Ser strängen ut som text för spelaren? Inte nycklar, vägar, mönster och ryska."""
    if RYSKA.search(s) or not ORD.search(s.replace("{}", " ")):
        return False
    if re.fullmatch(r"[\w./:*#%@-]+", s) and not re.search(r"[åäöÅÄÖ]", s):
        return bool(re.fullmatch(r"[A-ZÅÄÖ][a-zåäö]{2,}\.?", s))    # ett ord med stor bokstav: en etikett
    return not re.search(r"\(\?|\\[dwsb]|\[\^|^[-\w]+(=|/)|^#|^sim[.:]", s)


TS = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`""", re.DOTALL)


def ts_text(p: Path) -> list[tuple[int, str]]:
    """Strängarna i en TypeScript-fil; `+` mellan två strängar slår ihop dem, `${…}` blir `{}`."""
    src = p.read_text(encoding="utf-8")
    ut: list[tuple[int, str]] = []

    def mall(i: int) -> tuple[str, int]:
        bit = ""
        while src[i] != "`":
            if src[i] == "\\":
                bit += src[i + 1]
                i += 2
            elif src.startswith("${", i):
                djup, j = 1, i + 2
                while djup:
                    if src[j] == "`":
                        s, j = mall(j + 1)
                        ut.append((src.count("\n", 0, j) + 1, s))
                        continue
                    if src[j] == '"':
                        k = src.index('"', j + 1)
                        ut.append((src.count("\n", 0, j) + 1, src[j + 1:k]))
                        j = k + 1
                        continue
                    djup += (src[j] == "{") - (src[j] == "}")
                    j += 1
                bit += "{}"
                i = j
            else:
                bit += src[i]
                i += 1
        return bit, i + 1

    i = 0
    forra: tuple[int, int] | None = None              # (slutet av förra strängen, dess plats i ut)
    while m := TS.search(src, i):
        t = m[0]
        if t.startswith("/"):
            i = m.end()
            continue
        if t == "`":
            s, i = mall(m.end())
        else:
            s, i = re.sub(r"\\(.)", r"\1", t[1:-1].replace("\\n", "\n")), m.end()
        if forra and re.fullmatch(r"\s*\+\s*", src[forra[0]:m.start()]):
            rad, fore = ut[forra[1]]
            ut[forra[1]] = (rad, fore + s)
            forra = (i, forra[1])
        else:
            ut.append((src.count("\n", 0, m.start()) + 1, s))
            forra = (i, len(ut) - 1)
    return sorted({(r, s) for r, s in ut if synlig(s)})


def main() -> int:
    for a in sys.argv[1:]:
        p = Path(a)
        print(f"== {a}")
        for rad, s in ts_text(p) if p.suffix == ".ts" else python_text(p):
            print(f"{rad}: {s!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
