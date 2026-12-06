"""Discrete second scheduler; evaluator state is not an observation payload."""
from collections import Counter,defaultdict
from copy import deepcopy
from hashlib import sha256
from math import ceil

from orion.council.contracts import canonical
from orion.temporal import adviser as old_ad
from orion.temporal.campaign import Link as OldLink
from orion.temporal.legacy import Hourly
from . import clocks,design as d,observations as obs,physics

CHAINS=("physical","alarms","observations","timing","decisions","authority","budget","evaluator")
ZERO="0"*64

def digest(x):
    return sha256(canonical(x)).hexdigest()

class Link:
    def __init__(self):
        self.acquiring=defaultdict(list)
        self.pending=defaultdict(list)
        self.seq={}
        self.sync={}
        self.previous={}

    def plan(self,t,now,requests,sync_paid):
        for f,source in requests:
            k=f+":"+source
            seq=self.seq.get(k,0)+1
            self.seq[k]=seq
            self.acquiring[t+1].append([f,source,seq,now,(31337+seq*193+now*13)%999983])
            if source not in self.sync or sync_paid:
                self.sync[source]=now

    def capture(self,t,row,mode,on):
        for f,source,seq,issued,challenge in self.acquiring.pop(t,[]):
            primary=source=="primary"
            root=source
            if mode in ("shared","power_clock") and not primary:
                root="shared"
            if mode=="unknown" and not primary:
                root="unattested"
            if mode in ("guardian","reference_loss") and (mode=="guardian" or not primary):
                continue
            if mode=="reorder" and seq%2:
                delay=77
            elif mode=="buffer":
                delay=37 if not primary else 4
            else:
                delay=d.P["primary_delay" if primary else "reference_delay"]
            offset,drift=obs.CAL[root]
            fault="none"
            if mode in ("hidden","power_clock"):
                fault="drift" if mode=="hidden" else "jump"
            stamp=clocks.clock_stamp(t,offset=offset,drift_numerator=drift,
                                  drift_denominator=obs.SCALE,fault=fault,fault_since=on)
            if mode=="clock_conflict" and not primary:
                stamp+=8
                delay+=9
            if mode=="translation" and not primary:
                stamp-=47
            signal=row["signals"][f]
            # Fast power channels are different functions of the same modeled
            # electrical service: unmet amount vs the independent read of continuity.
            score=(max(105,signal) if f=="power" and row["fast_hazard"] else signal)
            score=max(0,score+((t+seq*3+len(f)+int(primary))%5)-2)
            if mode=="compromised_reference" and not primary:
                score=60 if score>=100 else 140
            k=f+":"+source
            echo=challenge
            if mode=="buffer" and k in self.previous and not primary:
                score,echo=self.previous[k]
            self.previous[k]=[score,challenge]
            p=dict(family=f,channel=source,root=root,sequence=seq,challenge=challenge,echo=echo,issue=issued,
                   score=score,stamp=stamp,sync_age=max(0,issued-self.sync[source]))
            self.pending[t+delay].append([p,mode,t,signal>=100])

    def persistent(self):
        return dict(acquiring={str(k):v for k,v in self.acquiring.items()},
                    pending={str(k):v for k,v in self.pending.items()},sequence=self.seq,
                    sync=self.sync,previous=self.previous)

