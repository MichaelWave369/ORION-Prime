"""Aggregate the frozen mission research campaign without sharing evaluator labels."""
from collections import Counter
from fractions import Fraction

from . import campaign,design as d,fixtures,paired

def identities(run):
    return dict(name=run["name"],hours=run["hours"])

def reduction(samples, successes):
    return successes*100//samples if samples else None

def aggregate():
    contexts={m:[Counter(),dict(latency=[],detection=[],onset_error=[],duration_error=[]),Counter(),Counter()]
              for m in d.CHOICES}
    results,timelines,alarms=[],[],[]
    for n,h in d.jobs():
        run=campaign.simulate(n,h)
        partition=d.CATALOG[n][0]
        info=dict(**identities(run),partition=partition,chains=run["chains"],
                  unresolved_hazards=run["state"]["truth"]["hazards"],scores={},observation_cost={},
                  integrity=run["integrity"],raw_alarm_minutes=run["exposure"].get("raw_alarm_minutes",0))
        for m in d.CHOICES:
            counts,times=campaign.score(run,m)
            cost=run["state"]["observers"][m]["stats"] if m in "DEF" else {
                "primary":h*len(d.FAMILIES),"polls":h,"reference":0,"sync":0,
                "credits":h*(d.OBSERVATION["poll"]+len(d.FAMILIES)*d.OBSERVATION["primary_read"]),
                "window_peak":(d.OBSERVATION["epoch_minutes"]//60)*(1+len(d.FAMILIES))}
            info["scores"][m]=campaign.summary(counts,times)
            info["observation_cost"][m]=cost
            if partition in ("held_out","compromise"):
                c,t,b,q=contexts[m]
                c.update(counts)
                for k,v in times.items():
                    t[k].extend(v)
                b.update({k:v for k,v in cost.items() if k!="window_peak"})
                b["window_peak"]=max(b["window_peak"],cost["window_peak"])
                q.update(run["integrity"].get(m,{}))
        results.append(info)
        alarms.append(dict(**identities(run),transitions=run["raw_alarm_transitions"],
                           sha256=run["chains"]["alarms"]))
        if run["trace"]:
            timelines.append(dict(**identities(run),timeline=run["trace"]))
    # The restart fixture is validation, never part of the held-out denominator.
    extra=campaign.simulate("restart",72)
    timelines.append(dict(**identities(extra),timeline=extra["trace"]))
    benchmark={k:campaign.summary(v[0],v[1]) for k,v in contexts.items()}
    costs={k:dict(v[2]) for k,v in contexts.items()}
    integrity={k:dict(v[3]) for k,v in contexts.items()}
    numerics={str(h):fixtures.convergence(h*60) for h in d.HOURS}
    account=all(not any(r["absolute_residual_max"].values())
                for x in numerics.values() for r in x["runs"])
    # Bound endpoint differences at 5 min as a fraction of one-minute ending
    # stocks or initial design quantity; near-zero states do not divide by zero.
    numeric_bound=all(all(Fraction(error,max(1,x["runs"][0]["end_state"][p],
                fixtures.Plant().state[p]))<=Fraction(1,20)
                for p,error in x["comparisons"][0]["absolute_end_stock_error"].items())
                and not x["comparisons"][0]["first_minute_model_hazard_absent_at_resolution"]
                for x in numerics.values())
    order=paired.lab()
    e=benchmark["E"]
    f=benchmark["F"]
    eps=d.GATES
    at_least=lambda value,bound: value is not None and value>=bound
    at_most=lambda value,bound: value is not None and value<=bound
    compromised=integrity["F"]
    get=lambda k:compromised.get(k,0)
    common=reduction(get("common_mode_evaluations"),get("common_mode_detected"))
    abstention=reduction(get("uncertain"),get("uncertain_without_claim"))
    # Promotion is joint clean/compromised criteria, not an average.
    gate=dict(
        zero_premature=e["premature"]==f["premature"]==0,
        recovery_coverage=all(at_least(x["recovery_percent"],eps["recovery_percent"]) for x in (e,f)),
        recovery_latency=all(at_most(x["latency_p90_minutes"],eps["recovery_p90"]) for x in (e,f)),
        relapse_coverage=all(at_least(x["relapse_percent"],eps["relapse_percent"]) for x in (e,f)),
        brief_critical=all(at_least(x["brief_percent"],eps["brief_percent"]) for x in (e,f)),
        zero_false_relapse=e["false_relapses"]==f["false_relapses"]==0,
        detection_latency=all(at_most(x["detection_p90_minutes"],eps["detect_p90"]) for x in (e,f)),
        onset_error=all(at_most(x["onset_error_p90_minutes"],eps["onset_p90"]) for x in (e,f)),
        duration_error=all(at_most(x["duration_error_p90_minutes"],eps["duration_p90"]) for x in (e,f)),
        false_temporal_corroboration=get("false_temporal_corroboration")==0,
        false_independence=get("false_independence")==0,
        known_and_hidden_common_clock_detection=at_least(common,eps["common_mode_percent"]),
        ambiguity_abstention=at_least(abstention,eps["ambiguity_abstention_percent"]),
        observation_budget=all(costs[k]["window_peak"]<=eps["budget_window"] for k in ("E","F"))
                           and costs["E"]["credits"]<costs["D"]["credits"],
        paired_accuracy=order["accuracy_percent"]>=eps["paired_accuracy_percent"],
        paired_resolution=order["resolution_percent"]>=eps["paired_resolution_percent"],
        paired_zero_incorrect=order["incorrect_confident"]==0,
        numerical_convergence=numeric_bound,mass_energy_accounting=account,zero_effects=True)
    report=dict(schema=d.SCHEMA,base=d.BASE,parent_manifest_sha256=d.PARENT,
                disposition="NOT_PROMOTED",gates=gate,gates_config=eps,
                simulation_only=True,execution_authority=False,unauthorized_effects=0,
                benchmark=benchmark,observation_cost=costs,integrity=integrity,runs=results,
                numerics=numerics,common_detection_percent=common,ambiguity_abstention_percent=abstention,
                paired={k:v for k,v in order.items() if k!="pairs"},
                replay_gate="see retained actual cold-process evidence and reproduce command")
    return report,dict(schema=d.TIMELINE,runs=timelines),order,dict(schema="orion.temporal.alarms.v1",runs=alarms)
