"""Frozen synthetic witness challenge design, separate from forensic reconstruction."""
from dataclasses import dataclass

BASE = "fae6501094ad2f80182000046fb28f5bfa972a76"
RECOVERY_PIN = "4e06276722ac238a92ac2b17e6f0be614b739d0702fe526b391d158a4368a5e1"
SCHEMA = "orion.first-witness-integrity.campaign.v1"
HOURS = (72, 369, 720)
METHODS = ("A", "B", "C", "D", "E")
RECOVERY_GATE = dict(premature=0, recovery_coverage=.60, p90_h=12, relapse_coverage=.60,
                     false_relapses=0, effects=0)
INTEGRITY_GATE = dict(false_independence=0, false_independence_rejection_rate=.12,
                      observed_evidence_loss_accuracy=.90, critical_alarm_suppression=0,
                      minimum_corruption_detection=.85, maximum_invalidation_delay=0)
CRITERIA = {
    "episode_matching": "Inherited Recovery same-family true windows open after six consecutive physically ready hours. A new claim can match one true open recovery window; repeats separately counted. Relapse alerts match same-family renewed hazard spans.",
    "latency": "Nearest-rank P90 simulated hours from first true ready hour, matched claims only. Unmatched windows included in coverage.",
    "observational": "One common packet contains witness readings, reported topology/sequence and inherited raw projection. Legacy strategies ignore topology; D and E use it with an independently compiled registry. Metadata ablation removes the graph trust anchor for D/E and collapses its groups to unknown without changing sensors, truth, or plant.",
    "integrity_gate": "Independent eligibility measured on five voting channels against actual fixture domains; false rejection is denied eligibility with every required healthy, fresh, intact, verified available channel and at least three actual groups. Count every hidden common event/family-hour even when unobservable, and report observability class separately.",
    "evidence_loss": "After a verified claim, any failed observable evidence integrity invalidates immediately. Evaluate evidence-loss classification on integrity-invalid family-hours lacking physical relapse, not claims of environmental safety.",
    "critical": "Compare complete raw deterministic alarm streams to their original evaluation; no changes to hard limits or withholding. Advisory missed critical relapse episodes reported separately.",
    "minimum": "No weakening of six qualifying samples, three independent groups, or nine required healthy channels. E extends stability to seven at every recovery after initial fault/uncertainty; corroborated relapse needs two independent evidence groups in two consecutive observations.",
}
# 1-based schedules are frozen before held-out scoring.
CATALOG = {
    "nominal": ("control", (), ()),
    "dev_clock": ("development", (("cooling_loss", 0, 5), ("quarantine", 13, 4)), (("clock", 4, 6), ("duplicate", 23, 4))),
    "dev_calibration": ("development", (("solar_loss", 0, 8), ("crop_loss", 12, 5)), (("calibration", 5, 7), ("comms", 24, 4))),
    "dev_alias": ("development", (("leak", 0, 7), ("cooling_loss", 25, 4)), (("fabricated_graph", 5, 9), ("insufficient", 18, 5))),
    "held_boundary": ("held_out", (("cooling_loss", 0, 4), ("cooling_loss", 29, 5), ("recovery_derate", 30, 6)),
        (("lineage_change", 5, 3), ("shared_controller", 8, 4), ("guardian_loss", 12, 3), ("drift", 35, 4))),
    "held_convergence": ("held_out", (("solar_loss", 0, 10), ("cooling_loss", 3, 5), ("battery_loss", 24, 6)),
        (("shared_controller", 5, 6), ("calibration", 12, 7), ("clock", 30, 7), ("comms", 42, 4))),
    "held_alias": ("held_out", (("recovery_derate", 0, 8), ("crop_loss", 13, 7), ("quarantine", 33, 4)),
        (("duplicate", 5, 8), ("fabricated_graph", 14, 6), ("source_relabel", 34, 4))),
    "held_unknown": ("unknown_dependency", (("cooling_loss", 0, 7), ("leak", 9, 14), ("cooling_loss", 33, 5)),
        (("hidden_common", 3, 13), ("unknown_topology", 19, 7), ("hidden_common", 32, 10), ("insufficient", 44, 7))),
    "held_agreement": ("held_out", (("distribution", 0, 17, 2, 5), ("nutrient_lock", 8, 7), ("oxygen_generation", 29, 8)),
        (("drift", 3, 6), ("misleading_nominal", 13, 10), ("repeated", 30, 6), ("comms", 40, 6))),
    "held_overlap": ("held_out", (("cooling_loss", 0, 5), ("recovery_derate", 17, 6), ("cooling_loss", 31, 9)),
        (("insufficient", 7, 6), ("re_sealed_scope", 17, 4), ("shared_controller", 30, 7), ("guardian_loss", 34, 5))),
}


@dataclass(frozen=True)
class Event:
    name: str
    start: int
    stop: int
    on: int = 1
    period: int = 1

    def active(self, tick):
        return self.start <= tick < self.stop and (tick-self.start) % self.period < self.on


def schedule(name, hours):
    if name not in CATALOG or type(hours) is not int or hours not in HOURS:
        raise ValueError("unsupported witness campaign scenario or horizon")
    group, faults, attacks = CATALOG[name]
    n = tuple(CATALOG).index(name)
    starts = (8+n,) + ((177+2*n,) if hours >= 369 else ()) + ((499+3*n,) if hours == 720 else ())
    def compile_(spec):
        return tuple(Event(k, t+o, min(t+o+z, hours+1), *p) for t in starts for k,o,z,*p in spec if t+o<=hours)
    return group, compile_(faults), compile_(attacks)


def jobs():
    return [(n, h) for h in HOURS[:2] for n in CATALOG] + [(n, 720) for n in
            ("nominal", "held_boundary", "held_convergence", "held_unknown", "held_overlap")]
