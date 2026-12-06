"""Deterministic mission runner and evidence replay."""
import hashlib
import json
from dataclasses import asdict, replace
from .model import State, Fault, balances, step
from .autonomy import Auditor, observe, plan, reflex, gate, Intent, council

SCENARIOS = ("nominal","hidden_sink","sensor_drift","sensor_loss","common_bias","brownout","scrubber","crop_failure","compound","executive_loss")

def scenario(name,tick):
    if name not in SCENARIOS: raise ValueError("unknown scenario")
    if tick < 12: return Fault()
    return {
        "nominal":Fault(), "hidden_sink":Fault(oxygen_sink=0.25),
        "sensor_drift":Fault(sensor_bias=2), "sensor_loss":Fault(sensor_bias=2,sensor_missing=True),
        "common_bias":Fault(sensor_common_bias=-2),
        "brownout":Fault(solar_available=0.1), "scrubber":Fault(scrub_available=0.1),
        "crop_failure":Fault(crop_available=0),
        "compound":Fault(oxygen_sink=0.3,solar_available=0.2,scrub_available=0.2,recycle_available=0.1),
        "executive_loss":Fault(executive_down=True),
    }[name]

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def run(hours=72, name="nominal", crew=36):
    if type(hours) is not int or not 1<=hours<=8856: raise ValueError("hours must be 1..8856")
    if type(crew) is not int or not 1<=crew<=100: raise ValueError("crew must be 1..100")
    s=State()
    origin=balances(s,crew)
    channels=("oxygen","co2","water","battery","biomass")
    auditors={k:Auditor() for k in channels}
    rows=[]
    previous="0"*64
    expected=s
    for _ in range(hours):
        fault=scenario(name,s.tick)
        estimate=observe(s,fault)
        measured={k:getattr(s,k) for k in channels}
        measured["oxygen"]=estimate.value
        checks={k:auditors[k].update(getattr(expected,k),measured[k]) for k in channels}
        residuals={k:v[1] for k,v in checks.items()}
        alerts=[f"{k}:{v[0]}" for k,v in checks.items() if v[0]!="nominal"]
        if estimate.status!="nominal": alerts.append(f"sensor:{estimate.status}")
        diagnostic=";".join(alerts) if alerts else "nominal"
        fallback=estimate.value is None or fault.executive_down
        action=reflex(s,estimate) if fallback else plan(s,estimate,crew)
        decision=gate(Intent("executive",s.tick,action),s,estimate)
        if fallback or not decision.allowed:
            action=reflex(s,estimate)
        # Expected next reading uses the observed state, not hidden true oxygen.
        predicted=replace(s,oxygen=estimate.value) if estimate.value is not None else s
        expected=step(predicted,action,Fault(),crew)
        next_state=step(s,action,fault,crew)
        error=max(abs(v-origin[k]) for k,v in balances(next_state,crew).items())
        row={"tick":s.tick,"previous":previous,"state":asdict(next_state),"estimate":asdict(estimate),
             "residuals":residuals,"diagnostic":diagnostic,"action":asdict(action),
             "decision": "fallback" if fallback or not decision.allowed else decision.reason,
             "council":council(s,estimate,diagnostic),"balance_error":error,
             "breach":next_state.oxygen<150 or next_state.co2>10 or next_state.battery<2
             or next_state.unmet_food>0 or next_state.unmet_water>0 or next_state.unmet_oxygen>0}
        previous=digest(row)
        rows.append(dict(row,hash=previous))
        s=next_state
    return {"schema":1,"scenario":name,"hours":hours,"crew":crew,"rows":rows,"head":previous,
            "summary":{"breach_ticks":sum(r["breach"] for r in rows),
                       "first_breach_tick":next((r["tick"] for r in rows if r["breach"]),None),
                       "fallback_ticks":sum(r["decision"]=="fallback" for r in rows),
                       "diagnostic_ticks":sum(r["diagnostic"]!="nominal" for r in rows),
                       "max_balance_error":max(r["balance_error"] for r in rows)}}

def verify(report):
    """Full reconstruction; fails closed on altered rows, summary or metadata."""
    try:
        expected=run(report["hours"],report["scenario"],report["crew"])
        return digest(report)==digest(expected)
    except (ValueError,TypeError,KeyError,OverflowError):
        return False
