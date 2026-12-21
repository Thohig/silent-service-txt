"""Kortbilden (`kalibrering/kortbild.py`): ett områdes kort som PNG, utan andra bibliotek än numpy och zlib."""
import struct
import zlib

import numpy as np
import pytest

from kalibrering.kortbild import FONT, LAND, Canvas, draw, parse_time, write_png


def _read_png(path) -> np.ndarray:
    """PNG-filen tillbaka till RGB (bara det `write_png` skriver: 8 bitar RGB, filter 0)."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, w, h = 8, b"", 0, 0
    while pos < len(data):
        n, tag = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        assert zlib.crc32(tag + body) & 0xFFFFFFFF == struct.unpack(">I", data[pos + 8 + n:pos + 12 + n])[0]
        if tag == b"IHDR":
            w, h = struct.unpack(">II", body[:8])
        elif tag == b"IDAT":
            idat += body
        pos += 12 + n
    raw = np.frombuffer(zlib.decompress(idat), dtype=np.uint8).reshape(h, 1 + 3 * w)
    assert not raw[:, 0].any()
    return raw[:, 1:].reshape(h, w, 3)


def test_png_round_trip(tmp_path):
    c = Canvas(20, 10)
    c.line(0, 0, 19, 9, (255, 0, 0))
    c.text(1, 1, "K-114 Å", (0, 0, 255))
    write_png(tmp_path / "x.png", c.img)
    assert (_read_png(tmp_path / "x.png") == c.img).all()


def test_font_has_the_swedish_letters_and_digits():
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ0123456789":
        assert ch in FONT and len(FONT[ch]) == 7


@pytest.mark.parametrize("area", ["karibien", "clyde"])
def test_draws_the_area(tmp_path, area):
    out = draw(area, seed=1, size=240, out=tmp_path / f"{area}.png", quiet=True)
    img = _read_png(out)
    assert img.shape[1] == 240 and img.shape[0] > 240           # kartan och förklaringen under
    chart = img[:240]
    land = (chart == np.array(LAND, np.uint8)).all(axis=2).mean()
    if area == "clyde":
        assert land > 0.3                                       # firthen mellan land
    assert len(np.unique(chart.reshape(-1, 3), axis=0)) > 20    # botten i färg, lederna, märkena


def test_time_spec():
    assert parse_time(None, 0) == 0
    assert parse_time("2h30m", 0) == 9000
    assert parse_time("90m", 0) == 5400
    assert parse_time("3600", 0) == 3600
    assert parse_time("08:00", 6 * 3600 + 30 * 60) == 90 * 60
    assert parse_time("06:00", 6 * 3600 + 30 * 60) == 23 * 3600 + 30 * 60
    with pytest.raises(SystemExit):
        parse_time("sex timmar", 0)
