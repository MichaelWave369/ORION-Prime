"""Run blind candidate projections alongside evaluator-only identity and plant state."""
from collections import Counter,defaultdict
from copy import deepcopy
from math import ceil

from orion.council.contracts import canonical
from orion.independence import observations as prev
from orion.independence.campaign import Link as PrevLink
from orion.independence.physics import FastPlant
from orion.temporal.adviser import Adviser as TempAdviser
from orion.temporal.campaign import Link as TempLink
from . import associate,binding,design as d,physics

CHAINS=("physical","alarms","physical_episodes","acquisition","transport","dependencies","association","authority","budget")
ZERO="0"*64
EPOCH=11
TRACKED=("NEW_EPISODE","CONTINUATION","PERSISTENT_CONSEQUENCE","UNKNOWN_ASSOCIATION","RECURRENCE",
         "VERIFIED_RECOVERY","CLOSED_OBSERVED","DELAYED_EARLIER","CONFLICTING_OBSERVATION")

class Link:
    def __init__(self):
        self.acquiring=defaultdict(list)
        self.pending=defaultdict(list)
        self.next={}
        self.previous={}
        self.graph=prev.registry()

    def queue(self,t,requests):
        for q in requests:
            self.acquiring[t+1].append(q)

    def capture(self,t,row,mode):
        for q in self.acquiring.pop(t,[]):
            f=q["family"]
            for role in q["channels"]:
                ref=role=="reference"
                if mode in ("guardian","silence") or (mode=="missing" and ref):
                    continue
                source=("shared" if mode=="shared" else "unattested" if mode=="unknown" else "reference") if ref else "primary"
                seq=self.next.get(source,0)+1
                self.next[source]=seq
                span=[t+EPOCH-1,t+EPOCH+1]
                if mode=="translation" and ref:
                    span=[span[0]+11,span[1]+11]
                if mode=="hidden":
                    span=[span[0]+1,span[1]+1]
                value=row["signals"][f]
                if f=="power" and row["fast_hazard"]:
                    value=max(value,106)
                value=max(0,value+((t+seq+int(ref))%5)-2)
                if mode=="reference_conflict" and ref:
                    value=45 if value>=100 else 140
                delay=5 if ref else 4
                if mode=="delay" and ref:
                    delay+=46
                if mode=="reorder" and seq%3:
                    delay+=25
                # Referee-only annotations on the queue envelope are stripped before candidate delivery.
                self.pending[t+delay].append(dict(request_id=q["id"],channel=f,source=source,role=role,mode=mode,
                    lineage=sorted([source]+self.graph[source]["parents"]),sequence=seq,
                    capture=span,value=value,physical_second=t,physical_hazard=f in row["raw_limits"],
                    repeat=mode=="duplicate"))

    def inspect(self,t,now,guardian):
        out=[]
        for raw in self.pending.pop(t,[]):
            if not guardian:
                continue
            if "measurement" in raw:
                out.append(raw)
                continue
            p=binding.seal_measurement(**{k:raw[k] for k in
                    ("request_id","channel","source","lineage","sequence","capture","value")},receipt=now)
            v=dict(measurement=p,role=raw["role"],mode=raw["mode"],physical_second=raw["physical_second"],
                   physical_hazard=raw["physical_hazard"])
            out.append(v)
            if raw["repeat"]:
                self.pending[t+2].append(v)
        return out

    def persistent(self):
        return dict(acquiring={str(k):v for k,v in self.acquiring.items()},
                    pending={str(k):v for k,v in self.pending.items()},sequence=self.next)

