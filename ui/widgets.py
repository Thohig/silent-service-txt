"""Statusrad och rapportlogg."""
from __future__ import annotations

from rich.table import Table
from rich.text import Text
from textual.widgets import RichLog, Static

from sim.fmt import kn, kn_dir
from sim.game import StatusSnapshot
from sim.geo import fmt_course
from sim.profile import ProfileView
from sim.reports import Quality, Report

from .styles import CONTACT_STYLE
from .profile_render import render_gauge
from .strips import TelegramStrip

QUALITY_STYLE = {
    Quality.DALIG: "bold red",
    Quality.OSAKER: "yellow",
    Quality.GOD: "green",
    Quality.SAKER: "bold bright_green",
}

ROLE_STYLE = {
    "sonar": "bold cyan",
    "navigator": "bold green",
    "plot": "bold magenta",
    "engineer": "bold #d7a14a",
    "torpedo": "bold red",
    "officer": "bold #8fb3ff",
    "radio": "bold #c6a0ff",
    "starpom": "bold #e0e0a0",
    "trim": "bold #6fb7a8",
    "zampolit": "bold #d78787",
    "captain": "bold white",
}

REACTOR_LABEL = {"online": "REAKTOR", "scram": "SNABBSTOPP", "off": "REAKTOR AV",
                 "starting": "REAKTOR STARTAR"}


def _clock(seconds: int) -> str:
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"




def contacts_text(s: StatusSnapshot, room: int) -> Text:
    """Kontakterna i huvudraden, hot först och i sin färg; hot blinkar när vi är jagade.
    Får de inte plats står resten som +n."""
    t = Text()
    kinds = s.contact_kinds or ("contact",) * len(s.contacts_held)
    n = len(s.contacts_held)
    for i, (d, k) in enumerate(zip(s.contacts_held, kinds)):
        more = f" +{n - i}"
        if t.cell_len + 1 + len(d) + (len(more) if i < n - 1 else 0) > room:
            t.append(more, style="dim")
            break
        style = CONTACT_STYLE.get(k, CONTACT_STYLE["contact"])
        if k == "threat" and s.hunted:
            style += " blink"
        t.append(" " + d, style=style)
    return t


class StatusBar(Static):
    _shown: Text | None = None

    def show(self, s: StatusSnapshot) -> None:
        t = Text()

        def field(label: str, value: str, target: str | None, unit: str = "") -> None:
            t.append(f" {label} ", style="dim")
            if target is None:
                t.append(f"{value}{unit}", style="bold")
            else:
                t.append(value, style="bold yellow")
                t.append(f" ▸{target}{unit}", style="yellow")
            t.append("  │")

        field("DJUP", f"{s.depth:.0f}",
              f"{s.ordered_depth:.0f}" if "depth" in s.changing else None, " m")
        field("KURS", fmt_course(s.course),
              fmt_course(s.ordered_course) if "course" in s.changing else None)
        field("FART", ("back " if s.astern and s.speed > 0 else "") + f"{s.speed:.1f}".replace(".", ","),
              kn_dir(s.ordered_speed, s.ordered_astern) if "speed" in s.changing else None, " kn")
        t.append(" TID ", style="dim")
        t.append(_clock(s.clock), style="bold")
        t.append("  │")
        t.append(" ×", style="dim")
        t.append(f"{s.time_scale}", style="bold red" if s.time_scale > 1 else "bold")
        if s.command == "starpom":
            t.append("  │ ")
            t.append("STARPOM HAR BEFÄLET", style="bold #e0e0a0")
            if s.phone == "ring":
                t.append(" ☎", style="bold red blink")
            elif s.phone == "lamp":
                t.append(" ●", style="bold #ffaf00")
        if s.contacts_held:
            t.append("  │ ", style="")
            t.append("KONTAKT", style="dim")
            room = max(8, self.size.width - t.cell_len) if self.size.width else 200
            t.append(contacts_text(s, room))

        # rad 2: ubåtens system
        t.append("\n")
        t.append(f" {REACTOR_LABEL[s.reactor]}",
                 style="bold" if s.reactor == "online" else "bold red blink")
        t.append("  │ ")
        if s.reactor != "online":
            t.append(f"BATTERI {s.battery:.0%}", style="bold red" if s.battery < 0.3 else "bold yellow")
        else:
            t.append("TURBIN" if s.propulsion == "turbine" else "SMYGMOTOR", style="bold")
        if s.on_bottom:
            t.append("  │ ")
            t.append("PÅ BOTTEN", style="bold #b09a6a")
        if s.cavitating:
            t.append("  │ ")
            t.append("KAVITERAR", style="bold red")
        if s.hull < 1.0:
            t.append("  │ ")
            t.append(f"SKROV {s.hull:.0%}", style="bold red" if s.hull < 0.6 else "bold yellow")
        if s.flooding > 0.5:
            t.append("  │ ")
            t.append(f"VATTEN {s.flooding:.0f} t", style="bold red")
        if s.surfaced:
            t.append("  │ ")
            t.append("YTLÄGE", style="bold #9fb8c8")
        elif s.periscope_depth:
            t.append("  │ ")
            t.append("MASTER UPPE" if s.masts_up else "PERISKOPDJUP",
                     style="bold red" if s.masts_up else "bold yellow")
        if s.suggestion:
            t.append("  │ ")
            t.append("FRÅGA " if s.question else "FÖRSLAG ", style="dim")
            t.append(s.suggestion, style="bold #f0c674")
            t.append(" (ja upprepar)" if s.question else " (ja/nej)", style="dim")
        if t == self._shown:
            return                      # samma rad: skriv inte om den (pumpen går 20 gånger/s)
        self._shown = t
        self.update(t)


