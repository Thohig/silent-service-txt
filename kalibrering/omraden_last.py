"""Lasten med flera områden på en lokalt startad server (planens 5.6): båtar i världens områden genom lobbyn.

Som `varld_last.py` (havet i processen, utan nät, M3.6–3.7) men genom servern som den går på riktigt: `python -m server`
startas här med en tillfällig datamapp, och en bot per båt går in i ett område över websocketen
(`{"op": "enter", "area": …, "player": …}`), så att lobbyn startar en process per område (`server/omrade.py`) med
sändningarna, sparandet var 5:e spelminut och ramarna mellan processerna. Flera områden: mätningens kopior av Karibien
(`karibien_prov1` …, `server.omrade.PROV_ENV`, bara i mätningens egen serverprocess, med `kopior`), så att två områden
med 4 båtar kan jämföras med ett med 8 (målet i planens 3.6: "ett område med 8 eller två med 4"), eller (standard sedan
7.10) världens egna hav i ordningen `SEAS`, som spelarna fördelar sig på.

Botarna ber om tid `tid` (och igen efter 3 s om ett larm satt ned den, så att havet går i tid 10 nästan hela tiden:
takten är den lägsta bland kaptenerna, och med 8 botar och 10 s gick havet i ~4× när jagarna pingade), säger `ja` var
20:e s och byter kurs var 30:e spelminut, som en spelare. En båt som slutat (sänkt, hemkallad) går in igen med samma nyckel och får en ny båt, så att
området har lika många båtar hela tiden. Gränserna per adress lyfts i mätningens server (alla botar kommer från
127.0.0.1).

Mäter var 30:e s lobbyns och varje områdesprocess minne (RSS) och processortid (`ps`). Rapporten: per område spelade
timmar, minnet vid slutet och som högst, och processorn i andel av en kärna efter de första `varm` spelminuterna; och
allt tillsammans (lobbyn och områdena). Målet från 3.7: 8 båtar i tid 10 ~¼ kärna och ~110 MB här efter 6 h (~½ kärna
på servern).

Med `öppna` går kaptenerna i det första området ut när mätningen är klar (området sparas och stängs), och en kapten går
in igen medan de andra spelar: minnet var `FAST_S` medan processen läser filen (toppen i området och i hela tjänsten).

Med `omstart` stängs servern när mätningen är klar och startas igen med samma filer, och kaptenerna, högst 3 per hav, går in på en gång:
minnet var `FAST_S` tills alla fått sin hälsning (V2). Med `ombyggd` är filerna då från i går: världens datum är 13 h
längre fram och kaptenerna borta i 9 h, så att haven byggs om på världens dag när de öppnas.

Med `passen=N` går också N båtar i vart och ett av de spelade passen (V4), som kommit med en överfart: de går i en fyrkant och
svarar inte på förslag, så att de är kvar när servern startar om. I omstarten går då 2 kaptener in per område.

    uv run python kalibrering/omraden_last.py [båtar per område=8] [timmar=6] [tid=10] [varm=10] [vägg_min=90] [kopior] [öppna]
                                              [omstart] [ombyggd] [passen=N] [borta=N]
    uv run python kalibrering/omraden_last.py 4,4 6 10 10 90 kopior      # två områden med 4 båtar var, båda Karibien
    uv run python kalibrering/omraden_last.py 8,4 6 10 10 90 öppna       # tolv kaptener i två hav (7.10)

Med `borta=N` går N kaptener till in i varje hav, spelar 20 min speltid (`K114_BORTA_S`, sekunder) och går för gott: deras båtar ligger kvar på platserna,
i vila (minnet och sparfilen har dem, processorn inte). `varm` ska då vara minst 45, så att de hunnit gå.

Medbåtarna (M10.3) kommer av sig själva, `K114_MEDBATAR` i miljön säger hur många (0: inga); `medbåtar` i rapporten är minst och flest
ute efter uppvärmningen. Varm = 20 min så att alla hunnit in:

    uv run python kalibrering/omraden_last.py 1,1,1,1 6 10 20             # fyra hav med en kapten och tre medbåtar var
    uv run python kalibrering/omraden_last.py 1,1,1,1 2 10 45 omstart borta=7     # … och alla andra platser fulla av frånvarande

Siffrorna gäller den här datorn (Macen); på servern mäts de i steget efter 5.6.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import asyncio
import functools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.asyncio.client import connect

from kalibrering.server_matning import ORIGIN, free_port, ps
from server import sparande
from server.omrade import PROV_ENV, PROV_PREFIX, area_def_key, area_path
from server.overfarter import Crossings
from server.spelare import new_key, owner
from server.varldslaget import FILE
from sim.chartfile import fixed_chart
from sim.overfart import PASS_AREAS, PASS_LEGS
from sim.ownship import BOAT_NAMES

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_S = float(os.environ.get("K114_PROV_S") or 30.0)
FAST_S = 0.1                        # provet av minnet medan ett område öppnas (`opening`)
SEAS = ("karibien", "norska", "nord3", "clyde")
AWAY_PLAY_S = int(os.environ.get("K114_BORTA_S") or 1200)      # speltid: så länge spelar de som sedan är borta (`borta=N`)
SCALE_AGAIN_S = 3.0                 # ett larm satte takten till 1: be om den igen efter så många sekunder


def area_keys(n: int, copies: bool = False) -> list[str]:
    if not copies and n <= len(SEAS):
        return list(SEAS[:n])
    return ["karibien"] + [f"{PROV_PREFIX}{i}" for i in range(1, n)]


@functools.cache
def chart_of(area: str) -> str | None:
    """Kortets namn i `enter`, som klienten. Utan det håller servern kortets delar en gång till per båt (Clyde ~25 MB)."""
    fixed = fixed_chart(area_def_key(area))
    return fixed.name if fixed is not None else None


class Bot:
    """En kapten i ett område: går in, ber om tiden, säger ja och girar; går in igen när båten slutat."""

    def __init__(self, area: str, n: int, scale: int) -> None:
        self.area, self.n, self.scale = area, n, scale
        self.player = new_key()
        self.chart = chart_of(area)         # områdets fasta kort, som klienten har från Pages (7.5)
        self.now = 0.0
        self.boats = 0                      # båtar den haft (en ny när den förra slutat)
        self.errors: list[str] = []
        self.gone = False
        self.leaves_at: float | None = None         # havets tid då han går och inte kommer tillbaka

    async def send(self, ws, text: str) -> None:
        await ws.send(json.dumps({"op": "command", "a": [text]}))

    async def play(self, url: str, until: float) -> None:
        while time.monotonic() < until and not self.gone:
            try:
                await self._boat(url, until)
            except Exception as e:          # ett nej eller en bruten anslutning: försök igen om en stund
                self.errors.append(f"{type(e).__name__}: {e}"[:200])
                await asyncio.sleep(2)

    async def _boat(self, url: str, until: float) -> None:
        async with connect(url, origin=ORIGIN, max_size=None, open_timeout=30) as ws:
            enter = {"op": "enter", "area": self.area, "player": self.player}
            await ws.send(json.dumps(enter | ({"kort": self.chart} if self.chart else {})))
            msg = json.loads(await asyncio.wait_for(ws.recv(), 60))
            while "overfart" in msg:            # på väg in i ett pass: lobbyn säger resan först
                msg = json.loads(await asyncio.wait_for(ws.recv(), 60))
            if "hello" not in msg:
                raise RuntimeError(f"servern sa nej: {msg.get('error', msg)}")
            self.boats += 1
            await self.send(ws, f"tid {self.scale}")
            last_ja = last_scale = time.monotonic()
            turn_at = None
            while time.monotonic() < until:
                try:
                    text = await asyncio.wait_for(ws.recv(), 0.5)
                except asyncio.TimeoutError:
                    continue
                msg = json.loads(text)
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                st = (msg.get("push") or {}).get("s")
                if not isinstance(st, dict):
                    continue
                self.now = max(self.now, float(st.get("now", 0)))
                if self.leaves_at is not None and self.now >= self.leaves_at:
                    self.gone = True
                    return
                if st.get("over"):
                    return                          # båten har slutat: in igen, en ny båt
                t = time.monotonic()
                if st.get("time_scale", self.scale) != self.scale and t - last_scale >= SCALE_AGAIN_S:
                    last_scale = t
                    await self.send(ws, f"tid {self.scale}")
                if t - last_ja >= 20 and self.area not in PASS_AREAS:
                    last_ja = t
                    await self.send(ws, "ja")
                g = float(st.get("now", 0))
                if turn_at is None:
                    turn_at = g + 1800
                elif g >= turn_at:
                    turn_at = g + 1800
                    await self.send(ws, f"kurs {(90 * int(g // 1800) + 45 * self.n) % 360:03d}")


def children(pid: int) -> list[int]:
    out = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
    return [int(p) for p in out]


def area_of(pid: int) -> str | None:
    """Områdets nyckel ur processens kommandorad (`python -m server.omrade NYCKEL FIL FRÖ`)."""
    out = subprocess.run(["ps", "-o", "args=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    if "server.omrade" in out:
        i = out.index("server.omrade")
        return out[i + 1] if i + 1 < len(out) else None
    return None


async def measure(per_area: list[int], hours: float, scale: int, warm_min: float, wall_min: float,
                  url: str, server_pid: int, copies: bool = False, reopen: bool = False,
                  keep: list[Bot] | None = None, passing: list[Bot] = (), away: int = 0) -> dict:
    keys = area_keys(len(per_area), copies)
    bots = [Bot(k, i, scale) for k, n in zip(keys, per_area) for i in range(n)] + list(passing)
    if passing:
        keys += list(PASS_AREAS)
        per_area = per_area + [len(passing) // len(PASS_AREAS)] * len(PASS_AREAS)
    if keep is not None:
        keep.extend(bots)
    until = time.monotonic() + wall_min * 60
    leaving = [Bot(k, per_area[0] + i, scale) for k in keys for i in range(away)]
    for b in leaving:
        b.leaves_at = AWAY_PLAY_S
    if keep is not None:
        keep.extend(leaving)                    # i omstarten kommer de tillbaka, högst tre per hav
    tasks = []
    for b in (*bots, *leaving):                 # en i taget: lobbyn startar processen för den första
        tasks.append(asyncio.ensure_future(b.play(url, until)))
        await asyncio.sleep(0.5)
    samples: list[dict] = []
    target = hours * 3600
    warm = warm_min * 60
    t0 = time.monotonic()
    while time.monotonic() < until:
        await asyncio.sleep(SAMPLE_S)
        row = {"vägg_s": round(time.monotonic() - t0), "lobby": ps(server_pid), "områden": {}}
        for pid in children(server_pid):
            key = area_of(pid)
            if key:
                try:
                    row["områden"][key] = ps(pid)
                except (IndexError, ValueError):
                    pass
        row["spel_s"] = {k: max((b.now for b in bots if b.area == k), default=0) for k in keys}
        row["medbåtar"] = await asyncio.to_thread(staff_of, url)
        samples.append(row)
        game = min(row["spel_s"].values())
        print(json.dumps({"vägg_s": row["vägg_s"], "spel_h": round(game / 3600, 2),
                          "rss_mb": {k: round(v[0]) for k, v in row["områden"].items()},
                          "lobby_mb": round(row["lobby"][0]), "medbåtar": row["medbåtar"]}, ensure_ascii=False), flush=True)
        if game >= target:
            break
    until_now = time.monotonic()
    out = report(per_area, keys, scale, samples, warm, until_now - t0, bots)
    if leaving:
        out["borta"] = sum(b.gone for b in leaving)
    if reopen:
        out["öppning"] = await opening(keys[0], bots, tasks, url, server_pid)
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    return out


def staff_of(url: str) -> int:
    """Medbåtarna i alla hav (M10.3), ur serverns hälsa."""
    try:
        with urllib.request.urlopen(url.replace("ws://", "http://") + "/halsa", timeout=5) as r:
            return int(json.loads(r.read()).get("medbatar", 0))
    except (OSError, ValueError):
        return 0


def total_rss(server_pid: int) -> float:
    """Lobbyns och områdenas minne tillsammans (MB)."""
    out = subprocess.run(["ps", "-o", "rss=", "-p", ",".join(map(str, [server_pid, *children(server_pid)]))],
                         capture_output=True, text=True).stdout.split()
    return sum(map(int, out)) / 1024


def total_pss(server_pid: int) -> float | None:
    """Samma summa där delat minne räknas en gång (Linux, PSS; MB): närmare det tjänstens `MemoryMax` räknar. None: inte Linux."""
    kb = 0
    for pid in (server_pid, *children(server_pid)):
        try:
            rows = Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines()
        except OSError:
            if not Path("/proc/self/smaps_rollup").exists():
                return None
            continue                                    # processen hann sluta
        kb += next(int(x.split()[1]) for x in rows if x.startswith("Pss:"))
    return kb / 1024


def age(data: Path, keys: list[str], hours: float = 13.0, away: float = 9.0) -> None:
    """Filerna som om kaptenerna gått för `away` timmar sedan och världen gått `hours` timmar i ett annat hav."""
    for k in keys:
        path = area_path(data, k)
        state = sparande.read(path)
        for seat in state["seats"]:
            if seat["seen"] is not None:
                seat["seen"] -= away * 3600
        sparande.write(path, state)
    path = data / FILE
    world = json.loads(path.read_text())
    world["w"] += int(hours * 3600)
    path.write_text(json.dumps(world))


def into_passes(data: Path, n: int, scale: int) -> list[Bot]:
    """`n` båtar på väg in i varje pass, framme, i lobbyns fil: hälften från vardera hållet."""
    crossings, bots = Crossings(data, clock=lambda: time.time() - 3600), []
    for k in PASS_AREAS:
        ways = [(a, next(y for x, y in PASS_LEGS if x == k and y != a)) for a, b in PASS_LEGS if b == k]
        for i in range(n):
            bot, (frm, to) = Bot(k, i, scale), ways[i % 2]
            bag = {"from": frm, "to": k, "final": to, "mode": None, "hours": 12.0, "detected": False, "seed": i,
                   "name": BOAT_NAMES[-1 - len(bots)], "hull": 1.0, "health": {}, "cap": {}, "eroded_db": 0.0, "sea_h": 30.0, "fired": 0,
                   "bound": None, "armament": None, "asked": False, "requested": True}
            assert crossings.add({"id": f"prov{k}{i}", "owner": owner(bot.player), "bag": bag})
            bots.append(bot)
    return bots


async def restart(bots: list[Bot], url: str, server_pid: int) -> dict:
    """Alla kaptener går in samtidigt i en nystartad server: minnet som högst, och hur länge den siste väntade."""
    bots = [b for b in bots if b.n < (2 if any(b.area in PASS_AREAS for b in bots) else 3)]
    for b in bots:
        b.gone, b.leaves_at = False, None
    before = {id(b): b.boats for b in bots}
    t0 = time.monotonic()
    tasks = [asyncio.ensure_future(b.play(url, t0 + 180)) for b in bots]
    top, top_pss, hello = 0.0, 0.0, {}
    while time.monotonic() - t0 < 150:
        top = max(top, await asyncio.to_thread(total_rss, server_pid))
        top_pss = max(top_pss, await asyncio.to_thread(total_pss, server_pid) or 0.0)
        for b in bots:
            if b.boats > before[id(b)]:
                hello.setdefault(id(b), time.monotonic() - t0)
        if len(hello) == len(bots) and time.monotonic() - t0 > max(hello.values()) + 10:
            break
        await asyncio.sleep(FAST_S)
    after = await asyncio.to_thread(total_rss, server_pid)
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    return {"topp_allt_mb": round(top), "topp_pss_mb": round(top_pss), "efter_mb": round(after), "inne": len(hello),
            "hälsning_s": [round(x, 1) for x in sorted(hello.values())]}


async def opening(key: str, bots: list[Bot], tasks: list, url: str, server_pid: int) -> dict:
    """Området `key` stängs (dess botar går) och öppnas ur sin fil av en av kaptenerna, medan de andra spelar."""
    def pid_of() -> int | None:
        return next((p for p in children(server_pid) if area_of(p) == key), None)

    def total() -> float:
        return total_rss(server_pid)

    mine = [t for b, t in zip(bots, tasks) if b.area == key]
    first = next(b for b in bots if b.area == key)
    for t in mine:
        t.cancel()
    await asyncio.gather(*mine, return_exceptions=True)
    for _ in range(300):
        if pid_of() is None:
            break
        await asyncio.sleep(0.2)
    before = total()
    boats, t0 = first.boats, time.monotonic()
    task = asyncio.ensure_future(first.play(url, t0 + 90))
    top_all = top_area = 0.0
    hello_s = None
    while time.monotonic() - t0 < 60:
        pid = await asyncio.to_thread(pid_of)
        if pid is not None:
            try:
                top_area = max(top_area, ps(pid)[0])
            except (IndexError, ValueError):
                pass
        top_all = max(top_all, await asyncio.to_thread(total))
        if hello_s is None and first.boats > boats:
            hello_s = round(time.monotonic() - t0, 1)
        await asyncio.sleep(FAST_S)
    out = {"område": key, "före_mb": round(before), "topp_området_mb": round(top_area), "topp_allt_mb": round(top_all),
           "efter_mb": round(total()), "hälsning_s": hello_s}
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return out


def report(per_area, keys, scale, samples, warm, wall, bots) -> dict:
    """Rapporten ur proven: processorn efter `warm` spelsekunder (minsta området), minnet vid slutet och som högst."""
    first = next((s for s in samples if min(s["spel_s"].values()) >= warm), samples[0])
    last = samples[-1]
    span = max(1.0, last["vägg_s"] - first["vägg_s"])
    out = {"båtar": per_area, "tid": scale, "vägg_min": round(wall / 60, 1), "områden": {}}
    cpu_total = (last["lobby"][1] - first["lobby"][1]) / span
    rss_total = last["lobby"][0]
    for k, n in zip(keys, per_area):
        if k not in last["områden"] or k not in first["områden"]:
            out["områden"][k] = {"fel": "processen saknas i proven"}
            continue
        cpu = (last["områden"][k][1] - first["områden"][k][1]) / span
        game_span = last["spel_s"][k] - first["spel_s"][k]
        cpu_total += cpu
        rss_total += last["områden"][k][0]
        out["områden"][k] = {
            "båtar": n, "spel_h": round(last["spel_s"][k] / 3600, 2),
            "verklig_tid": round(game_span / span, 1),            # spelsekunder per väggsekund i mätningen
            "rss_mb_slut": round(last["områden"][k][0]),
            "rss_mb_topp": round(max(s["områden"].get(k, (0, 0))[0] for s in samples)),
            "kärna": round(cpu, 3),
            "ms_per_båt_och_spelsekund": round(1000 * cpu * span / max(1.0, n * game_span), 2),
            "båtar_som_slutat": sum(b.boats - 1 for b in bots if b.area == k and b.boats > 1),
        }
    out["lobby"] = {"rss_mb_slut": round(last["lobby"][0]),
                    "kärna": round((last["lobby"][1] - first["lobby"][1]) / span, 3)}
    out["allt"] = {"rss_mb": round(rss_total), "kärna": round(cpu_total, 3),
                   "rss_mb_topp": round(max(s["lobby"][0] + sum(v[0] for v in s["områden"].values()) for s in samples))}
    out["medbåtar"] = [min(s["medbåtar"] for s in samples if s["vägg_s"] >= first["vägg_s"]), max(s["medbåtar"] for s in samples)]
    errs = [e for b in bots for e in b.errors]
    if errs:
        out["fel"] = errs[:10]
    return out


def main() -> int:
    flags = {"kopior", "öppna", "omstart", "ombyggd"} & set(sys.argv[1:])
    n_pass = next((int(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("passen=")), 0)
    away = next((int(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("borta=")), 0)
    args = [a for a in sys.argv[1:] if a not in flags and "=" not in a]
    per_area = [int(x) for x in (args[0] if args else "8").split(",")]
    hours = float(args[1]) if len(args) > 1 else 6.0
    scale = int(args[2]) if len(args) > 2 else 10
    warm = float(args[3]) if len(args) > 3 else 10.0
    wall = float(args[4]) if len(args) > 4 else 90.0
    port = free_port()
    data = tempfile.mkdtemp(prefix="k114-omraden-")
    start = ("import asyncio, server.granser as G\n"
             "G.lift()\n"
             "import server.omrade as O, server.varldslaget as V\n"
             f"O.MAX_WORLD_BOATS = max(O.MAX_WORLD_BOATS, {sum(per_area) + away * len(per_area) + n_pass * len(PASS_AREAS)})\n"
             f"V.LEAD_CAP = {max(10, scale)}\n"               # mätningens takt gäller, också i det främsta havet (V2)
             "from pathlib import Path\n"
             "from server.app import run\n"
             f"asyncio.run(run('127.0.0.1', {port}, ready=lambda p: print('lyssnar', flush=True), data=Path({data!r}), choose_sea=True))\n")
    env = {**os.environ, PROV_ENV: str(len(per_area) - 1) if "kopior" in flags else "0"}

    def served(run) -> dict:
        proc = subprocess.Popen([sys.executable, "-c", start], cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            proc.stdout.readline()                               # "lyssnar"
            return asyncio.run(run(proc.pid))
        finally:
            proc.terminate()
            try:
                proc.wait(60)                                    # områdena sparas innan lobbyn går
            except subprocess.TimeoutExpired:
                proc.kill()

    bots: list[Bot] = []
    passing = into_passes(Path(data), n_pass, scale) if n_pass else []
    url = f"ws://127.0.0.1:{port}/k114"
    out = served(lambda pid: measure(per_area, hours, scale, warm, wall, url, pid, "kopior" in flags, "öppna" in flags, bots, passing, away))
    for how in ("omstart", "ombyggd"):
        if how in flags:
            if how == "ombyggd":
                age(Path(data), area_keys(len(per_area), "kopior" in flags) + (list(PASS_AREAS) if n_pass else []))
            out[how] = served(lambda pid: restart(bots, url, pid))
    shutil.rmtree(data, ignore_errors=True)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
