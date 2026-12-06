"""Canonical immutable snapshots and a versioned local intent ABI."""
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import json
import re

SNAPSHOT = "orion.council.snapshot.v1"
INTENT = "orion.council.intent.v1"
POLICY = "orion.first-council.policy.v1"
DOMAIN = "synthetic_first_garden"
BASE = "983d799b1b197550b6837ead777ceaefd975537b"
WEIGHTS = "c95f848df911a917f1443d1c7e6c65d511af80c008a8696656191b1f7bfb8ee7"
SPECIALISTS = ("Navigator","LifeSupport","Ecologist","Engineer","Energy","Medic",
               "Quartermaster","Guardian","Scientist")
OBS = ("habitat_o2_kpa","habitat_co2_kpa","habitat_temperature_k","service_temperature_k",
       "temperature_excursion_k","atmospheric_imbalance","last_unmet_metabolism")
INV = ("food_mol","water_mol","battery_kwh")
ECO = ("standing_mol","edible_mol","nutrient_n_mol","nutrient_p_mol")
EQUIP = ("lamp","water_loop","chemical_loop","cooling")
RESOURCES = ("power_tokens","water_tokens")
MAX_TICK = 8856

def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(",",":"), ensure_ascii=True,
                       allow_nan=False)+"\n").encode("ascii")

def digest(v):
    return sha256(canonical(v)).hexdigest()

def pairs(items):
    out = {}
    for k,v in items:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out

def parse(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= 2_500_000:
        raise ValueError("JSON size limit")
    try:
        return json.loads(raw.decode("ascii"),object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))
    except (ValueError,RecursionError) as e:
        raise ValueError("invalid JSON") from e

def exact(x,keys):
    return type(x) is dict and set(x) == set(keys)

def hex_digest(x):
    return type(x) is str and bool(re.fullmatch("[0-9a-f]{64}",x))

def number(v,low=0,high=1e7):
    return type(v) in (int,float) and low <= v <= high and isfinite(v)

def tick(v):
    return type(v) is int and 0 <= v <= MAX_TICK

def statuses(v,valid):
    return type(v) is list and all(type(i) is str and i in valid for i in v) and v == sorted(set(v))

def path(path_id, x):
    group,key=path_id.split("/",1)
    return x[group][key]

@dataclass(frozen=True, slots=True)
class Snapshot:
    """Only canonical bytes are retained; callers get a defensive copy."""
    raw: bytes

    def __post_init__(self):
        x=parse(self.raw)
        if self.raw != canonical(x):
            raise ValueError("snapshot must be canonical")
        validate_snapshot(x)

    @classmethod
    def from_dict(cls,x):
        return cls(canonical(x))

    @property
    def sha256(self):
        return sha256(self.raw).hexdigest()

    def record(self):
        return parse(self.raw)

