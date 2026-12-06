"""Deterministic campaign, version-bound rows and complete reference replay."""
from dataclasses import asdict
from math import fsum
from orion.breath import control as bc, model as b
from orion.mission import digest
from . import model as m
from .ecologist import admit, propose

SCHEMA = "orion.first-garden.v1"
HORIZONS = (72,369,720,2160,8856)
SCENARIOS = (
    "nominal","crop_failure","lighting_failure","nutrient_depletion",
    "circulation_failure","microbial_imbalance","excess_respiration",
    "photo_degradation","contamination","sensor_drift","power_shortage","combined","manual_hold",
)
FAULTS = {
    "crop_failure": m.Fault(crop=.35),
    "lighting_failure": m.Fault(light=0),
    "nutrient_depletion": m.Fault(nutrient_lock=1),
    "circulation_failure": m.Fault(circulation=0),
    "microbial_imbalance": m.Fault(microbe_target=.05),
    "excess_respiration": m.Fault(respiration=5,microbe_target=2),
    "photo_degradation": m.Fault(photo=.25),
    "contamination": m.Fault(contamination=.75),
    "sensor_drift": m.Fault(co2_bias_mol=28),
    "power_shortage": m.Fault(solar=.25),
    "combined": m.Fault(crop=.12,light=.4,circulation=.5,solar=.25,cooling=.35,respiration=2),
    "manual_hold": m.Fault(hold=True),
}

def fault_at(scenario,tick):
    if scenario not in SCENARIOS: raise ValueError("unknown scenario")
    return FAULTS.get(scenario,m.Fault()) if 20 <= tick < 44 else m.Fault()

def indicate(w):
    s,g=w.breath,w.garden
    h,v=s.zones
    return dict(edible_mol=g.edible,standing_mol=g.standing,detritus_mol=g.detritus,seeds_mol=g.seeds,
           emergency_food_mol=g.emergency, nutrient_n_mol=g.mineral_n,nutrient_p_mol=g.mineral_p,
           root_water_mol=g.root_water,water_mol=s.potable[b.H2O],food_mol=s.food[b.GLUCOSE],
           battery_kwh=s.battery_kwh, habitat_o2_kpa=h.partial_kpa(b.O2),habitat_co2_kpa=h.partial_kpa(b.CO2),
           habitat_pressure_kpa=h.pressure_kpa,habitat_temperature_k=h.temperature_k,
           service_o2_kpa=v.partial_kpa(b.O2),service_co2_kpa=v.partial_kpa(b.CO2))

def run(mode="hybrid", scenario="nominal", hours=72):
    if mode not in m.MODES or scenario not in SCENARIOS or type(hours) is not int or not 1<=hours<=8856:
        raise ValueError("invalid experiment")
    w=m.initial()
    initial_digest=digest(asdict(w))
    origin=m.balances(w)
    previous="0"*64
    rows=[]
    for tick in range(hours):
        f=fault_at(scenario,tick)
        intent,forecast=propose(w,mode,f.co2_bias_mol)
        forecast["synthetic_sensor_error_mol"] = (forecast["observed_service_co2_mol"]
                                                 - w.breath.zones[1].gas[b.CO2])
        allowed,reason=admit(w,mode,intent,hold=f.hold)
        action=intent.action if allowed else m.Action()
        w,flows=m.advance(w,mode,action,f)
        values=indicate(w)
        violations=bc.violations(w.breath,flows)
        if flows["respiration_glucose_mol"] < m.FOOD_DEMAND-1e-9: violations += ["hourly_unmet_respiration"]
        if flows["drinking_water_mol"] < 60-1e-9: violations += ["hourly_unmet_water"]
        if mode!="stored" and w.garden.standing < 18: violations += ["crop_inventory_low"]
        if mode!="stored" and (w.garden.mineral_n < m.N_RATE or w.garden.mineral_p < m.P_RATE):
            violations += ["available_nutrients_low"]
        row=dict(mode=mode,scenario=scenario,tick=tick,previous=previous,intent=asdict(intent),
                 admitted=allowed,reason=reason,effective_action=asdict(action),forecast=forecast,
                 fault=asdict(f),indicators=values,flows=flows,violations=violations,
                 state_digest=digest(asdict(w)),residuals={k:v-origin[k] for k,v in m.balances(w).items()})
        previous=digest(row)
        rows.append(dict(row,hash=previous))
    def total(key): return fsum(r["flows"][key] for r in rows)
    def first(flag): return next((r["tick"] for r in rows if flag in r["violations"]),None)
    def span(key): return [min(r["indicators"][key] for r in rows),max(r["indicators"][key] for r in rows)]
    growth=total("growth_mol")
    recovery_end = next((r["tick"] for r in rows[44:] if r["flows"]["growth_mol"] >= 1.0),None)
    garden_energy=total("garden_kwh")
    return dict(schema=SCHEMA,mode=mode,scenario=scenario,hours=hours,initial_digest=initial_digest,
                head=previous,rows=rows,summary=dict(
                    breach_ticks=sum(bool(r["violations"]) for r in rows),
                    first_breach_tick=next((r["tick"] for r in rows if r["violations"]),None),
                    first_unmet_respiration_tick=first("hourly_unmet_respiration"),
                    cumulative_unmet_respiration_mol=w.breath.unmet_respiration_mol,
                    cumulative_unmet_water_mol=w.breath.unmet_water_mol,
                    growth_mol=growth, harvested_mol=total("harvest_mol"),
                    edible_harvest_to_growth_ratio=total("harvest_mol")/growth if growth else None,
                    garden_kwh=garden_energy, growth_mol_per_lamp_kwh=growth/garden_energy if garden_energy else None,
                    total_consumed_kwh=w.breath.consumed_kwh,
                    garden_condensate_mol=total("recovered_water_mol"),
                    reserve_released_mol=total("emergency_food_released_mol"),
                    nutrient_recovery_mol=dict(n=total("nutrient_n_recovered_mol"),
                                                        p=total("nutrient_p_recovered_mol")),
                    first_growth_at_least_1_mol_post_fault_tick=recovery_end if scenario!="nominal" and mode!="stored" else None,
                    gate_denied_ticks=sum(not r["admitted"] for r in rows),
                    violation_types=sorted({f for r in rows for f in r["violations"]}),
                    habitat_o2_kpa_range=span("habitat_o2_kpa"),habitat_co2_kpa_range=span("habitat_co2_kpa"),
                    habitat_temperature_k_range=span("habitat_temperature_k"),standing_mol_range=span("standing_mol"),
                    final=indicate(w), max_abs_residuals={k:max(abs(r["residuals"][k]) for r in rows) for k in origin}))

def verify(report):
    try:
        if report["schema"]!=SCHEMA or not isinstance(report["rows"],list) or len(report["rows"])!=report["hours"]:
            return False
        return digest(report)==digest(run(report["mode"],report["scenario"],report["hours"]))
    except (ValueError, TypeError, KeyError, OverflowError, ArithmeticError):
        return False

def campaign(full=False):
    jobs=[(mode,"nominal",hrs) for mode in m.MODES for hrs in (HORIZONS if full else HORIZONS[:1])]
    jobs.extend((mode,scenario,72) for mode in (("bioregenerative","hybrid") if full else ("hybrid",))
                for scenario in SCENARIOS[1:])
    results=[]
    for mode,scenario,hours in jobs:
        r=run(mode,scenario,hours)
        results.append({k:v for k,v in r.items() if k!="rows"})
    return dict(schema="orion.first-garden-campaign.v1",results=results)