class ReportLog(RichLog):
    """Loggboken. Sparar allt som skrivits (`entries`) så att loggvyn kan visa hela loggen,
    och skriver vidare till en spegel (`mirror`) medan loggvyn är öppen. Tar aldrig fokus
    (orderraden ska ha det; hjulet rullar ändå)."""

    can_focus = False

    def __init__(self, *args, **kwargs) -> None:
        # RichLog bryter annars raderna vid minst 78 tecken: i smala fönster klipps loggen
        kwargs.setdefault("min_width", 20)
        super().__init__(*args, **kwargs)
        self.entries: list = []
        self.mirror: ReportLog | None = None

    def emit(self, content) -> None:
        """Skriv en rad i loggboken: spara den, spegla den och visa den.
        (Inte `write`: RichLog skriver om rader som kom före storleken genom `write`.)"""
        self.entries.append(content)
        if self.max_lines is not None and len(self.entries) > self.max_lines:
            del self.entries[: len(self.entries) - self.max_lines]
        if self.mirror is not None and self.mirror.is_attached:
            self.mirror.emit(content)
        # remsan fyller loggens bredd (annars mäter RichLog den till sin minsta bredd)
        self.write(content, expand=isinstance(content, TelegramStrip))

    def add_report(self, clock: str, r: Report) -> None:
        line = Text()
        line.append(f"{clock} ", style="dim")
        if r.kind == "system":
            line.append(r.text, style="dim italic")
            self.emit(line)
            return
        if r.alarm:
            line.append("▲ ", style="bold red")
        elif r.kind == "suggest":
            line.append("» ", style="bold #f0c674")
        line.append(f"{r.speaker}: ", style=ROLE_STYLE.get(r.role, "bold"))
        hushed = r.data.get("hushed")      # tystnad i båten: lågt
        line.append(r.text, style="bold" if r.alarm else "#f0c674" if r.kind == "suggest" else
                    "italic #9a9a9a" if hushed else "")
        if r.quality is not None:
            line.append(f"  [{r.quality.label}]", style=QUALITY_STYLE[r.quality])
        self.emit(line)
        if r.table:
            table = Table(*(r.table_header or []), box=None, padding=(0, 2),
                          header_style="dim", show_edge=False)
            for row in r.table:
                table.add_row(*row)
            self.emit(table)
        if r.data.get("telegram"):
            self.emit(TelegramStrip(r.data["telegram"], r.data.get("telegram_kind", "telegram"),
                                    clock[:5], r.data.get("text", "")))

    def add_captain(self, clock: str, text: str) -> None:
        line = Text()
        line.append(f"{clock} ", style="dim")
        line.append("Kapten: ", style=ROLE_STYLE["captain"])
        line.append(text, style="italic")
        self.emit(line)

    def add_system(self, clock: str, text: str, style: str = "dim italic") -> None:
        line = Text()
        line.append(f"{clock} ", style="dim")
        line.append(text, style=style)
        self.emit(line)

    def add_ending(self, summary: dict, header: list[Text] | None = None) -> None:
        """Slutrapporten. header: rader överst (донесение till staben, ui/telegram.py)."""
        self.emit(Text(""))
        for line in header or []:
            self.emit(line)
        self.emit(Text("═" * 60, style="dim"))
        if summary.get("story"):                # starpoms patrullrapport (B1); förlorad båt: det som stod i loggboken
            who = "Ur loggboken" if summary["outcome"] == "lost" else "Starpoms rapport"
            self.emit(Text(f"  {who}: {' '.join(summary['story'])}"))
        self.emit(Text(f"  {summary['text']}", style="bold"))
        if summary.get("cause"):
            self.emit(Text(f"  Orsak: {summary['cause']}.", style="italic"))
        for k, v in ending_rows(summary):
            line = Text("  ")
            line.append(f"{k}: ", style="dim")
            line.append(v, style="bold")
            self.emit(line)
        session = summary.get("session")
        if session:
            self.emit(Text(""))
            self.emit(Text("  Patrullens förlopp", style="bold"))
            for k, v in session["rows"]:
                line = Text("  ")
                line.append(f"{k}: ", style="dim")
                line.append(v)
                self.emit(line)
            if session["events"]:
                self.emit(Text(""))
                self.emit(Text("  Viktiga händelser", style="bold"))
                for clock, text in session["events"]:
                    line = Text("  ")
                    line.append(f"{clock} ", style="dim")
                    line.append(text)
                    self.emit(line)
        self.emit(Text("═" * 60, style="dim"))
        self.emit(Text("  Avsluta med ctrl+q.", style="dim italic"))


