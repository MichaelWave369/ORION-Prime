"""Frozen Phase 10 hypothetical metrology campaign."""
from dataclasses import dataclass

BASE = "c31f92701854fc497b2d87d6e87230548df4226c"
PARENT_MANIFEST = "9b3350f455f6d0ce3e937424f845214ae91bc3884d8536e81b54bb8c4fd91f3c"
SCHEMA = "orion.first-discriminating-observation.campaign.v1"
HOURS = (72,369,720)
METHODS = ("A","B","C","D","E")
RECOVERY_GATE = dict(premature=0, coverage=.60, p90_h=12, relapse_coverage=.60,
                     false_relapse=0, false_independence=0, effects=0)
METROLOGY_GATE = dict(paired_accuracy=.70, incorrect_confident=0, resolution_rate=.60)
BUDGET = dict(window_h=12, credits_per_family=14, max_reference_age_h=0, max_reads_per_family_tick=2)
CLAIM_WINDOW = 6
QUIET_THRESHOLD = .34
FAULT_THRESHOLD = .60
CRITERIA = {
    "matching":"Frozen First Recovery scorer: same-family nonoverlapping true ready windows and relapse spans; P90 on matches only; repeat assertions counted separately.",
    "comparison":"A frozen First Recovery rule and B frozen First Witness Integrity rule share primary input with C. C uses set-valued primary limits and preserves healthy/hidden-damage ambiguity. D buys a fixed two-reference set and E buys up to two by an a priori catalog; do not attribute D/E gains to algorithm alone.",
    "reference budget":"E gets 14 fictional acquisition credits per family per fixed 12-hour epoch. Source cost and declared latency from model only; fresh finite interval required. Pre-existing streams only, no changes to the plant.",
    "resolution":"A structurally eligible primary claim plus fresh qualified reference upper bound below quiet threshold can support verified research recovery. Two primary negatives across independent channels or a clean reference lower bound above fault threshold can restrict a local hypothesis to hazard; primary-reference disagreements otherwise preserve ambiguity. Evidence loss does not corroborate a physical relapse.",
    "promotion":"Pass every inherited recovery gate and false-independence gate; additionally at least 70% correct paired discrimination and 60% resolution on equivalent reference-eligible inputs, and zero confident incorrect across all paired arms. A refusal-only result cannot pass.",
    "sampling":"Quarter-hour experiment is a distinct physically evolving synthetic stock model with coarse and burst observation arms on the same substeps; no interpolation or claim of native subhour First Recovery dynamics.",
}
CATALOG = {
 "nominal":("control",(),(),()),
 "dev_heat":("development",(("cooling_loss",0,5),("cooling_loss",28,2)),(("lineage_change",6,3),),(("drift",15,4),)),
 "dev_inventory":("development",(("recovery_derate",0,7),("crop_loss",17,6)),(("comms",10,4),),(("delay",13,7),)),
 "dev_guard":("development",(("solar_loss",0,8),("battery_loss",24,5)),(("guardian_loss",15,4),),(("missing",19,3),)),
 "held_boundary":("held_out",(("cooling_loss",0,4),("cooling_loss",32,1),("recovery_derate",34,4)),
     (("lineage_change",5,3),("guardian_loss",15,3)),(("missing",9,4),("provenance",18,4),("shared",40,5))),
 "held_reserves":("held_out",(("battery_loss",0,9),("solar_loss",7,5),("crop_loss",25,6)),
     (("hidden_common",3,10),("comms",19,4)),(("delay",11,5),("drift:reserve_estimate",23,7))),
 "held_leak":("held_out",(("leak",0,10),("oxygen_generation",17,6),("leak",37,1)),
     (("misleading_nominal",4,12),("unknown_topology",24,5)),(("irreducible",5,10),("independent:remote_spatial",32,7))),
 "held_short":("held_out",(("cooling_loss",0,5),("distribution",11,12,1,4),("cooling_loss",30,1)),
     (("drift",7,4),("repeated",30,4)),(("correlated",10,8),("missing:alternate_principle",26,5))),
 "held_concealed":("reference_compromise",(("quarantine",0,6),("recovery_derate",13,10),("crop_loss",21,4)),
     (("hidden_common",4,14),("calibration",18,5)),(("spoof",4,16),("shared",23,5),("irreducible",35,8))),
 "held_spatial":("reference_compromise",(("crop_loss",0,7),("cooling_loss",12,8),("cooling_loss",33,1)),
     (("duplicate",9,5),("misleading_nominal",21,8)),(("correlated",4,10),("drift",20,8),("provenance",32,6))),
}

@dataclass(frozen=True)
class Event:
    name:str
    start:int
    stop:int
    live:int=1
    period:int=1
    def active(self,tick):
        return self.start<=tick<self.stop and (tick-self.start)%self.period<self.live


def schedule(name,hours):
    if name not in CATALOG or type(hours) is not int or hours not in HOURS:
        raise ValueError("unknown scenario or clock")
    group, faults, primary, reference=CATALOG[name]
    i=tuple(CATALOG).index(name)
    starts=(8+i,)+((154+3*i,) if hours>=369 else ())+((521+2*i,) if hours==720 else ())
    def expand(spec):
        return tuple(Event(k,t+o,min(hours+1,t+o+n),*p) for t in starts for k,o,n,*p in spec if t+o<=hours)
    return group,expand(faults),expand(primary),expand(reference)


def jobs():
    return [(n,h) for h in HOURS[:2] for n in CATALOG]+[(n,720) for n in
        ("nominal","held_boundary","held_leak","held_concealed","held_spatial")]
