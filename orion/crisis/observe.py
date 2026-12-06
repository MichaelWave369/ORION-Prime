"""Telemetry generation and equal-input crisis advisers."""
from orion.breath import control as bc,model as b
from orion.garden import mission as gm
from orion.council import contracts as c, mission as council, services
from . import watchdog

THERMAL_MARGIN=8
METHODS=("A","B","C")
STRATEGIES={"A":"deterministic_thresholds_and_shared_legacy_fallback",
            "B":"council_shadow_with_rule_hypotheses",
            "C":"council_shadow_with_independent_watchdog"}
COUNCIL_PROJECTION="orion.crisis.observed_council_projection.v1"

def sense(world,flow,direct,transport,prior):
    z=bc.indicators(world.breath)
    a=gm.indicate(world)
    s=world.breath
    observed=dict(habitat_o2_kpa=z["habitat"]["o2_kpa"],habitat_co2_kpa=z["habitat"]["co2_kpa"],
            habitat_pressure_ratio=z["habitat"]["pressure_ratio"],habitat_o2_ratio=z["habitat"]["o2_ratio"],
            service_pressure_ratio=z["service"]["pressure_ratio"],service_o2_ratio=z["service"]["o2_ratio"],
            service_co2_kpa=z["service"]["co2_kpa"],habitat_temperature_k=z["habitat"]["temperature_k"],
            service_temperature_k=z["service"]["temperature_k"],
            temperature_excursion_k=max(abs(y["temperature_delta_k"]) for y in z.values()),
            food_mol=a["food_mol"]+a["edible_mol"]+a["emergency_food_mol"],
            water_mol=a["water_mol"],battery_kwh=a["battery_kwh"],standing_mol=a["standing_mol"],
            edible_mol=a["edible_mol"],nutrient_n_mol=a["nutrient_n_mol"],nutrient_p_mol=a["nutrient_p_mol"],
            recovered_feed_mol=flow["recovered_water_feed_mol"],
            base_load_unmet_kwh=flow["base_load_unmet_kwh"],
            last_unmet_metabolism=flow["respiration_glucose_mol"] < 8-1e-9,
            lamp_available=True,water_loop_available=flow["recovered_water_feed_mol"]>5,
            chemical_loop_available=flow["electrolysis_water_mol"]>=5,cooling_available=flow["cooling_kj"]>100)
    sample_tick=s.tick
    held="stale" in direct and prior is not None
    if held:
        observed=dict(prior["channels"])
        sample_tick=prior["sample_tick"]
    if not held:
        observed["co2_reference_kpa"]=observed["service_co2_kpa"]
    if not held and ("drift" in direct or "conflicting" in direct) and observed["service_co2_kpa"] is not None:
        observed["service_co2_kpa"]+=.42 if "drift" in direct else 1.25
    if "missing" in direct:
        for k in ("habitat_o2_ratio","habitat_pressure_ratio","water_mol"):
            observed[k]=None
    return dict(tick=s.tick,sample_tick=sample_tick,channels={
                k:round(v,8) if type(v) is float else v for k,v in observed.items()},transport=dict(transport))

def threshold(ch):
    tests=[]
    for k,l,h in (("habitat_pressure_ratio",.85,1.15),("service_pressure_ratio",.85,1.15),
                  ("habitat_o2_ratio",.8,1.2),("service_o2_ratio",.8,1.2)):
        if ch[k] is not None and not l<=ch[k]<=h: tests.append("atmosphere")
    for k in ("habitat_co2_kpa","service_co2_kpa"):
        if ch[k] is not None and ch[k]>1.5: tests.append("atmosphere")
    if ch["temperature_excursion_k"]>THERMAL_MARGIN: tests.append("thermal")
    if ch["battery_kwh"]<5 or ch["base_load_unmet_kwh"]>1e-9: tests.append("power")
    if ch["water_mol"] is not None and ch["water_mol"]<1000: tests.append("water")
    if ch["standing_mol"]<18: tests.append("ecosystem")
    return set(tests)

def quality(packet):
    ch=packet["channels"]
    return {
        "missing":any(v is None for v in ch.values()),
        "stale":packet["tick"]-packet["sample_tick"]>0,
        "contradictory":abs(ch["co2_reference_kpa"]-ch["service_co2_kpa"])>.25,
    }

