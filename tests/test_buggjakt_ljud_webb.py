"""Buggjakt (ljud-webb): replikertråden, 'tal av' mitt i en replik, syntestråden och dess tempkatalog."""
import threading
import time

import numpy as np

from sim.events import EventBus, ReportDelivered
from sim.reports import Report
from ui import voices
from ui.audio import SILENT, MixPlayer, SoundBoard


# --------------------------------------------------------------------------- hjälp
class FakeMixer:
    volume = 0.8

    def __init__(self):
        self.shots_played = []

    def shots(self):
        return 0

    def oneshot(self, x, gain, tag=None):
        self.shots_played.append(tag)

    def playing(self, tag):
        return False

    def stop_shots(self):
        pass


class FakeSynth:
    def __init__(self):
        self.closed = False

    def render(self, text, voice, rate, sample_rate):
        return np.zeros(10)

    def close(self):
        self.closed = True


class QuietSynth(voices.MacSynth):
    """MacSynth utan AppKit: `_serve` svarar med tystnad och räknar sina trådar."""

    def __init__(self):
        super().__init__()
        self.workers = 0
        self.folder = None

    def has_voice(self, voice):
        return True

    def _serve(self, folder, jobs):
        self.workers += 1
        self.folder = folder
        while True:
            job = jobs.get()
            if job is None:
                return
            time.sleep(0.001)
            (folder / "0.aiff").write_bytes(b"x")
            job["out"], job["rate_hz"] = np.zeros(4), job["rate"]
            job["done"].set()


class RecordingPlayer:
    def __init__(self):
        self.said = []
        self.busy_until = 0.0
        self.now = 0.0
        self.stopped = 0

    def play(self, cue, pan=0.0, volume=1.0):
        return 0.0

    def speak(self, text, rate, voice=None):
        self.said.append(text)
        self.busy_until = self.now + 2.0

    def speaking(self):
        return self.now < self.busy_until

    def stop(self):
        self.stopped += 1
        self.busy_until = 0.0


# --------------------------------------------------------------------------- MixPlayer
def test_closed_mixplayer_ends_its_thread_but_keeps_the_shared_synth():
    synth = FakeSynth()
    before = {t for t in threading.enumerate() if t.name == "repliker"}
    player = MixPlayer(FakeMixer(), synth)
    mine = [t for t in threading.enumerate() if t.name == "repliker" and t not in before]
    assert len(mine) == 1
    player.close()
    mine[0].join(2.0)
    assert not mine[0].is_alive()
    assert not synth.closed                  # voices.backend() delas av hela processen


def test_closed_soundboard_ends_its_player_and_the_synth_still_speaks():
    synth = QuietSynth()
    player = MixPlayer(FakeMixer(), synth)
    worker = [t for t in threading.enumerate() if t.name == "repliker"][-1]
    board = SoundBoard(EventBus(), player)
    assert synth.render(".", "Alva", 180, 22050) is not None
    board.close()
    worker.join(2.0)
    assert not worker.is_alive()
    # Nästa uppdrag och menyns radio använder samma syntes.
    assert synth.render(".", "Alva", 180, 22050) is not None
    again = MixPlayer(FakeMixer(), synth)
    assert again.synth.render(".", "Alva", 180, 22050) is not None
    again.close()
    synth.close()


# --------------------------------------------------------------------------- tal av
def test_speech_off_silences_the_rest_of_a_line_in_parts():
    bus, p = EventBus(), RecordingPlayer()
    board = SoundBoard(bus, p, ru_voice="Milena")
    bus.publish(ReportDelivered(0, Report(t_due=0, speaker="Navigatör", type="x",
                                          role="navigator", text="Jest, kurs 090, fart 5.")))
    t = 0.0
    while not p.said and t < 20:
        p.now = t
        board.update(t)
        t += 0.1
    assert p.said == ["Есть"]
    board.set_level(SILENT)
    assert p.stopped >= 1
    for _ in range(200):
        t += 0.1
        p.now = t
        board.update(t)
    assert p.said == ["Есть"]


# --------------------------------------------------------------------------- MacSynth
def test_macsynth_starts_one_worker_when_rendered_from_many_threads():
    synth = QuietSynth()
    gate = threading.Barrier(8)

    def go():
        gate.wait()
        synth.render(".", "Alva", 180, 22050)

    threads = [threading.Thread(target=go) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(5.0)
    assert synth.workers == 1
    synth.close()


def test_macsynth_removes_its_temp_folder_on_close():
    synth = QuietSynth()
    assert synth.render(".", "Alva", 180, 22050) is not None
    folder = synth.folder
    assert folder is not None and folder.exists()
    thread = synth._thread
    synth.close()
    thread.join(2.0)
    assert not thread.is_alive()
    assert not folder.exists()
    # Syntesen är delad i processen: efter close startar nästa replik en ny tråd.
    assert synth.render(".", "Alva", 180, 22050) is not None
    assert synth.workers == 2
    synth.close()


def test_macsynth_creates_no_temp_folder_until_it_renders():
    synth = QuietSynth()
    assert synth._thread is None and synth.folder is None
    synth.close()
