"""Read-only specialist advice, sensor reconciliation, bounded simulated command admission."""
from dataclasses import dataclass, replace
from itertools import product
from math import isfinite
from statistics import median
from .model import Action, Fault, State, step

@dataclass(frozen=True)
class Sample:
    channel: str
    tick: int
    value: float

@dataclass(frozen=True)
class Estimate:
    value: float | None
    status: str

def fuse(samples, tick, tolerance=0.3):
    valid = [s for s in samples if s.tick == tick and isfinite(s.value) and s.value >= 0]
    if len({s.channel for s in valid}) != len(valid):
        return Estimate(None, "duplicate_channel")
    if len(valid) < 2:
        return Estimate(None, "no_quorum")
    center = median([s.value for s in valid])
    agreed = [s.value for s in valid if abs(s.value-center) <= tolerance]
    if len(agreed) < 2 or max(agreed)-min(agreed) > tolerance:
        return Estimate(None, "disagreement")
    return Estimate(median(agreed), "degraded" if len(agreed)<3 else "nominal")

def observe(s, f):
    bias = f.sensor_common_bias
    values = [Sample("a",s.tick,s.oxygen+bias),Sample("b",s.tick,s.oxygen+bias+f.sensor_bias)]
    if not f.sensor_missing:
        values.append(Sample("c",s.tick,s.oxygen+bias))
    return fuse(values,s.tick)

@dataclass
class Auditor:
    cumulative: float = 0.0
    def update(self, expected, measured):
        if measured is None or not isfinite(measured):
            return "unknown", None
        residual = measured-expected
        self.cumulative = max(-100.0,min(100.0,self.cumulative+residual))
        return ("unexplained_flow" if abs(residual)>0.3 or abs(self.cumulative)>1.0 else "nominal", residual)

@dataclass(frozen=True)
class Intent:
    issuer: str
    tick: int
    action: Action

@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str

def gate(intent, s, estimate, manual_hold=False):
    """An in-process simulation gate, not a hardware safety boundary."""
    if manual_hold: return Decision(False,"manual_hold")
    if intent.issuer != "executive": return Decision(False,"unauthorized_issuer")
    if intent.tick != s.tick: return Decision(False,"stale_intent")
    if estimate.value is None or not isfinite(estimate.value): return Decision(False,"untrusted_telemetry")
    a = intent.action
    if any(not isfinite(v) or not 0 <= v <= m for v,m in zip(
        (a.oxygen,a.scrub,a.recycle,a.grow),(2,3,8,1))):
        return Decision(False,"outside_simulation_envelope")
    return Decision(True,"simulation_only")

def reflex(s, estimate):
    # Only toy plant baseline; no safe real-world setpoints or guarantee.
    if estimate.value is None:
        return Action(1.3,1.7,5,0)
    return Action(2 if estimate.value < 175 else 1.3, 3 if s.co2 > 6 else 1.7,5,0)

def plan(s, estimate, crew):
    """Deterministic finite-action, worst-case lookahead (not trained ML)."""
    if estimate.value is None: return reflex(s,estimate)
    view = replace(s,oxygen=estimate.value)
    candidates = [Action(o,c,w,g) for o,c,w,g in product((1.3,2.0),(1.7,3.0),(3,5),(0,0.5))]
    cases = (Fault(),Fault(solar_available=0.5),Fault(oxygen_sink=0.15,scrub_available=0.7))
    def score(a):
        scores=[]
        for fault in cases:
            predicted=view
            total=0
            for _ in range(4):
                predicted=step(predicted,a,fault,crew)
                total += max(0,175-predicted.oxygen)*10+max(0,predicted.co2-6)*12
                total += max(0,35-predicted.battery)*2+max(0,500-predicted.water)
            scores.append(total+0.2*(view.oxygen_reserve-predicted.oxygen_reserve)
                          +0.08*(predicted.used_energy-view.used_energy)
                          -0.6*(predicted.biomass+predicted.food-view.biomass-view.food))
        return max(scores)
    return min(candidates,key=score)

def council(s, estimate, diagnostic):
    """Nine typed, deterministic advisory reports. Unmodeled domains abstain."""
    return {
        "Navigator": {"status":"unmodeled","advice":"no trajectory or propulsion authority"},
        "LifeSupport": {"status":estimate.status,"oxygen_kg":estimate.value,"co2_kg":s.co2},
        "Ecologist": {"status":"toy_model","biomass_kg":s.biomass},
        "Engineer": {"status":"diagnostic","advice":diagnostic},
        "Energy": {"status":"toy_model","battery_kwh":s.battery},
        "Medic": {"status":"unmodeled","advice":"no clinical inference"},
        "Quartermaster": {"status":"inventory","food_kg":s.food,"water_kg":s.water,"oxygen_reserve_kg":s.oxygen_reserve},
        "Guardian": {"status":diagnostic,"advice":"simulation-only gate"},
        "Scientist": {"status":"research","advice":"record residuals; do not infer physical cause"},
    }
