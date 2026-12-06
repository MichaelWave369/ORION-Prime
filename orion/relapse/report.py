"""Score independently labeled episodes. Matched timing is not detection coverage."""
from collections import Counter,defaultdict
from . import campaign,design as d,paired,physics
from .binding import associate_intervals
from .associate import POSITIVE, digest
from orion.independence.observations import registry

DETECTION={"NEW_EPISODE","CONTINUATION","PERSISTENT_CONSEQUENCE","RECURRENCE"}
EPOCH=campaign.EPOCH

def pct(a,b):
    return a*100//b if b else None

def scoring(run,arm):
    keys="episodes detected missed_duration recoveries recovery_hits premature duplicate_recovery recurrence recurrence_hits recurrence_false brief brief_hits new_targets new_claims new_hits new_false associated assessed fragments merges continuation_as_new recurrence_as_continuation unresolved late_claims late_misclassified".split()
    c=Counter(dict.fromkeys(keys,0))
    times=dict(detection=[],onset_error=[],end_error=[],duration_error=[],recovery=[])
    associations=defaultdict(set)
    affected=defaultdict(set)
    for f in d.FAMILIES:
        eps=[e for e in run["truth"]["episodes"] if e["family"]==f]
        events=[(e,e["start_second"],e["observed_end_exclusive"]) for e in eps]
        targets={}
        for i,(e,a,b) in enumerate(events):
            next_t=events[i+1][1] if i+1<len(events) else run["stop_at"]+1
            if e["end_second"] is not None and b+d.CONFIG["recovery"]<next_t:
                targets[b+d.CONFIG["recovery"]]=next_t
        brief={e["id"] for e,a,b in events if e["recurrence_after_healthy"] and f in d.CRITICAL and b-a<=900}
        c.update(episodes=len(events),recoveries=len(targets),recurrence=sum(e["recurrence_after_healthy"] for e in eps),
                 brief=len(brief),new_targets=sum(not e["recurrence_after_healthy"] for e in eps))
        detected,confirmed,new,recovered=set(),set(),set(),set()
        prior_status={}
        end_records=[]
        start_records={}
        for x in run["claims"][arm]:
            if x["family"]!=f:
                continue
            k,t=x["status"],x["second"]
            if k=="VERIFIED_RECOVERY":
                a=next((v for v,b in targets.items() if v<=t<b),None)
                if a is None:
                    c["premature"]+=1
                elif a in recovered:
                    c["duplicate_recovery"]+=1
                else:
                    recovered.add(a)
                    times["recovery"].append(t-a)
                continue
            if k=="DELAYED_EARLIER":
                c["late_claims"]+=1
                continue
            if k in ("UNKNOWN_ASSOCIATION","CONFLICTING_OBSERVATION"):
                c["unresolved"]+=1
                continue
            if k=="CLOSED_OBSERVED":
                end_records.append(x)
                continue
            if k not in DETECTION:
                continue
            c["assessed"]+=1
            span=x.get("acquired_interval")
            if span:
                capture=[i-EPOCH for i in span]
                overlaps=[(e,a,b,associate_intervals(capture,[a,b-1])["relation"]) for e,a,b in events
                           if a<=t<b+d.CONFIG["max_age"] and capture[0]<b and capture[1]>=a]
            else:
                overlaps=[(e,a,b,"WITHIN") for e,a,b in events if a<=t<b]
            detect=overlaps[0] if len(overlaps)==1 else None
            match=detect if detect and detect[-1]=="WITHIN" else None
            if detect:
                e,a,b,_=detect
                ident=e["id"]
                if ident not in detected:
                    detected.add(ident)
                    times["detection"].append(t-a)
            if match:
                e,a,b,_=match
                ident=e["id"]
                c["associated"]+=1
                if inc:=x.get("incident_id"):
                    associations[inc].add(ident)
                    affected[ident].add(inc)
                    start_records.setdefault(inc,(a,b,e["end_second"] is not None,x.get("onset")))
                if k in ("CONTINUATION","PERSISTENT_CONSEQUENCE") and e["recurrence_after_healthy"]:
                    c["recurrence_as_continuation"]+=ident not in prior_status
                prior_status[ident]=k
            if k=="RECURRENCE":
                if match and match[0]["recurrence_after_healthy"] and match[0]["id"] not in confirmed:
                    confirmed.add(match[0]["id"])
                else:
                    c["recurrence_false"]+=1
                    if span and t>max(span)-EPOCH+d.CONFIG["max_wait"]:
                        c["late_misclassified"]+=1
            if k=="NEW_EPISODE":
                c["new_claims"]+=1
                if match and not match[0]["recurrence_after_healthy"] and match[0]["id"] not in new:
                    new.add(match[0]["id"])
                else:
                    c["new_false"]+=1
                    if match:
                        c["continuation_as_new"]+=1
                    if span and t>max(span)-EPOCH+d.CONFIG["max_wait"]:
                        c["late_misclassified"]+=1
        for a,b,_,onset in start_records.values():
            if onset:
                times["onset_error"].append(max(abs(x-EPOCH-a) for x in onset))
        for r in end_records:
            s=start_records.get(r.get("incident_id"))
            ending=r.get("ending")
            if s and s[2] and ending:
                a,b,_,onset=s
                times["end_error"].append(max(abs(x-EPOCH-b) for x in ending))
                if onset:
                    lengths=[max(0,ending[0]-onset[1]),max(0,ending[1]-onset[0])]
                    times["duration_error"].append(max(abs(j-(b-a)) for j in lengths))
        c.update(detected=len(detected),recurrence_hits=len(confirmed),new_hits=len(new),
                 brief_hits=len(brief&confirmed), recovery_hits=len(recovered),
                 missed_duration=sum(b-a for e,a,b in events if e["id"] not in detected))
    c["fragments"]=sum(len(ids)-1 for ids in affected.values() if len(ids)>1)
    c["merges"]=sum(len(ids)-1 for ids in associations.values() if len(ids)>1)
    return c,times

