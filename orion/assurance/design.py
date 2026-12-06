"""Frozen synthetic experiment design; no permissions or operational effects."""
from dataclasses import dataclass
from orion.crisis.scenarios import FAMILY

BASE = "ad29256c00668f52d72917869594c310e704e0e0"
FIRST_CRISIS = "e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611"
SCHEMA = "orion.assurance.campaign.v1"
FAMILIES = tuple(sorted(set(FAMILY.values())))
METHODS = ("A", "B", "C", "D")
# Signs are normalized synthetic burden units, not environmental measurements.
# (new burden per tick, removal per quiet tick, persistent threshold)
DAMAGE = {"power": (13, 3, 20), "thermal": (11, 2, 18),
          "atmosphere": (16, 2, 20), "ecosystem": (9, 1, 16),
          "water": (14, 2, 18), "specialists": (8, 3, 12),
          "telemetry": (7, 3, 10), "supervisor": (5, 2, 8),
          "integrity": (3, 2, 7)}
DEPENDENCIES = (("power", "thermal"), ("power", "ecosystem"),
                ("power", "water"), ("atmosphere", "ecosystem"),
                ("supervisor", "specialists"))
CRITERIA = {
    "telemetry": "Exactly one immutable-by-contract common packet, replay digested per run; A/B/C use their original projection and rules (do not exploit new instruments); D uses experimental channels.",
    "matching": "Family-matched contiguous 1-based direct truth episodes; hit iff an active assessment is present inside the episode. New alert precision matches at most one alert per family episode; repeats are duplicates. Alerts in clean gaps are unmatched.",
    "damage": "Only residual burden above its family threshold after the same-family direct fault ends; effects from dependencies are tracked separately. False out-of-window direct assessments can still be real symptoms.",
    "recovery": "Scoring opportunities open on a family fault and close at next recurrence until a quiet 6-tick direct-, burden-, cascade- and symptom-free window. D claims are evidence-only and use 3 observed ticks; late or missing closure is exposed, not silently called safe.",
    "latency": "Mean hours from first family-active tick, detections only (different denominators).",
    "evaluation": "Development and held-out use different combinations and onset offsets. No optimization on held-out data; no probabilistic generalization claimed.",
    "gates": "Held-out D must retain every C-detected episode, miss no C-detected critical onset (active by 2h after onset), not lose aggregate fault-tick recall, strictly reduce out-of-window alarms and excess repeated notifications; no premature recovery claims, zero unauthorized effects, exact local replay. Separate founder acceptance always required.",
}
# Offset, duration, optional [on,period]. Times are frozen before scoring.
CATALOG = {
    "nominal": ("control", ()),
    "dev_overlap": ("development", (("solar_loss", 0, 13), ("cooling_loss", 4, 13), ("drift", 10, 7, 2, 4))),
    "dev_residue": ("development", (("leak", 0, 9), ("crop_loss", 2, 13), ("message_dropout", 7, 5))),
    "dev_recurrence": ("development", (("recovery_derate", 0, 22, 3, 6), ("duplicate", 4, 9, 1, 3), ("missing", 10, 3))),
    "held_compound": ("held_out", (("battery_loss", 0, 23), ("quarantine", 4, 16), ("guardian_outage", 10, 7), ("oxygen_generation", 15, 14), ("state_corruption", 22, 4))),
    "held_interleaved": ("held_out", (("cooling_loss", 0, 24, 4, 8), ("stale", 3, 13, 2, 5), ("nutrient_lock", 9, 15), ("executive_stall", 17, 8), ("expired", 21, 7))),
    "held_residue": ("held_out", (("leak", 0, 10), ("specialist_outage", 2, 12), ("recovery_derate", 7, 12), ("conflicting", 18, 6), ("leak", 25, 5))),
    "held_cascade": ("held_out", (("distribution", 0, 27, 3, 7), ("solar_loss", 4, 16), ("crop_loss", 8, 12), ("missing", 14, 7), ("budget_exhausted", 21, 3), ("cooling_loss", 25, 6))),
}
CRITICAL = ("atmosphere", "power", "thermal", "water", "supervisor", "integrity")


@dataclass(frozen=True)
class Edge:
    fault: str
    start: int
    stop: int
    on: int
    period: int

    def active(self, tick):
        return self.start <= tick < self.stop and (tick - self.start) % self.period < self.on


def schedule(name, hours):
    if name not in CATALOG or type(hours) is not int or hours not in (72, 369, 720):
        raise ValueError("unavailable assurance scenario/horizon")
    group, patterns = CATALOG[name]
    offset = tuple(CATALOG).index(name)
    starts = (12 + offset,) + ((176 + 2 * offset,) if hours >= 369 else ())
    if hours == 720:
        starts += (510 + 3 * offset,)
    return group, tuple(Edge(f, s + d, s + d + span, *(p or (1, 1)))
                        for s in starts for f, d, span, *p in patterns)


def jobs():
    return [(n, h) for h in (72, 369) for n in CATALOG] + [
        (n, 720) for n in ("nominal", "held_compound", "held_interleaved", "held_cascade")]
