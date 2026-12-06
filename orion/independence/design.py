"""Frozen evaluation design. Names and evaluator-only schedules never enter advisers."""
from random import Random

BASE="f994f9238a9dc5108b4f5795cad428cffc1359c0"
PARENT="2c615ebd19c3e8c03a92a78c7d9df201e0be060103aa1bbcb0654c537b8c2a31"
FAMILIES=("atmosphere","power","thermal","water","ecosystem")
CRITICAL=FAMILIES[:-1]
CLOCK_ARMS="DEF"
METHODS="ABCDEF"
SCHEMA="orion.first-clock-independence.campaign.v1"
TIMELINE="orion.first-clock-independence.timeline.v1"
CHECKPOINT="orion.first-clock-independence.checkpoint.v1"
# Distinct fixture seeds with isolated RNG; no outcome gating on seed, labels, or truth.
CATALOG={
 "nominal":("control",84013,2),
 "development":("development",87121,8),
 "held_short":("held_out",35239,14),
 "held_boundary":("held_out",54377,14),
 "held_common":("compromise",71249,14),
 "held_transport":("compromise",94873,14),
 "held_compound":("compromise",23987,18),
 "restart":("replay",60107,8),
}
P=dict(epoch=43200,budget=28000,low_period=60,fixed_period=15,burst_period=5,
       burst=90,rearm=120,quiet=21600,max_gap=95,max_packet_age=30,
       poll=1,primary=1,reference=4,sync=3,primary_delay=4,reference_delay=5)
G=dict(recovery_percent=60,recovery_p90=43200,relapse_percent=60,brief_percent=60,detection_p90=600,
       onset_error_p90=300,duration_error_p90=300,common_mode_percent=90,
       true_independence_percent=60,unknown_abstention_percent=100,paired_accuracy_percent=70,
       paired_resolution_percent=60,zero_premature=True,zero_false_relapse=True,zero_effects=True)
# Known time input edges used ONLY by simulation. Half-open seconds by interval end convention:
# change at t affects physical interval (t,t+1]. Not exposed to any observer arm.
def build(name,hours):
    if type(name) is not str or name not in CATALOG or type(hours) is not int or hours!=CATALOG[name][2]:
        raise ValueError("unknown synthetic fixture/horizon")
    partition,seed,_=CATALOG[name]
    rng=Random(seed)
    force, timing = [], []
    def physical(start,duration,key,value):
        force.append((start,start+duration,key,value))
    def challenge(start,duration,kind):
        timing.append((start,start+duration,kind))
    if name=="restart":
        physical(298,8,"fast_distribution",0)
        physical(506,17,"fast_distribution",0)
        physical(1122,190,"cooling",0)
        physical(22304,17,"fast_distribution",0)
        for t,l,k in ((478,77,"translation"),(608,127,"reference_loss"),(874,140,"reorder"),
                      (1210,184,"guardian"),(1560,149,"clock_conflict"),(1901,99,"buffer")):
            challenge(t,l,k)
    if name not in ("nominal","restart"):
        start=365+rng.randrange(139)
        physical(start,187+rng.randrange(65),"fast_distribution",0)
        physical(start+130,137,"fast_feeder",0)
        anchor=25200+rng.randrange(177)
        offsets=(0,362,728,977,1160,1862,2880,22561,22983)
        for i,off in enumerate(offsets):
            d=(3,8,19,48,72,175,497,23,91)[i]
            physical(anchor+off+rng.randrange(38),d,"fast_distribution",0)
        if name=="held_boundary":
            for t in (26519,27042,48901):
                physical(t,17,"fast_feeder",0)
            physical(12800,580,"cooling",0)
        if name in ("held_common","held_compound"):
            for t,l,k in ((360,330,"shared"),(1004,450,"unknown"),(anchor-45,1030,"hidden"),
                          (anchor+1150,810,"power_clock"),(anchor+21500,2100,"shared")):
                challenge(t,l,k)
        if name in ("held_transport","held_compound"):
            for off,l,k in ((-200,370,"reorder"),(379,394,"translation"),(828,325,"clock_conflict"),
                            (1304,480,"reference_loss"),(1941,470,"buffer"),(2494,471,"compromised_reference"),
                            (22500,666,"guardian")):
                challenge(anchor+off,l,k)
        if name=="held_compound":
            for t,l,k,v in ((290,410,"power_bus",0),(830,540,"cooling",0),(24300,1170,"leak",1000),
                            (24900,3100,"electrolysis",100),(26000,1300,"water_contamination",1000),
                            (28800,6100,"heat_load",1000),(46000,3210,"crop_damage",770)):
                physical(t,l,k,v)
    return partition,tuple(sorted(force)),tuple(sorted(timing))


def jobs():
    return [(n,c[2]) for n,c in CATALOG.items() if n!="restart"]