def validate_snapshot(x):
    if not exact(x,("schema","domain","mission","tick","mode","observations","inventories","ecosystem",
                    "equipment","forecasts","missing","contradictions","constraints","provenance")):
        raise ValueError("snapshot shape")
    if (x["schema"] != SNAPSHOT or x["domain"] != DOMAIN or not tick(x["tick"]) or
        type(x["mission"]) is not str or not re.fullmatch(r"[a-z0-9_]{1,48}",x["mission"]) or
        x["mode"] not in ("stored","bioregenerative","hybrid")):
        raise ValueError("snapshot identity")
    paths=set()
    for k,fields in (("observations",OBS),("inventories",INV),("ecosystem",ECO),("equipment",EQUIP)):
        if not exact(x[k],fields):
            raise ValueError("snapshot fields")
        for field,v in x[k].items():
            if v is None:
                paths.add(f"{k}/{field}")
            elif field in ("atmospheric_imbalance","last_unmet_metabolism") or k == "equipment":
                if type(v) is not bool:
                    raise ValueError("bool sensor value")
            elif not number(v):
                raise ValueError("numeric sensor value")
    obs_paths={f"{k}/{f}" for k in ("observations","inventories","ecosystem","equipment") for f in x[k]}
    obs_paths.add("forecasts/competing")
    if x["missing"] != sorted(paths) or not statuses(x["contradictions"],obs_paths):
        raise ValueError("telemetry quality declaration")
    if any(path(i,x) is None for i in x["contradictions"]):
        raise ValueError("contradictory field must have a claimed reading")
    c=x["constraints"]
    if (not exact(c,("policy","policy_sha256","human_hold","application","resource_units","reviewers_available")) or c["policy"] != POLICY or
        c["application"] != "none" or c["resource_units"] != "synthetic_planning_tokens" or
        c["policy_sha256"] != POLICY_SHA256 or not statuses(c["reviewers_available"],SPECIALISTS) or
        type(c["human_hold"]) is not bool):
        raise ValueError("unsupported policy or execution scope")
    p=x["provenance"]
    if (not exact(p,("reference_revision","plant_sha256","fixture_sha256","source")) or
        p["reference_revision"] != BASE or p["source"] != "garden_replay_plus_declared_fixture" or
        not all(hex_digest(p[k]) for k in ("plant_sha256","fixture_sha256"))):
        raise ValueError("invalid provenance")
    f=x["forecasts"]
    if not exact(f,("garden","ridge","competing")) or f["ridge"] != {"disposition":"NOT_PROMOTED","weights_sha256":WEIGHTS}:
        raise ValueError("forecast status differs from frozen baseline")
    g=f["garden"]
    if (not exact(g,("method","horizon_h","biomass_growth_mol_interval","uncertainty")) or
        g["method"] != "deterministic_first_garden" or type(g["horizon_h"]) is not int or g["horizon_h"] != 1 or
        g["uncertainty"] != "illustrative_unobserved_faults_not_covered" or
        type(g["biomass_growth_mol_interval"]) is not list or len(g["biomass_growth_mol_interval"]) != 2 or
        not all(number(a,0,16) for a in g["biomass_growth_mol_interval"]) or
        sorted(g["biomass_growth_mol_interval"]) != g["biomass_growth_mol_interval"]):
        raise ValueError("unsupported forecast")
    alternatives=f["competing"]
    if (type(alternatives) is not list or len(alternatives) not in (0,2) or any(
            type(pair) is not list or len(pair)!=2 or not all(number(a,0,16) for a in pair)
            or sorted(pair)!=pair for pair in alternatives)):
        raise ValueError("malformed competing forecast witness")
    disjoint=bool(alternatives and (alternatives[0][1]<alternatives[1][0] or alternatives[1][1]<alternatives[0][0]))
    if disjoint != ("forecasts/competing" in x["contradictions"]):
        raise ValueError("inconsistent competing forecast declaration")

@dataclass(frozen=True, slots=True)
class Option:
    issuer: str
    rank: int
    power: int
    water: int
    evidence: tuple
    equipment: str | None
    predicted: str
    conflicts: tuple