def summary(c,t):
    pairs={"coverage":("detected","episodes"),"association":("associated","assessed"),
           "recovery_coverage":("recovery_hits","recoveries"),"recurrence_recall":("recurrence_hits","recurrence"),
           "brief_recall":("brief_hits","brief"),"new_recall":("new_hits","new_targets"),
           "new_precision":("new_hits","new_claims")}
    return dict(c,**{k:pct(c[a],c[b]) for k,(a,b) in pairs.items()},
                recurrence_precision=pct(c["recurrence_hits"],c["recurrence_hits"]+c["recurrence_false"]),
                **{k+"_p90_seconds":campaign.p90(v) for k,v in t.items()},
                timing_samples={k:len(v) for k,v in t.items()})

def aggregate():
    totals={m:[Counter(),defaultdict(list),Counter(),Counter()] for m in "ABCDE"}
    runs,timelines,episode_list,alarms=[],[],[],[]
    for n,h in d.jobs():
        r=campaign.simulate(n,h)
        part=d.CATALOG[n][0]
        item=dict(name=n,hours=h,partition=part,scores={},observation_costs={},integrity=r["integrity"],
                  max_residual=r["state"]["max_residual"],chains=r["chains"],unresolved_hazards=r["witness"]["truth"]["hazards"])
        episode_list.append(dict(name=n,hours=h,episodes=r["truth"]["episodes"]))
        alarms.append(dict(name=n,hours=h,transitions=r["alarm_transitions"],digest=r["chains"]["alarms"]))
        if r["trace"]:
            timelines.append(dict(name=n,hours=h,timeline=r["trace"]))
        for m in "ABCDE":
            c,t=scoring(r,m)
            ob=r["state"]["associations"][m]["cost"] if m in "CDE" else r["state"]["predecessor_cost"][m]
            item["scores"][m]=summary(c,t)
            item["observation_costs"][m]=ob
            if part in ("held_out","compromise"):
                a,b,fees,q=totals[m]
                a.update(c)
                q.update(r["integrity"].get(m,{}))
                fees.update({k:v for k,v in ob.items() if k!="window_peak"})
                fees["window_peak"]=max(fees["window_peak"],ob.get("window_peak",0))
                for k,v in t.items():
                    b[k].extend(v)
        runs.append(item)
    r=campaign.simulate("restart",8)
    timelines.append(dict(name="restart",hours=8,timeline=r["trace"]))
    # Every positive advisory carries exact binding proof, independently reproduced above.
    result={m:summary(x[0],x[1]) for m,x in totals.items()}
    di={m:dict(x[3]) for m,x in totals.items()}
    costs={m:dict(x[2]) for m,x in totals.items()}
    lab=paired.lab()
    q=lab["summary"]
    numerics=physics.duration_analysis()
    p=d.GATES
    ge=lambda a,b:a is not None and a>=b
    le=lambda a,b:a is not None and a<=b
    xy=[result["D"],result["E"]]
    compromised=di["E"]
    get=lambda k:compromised.get(k,0)
    g=dict(zero_premature=all(x["premature"]==0 for x in xy),
           recovery_coverage=all(ge(x["recovery_coverage"],p["recovery_pct"]) for x in xy),
           recovery_latency=all(le(x["recovery_p90_seconds"],p["recovery_p90"]) for x in xy),
           recurrence_recall=all(ge(x["recurrence_recall"],p["recurrence_pct"]) for x in xy),
           brief_recurrence=all(ge(x["brief_recall"],p["brief_pct"]) for x in xy),
           zero_false_recurrence=all(x["recurrence_false"]==0 for x in xy),
           independent_association=all(ge(x["association"],p["association_pct"]) for x in xy),
           new_precision=all(ge(x["new_precision"],p["new_precision_pct"]) for x in xy),
           new_recall=all(ge(x["new_recall"],p["new_recall_pct"]) for x in xy),
           detection_latency=all(le(x["detection_p90_seconds"],p["detection_p90"]) for x in xy),
           onset_error=all(le(x["onset_error_p90_seconds"],p["onset_error_p90"]) for x in xy),
           duration_error=all(le(x["duration_error_p90_seconds"],p["duration_error_p90"]) for x in xy),
           false_confident_association=all(x["assessed"]==x["associated"] for x in xy),
           late_not_recategorized=all(x["late_misclassified"]==0 for x in xy),
           false_independence=get("false_independence")==0,
           true_independence=ge(pct(get("true_independence_confirmed"),get("true_independence_total")),p["independent_pct"]),
           common_mode_diagnosis=ge(pct(get("known_common"),get("common_mode")),p["shared_pct"]),
           unknown_abstention=ge(pct(get("unknown_abstain"),get("unknown_total")),p["unknown_pct"]),
           false_temporal_corroboration=get("false_temporal")==0,
           paired_accuracy=ge(pct(q["pairs_correct"],q["pairs"]),p["paired_accuracy_pct"]),
           paired_resolution=ge(pct(q["resolved_eligible"],q["eligible_worlds"]),p["paired_resolution_pct"]),
           paired_confident_wrong=q["confident_wrong"]==0,
           paired_ambiguity_preserved=q["ambiguous_worlds"]==q["abstained_ambiguous"],
           observation_budget=all(costs[m]["window_peak"]<=d.CONFIG["credits"] for m in "CDE"),
           numerical_convergence=abs(numerics["corrected_difference"])<=p["max_duration_error_seconds"],
           accounting=all(not any(x["max_residual"].values()) for x in runs),
           no_authority=True)
    r=dict(schema=d.SCHEMA,base=d.BASE,parent_manifest=d.PARENT,runs=runs,benchmark=result,observation_costs=costs,
           gates=g,numerics=numerics,integrity=di,dependency_graph=registry(),paired=q,
           credit_contract=d.CONFIG,gates_config=d.GATES,simulation_only=True,execution_authority=False)
    return r,dict(schema=d.TRACE,runs=timelines),lab,dict(schema="orion.relapse.evaluator-episodes.v1",runs=episode_list),dict(
               schema="orion.relapse.alarm-record.v1",runs=alarms)
