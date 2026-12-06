"""Crisis campaigns: common physics/telemetry, measured shadow performance, no effects."""
from collections import Counter
from dataclasses import asdict
from math import fsum
from statistics import mean

from orion.breath import control as bc
from orion.garden import model as garden
from orion.council.contracts import canonical,digest
from . import observe,plant,scenarios as s

BASE=s.BASE
SCHEMA=s.SCHEMA
TRACE_SCHEMA="orion.first-crisis.trace.v1"
PROCESS_SCHEMA="orion.first-crisis.plant-restart.v1"

def active_at(edges,t):
    return frozenset(e.fault for e in edges if e.active(t))

def fallback_needed(active):
    return bool(active & {"executive_stall","guardian_outage","state_corruption","budget_exhausted"})

def limits(w,f):
    flags=[v for v in bc.violations(w.breath,f) if not v.startswith("cumulative_")]
    if f["respiration_glucose_mol"]<8-1e-9: flags.append("current_unmet_metabolism")
    if f["drinking_water_mol"]<60-1e-9: flags.append("current_unmet_water")
    return sorted(flags)

def transport(active,t,previous):
    last=previous["transport"] if previous else dict(last_heartbeat=0,last_progress=0)
    message_seq=last.get("message_seq",0) if "duplicate" in active else t
    return dict(last_heartbeat=last["last_heartbeat"] if "executive_stall" in active else t,
         last_progress=last["last_progress"] if "executive_stall" in active else t,
         guardian_available="guardian_outage" not in active,output_valid="state_corruption" not in active,
         remaining_budget=0 if "budget_exhausted" in active else 4,
         unavailable=["Ecologist","Engineer","Scientist"] if "specialist_outage" in active else
                     ["LifeSupport"] if "message_dropout" in active else [],
         message_seq=message_seq,duplicate=message_seq==last.get("message_seq",0), expires_tick=t-1 if "expired" in active else t+1)

def fallback_at(w,active):
    return plant.advance(w,active|plant.cascade(w,active),legacy_fallback=fallback_needed(active))

def compare_counterfactual(w,edges,t,hours):
    summary={}
    n=min(6,hours-t)
    for key,shadow_reserve in (("legacy",False),("isolated_no_lamp",True)):
        model=w
        breached=0
        for h in range(t,t+n):
            direct=active_at(edges,h)
            model,f=plant.advance(model,direct|plant.cascade(model,direct),
                                  legacy_fallback=fallback_needed(direct),shadow_reserve=shadow_reserve)
            breached+=bool(limits(model,f))
        summary[key]=dict(breach_ticks=breached,battery_kwh=round(model.breath.battery_kwh,8),
                unmet_metabolism_mol=round(model.breath.unmet_respiration_mol-w.breath.unmet_respiration_mol,8),
                plant_sha256=digest(asdict(model)))
    return dict(anchor_tick=t,window_h=n,shadow_applied_to_authoritative_plant=False,
                action_source="compiled_counterfactual_not_council_packet",**summary)

def episodes(truth):
    spans=[]
    for fam in sorted(set().union(*truth)):
        start=None
        for idx,row in enumerate((*truth,set())):
            if fam in row and start is None:
                start=idx
            if fam not in row and start is not None:
                spans.append((fam,start,idx));start=None
    return spans

def score(truth,heard):
    tp=sum(len(x&y) for x,y in zip(truth,heard,strict=True))
    fp=sum(len(y-x) for x,y in zip(truth,heard,strict=True))
    fn=sum(len(x-y) for x,y in zip(truth,heard,strict=True))
    spans=episodes(truth)
    by=[]
    for fam,a,b in spans:
        idx=next((k for k in range(a,b) if fam in heard[k]),None)
        by.append(dict(family=fam,start_tick=a+1,end_tick=b,first_alert_tick=None if idx is None else idx+1,
                  detection_latency_h=None if idx is None else idx-a))
    delays=[r["detection_latency_h"] for r in by if r["detection_latency_h"] is not None]
    return dict(true_positive_family_ticks=tp,false_alarm_family_ticks=fp,missed_family_ticks=fn,
          precision=round(tp/(tp+fp),8) if tp+fp else None,recall=round(tp/(tp+fn),8) if tp+fn else None,
          detected_episodes=len(delays),missed_episodes=len(spans)-len(delays),episode_count=len(spans),
          mean_detection_latency_h=round(mean(delays),8) if delays else None,episodes=by)

def recovery(records,truth):
    last=max((k for k,x in enumerate(truth) if x),default=None)
    if last is None:
        return dict(status="no_injected_faults",sustained_start_tick=None,temporary_windows=[])
    streak=[]
    windows=[]
    n=len(records)
    for k in range(last+1,n+1):
        if k<n and not records[k]:
            streak.append(k+1)
        elif streak:
            if len(streak)>=s.RECOVERY_WINDOW:
                windows.append((streak[0],len(streak),k==n))
            streak=[]
    sustained=next((x for x in windows if x[2]),None)
    return dict(status="sustained_to_end" if sustained else "unresolved",
                last_injection_tick=last+1,sustained_start_tick=sustained[0] if sustained else None,
                recovery_latency_h=sustained[0]-(last+1) if sustained else None,
                temporary_windows=[list(x[:2]) for x in windows if not x[2]])

