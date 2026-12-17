"""Textual-gränssnitt. Pratar med simuleringen via sim.game.Game och dess händelsebuss."""

import os

# Textual tonar "dim" mot bakgrunden; standard 66 % gav etiketterna (dim över #7f9a80) kontrast 3,4 mot
# bakgrunden. 80 % ger 4,4, och dämpad vanlig text 7,9 mot den ljusa 12. Måste sättas innan Textual importeras.
os.environ.setdefault("TEXTUAL_DIM_FACTOR", "80")
