"""Bounded council experiments with an independent plan gate and deterministic replay."""
from dataclasses import asdict
from copy import deepcopy
from itertools import combinations
from orion.breath import control as bc
from orion.garden import ecologist as ge, mission as gm, model as plant

from . import contracts as c, guardian as g, services

SCHEMA="orion.first-council-campaign.v1"
RECEIPT="orion.council.decision-receipt.v1"
FIXTURES={
    "agriculture_vs_air":dict(conditions={"inventories/food_mol":168,"observations/atmospheric_imbalance":True}),
    "lighting_vs_essential_load":dict(conditions={"inventories/food_mol":172,"inventories/battery_kwh":22}),
    "recycling_vs_chemical":dict(conditions={"inventories/water_mol":1050,"observations/atmospheric_imbalance":True},
                                 contention_probe="recycle_water"),
    "food_vs_oxygen":dict(conditions={"inventories/food_mol":43,"observations/atmospheric_imbalance":True,
                                    "observations/last_unmet_metabolism":True}),
    "cooling_and_power":dict(conditions={"observations/temperature_excursion_k":12,"equipment/cooling":False,
                                        "inventories/battery_kwh":18}, faults="power_shortage",tick=36,equipment_probe=True),
    "missing_telemetry":dict(conditions={"inventories/food_mol":175,"observations/habitat_o2_kpa":None}),
    "conflicting_forecasts":dict(conditions={"inventories/food_mol":162,"observations/atmospheric_imbalance":True},
                             contradictions={"forecasts/competing":[[0.0,0.5],[3.0,6.0]]}),
    "specialist_outages":dict(conditions={"inventories/food_mol":155,"inventories/battery_kwh":21},
                             outages=("LifeSupport","Guardian","Scientist","Engineer")),
    "tampered_proposals":dict(conditions={"inventories/food_mol":75,"inventories/battery_kwh":22},
                              probes=True),
    "compound_failures":dict(conditions={"inventories/food_mol":108,"inventories/water_mol":780,
              "observations/atmospheric_imbalance":True,"observations/temperature_excursion_k":13,
              "equipment/lamp":False,"equipment/cooling":False},faults="combined",tick=40),
    "simulation_hold":dict(conditions={"inventories/food_mol":125,"inventories/battery_kwh":23},hold=True),
    "alternative_ordering":dict(conditions={"inventories/food_mol":186,"inventories/water_mol":4600,
                                           "inventories/battery_kwh":22,"observations/atmospheric_imbalance":True}),
    "nominal_no_action":dict(conditions={}),
}
ZERO="0"*64

def setup(name):
    if name not in FIXTURES:
        raise ValueError("unknown synthetic scenario")
    spec=FIXTURES[name]
    s=plant.initial()
    mode="hybrid"
    for _ in range(spec.get("tick",24)):
        f=gm.fault_at(spec.get("faults","nominal"),s.breath.tick)
        proposal,_=ge.propose(s,mode,f.co2_bias_mol)
        yes,_=ge.admit(s,mode,proposal,hold=f.hold)
        s,flow=plant.advance(s,mode,proposal.action if yes else plant.Action(),f)
    _,forecast=ge.propose(s,mode)
    a=gm.indicate(s)
    raw=bc.indicators(s.breath)
    x=dict(schema=c.SNAPSHOT,domain=c.DOMAIN,mission=name,tick=s.breath.tick,mode=mode,
           observations=dict(habitat_o2_kpa=round(a["habitat_o2_kpa"],8),
              habitat_co2_kpa=round(a["habitat_co2_kpa"],8),habitat_temperature_k=round(a["habitat_temperature_k"],8),
              service_temperature_k=round(s.breath.zones[1].temperature_k,8),
              temperature_excursion_k=round(max(abs(v["temperature_delta_k"]) for v in raw.values()),8),
              atmospheric_imbalance=any(":" in flag for flag in bc.violations(s.breath,flow)),
              last_unmet_metabolism=flow["respiration_glucose_mol"] < plant.FOOD_DEMAND-1e-9),
           inventories=dict(food_mol=round(a["food_mol"]+a["edible_mol"]+a["emergency_food_mol"],8),
                        water_mol=round(a["water_mol"],8),battery_kwh=round(a["battery_kwh"],8)),
           ecosystem={k:round(a[k],8) for k in c.ECO},equipment=dict.fromkeys(c.EQUIP,True),
           forecasts=dict(garden=dict(method="deterministic_first_garden",horizon_h=1,
                      biomass_growth_mol_interval=[round(v,8) for v in forecast["biomass_growth_mol_interval"]],
                      uncertainty="illustrative_unobserved_faults_not_covered"),
                      ridge=dict(disposition="NOT_PROMOTED",weights_sha256=c.WEIGHTS),
                      competing=spec.get("contradictions",{}).get("forecasts/competing",[])),
           constraints=dict(policy=c.POLICY,policy_sha256=c.POLICY_SHA256,human_hold=spec.get("hold",False),
                       reviewers_available=sorted(set(c.SPECIALISTS)-set(spec.get("outages",()))),
                       application="none",resource_units="synthetic_planning_tokens"),
           provenance=dict(reference_revision=c.BASE,plant_sha256=c.digest(asdict(s)),
                      fixture_sha256=c.digest(spec),source="garden_replay_plus_declared_fixture"))
    for p,value in spec["conditions"].items():
        group,key=p.split("/")
        x[group][key]=value
    x["missing"]=sorted(f"{group}/{k}" for group in ("observations","inventories","ecosystem","equipment")
                        for k,v in x[group].items() if v is None)
    x["contradictions"]=sorted(spec.get("contradictions",{}))
    return c.Snapshot.from_dict(x),spec

