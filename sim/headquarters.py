"""Huvudstaben (R3): vet bara vad vi har sänt (`ReportTransmitted`) och vad ordern väntar sig.

Staben skriver telegram som radion tar emot vid nästa sambandstillfälle, efter scenariots egna:
kvittens på varje rapport, följduppdrag ur rapportens innehåll (konvoj, örlogsfartyg, att vi
varit jagade) och en upptrappning när en rapport väntas och vi tiger. Reglerna är desamma i
alla scenarier; scenariot säger bara om en rapport väntas (`Scenario.report_required` eller ett
telegram med flaggan `report_requested`).

Staben läser aldrig världen. Det vi rapporterat sparas (`received`) för en kampanj, där fel
uppgifter kan styra nästa uppdrag.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .dispatch import SentReport
from .events import EventBus, ReportTransmitted

STOPPED_KN = 2.0            # ett fraktfartyg i rapporten som går långsammare ligger stilla (9.3)
MAX_PER_WINDOW = 3          # fler stabstelegram än så vid ett sambandstillfälle blir det inte

SILENCE = (
    "FRÅN HUVUDSTABEN. RAPPORT SAKNAS. RAPPORTERA LÄGE VID NÄSTA SAMBANDSTILLFÄLLE.",
    "FRÅN HUVUDSTABEN. INGEN RAPPORT MOTTAGEN. BEKRÄFTA ATT NI ÄR OSKADDA. RAPPORTERA OMEDELBART.",
)


@dataclass
class Headquarters:
    expects_report: bool = False
    standing: bool = False          # ordern kräver rapport vid varje sambandstillfälle (report_required)
    at_war: bool = False            # ordern eller ett telegram säger krig: inga fredsförbehåll
    asks: bool = True               # falskt i haven med en epok: där avgör krigsskådeplatsens stab vad en konvoj leder till (`svaret.py`)
    recalled: bool = False          # hemkallade: bara kvittenser, ingen ny uppgift och ingen rapport väntas
    received: list[SentReport] = field(default_factory=list)
    queue: list[str] = field(default_factory=list)
    silent_windows: int = 0         # sambandstillfällen i rad utan väntad rapport
    missed_reports: int = 0         # sambandstider i rad utan lägesrapport (`schedule_missed`)
    _asked_convoy: bool = False
    _warned: set[str] = field(default_factory=set)

    def attach(self, bus: EventBus) -> None:
        bus.subscribe(ReportTransmitted, self._on_report)

    def request_report(self) -> None:
        """Ett telegram (scenariots) ber om rapport: från nu väntar staben en."""
        self.expects_report = True

    def cancel_report_request(self) -> None:
        """Ett telegram byter uppgiften (krigspatrullen): staben väntar inte längre på en rapport, och
        påminnelserna som står i kö sänds inte."""
        self.expects_report = False
        self.silent_windows = 0
        self.queue = [q for q in self.queue if q not in SILENCE]

    def read_order(self, flags: dict) -> None:
        """Det staben själv sänder vid samma tillfälle (scenariots radiogram, krigsskådeplatsens
        uppgifter): krig, hemkallelse, ny uppgift. Läses före svaren så att de inte säger emot."""
        if flags.get("war") is not None:
            self.at_war = bool(flags["war"])
        if flags.get("recalled") or flags.get("transfer"):      # också på väg till ett annat område (7.7)
            self.recalled = True
            self.expects_report = False
            self.silent_windows = 0
            self.queue = [q for q in self.queue if q.endswith("MOTTAGEN.")]
        elif "tasks" in flags and not flags.get("report_requested"):
            self.cancel_report_request()

    def _on_report(self, e: ReportTransmitted) -> None:
        if not e.complete:
            return                  # staben fick inget, även om fienden kan ha pejlat
        r: SentReport = e.report
        self.received.append(r)
        self.silent_windows = self.missed_reports = 0
        # rapporten har kommit: påminnelserna i kön stämmer inte längre, och en förfrågan i ett
        # telegram är besvarad (ordern som kräver rapport vid varje tillfälle står kvar)
        self.queue = [q for q in self.queue if q not in SILENCE and not q.startswith(
            ("FRÅN HUVUDSTABEN. LÄGESRAPPORTEN", "FRÅN HUVUDSTABEN. INGEN LÄGESRAPPORT"))]
        self.expects_report = self.standing
        self.queue.append(f"FRÅN HUVUDSTABEN. ER RAPPORT NR {r.number} MOTTAGEN.")
        if self.recalled:
            return                  # på väg hem: kvittensen räcker
        if r.convoy is not None and not self._asked_convoy and not self.at_war and self.asks:
            self._asked_convoy = True
            self.queue.append("FRÅN HUVUDSTABEN. FÖLJ KONVOJEN. RAPPORTERA KURS OCH FART VID "
                              "NÄSTA SAMBANDSTILLFÄLLE.")
            self.expects_report = True
        for c in r.contacts:
            if c.designation in self._warned:
                continue
            if "handelsfartyg, sovjetisk" in c.classification:      # fraktfartygen mot Kuba (9.3): ur vår rapport
                self._warned.add(c.designation)
                what = "LIGGER STILLA" if c.speed < STOPPED_KN else \
                    "GÅR VIDARE MOT KUBA" if 90.0 < c.course < 270.0 else "HAR VÄNT"
                self.queue.append(f"FRÅN HUVUDSTABEN. FRAKTFARTYGET {c.ship.upper() or c.designation} UPPFATTAT. DET {what}.")
                continue
            if not self.at_war and \
                    any(w in c.classification for w in ("jagare", "bevakningsfartyg", "patrullbåt")):
                self._warned.add(c.designation)
                self.queue.append(f"FRÅN HUVUDSTABEN. {c.designation} UPPFATTAD. UNDVIK "
                                  "UPPTÄCKT. ANGRIP EJ UTAN ORDER.")
        if "hunted" in r.events:
            self.queue.append("FRÅN HUVUDSTABEN. BRYT KONTAKTEN MED FÖRFÖLJARNA. "
                              "RAPPORTERA NÄR NI ÄR FRIA.")

    def window_closed(self, reported: bool) -> None:
        """Ett sambandstillfälle har stängt: tystnad när en rapport väntades trappar upp."""
        if not self.expects_report or reported:
            return
        self.queue.append(SILENCE[min(self.silent_windows, len(SILENCE) - 1)])
        self.silent_windows += 1

    def schedule_missed(self, clock: str, since: str | None) -> None:
        """En sambandstid i ordern (lägesrapporten, `Scenario.report_windows`, 3.10) gick utan rapport: staben
        frågar vid nästa tillfälle, andra gången i rad om vi är oskadda. Hemkallade väntar inte på någon."""
        if self.recalled:
            return
        if self.missed_reports == 0:
            text = f"FRÅN HUVUDSTABEN. LÄGESRAPPORTEN KL {clock} SAKNAS. RAPPORTERA LÄGE VID NÄSTA SAMBANDSTID."
        else:
            text = ("FRÅN HUVUDSTABEN. INGEN LÄGESRAPPORT " + (f"SEDAN KL {since}" if since else "FRÅN ER")
                    + ". BEKRÄFTA ATT NI ÄR OSKADDA.")
        self.queue = [q for q in self.queue if not q.startswith(("FRÅN HUVUDSTABEN. LÄGESRAPPORTEN",
                                                                 "FRÅN HUVUDSTABEN. INGEN LÄGESRAPPORT"))]
        self.queue.append(text)
        self.missed_reports += 1

    def outgoing(self) -> list[str]:
        """Stabens telegram till detta sambandstillfälle (tas ur kön)."""
        out, self.queue = self.queue[:MAX_PER_WINDOW], self.queue[MAX_PER_WINDOW:]
        return out
