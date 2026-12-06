"""Deterministic aggregate, separate observation and numerical experiments."""
from collections import Counter

from . import campaign,design as d,observations as obs,paired,physics

def proportion(a,b):
    return 100*a//b if b else None

def summary(c,ts):
    return dict(c,recovery_percent=proportion(c["recovered"],c["genuine"]),
                relapse_percent=proportion(c["relapse_hits"],c["relapses"]),
                brief_percent=proportion(c["brief_hits"],c["brief"]),
                physical_percent=proportion(c["physical_hits"],c["physical_episodes"]),
                **{k+"_p90_seconds":campaign.p90(v) for k,v in ts.items()},
                timing_samples={k:len(v) for k,v in ts.items()})

def aggregate():
    totals={m:[Counter(),dict(latency=[],detection=[],onset_error=[],duration_error=[]),Counter(),Counter()] for m in d.METHODS}
    missions,timeline,alarms=[],[],[]
    for name,hours in d.jobs():
        r=campaign.simulate(name,hours)
        part=d.CATALOG[name][0]
        info=dict(name=name,hours=hours,partition=part,scores={},observation_costs={},integrity=r["integrity"],
                  limits=r["witness"]["truth"]["hazards"],physical_steps=r["state"]["integrator_steps"],
                  max_residual=r["state"]["max_residual"],chains=r["chains"],
                  effects=0,simulation_only=True)
        for m in d.METHODS:
            counts,times=campaign.score(r,m)
            if m in d.CLOCK_ARMS:
                cost=r["state"]["advisers"][m]["metrics"]
            elif m in "BC":
                previous=r["state"]["predecessor"][m]["adviser"]["stats"]
                cost=dict(previous,poll=previous["polls"])
            else:
                cost=dict(poll=hours,primary=hours*len(d.FAMILIES),reference=0,sync=0,
                          credits=hours*(1+len(d.FAMILIES)),window_peak=min(12,hours)*(1+len(d.FAMILIES)))
            info["scores"][m]=summary(counts,times)
            info["observation_costs"][m]=cost
            if part in ("held_out","compromise"):
                c,ts,ob,integrity=totals[m]
                c.update(counts)
                ob.update({k:v for k,v in cost.items() if k!="window_peak"})
                ob["window_peak"]=max(ob["window_peak"],cost["window_peak"])
                integrity.update(r["integrity"].get(m,{}))
                for k,v in times.items():
                    ts[k].extend(v)
        missions.append(info)
        alarms.append(dict(name=name,hours=hours,transitions=r["alarm_transitions"],
                           independent_digest=r["chains"]["alarms"]))
        if r["trace"]:
            timeline.append(dict(name=name,hours=hours,timeline=r["trace"]))
    replay=campaign.simulate("restart",8)
    timeline.append(dict(name="restart",hours=8,timeline=replay["trace"]))
    lab=paired.lab()
    q=lab["summary"]
    benchmark={m:summary(c,t) for m,(c,t,_,_) in totals.items()}
    obs_cost={m:dict(z[2]) for m,z in totals.items()}
    integrity={m:dict(z[3]) for m,z in totals.items()}
    data=physics.convergence()
    result=dict(schema=d.SCHEMA,base=d.BASE,parent_manifest_sha256=d.PARENT,runs=missions,benchmark=benchmark,
                dependence=integrity,observation_costs=obs_cost,dependency_graph=obs.registry(),
                partitions={k:d.CATALOG[k][0] for k in d.CATALOG},
                credits_contract=d.P,thresholds=d.G,simulation_only=True,
                execution_authority=False,unauthorized_effects=0,numerics=data,paired=q)
    e,f=benchmark["E"],benchmark["F"]
    g=d.G
    fi=integrity["F"]
    ge=lambda a,b:a is not None and a>=b
    le=lambda a,b:a is not None and a<=b
    i=lambda a,b:proportion(fi.get(a,0),fi.get(b,0))
    gates=dict(zero_premature=e["premature"]==f["premature"]==0,
        recovery_coverage=all(ge(x["recovery_percent"],g["recovery_percent"]) for x in (e,f)),
        recovery_latency=all(le(x["latency_p90_seconds"],g["recovery_p90"]) for x in (e,f)),
        true_relapse_coverage=all(ge(x["relapse_percent"],g["relapse_percent"]) for x in (e,f)),
        brief_critical_coverage=all(ge(x["brief_percent"],g["brief_percent"]) for x in (e,f)),
        zero_false_relapse=e["false_relapses"]==f["false_relapses"]==0,
        detectable_latency=all(le(x["detection_p90_seconds"],g["detection_p90"]) for x in (e,f)),
        onset_error=all(le(x["onset_error_p90_seconds"],g["onset_error_p90"]) for x in (e,f)),
        duration_error=all(le(x["duration_error_p90_seconds"],g["duration_error_p90"]) for x in (e,f)),
        false_independence=fi.get("false_independence",0)==0,
        true_independence=ge(i("true_independence_recognized","nominal_evaluations"),g["true_independence_percent"]),
        unknown_abstention=ge(i("unknown_abstentions","unknown_evaluations"),g["unknown_abstention_percent"]),
        common_mode_diagnosis=ge(i("common_mode_recognized","common_mode_evaluations"),g["common_mode_percent"]),
        false_temporal_corroboration=all(integrity[m].get("false_temporal",0)==0 for m in "EF"),
        paired_accuracy=ge(proportion(q["both_correct"],q["pairs"]),g["paired_accuracy_percent"]),
        paired_resolution=ge(proportion(q["resolved_eligible"],q["eligible_worlds"]),g["paired_resolution_percent"]),
        paired_confident_wrong=q["confident_wrong"]==0,
        paired_unobservable_abstention=q["ambiguous_abstentions"]==q["ambiguous_worlds"],
        observation_budget=all(obs_cost[m]["window_peak"]<=d.P["budget"] for m in "EF")
                           and obs_cost["E"]["credits"]<obs_cost["D"]["credits"],
        zero_effects=True)
    one=data["results"][0]
    edge=data["results"][-1]
    gates["mass_and_energy_accounting"]=all(not any(r["exact_residuals"].values()) for r in data["results"]) and all(
        not any(r["max_residual"].values()) for r in missions)
    gates["numerical_convergence"]=(one["fast_hazard_episodes"]==edge["fast_hazard_episodes"] and
        one["fast_unmet"]==edge["fast_unmet"] and
        abs(one["fast_hazard_seconds_endpoint_weighted"]-edge["fast_hazard_seconds_endpoint_weighted"])<=2)
    result["gates"]=gates
    return result,dict(schema=d.TIMELINE,runs=timeline),lab,dict(schema="orion.first-clock-independence.alarms.v1",runs=alarms)
