from bas import *
from test_signaler import _surfaced, MIDNIGHT
print("=== natten: ja på rådet om lampan")
sea,(g,o),th,(mine,theirs)=_surfaced(clock=MIDNIGHT,nm=1.5)
log(g,"A",only=["bridge."])
for _ in range(60):
    _run((g,o),1)
    s=g.active_suggestion()
    if s and "signalera" in s[0]:
        for tr in g.knowledge.tracks.values(): print("   plottet:",tr.designation,tr.classification)
        print("   ja t=",g.now); g.command("ja"); break
_run((g,o),30)
