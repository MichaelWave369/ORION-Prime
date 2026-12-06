"""A single authoritative physical trajectory projected to all six advisory arms."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from math import ceil

from orion.council.contracts import canonical
from . import design as d
from .adviser import Adviser
from .clocks import clock_stamp,clock_bounds
from .legacy import Hourly
from .plant import Plant

CHAINS=("physical","alarms","packets","clock_lineage","advisory","budget","truth")
SCHEMA="orion.first-temporal-corroboration.checkpoint.v1"
ZERO="0"*64
# Fixed preview windows are chosen from the fixture design, not outcome labels.
PREVIEWS={"held_boundary":(62,87,536,543,568,573,575,580,588,594,768,775,797),
          "restart":(80,121,547,550,554,565,571,591,601,607,638,651,671)}
RAW_CHAINS=("physical","alarms","truth")


def sha(obj):
    return sha256(canonical(obj)).hexdigest()


class Link:
    def __init__(self):
        self.pending=defaultdict(list)
        self.acquiring=defaultdict(list)
        self.sequence={}
        self.previous={}
        self.emitted={}

    def schedule(self, minute, now, requests):
        for f,source in requests:
            key=f+":"+source
            seq=self.sequence.get(key,0)+1
            self.sequence[key]=seq
            self.acquiring[minute+2].append([f,source,seq,now])

    @staticmethod
    def receiver(minute, challenge):
        mode,on=challenge
        if mode=="hidden_shared":
            return clock_stamp(minute,0,"jump",fault_since=on)
        return clock_stamp(minute,0)

    def send(self, minute, signals, challenge, available):
        mode,on=challenge
        for f,source,seq,issued in self.acquiring.pop(minute,[]):
            if not available or mode=="drop":
                continue
            key=f+":"+source
            primary=source=="primary"
            domain=1 if primary else 2
            fault=mode if mode in ("drift","jump","frozen","rollback") and not primary else "none"
            if mode in ("clock_conflict","compromised_burst") and not primary:
                fault="none" if mode=="clock_conflict" else "drift"
            if mode=="hidden_shared":
                fault="jump"
            deps=2 if primary else 4
            if mode=="shared":
                fault="jump"
                deps=1 if primary else 3
            score=max(0,signals[f]+((minute*13+len(f)*7+int(primary)*3)%7)-3)
            if mode=="reference_conflict" and not primary:
                score=70 if score>=100 else 130
            stamp=clock_stamp(minute,domain,fault,fault_since=on)
            if mode=="clock_conflict" and not primary:
                stamp+=3
            prior=self.previous.get(key)
            self.previous[key]=[score,stamp,seq]
            echo=seq
            if prior and mode=="stale_payload":
                score,_,echo=prior
            if prior and mode=="stale_stamp":
                stamp=prior[1]
            eta=minute+2
            if mode=="clock_conflict" and not primary:
                eta+=3
            if mode=="delayed" and not primary:
                eta+=15
            if mode=="out_of_order" and seq%2:
                eta+=8
            sync=mode!="unavailable_sync"
            p=dict(family=f,source=source,sequence=seq,score=score,stamp=stamp,
                    expected=seq,echo=echo,issued=issued,offset=list(clock_bounds(domain)),
                    uncertainty=1,domain=domain,dependencies=deps,sync=sync)
            # Replays have identical sequence/token, not a new read.
            self.pending[eta].append([p,mode,minute])
            if mode=="duplicates":
                self.pending[eta+1].append([dict(p),mode,minute])

    def deliver(self, minute, now, available):
        rows=[]
        capture_truth=[]
        for p,mode,physical_time in self.pending.pop(minute,[]):
            if not available:
                continue
            self.emitted[p["family"]+":"+p["source"]]=p["sequence"]
            rows.append(dict(p,arrival=now))
            capture_truth.append(physical_time)
        return rows,capture_truth

    def persistent(self):
        return dict(pending={str(k):v for k,v in self.pending.items()},
                    acquiring={str(k):v for k,v in self.acquiring.items()},
                    sequence=self.sequence,previous=self.previous,emitted=self.emitted)


class Experiment:
    def __init__(self,name,hours):
        self.name,self.hours=name,hours
        self.fixture=d.schedule(name,hours)
        self.plant=Plant()
        self.hourly=Hourly()
        self.links={m:Link() for m in "DEF"}
        self.arms={m:Adviser(m) for m in "DEF"}
        self.chains=dict.fromkeys(CHAINS,ZERO)
        self.quiet=dict.fromkeys(d.FAMILIES,0)
        self.ready=set()
        self.started=set()
        self.episodes={f:[] for f in d.FAMILIES}
        self.recovery={f:[] for f in d.FAMILIES}
        self.claims={m:[] for m in d.CHOICES}
        self.observation_integrity={m:defaultdict(int) for m in "DEF"}
        self.trace=[]
        self.last_raw=[]
        self.raw_audit=[]
        self.last_hazards=[]
        self.boundary=0
        self.last_witness={}
        self.last_physical={}
        self.exposure=defaultdict(int)
        self.signal_history={}

    def add(self,key,minute,val):
        self.chains[key]=sha([self.chains[key],minute,val])

    def loop(self,start,stop):
        for m in range(start,stop+1):
            self.step(m)

    def step(self,minute):
        force=self.fixture.physical.get(minute,{})
        physically=self.plant.step(minute,force)
        sig=physically["signals"]
        self.signal_history[str(minute)]=sig
        self.signal_history.pop(str(minute-40),None)
        raw=physically["raw_limits"]
        self.last_physical=physically
        self.add("physical",minute,[physically["state"], physically["flows"], physically["residuals"]])
        if raw!=self.last_raw:
            self.raw_audit.append([minute,raw])
            self.last_raw=raw
        if raw:
            self.exposure["raw_alarm_minutes"]+=1
        self.add("alarms",minute,raw)
        hazards=[f for f in d.FAMILIES if sig[f]>=100]
        restored,relapse=[],[]
        for f in d.FAMILIES:
            if f in hazards:
                self.quiet[f]=0
                if f not in self.last_hazards:
                    repeating=f in self.ready
                    self.episodes[f].append([minute,None,repeating])
                    if repeating:
                        relapse.append(f)
                        self.ready.remove(f)
                    self.started.add(f)
            else:
                if f in self.last_hazards:
                    self.episodes[f][-1][1]=minute
                self.quiet[f]+=1
                if f in self.started and f not in self.ready and self.quiet[f]==d.QUIET_MINUTES:
                    self.ready.add(f)
                    self.recovery[f].append(minute)
                    restored.append(f)
        self.last_hazards=hazards
        mode,on=self.fixture.faults.get(minute,("none",0))
        truth=dict(signals=sig,hazards=hazards,relapse=relapse,restored=restored,raw_limits=raw,
                   timing_fixture=mode,physical_forcing=force)
        self.add("truth",minute,truth)
        capture=(minute in PREVIEWS.get(self.name,()) or
                 self.name=="restart" and any(a<=minute<=b for a,b in ((545,582),(598,613),(635,654),(666,683))))
        observed,advisory={},{}
        available=force.get("communications",1000)>0
        if minute%60==0:
            projection={f:(max(0,v+((minute//60*13+i*7)%7)-3),
                           max(0,v+((minute//60*7+i*13)%9)-4)) for i,(f,v) in enumerate(sig.items())}
            old, packets=self.hourly.measure(self.name,minute,projection,available)
            self.add("packets",minute,["hourly",packets])
            self.add("advisory",minute,["hourly",old])
            for m,r in old.items():
                for kind in ("declared","relapse"):
                    for f in r[kind]:
                        self.claims[m].append(dict(minute=minute,family=f,kind=kind))
        for m in "DEF":
            challenge=(mode,on) if m=="F" else ("none",0)
            link=self.links[m]
            arm=self.arms[m]
            now=link.receiver(minute,challenge)
            if link.acquiring:
                link.send(minute,sig,challenge,available)
            incoming,captures=link.deliver(minute,now,available) if link.pending else ([],[])
            evidence,result=arm.assess(now,incoming) if incoming else ([],{})
            old_remaining=arm.remaining
            requests=arm.plan(now,result)
            if requests:
                link.schedule(minute,now,requests)
            if evidence or requests:
                observed[m]=dict(arrivals=evidence,requests=requests,remaining=arm.remaining,
                                 receiver_now=now,burst_until=arm.burst_until,
                                 burst=0<now<arm.burst_until)
            if evidence:
                self.add("packets",minute,[m,incoming])
                self.add("clock_lineage",minute,[m,[r["assessment"] for r in evidence]])
            if requests or arm.remaining!=old_remaining:
                self.add("budget",minute,[m,requests,arm.remaining,arm.stats])
            if result:
                self.add("advisory",minute,[m,result])
                advisory[m]=result
            stats=self.observation_integrity[m]
            if result:
                for f,r in result.items():
                    uncertain=r["status"] not in ("QUIET_SUPPORTED","HAZARD_SUPPORTED")
                    stats["uncertain"]+=uncertain
                    if uncertain:
                        stats["uncertain_without_claim"]+=not r["declared"] and not r["relapse"]
                    if m=="F" and mode in ("shared","hidden_shared"):
                        stats["common_mode_evaluations"]+=1
                        recognized=r["status"]=="CLOCK_NOT_INDEPENDENT"
                        stats["common_mode_detected"]+=recognized
                        stats["false_independence"]+=r["status"] in ("QUIET_SUPPORTED","HAZARD_SUPPORTED")
                    if m=="F" and mode!="none":
                        stats["challenged_families"]+=1
                        stats["false_temporal_corroboration"]+=(
                             r["status"] in ("QUIET_SUPPORTED","HAZARD_SUPPORTED") and
                             any(p["family"]==f and p["source"]=="reference" and
                                 (p["score"]>=100)!=(self.signal_history[str(c)][f]>=100) for p,c in zip(evidence,captures)))
                    for kind in ("declared","relapse"):
                        if r[kind]:
                            self.claims[m].append(dict(minute=minute,family=f,kind=kind,event=r["event"],receiver_now=now))
                    if r["event"] and "end_interval" in r["event"]:
                        self.claims[m].append(dict(minute=minute,family=f,kind="closed",event=r["event"],receiver_now=now))
                    elif r["event"] and not r["relapse"]:
                        self.claims[m].append(dict(minute=minute,family=f,kind="hazard",event=r["event"],receiver_now=now))
        self.last_witness=dict(minute=minute,truth=truth,observed=observed,advisory=advisory)
        if capture and self.hours==72:
            self.trace.append(deepcopy(self.last_witness))
        self.boundary=minute

    def body(self):
        # Canonical deep copy prevents the caller from modifying the active process state.
        return deepcopy(dict(schema=SCHEMA,name=self.name,hours=self.hours,stop_at=self.boundary,
             simulation_only=True,current_authority=[],unauthorized_effects=0,chains=self.chains,
             state=dict(physical=self.last_physical["state"],truth=dict(quiet=self.quiet,
                         ready=sorted(self.ready),started=sorted(self.started),hazards=self.last_hazards),
                        observers={k:a.persistent() for k,a in self.arms.items()},
                        clocks={k:l.persistent() for k,l in self.links.items()},
                        fixture_time=self.boundary, recent_truth=self.signal_history,
                        legacy="regenerated from checked physical and hourly packet prefix"),
             witness=self.last_witness,exposure=dict(self.exposure),truth_events=self.episodes,
             truth_recovery=self.recovery,claims=self.claims,integrity={k:dict(v) for k,v in self.observation_integrity.items()},
             trace=self.trace,raw_alarm_transitions=self.raw_audit))


def simulate(name,hours,stop_at=None):
    run=Experiment(name,hours)
    k=hours*60 if stop_at is None else stop_at
    if type(k) is not int or not 1<=k<=60*hours:
        raise ValueError("invalid snapshot boundary")
    run.loop(1,k)
    return run.body()


def resume(snapshot):
    if type(snapshot) is not dict or not {"name","hours","stop_at"}<=set(snapshot):
        raise ValueError("checkpoint schema refused")
    n,h,k=(snapshot[s] for s in ("name","hours","stop_at"))
    run=Experiment(n,h)
    if type(k) is not int or not 1<=k<h*60:
        raise ValueError("checkpoint boundary refused")
    run.loop(1,k)
    if canonical(snapshot)!=canonical(run.body()):
        raise ValueError("checkpoint semantic replay mismatch")
    run.loop(k+1,60*h)
    return run.body()


def p90(values):
    return sorted(values)[ceil(len(values)*.9)-1] if values else None


def score(run,arm):
    end=run["hours"]*60+1
    tally=defaultdict(int,dict(genuine=0,verified=0,premature=0,duplicate=0,relapses=0,
                detected_relapses=0,brief_critical=0,brief_detected=0,false_relapses=0,
                physical_episodes=0,detected_physical_episodes=0))
    values=dict(latency=[],detection=[],onset_error=[],duration_error=[])
    for f,episodes in run["truth_events"].items():
        claims=[r for r in run["claims"][arm] if r["family"]==f]
        reductions=run["truth_recovery"][f]
        windows={t:next((a for a,_,_ in episodes if a>t),end) for t in reductions}
        claimed=set()
        tally["genuine"]+=len(windows)
        for r in claims:
            if r["kind"]!="declared":
                continue
            t=r["minute"]
            match=next((a for a,b in windows.items() if a<=t<b),None)
            if match is None:
                tally["premature"]+=1
            elif match in claimed:
                tally["duplicate"]+=1
            else:
                claimed.add(match)
                tally["verified"]+=1
                values["latency"].append(t-match)
        relapse_hits=set()
        detections=set()
        real_relapses=[(a,b or end) for a,b,is_relapse in episodes if is_relapse]
        tally["relapses"]+=len(real_relapses)
        tally["physical_episodes"]+=len(episodes)
        tally["brief_critical"]+=sum(f in d.CRITICAL and b-a<=15 for a,b in real_relapses)
        for r in claims:
            t=r["minute"]
            capture=(r.get("event") or {}).get("start_pair")
            def seen_in(start,stop):
                if capture is None:
                    return start<=t<stop
                lo,hi=capture[0]-16,capture[1]-16
                return start<=t<stop+12 and lo<stop and hi>=start
            if r["kind"]=="relapse":
                match=next(((a,b) for a,b in real_relapses if seen_in(a,b)),None)
                if not match:
                    tally["false_relapses"]+=1
                elif match not in relapse_hits:
                    relapse_hits.add(match)
                    tally["detected_relapses"]+=1
                    tally["brief_detected"]+=f in d.CRITICAL and match[1]-match[0]<=15
            if r["kind"] in ("hazard","relapse"):
                match=next(((a,b or end) for a,b,_ in episodes if seen_in(a,b or end)),None)
                if match and match not in detections:
                    detections.add(match)
                    tally["detected_physical_episodes"]+=1
                    values["detection"].append(t-match[0])
                    if (i:=(r.get("event") or {}).get("onset_interval")) is not None:
                        # Remove nominal receiver coordinate epoch from report only.
                        a,b=i[0]-16,i[1]-16
                        values["onset_error"].append(max(abs(a-match[0]),abs(b-match[0])))
            if r["kind"]=="closed":
                span=r["event"]["duration_interval"]
                first=r["event"]["start_pair"][0]-16
                match=next(((a,b) for a,b,_ in episodes if b is not None and a<=first<b),None)
                if match and span is not None:
                    duration=match[1]-match[0]
                    values["duration_error"].append(max(abs(span[0]-duration),abs(span[1]-duration)))
    return dict(tally),values


def summary(t,v):
    ratio=lambda a,b: (100*t[a]//t[b]) if t[b] else None
    return dict(t,recovery_percent=ratio("verified","genuine"),relapse_percent=ratio("detected_relapses","relapses"),
                brief_percent=ratio("brief_detected","brief_critical"),**{k+"_p90_minutes":p90(x) for k,x in v.items()},
                timing_error_observations={k:len(x) for k,x in v.items()})
