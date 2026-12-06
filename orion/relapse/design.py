"""Experiment design fixed before held-out execution; only the evaluator imports fixtures."""
from random import Random

BASE="e0815f5689fe4c5f98ac7d6b9b261d0062a95877"
PARENT="a4a672c01b5a981cffaa0f6f0506aba4a816afc22813e276205bdfec210eea1e"
FAMILIES=("atmosphere","power","thermal","water","ecosystem")
CRITICAL=FAMILIES[:-1]
SCHEMA="orion.first-relapse-association.campaign.v1"
TRACE="orion.first-relapse-association.timeline.v1"
CHECKPOINT="orion.first-relapse-association.checkpoint.v1"
CONFIG=dict(recovery=21600,max_quiet_gap=100,recurrence_gap=12,max_age=80,max_wait=18,burst_length=90,burst_period=5,
            base_period=60,rearm=120,epoch=43200,credits=28000,primary=1,reference=4,poll=1,sync=3)
GATES=dict(recovery_pct=60,recovery_p90=43200,recurrence_pct=60,brief_pct=60,detection_p90=600,
           onset_error_p90=300,duration_error_p90=300,shared_pct=90,independent_pct=60,
           unknown_pct=100,paired_accuracy_pct=70,paired_resolution_pct=60,association_pct=80,
           new_precision_pct=80,new_recall_pct=60,max_duration_error_seconds=2,zero_false=True)
CATALOG={
    "nominal":("control",20020,2),"development":("development",13713,8),
    "held_pulses":("held_out",44782,14),"held_overlap":("held_out",83501,14),
    "held_late":("compromise",71083,14),"held_shared":("compromise",54821,14),
    "held_silence":("compromise",46738,14),"restart":("replay",67190,8)}
KEY_FAMILIES=dict(fast_distribution="power",fast_feeder="power",power_bus="power",fast_load="power",
               cooling="thermal",heat_load="thermal",electrolysis="atmosphere",mixing="atmosphere",
               leak="atmosphere",crop_damage="ecosystem",water_recovery="water",
               water_contamination="water")

def schedule(name,hours):
    if type(name) is not str or name not in CATALOG or type(hours) is not int or CATALOG[name][2]!=hours:
        raise ValueError("unsupported fixture")
    group,seed,_=CATALOG[name]
    rng=Random(seed)
    f,t=[],[]
    def put(start,duration,key,value=0):
        f.append((start,start+duration,key,value))
    def mode(start,duration,label):
        t.append((start,start+duration,label))
    if name=="restart":
        put(298,12,"fast_distribution")
        put(507,35,"fast_distribution")
        put(22303,95,"fast_distribution")
        mode(489,89,"delay")
        mode(671,108,"missing")
        mode(876,140,"reorder")
        mode(1210,170,"guardian")
        mode(1540,150,"translation")
        mode(1901,100,"duplicate")
    elif name!="nominal":
        anchor=280+rng.randrange(28)
        put(anchor,160+rng.randrange(50),"fast_distribution")
        recurrence=22100+rng.randrange(150)
        for off,duration,key in ((0,8,"fast_distribution"),(223,1,"fast_distribution"),
                             (480,27,"fast_distribution"),(512,12,"fast_distribution"),
                             (702,109,"fast_feeder"),(750,44,"fast_distribution"),
                             (942,180,"fast_distribution"),(1410,7,"fast_distribution"),
                             (22312,20,"fast_distribution"),(22511,167,"fast_distribution")):
            put(recurrence+off+rng.randrange(20),duration,key)
        if name=="held_overlap":
            put(21000,1600,"cooling")
            put(22303,850,"heat_load",1000)
            put(22400,760,"leak",1000)
            put(22770,4400,"water_contamination",1000)
        if name in ("held_late","held_shared","held_silence"):
            for off,d,k in ((-70,305,"delay"),(281,200,"reorder"),(515,152,"duplicate"),
                            (791,173,"translation"),(1120,320,"reference_conflict")):
                mode(recurrence+off,d,k)
        if name in ("held_shared","held_silence"):
            for off,d,k in ((-450,321,"shared"),(1063,299,"hidden"),(2510,380,"unknown"),
                            (21810,671,"shared")):
                mode(recurrence+off,d,k)
        if name=="held_silence":
            for off,d,k in ((-31,59,"silence"),(353,254,"missing"),(1525,600,"guardian")):
                mode(recurrence+off,d,k)
    return group,tuple(sorted(f)),tuple(sorted(t))

def jobs():
    return [(n,h) for n,(_,_,h) in CATALOG.items() if n!="restart"]