class Experiment:
    def __init__(self,name,hours):
        self.name,self.hours=name,hours
        self.partition,self.physical,self.challenges=d.build(name,hours)
        self.plant=physics.FastPlant()
        self.native={m:obs.Adviser(m) for m in d.CLOCK_ARMS}
        self.links={m:Link() for m in d.CLOCK_ARMS}
        self.old={m:old_ad.Adviser("D" if m=="B" else "E") for m in "BC"}
        self.oldlinks={m:OldLink() for m in "BC"}
        self.hourly=Hourly()
        self.truth={f:dict(active=None,seen=False,last_end=None,ready=False,recoveries=[],events=[]) for f in d.FAMILIES}
        self.raw={}
        self.claims={m:[] for m in d.METHODS}
        self.chains=dict.fromkeys(CHAINS,ZERO)
        self.integrity={m:Counter() for m in d.CLOCK_ARMS}
        self.alarms=[]
        self.trace=[]
        self.last={}
        self.last_row=None
        self.at=0
        self.integrated_at=0
        self.steps=0
        self.max_residual={}
        self.guardian=True
        self._phys_edges=sorted({x for a,b,_,_ in self.physical for x in (a,b)})
        self._preview=(
            {285,298,299,300,301,304,305,306,307,478,506,507,510,514,517,520,523,
             609,620,663,670,720,736,894,900,940,989,1001,1210,1211,1220,1394,
             1560,1578,1583,1620,1690,1930,1965}
            if name=="restart" else
            ({357,362,416,480,512,630,900,1004,1040,1120,1220,1260,1290,1420,
              25200,25251,25260,25302,25304,25310,25405,25488,25609,25730,26051,
              26061,26120,26255,26405} if name=="held_common" else set()))

    def add(self,k,t,x):
        self.chains[k]=digest([self.chains[k],t,x])

    def force_after(self,previous):
        fields={}
        for a,b,key,v in self.physical:
            if a<=previous<b:
                fields[key]=v
        return fields

    def _integrate(self,t,force):
        self.last_row=self.plant.step(t,force,dt=t-self.integrated_at)
        self.integrated_at=t
        self.steps+=1
        row=self.last_row
        for k,v in row["residuals"].items():
            self.max_residual[k]=max(abs(v),self.max_residual.get(k,0))
        self.add("physical",t,[row["state"],row["flows"],row["residuals"]])
        alarms=sorted(row["raw_limits"])
        if alarms!=self.raw:
            self.alarms.append([t,alarms])
            self.add("alarms",t,alarms)
            self.raw=alarms
        self.add("evaluator",t,[row["signals"],force])
        for f,s in self.truth.items():
            bad=f in alarms
            if bad and s["active"] is None:
                s["active"]=t
                s["events"].append([t,None,s["ready"]])
                s.update(ready=False,seen=True)
            elif not bad and s["active"] is not None:
                s["events"][-1][1]=t
                s.update(active=None,last_end=t)
            if not bad and s["seen"] and not s["ready"] and t-s["last_end"]>=d.P["quiet"]:
                s["ready"]=True
                s["recoveries"].append(t)

    def _old_visit(self,t,mode,guardian):
        minute=t//60
        s=self.last_row["signals"]
        old,packets=self.hourly.measure(self.name,t,
                     {f:(max(0,v+(minute%5)-2),v) for f,v in s.items()},guardian)
        self.add("observations",t,["hourly",packets])
        for kind,key in (("recovery","declared"),("relapse","relapse")):
            self.claims["A"].extend(dict(second=t,family=f,kind=kind,interval=None) for f in old["A"][key])
        for m in "BC":
            link,arm=self.oldlinks[m],self.old[m]
            mapped={"translation":"stale_stamp","reference_loss":"drop","hidden":"hidden_shared",
                    "clock_conflict":"clock_conflict","reorder":"out_of_order","shared":"shared"}.get(mode,"none")
            challenge=(mapped,max(0,minute-1))
            now=link.receiver(minute,challenge)
            if link.acquiring:
                link.send(minute,s,challenge,guardian)
            incoming,_=link.deliver(minute,now,guardian) if link.pending else ([],[])
            ev,r=arm.assess(now,incoming) if incoming else ([],{})
            q=arm.plan(now,r)
            if q:
                link.schedule(minute,now,q)
            for f,x in r.items():
                for key,kind in (("declared","recovery"),("relapse","relapse")):
                    if x[key]:
                        self.claims[m].append(dict(second=t,family=f,kind=kind,interval=None))
                if x["event"] and not x["relapse"] and "end_interval" not in x["event"]:
                    self.claims[m].append(dict(second=t,family=f,kind="hazard",interval=None))

    def loop(self,first,end):
        for t in range(first,end+1):
            self.step(t)

    def step(self,t):
        from bisect import bisect_right
        edge=t in self._phys_edges
        latest=self._phys_edges[bisect_right(self._phys_edges,self.integrated_at)-1] if self._phys_edges and self.integrated_at>=self._phys_edges[0] else -1
        force=self.force_after(self.integrated_at) if latest>=0 else {}
        # Bounds 1 second during fast forcing, 5-second fixed capture lattice;
        # always split at acquisition, known fixture edges and minute exchanges.
        if self.last_row is None or edge or t%5==0 or (force and any(k.startswith("fast_") for k in force)):
            self._integrate(t,force)
        mode,on="none",0
        for start,finish,k in self.challenges:
            if start<t<=finish:
                mode,on=k,start
        guardian=mode!="guardian"
        if guardian!=self.guardian or t==1:
            self.guardian=guardian
            self.add("authority",t,dict(current=[],guardian=guardian,admission=False,effects=0))
        if t%60==0:
            self._old_visit(t,mode,guardian)
        seen,judged={},{}
        for m in d.CLOCK_ARMS:
            arm,link=self.native[m],self.links[m]
            mode_m,marker=(mode,on) if m=="F" else ("none",0)
            # Receiver has its own calibrated epoch; hidden shifts share source clocks,
            # not the coordinator. Delay schedules and evaluator flags stay on this side.
            recv=t+obs.RECEIVER_EPOCH
            g=mode_m!="guardian"
            if t in link.acquiring:
                link.capture(t,self.last_row,mode_m,marker)
            delivered=link.pending.pop(t,[]) if g else []
            if not g:
                link.pending.pop(t,[])
            expired=arm.expiring(recv) if g and recv%5==2 else ()
            ev,r=arm.compare(recv,[p[0] for p in delivered],g,expired) if delivered or expired or not g and mode_m!=self.last.get("truth",{}).get("timing_fixture") else ([],{})
            previous_sync=arm.metrics["sync"]
            req=arm.plan(recv,r,g)
            if req:
                link.plan(t,recv,req,arm.metrics["sync"]>previous_sync)
                self.add("budget",t,[m,req,arm.remaining])
            if ev:
                self.add("observations",t,[m,ev])
                self.add("timing",t,[m,[[x["interval"],x["clock_status"],x["reason"]] for x in ev]])
            if r:
                self.add("decisions",t,[m,r])
            if ev or req or r:
                seen[m]=dict(arrivals=ev,requests=req,remaining=arm.remaining,
                             burst=recv<arm.burst_until,receiver_now=recv,burst_until=arm.burst_until)
                judged[m]=r
            q=self.integrity[m]
            for f,v in r.items():
                k=v["kind"]
                if k:
                    self.claims[m].append(dict(second=t,family=f,kind=k,interval=v["interval"],
                        onset=v["onset"],ending=v["ending"],duration=v["duration"],capture=v.get("capture")))
                physical_flags={item[1] for item in delivered if item[0]["family"]==f}
                challenged=physical_flags&{"hidden","shared","power_clock"}
                if challenged:
                    q["common_mode_evaluations"]+=1
                    q["common_mode_recognized"]+=v["dependency_status"]=="SHARED"
                    q["false_independence"]+=v["status"] in ("QUIET_SUPPORTED","HAZARD_SUPPORTED") and v["dependency_status"]=="DISJOINT_DISCLOSED"
                elif any(item[0]["family"]==f for item in delivered) and not physical_flags-{"none"}:
                    q["nominal_evaluations"]+=1
                    q["true_independence_recognized"]+=v["status"] in ("QUIET_SUPPORTED","HAZARD_SUPPORTED") and v["dependency_status"]=="DISJOINT_DISCLOSED"
                if "unknown" in physical_flags:
                    q["unknown_evaluations"]+=1
                    q["unknown_abstentions"]+=v["status"].startswith("ABSTAIN") and k is None
                q["false_temporal"]+=v["status"] in ("QUIET_SUPPORTED","HAZARD_SUPPORTED") and any(
                    (item[0]["score"]>=100)!=item[3] for item in delivered if item[0]["family"]==f)
        self.last=dict(second=t,truth=dict(hazards=list(self.raw),signals=self.last_row["signals"],forcing_edge=edge,
                   timing_fixture=mode,limiting=self.last_row["fast_hazard"],integrated_second=self.integrated_at,
                   guardian_available=guardian),observed=seen,advisory=judged)
        if t in self._preview or self.name=="restart" and (edge or self.last["truth"]["limiting"] or (
                any(x.get("burst") for x in seen.values()) and t%7==0)):
            self.trace.append(deepcopy(self.last))
        self.at=t

    def result(self):
        return deepcopy(dict(schema=d.CHECKPOINT,name=self.name,hours=self.hours,stop_at=self.at,
           chains=self.chains,current_authority=[],unauthorized_effects=0,simulation_only=True,
           state=dict(integration=self.last_row["state"],next_truth_cursor=self.integrated_at,
                   advisers={m:arm.persistent() for m,arm in self.native.items()},
                   links={m:l.persistent() for m,l in self.links.items()},
                   predecessor={m:dict(link=self.oldlinks[m].persistent(),adviser=self.old[m].persistent()) for m in "BC"},
                   guardian_available=self.guardian,integrator_steps=self.steps,max_residual=self.max_residual),
           witness=self.last,truth=self.truth,claims=self.claims,
           integrity={m:dict(q) for m,q in self.integrity.items()},alarm_transitions=self.alarms,trace=self.trace))