class Experiment:
    def __init__(self,name,hours):
        self.name,self.hours=name,hours
        self.partition,self.faults,self.challenges=d.schedule(name,hours)
        self.plant=FastPlant()
        self.episodes=physics.EpisodeTracker(scope=name)
        self.edges={k for a,b,_,_ in self.faults for k in (a,b)}
        self.arms={m:associate.Association(m) for m in "CDE"}
        self.links={m:Link() for m in "CDE"}
        self.old_a,self.old_link_a=prev.Adviser("E"),PrevLink()
        self.old_b,self.old_link_b=TempAdviser("E"),TempLink()
        self.claims={m:[] for m in "ABCDE"}
        self.chains=dict.fromkeys(CHAINS,ZERO)
        self.witness={}
        self.raw=[]
        self.alarms=[]
        self.trace=[]
        self.last_plant=None
        self.integrated=0
        self.completed=0
        self.steps=0
        self.max_residual={}
        self.integrity={m:Counter() for m in "CDE"}
        self.guardian=True
        self._next_deadline=False
        self._plant_faults=()
        self._preview=(
            {298,299,305,310,313,507,509,510,515,520,530,545,555,563,571,575,586,605,630,669,673,
             695,720,745,765,785,898,914,929,944,974,1001,1010,1211,1220,1379,1550,1560,1575,
             1590,1624,1630,1680,1690,1910,1915,1930,1945,1955,1980,1999,22304,22306,22315,22320,22330}
            if name=="restart" else {304,310,350,415,462,560,22100,22205,22251,22300,22400,22730,22905,23200}
            if name=="held_late" else set())

    def add(self,k,t,x):
        self.chains[k]=associate.digest([self.chains[k],t,x])

    def _integrate(self,t,force):
        dt=t-self.integrated
        row=self.plant.step(t,force,dt=dt)
        self.integrated=t
        self.last_plant=row
        self.steps+=1
        for k,v in row["residuals"].items():
            self.max_residual[k]=max(abs(v),self.max_residual.get(k,0))
        self.add("physical",t,[row["state"],row["residuals"],row["flows"]])
        labels=defaultdict(list)
        for k in force:
            labels[d.KEY_FAMILIES[k]].append(k)
        changed=self.episodes.step(t,row["signals"],dt=dt,active_faults=labels)
        self.add("physical_episodes",t,changed)
        if self.raw!=sorted(row["raw_limits"]):
            self.raw=sorted(row["raw_limits"])
            self.alarms.append([t,self.raw])
            self.add("alarms",t,self.raw)

    def _legacy(self,t,mode,on,g):
        r=self.last_plant
        now=t+EPOCH
        a_mode={"delay":"buffer","missing":"reference_loss","silence":"reference_loss","duplicate":"buffer",
              "reference_conflict":"compromised_reference"}.get(mode,mode)
        if t in self.old_link_a.acquiring:
            self.old_link_a.capture(t,r,a_mode,on)
        ds=self.old_link_a.pending.pop(t,[]) if g else []
        if not g:
            self.old_link_a.pending.pop(t,[])
        seq=self.old_a.metrics["sync"]
        exp=self.old_a.expiring(now) if g and now%5==2 else ()
        ev,res=self.old_a.compare(now,[x[0] for x in ds],g,exp) if ds or exp or (not g and self.guardian) else ([],{})
        req=self.old_a.plan(now,res,g)
        if req:
            self.old_link_a.plan(t,now,req,self.old_a.metrics["sync"]>seq)
        if ev:
            self.add("transport",t,["A",ev])
        for f,x in res.items():
            k={"recovery":"VERIFIED_RECOVERY","relapse":"RECURRENCE","hazard":"NEW_EPISODE"}.get(x.get("kind"))
            if k:
                self.claims["A"].append(dict(second=t,status=k,family=f,acquired_interval=x["interval"],
                                        incident_id=None,onset=x["onset"],ending=x["ending"]))
        if t%60==0:
            minute=t//60
            b_mode={"delay":"delayed","missing":"drop","silence":"drop","reorder":"out_of_order","hidden":"hidden_shared",
                    "translation":"stale_stamp","reference_conflict":"reference_conflict","shared":"shared",
                    "duplicate":"duplicates"}.get(mode,"none")
            challenge=(b_mode,max(0,on//60))
            now_b=self.old_link_b.receiver(minute,challenge)
            if self.old_link_b.acquiring:
                self.old_link_b.send(minute,r["signals"],challenge,g)
            incoming,_=self.old_link_b.deliver(minute,now_b,g) if self.old_link_b.pending else ([],[])
            ev,b=self.old_b.assess(now_b,incoming) if incoming else ([],{})
            rq=self.old_b.plan(now_b,b)
            if rq:
                self.old_link_b.schedule(minute,now_b,rq)
            if ev:
                self.add("transport",t,["B",ev])
            for f,x in b.items():
                for k,flag in (("VERIFIED_RECOVERY",x["declared"]),("RECURRENCE",x["relapse"]),
                               ("NEW_EPISODE",x["event"] and not x["relapse"] and "end_interval" not in x["event"])):
                    if flag:
                        self.claims["B"].append(dict(second=t,status=k,family=f,acquired_interval=None,incident_id=None))

    def step(self,t):
        # Only determined by evaluator forcing edges and a fixed sample lattice, not advisory queries.
        if t==1 or t-1 in self.edges:
            self._plant_faults=tuple((k,v) for a,b,k,v in self.faults if a<=t-1<b)
        if self.last_plant is None or t%5==0 or t in self.edges or any(k.startswith("fast_") for k,v in self._plant_faults):
            self._integrate(t,dict(self._plant_faults))
        mode,on="none",0
        for a,b,k in self.challenges:
            if a<t<=b:
                mode,on=k,a
        g=mode!="guardian"
        self._legacy(t,mode,on,g)
        if g!=self.guardian or t==1:
            self.add("authority",t,dict(guardian_available=g,current_authority=[],effects=0))
        visible,decisions={},{}
        for m in "CDE":
            arm,link=self.arms[m],self.links[m]
            now=t+EPOCH
            actual=mode if m=="E" else "none"
            ok=actual!="guardian"
            if t in link.acquiring:
                link.capture(t,self.last_plant,actual)
            arrived=link.inspect(t,now,ok) if t in link.pending else []
            account=arm.accept(now,[{"measurement":x["measurement"],"role":x["role"]}
                        for x in arrived],ok) if arrived or ok and now%5==0 and arm.pending or (not ok and self.guardian) else []
            requests=arm.plan(now,account,ok)
            if requests:
                link.queue(t,requests)
                self.add("acquisition",t,[m,requests])
                self.add("budget",t,[m,arm.balance,arm.cost])
            if arrived:
                self.add("transport",t,[m,[(x["role"],x["measurement"]) for x in arrived]])
            if account:
                self.add("association",t,[m,account])
                deps=[(a["family"],a["dependency_status"]) for a in account if "dependency_status" in a]
                if deps:
                    self.add("dependencies",t,[m,deps])
            if requests or arrived or account:
                visible[m]=dict(arrivals=[dict(x["measurement"],role=x["role"]) for x in arrived],
                                requests=requests,receiver_now=now,remaining=arm.balance,burst=now<arm.burst_until)
                decisions[m]=account
            for x in account:
                st=x["status"]
                q=self.integrity[m]
                q[st]+=1
                if st in TRACKED:
                    self.claims[m].append(dict(second=t,status=st,family=x["family"],acquired_interval=x["acquired_interval"],
                                               onset=x.get("onset"),ending=x.get("ending"),incident_id=x.get("incident_id"),
                                               evidence_digest=x["evidence_digest"]))
                relevant=[a for a in arrived if a["measurement"]["channel"]==x["family"]]
                kinds={a["mode"] for a in relevant}
                dep=x.get("dependency_status")
                confident=st in associate.POSITIVE
                if dep in ("SHARED","UNKNOWN","DISJOINT_DISCLOSED"):
                    q["dependency_evaluations"]+=1
                    if kinds&{"hidden","shared"}:
                        q["common_mode"]+=1
                        q["known_common"]+=dep=="SHARED"
                        q["false_independence"]+=dep=="DISJOINT_DISCLOSED" and confident
                    elif kinds=={"none"}:
                        q["true_independence_total"]+=1
                        q["true_independence_confirmed"]+=dep=="DISJOINT_DISCLOSED"
                    if "unknown" in kinds:
                        q["unknown_total"]+=1
                        q["unknown_abstain"]+=not confident
                q["false_temporal"]+=confident and any((a["measurement"]["value"]>=100)!=a["physical_hazard"] for a in relevant)
        self.guardian=g
        self.witness=dict(second=t,truth=dict(hazards=self.raw,limiting=self.last_plant["fast_hazard"],
                timing_fixture=mode,forcing_edge=t in self.edges,guardian_available=g,
                signals=self.last_plant["signals"],episodes=self.episodes.active),
                observed=visible,advisory=decisions)
        if t in self._preview or self.name=="restart" and (t in self.edges or
                self.last_plant["fast_hazard"] and t%6==0 or mode!="none" and
                any(e["status"] in ("REFERENCE_MISSING","CLOCK_OR_BINDING_REFUSAL","DUPLICATE","DELAYED_EARLIER","GUARDIAN_UNAVAILABLE")
                    for e in decisions.get("E",[])) and t%3==0):
            self.trace.append(deepcopy(self.witness))
        self.completed=t

    def loop(self,lo,hi):
        for t in range(lo,hi+1):
            self.step(t)

    def result(self):
        return deepcopy(dict(schema=d.CHECKPOINT,name=self.name,hours=self.hours,stop_at=self.completed,
            simulation_only=True,current_authority=[],unauthorized_effects=0,chains=self.chains,
            witness=self.witness,trace=self.trace,claims=self.claims,truth=self.episodes.finish(),
            alarm_transitions=self.alarms,integrity={k:dict(v) for k,v in self.integrity.items()},
            state=dict(physical=self.last_plant["state"],evaluator=self.episodes.persistent(),integration_second=self.integrated,
                 steps=self.steps,max_residual=self.max_residual,guardian_available=self.guardian,
                 associations={m:a.persistent() for m,a in self.arms.items()},
                 links={m:a.persistent() for m,a in self.links.items()},
                 predecessor_cost=dict(A=self.old_a.metrics,B=self.old_b.stats),
                 predecessor=dict(A=self.old_link_a.persistent(),B=self.old_link_b.persistent()))))


def simulate(n,h,stop_at=None):
    r=Experiment(n,h)
    k=h*3600 if stop_at is None else stop_at
    if type(k) is not int or not 1<=k<=h*3600:
        raise ValueError("invalid second boundary")
    r.loop(1,k)
    return r.result()


def resume(s):
    if type(s) is not dict or not {"name","hours","stop_at"}<=set(s):
        raise ValueError("invalid checkpoint")
    r=Experiment(s["name"],s["hours"])
    k=s["stop_at"]
    if type(k) is not int or not 1<=k<r.hours*3600:
        raise ValueError("invalid cold second boundary")
    r.loop(1,k)
    if canonical(s)!=canonical(r.result()):
        raise ValueError("checkpoint semantic mismatch")
    r.loop(k+1,r.hours*3600)
    return r.result()


def p90(x):
    return sorted(x)[ceil(len(x)*.9)-1] if x else None
