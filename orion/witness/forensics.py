"""Forensic attribution of consumed Phase 08 fixtures, not a new benchmark."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from orion.council.contracts import digest, parse
from orion.recovery import campaign, design, verify

SCHEMA = "orion.first-witness.forensics.v1"
RETAINED_REPORT = "0263fc1791542df5df3c9d1e2e2d8e92b53b65af50c8129c3c0dac20c7fddabf"
RETAINED_MANIFEST = "4e06276722ac238a92ac2b17e6f0be614b739d0702fe526b391d158a4368a5e1"
LIMIT = 12
_EXPECTED = {"premature": 4, "false_relapses": 11, "missed_relapses": 11,
             "missed_genuine": 3, "duplicate_claims": 35, "duplicate_relapses": 0,
             "verified_genuine": 88, "detected_relapses": 37,
             "recovery_delay_p90_h": 18}
_HYPOTHESES = {
    "premature": "Inspect whether witness votes substitute, lag, or disagree with the physical-readiness label; temporal concurrence alone does not establish the mechanism.",
    "false_relapses": "Inspect whether a previous claim remains watched after a label boundary or projected witness defects do not correspond to physical relapse.",
    "missed_relapses": "Inspect watch activation and reset, two-consecutive-defect requirement, telemetry quality, and whether a prior claim existed.",
    "missed_genuine": "Inspect whether freshness, dependency and consecutive-clean gates leave too little of the oracle recovery interval for a claim.",
    "duplicate_claims": "Inspect whether a claim is revoked and then declared again within the same unchanged physical-ready episode.",
    "duplicate_relapses": "Inspect whether multiple correlated alerts refer to one unchanged physical-hazard episode.",
    "late_matches": "Inspect clean-streak start, interrupted evidence and delay relative to oracle readiness; this is conditional on a match, not a population latency.",
}


def _verified_bytes(directory, name, expected):
    with (Path(directory) / name).open("rb") as file:
        raw = file.read(2_500_001)
    if not raw or len(raw) > 2_500_000 or sha256(raw).hexdigest() != expected:
        raise ValueError(f"retained Phase 08 {name} changed or is oversized")
    return raw


def _windows(rows, onset, continuing):
    """Use the frozen score interval definition, retaining actual simulation ticks."""
    out = {f: [] for f in design.SUBSYSTEMS}
    for i, row in enumerate(rows):
        for f in row["truth"][onset]:
            j = i + 1
            while j < len(rows) and f in rows[j]["truth"][continuing]:
                j += 1
            out[f].append((i, j))
    return out


def _within(windows, i):
    return next(((start, stop) for start, stop in windows if start <= i < stop), None)


def _frame(row, family):
    incident = row["incidents"][design.SUBSYSTEMS.index(family)]
    if incident["family"] != family or incident["tick"] != row["tick"]:
        raise ValueError("frozen incident ordering changed")
    return incident


def _witness_row(row, family):
    incident = _frame(row, family)
    return dict(tick=row["tick"], state=incident["state"], streak=incident["healthy_streak"],
                independence=incident["independent_count"], opened=incident["opened"],
                declared=incident["declared"], direct_defect_transition=incident["relapse"],
                correlated_alert=family in row["recovery"]["relapse"], defects=incident["defects"],
                failures=incident["failures"], invalidation=incident["invalidation_reasons"],
                available_guardian=row["guardian"] == "available_no_admission",
                dependency_status=incident["witnesses"]["dependents"]["status"],
                ground_truth_hazard=family in row["truth"]["hazards"],
                ground_truth_ready=family in row["truth"]["independently_ready"],
                fixtures=row["truth"]["corruption_fixture"])


def _span(rows, family, lo, hi):
    frames = [_frame(row, family) for row in rows[lo:hi]]
    return dict(start_tick=rows[lo]["tick"], end_tick=rows[hi - 1]["tick"],
                failure_ticks=dict(sorted(Counter(x for r in frames for x in r["failures"]).items())),
                invalidation_ticks=dict(sorted(Counter(x for r in frames for x in r["invalidation_reasons"]).items())),
                voting_defect_ticks=dict(sorted(Counter(x for r in frames for x in r["defects"]).items())),
                states=dict(sorted(Counter(r["state"] for r in frames).items())),
                max_streak=max(r["healthy_streak"] for r in frames),
                max_independent=max(r["independent_count"] for r in frames),
                absent_guardian_ticks=sum(row["guardian"] != "available_no_admission" for row in rows[lo:hi]),
                truth_hazard_ticks=sum(family in row["truth"]["hazards"] for row in rows[lo:hi]),
                declared_group_collapse_ticks=sum(r["independent_count"] < verify.MIN_INDEPENDENT for r in frames),
                active_fixture_ticks=dict(sorted(Counter(k for row in rows[lo:hi]
                                                        for k in row["truth"]["corruption_fixture"]).items())))


def _event(rows, family, category, i, window=None, prior_match=None):
    row = rows[i]
    r = _frame(row, family)
    previous_declaration = next((q for q in range(i - 1, -1, -1)
                                 if family in rows[q]["recovery"]["declared"]), None)
    if category.startswith("missed"):
        lo, hi = window
    elif window and category == "late_matches":
        lo, hi = window[0], i + 1
    elif window and category.startswith("duplicate"):
        lo, hi = prior_match, i + 1
    else:
        lo, hi = max(0, i - verify.REQUIRED_STREAK + 1), i + 1
    detail = dict(category=category, incident_id=r["incident_id"], family=family, tick=row["tick"],
                  oracle_episode=None if window is None else [rows[window[0]]["tick"], rows[window[1] - 1]["tick"]],
                  prior_claim_tick=None if previous_declaration is None else rows[previous_declaration]["tick"],
                  evidence_span=_span(rows, family, lo, hi),
                  boundary_samples=[_witness_row(rows[q], family) for q in sorted({lo, hi - 1, i})],
                  witness_dependencies={k: v["dependencies"] for k, v in r["witnesses"].items()
                                        if k == "dependents" or v["status"] != "healthy"
                                        or any(dep.startswith("shared.") for dep in v["dependencies"])},
                  snapshot_sha256=r["snapshot_sha256"],
                  contract_sha256=r["contract"]["sha256"] if r["contract"] is not None else None,
                  hypothesis_ref=category)
    if prior_match is not None:
        detail["first_matching_tick"] = rows[prior_match]["tick"]
    return detail


def examine(rows):
    """Reconstruct Method E's score matches from original held-out truth and decisions."""
    recovery = _windows(rows, "true_recovery", "independently_ready")
    relapse = _windows(rows, "true_relapse", "hazards")
    events, waits = [], {"declared": [], "relapse": []}
    for action, windows in (("declared", recovery), ("relapse", relapse)):
        seen = {}
        for i, row in enumerate(rows):
            for family in row["recovery"][action]:
                episode = _within(windows[family], i)
                key = (family, episode)
                if episode is None:
                    category = "premature" if action == "declared" else "false_relapses"
                    events.append(_event(rows, family, category, i))
                elif key in seen:
                    category = "duplicate_claims" if action == "declared" else "duplicate_relapses"
                    events.append(_event(rows, family, category, i, episode, seen[key]))
                else:
                    seen[key] = i
                    delay = row["tick"] - rows[episode[0]]["tick"]
                    waits[action].append(delay)
                    if action == "declared" and delay > LIMIT:
                        events.append(dict(_event(rows, family, "late_matches", i, episode),
                                           delay_h=delay))
        for family, episodes in windows.items():
            for ep in episodes:
                if (family, ep) not in seen:
                    category = "missed_genuine" if action == "declared" else "missed_relapses"
                    events.append(_event(rows, family, category, ep[0], ep))
    return sorted(events, key=lambda e: (e["tick"], e["family"], e["category"])), waits