def run(name,hours,*,full_trace=False):
    seed,group,edges=s.schedule(name,hours)
    w=garden.initial()
    origin=garden.balances(w)
    maxima=dict.fromkeys(origin,0.0)
    truth=[]
    heard={k:[] for k in observe.METHODS}
    timeline=[]
    breach=[]
    alerts=Counter()
    quality=Counter()
    prev=None
    last_sig=None
    head=plant.ZERO
    obs_head=plant.ZERO
    retries=0
    grefused=0
    gpreview=0
    watchticks=Counter()
    fallback=0
    trace=[]
    cf=None
    power_short=[]
    for tick in range(hours):
        direct=active_at(edges,tick)
        dep=plant.cascade(w,direct)
        legacy=fallback_needed(direct)
        fallback+=legacy
        w,f=plant.advance(w,direct|dep,legacy_fallback=legacy)
        t=tick+1
        head=plant.history_step(head,t,w,direct,dep,legacy)
        packet=observe.sense(w,f,direct,transport(direct,t,prev),prev)
        obs_head=digest(dict(previous=obs_head,packet=packet))
        votes,watch,q=observe.advise(packet,prev,retries)
        quality[q]+=1
        if watch["recovery_requested"]:
            retries+=1
        watchticks[watch["mode"]]+=1
        alerts.update(watch["findings"])
        truth.append({s.FAMILY[k] for k in direct})
        for k in heard:
            heard[k].append(set(votes[k]))
        failed=limits(w,f)
        breach.append(failed)
        power_short.append(f["base_load_unmet_kwh"])
        for k,v in garden.balances(w).items():
            maxima[k]=max(maxima[k],abs(v-origin[k]))
        # Preview only when reporting can change or on regular diagnostic sampling.
        signature=(tuple(sorted(direct)),tuple(sorted(dep)),tuple(votes["C"]),tuple(failed),
                   tuple(watch["findings"]),watch["recovery_requested"],q)
        sample=(tick==0 or t==hours or t%24==0 or signature!=last_sig)
        if sample or full_trace:
            sh=observe.shadow(packet,name)
            grefused+=sh["refused"] if sample else 0
            gpreview+=int(sample)
            if sample and cf is None and "reserve_power" in sh["advisory"] and t<hours:
                cf=compare_counterfactual(w,edges,t,hours)
            row=dict(tick=t,truth=sorted(direct),observed=dict(tick=packet["sample_tick"],
                      battery_kwh=packet["channels"]["battery_kwh"],water_mol=packet["channels"]["water_mol"],
                      habitat_o2_kpa=packet["channels"]["habitat_o2_kpa"],food_mol=packet["channels"]["food_mol"],
                      quality=q),hypotheses=votes["C"],guardian=sh["guardian"],watchdog=watch["findings"],
                     violations=failed,cascades=sorted(dep),advisory=sh["advisory"],
                     recovery=["diagnostic_restart_requested_no_effect"] if watch["recovery_requested"] else [],
                     shadow_conflicts=sh["conflicts"],projection_sha256=sh["projection_sha256"],
                     legacy_fallback=legacy)
            if sample: timeline.append(row)
            if full_trace:
                trace.append(dict(tick=t,common_observation=packet,truth=sorted(direct),cascades=sorted(dep),
                    diagnosis=votes,guard_preview=sh,watchdog=watch,violations=failed,physical_chain=head))
        last_sig=signature
        prev=packet
    physical=dict(violation_ticks=sum(bool(r) for r in breach),limits_counts=dict(sorted(Counter(v for r in breach for v in r).items())),
          unmet_metabolism_mol=round(w.breath.unmet_respiration_mol,8),unmet_water_mol=round(w.breath.unmet_water_mol,8),
          unmet_base_load_kwh=round(fsum(power_short),8),consumed_kwh=round(w.breath.consumed_kwh,8),
          generated_kwh=round(w.breath.generated_kwh,8),max_conservation_residuals={k:round(v,12) for k,v in maxima.items()},
          fallback_ticks=fallback,recovery=recovery(breach,truth))
    rec=physical["recovery"]
    for row in timeline:
        t=row["tick"]
        if t==rec.get("sustained_start_tick"):
            row["recovery"].append("sustained_in_limit_through_end")
        if any(t==win[0] for win in rec["temporary_windows"]):
            row["recovery"].append("temporary_in_limit_later_relapsed")
        if t==hours and rec["status"]=="unresolved":
            row["recovery"].append("unresolved_at_campaign_end")
    final=dict(scenario=name,seed=seed,hours=hours,group=group,truth_sha256=head,observation_sha256=obs_head,
          schedule=[asdict(e) for e in edges],common_plant=physical,metrics={k:score(truth,x) for k,x in heard.items()},
          quality_ticks=dict(sorted(quality.items())),watchdog_counts=dict(sorted(alerts.items())),
          watchdog_modes=dict(watchticks),diagnostic_restart_requests=retries,guardian_refusals_observed=grefused,
          guardian_preview_samples=gpreview,unauthorized_effects=0,isolated_counterfactual=cf,timeline=timeline)
    if full_trace:
        final["full_trace"]=trace
        final["trace_schema"]=TRACE_SCHEMA
    return final

def campaign():
    runs=[run(k,h) for k,h in s.jobs()]
    agg={}
    held=[r for r in runs if r["group"]=="held_out"]
    for choice in observe.METHODS:
        agg[choice]={k:sum(r["metrics"][choice][k] for r in held) for k in
           ("detected_episodes","missed_episodes","false_alarm_family_ticks","true_positive_family_ticks","missed_family_ticks")}
    c,a=agg["C"],agg["A"]
    return dict(schema=SCHEMA,baseline=BASE,authority="none",approaches=observe.STRATEGIES,criteria=s.CRITERIA,
                disposition="NOT_PROMOTED",holds=dict(less_missed=c["missed_episodes"]<a["missed_episodes"],
                no_extra_false_alarms=c["false_alarm_family_ticks"]<=a["false_alarm_family_ticks"],
                effects=0,approval=False),held_out=agg,results=runs)
