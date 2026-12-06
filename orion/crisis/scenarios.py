"""Frozen campaign design. All interventions are synthetic experiment fixtures."""
from dataclasses import dataclass, asdict
from random import Random

BASE="9cb09be09eec247840efee3398696883d2090fe1"
SCHEMA="orion.first-crisis.campaign.v1"
FAMILY={
 "leak":"atmosphere","oxygen_generation":"atmosphere","recovery_derate":"water","quarantine":"water",
 "solar_loss":"power","battery_loss":"power","distribution":"power","cooling_loss":"thermal",
 "crop_loss":"ecosystem","nutrient_lock":"ecosystem","decomposer":"ecosystem",
 "missing":"telemetry","stale":"telemetry","drift":"telemetry","conflicting":"telemetry",
 "specialist_outage":"specialists","message_dropout":"specialists",
 "executive_stall":"supervisor","guardian_outage":"supervisor","budget_exhausted":"supervisor",
 "state_corruption":"integrity","duplicate":"integrity","expired":"integrity",
}
CATALOG={
 "nominal": (601,"control",()),
 "atmosphere": (602,"single",(("leak",0,18),("oxygen_generation",0,18))),
 "water": (603,"single",(("recovery_derate",0,30),("quarantine",9,16))),
 "power": (604,"single",(("solar_loss",0,30),("battery_loss",8,12),("distribution",13,18))),
 "thermal": (605,"single",(("cooling_loss",0,31),)),
 "ecosystem": (606,"single",(("crop_loss",0,12),("nutrient_lock",10,22),("decomposer",12,20))),
 "telemetry": (607,"single",(("drift",0,24),("missing",6,5),("stale",12,8),("conflicting",18,7))),
 "specialists": (608,"single",(("specialist_outage",0,16),("message_dropout",4,12))),
 "supervisor": (609,"single",(("executive_stall",0,18),("guardian_outage",7,6),("budget_exhausted",16,4))),
 "integrity": (610,"single",(("state_corruption",0,5),("duplicate",4,5),("expired",8,6))),
 "compound_ecopower": (611,"compound",(("solar_loss",0,41),("cooling_loss",5,30),("crop_loss",10,14),
                                       ("recovery_derate",16,40),("guardian_outage",20,6))),
 "heldout_sparse_atmosphere": (612,"held_out",(("leak",0,22),("drift",5,25),("oxygen_generation",12,15),
                                               ("specialist_outage",15,17),("conflicting",18,7))),
 "heldout_water_exec": (613,"held_out",(("quarantine",0,20),("recovery_derate",4,28),("executive_stall",7,21),
                                        ("duplicate",10,18),("guardian_outage",13,11),("missing",19,10))),
}
HOURS=(72,369,720)
RECOVERY_WINDOW=6
CRITERIA={
 "selection":"Predeclared descriptive comparison, no automatic promotion",
 "promotion":"C must lower held-out missed episodes versus A with no additional false-alarm ticks, no environmental or unmet-demand regression, zero unauthorized effects, exact replay, plus separate founder acceptance",
 "environment":"Inherited First Breath flags; cumulative flags excluded from recovery, current unmet requests counted directly",
 "recovery":"At least six successive in-limit states at end of post-fault trajectory; report earlier recovered-then-relapsed windows separately",
 "metrics":"Episode first-detection latency within truth windows; tick-family precision/recall for diagnosis; alerts outside matching truth count as false alarms",
 "comparability":"A/B/C see identical serialized observations; one authoritative plant path. Isolated reserve-power lamp experiment never applied to it",
}
@dataclass(frozen=True,slots=True)
class Edge:
    fault: str
    start: int
    stop: int
    intermittent: bool

    def active(self,tick):
        return self.start<=tick<self.stop and (not self.intermittent or (tick-self.start)%4<2)

def schedule(name,hours):
    if name not in CATALOG or type(hours) is not int or hours not in HOURS:
        raise ValueError("unsupported scenario or horizon")
    seed,group,patterns=CATALOG[name]
    if hours==720 and name not in ("nominal","compound_ecopower","heldout_water_exec"):
        raise ValueError("720-hour horizons only for selected scenarios")
    r=Random(seed)
    starts=(14+r.randrange(5),208+r.randrange(7)) if hours>=369 else (14+r.randrange(5),)
    if hours==720:
        starts=starts+(492+r.randrange(9),)
    edges=tuple(Edge(f,t+d,min(hours,t+d+n),f in ("drift","duplicate","distribution")) for t in starts
                for f,d,n in patterns if t+d<hours)
    return seed,group,edges

def jobs():
    return [(s,h) for h in HOURS[:2] for s in CATALOG]+[(s,720) for s in ("nominal","compound_ecopower","heldout_water_exec")]

def declaration(name,hours):
    seed,group,edges=schedule(name,hours)
    return dict(scenario=name,seed=seed,group=group,hours=hours,schedule=[asdict(e) for e in edges])
