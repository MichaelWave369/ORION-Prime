"""Simulation-only incident journal and cold-recovery evidence.

The save boundary is one trusted writer on a local filesystem. A pinned SHA-256
and semantic reconstruction guard accidental or adversarial fixture changes;
they are not signatures, proof of durable writes after power loss, or authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SCHEMA = "orion.assurance.restart/v1"
MAX_BYTES = 1 << 20
MAX_EVENTS = 256
ZERO = "0" * 64
SESSION = "first-assurance-simulation"


class InvalidJournal(ValueError):
    """The journal must not be used for recovery."""


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False, ensure_ascii=True) + "\n").encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _reject_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidJournal("duplicate_key")
        obj[key] = value
    return obj


def _event(seq, tick, kind, incident="", receipt="", expiry=0):
    return dict(seq=seq, tick=tick, kind=kind, incident=incident, receipt=receipt,
                expiry=expiry)


def _replay(events):
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise InvalidJournal("event_budget")
    incidents, receipts = {}, {}
    guardian = True
    prior_tick = 0
    for index, e in enumerate(events, 1):
        if type(e) is not dict or set(e) != {
            "seq", "tick", "kind", "incident", "receipt", "expiry"
        }:
            raise InvalidJournal("event_shape")
        if type(e["seq"]) is not int or e["seq"] != index:
            raise InvalidJournal("sequence")
        tick, expiry = e["tick"], e["expiry"]
        if (type(tick) is not int or not prior_tick <= tick <= 1_000_000
                or type(expiry) is not int or not 0 <= expiry <= 1_000_000):
            raise InvalidJournal("event_clock")
        prior_tick = tick
        kind, name, receipt = e["kind"], e["incident"], e["receipt"]
        if any(type(s) is not str or len(s) > 48 or not s.isascii()
               for s in (kind, name, receipt)):
            raise InvalidJournal("event_identity")
        if kind in {"guardian_lost", "guardian_restored"}:
            target = kind == "guardian_restored"
            if name or receipt or expiry or guardian is target:
                raise InvalidJournal("guardian_transition")
            guardian = target
            if not guardian:
                for current in incidents.values():
                    if current["state"] == "RECOVERING":
                        current["verified_ticks"] = 0
        elif kind in {"historical_grant", "historical_consume"}:
            if name or not receipt:
                raise InvalidJournal("receipt_shape")
            if kind == "historical_grant":
                if not guardian or receipt in receipts or expiry <= tick:
                    raise InvalidJournal("historical_grant")
                receipts[receipt] = [expiry, False]
            else:
                if (not guardian or expiry or receipt not in receipts
                        or receipts[receipt][1] or receipts[receipt][0] <= tick):
                    raise InvalidJournal("historical_consume")
                receipts[receipt][1] = True
        elif kind in {"fault", "partial_recovery", "fresh_healthy", "verified_recovery"}:
            if not name or receipt or expiry:
                raise InvalidJournal("incident_shape")
            current = incidents.get(name)
            if kind == "fault":
                if current and current["state"] == "ACTIVE":
                    raise InvalidJournal("duplicate_active_fault")
                incidents[name] = {"state": "ACTIVE", "last_tick": tick,
                                   "verified_ticks": 0}
                # The fixture requires a quiet soak across all tracked incidents.
                for n, other in incidents.items():
                    if n != name and other["state"] == "RECOVERING":
                        other.update(state="ACTIVE", last_tick=tick, verified_ticks=0)
                continue
            if current is None or current["last_tick"] >= tick:
                raise InvalidJournal("incident_order")
            if kind == "partial_recovery":
                if current["state"] != "ACTIVE":
                    raise InvalidJournal("incident_transition")
                current.update(state="RECOVERING", verified_ticks=0)
            elif kind == "fresh_healthy":
                if (not guardian or current["state"] != "RECOVERING"
                        or any(o["state"] == "ACTIVE" for o in incidents.values())):
                    raise InvalidJournal("missing_recovery_evidence")
                current["verified_ticks"] = (
                    current["verified_ticks"] + 1 if tick == current["last_tick"] + 1 else 1
                )
            else:
                if (not guardian or current["state"] != "RECOVERING"
                        or current["verified_ticks"] < 2
                        or tick != current["last_tick"] + 1
                        or any(o["state"] == "ACTIVE" for o in incidents.values())):
                    raise InvalidJournal("premature_recovery")
                current["state"] = "VERIFIED_RECOVERY"
            current["last_tick"] = tick
        else:
            raise InvalidJournal("unknown_event")
    return dict(incidents=incidents, guardian_observed=guardian,
                archived_receipts={key: ("CONSUMED" if consumed else
                                        "EXPIRED" if expiration <= prior_tick else
                                        "HISTORICAL_INERT")
                                   for key, (expiration, consumed) in receipts.items()},
                current_authority=[], external_effects=0)


def _chain(events):
    head = ZERO
    for event in events:
        head = digest(canonical({"previous": head, "event": event}))
    return head


def seal(events):
    state = _replay(events)
    return _seal_unchecked(events, state)


def _seal_unchecked(events, state):
    return canonical(dict(schema=SCHEMA, session=SESSION, events=events,
                          state=state, chain_head=_chain(events)))


def validate(raw, expected_sha):
    if len(raw) > MAX_BYTES:
        raise InvalidJournal("byte_budget")
    if digest(raw) != expected_sha:
        raise InvalidJournal("external_pin_mismatch")
    try:
        envelope = json.loads(raw, object_pairs_hook=_reject_duplicates)
        if canonical(envelope) != raw:
            raise InvalidJournal("noncanonical")
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise InvalidJournal("serialization") from exc
    except ValueError as exc:
        if isinstance(exc, InvalidJournal):
            raise
        raise InvalidJournal("serialization") from exc
    if (type(envelope) is not dict or set(envelope) != {
        "schema", "session", "events", "state", "chain_head"
    } or envelope["schema"] != SCHEMA or envelope["session"] != SESSION):
        raise InvalidJournal("envelope")
    events = envelope["events"]
    state = _replay(events)
    if envelope["chain_head"] != _chain(events):
        raise InvalidJournal("chain")
    if canonical(envelope["state"]) != canonical(state):
        raise InvalidJournal("state_reconstruction_mismatch")
    return events, state


_PREFIX = [
    _event(1, 1, "fault", "cooling"),
    _event(2, 2, "historical_grant", receipt="old-used", expiry=6),
    _event(3, 3, "historical_consume", receipt="old-used"),
    _event(4, 4, "historical_grant", receipt="old-unused", expiry=7),
    _event(5, 5, "partial_recovery", "cooling"),
    _event(6, 6, "fresh_healthy", "cooling"),
    _event(7, 7, "guardian_lost"),
    _event(8, 8, "fault", "power"),
]
_SUFFIX = [
    _event(9, 9, "guardian_restored"),
    _event(10, 10, "partial_recovery", "cooling"),
    _event(11, 11, "partial_recovery", "power"),
    _event(12, 12, "fresh_healthy", "cooling"),
    _event(13, 12, "fresh_healthy", "power"),
    _event(14, 13, "fresh_healthy", "cooling"),
    _event(15, 13, "fresh_healthy", "power"),
    _event(16, 14, "verified_recovery", "cooling"),
    _event(17, 14, "verified_recovery", "power"),
]


def _worker(action, path, pin):
    if action == "baseline":
        return seal(_PREFIX + _SUFFIX)
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    events, state = validate(raw, pin)
    if action == "verify":
        return canonical(state)
    if action == "resume":
        if events != _PREFIX:
            raise InvalidJournal("unexpected_resume_prefix")
        return seal(events + _SUFFIX)
    if action == "interrupted-writer":
        if events != _PREFIX:
            raise InvalidJournal("unexpected_resume_prefix")
        with path.with_suffix(".pending").open("xb") as f:
            f.write(seal(events + _SUFFIX)[:64])
            f.flush()
            os.fsync(f.fileno())
            os._exit(79)
    raise InvalidJournal("unknown_worker_action")


def demonstrate():
    """Run independent child processes and return a deterministic audit record."""
    def child(action, path, pin=""):
        result = subprocess.run(
            [sys.executable, "-m", "orion.assurance.restart", "worker", action,
             str(path), pin], capture_output=True, timeout=30, check=False,
        )
        if result.returncode not in (0, 65, 79) or result.stderr:
            raise RuntimeError(f"cold worker failed: {result.returncode} {result.stderr!r}")
        return result.returncode, result.stdout

    with tempfile.TemporaryDirectory(prefix="orion-assurance-") as temp:
        directory = Path(temp)
        path = directory / "checkpoint.json"
        original = seal(_PREFIX)
        pin = digest(original)
        path.write_bytes(original)
        interrupted, _ = child("interrupted-writer", path, pin)
        pending = path.with_suffix(".pending")
        pending_bytes = pending.read_bytes()
        old_intact = path.read_bytes() == original
        code, run = child("baseline", path)
        resume_a, first = child("resume", path, pin)
        resume_b, second = child("resume", path, pin)
        if code or resume_a or resume_b:
            raise RuntimeError("normal cold recovery failed")
        restored = directory / "exported.json"
        restored.write_bytes(original)
        import_code, imported = child("resume", restored, pin)
        if import_code:
            raise RuntimeError("export cold recovery failed")
        prefix_state = _replay(_PREFIX)
        invalid = {
            "damaged_storage": (original[:50], pin, "external_pin_mismatch"),
            "duplicate_event": (_seal_unchecked(_PREFIX + [_PREFIX[-1]], prefix_state),
                                None, "sequence"),
            "out_of_order": (_seal_unchecked(_PREFIX + [_event(9, 6, "guardian_restored")],
                                             prefix_state), None, "event_clock"),
            "conflicting_history": (_seal_unchecked(_PREFIX + [_event(9, 9, "fault", "power")],
                                                    prefix_state), None, "duplicate_active_fault"),
            "stale_approval_replay": (_seal_unchecked(
                _PREFIX + [_SUFFIX[0], _event(10, 10, "historical_consume", receipt="old-unused")],
                prefix_state), None, "historical_consume"),
            "consumed_approval_replay": (_seal_unchecked(
                _PREFIX + [_SUFFIX[0], _event(10, 10, "historical_consume", receipt="old-used")],
                prefix_state), None, "historical_consume"),
            "missing_guardian": (_seal_unchecked(_PREFIX[:7] + [
                _event(8, 8, "fresh_healthy", "cooling")], _replay(_PREFIX[:7])),
                None, "missing_recovery_evidence"),
            "premature_recovery": (_seal_unchecked(_PREFIX + _SUFFIX[:3] + [
                _event(12, 12, "verified_recovery", "cooling")], prefix_state),
                None, "premature_recovery"),
            "re_sealed_authority": (_seal_unchecked(
                _PREFIX, {**prefix_state, "current_authority": ["old-used"]}),
                None, "state_reconstruction_mismatch"),
        }
        refusals = {}
        for name, (raw, external, expected) in sorted(invalid.items()):
            fixture = directory / (name + ".json")
            fixture.write_bytes(raw)
            rc, reply = child("verify", fixture, external or digest(raw))
            result = json.loads(reply)
            refusals[name] = dict(exit_code=rc, reason=result.get("reason"),
                                  expected_reason=expected,
                                  passed=rc == 65 and result.get("reason") == expected,
                                  fixture_sha256=digest(raw),
                                  expected_sha256=external or digest(raw),
                                  pin_recomputed=external is None,
                                  fixture_ascii=raw.decode("ascii"),
                                  original_preserved=fixture.read_bytes() == raw)
        _, final_state = validate(run, digest(run))
        return dict(schema=SCHEMA, simulation_only=True,
                    fixture_scope="synthetic incident journal; no actual authority or plant effects",
                    separate_child_processes=5 + len(invalid),
                    interrupted_writer_exit=interrupted,
                    staged_bytes=len(pending_bytes),
                    staged_sha256=digest(pending_bytes),
                    prior_checkpoint_unchanged=old_intact,
                    prior_checkpoint_sha256=pin,
                    prior_journal=json.loads(original),
                    cold_resume_matches_uninterrupted=first == run and second == run,
                    export_import_matches_uninterrupted=imported == run,
                    uninterrupted_sha256=digest(run),
                    uninterrupted_journal=json.loads(run),
                    uninterrupted_chain_head=_chain(_PREFIX + _SUFFIX),
                    interrupted_prefix_state=prefix_state,
                    second_fault_reset_recovery=prefix_state["incidents"]["cooling"]["state"] == "ACTIVE",
                    final_state=final_state, refusals=refusals,
                    pending_is_not_recovery_source=(pending.exists() and old_intact
                                                     and first == run and second == run),
                    unrecoverable_policy="stop; retain original evidence; use only separately verified checkpoint",
                    limits=["trusted single writer", "local temporary filesystem",
                            "not a power-loss/durable storage test", "not a production authorization test",
                            "Guardian state is a synthetic recorded observation"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("demonstrate")
    worker = sub.add_parser("worker", help=argparse.SUPPRESS)
    worker.add_argument("action")
    worker.add_argument("path", type=Path)
    worker.add_argument("pin")
    args = parser.parse_args(argv)
    if args.mode == "demonstrate":
        sys.stdout.buffer.write(canonical(demonstrate()))
        return 0
    try:
        sys.stdout.buffer.write(_worker(args.action, args.path, args.pin))
        return 0
    except InvalidJournal as exc:
        sys.stdout.buffer.write(canonical(dict(refused=True, reason=str(exc))))
        return 65
    except OSError:
        sys.stdout.buffer.write(canonical(dict(refused=True, reason="checkpoint_io")))
        return 65


if __name__ == "__main__":
    raise SystemExit(main())
