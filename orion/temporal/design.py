"""Frozen synthetic fixtures and predeclared scoring protocol."""
from dataclasses import dataclass

BASE = "22740c8a4ef734718726429afd1ba9cb7b61d542"
PARENT = "5dff7e8aa87bc13770161a4f565e7656920220e2d455e59c97d9987fb979da1b"
SCHEMA = "orion.first-temporal-corroboration.campaign.v1"
TIMELINE = "orion.first-temporal-corroboration.timeline.v1"
FAMILIES = ("atmosphere", "power", "thermal", "water", "ecosystem")
CRITICAL = frozenset(FAMILIES[:-1])
CHOICES = ("A", "B", "C", "D", "E", "F")
HOURS = (72,369,720)
QUIET_MINUTES = 360
OBSERVATION = dict(epoch_minutes=720, credits=2200, primary_period=15, fixed_period=5,
                   burst_minutes=24, minimum_clock_uncertainty=1, max_age=12,
                   poll=1, primary_read=1, reference_read=4, sync=3)
GATES = dict(recovery_percent=60, recovery_p90=720, relapse_percent=60, brief_percent=60,
             detect_p90=10, onset_p90=5, duration_p90=5, common_mode_percent=90,
             ambiguity_abstention_percent=100, paired_accuracy_percent=70,
             paired_resolution_percent=60, budget_window=2200)
# Everything is minute-based. Half-open [on, off); offsets from the common epoch.
# The condition is forcing, NOT truth, a diagnostic input, or a scoring label.
CATALOG = {
    "nominal": ("control", (), ()),
    "dev_thermal": ("development", ((0,125,"cooling",0),(503,15,"cooling",0),
                      (529,5,"power_bus",0)), ((498,16,"delayed"),)),
    "held_transients": ("held_out", ((0,142,"cooling",0),(0,107,"power_bus",0),
                        (511,1,"power_bus",0),(587,5,"cooling",0),(623,15,"cooling",0),
                        (626,5,"power_bus",0),(701,5,"power_bus",0),(714,1,"power_bus",0),
                        (795,15,"power_bus",0)), ()),
    "held_boundary": ("held_out", ((0,129,"cooling",0),(0,95,"power_bus",0),
                        (1,42,"leak",1000),(483,15,"power_bus",0),(510,5,"power_bus",0),
                        (527,1,"power_bus",0),(714,15,"cooling",0),(714,15,"heat_load",1000)),
                       ((477,13,"jump"),(510,12,"unavailable_sync"),(522,13,"clock_conflict"),
                        (709,15,"stale_payload"),(745,16,"out_of_order"))),
    "held_common": ("compromise", ((0,137,"power_bus",0),(0,98,"water_recovery",0),
                     (537,15,"power_bus",0),(586,5,"power_bus",0),(689,5,"power_bus",0),
                     (741,15,"cooling",0),(728,31,"heat_load",1000)),
                    ((526,29,"shared"),(580,22,"hidden_shared"),(652,25,"drop"),
                     (681,34,"compromised_burst"),(732,37,"reference_conflict"))),
    "held_compound": ("compromise", ((0,164,"cooling",0),(15,150,"power_bus",0),
                      (62,290,"electrolysis",100),(105,43,"leak",1000),
                      (184,108,"water_contamination",1000),(191,93,"lamp",0),(225,119,"crop_damage",1000),
                      (493,15,"power_bus",0),(516,1,"power_bus",0),(641,5,"power_bus",0)),
                     ((85,130,"drift"),(470,32,"duplicates"),(506,30,"stale_stamp"),
                      (629,28,"rollback"),(400,36,"frozen"))),
    # Explicit cold restart witnesses, not held-out gain credit.
    "restart": ("development", ((0,115,"power_bus",0),(487,5,"power_bus",0),(0,98,"cooling",0)),
                ((502,20,"clock_conflict"),(539,19,"unavailable_sync"),(575,20,"reference_conflict"),
                 (606,17,"delayed"))),
}


@dataclass(frozen=True)
class Schedule:
    partition: str
    physical: dict
    faults: dict
    hours: int


def schedule(name, hours):
    if type(name) is not str or name not in CATALOG or type(hours) is not int or hours not in HOURS:
        raise ValueError("unknown synthetic fixture or horizon")
    group, params, attacks = CATALOG[name]
    force, timing = {}, {}
    epochs = (60,) if hours == 72 else (60, 154*60+17) if hours == 369 else (60,154*60+17,521*60+31)
    for begin in epochs:
        for off, duration, key, value in params:
            for tick in range(begin+off, begin+off+duration):
                force.setdefault(tick, {})[key] = value
        for off, duration, mode in attacks:
            for tick in range(begin+off, begin+off+duration):
                timing[tick] = (mode,begin+off)
    return Schedule(group,force,timing,hours)


def jobs():
    return (("nominal",72),("dev_thermal",72),("held_transients",72),("held_boundary",72),
            ("held_common",72),("held_compound",72),("held_transients",369),("held_common",369),
            ("held_compound",720))
