"""Version-bound simulated intent interface; no actuators, real identity or isolation."""
from dataclasses import dataclass, asdict
from itertools import product
from .model import State, Action, Fault, O2, CO2, H2O, BOUNDS, initial, step, finite_nonnegative
from orion.mission import digest

@dataclass(frozen=True)
class Intent:
    issuer: str
    tick: int
    snapshot: str
    action: Action

@dataclass(frozen=True)
class Admission:
    allowed: bool
    reason: str

def snapshot(s): return digest(asdict(s))

def admit(s, intent, hold=False):
    if hold: return Admission(False,"manual_hold")
    if not isinstance(intent,Intent) or intent.issuer!="breath-executive":
        return Admission(False,"issuer")
    if type(intent.tick) is not int or intent.tick!=s.tick: return Admission(False,"stale_tick")
    if intent.snapshot!=snapshot(s): return Admission(False,"snapshot_mismatch")
    if not isinstance(intent.action,Action): return Admission(False,"action_type")
    for k,b in BOUNDS.items():
        v=getattr(intent.action,k)
        if not finite_nonnegative(v) or v>b: return Admission(False,"bound:"+k)
    return Admission(True,"simulation_only")

REFERENCE=initial()

def indicators(s):
    """Ratios and arbitrary experimental targets, NOT crew safety limits."""
    return {z.name:{
        "pressure_kpa":z.pressure_kpa,"o2_kpa":z.partial_kpa(O2),"co2_kpa":z.partial_kpa(CO2),
        "temperature_k":z.temperature_k,"pressure_ratio":z.pressure_kpa/r.pressure_kpa,
        "o2_ratio":z.partial_kpa(O2)/r.partial_kpa(O2),
        "temperature_delta_k":z.temperature_k-r.temperature_k,
    } for z,r in zip(s.zones,REFERENCE.zones,strict=True)}

def uncertainty(s):
    """Illustrative bounded reading intervals; not calibrated sensor confidence."""
    result={}
    for name,z in indicators(s).items():
        result[name]={k:[max(0,v-delta),v+delta] for k,v,delta in (
            ("pressure_kpa",z["pressure_kpa"],.01*z["pressure_kpa"]),
            ("o2_kpa",z["o2_kpa"],.02*z["o2_kpa"]),
            ("co2_kpa",z["co2_kpa"],.05+.02*z["co2_kpa"]),
            ("temperature_k",z["temperature_k"],.5))}
    return result

def violations(s,flows):
    flags=[]
    for name,z in indicators(s).items():
        if not .85<=z["pressure_ratio"]<=1.15: flags.append(name+":pressure")
        if not .8<=z["o2_ratio"]<=1.2: flags.append(name+":oxygen")
        if z["co2_kpa"]>1.5: flags.append(name+":co2")
        if abs(z["temperature_delta_k"])>8: flags.append(name+":temperature")
    if s.battery_kwh<5: flags.append("power_reserve")
    if s.potable[H2O]<1000: flags.append("water_reserve")
    if flows["base_load_unmet_kwh"]>1e-9: flags.append("unmet_base_load")
    if s.unmet_respiration_mol>1e-9: flags.append("cumulative_unmet_respiration")
    if s.unmet_water_mol>1e-9: flags.append("cumulative_unmet_water")
    return flags

def fallback():
    return Action(.5,50,90,20,80,6000)

def plan(s):
    """Three-step worst-case search over fixed controls. Full synthetic state is observed."""
    options=(Action(m,70,e,22.5,100,c) for m,e,c in product((.5,.75),(70,100,130),(4000,8000)))
    scenarios=(Fault(),Fault(mixing=.7,scrubber=.65),Fault(solar=.65,cooling=.8))
    def cost(a):
        scores=[]
        for f in scenarios:
            view=s
            hazard=utility=0.0
            for _ in range(3):
                result=step(view,a,f)
                view=result.state
                hazard+=len(violations(view,result.flows))
                for z in indicators(view).values():
                    utility+=10*abs(z["o2_ratio"]-1)+5*z["co2_kpa"]+abs(z["temperature_delta_k"])
                    utility+=10*abs(z["pressure_ratio"]-1)
                utility+=max(0,40-view.battery_kwh)*.5
            utility+=.05*(view.consumed_kwh-s.consumed_kwh)+.001*(s.potable[H2O]-view.potable[H2O])
            scores.append((hazard,utility))
        return max(scores)
    return min(options,key=cost)