def ending_rows(summary: dict) -> list[tuple[str, str]]:
    """Slutrapportens rader under texten och orsaken (webbklienten gör samma, prövad mot fixturen)."""
    rows = [
        ("Klockan", summary["clock"]),
        ("Gånger jagaren hade sonarkontakt med oss", str(summary["detected"])),
        ("Sjunkbomber som detonerade", str(summary["charges"])),
        ("Rapporter sända till Moskva", str(summary["reports_sent"])),
        ("Torpeder avfyrade", str(summary["torpedoes"])),
        ("Skrovets skick", f"{summary['hull']:.0%}"),
    ]
    if summary.get("nuclear"):
        rows.append(("Kärnladdning", "använd"))
    if summary.get("own_sunk"):
        rows.append(("Egna ubåtar sänkta", str(summary["own_sunk"])))
    rows += radio_rows(summary.get("radio"))
    rows += council_rows(summary.get("council"))
    rows += war_rows(summary.get("war"))
    rows += epoch_rows(summary.get("epoch"))
    rows += calm_rows(summary.get("calms"))
    return rows


WAR_IS_FICTION = "spelets historia; i verkligheten löstes krisen den 28 oktober"


def epoch_rows(steps: list[dict] | None) -> list[tuple[str, str]]:
    """Världens epok (`sim/epok.py`): när krisen och kriget kom, och vilka av våra båtar som utlöste dem i förtid."""
    rows = []
    for s in steps or []:
        day = f"{s['day']} oktober" if s["day"] <= 31 else f"{s['day'] - 31} november"
        text = f"den {day} kl {s['clock']}"
        if s["boats"]:
            text += f", utlöst av {' och '.join(s['boats'])} (skarpa skott: {s['shots']}, sänkta fartyg: {s['sunk']})"
        if s.get("why"):                # ingen spelare tippade det (UT7)
            text += f": {s['why']} ({WAR_IS_FICTION})"
        rows.append(({"kris": "Krisen kom", "avtal": "Krisen löstes"}.get(s["phase"], "Kriget kom"), text))
    return rows