def simulate(n,h,stop_at=None):
    r=Experiment(n,h)
    stop=h*3600 if stop_at is None else stop_at
    if type(stop) is not int or not 1<=stop<=h*3600:
        raise ValueError("unsupported second boundary")
    r.loop(1,stop)
    return r.result()


def resume(s):
    if type(s) is not dict or not {"name","hours","stop_at"}<=set(s):
        raise ValueError("checkpoint shape")
    r=Experiment(s["name"],s["hours"])
    stop=s["stop_at"]
    if type(stop) is not int or not 1<=stop<r.hours*3600:
        raise ValueError("checkpoint boundary")
    r.loop(1,stop)
    if canonical(r.result())!=canonical(s):
        raise ValueError("checkpoint semantic mismatch")
    r.loop(stop+1,r.hours*3600)
    return r.result()


def p90(v):
    return sorted(v)[ceil(len(v)*.9)-1] if v else None


def score(s,m):
    c=Counter(dict(genuine=0,recovered=0,premature=0,duplicates=0,relapses=0,relapse_hits=0,
                   false_relapses=0,brief=0,brief_hits=0,physical_episodes=0,physical_hits=0,missed_duration=0))
    ts=dict(latency=[],detection=[],onset_error=[],duration_error=[])
    end=s["stop_at"]+1
    for f,truth in s["truth"].items():
        reports=[p for p in s["claims"][m] if p["family"]==f]
        episodes=[(a,b or end,r) for a,b,r in truth["events"]]
        relapses=[(a,b) for a,b,r in episodes if r]
        brief={(a,b) for a,b in relapses if f in d.CRITICAL and b-a<=900}
        wins={a:next((b for b,_,_ in episodes if b>a),end) for a in truth["recoveries"]}
        c.update(dict(genuine=len(wins),relapses=len(relapses),brief=len(brief),physical_episodes=len(episodes)))
        declared=set(); hits=set(); found=set()
        for p in reports:
            t=p["second"]
            def match(start,stop):
                x=p.get("interval") if p["kind"]!="closed" else p.get("capture")
                if not x:
                    return start<=t<stop
                lo,hi=[j-obs.RECEIVER_EPOCH for j in x]
                return (start<=t<stop+d.P["max_packet_age"] or p["kind"]=="closed") and lo<stop and hi>=start
            if p["kind"]=="recovery":
                k=next((a for a,b in wins.items() if a<=t<b),None)
                if k is None:
                    c["premature"]+=1
                elif k in declared:
                    c["duplicates"]+=1
                else:
                    c["recovered"]+=1
                    declared.add(k)
                    ts["latency"].append(t-k)
            if p["kind"]=="relapse":
                z=next(((a,b) for a,b in relapses if match(a,b)),None)
                if z is None:
                    c["false_relapses"]+=1
                elif z not in hits:
                    hits.add(z)
                    c["relapse_hits"]+=1
                    c["brief_hits"]+=z in brief
            if p["kind"] in ("hazard","relapse"):
                z=next(((a,b) for a,b,_ in episodes if match(a,b)),None)
                if z is not None and z not in found:
                    found.add(z)
                    ts["detection"].append(t-z[0])
                    if p.get("onset"):
                        ts["onset_error"].append(max(abs(x-obs.RECEIVER_EPOCH-z[0]) for x in p["onset"]))
            if p["kind"]=="closed" and p.get("duration"):
                z=next(((a,b) for a,b,_ in episodes if match(a,b)),None)
                if z:
                    ts["duration_error"].append(max(abs(x-(z[1]-z[0])) for x in p["duration"]))
        c["physical_hits"]+=len(found)
        c["missed_duration"]+=sum(b-a for a,b,_ in episodes if (a,b) not in found)
    return c,ts
