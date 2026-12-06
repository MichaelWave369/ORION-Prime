"""Apply unchanged A/B/C decision rules to an explicit hourly sensor adapter.

A/B/C do not receive minute truth, a timing reference or event schedule.
The prior simulator and old evidence remain runnable and unchanged.
"""
from orion.council.contracts import digest
from orion.discrimination import adviser, campaign as dc
from orion.recovery import witnesses as sensors
from orion.recovery.verify import Engine as Recover
from orion.witness import campaign as witness, fixtures
from orion.witness.lineage import Engine as Lineage, seal
from .design import FAMILIES


class Hourly:
    def __init__(self):
        reg = witness.registry()
        self.lineage={f:Lineage(reg) for f in FAMILIES}
        self.a,self.bc=Recover(),Recover()
        self.atrack={f:(False,0) for f in FAMILIES}
        self.btrack={f:dc._watch() for f in FAMILIES}
        self.ctrack={f:dict(active=False,unhealthy=0,seen_recovery=False,cycle=False) for f in FAMILIES}

    def measure(self, fixture, minute, sensor_projection, available):
        hour=minute//60
        observations={}
        for f,(signal,symptom) in sensor_projection.items():
            values=dict(equipment=symptom<100, environment=signal<100, reserves=signal<95,
                        damage=symptom<105, dependents=signal<95)
            observations[f]=fixtures.reported(hour,f,sensors.frame_for(hour,f,values,set(),
                                available,None,93 if values["equipment"] else 25),set(),None,seal)
        snap=digest(observations)
        result={m:witness.empty() for m in "ABC"}
        for f in FAMILIES:
            frame=observations[f]
            ident=f"{fixture}:{f}"
            a=self.a.step(hour,ident,f,witness.legacy_frame(frame),snap)
            dc._old_claim(a,f,result["A"])
            self.atrack[f]=dc._a_relapse(self.atrack[f],a,result["A"],f)
            lineage=self.lineage[f].step(hour,frame)
            safe=witness.safe_frame(lineage)
            v=self.bc.step(hour,ident,f,safe,snap)
            b=witness.choose_alert(self.btrack[f],lineage["eligible"],safe,v)
            for m,r in (("B",b),("C",dc._update(self.ctrack[f],
                               lineage["eligible"] and adviser._health(safe),
                               adviser.assess(hour,f,safe,{},"none",0,False),v,"C"))):
                dc._old_claim(r,f,result[m])
                if r["relapse"]:
                    result[m]["relapse"].append(f)
        return result, observations
