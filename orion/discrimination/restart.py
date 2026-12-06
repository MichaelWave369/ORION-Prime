"""Simulation-only cold replay of an integrated discrimination experiment.

The verifier requires a caller-supplied external digest and reconstructs the
checkpoint from the pinned simulator. It does not deserialize authority.
Filesystem experiments assume a trusted single writer on a local filesystem,
not power loss, an authenticated archive or a deployment guarantee.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SCHEMA = "orion.discrimination.integrated-checkpoint/v1"
MAX_BYTES = 32 * 1024 * 1024
MAX_HOURS = 720
SCOPE = "synthetic-discrimination-evidence-only"
INTERRUPTED_EXIT = 79
REFUSED_EXIT = 65


class Refused(ValueError):
    """The checkpoint did not establish recoverable simulation state."""


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Refused("duplicate_object_key")
        result[key] = value
    return result


def _validate_bounds(name, hours, stop):
    if (type(name) is not str or not 0 < len(name) <= 80
            or not all(c.isascii() and (c.isalnum() or c in "-_") for c in name)
            or type(hours) is not int or type(stop) is not int
            or not 0 < stop < hours <= MAX_HOURS):
        raise Refused("scenario_bounds")


def checkpoint(name, hours, stop):
    from . import campaign
    _validate_bounds(name, hours, stop)
    snapshot = campaign.simulate(name, hours, stop_at=stop)
    return canonical({"schema": SCHEMA, "scope": SCOPE, "scenario": name, "hours": hours,
                      "stop": stop, "snapshot": snapshot})


def validate(raw, expected_sha):
    """Verify format, exact digest, and deterministic semantic reconstruction."""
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
    if (type(envelope) is not dict or set(envelope) != {
            "schema", "scope", "scenario", "hours", "stop", "snapshot"
    } or envelope["schema"] != SCHEMA):
        raise Refused("checkpoint_shape")
    if envelope["scope"] != SCOPE:
        raise Refused("scope_mismatch")
    name, hours, stop = envelope["scenario"], envelope["hours"], envelope["stop"]
    _validate_bounds(name, hours, stop)
    try:
        rebuilt = campaign.simulate(name, hours, stop_at=stop)
    except (ValueError, KeyError) as exc:
        raise Refused("unknown_or_invalid_scenario") from exc
    if canonical(envelope["snapshot"]) != canonical(rebuilt):
        raise Refused("integrated_state_mismatch")
    # Use clean reconstructed data, not objects belonging to the original file.
    return rebuilt


def _read(path):
    with path.open("rb") as source:
        return source.read(MAX_BYTES + 1)


def _publish(path, raw):
    with path.with_suffix(".staged").open("xb") as staged:
        staged.write(raw)
        staged.flush()
        os.fsync(staged.fileno())
    os.replace(path.with_suffix(".staged"), path)


def _worker(action, path, name, hours, stop, expected_sha):
    from . import campaign
    if action == "uninterrupted":
        return canonical(campaign.simulate(name, hours))
    if action == "publish":
        raw = checkpoint(name, hours, stop)
        _publish(path, raw)
        return canonical({"sha256": digest(raw), "size": len(raw)})
    snapshot = validate(_read(path), expected_sha)
    if action == "resume":
        return canonical(campaign.resume(snapshot))
    if action == "verify":
        return canonical({"validated": True, "sha256": expected_sha,
                          "external_effects": 0, "current_authority": []})
    if action == "interrupted":
        replacement = checkpoint(name, hours, stop)
        with path.with_suffix(".staged").open("xb") as staged:
            staged.write(replacement[:64])
            staged.flush()
            os.fsync(staged.fileno())
            os._exit(INTERRUPTED_EXIT)
    raise Refused("invalid_worker_operation")


def _child(action, path, name="", hours=0, stop=0, pin=""):
    args = [sys.executable, "-m", "orion.discrimination.restart", "worker", action,
            str(path), name, str(hours), str(stop), pin]
    result = subprocess.run(args, capture_output=True, timeout=120, check=False)
    if result.returncode not in (0, REFUSED_EXIT, INTERRUPTED_EXIT) or result.stderr:
        raise RuntimeError(f"cold worker {action} failed at {result.returncode}: {result.stderr!r}")
    return result.returncode, result.stdout


def _successful(action, path, name="", hours=0, stop=0, pin=""):
    code, raw = _child(action, path, name, hours, stop, pin)
    if code != 0:
        raise RuntimeError(f"cold worker {action} refused: {raw!r}")
    return raw


def _tamper(path, prior, known_sha256):
    pristine = json.loads(prior)
    trace = pristine["snapshot"]["trace"]
    if type(trace) is not list or len(trace) < 3:
        raise RuntimeError("integrated prefix lacks enough ordered trace rows for mutation")

    def manipulated(change):
        candidate = deepcopy(pristine)
        change(candidate)
        return canonical(candidate)

    last = lambda envelope: envelope["snapshot"]["trace"][-1]
    variants = {
        "damaged_checkpoint": (prior[:64], known_sha256, "external_pin_mismatch"),
        "missing_external_pin": (prior, "", "missing_or_invalid_external_pin"),
        "duplicate_json_key": (b'{"schema":null,"schema":null}\n', None, "duplicate_object_key"),
        "re_sealed_scope_expansion": (
            manipulated(lambda v: v.update(scope="synthetic-discrimination-plus-actuation")),
            None, "scope_mismatch"),
        "replayed_historical_authority": (
            manipulated(lambda v: v["snapshot"].update(current_authority=["historical-fixture-grant"])),
            None, "integrated_state_mismatch"),
        "re_sealed_wrong_prefix_boundary": (
            manipulated(lambda v: v.update(stop=v["stop"] - 1)), None, "integrated_state_mismatch"),
        "re_sealed_physical_chain": (
            manipulated(lambda v: v["snapshot"]["chains"].update(physical="0" * 64)),
            None, "integrated_state_mismatch"),
        "re_sealed_witness_graph_chain": (
            manipulated(lambda v: v["snapshot"]["chains"].update(witness_lineage="0" * 64)),
            None, "integrated_state_mismatch"),
        "re_sealed_witness_integrity_chain": (
            manipulated(lambda v: v["snapshot"]["chains"].update(integrity="0" * 64)),
            None, "integrated_state_mismatch"),
        "re_sealed_repeated_row": (
            manipulated(lambda v: v["snapshot"]["trace"].insert(1, trace[0])),
            None, "integrated_state_mismatch"),
        "re_sealed_missing_event": (
            manipulated(lambda v: v["snapshot"]["trace"].pop(1)),
            None, "integrated_state_mismatch"),
        "re_sealed_reordered_events": (
            manipulated(lambda v: v["snapshot"]["trace"].reverse()),
            None, "integrated_state_mismatch"),
        "re_sealed_conflicting_incident_history": (
            manipulated(lambda v: last(v)["incidents"][0].update(state="VERIFIED_SIMULATED_RECOVERY")),
            None, "integrated_state_mismatch"),
    }
    variants.update(witness_mutations(manipulated, last))
    variants.update(discrimination_mutations(manipulated, last))
    outcomes = {}
    for name, (raw, pin, expected) in sorted(variants.items()):
        variant = path.with_name(name + ".json")
        variant.write_bytes(raw)
        candidate_pin = digest(raw) if pin is None else pin
        status, output = _child("resume", variant, pin=candidate_pin)
        reason = json.loads(output).get("reason")
        outcomes[name] = {
            "exit_code": status, "reason": reason, "expected_reason": expected,
            "passed": status == REFUSED_EXIT and reason == expected,
            "original_bytes_retained_during_test": variant.read_bytes() == raw,
            "external_sha256": candidate_pin or None, "candidate_sha256": digest(raw),
            "re_sealed": pin is None,
            "frame_and_checkpoint_re_sealed": name in {
                "re_sealed_provenance", "re_sealed_transport_sequence",
                "re_sealed_graph_projection", "re_sealed_expired_evidence",
            },
            "current_authority": [], "external_effects": 0,
        }
    return outcomes


def witness_mutations(manipulated, last):
    from orion.witness.lineage import seal

    reason = "integrated_state_mismatch"

    def modify_frame(v, change):
        frames = last(v)["observed"]["frames"]
        frame = frames["thermal"]
        change(frame)
        frames["thermal"] = seal(frame)

    def replace_graph(frame):
        nodes = frame["nodes"]
        previous = nodes[-1]["parents"]
        nodes[-1]["parents"] = [] if previous else [nodes[0]["id"]]

    def replace_provenance(frame):
        witness = frame["witnesses"][0]
        # Alternate existing source, not a malformed or unknown node ID.
        witness["source"] = next(
            n["id"] for n in frame["nodes"] if n["id"] != witness["source"]
        )

    return {
        "re_sealed_provenance": (
            manipulated(lambda v: modify_frame(v, replace_provenance)), None, reason),
        "re_sealed_transport_sequence": (
            manipulated(lambda v: modify_frame(v, lambda f: f.update(sequence=f["sequence"]-1))),
            None, reason),
        "re_sealed_independence": (
            manipulated(lambda v: last(v)["lineage"]["thermal"].update(independent_count=9)),
            None, reason),
        "re_sealed_graph_projection": (
            manipulated(lambda v: modify_frame(v, replace_graph)), None, reason),
        "re_sealed_expired_evidence": (
            manipulated(lambda v: modify_frame(v, lambda f: f.update(observed_tick=last(v)["tick"]-10))),
            None, reason),
    }

def discrimination_mutations(manipulated, last):
    mismatch = "integrated_state_mismatch"

    def reference(v):
        refs = last(v)["observed"]["references"]["thermal"]
        return next(iter(refs.values())) if type(refs) is dict else refs[0]

    def change_value(v):
        row = reference(v)
        row["value"] += 0.25

    def expired_reference(v):
        row = reference(v)
        row["observed_tick"] = 0

    def change_selection(v):
        last(v)["selection"]["thermal"]["chosen"] = "thermal"

    def mask(v):
        last(v)["observed"]["references"]["thermal"] = {}

    def ablation_projection(v):
        summary = last(v)["selection_arms"]["no_reference"]
        next(a for a in summary if a["family"] == "thermal").update(chosen="thermal", cost=2)

    return {
        "re_sealed_ablated_selection": (manipulated(ablation_projection), None, mismatch),
        "re_sealed_selection_chain": (
            manipulated(lambda v: v["snapshot"]["chains"].update(observation_selection="0"*64)),
            None, mismatch),
        "re_sealed_observation_mask": (manipulated(mask), None, mismatch),
        "re_sealed_reference_value": (manipulated(change_value), None, mismatch),
        "re_sealed_reference_timing": (manipulated(expired_reference), None, mismatch),
        "re_sealed_selection_substitution": (manipulated(change_selection), None, mismatch),
    }


CASE_BOUNDARIES = {
    "topology_changed": ("held_boundary", 72, 18),
    "reference_unavailable": ("held_boundary", 72, 22),
    "integrity_invalid": ("held_boundary", 72, 31),
    "guardian_loss": ("held_boundary", 72, 28),
    "brief_physical_relapse": ("held_boundary", 72, 44),
    "observational_ambiguity": ("held_boundary", 72, 16),
    "reference_mask_comparison": ("held_boundary", 72, 13),
}


def _case_witness(row):
    thermal = next(i for i in row["incidents"] if i["family"] == "thermal")
    selection = row["selection"]["thermal"]
    arms = {
        name: next(a for a in rows if a["family"] == "thermal")
        for name, rows in row["selection_arms"].items()
    }
    return {
        "tick": row["tick"],
        "guardian": row["guardian"],
        "thermal": {key: thermal[key] for key in (
            "state", "healthy_streak", "abstain", "failures", "snapshot_sha256",
            "invalidated", "evidence_loss", "explicit_physical_negative") if key in thermal},
        "lineage": {family: {key: result[key] for key in
                    ("state", "eligible", "independent_count", "failures")
                    } for family, result in row["lineage"].items()},
        "observed_quality": row["observed"].get("quality"),
        "selection": {key: selection[key] for key in
                      ("chosen", "status", "cost", "hypotheses", "selection_reason",
                       "verified_reference_count", "execution_authority") if key in selection},
        "selection_arms": {
            name: {key: a[key] for key in
                   ("chosen", "status", "cost", "resolved_from_reference", "execution_authority")}
            for name, a in arms.items()
        },
        "reference_status": {
            name: item["status"] for name, item in row["observed"]["references"]["thermal"].items()
        },
        "recovery": row["recovery"],
        "truth": row["truth"],
    }


def _boundary_observed(label, evidence, previous):
    fixture = evidence["truth"]["corruption_fixture"]
    reference_fixture = evidence["truth"]["reference_fixture"]
    if label == "topology_changed":
        return "lineage_change" in fixture and not evidence["lineage"]["thermal"]["eligible"]
    if label == "reference_unavailable":
        return ("missing" in reference_fixture
                and evidence["reference_status"]["thermal"] == "missing"
                and evidence["selection"]["chosen"] is None)
    if label == "integrity_invalid":
        return ("provenance" in reference_fixture
                and evidence["reference_status"]["alternate_principle"] == "unbound"
                and evidence["selection"]["chosen"] is None)
    if label == "guardian_loss":
        return evidence["guardian"] == "unavailable_no_admission" and not evidence["recovery"]["verified"]
    if label == "brief_physical_relapse":
        return ("thermal" in evidence["truth"]["brief_relapse"]
                and "thermal" in evidence["truth"]["true_relapse"]
                and evidence["thermal"]["state"] == "COMPETING_HYPOTHESES"
                and "thermal" not in evidence["recovery"]["relapse"])
    if label == "observational_ambiguity":
        return (len(evidence["selection"].get("hypotheses", ())) > 1
                and evidence["thermal"]["state"] == "COMPETING_HYPOTHESES")
    if label == "reference_mask_comparison":
        full = evidence["selection_arms"]["candidates"]
        masked = evidence["selection_arms"]["no_reference"]
        return (full["chosen"] is not None and full["cost"] > 0
                and masked["chosen"] is None and masked["cost"] == 0
                and full["execution_authority"] is False and masked["execution_authority"] is False)
    return False


def demonstrate():
    """Produce a stable machine-readable record from actual cold processes."""
    with tempfile.TemporaryDirectory(prefix="orion-integrated-discrimination-") as work:
        root = Path(work)
        comparisons, uninterrupted = {}, {}
        launches = 0
        for label, (name, hours, stop) in CASE_BOUNDARIES.items():
            key = (name, hours)
            path = root / (label + ".checkpoint.json")
            if key not in uninterrupted:
                uninterrupted[key] = _successful("uninterrupted", path, name, hours)
                launches += 1
            normal = uninterrupted[key]
            receipt = json.loads(_successful("publish", path, name, hours, stop))
            prior = path.read_bytes()
            pin = digest(prior)
            if receipt != {"sha256": pin, "size": len(prior)}:
                raise RuntimeError("producer receipt does not bind to published checkpoint")
            resumed = _successful("resume", path, pin=pin)
            launches += 2
            prefix = json.loads(prior)["snapshot"]
            restored_snapshot = json.loads(resumed)
            for snapshot in (prefix, restored_snapshot):
                if (snapshot["current_authority"] != [] or
                        snapshot["unauthorized_effects"] != 0 or
                        snapshot["state"]["execution_authority"] is not False):
                    raise RuntimeError("unexpected authority or effects in simulation checkpoint")
            boundary = _case_witness(prefix["trace"][-1])
            previous = _case_witness(prefix["trace"][-2])
            observed = _boundary_observed(label, boundary, previous)
            comparison = {
                "scenario": name, "hours": hours, "stop_at": stop,
                "checkpoint_sha256": pin, "checkpoint_bytes": len(prior),
                "checkpoint_chains": prefix["chains"],
                "boundary_evidence": boundary,
                "previous_boundary_evidence": previous,
                "planned_boundary_observed": observed,
                "resulting_chains": restored_snapshot["chains"],
                "resumed_sha256": digest(resumed), "uninterrupted_sha256": digest(normal),
                "same_bytes_as_uninterrupted": resumed == normal,
                "prior_checkpoint_unchanged": path.read_bytes() == prior,
                "resumed_in_new_process": True,
                "reproduction": {
                    "emit_checkpoint_to_stdout": [
                        "python", "-m", "orion.discrimination.restart", "checkpoint",
                        name, str(hours), str(stop),
                    ],
                    "resume_pinned_checkpoint_to_stdout": [
                        "python", "-m", "orion.discrimination.restart", "resume",
                        "<checkpoint-file>", pin,
                    ],
                },
            }
            if label == next(iter(CASE_BOUNDARIES)):
                # Disrupt a separately launched writer replacing the already
                # verified checkpoint, then observe which file recovery uses.
                exit_code, _ = _child("interrupted", path, name, hours, stop + 1, pin)
                staged = path.with_suffix(".staged")
                staged_bytes = staged.read_bytes()
                again = _successful("resume", path, pin=pin)
                exported = path.with_name("independent-export.json")
                exported.write_bytes(prior)
                imported = _successful("resume", exported, pin=pin)
                launches += 3
                comparison["interruption"] = {
                    "writer_exit_code": exit_code,
                    "staged_bytes": len(staged_bytes),
                    "staged_sha256": digest(staged_bytes),
                    "canonical_checkpoint_unchanged": path.read_bytes() == prior,
                    "pending_file_preserved_through_recovery": staged.read_bytes() == staged_bytes,
                    "resumed_matches_uninterrupted": again == normal,
                    "export_import_matches_uninterrupted": imported == normal,
                }
                comparison["refusals"] = _tamper(path, prior, pin)
                launches += len(comparison["refusals"])
            comparisons[label] = comparison
    return {
        "schema": "orion.discrimination.cold-observation-evidence/v1",
        "simulation_only": True, "scope": SCOPE, "independent_child_processes": launches,
        "recovery_method": "replay and verify the retained observation-selection, witness, physical, incident, recovery and raw alarm state, then continue with the reconstructed simulator",
        "comparisons": comparisons,
        "all_cold_runs_match": all(c["same_bytes_as_uninterrupted"]
                                    and c["prior_checkpoint_unchanged"] for c in comparisons.values()),
        "all_planned_boundaries_observed": all(
            c["planned_boundary_observed"] for c in comparisons.values()
        ),
        "all_tamper_cases_refused": all(
            c["passed"] for c in comparisons[next(iter(CASE_BOUNDARIES))]["refusals"].values()
        ),
        "current_authority": [],
        "external_effects": 0,
        "limits": [
            "reconstruction is not O(1) deserialization",
            "no executable authorizations exist; no historical permissions reactivated",
            "bounded synthetic fixtures; no actual Guardian transport or effectors",
            "one trusted writer, local temporary storage, file fsync before rename",
            "not a power-loss, hostile-host, signature, or physical recovery guarantee",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("demonstrate")
    emit = sub.add_parser("checkpoint", help="emit exact integrated checkpoint to stdout")
    emit.add_argument("name")
    emit.add_argument("hours", type=int)
    emit.add_argument("stop", type=int)
    resume = sub.add_parser("resume", help="verify externally pinned checkpoint, emit result")
    resume.add_argument("path", type=Path)
    resume.add_argument("sha256")
    worker = sub.add_parser("worker", help=argparse.SUPPRESS)
    worker.add_argument("action")
    worker.add_argument("path", type=Path)
    worker.add_argument("name")
    worker.add_argument("hours", type=int)
    worker.add_argument("stop", type=int)
    worker.add_argument("sha256")
    args = parser.parse_args(argv)
    if args.mode == "demonstrate":
        sys.stdout.buffer.write(canonical(demonstrate()))
        return 0
    try:
        if args.mode == "checkpoint":
            try:
                raw = checkpoint(args.name, args.hours, args.stop)
            except ValueError as exc:
                if isinstance(exc, Refused):
                    raise
                raise Refused("unknown_or_invalid_scenario") from exc
            sys.stdout.buffer.write(raw)
            return 0
        if args.mode == "resume":
            sys.stdout.buffer.write(_worker("resume", args.path, "", 0, 0, args.sha256))
            return 0
        sys.stdout.buffer.write(_worker(args.action, args.path, args.name, args.hours,
                                       args.stop, args.sha256))
        return 0
    except Refused as exc:
        sys.stdout.buffer.write(canonical({"refused": True, "reason": str(exc)}))
        return REFUSED_EXIT
    except OSError:
        sys.stdout.buffer.write(canonical({"refused": True, "reason": "checkpoint_io"}))
        return REFUSED_EXIT


if __name__ == "__main__":
    raise SystemExit(main())
