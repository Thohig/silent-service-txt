"""Ljudets tangenter.

`ctrl+l` (l som i ljud) gäller bredvid `ctrl+t`, eftersom webbläsare på Windows och Linux själva tar `ctrl+t`
(ny flik). Texterna i terminalen visar `ctrl+t`, webbklientens `ctrl+l` (`web/exportera.py`).
"""
from __future__ import annotations

SOUND_KEYS = "ctrl+t,ctrl+l"                  # bindningen (ui/app.py)
SOUND_KEY = "ctrl+t"                          # den texterna visar
CLIENT_SOUND_KEY = "ctrl+l"                   # den webbklientens texter visar
