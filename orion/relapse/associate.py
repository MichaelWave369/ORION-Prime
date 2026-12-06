"""Acquisition-bound advisory, isolated from evaluator labels and fixture schedules."""
from hashlib import sha256

from orion.council.contracts import canonical
from orion.independence import clocks
from orion.independence.observations import registry
from . import binding
from .design import CONFIG as P,FAMILIES

def digest(data):
    return sha256(canonical(data)).hexdigest()

POSITIVE=frozenset(("NEW_EPISODE","CONTINUATION","PERSISTENT_CONSEQUENCE","RECURRENCE","VERIFIED_RECOVERY"))

class Association:
    def __init__(self, strategy):
        if strategy not in "CDE" or len(strategy)!=1:
            raise ValueError("unrecognized advisory strategy")
        self.strategy=strategy
        self.pending={}
        self.seen={}
        self.counts=0
        self.graph=registry()
        self.relations={}
        self.state={f:dict(active=None,archive=[],last_capture=None,stable_since=None,last_quiet=None,
                           recovered=None,last_status="UNOBSERVED",opened=0) for f in FAMILIES}
        self.window=-1
        self.balance=P["credits"]
        self.cost=dict(credits=0,window_peak=0,poll=0,primary=0,reference=0,sync=0,burst=0,refused=0)
        self.burst_until=0
        self.last_burst=-P["rearm"]

    def dependency(self,a,b):
        key=a+"|"+b
        if key not in self.relations:
            self.relations[key]=clocks.analyze_dependencies(self.graph,a,b)
        return self.relations[key]

    def persistent(self):
        return dict(pending=self.pending, dedup=self.seen, state=self.state, graph=self.graph,relations=self.relations,
                    cost=self.cost, balance=self.balance,window=self.window,counts=self.counts,
                    burst_until=self.burst_until,last_burst=self.last_burst)

    def plan(self, now, events, guardian=True):
        epoch=now//P["epoch"]
        if epoch>self.window:
            self.window,self.balance=epoch,P["credits"]
        if not guardian:
            return []
        if now-self.last_burst>=P["rearm"] and any(x["status"] in ("NEW_EPISODE","UNKNOWN_ASSOCIATION","CONFLICTING_OBSERVATION","REFERENCE_MISSING","AWAITING_CORROBORATION") and x.get("changed") for x in events):
            self.last_burst,self.burst_until=now,now+P["burst_length"]
        regular=now%P["base_period"]==0
        burst=now%P["burst_period"]==0 and now<self.burst_until
        if not (regular or burst):
            return []
        for key in list(self.seen) if now%60==0 else ():
            if self.seen[key]<now-2*P["max_age"]:
                del self.seen[key]
        def pay(key):
            cost=P[key]
            if cost>self.balance:
                self.cost["refused"]+=1
                return False
            self.balance-=cost
            self.cost[key]+=1
            self.cost["credits"]+=cost
            self.cost["window_peak"]=max(self.cost["window_peak"],P["credits"]-self.balance)
            return True
        if not pay("poll"):
            return []
        watched=[f for f,x in self.state.items() if x["last_status"] not in ("QUIET","VERIFIED_RECOVERY","UNOBSERVED")]
        families=FAMILIES if regular else watched
        sync=now%120==0 and pay("sync")
        requests=[]
        for f in families:
            if not pay("primary"):
                continue
            sources=["primary"]
            if self.strategy!="C" and pay("reference"):
                sources.append("reference")
            ident=digest(["association.request.v1", f, now,self.counts])
            self.counts+=1
            q=dict(id=ident,issue=now,family=f,channels=sources,sync=sync)
            self.pending[ident]=dict(q,reports={},expired=False)
            requests.append(q)
        if burst:
            self.cost["burst"]+=len(requests)
        return requests

    def _event(self,f,status,packets=(),interval=None,hypotheses=(),**extra):
        data=dict(schema="orion.relapse.advisory.v1",family=f,status=status,acquired_interval=interval,
                  evidence=[dict(measurement_id=p["measurement_id"],sha256=p["sha256"],source=p["source"],
                      lineage=p["lineage"],capture=p["capture"],receipt_interval=[p["receipt"],p["receipt"]],
                      measurement=p["value"]) for p in packets],
                  hypotheses=list(hypotheses), execution_authority=False,**extra)
        data["evidence_digest"]=digest(data)
        return data

    def _pair(self, f, a, b, now, verified, dependency):
        s=self.state[f]
        p=[a] if b is None else [a,b]
        h=a["capture"] if b is None else [max(a["capture"][0],b["capture"][0]),min(a["capture"][1],b["capture"][1])]
        if h[0]>h[1]:
            s["stable_since"]=None
            return self._event(f,"CONFLICTING_OBSERVATION",p,hypotheses=("CLOCK_CONFLICT","ACQUISITIONS_DISTINCT"),
                               dependency_status=dependency)
        if s["last_capture"] and h[1]<s["last_capture"][0]:
            historical=[x["id"] for x in s["archive"] if x["first"][0]<=h[1] and h[0]<=x["last"][1]]
            return self._event(f,"DELAYED_EARLIER",p,h,historical or ("EARLIER_UNRESOLVED",),
                               dependency_status=dependency)
        danger=a["value"]>=100
        if b and danger!=(b["value"]>=100):
            s["stable_since"]=None
            return self._event(f,"CONFLICTING_OBSERVATION",p,h,("FAULT","QUIET"),dependency_status=dependency)
        if (not danger and max(x["value"] for x in p)>=95):
            s["stable_since"]=None
            return self._event(f,"UNKNOWN_ASSOCIATION",p,h,("NEAR_THRESHOLD","QUIET"),dependency_status=dependency)
        if s["last_capture"] and h[0]<s["last_capture"][1]:
            return self._event(f,"UNKNOWN_ASSOCIATION",p,h,("EARLIER","CONTINUATION"),dependency_status=dependency)
        s["last_capture"]=h
        onset=end=inc=None
        if danger:
            active=s["active"]
            if active and h[0]-active["last"][1]>P["max_quiet_gap"]:
                status="UNKNOWN_ASSOCIATION"
                out=(active["id"],"MISSED_RECOVERY_OR_CONTINUATION")
                # Retain a second plausible observed incident. It cannot authorize a recurrence.
                s["archive"]=(s["archive"]+[active])[-32:]
                s["active"]=None
            elif active:
                status=("PERSISTENT_CONSEQUENCE" if active.get("closing") is not None
                        else "CONTINUATION")
                active["last"]=h
                active["closing"]=None
                inc=active["id"]
                out=(inc,)
            elif s["recovered"] and verified and h[0]>s["recovered"][1]:
                if s["last_quiet"] and h[0]>s["last_quiet"][1] and h[1]-s["last_quiet"][0]<=P["recurrence_gap"]:
                    status,out="RECURRENCE",()
                else:
                    status,out="UNKNOWN_ASSOCIATION",("NEW_AFTER_RECOVERY","MISSED_INTERVENING_EPISODE")
            elif s["archive"]:
                status,out="UNKNOWN_ASSOCIATION",("CONTINUATION","NEW_EPISODE_WITH_UNVERIFIED_GAP")
            else:
                status,out="NEW_EPISODE",()
            if s["active"] is None:
                inc=digest(["orion.relapse.incident.v1",f,a["measurement_id"],b["measurement_id"] if b else None])
                onset=[min(s["last_quiet"][0],h[0]),h[1]] if s["last_quiet"] else None
                s["active"]=dict(id=inc,first=h,last=h,closing=None,onset=onset)
                s["opened"]+=1
                out=tuple(out)+(inc,)
            s.update(stable_since=None,last_quiet=None,recovered=None)
        else:
            active=s["active"]
            if active:
                if active["closing"] is None:
                    active["closing"]=h
                    status="QUIET_PROVISIONAL"
                    out=(active["id"],"FAULT_MAY_PERSIST")
                elif verified:
                    end=[min(active["last"][0],active["closing"][0]),h[1]]
                    inc=active["id"]
                    onset=active["onset"]
                    s["archive"]=(s["archive"]+[active])[-32:]
                    s["active"]=None
                    status="CLOSED_OBSERVED"
                    out=(inc,)
                else:
                    status="QUIET_PROVISIONAL"
                    out=(active["id"],"NO_INDEPENDENT_CLEARANCE")
            else:
                status,out="QUIET",()
            last=s["last_quiet"]
            if s["stable_since"] is None or last is None or h[0]-last[1]>P["max_quiet_gap"]:
                s["stable_since"]=h
            s["last_quiet"]=h
            if verified and s["archive"] and s["active"] is None and s["recovered"] is None and h[0]-s["stable_since"][1]>=P["recovery"]:
                s["recovered"]=h
                status,out="VERIFIED_RECOVERY",(s["archive"][-1]["id"],)
        return self._event(f,status,p,h,out,incident_id=inc,dependency_status=dependency,onset=onset,ending=end)

    def accept(self,now,arrivals,guardian=True):
        results=[]
        if not guardian:
            for s in self.state.values():
                s.update(stable_since=None,recovered=None)
            return [self._event(f,"GUARDIAN_UNAVAILABLE",hypotheses=("OBSERVATION_REVOKED",)) for f in FAMILIES]
        # Expired acquisitions can arrive later, but are never filed as newly observed episodes.
        for ident,q in list(self.pending.items()) if now%5==0 else ():
            if now>q["issue"]+P["max_age"]:
                del self.pending[ident]
            elif not q["expired"] and now>q["issue"]+P["max_wait"] and len(q["reports"])<len(q["channels"]):
                q["expired"]=True
                self.state[q["family"]]["stable_since"]=None
                results.append(self._event(q["family"],"REFERENCE_MISSING",q["reports"].values(),
                               hypotheses=("INCOMPLETE_CAPTURE_PAIR",),changed=True))
        for wrapper in arrivals:
            p=wrapper["measurement"]
            q=self.pending.get(p["request_id"])
            f=p["channel"]
            if f not in self.state:
                continue
            if q is None:
                # Persisted dedup is consulted even if the original request is no longer retained.
                key=p["source"]+":"+str(p["sequence"])
                status="DUPLICATE" if key in self.seen else "UNBOUND_OR_STALE"
                results.append(self._event(f,status,hypotheses=("REQUEST_NOT_ACTIVE",)))
                continue
            if wrapper["role"] not in q["channels"] or f!=q["family"]:
                results.append(self._event(f,"UNBOUND_OR_STALE",hypotheses=("REQUEST_ROLE_INCOMPATIBLE",)))
                continue
            src=p["source"]
            key=src+":"+str(p["sequence"])
            active=() if key not in self.seen else ((src,p["sequence"]),)
            root=self.graph.get(src)
            declared=sorted([src]+(root["parents"] if root else []))
            v=binding.evaluate_measurement(p,now=now,max_age=P["max_age"], request_id=q["id"],requested_at=q["issue"],
                       channel=q["family"],source=src,seen=active,expected_lineage=declared,
                       expected_window=[max(0,q["issue"]-1),q["issue"]+4])
            if v["status"]!="ACCEPTED":
                status="DUPLICATE" if active else "CLOCK_OR_BINDING_REFUSAL"
                results.append(self._event(f,status,hypotheses=v["reasons"],
                       rejected_measurement_id=p["measurement_id"],rejected_digest=p["sha256"],changed=status!="DUPLICATE"))
                if not active:
                    self.state[f]["stable_since"]=None
                continue
            self.seen[key]=now
            q["reports"][wrapper["role"]]=p
            primary=q["reports"].get("primary")
            secondary=q["reports"].get("reference")
            if self.strategy=="C":
                event=self._pair(f,p,None,now,False,"PRIMARY_ONLY")
            elif not (primary and secondary):
                event=self._event(f,"AWAITING_CORROBORATION",(p,),p["capture"],("PEER_PENDING",))
            else:
                dep=self.dependency(primary["source"],secondary["source"])
                if dep["status"]!="DISJOINT_DISCLOSED":
                    self.state[f]["stable_since"]=None
                    event=self._event(f,"UNKNOWN_ASSOCIATION",(primary,secondary),
                                      hypotheses=("CORRELATED_OR_UNKNOWN",),dependency_status=dep["status"])
                elif q["expired"]:
                    past=self.state[f]["last_capture"]
                    clearly_earlier=bool(past and primary["capture"][1]<past[0] and secondary["capture"][1]<past[0])
                    event=self._event(f,"DELAYED_EARLIER" if clearly_earlier else "UNKNOWN_ASSOCIATION",
                                      (primary,secondary),primary["capture"],
                                      ("EARLIER_EVENT",) if clearly_earlier else ("LATE_FIRST_OR_CONTINUATION","NO_UNIQUE_EVENT"),
                                      dependency_status=dep["status"])
                else:
                    event=self._pair(f,primary,secondary,now,True,dep["status"])
            s=self.state[f]
            # A normally staggered pair is not a reason to start a burst.
            # Changed flag is scheduling metadata, not part of evidence hash.
            event["changed"]=event["status"]!=s["last_status"] and event["status"]!="AWAITING_CORROBORATION"
            if event["status"]!="AWAITING_CORROBORATION":
                s["last_status"]=event["status"]
            results.append(event)
        return results