def advise(packet,previous,retries):
    ch=packet["channels"]
    t=packet["transport"]
    q=quality(packet)
    a=threshold(ch)
    b=set(a)
    if q["missing"] or q["stale"] or q["contradictory"]:
        b.add("telemetry")
    if previous and not q["stale"]:
        before=previous["channels"]
        if ch["battery_kwh"]<before["battery_kwh"]-4:
            b.add("power")
        if ch["temperature_excursion_k"]>before["temperature_excursion_k"]+.35:
            b.add("thermal")
        if ch["standing_mol"]<before["standing_mol"]-5:
            b.add("ecosystem")
        if ch["water_mol"] is not None and before["water_mol"] is not None and ch["water_mol"]<before["water_mol"]-100:
            b.add("water")
    if t["unavailable"]:
        b.add("specialists")
    w=watchdog.evaluate(tick=packet["tick"],last_heartbeat=t["last_heartbeat"],last_progress=t["last_progress"],
            snapshot_tick=packet["sample_tick"],unavailable=tuple(t["unavailable"]),output_valid=t["output_valid"],
            expires_tick=t["expires_tick"],guardian_available=t["guardian_available"],
            remaining_budget=t["remaining_budget"],retries_used=retries)
    findings=w["findings"]
    d=set(b)
    if any(x in findings for x in ("missing_heartbeat","stalled_processing","guardian_unavailable","budget_exhausted")):
        d.add("supervisor")
    if not t["output_valid"] or t["duplicate"] or t["expires_tick"]<packet["tick"]:
        d.add("integrity")
    if any(q.values()) or t["duplicate"] or not t["output_valid"]:
        quality_label="contradictory_or_unavailable"
    elif len(d)>1:
        quality_label="ambiguous_multi_cause"
    elif d:
        quality_label="bounded_family_hypothesis"
    else:
        quality_label="no_hypothesis"
    return dict(A=sorted(a),B=sorted(b),C=sorted(d)),w,quality_label

def shadow(packet,mission):
    """Project telemetry into the existing Council ABI, with NO permission interface."""
    ch,t=packet["channels"],packet["transport"]
    q=quality(packet)
    mode="hybrid"
    obs={k:ch[k] for k in c.OBS if k in ch}
    obs["atmospheric_imbalance"]="atmosphere" in threshold(ch)
    inv={k:ch[k] for k in c.INV}
    eco={k:ch[k] for k in c.ECO}
    eq={k:ch[k+"_available"] for k in c.EQUIP}
    if q["missing"] or q["stale"]:
        obs["habitat_o2_kpa"]=None
    unavailable=set(t["unavailable"])
    if not t["guardian_available"]:
        unavailable.add("Guardian")
    conflicting=["observations/atmospheric_imbalance"] if q["contradictory"] else []
    missing=sorted(f"{group}/{key}" for group,d in (("observations",obs),("inventories",inv),
                   ("ecosystem",eco),("equipment",eq)) for key,v in d.items() if v is None)
    projection=c.Snapshot.from_dict(dict(schema=c.SNAPSHOT,domain=c.DOMAIN,mission=mission,tick=packet["tick"],mode=mode,
           observations=obs,inventories=inv,ecosystem=eco,equipment=eq,
           forecasts=dict(garden=dict(method="deterministic_first_garden",horizon_h=1,
                        biomass_growth_mol_interval=[0.0,round(min(16,eco["standing_mol"]*.09,
                                                        max(0,inv["battery_kwh"]-18)/.20),8)],
                        uncertainty="illustrative_unobserved_faults_not_covered"),competing=[],
                        ridge=dict(disposition="NOT_PROMOTED",weights_sha256=c.WEIGHTS)),
           constraints=dict(policy=c.POLICY,policy_sha256=c.POLICY_SHA256,
                            human_hold=not t["guardian_available"] or not t["output_valid"] or t["duplicate"] or
                            t["expires_tick"]<packet["tick"],application="none",resource_units="synthetic_planning_tokens",
                            reviewers_available=sorted(set(c.SPECIALISTS)-unavailable)),
           provenance=dict(reference_revision=c.BASE,plant_sha256=c.digest(ch),
                           fixture_sha256=c.digest(dict(schema=COUNCIL_PROJECTION,packet=packet)),
                           source="garden_replay_plus_declared_fixture"),
           missing=missing,contradictions=conflicting))
    reports,proposals=services.evaluate(projection,tuple(unavailable))
    a=council.arbitrate(projection,reports,proposals,"priority")
    x=council.conflicts_for(proposals,a["resource_budget"])
    # Guardian inspection is existing policy preview only; no fixture grants are minted here.
    if not t["guardian_available"]:
        status="guardian_unavailable_no_admission"
    elif a["refused"]:
        status="policy_preview_refused_no_admission"
    else:
        status="preview_only_no_admission"
    return dict(projection_sha256=projection.sha256,guardian=status,refused=len(a["refused"]),
                advisory=a["selected"],conflicts=[f"{r['a']} vs {r['b']}: {r['reason']}" for r in x])
