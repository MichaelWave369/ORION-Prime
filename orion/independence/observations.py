"""Read-only receiver and independent capture hypotheses. No evaluator import."""
from . import clocks
from .design import FAMILIES, P

KINDS=("oscillator","power","acquisition","firmware","calibration","sync","switch_bus","buffer",
       "translation","reference_model")
DOMAINS=("primary","reference","shared","unattested")
CAL={"primary":(17,1),"reference":(31,-1),"shared":(17,1),"unattested":(31,-1)}
SCALE=100000
RECEIVER_EPOCH=11

def registry():
    result={}
    for root in ("primary","reference","shared"):
        chain=[]
        for i,kind in enumerate(KINDS):
            if root=="shared" and kind in ("power","oscillator","switch_bus"):
                chain.append("primary:"+kind)
            else:
                n=root+":"+kind
                # Use intermediate dependencies, not a flat assertion of disjointness.
                result[n]=dict(kind=kind,parents=chain[-1:] if i%3==1 else [],complete=True)
                chain.append(n)
        result[root]=dict(kind="endpoint",parents=chain,complete=True)
    result["unattested"]=dict(kind="endpoint",parents=["unretained:calibration"],complete=False)
    return result


class Adviser:
    def __init__(self, arm, graph=None):
        self.arm=arm
        self.graph=registry() if graph is None else graph
        self.lookups={}
        self.records={f:{} for f in FAMILIES}
        self.cursors={}
        self.state={f:dict(status="NOT_OBSERVED",quiet_start=None,last_safe=None,last_bad=None,
                      seen_bad=False,armed=False,cycle=False,open=None,pair=None) for f in FAMILIES}
        self.window=-1
        self.remaining=P["budget"]
        self.last_burst=-P["rearm"]
        self.burst_until=0
        self.metrics=dict(credits=0,primary=0,reference=0,sync=0,poll=0,burst_requests=0,
                          refusals_budget=0,window_peak=0)

    def persistent(self):
        return dict(records=self.records,cursors=self.cursors,state=self.state,window=self.window,
                    remaining=self.remaining,last_burst=self.last_burst,burst_until=self.burst_until,
                    metrics=self.metrics,registry=self.graph,dependency_cache=self.lookups)

    def verify(self, packet, now):
        root=packet["root"]
        interval=None
        valid=False
        reasons=[]
        key=packet["family"]+":"+packet["channel"]
        sequence=packet["sequence"]
        prev_seq, prev_arrival=self.cursors.get(key,(0,0))
        if sequence<=prev_seq:
            reasons.append("duplicate_or_reordered")
        if prev_seq and sequence>prev_seq+1:
            reasons.append("sequence_gap")
        if now<prev_arrival:
            reasons.append("receiver_regressed")
        if sequence>prev_seq and now>=prev_arrival:
            self.cursors[key]=[sequence,now]
        if packet["echo"]!=packet["challenge"]:
            reasons.append("acquisition_challenge_mismatch")
        if packet["sync_age"]>240 or root not in CAL:
            reasons.append("calibration_unavailable")
        else:
            offset,drift=CAL[root]
            b=clocks.clock_interval(packet["stamp"],offset_min=offset-RECEIVER_EPOCH-1,
                offset_max=offset-RECEIVER_EPOCH+1,drift_min=drift,drift_max=drift,
                drift_denominator=SCALE,uncertainty=1)
            interval=b.get("interval")
            if interval is None:
                reasons.append("invalid_clock_interval")
            elif (interval[1]>now or interval[0]<now-P["max_packet_age"]
                      or interval[0]<packet["issue"]-2):
                reasons.append("arrival_or_freshness_uncertain")
        if not reasons and interval is not None:
            valid=True
        return dict(packet,arrival=now, interval=interval,clock_status="BOUNDED" if valid else "HOLD",
                    reason=reasons)

    def expiring(self, now):
        families=set()
        for f,rec in self.records.items():
            if rec:
                issues={p["issue"] for p in rec.values()}
                if (len(rec)<2 or len(issues)>1) and max(issues)+12==now:
                    families.add(f)
        return families

    def compare(self, now, packets, guardian=True, expired=()):
        rows=[]
        decisions={}
        for p in packets:
            row=self.verify(p,now)
            rows.append(row)
            rec=self.records[p["family"]]
            source=p["channel"]
            if source not in rec or row["sequence"]>=rec[source]["sequence"]:
                rec[source]=row
        for f in sorted({p["family"] for p in packets}|set(expired)|(set(FAMILIES) if not guardian else set())):
            a,b=(self.records[f].get(k) for k in ("primary","reference"))
            s=self.state[f]
            interval=None
            dependency="UNKNOWN"
            ordering="UNKNOWN"
            reason="missing_bound_packet"
            status="ABSTAIN_TIMING"
            if a and b:
                k=a["root"]+"|"+b["root"]
                if k not in self.lookups:
                    self.lookups[k]=clocks.analyze_dependencies(self.graph,a["root"],b["root"])
                edge=self.lookups[k]
                dependency=edge["status"]
                if dependency=="SHARED":
                    reason,status="common_dependency","ABSTAIN_SHARED"
                elif dependency!="DISJOINT_DISCLOSED":
                    reason,status="dependency_not_established","ABSTAIN_UNKNOWN"
                elif a["issue"]!=b["issue"]:
                    if f not in expired and now-max(a["issue"],b["issue"])<12:
                        status,reason="AWAITING_PAIR","same_issue_peer_not_yet_received"
                    else:
                        status,reason="ABSTAIN_TIMING","same_issue_reference_not_delivered"
                elif (a["clock_status"]==b["clock_status"]=="BOUNDED" and
                    max(now-a["arrival"],now-b["arrival"])<=P["max_packet_age"]):
                    ordering=clocks.pair_intervals(a["interval"],b["interval"])["relation"]
                    if ordering=="OVERLAP":
                        interval=[max(a["interval"][0],b["interval"][0]),min(a["interval"][1],b["interval"][1])]
                        if min(a["score"],b["score"])>=100:
                            status,reason="HAZARD_SUPPORTED","matching_observations"
                        elif max(a["score"],b["score"])<95:
                            status,reason="QUIET_SUPPORTED","matching_observations"
                        else:
                            status,reason="ABSTAIN_DISAGREEMENT","measurements_near_or_disagree"
                    else:
                        status,reason="ABSTAIN_CLOCK_CONFLICT","capture_intervals_do_not_overlap"
            if f in expired and reason=="missing_bound_packet":
                reason="same_issue_reference_not_delivered"
            if not guardian:
                status,reason,interval="ABSTAIN_GUARDIAN","guardian_unavailable",None
            decision=dict(status=status,previous=s["status"],dependency_status=dependency,
                          order=ordering,reason=reason,interval=interval,onset=None,ending=None,
                          duration=None,kind=None,execution_authority=False)
            s["status"]=status
            pair=[a["sequence"],b["sequence"]] if a and b else None
            if status in ("HAZARD_SUPPORTED","QUIET_SUPPORTED"):
                if pair==s["pair"]:
                    decisions[f]=decision
                    continue
                s["pair"]=pair
            if status=="HAZARD_SUPPORTED":
                if s["open"] is None:
                    lo=s["last_safe"][0] if s["last_safe"] else None
                    decision.update(kind="relapse" if s["armed"] else "hazard",
                                    onset=[min(lo,interval[0]),interval[1]] if lo is not None else None)
                    s["open"]=dict(kind=decision["kind"],onset=decision["onset"],first=interval)
                s.update(armed=False,cycle=False,quiet_start=None,seen_bad=True,last_bad=interval)
            elif status=="QUIET_SUPPORTED":
                if s["open"] is not None:
                    onset=s["open"]["onset"]
                    ending=[min(s["last_bad"][0],interval[0]),interval[1]]
                    decision.update(kind="closed",onset=onset,ending=ending,capture=s["open"]["first"],
                                    duration=[max(0,ending[0]-onset[1]),max(0,ending[1]-onset[0])] if onset else None)
                    s["open"]=None
                if s["quiet_start"] is None or interval[1]-s["last_safe"][0]>P["max_gap"]:
                    s["quiet_start"]=interval
                s["last_safe"]=interval
                if s["seen_bad"] and not s["cycle"] and interval[0]-s["quiet_start"][1]>=P["quiet"]:
                    decision["kind"]="recovery"
                    s.update(cycle=True,armed=True)
            elif status!="AWAITING_PAIR":
                s["quiet_start"]=None
            decisions[f]=decision
        return rows,decisions

    def plan(self,now,decisions,guardian):
        epoch=now//P["epoch"]
        if epoch>self.window:
            self.window,self.remaining=epoch,P["budget"]
        if not guardian:
            return []
        fixed=self.arm=="D"
        if (not fixed and now-self.last_burst>=P["rearm"] and
                any(r["previous"]!=r["status"] and r["status"] not in ("QUIET_SUPPORTED","AWAITING_PAIR") for r in decisions.values())):
            self.last_burst,self.burst_until=now,now+P["burst"]
        regular=now%(P["fixed_period"] if fixed else P["low_period"])==0
        burst=not fixed and now<self.burst_until and now%P["burst_period"]==0
        if not regular and not burst:
            return []
        def charge(name):
            cost=P[name]
            if self.remaining<cost and not fixed:
                self.metrics["refusals_budget"]+=1
                return False
            self.metrics[name]+=1
            self.metrics["credits"]+=cost
            self.remaining-=cost
            self.metrics["window_peak"]=max(self.metrics["window_peak"],P["budget"]-self.remaining)
            return True
        if not charge("poll"):
            return []
        if now%120==0:
            charge("sync")
        watched=[f for f in FAMILIES if self.state[f]["status"]!="QUIET_SUPPORTED"]
        selected=FAMILIES if regular else watched
        r=[[f,k] for f in selected for k in ("primary","reference") if charge(k)]
        if burst:
            self.metrics["burst_requests"]+=len(r)
        return r
