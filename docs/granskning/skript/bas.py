import sys, os

R=os.environ.get("ROT", os.getcwd())
sys.path[:0]=[R, R+"/tests", R+"/kalibrering"]
os.chdir(R)
from test_samarbete import _pair_sea, _ask, _on, _run, _telegrams
from test_signaler import _radio_sea
from sim import medbatar, samarbete, signaler
from sim.epok import PEACE, CRISIS, WAR
from sim.events import ReportDelivered
from sim.ownship import boat_name
from sim.samarbete import *
from sim.stations.radio import RadioStation
def log(g, tag, out=None, pr=True, only=None):
    def f(e):
        r=e.report
        if only and not any(o in r.type for o in only): return
        if out is not None: out.append((g.now, r.type, r.text))
        if pr: print(f"   [{tag} t={g.now} {g.clock_str()}] {r.type}: {r.text} {str(r.data.get('text',''))[:330]}")
    g.bus.subscribe(ReportDelivered, f)
def hear(sea, th, g):
    for m in th.deliver(sea.world, g.boat): g.station(RadioStation).relayed(m)
__all__=[n for n in dir() if not n.startswith("__")]