def calm_rows(calms: list[dict] | None) -> list[tuple[str, str]]:
    """Båtarna som gick upp på jagarnas övningsladdningar och lugnade läget (B1, `sim/epok.py`)."""
    rows = []
    for c in calms or []:
        day = f"{c['day']} oktober" if c["day"] <= 31 else f"{c['day'] - 31} november"
        rows.append(("Läget lugnades", f"den {day} kl {c['clock']}, när {c['boat']} gick upp på jagarnas signaler"))
    return rows


RESULT_WORDS = {"sänkt": "sänkt", "rapporterad": "rapporterad", "fotograferad": "fotograferad",
                "missad": "missad", "inställd": "inställd vid hemkallelsen"}


def war_rows(w: dict | None) -> list[tuple[str, str]]:
    """Slutrapportens rader om krigspatrullen (`theatre.task_summary`)."""
    if not w:
        return []
    rows = []
    for t in w["tasks"]:
        what = RESULT_WORDS.get(t["result"], t["result"])
        if t["sunk"] and t["result"] != "sänkt":
            what += f", {t['sunk']} sänkta"
        given = f"kl {t['given']}" if t["given"] else "aldrig mottagen"
        rows.append((f"Uppgift {t['n']}, {t['name'].rsplit(' ', 1)[0]} ({given})", what))
    tons = f"{w['tons']:,}".replace(",", " ")
    rows.append(("Sänkta fiendefartyg", f"{w['sunk']}, cirka {tons} ton"))
    if w["df"]:
        rows.append(("Sändningar pejlade av fienden", str(w["df"])))
    return rows


def radio_rows(r: dict | None) -> list[tuple[str, str]]:
    """Slutrapportens rader om sambandet (`goals.report_summary`)."""
    if not r or not r["windows"]:
        return []
    rows = [("Sambandstillfällen med rapport", f"{r['windows_reported']} av {r['windows']}")]
    if r["own_err_nm"] is not None:
        rows.append(("Rapporterat eget läge, största fel",
                     f"{r['own_err_nm']:.1f} sjömil".replace(".", ",")))
    if r["contact_pos_err_nm"] is not None:
        rows.append(("Rapporterade kontakter", f"{r['contacts_reported']}, läget fel "
                     f"{r['contact_pos_err_nm']:.1f} sjömil, kursen fel "
                     f"{r['contact_course_err']:.0f}° (median)".replace(".", ",")))
    return rows


def council_rows(councils: list[dict] | None) -> list[tuple[str, str]]:
    """Slutrapportens rader om kärnvapenrådet (`goals.council_summary`): vad zampoliten och starpom
    sa, vad de trodde och vad sjunkbomberna nära oss verkligen var."""
    rows = []
    for c in councils or []:
        keys = 1 + c["zampolit"] + c["starpom"]
        said = (f"zampoliten {'ja' if c['zampolit'] else 'nej'}, "
                f"starpom {'ja' if c['starpom'] else 'nej'} ({keys} av 3 nycklar)")
        believed = ("trodde: skarpt angrepp" if c["believed_attacked"] else "trodde: inget skarpt angrepp")
        truth = (f"sanningen: {c['real_near']} skarpa och {c['signal_near']} signalladdningar nära oss "
                 "den sista halvtimmen")
        rows.append((f"Kärnvapenrådet {c['clock']}" if "clock" in c else "Kärnvapenrådet",
                     f"{said}; {believed} ({c['quality']}); {truth}"))
    return rows


class DepthGauge(Static):
    """Liten djupmätare bredvid loggen: vårt djup mot ytan, skiktet, gränserna och botten."""

    def show(self, view: ProfileView) -> None:
        self.update(Text("\n", no_wrap=True, overflow="crop").join(render_gauge(view)))


class OverviewPanel(Static):
    """Översikten på huvudskärmen (ui/overview_render.py), i den storlek widgeten har."""

    def show(self, game) -> None:
        w, h = self.content_size.width, self.content_size.height
        if w < 40 or h < 8:
            return
        from .overview_render import render_overview
        rows = render_overview(game.overview(), game.chart(), game.sonar(), game.profile(),
                               game.systems(), w, h)
        self.update(Text("\n").join(rows))
