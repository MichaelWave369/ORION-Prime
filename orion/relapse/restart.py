"""Simulation-only cold replay of a deterministic relapse-proof fixture.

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


SCHEMA = "orion.relapse.integrated-checkpoint/v1"
SCOPE = "synthetic-relapse-proof-evidence-only"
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
        [sys.executable, "-m", "orion.relapse.restart", "worker", action,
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


# Development replay only; no held-out scoring credit from these cuts.
CASE_BOUNDARIES = {
    "interval_binding": ("restart", 8, 1915),
    "delayed_reference_in_flight": ("restart", 8, 549),
    "ambiguous_observation": ("restart", 8, 581),
    "late_packet": ("restart", 8, 1040),
    "reordered_packet": ("restart", 8, 920),
    "translated_clock_bound_refusal": ("restart", 8, 1555),
    "apparent_recovery": ("restart", 8, 22405),
    "true_recurrence": ("restart", 8, 22315),
    "reference_unavailable": ("restart", 8, 729),
    "guardian_unavailable": ("restart", 8, 1211),
    "duplicate_measurement": ("restart", 8, 1916),
}

def _boundary(snapshot):
    row = snapshot["witness"]
    obs = row["observed"].get("E", {})
    association = snapshot["state"]["associations"]["E"]
    link = snapshot["state"]["links"]["E"]
    power = association["state"]["power"]
    queue = [entry for batch in link["pending"].values() for entry in batch]
    physical = [v for v in snapshot["truth"]["episodes"] if v["family"] == "power"]
    return {
        "second": row["second"],
        "truth": {key: row["truth"][key] for key in (
            "hazards", "limiting", "timing_fixture", "forcing_edge", "guardian_available")},
        "power_episode": physical[-1] if physical else None,
        "candidate_power": {key: power[key] for key in
                            ("active", "last_status", "recovered", "stable_since")},
        "pending_requests": len(association["pending"]),
        "pending_transport_count": len(queue),
        "pending_transport_modes": sorted({entry["mode"] for entry in queue}),
        "arrivals": [
            {key: packet[key] for key in
             ("channel", "source", "role", "sequence", "capture", "receipt", "sha256")}
            for packet in obs.get("arrivals", ())
        ],
        "advisory": [
            {key: e[key] for key in ("family", "status", "acquired_interval", "hypotheses",
                                    "execution_authority", "evidence_digest", "evidence")
             if key in e}
            for e in row["advisory"].get("E", ())
        ],
        "request_count": len(obs.get("requests", ())),
    }


def _cut_matches(label, b):
    statuses = {item["status"] for item in b["advisory"]}
    hypotheses = {hint for item in b["advisory"] for hint in item["hypotheses"]}
    mode = b["truth"]["timing_fixture"]
    if label == "interval_binding":
        return any(item["acquired_interval"] is not None and len(item["evidence"]) == 2
                   and len(item["evidence_digest"]) == 64 for item in b["advisory"])
    if label == "delayed_reference_in_flight":
        return (mode == "delay" and "REFERENCE_MISSING" in statuses
                and "delay" in b["pending_transport_modes"] and b["pending_transport_count"] > 0)
    if label == "ambiguous_observation":
        return ("UNKNOWN_ASSOCIATION" in statuses and "NO_UNIQUE_EVENT" in hypotheses
                and "LATE_FIRST_OR_CONTINUATION" in hypotheses)
    if label == "late_packet":
        return "DELAYED_EARLIER" in statuses and "EARLIER_EVENT" in hypotheses
    if label == "reordered_packet":
        return (mode == "reorder" and "reorder" in b["pending_transport_modes"]
                and "UNKNOWN_ASSOCIATION" in statuses and "LATE_FIRST_OR_CONTINUATION" in hypotheses)
    if label == "translated_clock_bound_refusal":
        return (mode == "translation" and "CLOCK_OR_BINDING_REFUSAL" in statuses
                and {"capture_after_receipt", "outside_acquisition_window"} <= hypotheses
                and any(a["role"] == "reference" and a["capture"][0] > a["receipt"]
                        for a in b["arrivals"]))
    if label == "apparent_recovery":
        return any(item["family"] == "power" and item["status"] == "QUIET_PROVISIONAL"
                   for item in b["advisory"]) and b["candidate_power"]["recovered"] is None
    if label == "true_recurrence":
        event = b["power_episode"]
        return bool(event and event["recurrence_after_healthy"] and event["recurrence_of"]
                    and event["start_second"] < b["second"] and event["end_second"] is None
                    and "power" in b["truth"]["hazards"]
                    and any(item["family"] == "power" and item["status"] == "NEW_EPISODE"
                            for item in b["advisory"])
                    and not any(item["family"] == "power" and item["status"] == "RECURRENCE"
                                for item in b["advisory"]))
    if label == "reference_unavailable":
        return mode == "missing" and "REFERENCE_MISSING" in statuses
    if label == "guardian_unavailable":
        return (not b["truth"]["guardian_available"] and "GUARDIAN_UNAVAILABLE" in statuses
                and b["request_count"] == 0)
    if label == "duplicate_measurement":
        return mode == "duplicate" and "DUPLICATE" in statuses and "duplicate_measurement" in hypotheses
    return False


def _state_variants(mutated, mismatch):
    from . import binding

    def association(v):
        return v["snapshot"]["state"]["associations"]["E"]

    def link(v):
        return v["snapshot"]["state"]["links"]["E"]

    def pending_requests(v):
        return association(v)["pending"]

    def evidence_record(v):
        for q in pending_requests(v).values():
            for role, packet in q["reports"].items():
                if packet.get("capture") is not None:
                    return q["reports"], role, packet
        raise RuntimeError("missing retained measurement to mutate")

    def inner_reseal(v):
        records, role, packet = evidence_record(v)
        payload = {key: packet[key] for key in (
            "request_id", "channel", "source", "lineage", "sequence", "capture", "receipt", "value"
        )}
        payload["capture"] = [s + 1 for s in payload["capture"]]
        records[role] = binding.seal_measurement(**payload)

    def replace_issue(v):
        request = next(iter(pending_requests(v).values()))
        request["issue"] += 1

    def pending_batch(v):
        return next(queue for _, queue in sorted(link(v)["pending"].items()) if len(queue) > 1)

    def replace_dedup(v):
        d = association(v)["dedup"]
        d.pop(next(iter(d)))

    def sever_physical_episode_link(v):
        episodes = v["snapshot"]["truth"]["episodes"]
        next(item for item in episodes if item["recurrence_of"])["recurrence_of"] = None

    def substitute_advisory_acquisition(v):
        actual = next(a for a in v["snapshot"]["witness"]["advisory"]["E"]
                      if a["acquired_interval"] is not None and len(a["evidence"]) == 2)
        actual["acquired_interval"] = [tick + 1 for tick in actual["acquired_interval"]]
        changed_flag = actual.pop("changed", None)
        bare = {k: q for k, q in actual.items() if k != "evidence_digest"}
        from .associate import digest as evidence_digest
        actual["evidence_digest"] = evidence_digest(bare)
        if changed_flag is not None:
            actual["changed"] = changed_flag

    return {
        "resealed_physical_episode_link": (mutated(sever_physical_episode_link), None, mismatch),
        "resealed_advisory_acquisition": (mutated(substitute_advisory_acquisition), None, mismatch),
        "resealed_missing_bound_measurement": (
            mutated(lambda v: evidence_record(v)[0].pop(evidence_record(v)[1])), None, mismatch),
        "resealed_acquisition_interval_inner_and_outer": (mutated(inner_reseal), None, mismatch),
        "resealed_issue_window": (mutated(replace_issue), None, mismatch),
        "resealed_missing_transport_packet": (
            mutated(lambda v: pending_batch(v).pop(0)), None, mismatch),
        "resealed_reordered_transport": (
            mutated(lambda v: pending_batch(v).reverse()), None, mismatch),
        "resealed_duplicated_transport": (
            mutated(lambda v: pending_batch(v).append(deepcopy(pending_batch(v)[0]))), None, mismatch),
        "resealed_dedup_history": (mutated(replace_dedup), None, mismatch),
        "resealed_budget": (
            mutated(lambda v: association(v).update(balance=association(v)["balance"]+1)), None, mismatch),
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
    with tempfile.TemporaryDirectory(prefix="orion-relapse-proof-") as temporary:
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
                    ["python", "-m", "orion.relapse.restart", "checkpoint", name, str(hours), str(second)],
                    ["python", "-m", "orion.relapse.restart", "resume", "<checkpoint-path>", pin],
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
            "schema": "orion.relapse.cold-evidence/v1", "simulation_only": True,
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
