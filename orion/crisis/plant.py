"""Preserved Garden/Breath primitives composed with synthetic degraded channels."""
from dataclasses import asdict, fields, replace
from math import isfinite

from orion.breath import control as bc,model as b
from orion.garden import ecologist as ge,model as g
from orion.council.contracts import digest

MODE="hybrid"
ZERO="0"*64

def transfer_out(s,i,amount):
    return replace(s,potable=b.change(s.potable,i,-amount),reject=b.change(s.reject,i,amount))

def advance(world,active,*,legacy_fallback=False,shadow_reserve=False):
    """No new external or physical controls. Only compiled research fixtures."""
    s,eco=world.breath,world.garden
    if "quarantine" in active:
        # Abstract rejected water inventory. No chemistry, organism, or decontamination model.
        s=transfer_out(s,b.H2O,min(s.potable[b.H2O],120.0))
    if "battery_loss" in active:
        lost=min(s.battery_kwh,8.0)
        s=replace(s,battery_kwh=s.battery_kwh-lost,consumed_kwh=s.consumed_kwh+lost)
    staged=g.World(s,eco)
    f=g.Fault(crop=.16 if "crop_loss" in active else 0,
              nutrient_lock=1 if "nutrient_lock" in active else 0,
              microbe_target=2.4 if "decomposer" in active else 1,
              circulation=.55 if "pump_cascade" in active else 1,
              light=.50 if "lamp_cascade" in active else 1)
    proposal,_=ge.propose(staged,MODE)
    if shadow_reserve:
        # Hypothetical decoded reserve-power research branch; never apply a Council packet.
        proposal=replace(proposal,action=replace(proposal.action,lamp=0.0))
    admitted,reason=ge.admit(staged,MODE,proposal,hold=legacy_fallback)
    crop=proposal.action if admitted else g.Action()
    s,eco,biological=g.biology(s,eco,crop,f)
    release=min(eco.emergency,max(0,min(g.FOOD_DEMAND,s.zones[0].gas[b.O2]/6)-s.food[b.GLUCOSE]))
    eco=replace(eco,emergency=eco.emergency-release)
    s=replace(s,food=b.change(s.food,b.GLUCOSE,release))
    v=s.zones[1]
    mech=(bc.fallback() if legacy_fallback else
          b.Action(.75,min(75,max(0,v.gas[b.CO2]-12)),min(130,max(0,96+.16*(3000-v.gas[b.O2]))),
                   20,118,min(10000,max(0,6000+700*(v.temperature_k-295)))))
    distribution=.55 if "distribution" in active else 1.0
    result=b.step(s,mech,b.Fault(mixing=distribution,scrubber=distribution,
             electrolyzer=0 if "oxygen_generation" in active else distribution,
             recovery=(.12 if "recovery_derate" in active else .55 if "pump_cascade" in active else 1)*distribution,
             solar=.08 if "solar_loss" in active else 1,
             cooling=0 if "cooling_loss" in active else .50 if "cooling_cascade" in active else 1,
             leak_fraction=.012 if "leak" in active else 0))
    q=result.flows
    eco=replace(eco,organic_delta=eco.organic_delta-q["respiration_glucose_mol"],
          water_delta=eco.water_delta+6*q["respiration_glucose_mol"]-q["electrolysis_water_mol"]+2*q["sabatier_co2_mol"])
    for k,v in asdict(eco).items():
        if type(v) not in (int,float) or not isfinite(v) or (k not in ("organic_delta","water_delta") and v<0):
            raise ArithmeticError("invalid Garden inventory")
    return g.World(result.state,eco),dict(q,**biological,garden_reason=reason)

def load_world(raw):
    """Decode validated physical checkpoint; do not interpret proposal or permission data."""
    if type(raw) is not dict or set(raw)!={"breath","garden"}:
        raise ValueError("incompatible world checkpoint")
    s=dict(raw["breath"])
    if set(s)!={f.name for f in fields(b.State)}:
        raise ValueError("incompatible Breath state")
    s["zones"]=tuple(b.Zone(**dict(z,gas=tuple(z["gas"]))) for z in s["zones"])
    for key in ("potable","wastewater","reject","food","captured","hydrogen","methane","external"):
        s[key]=tuple(s[key])
    breath=b.State(**s)
    breath.validate()
    eco=g.Garden(**raw["garden"])
    if set(raw["garden"])!={f.name for f in fields(g.Garden)} or any(
       type(v) not in (float,int) or not isfinite(v) or (k not in ("organic_delta","water_delta") and v<0)
       for k,v in asdict(eco).items()):
        raise ValueError("incompatible Garden state")
    return g.World(breath,eco)

def cascade(world,direct):
    s=world.breath
    # Dependency activations, not competing fault injections. Rule inputs are ground truth.
    if s.battery_kwh<12 or "distribution" in direct:
        return frozenset(("pump_cascade","lamp_cascade","cooling_cascade"))
    return frozenset()

def history_step(previous,t,world,direct,dependencies,fallback):
    return digest(dict(previous=previous,tick=t,world=asdict(world),faults=sorted(direct),
                       cascades=sorted(dependencies),legacy_fallback=fallback))
