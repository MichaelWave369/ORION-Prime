"""Simulation-only cold replay of a deterministic clock-independence fixture.

The external file hash binds bytes, not origin or permission. Replay compares
a bounded checkpoint to independently regenerated state before continuing.
Local staging is a single-writer test, not a power-loss guarantee.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from orion.discrimination.restart import canonical, digest, no_duplicate_keys, Refused


SCHEMA = "orion.independence.integrated-checkpoint/v1"
SCOPE = "synthetic-clock-independence-evidence-only"
MAX_BYTES = 4 * 1024 * 1024
MAX_HOURS = 720
INTERRUPTED_EXIT = 79
REFUSED_EXIT = 65


def _validate_bounds(name, hours, second):
    if (type(name) is not str or not 0 < len(name) <= 80
            or not all(c.isascii() and (c.isalnum() or c in "-_") for c in name)
            or type(hours) is not int or not 1 <= hours <= MAX_HOURS
            or type(second) is not int or not 0 < second < 3600 * hours):
        raise Refused("scenario_bounds")


def checkpoint(name, hours, second):
    from . import campaign

    _validate_bounds(name, hours, second)
    raw = canonical({
        "schema": SCHEMA, "scope": SCOPE, "scenario": name, "hours": hours,
        "second": second, "snapshot": campaign.simulate(name, hours, stop_at=second),
    })
    if len(raw) > MAX_BYTES:
        raise Refused("byte_budget")
    return raw


def validate(raw, expected_sha):
    from . import campaign

    if len(raw) > MAX_BYTES:
        raise Refused("byte_budget")
    if (type(expected_sha) is not str or len(expected_sha) != 64
            or any(c not in "0123456789abcdef" for c in expected_sha)):
        raise Refused("missing_or_invalid_external_pin")
    if digest(raw) != expected_sha:
        raise Refused("external_pin_mismatch")
    try:
        envelope = json.loads(raw, object_pairs_hook=no_duplicate_keys)
        if canonical(envelope) != raw:
            raise Refused("noncanonical")
    except Refused:
        raise
    except (ValueError, RecursionError) as exc:
        raise Refused("invalid_serialization") from exc
    if (type(envelope) is not dict or set(envelope) !=
            {"schema", "scope", "scenario", "hours", "second", "snapshot"}
            or envelope["schema"] != SCHEMA):
        raise Refused("checkpoint_shape")
    if envelope["scope"] != SCOPE:
        raise Refused("scope_mismatch")
    name, hours, second = (envelope["scenario"], envelope["hours"], envelope["second"])
    _validate_bounds(name, hours, second)
    try:
        independent = campaign.simulate(name, hours, stop_at=second)
    except (ValueError, KeyError) as exc:
        raise Refused("unknown_or_invalid_scenario") from exc
    if canonical(independent) != canonical(envelope["snapshot"]):
        raise Refused("integrated_state_mismatch")
    return independent


def _worker(action, path, name, hours, second, pin):
    from . import campaign

    if action == "uninterrupted":
        return canonical(campaign.simulate(name, hours))
    staged_path = path.with_suffix(".staged")
    if action == "publish":
        raw = checkpoint(name, hours, second)
        with staged_path.open("xb") as staged:
            staged.write(raw)
            staged.flush()
            os.fsync(staged.fileno())
        os.replace(staged_path, path)
        return canonical({"sha256": digest(raw), "size": len(raw)})
    with path.open("rb") as source:
        independent = validate(source.read(MAX_BYTES + 1), pin)
    if action == "resume":
        return canonical(campaign.resume(independent))
    if action == "interrupted":
        replacement = checkpoint(name, hours, second)
        with staged_path.open("xb") as staged:
            staged.write(replacement[:64])
            staged.flush()
            os.fsync(staged.fileno())
            os._exit(INTERRUPTED_EXIT)
    raise Refused("invalid_worker_operation")


def _child(action, path, name="", hours=0, second=0, pin=""):
    result = subprocess.run(
        [sys.executable, "-m", "orion.independence.restart", "worker", action,
         str(path), name, str(hours), str(second), pin],
        capture_output=True, timeout=300, check=False,
    )
    if result.returncode not in (0, REFUSED_EXIT, INTERRUPTED_EXIT) or result.stderr:
        raise RuntimeError(f"cold worker {action} failed at {result.returncode}: {result.stderr!r}")
    return result.returncode, result.stdout


def _success(action, path, name="", hours=0, second=0, pin=""):
    status, raw = _child(action, path, name, hours, second, pin)
    if status != 0:
        raise RuntimeError(f"cold worker {action} refused: {raw!r}")
    return raw


# Demonstration-only cuts bound to observed events in a separate replay fixture.
CASE_BOUNDARIES = {
    "buffered_in_flight": ("restart", 8, 1944),
    "forcing_edge": ("restart", 8, 298),
    "short_physical_pulse": ("restart", 8, 306),
    "clock_translation": ("restart", 8, 535),
    "reference_unavailable": ("restart", 8, 636),
    "reordered_delivery": ("restart", 8, 1014),
    "guardian_unavailable": ("restart", 8, 1211),
    "clock_interval_disagreement": ("restart", 8, 1624),
    "stale_acquisition_challenge": ("restart", 8, 1947),
    "physical_relapse_after_true_recovery": ("restart", 8, 22305),
}


def _boundary(snapshot):
    witness = snapshot["witness"]
    observed = witness["observed"].get("F", {})
    link = snapshot["state"]["links"]["F"]
    adviser = snapshot["state"]["advisers"]["F"]
    pending = [entry for queue in link["pending"].values() for entry in queue]
    fact = snapshot["truth"]["power"]
    return {
        "second": witness["second"],
        "truth": witness["truth"],
        "request_count": len(observed.get("requests", ())),
        "burst_active": observed.get("burst", False),
        "arrivals": [
            {k: arrival[k] for k in ("family", "channel", "clock_status", "interval", "reason")}
            for arrival in observed.get("arrivals", ())
        ],
        "timing": {
            family: {k: row[k] for k in ("status", "dependency_status", "order", "reason",
                                        "interval", "kind", "execution_authority")}
            for family, row in witness["advisory"].get("F", {}).items()
        },
        "pending_modes": sorted({entry[1] for entry in pending}),
        "pending_count": len(pending),
        "acquiring_count": sum(len(queue) for queue in link["acquiring"].values()),
        "observation_budget_remaining": adviser["remaining"],
        "latest_power_truth_episode": fact["events"][-1] if fact["events"] else None,
        "latest_power_recovery_second": fact["recoveries"][-1] if fact["recoveries"] else None,
    }


def _cut_matches(label, b):
    f = b["truth"]["timing_fixture"]
    statuses = {row["status"] for row in b["timing"].values()}
    decision_reasons = {row["reason"] for row in b["timing"].values()}
    packet_reasons = {reason for row in b["arrivals"] for reason in row["reason"]}
    if label == "buffered_in_flight":
        return (f == "buffer" and "buffer" in b["pending_modes"] and b["pending_count"] > 1
                and b["burst_active"] and b["acquiring_count"] > 0)
    if label == "forcing_edge":
        return b["truth"]["forcing_edge"] and not b["truth"]["limiting"]
    if label == "short_physical_pulse":
        return (b["truth"]["forcing_edge"] and b["truth"]["limiting"]
                and "power" in b["truth"]["hazards"])
    if label == "clock_translation":
        return (f == "translation" and "arrival_or_freshness_uncertain" in packet_reasons
                and any(x["channel"] == "reference" and x["clock_status"] == "HOLD"
                        for x in b["arrivals"]))
    if label == "reference_unavailable":
        return (f == "reference_loss" and "ABSTAIN_TIMING" in statuses
                and "same_issue_reference_not_delivered" in decision_reasons)
    if label == "reordered_delivery":
        return f == "reorder" and "sequence_gap" in packet_reasons and "reorder" in b["pending_modes"]
    if label == "guardian_unavailable":
        return (f == "guardian" and not b["truth"]["guardian_available"]
                and statuses == {"ABSTAIN_GUARDIAN"} and b["request_count"] == 0)
    if label == "clock_interval_disagreement":
        return (f == "clock_conflict" and "ABSTAIN_CLOCK_CONFLICT" in statuses
                and "capture_intervals_do_not_overlap" in decision_reasons and b["burst_active"])
    if label == "stale_acquisition_challenge":
        return f == "buffer" and "acquisition_challenge_mismatch" in packet_reasons
    if label == "physical_relapse_after_true_recovery":
        event, recovery = b["latest_power_truth_episode"], b["latest_power_recovery_second"]
        return (event == [b["second"], None, True] and recovery is not None
                and recovery < b["second"] and "power" in b["truth"]["hazards"])
    return False


def _state_variants(mutated, mismatch):
    def link(v):
        return v["snapshot"]["state"]["links"]["F"]

    def adviser(v):
        return v["snapshot"]["state"]["advisers"]["F"]

    def pending_batch(v):
        pending = link(v)["pending"]
        return next(queue for _, queue in sorted(pending.items()) if len(queue) > 1)

    def change_packet(v, field):
        packet = pending_batch(v)[0][0]
        packet[field] += 1

    def change_sequence(v):
        sequence = link(v)["sequence"]
        sequence[next(iter(sequence))] += 1

    def change_dependency(v):
        adviser(v)["registry"]["reference"]["parents"].append("primary:oscillator")

    return {
        "resealed_missing_pending_packet": (
            mutated(lambda v: pending_batch(v).pop(0)), None, mismatch),
        "resealed_reordered_pending_packets": (
            mutated(lambda v: pending_batch(v).reverse()), None, mismatch),
        "resealed_duplicate_pending_packet": (
            mutated(lambda v: pending_batch(v).append(deepcopy(pending_batch(v)[0]))), None, mismatch),
        "resealed_dependency_overlap": (mutated(change_dependency), None, mismatch),
        "resealed_acquisition_challenge": (mutated(lambda v: change_packet(v, "echo")), None, mismatch),
        "resealed_capture_clock": (mutated(lambda v: change_packet(v, "stamp")), None, mismatch),
        "resealed_sequence_counter": (mutated(change_sequence), None, mismatch),
        "resealed_budget_counter": (
            mutated(lambda v: adviser(v).update(remaining=adviser(v)["remaining"]+1)), None, mismatch),
        "resealed_missing_clock_queue": (
            mutated(lambda v: link(v).pop("pending")), None, mismatch),
    }

def _variants(prior, known_pin):
    parsed = json.loads(prior)

    def mutated(change):
        candidate = deepcopy(parsed)
        change(candidate)
        result = canonical(candidate)
        if result == prior:
            raise RuntimeError("fixture mutation left bytes unchanged")
        return result

    mismatch = "integrated_state_mismatch"
    cases = {
        "damaged_storage": (prior[:57], known_pin, "external_pin_mismatch"),
        "missing_external_pin": (prior, "", "missing_or_invalid_external_pin"),
        "duplicate_json_field": (b'{"schema":null,"schema":null}\n', None, "duplicate_object_key"),
        "resealed_expanded_scope": (
            mutated(lambda c: c.update(scope="disallowed-scope")), None, "scope_mismatch"),
        "resealed_wrong_second": (
            mutated(lambda c: c.update(second=c["second"] - 1)), None, mismatch),
        "resealed_historical_authority": (
            mutated(lambda c: c["snapshot"].update(current_authority=["expired-fixture-grant"])),
            None, mismatch),
    }

    def replace_digest(envelope, name):
        digests = envelope["snapshot"]["chains"]
        digests[name] = ("1" if digests[name] == "0" * 64 else "0") * 64

    for chain in parsed["snapshot"]["chains"]:
        cases["resealed_chain_" + chain] = (
            mutated(lambda c, k=chain: replace_digest(c, k)), None, mismatch)
    cases.update(_state_variants(mutated, mismatch))
    return cases


def _refusals(path, raw, pin):
    results = {}
    for name, (candidate, supplied, expected) in sorted(_variants(raw, pin).items()):
        variant = path.with_name(name + ".json")
        variant.write_bytes(candidate)
        recomputed = supplied is None
        external_pin = digest(candidate) if recomputed else supplied
        status, reply = _child("resume", variant, pin=external_pin)
        reason = json.loads(reply).get("reason")
        results[name] = {
            "exit_code": status, "reason": reason, "expected_reason": expected,
            "passed": status == REFUSED_EXIT and reason == expected,
            "candidate_sha256": digest(candidate), "external_sha256": external_pin or None,
            "re_sealed": recomputed, "original_bytes_retained_during_test": variant.read_bytes() == candidate,
        }
    return results


def _check_no_effects(snapshot):
    if (snapshot.get("current_authority") != [] or snapshot.get("unauthorized_effects") != 0
            or snapshot.get("simulation_only") is not True):
        raise RuntimeError("unexpected authority, effects, or scope in synthetic snapshot")


def demonstrate():
    """Verify byte-identical cold recovery and explain each observed checkpoint cut."""
    with tempfile.TemporaryDirectory(prefix="orion-clock-independence-") as temporary:
        root = Path(temporary)
        comparisons, full_runs = {}, {}
        launches = 0
        interruption, refusals = None, {}
        for index, (label, (name, hours, second)) in enumerate(CASE_BOUNDARIES.items()):
            path = root / (label + ".checkpoint.json")
            key = (name, hours)
            if key not in full_runs:
                full = _success("uninterrupted", path, name, hours)
                full_runs[key] = (full, json.loads(full))
                launches += 1
            uninterrupted, full = full_runs[key]
            published = json.loads(_success("publish", path, name, hours, second))
            raw = path.read_bytes()
            pin = digest(raw)
            if {"sha256": pin, "size": len(raw)} != published:
                raise RuntimeError("publisher receipt did not match staged checkpoint bytes")
            raw_resume = _success("resume", path, pin=pin)
            launches += 2
            prefix = json.loads(raw)["snapshot"]
            restored = json.loads(raw_resume)
            for snapshot in (prefix, restored):
                _check_no_effects(snapshot)
            boundary = _boundary(prefix)
            comparisons[label] = {
                "scenario": name, "hours": hours, "second": second,
                "checkpoint_sha256": pin, "checkpoint_bytes": len(raw),
                "checkpoint_chains": prefix["chains"], "resumed_chains": restored["chains"],
                "resumed_sha256": digest(raw_resume), "uninterrupted_sha256": digest(uninterrupted),
                "same_bytes_as_uninterrupted": raw_resume == uninterrupted,
                "all_chains_match": full["chains"] == restored["chains"],
                "prior_checkpoint_unchanged": path.read_bytes() == raw,
                "planned_boundary_observed": _cut_matches(label, boundary),
                "boundary_evidence": boundary,
                "reproduction": [
                    ["python", "-m", "orion.independence.restart", "checkpoint", name, str(hours), str(second)],
                    ["python", "-m", "orion.independence.restart", "resume", "<checkpoint-path>", pin],
                ],
            }
            if index == 0:
                code, _ = _child("interrupted", path, name, hours, second + 1, pin)
                staged = path.with_suffix(".staged")
                staged_raw = staged.read_bytes()
                reproduced = _success("resume", path, pin=pin)
                exported = root / "independent-export.json"
                exported.write_bytes(raw)
                imported = _success("resume", exported, pin=pin)
                launches += 3
                interruption = {
                    "writer_exit_code": code, "staged_bytes": len(staged_raw),
                    "staged_sha256": digest(staged_raw),
                    "canonical_checkpoint_unchanged": path.read_bytes() == raw,
                    "pending_file_preserved_through_recovery": staged.read_bytes() == staged_raw,
                    "resumed_matches_uninterrupted": reproduced == uninterrupted,
                    "export_import_matches_uninterrupted": imported == uninterrupted,
                }
                refusals = _refusals(path, raw, pin)
                launches += len(refusals)
        return {
            "schema": "orion.independence.cold-evidence/v1", "simulation_only": True,
            "scope": SCOPE, "independent_child_processes": launches,
            "comparisons": comparisons, "interruption": interruption, "refusals": refusals,
            "all_cold_runs_match": all(c["same_bytes_as_uninterrupted"] and c["all_chains_match"]
                                        and c["prior_checkpoint_unchanged"] for c in comparisons.values()),
            "all_planned_boundaries_observed": all(c["planned_boundary_observed"]
                                                   for c in comparisons.values()),
            "all_tamper_cases_refused": bool(refusals) and all(c["passed"] for c in refusals.values()),
            "current_authority": [], "external_effects": 0,
            "limits": ["single writer with local file flush and atomic rename",
                       "externally pinned synthetic replay, not receipt authentication",
                       "replaying observations does not establish environmental safety or recover permission",
                       "not a physical, network, or power-loss validation"],
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("demonstrate")
    emit = sub.add_parser("checkpoint")
    emit.add_argument("name")
    emit.add_argument("hours", type=int)
    emit.add_argument("second", type=int)
    resume = sub.add_parser("resume")
    resume.add_argument("path", type=Path)
    resume.add_argument("pin")
    worker = sub.add_parser("worker", help=argparse.SUPPRESS)
    worker.add_argument("action")
    worker.add_argument("path", type=Path)
    worker.add_argument("name")
    worker.add_argument("hours", type=int)
    worker.add_argument("second", type=int)
    worker.add_argument("pin")
    args = parser.parse_args(argv)
    try:
        if args.operation == "demonstrate":
            raw = canonical(demonstrate())
        elif args.operation == "checkpoint":
            raw = checkpoint(args.name, args.hours, args.second)
        elif args.operation == "resume":
            raw = _worker("resume", args.path, "", 0, 0, args.pin)
        else:
            raw = _worker(args.action, args.path, args.name, args.hours, args.second, args.pin)
        sys.stdout.buffer.write(raw)
        return 0
    except Refused as exc:
        sys.stdout.buffer.write(canonical({"refused": True, "reason": str(exc)}))
        return REFUSED_EXIT
    except OSError:
        sys.stdout.buffer.write(canonical({"refused": True, "reason": "checkpoint_io"}))
        return REFUSED_EXIT


if __name__ == "__main__":
    raise SystemExit(main())
