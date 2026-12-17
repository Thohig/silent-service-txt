"""Tangenter som beror på var spelet körs.

I webbläsaren (Pyodide) tar Chrome, Edge och Firefox på Windows och Linux själva `ctrl+t` (ny flik)
innan sidan får den, så ljudet har `ctrl+l` (l som i ljud) också; båda gäller överallt, och texterna
visar den som fungerar där spelet körs.
"""
from __future__ import annotations

import sys

WEB = sys.platform == "emscripten"
SOUND_KEYS = "ctrl+t,ctrl+l"                  # bindningen (ui/app.py)
SOUND_KEY = "ctrl+l" if WEB else "ctrl+t"     # den texterna visar
