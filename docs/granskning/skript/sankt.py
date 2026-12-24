from bas import *
def sink(o): o.boat.sys.hull=0.0
print("=== signal till nyss sänkt båt")
sea,(g,o),th=_radio_sea(); w=sea.world
_run((g,o),5); log(g,"A",only=["radio."])
print("   sänks t=",g.now); sink(o); _run((g,o),15); print("   over",o.over,w.boat_outcomes.get(o.boat.id))
g.boat.state.depth=15.0
g.command(f"signal {boat_name(o.boat.id)} jagad")
_run((g,o),60); hear(sea,th,g); _run((g,o),8); print("   t",g.now)
print("=== kamraten sänks")
sea,(g,o),th,p=_on(GUARD)
_run((g,o),30); log(g,"A",only=["message"]); t=g.now; sink(o); print("   sänkt t=",t); _run((g,o),60); print("   ",p)
