"""Observation-only temporal advisory. Never imports the plant or fixture catalog."""
from .clocks import evaluate_clock
from .design import FAMILIES, OBSERVATION as P, QUIET_MINUTES
from .paired import classify

def width(interval):
    return interval[1]-interval[0]

def separation(a,b):
    return max(a[0],b[0])-min(a[1],b[1])

class Adviser:
    def __init__(self, mode):
        self.mode=mode
        self.family={f:dict(records={}, cursors={}, last_healthy=None, last_hazard=None,
                           last_pair=None, quiet=None, seen=False, armed=False, cycle=False,
                           active=None, prev=None, status="UNOBSERVED") for f in FAMILIES}
        self.epoch=None
        self.remaining=P["credits"]
        self.burst_until=0
        self.last_trigger=-99
        self.stats=dict(credits=0, polls=0, primary=0, reference=0, sync=0, burst_polls=0,
                        exhausted=0, window_peak=0)

    def persistent(self):
        return dict(mode=self.mode,family=self.family,epoch=self.epoch,remaining=self.remaining,
                    burst_until=self.burst_until,last_trigger=self.last_trigger,stats=self.stats)

    def assess(self, now, arrivals):
        touched=set()
        evidence=[]
        refused=set()
        for p in arrivals:
            f=p["family"]
            r=self.family[f]
            source=p["source"]
            prev=r["cursors"].get(source,[None,None])
            clock=evaluate_clock(now=now,arrival=p["arrival"],stamp=p["stamp"],
                offset_min=p["offset"][0],offset_max=p["offset"][1],uncertainty=p["uncertainty"],
                max_age=P["max_age"],sequence=p["sequence"],previous_sequence=prev[0],previous_arrival=prev[1],
                source_domain=p["domain"],reference_domain=0,source_dependencies=p["dependencies"],
                reference_dependencies=1,trusted_provenance=p["sync"],
                challenge_expected=p["expected"],challenge_echo=p["echo"],challenge_issued=p["issued"])
            if clock["status"]=="REFUSED":
                refused.add(f)
            item=dict(p,assessment=clock)
            evidence.append(item)
            if prev[0] is None or p["sequence"]>prev[0]:
                if prev[1] is None or p["arrival"]>=prev[1]:
                    r["cursors"][source]=[p["sequence"],p["arrival"]]
                    r["records"][source]=item
            touched.add(f)
        advisory={}
        for f in sorted(touched):
            r=self.family[f]
            a,b=(r["records"].get(k) for k in ("primary","reference"))
            interval=None
            status="TIMING_UNCERTAIN"
            reason="missing_fresh_pair"
            if f in refused:
                reason="clock_or_sequence_refusal"
            elif a and b:
                ac,bc=a["assessment"],b["assessment"]
                if (ac["status"]==bc["status"]=="FRESH" and
                    0<=now-a["arrival"]<=P["max_age"] and 0<=now-b["arrival"]<=P["max_age"]):
                    if not bc["independent_clock"] or a["dependencies"]&b["dependencies"]:
                        status,reason="CLOCK_NOT_INDEPENDENT","shared_or_unknown_clock_dependency"
                    elif separation(ac["interval"],bc["interval"])>0:
                        status,reason="CLOCK_DISAGREEMENT","nonoverlapping_clock_intervals"
                    elif (a["score"]>=100)!=(b["score"]>=100):
                        status,reason="REFERENCE_CONFLICT","physical_measurements_disagree"
                    else:
                        lo=max(x["assessment"]["interval"][0] for x in (a,b))
                        hi=min(x["assessment"]["interval"][1] for x in (a,b))
                        interval=[lo,hi]
                        status="HAZARD_SUPPORTED" if min(a["score"],b["score"])>=100 else (
                            "QUIET_SUPPORTED" if max(a["score"],b["score"])<95 else "LOCAL_BOUNDARY")
                        reason="independent_clock_intersection"
                elif "REFUSED" in (ac["status"],bc["status"]):
                    reason="clock_or_sequence_refusal"
            old=r["status"]
            r["status"]=status
            row=dict(status=status,reason=reason,interval=interval,
                     declared=False,relapse=False,event=None,execution_authority=False)
            if status in ("HAZARD_SUPPORTED","QUIET_SUPPORTED"):
                pair=[a["sequence"],b["sequence"]]
                if pair==r["last_pair"]:
                    advisory[f]=row
                    continue
                r["last_pair"]=pair
            if status=="HAZARD_SUPPORTED":
                r.update(seen=True,quiet=None,cycle=False)
                if r["active"] is None:
                    lower=r["last_healthy"][0] if r["last_healthy"] is not None else None
                    onset=[min(lower,interval[0]),interval[1]] if lower is not None else None
                    r["active"]=dict(onset_interval=onset,start_pair=interval,kind="relapse" if r["armed"] else "hazard")
                    row["event"]=dict(r["active"])
                    row["relapse"]=r["armed"]
                    r["armed"]=False
                r["last_hazard"]=interval
            elif status=="QUIET_SUPPORTED":
                if r["active"] is not None:
                    prev=r["last_hazard"]
                    onset=r["active"]["onset_interval"]
                    end=[min(prev[0],interval[0]),interval[1]]
                    row["event"]=dict(r["active"],end_interval=end,duration_interval=(
                        [max(0,end[0]-onset[1]),max(0,end[1]-onset[0])] if onset is not None else None))
                    r["active"]=None
                previous=r["last_healthy"]
                if r["quiet"] is None or previous is None or interval[1]-previous[0]>18:
                    r["quiet"]=interval
                r["last_healthy"]=interval
                if r["seen"] and not r["cycle"] and interval[0]-r["quiet"][1]>=QUIET_MINUTES:
                    row["declared"]=True
                    r.update(cycle=True,armed=True)
            else:
                # An uncertain report breaks demonstrated stable time. It is not
                # an adverse physical witness and cannot open or resolve an event.
                r["quiet"]=None
            if row["event"] and "end_interval" not in row["event"]:
                onset=row["event"]["onset_interval"]
                links=[]
                for other in FAMILIES:
                    active=self.family[other]["active"] if other!=f else None
                    if active is None:
                        continue
                    second=active["onset_interval"]
                    links.append(dict(other=other,order=classify(dict(first=onset,second=second))
                                      if onset is not None and second is not None else "unknown",
                                      causal_effect_established=False))
                row["ordering"]=links
            if old!=status:
                row["transition"]=True
            advisory[f]=row
        return evidence,advisory

    def plan(self, now, advisory):
        # Only receiver-local time and already-arrived reports can trigger a read.
        ep=now//P["epoch_minutes"]
        if self.epoch is None or ep>self.epoch:
            self.epoch,self.remaining=ep,P["credits"]
        periodic=now%(P["fixed_period"] if self.mode=="D" else P["primary_period"])==0
        interesting=any(v.get("transition") and v["status"] not in ("QUIET_SUPPORTED","UNOBSERVED")
                        for v in advisory.values())
        near=any(85<=a["score"]<100 for r in self.family.values() if
                 (a:=r["records"].get("primary")) and a["arrival"]==now)
        if self.mode!="D" and (interesting or near) and now-self.last_trigger>=45:
            self.burst_until=now+P["burst_minutes"]
            self.last_trigger=now
        burst=self.mode!="D" and 0<now<self.burst_until
        # Fixed is an unconstrained cost comparator; E and F honor hard caps.
        if not (periodic or burst):
            return []
        known=[f for f,r in self.family.items() if r["status"] not in ("QUIET_SUPPORTED","UNOBSERVED")]
        families=list(FAMILIES) if periodic else (known or list(FAMILIES)[:2])
        request=[]
        charge=0
        def pay(k):
            nonlocal charge
            v=P[{"poll":"poll","primary":"primary_read","reference":"reference_read","sync":"sync"}[k]]
            if self.mode!="D" and self.remaining<v:
                self.stats["exhausted"]+=1
                return False
            self.remaining-=v
            self.stats["credits"]+=v
            self.stats["window_peak"]=max(self.stats["window_peak"],P["credits"]-self.remaining)
            charge+=v
            self.stats[{"poll":"polls"}.get(k,k)]+=1
            return True
        if not pay("poll"):
            return request
        self.stats["burst_polls"]+=burst
        if periodic and now%(15 if self.mode=="D" else 30)==0:
            pay("sync")
        for f in families:
            if pay("primary"):
                request.append([f,"primary"])
            if pay("reference"):
                request.append([f,"reference"])
        return request