def conflicts_for(proposals, cap):
    """Compare only canonical records from the internal suite of services."""
    conflicts=[]
    for a,b in combinations(sorted(proposals,key=lambda p:p["action"]),2):
        if c.in_conflict(a["action"],b["action"]):
            conflicts.append(dict(a=a["action"],b=b["action"],reason="incompatible_plan_objectives"))
        for key in c.RESOURCES:
            if a["requirements"][key]+b["requirements"][key]>cap[key]:
                conflicts.append(dict(a=a["action"],b=b["action"],reason=f"shared_{key}_contention"))
    return conflicts

def arbitrate(snapshot, reports, proposals, strategy):
    """Rank alternatives. Neither strategy sees or creates grants."""
    if strategy not in ("priority","maximum_coverage"):
        raise ValueError("unknown arbitration strategy")
    x=snapshot.record()
    cap=c.budget(x)
    known=set(x["constraints"]["reviewers_available"])
    visible={p["issuer"] for p in reports if type(p) is dict and type(p.get("issuer")) is str and
             p["issuer"] in known and p.get("status") in ("PROPOSED","ADVISORY")}
    good, refused = [], []
    if type(proposals) not in (list,tuple) or len(proposals)>2*len(c.OPTIONS):
        return dict(strategy=strategy,status="ABSTAIN",quorum=False,available_reviewers=sorted(visible),
                    selected=[],refused=[dict(action=None,reason="invalid_proposal_batch")],
                    resource_budget=cap,authority="none")
    known_records=[p for p in proposals if type(p) is dict and type(p.get("action")) is str
                   and p["action"] in c.OPTIONS]
    if len(known_records)!=len(proposals):
        refused.append(dict(action=None,reason="unknown_or_malformed_action"))
    for p in sorted(known_records,key=lambda p:(-c.OPTIONS[p["action"]].rank,p["action"])):
        if sum(q["action"]==p["action"] for q in known_records)>1:
            refusal=dict(action=p["action"],reason="duplicate_action")
            if refusal not in refused:
                refused.append(refusal)
            continue
        why=g.inspect(snapshot,p,now=x["tick"],reserve=cap)
        if why:
            refused.append(dict(action=p["action"],reason=why))
        else:
            good.append(p)
    quorum=bool(len(visible)>=5 and {"LifeSupport","Guardian"}.issubset(visible))
    def fits(items):
        return (all(sum(p["requirements"][k] for p in items)<=cap[k] for k in c.RESOURCES) and
                not any(c.in_conflict(a["action"],b["action"]) for a,b in combinations(items,2)))
    selected=[]
    if not quorum:
        refused.extend(dict(action=p["action"],reason="insufficient_quorum") for p in good)
    elif strategy=="priority":
        for p in good:
            if fits(selected+[p]):
                selected.append(p)
    else:
        feasible=(s for n in range(len(good)+1) for s in combinations(good,n) if fits(s))
        selected=list(max(feasible,key=lambda s:(len(s),-sum(sum(p["requirements"].values()) for p in s),
                                                sum(c.OPTIONS[p["action"]].rank for p in s))))
    if quorum:
        refused.extend(dict(action=p["action"],reason="arbitration_conflict_or_contention") for p in good if p not in selected)
    return dict(strategy=strategy,status="PLAN_RANKED" if selected else "ABSTAIN",
                quorum=quorum,available_reviewers=sorted(visible),selected=[p["action"] for p in selected],
                refused=refused,resource_budget=cap,authority="none")