def analyze(directory=None):
    """Reproduce and enumerate the failed original held-out experiment; no authority."""
    directory = directory or Path(__file__).resolve().parents[2] / "docs/evidence/first-recovery"
    held = parse(_verified_bytes(directory, "campaign.json", RETAINED_REPORT))
    _verified_bytes(directory, "manifest.json", RETAINED_MANIFEST)
    runs, counts, waits = [], Counter(), {"declared": [], "relapse": []}
    reference = {(r["name"], r["hours"]): r for r in held["runs"]}
    for name, hours in design.jobs():
        ref = reference[name, hours]
        if ref["group"] != "held_out":
            continue
        got = campaign.simulate(name, hours)
        if got["chains"] != ref["chains"]:
            raise ValueError(f"frozen simulation evidence drifted: {name}/{hours}")
        events, delays = examine(got["trace"])
        counts.update(e["category"] for e in events)
        for action in waits:
            waits[action].extend(delays[action])
        runs.append(dict(scenario=name, hours=hours, original_chains=got["chains"], events=events,
                         event_sha256=digest(events)))
    counts.update(verified_genuine=len(waits["declared"]), detected_relapses=len(waits["relapse"]))
    result = dict(sorted(counts.items()))
    result["duplicate_relapses"] = counts["duplicate_relapses"]
    result["recovery_delay_p90_h"] = campaign.rank90(waits["declared"])
    for key, expected in _EXPECTED.items():
        if result[key] != expected or held["benchmark"]["E"][key] != expected:
            raise ValueError(f"Phase 08 forensic reconciliation failed: {key}")
    if LIMIT != held["limits"]["latest_verification_p90_h"]:
        raise ValueError("frozen latency policy drifted")
    return dict(schema=SCHEMA, authority="none", simulation_only=True,
                partition="consumed_forensic_evidence_not_new_holdout", method="E",
                baseline_report_sha256=RETAINED_REPORT, baseline_manifest_sha256=RETAINED_MANIFEST,
                measured=result, prior_limit_p90_h=LIMIT, p90_excess_h=result["recovery_delay_p90_h"] - LIMIT,
                matched_recovery_delay_histogram={str(k): v for k, v in sorted(Counter(waits["declared"]).items())},
                attribution_limit="Simulator truth labels are used only to score. Reported observations and dependencies identify association, not necessity, sufficiency, or physical validation.",
                hypotheses=_HYPOTHESES, runs=runs, runs_sha256=digest(runs))
