"""En amerikansk ubåt i ytläge på dagen: vad svarar bryggan på signalera S-x?"""
from bas import *
from test_signaler import NOON
from sim.stations.sonar_room import SonarRoom
for key in ("clyde","norska"):
  for s in range(1,9):
    try: sea,games,th=_pair_sea(key,seed=s,nm=8.0)
    except StopIteration: continue
    w=sea.world; g=games[0]; w.env.clock_start=NOON-w.time
    sub=next((v for v in w.contacts if v.kind in ("submarine","ssn","ssbn","polaris")),None)
    if sub: break
  print(key,s,sub and (sub.id,sub.kind))
  if not sub: continue
  a=g.boat.state; a.depth=a.ordered_depth=0.0; a.speed=a.ordered_speed=2.0; g.boat.sys.bridge="manned"
  log(g,"A",only=["bridge."])
  for _ in range(60):
    st=sub.state; st.x,st.y,st.depth=a.x-1.0,a.y,0.0
    if hasattr(st,"ordered_depth"): st.ordered_depth=0.0
    g.tick(); games[1].tick()
  d=g.station(SonarRoom).sensor.designation_of(sub.id); print("   ",d,d and g.knowledge.track(d).classification)
  g.command(f"signalera {d}"); [ (g.tick(),games[1].tick()) for _ in range(5)]
