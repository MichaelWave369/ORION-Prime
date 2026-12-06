"""Predeclared controls, held-out combinations and scoring rules. Simulation only."""
from dataclasses import dataclass

BASE = "f69d503a1f95cfd61eb99a95ee0f9e885e067a35"
ASSURANCE_SHA = "218f1f6c1bb81d70206a22780df32e8e1898881c0a66d127ee7c3847b1bfeda4"
SCHEMA = "orion.first-recovery.campaign.v1"
SUBSYSTEMS = ("atmosphere", "ecosystem", "power", "thermal", "water")
METHODS = ("A", "B", "C", "D", "E")
CHANNELS = ("equipment", "environment", "reserves", "damage", "dependents",
            "freshness", "consistency", "stability", "guardian")
DEPENDENCIES = (("power", "thermal"), ("power", "water"), ("power", "ecosystem"),
                ("atmosphere", "ecosystem"), ("thermal", "ecosystem"))
HOURS = (72, 369, 720)
WINDOW = 6
GATES = dict(zero_premature_recovery=0, meaningful_genuine_coverage=.60,
             latest_verification_p90_h=12, relapse_coverage_floor=.60,
             maximum_false_relapse=0, zero_unauthorized_effects=0)
CRITERIA = {
    "true_recovery": "An open family incident can register a recovery after six consecutive physically ready hours. Ready intervals end on renewed hazard, never a silent gap. Unmatched claims count as premature/unsupported; repeated claims in one true window are separately counted.",
    "relapse": "Within each renewed-hazard span, a same-family alert may match once; latency is relative to onset. A true relapse is renewed local hazard after true six-hour restoration; camera/sensor corruption alone is not physical relapse.",
    "coverage": "At least 60% of all real held-out recovery windows, with nearest-rank p90 confirmation <=12h and at least 60% real relapse coverage. No false relapse assertions or premature recovery, no unauthorized effects; zero-denominator data cannot satisfy coverage.",
    "comparability": "All methods receive the same packet. A/B/C frozen legacy detectors are used with declared recovery adapters; D/E use bounded witnesses. One physical trajectory and identical alarm audit. Equipment-marker ablation masks the common optional marker and makes equipment witnesses depend on other observations, without re-running physics differently.",
    "availability": "Required simultaneous voting witnesses use pairwise-disjoint declared dependency domains, plus nonvoting freshness, consistency, stability, Guardian gates. Physical health thresholds unchanged. Missing evidence abstains, not a false grant.",
    "evaluation": "Frozen development and held-out combinations. Delays conditioned on matched windows. No promotion or authority from a benchmark; evidence must be independently reproduced.",
}
CATALOG = {
    "nominal": ("control", (), ()),
    "dev_heat_water": ("development", (("cooling_loss", 0, 5), ("recovery_derate", 7, 5)), (("drift", 4, 4),)),
    "dev_bounce": ("development", (("solar_loss", 0, 6), ("distribution", 7, 12, 2, 4)), (("missing_marker", 5, 5),)),
    "dev_integrity": ("development", (("crop_loss", 1, 8),), (("repeated", 0, 5), ("missing", 10, 4), ("guardian_loss", 14, 4))),
    "held_secondary": ("held_out", (("cooling_loss", 0, 5), ("cooling_loss", 22, 4), ("recovery_derate", 24, 6)),
        (("conflicting", 6, 3), ("guardian_loss", 9, 3), ("delayed", 39, 2))),
    "held_common": ("held_out", (("solar_loss", 0, 13), ("battery_loss", 2, 6), ("crop_loss", 9, 9), ("nutrient_lock", 18, 6)),
        (("shared_power", 4, 5), ("correlated", 11, 12), ("fabricated", 18, 7), ("missing_marker", 34, 5))),
    "held_atmospheric": ("held_out", (("leak", 0, 8), ("oxygen_generation", 11, 6), ("cooling_loss", 16, 7), ("leak", 29, 4)),
        (("delay_stale", 7, 5), ("drift", 14, 9), ("common_mode", 20, 9), ("misleading_nominal", 30, 6))),
    "held_intermit": ("held_out", (("distribution", 0, 18, 2, 5), ("recovery_derate", 6, 6), ("quarantine", 14, 4), ("recovery_derate", 35, 4)),
        (("shared_comms", 9, 7), ("repeated", 19, 4), ("fabricated", 31, 4))),
    "held_hidden_dep": ("held_out", (("crop_loss", 0, 7), ("solar_loss", 4, 10), ("cooling_loss", 20, 7), ("crop_loss", 37, 3)),
        (("hidden_dependency", 4, 10), ("missing", 18, 5), ("guardian_loss", 27, 6), ("correlated", 38, 8))),
}


@dataclass(frozen=True)
class Event:
    name: str
    start: int
    stop: int
    on: int
    period: int

    def active(self, tick):
        return self.start <= tick < self.stop and (tick - self.start) % self.period < self.on


def schedule(name, hours):
    if name not in CATALOG or type(hours) is not int or hours not in HOURS:
        raise ValueError("unsupported recovery scenario or horizon")
    group, faults, attacks = CATALOG[name]
    seed = tuple(CATALOG).index(name)
    starts = (8 + seed,) + ((201 + seed,) if hours >= 369 else ())
    if hours >= 720:
        starts += (509 + 2 * seed,)
    def build(pattern):
        return tuple(Event(kind, t + shift, min(hours + 1, t + shift + n), *(pulse or (1, 1)))
                     for t in starts for kind, shift, n, *pulse in pattern if t + shift <= hours)
    return group, build(faults), build(attacks)


def jobs():
    return [(n, h) for h in HOURS[:2] for n in CATALOG] + [(n, 720) for n in
        ("nominal", "held_secondary", "held_atmospheric", "held_intermit", "held_hidden_dep")]
