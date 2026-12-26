import sys; sys.argv=[sys.argv[0]]+sys.argv[1:]
exec(open("ARBETE/fara_ur/kor.py").read().split('if __name__')[0])
from sim.stations.officer import OfficerStation
from sim.stations.engineering import EngineeringStation
from sim.stations.navigation import NavigationStation
from sim.stations.torpedo_room import TorpedoRoom
from sim import acoustics
def diag(g):
    o=g.station(OfficerStation);e=g.station(EngineeringStation);s=g.station(SonarRoom);n=g.station(NavigationStation);t=g.station(TorpedoRoom);st=g.boat.state
    d=dict(layer=s.layer_depth(),env_layer=getattr(g.world.env.profile,"layer_depth",None),limit=n.depth_limit(),hull=e.hull_depth(),target=s.evasive_target(),sprint=e.sprint(),slip=e.slip_away(st.ordered_depth),
     lift=e._lift_order(),plan=o._shake_plan("charges"),plan0=o._shake_plan(None),cav=round(acoustics.cavitation_speed(st.ordered_depth),1),shake=(o._shake_order,g.now-o._shake_depth[0]),
     settle=bool(g.boat.sys.settle),bottom=g.boat.sys.on_bottom,decoys=t.decoys,decoy_ask=g.now-t._decoy_ask,decoy_sug=g.now-t._suggested.get("decoy",-10**9),
     layer_ago=g.now-(s._suggested.get("layer") or -10**9),step=str(g.step()),errand=s.mast_errand(),awaits=s._awaits_staff(),within3=s.ping_within(3,60),unwanted=s._layer_unwanted())
    return d
f1=HavsOrakel.flag
def flag2(s,kind,text,**k):
    if kind=="fara_utan_råd": print("DIAG",s.g.boat.id,s.g.now,text,diag(s.g),flush=True)
    return f1(s,kind,text,**k)
HavsOrakel.flag=flag2
c0=HavsOrakel._charge
def charge(s,e):
    c0(s,e)
    if e.real and e.near and s.g.now-getattr(s,"_dc",-999)>60: s._dc=s.g.now; print("  BOMB",s.g.boat.id,s.g.now,{k:v for k,v in diag(s.g).items() if k in("limit","sprint","slip","lift","plan","settle","bottom")},s.g.boat.sys.reactor,flush=True)
HavsOrakel._charge=charge
j=sys.argv[1:-1]
if j[0]=="par": rows=[skytt.run_pair((j[1],j[2],"ja",int(j[3]),4.0))]
else:
    import overgangar
    rows=overgangar.run((j[1],j[2],j[3],int(j[4]),tuple(j[5].split(",")),tuple(j[6].split(",")),True))
for r in rows: print(r["key"],r["out"],[a["text"] for a in r["larm"]])