OPTIONS = {
 "stabilize_air": Option("LifeSupport",90,3,2,("observations/atmospheric_imbalance","observations/habitat_o2_kpa",
                       "inventories/water_mol","equipment/chemical_loop"),"chemical_loop",
                       "protects atmospheric margin; competes for potable water",("sustain_crops","recycle_water")),
 "recycle_water": Option("LifeSupport",76,2,2,("inventories/water_mol","equipment/water_loop"),"water_loop",
                        "prioritizes simulated water processing; competing requests may be deferred",("stabilize_air",)),
 "sustain_crops": Option("Ecologist",32,3,2,("ecosystem/standing_mol","ecosystem/nutrient_n_mol","ecosystem/nutrient_p_mol",
                       "inventories/food_mol","equipment/lamp"),"lamp",
                       "preserves synthetic crop opportunity; draws light and water allocation",("stabilize_air","reserve_power","cool_priority")),
 "defer_equipment": Option("Engineer",62,0,0,("equipment/cooling","equipment/lamp"),None,
                           "marks failed equipment unavailable for planning",()),
 "reserve_power": Option("Energy",88,0,0,("inventories/battery_kwh",),None,
                         "preserves electrical planning margin; defers optional lighting",("sustain_crops",)),
 "cool_priority": Option("Energy",87,3,0,("observations/temperature_excursion_k","equipment/cooling"),"cooling",
                         "prioritizes cooling capacity; defers optional lighting",("sustain_crops",)),
 "preserve_food": Option("Quartermaster",55,1,1,("inventories/food_mol","observations/last_unmet_metabolism"),None,
                          "reserves planning capacity to account for edible inventory; does not change rations",("stabilize_air",)),
}
CONFLICT_PAIRS = {frozenset((k,j)) for k,v in OPTIONS.items() for j in v.conflicts}

RULE_LIMITS = dict(water_low_mol=2400, crop_battery_min_kwh=20, crop_excursion_max_k=8,
                   crop_standing_min_mol=18, crop_n_min_mol=.035, crop_p_min_mol=.008,
                   power_low_kwh=25, cooling_excursion_min_k=6, food_low_mol=192,
                   power_capacity=8, water_capacity=6, power_divisor=5, water_divisor=400)
POLICY_DESCRIPTOR = {
    "id": POLICY, "quorum": 5, "required_reviewers": ["Guardian","LifeSupport"],
    "scope": "plan_only_no_effect", "grant_uses":1,"grant_validity":"exact_tick",
    "invalid_telemetry": "refuse", "unpromoted_models": "refuse",
    "resource_units": "synthetic_planning_tokens", "rule_limits": RULE_LIMITS,
    "options": {k:{"issuer":v.issuer,"priority":v.rank,"power":v.power,"water":v.water,
                   "conflicts":list(v.conflicts),"evidence":list(v.evidence),"equipment":v.equipment}
                for k,v in OPTIONS.items()}
}
POLICY_SHA256=digest(POLICY_DESCRIPTOR)

def in_conflict(a,b):
    return frozenset((a,b)) in CONFLICT_PAIRS

def budget(s):
    p,w=s["inventories"]["battery_kwh"],s["inventories"]["water_mol"]
    # Dimensionless fixture tokens, not operating thresholds or control setpoints.
    return dict(power_tokens=min(RULE_LIMITS["power_capacity"],int(p//RULE_LIMITS["power_divisor"])) if p is not None else 0,
                water_tokens=min(RULE_LIMITS["water_capacity"],int(w//RULE_LIMITS["water_divisor"])) if w is not None else 0)

def intent(snapshot,action):
    x=snapshot.record()
    spec=OPTIONS[action]
    ev=[dict(path=k,value=path(k,x),sha256=digest({"path":k,"value":path(k,x)})) for k in spec.evidence]
    fidelity="bounded" if not any(k in x["missing"] or k in x["contradictions"] for k in spec.evidence) else "insufficient"
    return dict(schema=INTENT, issuer=spec.issuer, action=action, mission=x["mission"],
                snapshot_sha256=snapshot.sha256, tick=x["tick"], expires_tick=x["tick"],
                nonce=digest([x["mission"],x["tick"],spec.issuer,action,snapshot.sha256]),
                evidence=ev, evidence_grade=fidelity,
                origin="deterministic_rules", authorization="simulation_plan_only",
                policy=POLICY, policy_sha256=POLICY_SHA256, predicted=dict(consequence=spec.predicted, horizon_h=1),
                uncertainty="qualitative_unvalidated_counterfactual",
                requirements=dict(power_tokens=spec.power,water_tokens=spec.water),
                conflicts=sorted(j for j in OPTIONS if in_conflict(action,j)))