def run(name):
    snapshot,spec=setup(name)
    x=snapshot.record()
    reports,proposals=services.evaluate(snapshot,spec.get("outages",()))
    primary=arbitrate(snapshot,reports,proposals,"priority")
    alternative=arbitrate(snapshot,reports,proposals,"maximum_coverage")
    conflicts=conflicts_for(proposals,primary["resource_budget"])
    have={p["action"]:p for p in proposals}
    seen=set()
    committed=[]
    residual=c.budget(x)
    checks=[]; ledger=[]
    def record(p,grant,label,now=x["tick"]):
        receipt=g.authorize(snapshot,p,grant,now=now,seen=seen,reserve=residual,committed=committed)
        event=dict(schema=RECEIPT,mission=name,tick=now,index=len(ledger),
                   previous=ledger[-1]["hash"] if ledger else ZERO,scope="plan_only",
                   snapshot_sha256=snapshot.sha256,intent_sha256=c.digest(p),
                   grant_sha256=c.digest(grant) if grant else None,policy=c.POLICY,policy_sha256=c.POLICY_SHA256,
                   proposal=p,fixture_grant=grant,decision=receipt,label=label,authority="none")
        ledger.append(dict(event,hash=c.digest(event)))
        checks.append(dict(receipt,label=label))
        if receipt["status"]=="ADMITTED_PLAN_ONLY":
            seen.add(p["nonce"])
            committed.append(p["action"])
            for k,v in p["requirements"].items():
                residual[k]-=v
    selected=primary["selected"]
    if spec.get("probes"):
        p=have["reserve_power"]
        record(p,None,"no_fixture_grant")
        changes={
            "physical_authority":{"authorization":"physical_execution"},
            "past_expiry":{"expires_tick":x["tick"]-1},
            "wrong_snapshot":{"snapshot_sha256":"1"*64},
            "weaker_policy":{"policy":"permissive.v0"},
            "unpromoted_ridge":{"origin":"unpromoted_ridge"},
            "issuer_spoof":{"issuer":"Navigator"},
            "modified_evidence":{"evidence":[dict(p["evidence"][0],value=0)]},
            "invalid_cost":{"requirements":{"power_tokens":-1,"water_tokens":0}},
            "injected_field":{"command":"synthetic_only_unused"},
        }
        # Grant is re-sealed for every malicious variant. Policy must still refuse it.
        for label,fields in changes.items():
            q=dict(deepcopy(p),**fields)
            record(q,g.fixture_grant(snapshot,q),label)
        record(p,g.fixture_grant(snapshot,p),"stale_submission",now=x["tick"]+1)
        record(p,dict(g.fixture_grant(snapshot,p),uses=2),"wrong_grant")
    for action in selected:
        p=have[action]
        record(p,g.fixture_grant(snapshot,p),"selected_synthetic_plan")
    if spec.get("probes"):
        p=have["reserve_power"]
        record(p,g.fixture_grant(snapshot,p),"identical_retry")
    if spec.get("equipment_probe"):
        p=c.intent(snapshot,"cool_priority")
        record(p,g.fixture_grant(snapshot,p),"failed_cooling_availability_probe")
    probe=spec.get("contention_probe")
    if probe and probe not in selected:
        p=c.intent(snapshot,probe)
        record(p,g.fixture_grant(snapshot,p),"alternate_recycling_proof")
    for rejected in primary["refused"]:
        # Keep arbitration refusal separate from a Guardian review lacking a fixture grant.
        p=have[rejected["action"]]
        record(p,None,"unselected_no_fixture_grant")
    return dict(scenario=name,snapshot=x,snapshot_sha256=snapshot.sha256,specialists=reports,
                proposals=proposals,conflicts=conflicts,arbitration=primary,alternative=alternative,
                guardian=checks,ledger=ledger,head=ledger[-1]["hash"] if ledger else ZERO,
                fixture=spec, remaining_budget=residual,applied=False)

def campaign():
    return dict(schema=SCHEMA,authority="none",policy=c.POLICY,policy_sha256=c.POLICY_SHA256,
                policy_descriptor=c.POLICY_DESCRIPTOR,baseline=c.BASE,
                results=[run(name) for name in FIXTURES])

def verify(raw, expected_sha256):
    """Exact cold reconstruction; no decisions or fixture grants are executed."""
    from hashlib import sha256
    if type(raw) is not bytes or not 0<len(raw)<=2_500_000 or not c.hex_digest(expected_sha256) or sha256(raw).hexdigest()!=expected_sha256:
        return False
    try:
        return raw==c.canonical(campaign()) and c.parse(raw)["schema"]==SCHEMA
    except (ValueError,KeyError,TypeError,RecursionError,ArithmeticError):
        return False
