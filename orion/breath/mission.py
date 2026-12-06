"""Reproducible First Breath experiments, with evidence separate from First Vessel."""
from dataclasses import asdict
from .model import initial, step, balances, Fault
from .control import Intent, admit, snapshot, fallback, plan, indicators, uncertainty, violations
from orion.mission import digest

SCENARIOS=("nominal","mixing_loss","scrubber_failure","electrolyzer_failure","water_recovery_loss",
           "brownout","cooling_failure","leak","compound","executive_loss")

def fault_at(name,tick):
    if name not in SCENARIOS: raise ValueError("unknown scenario")
    if tick<12: return Fault()
    return {
        "nominal":Fault(),"mixing_loss":Fault(mixing=0),
        "scrubber_failure":Fault(scrubber=0),
        "electrolyzer_failure":Fault(electrolyzer=0),
        "water_recovery_loss":Fault(recovery=0),
        "brownout":Fault(solar=.1),"cooling_failure":Fault(cooling=0),
        "leak":Fault(leak_fraction=.01),
        "compound":Fault(mixing=.2,scrubber=.2,solar=.2,cooling=.2,recovery=.2,leak_fraction=.005),
        "executive_loss":Fault(executive_down=True),
    }[name]

def run(name="nominal",hours=72):
    if name not in SCENARIOS or type(hours) is not int or not 1<=hours<=8760:
        raise ValueError("invalid experiment")
    s=initial()
    start=balances(s)
    previous="0"*64
    rows=[]
    for _ in range(hours):
        f=fault_at(name,s.tick)
        if f.executive_down:
            a=fallback()
            decision="executive_outage_fallback"
        else:
            a=plan(s)
            receipt=admit(s,Intent("breath-executive",s.tick,snapshot(s),a))
            decision=receipt.reason
            if not receipt.allowed: a=fallback()
        expected=step(s,a,Fault())
        result=step(s,a,f)
        # Synthetic analytical redundancy: compare delivered vs nominal expected flows.
        flow_residuals={k:result.flows[k]-expected.flows[k] for k in (
            "scrub_mol","electrolysis_water_mol","sabatier_co2_mol",
            "recovered_water_feed_mol","cooling_kj","base_load_unmet_kwh")}
        flow_residuals["leak_mol"]=sum(result.flows["leaked_mol"])
        flow_residuals["exchange_abs_mol"]=sum(abs(x-y) for x,y in zip(
            result.flows["exchange_mol"],expected.flows["exchange_mol"],strict=True))
        discrepancies=sorted(k for k,v in flow_residuals.items() if abs(v)>1e-6)
        residuals={k:v-start[k] for k,v in balances(result.state).items()}
        row={"tick":s.tick,"previous":previous,"snapshot":snapshot(s),
             "action":asdict(a),"decision":decision,"fault":asdict(f),"flows":result.flows,
             "state":asdict(result.state),"indicators":indicators(result.state),
             "uncertainty":uncertainty(result.state),"flow_residuals":flow_residuals,
             "discrepancies":discrepancies,"violations":violations(result.state,result.flows),"residuals":residuals}
        previous=digest(row)
        rows.append(dict(row,hash=previous))
        s=result.state
    return {"schema":"orion.first-breath.v1","scenario":name,"hours":hours,"rows":rows,"head":previous,
            "summary":{"breach_ticks":sum(bool(r["violations"]) for r in rows),
                       "first_breach_tick":next((r["tick"] for r in rows if r["violations"]),None),
                       "fallback_ticks":sum(r["decision"]=="executive_outage_fallback" for r in rows),
                       "discrepancy_ticks":sum(bool(r["discrepancies"]) for r in rows),
                       "violation_types":sorted({flag for r in rows for flag in r["violations"]}),
                       "max_abs_residuals":{k:max(abs(r["residuals"][k]) for r in rows) for k in start}}}

def verify(report):
    try:
        return digest(report)==digest(run(report["scenario"],report["hours"]))
    except (ValueError,KeyError,TypeError,OverflowError): return False
