import sys, json, time
D="ARBETE/fara_ur"
R=D+"/spel"; sys.path[:0]=[R,R+"/kalibrering"]
import skytt
from skytt import *
from sim.stations.officer import OfficerStation
from sim.stations.evasion import EvasionMixin
from sim.stations.engineering import EngineeringStation
from sim.stations.navigation import NavigationStation
from sim import acoustics
from sim.advice import Level

V=[""]
plan0=EvasionMixin._shake_plan
def plan(self,cause):
    r=plan0(self,cause)
    if r is None and "K" in V[0] and self.game.knowledge.hunted(self.now) and not self.own.sys.settle and not self.own.sys.on_bottom and not self.own.surfaced and not self.game.knowledge.torpedo_alarm(self.now):
        c=self._away_course()
        if c is not None:
            k=self.game.knowledge
            return f"kurs {c:03d}",{"depth":None,"cause":cause,"pinged":k.hunt_t<=k.pinged_t or self.now-k.pinged_t<=300,"course":c}
    return r
EvasionMixin._shake_plan=plan
tick0=EngineeringStation.update
def tick(self,*a):
    r=tick0(self,*a)
    s,k=self.own.sys,self.game.knowledge
    if "B" in V[0] and k.hunted(self.now) and (s.settle or s.on_bottom) and k.charged_close(self.now,60) and not k.torpedo_alarm(self.now) and self._lift_order() is None:
        lim=self.game.station(NavigationStation).depth_limit()
        lim=self.hull_depth() if lim is None else min(lim,self.hull_depth())
        sp=min(int(acoustics.cavitation_speed(lim))-1,int(self.own.turbine_max_speed() if self.own.power else self.own.max_speed()))
        if sp>=(5 if self.own.power else 2): self.suggest("lift","eng.suggest.lift",{"depth":lim,"speed":sp,"depth_ok":False},order=f"djup {lim:.0f}, "+("turbin, " if self.own.power else "")+f"fart {sp}",cooldown=300,alarm=True,level=Level.ESCAPE)
    return r
EngineeringStation.update=tick
def one(kind,phase,seed):
    g=sea_game(TASKS[kind][0],seed,phase); a=g.scenario.theatre.assignment(g.boat)
    def keep(): a.entry,a.next_at=False,10**9
    cap=sea_bot("ja",seed); cap.begin(g); keep(); V[0]=""
    skytt._play(g,cap,None,FORE_S,keep=keep); st=None; w=0
    while w<OFFER_S and not g.over:
        st=json.dumps(g.to_state())
        if offer(g,kind) is not None: break
        st=None; skytt._play(g,cap,None,300,keep=keep); w+=300
    if st is None: print(kind,seed,"gick inte"); return
    for v in ("","K","B","KB"):
        V[0]=v; x=Game.from_state(json.loads(st)); a=x.scenario.theatre.assignment(x.boat)
        def keep2(): a.entry,a.next_at=False,10**9
        keep2(); offer(x,kind); o=HavsOrakel(x,says_yes=True); o.entered_t=-10**9; cap=sea_bot("ja",seed); cap.begin(x)
        n={"dam":0,"kurs":0,"lift":0,"near":0,"bott":0}
        def heard(e):
            t=e.report.type
            n["dam"]+=t in("damage","damage.more"); n["kurs"]+=t=="off.suggest.shake" and e.report.data.get("order","").startswith("kurs"); n["lift"]+=t=="eng.suggest.lift"
        x.bus.subscribe(ReportDelivered,heard)
        def ch(e):
            if e.real and e.near: n["near"]+=1; n["bott"]+=bool(x.boat.sys.settle or x.boat.sys.on_bottom)
        from sim.events import ChargeHeard
        x.bus.subscribe(ChargeHeard,ch)
        t0=x.now; skytt._play(x,cap,o,int(2.5*3600),keep=keep2)
        print(json.dumps({"k":kind,"s":seed,"v":v or "bas","sunk":bool(x.boat.sunk),"min":(x.now-t0)//60,"hunt":o.measure["jagad"]//60,"klara":o.measure["klara"],**n,"fara":[l[2][:60] for l in o.larm if l[0]=="fara_utan_råd"]},ensure_ascii=False),flush=True)
        if v=="" and n["near"]==0: break
for s in range(int(sys.argv[1]),int(sys.argv[2])+1):
    for k in sys.argv[3].split(","): one(k,"krig",s)
print("KLART")
