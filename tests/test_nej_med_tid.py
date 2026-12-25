"""Serverns nej som gäller till en tid (UT1, `server/app.py` `Until`): koden, tiden och mallen bredvid texten i UTC. Klienten skriver
tiden i webbläsarens egen klocka (`web/client/test/besked.test.ts`)."""
import json
import re
import time
from pathlib import Path

import pytest
from test_mot_sabotage import lobby  # noqa: F401  (fixturen)
from websockets.sync.client import connect as ws_connect

from server.app import banned, recalled
from server.hemkallade import BAN_REASON
from server.sparrar import Ban
from server.spelare import new_key, owner

ORIGIN = "https://thohig.github.io"
ROOT = Path(__file__).resolve().parents[1]


def test_the_refusals_carry_the_code_the_time_and_the_template_beside_the_old_text():
    b = Ban("spelare", "a" * 16, 1_797_861_900.0, 0.0, BAN_REASON)
    for no, kod in ((banned(b), "sparrad"), (recalled(b.till), "hemkallad")):
        assert no.more["kod"] == kod and no.more["till"] == b.till
        assert "UTC" not in no.more["mall"] and no.more["mall"].count("{tid}") == 1
        assert re.sub(r"den \d+ \w+ kl\. \d\d\.\d\d \(UTC\)", "{tid}", str(no)) == no.more["mall"]
    assert banned(b).more["mall"].endswith(f": {BAN_REASON}")
    b.skal = "administratörens ord"
    assert b.skal not in json.dumps(banned(b).more, ensure_ascii=False)


def test_the_client_knows_the_codes_and_the_beginnings_of_the_same_refusals():
    src = (ROOT / "web/client/src/besked.ts").read_text()
    koder = set(re.findall(r'"(\w+)"', src[src.index("SLUTKODER"):src.index("]);")]))
    slut = (ROOT / "web/client/src/anslutning.ts").read_text()
    slut = re.findall(r'"([^"]+)"', slut[slut.index("const SLUTGILTIGA"):slut.index("];", slut.index("const SLUTGILTIGA"))])
    for no in (recalled(1.0), banned(Ban("spelare", "a" * 16, 1.0, 0.0))):
        assert no.more["kod"] in koder
        assert any(str(no).startswith(p) for p in slut), str(no)        # en äldre sida känner bara början


@pytest.mark.slow
def test_over_the_net_the_ban_and_the_recall_come_with_the_time(lobby):  # noqa: F811
    addr, srv = lobby
    for add, kod in ((lambda h: srv._recalled(h), "hemkallad"), (lambda h: srv.bans.add("spelare", h[:16], 3600, "x"), "sparrad")):
        key = new_key()
        add(owner(key))
        with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
            ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
            msg = json.loads(ws.recv(timeout=30))
        assert msg["kod"] == kod and msg["till"] > time.time() and "(UTC)" in msg["error"] and "{tid}" in msg["mall"]
