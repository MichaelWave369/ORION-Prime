"""Atomic, bounded research checkpoint transport; never restores authority.

Single-writer scratch storage. Checkpoints contain inert simulation evidence.
Names and limits are explicit; a correct checksum alone is not authentication,
a version check, a proof of correct simulation, or a grant.
"""
from argparse import ArgumentParser
import errno
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory, mkstemp

SCHEMA = "orion.crisis.checkpoint.v1"
ENVELOPE = "orion.crisis.checkpoint-envelope.v1"
MAX_BYTES = 4 * 1024 * 1024
MAX_TICK = 8856
MAX_EVENTS = 20_000
MAX_NODES = 250_000
MAX_ATTEMPTS = 3
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}")
HEX = re.compile(r"[0-9a-f]{64}")
TRANSIENT = {errno.EINTR, errno.EAGAIN, errno.EBUSY}


def canonical(value):
    encoder = json.JSONEncoder(ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    pieces = []
    length = 1  # final LF
    for chunk in encoder.iterencode(value):
        length += len(chunk)
        if length > MAX_BYTES:
            raise ValueError("checkpoint exceeds size limit")
        pieces.append(chunk)
    return ("".join(pieces) + "\n").encode("ascii")


def digest(raw):
    return sha256(raw).hexdigest()


def _token(value):
    return type(value) is str and bool(TOKEN.fullmatch(value))


def _tick(value, ceiling=MAX_TICK):
    return type(value) is int and 0 <= value <= ceiling


def _safe_data(value, depth=0, remaining=None):
    if remaining is None:
        remaining = [MAX_NODES]
    remaining[0] -= 1
    if remaining[0] < 0:
        raise ValueError("checkpoint data exceeds node limit")
    if depth > 24:
        raise ValueError("checkpoint data too deeply nested")
    if type(value) in (bool, type(None)):
        return
    if type(value) in (float, int):
        if abs(value) > 10**16 or not isfinite(value):
            raise ValueError("invalid checkpoint number")
        return
    if type(value) is str:
        if len(value) > 4096:
            raise ValueError("checkpoint string too long")
        return
    if type(value) is list:
        if len(value) > MAX_EVENTS:
            raise ValueError("checkpoint list too long")
        for item in value:
            _safe_data(item, depth + 1, remaining)
        return
    if type(value) is not dict or len(value) > 256:
        raise ValueError("invalid checkpoint object")
    for key, item in value.items():
        if type(key) is not str or not 0 < len(key) <= 128:
            raise ValueError("invalid checkpoint key")
        if key in ("authority", "execution_authority") and not (
                item is False or item is None or (type(item) is str and item == "none")):
            raise ValueError("checkpoint may not contain authority")
        if key in ("grant", "active_grants", "active_approvals", "fixture_grant") and item is not None:
            raise ValueError("checkpoint may not contain executable grants")
        if key in ("applied", "effect_applied", "simulated_effect_applied", "effects_applied") and (
                type(item) not in (bool, int) or item != 0):
            raise ValueError("checkpoint may not record applied effects")
        _safe_data(item, depth + 1, remaining)


def validate(payload):
    required = {"schema", "mission", "tick", "fault_history", "decision_history", "fixture_approvals", "authority"}
    if (type(payload) is not dict or not required <= set(payload) <= required | {"state"} or
            payload["schema"] != SCHEMA or payload["authority"] != "none" or
            not _token(payload["mission"]) or not _tick(payload["tick"])):
        raise ValueError("checkpoint schema, mission, tick or authority invalid")
    if "state" in payload and type(payload["state"]) is not dict:
        raise ValueError("checkpoint state must be an object")
    _safe_data(payload)
    seen = set()
    for field in ("fault_history", "decision_history"):
        history = payload[field]
        if type(history) is not list or len(history) > MAX_EVENTS:
            raise ValueError("invalid history bound")
        last = -1
        for row in history:
            if (type(row) is not dict or not {"event_id", "tick"} <= set(row) or
                not _token(row["event_id"]) or not _tick(row["tick"], payload["tick"]) or row["tick"] < last):
                raise ValueError("invalid or out-of-order history row")
            if row["event_id"] in seen:
                raise ValueError("duplicate event identifier")
            seen.add(row["event_id"])
            last = row["tick"]
    approvals = payload["fixture_approvals"]
    if type(approvals) is not list or len(approvals) > MAX_EVENTS:
        raise ValueError("invalid fixture history")
    ids = set()
    for row in approvals:
        if (type(row) is not dict or set(row) != {"id", "status", "expires_tick"} or
                not _token(row["id"]) or not _tick(row["expires_tick"]) or
                row["status"] not in ("consumed", "expired") or
                (row["status"] == "expired" and row["expires_tick"] >= payload["tick"])):
            raise ValueError("live or malformed fixture approval is not restorable")
        if row["id"] in ids:
            raise ValueError("duplicate fixture approval identifier")
        ids.add(row["id"])
    return payload


def encode(payload):
    validate(payload)
    raw = canonical({"schema": ENVELOPE, "payload": payload, "payload_sha256": digest(canonical(payload))})
    if len(raw) > MAX_BYTES:
        raise ValueError("checkpoint exceeds size limit")
    return raw


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def _bad_constant(_value):
    raise ValueError("nonfinite JSON")


def decode(raw, expected_sha256=None):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("checkpoint exceeds size limit or is empty")
    if expected_sha256 is not None and (type(expected_sha256) is not str or
            HEX.fullmatch(expected_sha256) is None or digest(raw) != expected_sha256):
        raise ValueError("checkpoint does not match caller pin")
    try:
        packet = json.loads(raw.decode("ascii"), object_pairs_hook=_unique, parse_constant=_bad_constant)
        if (type(packet) is not dict or set(packet) != {"schema","payload","payload_sha256"} or
                packet["schema"] != ENVELOPE):
            raise ValueError("unsupported checkpoint envelope")
        payload = validate(packet["payload"])
        if packet["payload_sha256"] != digest(canonical(payload)) or raw != encode(payload):
            raise ValueError("checkpoint checksum or canonical encoding mismatch")
        return payload
    except (TypeError, RecursionError, UnicodeDecodeError) as e:
        raise ValueError("malformed checkpoint") from e


def load(path, expected_sha256=None):
    with open(path, "rb") as stream:
        return decode(stream.read(MAX_BYTES + 1), expected_sha256)


def _retry(function):
    for attempt in range(MAX_ATTEMPTS):
        try:
            return function()
        except OSError as exc:
            if exc.errno not in TRANSIENT or attempt + 1 == MAX_ATTEMPTS:
                raise


def _sync_parent(path):
    # Same-directory rename is atomic on supported local filesystem paths.
    # Directory fsync is best effort and is not a power-loss guarantee.
    if os.name != "posix":
        return
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        os.fsync(fd)
    except OSError:
        pass
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def save(path, payload, *, _before_replace=None):
    """Persist with same-directory atomic replacement; returns exact byte SHA.

    Precondition: a single trusted writer owns the scratch destination.
    Crash after fsync but before replacement leaves the old checkpoint intact
    and can leave an inert .pending file. load() never reads staging files.
    """
    raw = encode(payload)
    path = Path(path)
    fd, stage = mkstemp(prefix=f".{path.name}.", suffix=".pending", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            _retry(lambda: os.fsync(stream.fileno()))
        if _before_replace is not None:
            _before_replace()
        _retry(lambda: os.replace(stage, path))
        _sync_parent(path.parent)
        return digest(raw)
    finally:
        try:
            os.unlink(stage)
        except FileNotFoundError:
            pass


def _initial():
    return dict(schema=SCHEMA, mission="checkpoint_rehearsal", tick=0, state={"inventory":1000},
                fault_history=[],decision_history=[],fixture_approvals=[],authority="none")


def _progress(payload, target):
    """Deterministic arithmetic fixture; not the authoritative plant."""
    validate(payload)
    if not _tick(target, 100) or target < payload["tick"]:
        raise ValueError("invalid continuation target")
    # Fixture evidence emits no actions and never consults approvals for permission.
    for i in range(payload["tick"]+1, target+1):
        fault = i in (7, 8, 19, 20)
        payload["tick"] = i
        payload["state"]["inventory"] -= 3 if fault else 1
        if fault:
            payload["fault_history"].append(dict(event_id=f"fault:{i}", tick=i, fact="synthetic_loss"))
            payload["decision_history"].append(dict(event_id=f"decision:{i}", tick=i,
                                                    outcome="observe_only", simulated_effect_applied=False))
        if i == 8:
            payload["fixture_approvals"].append(dict(id="already-consumed",status="consumed",expires_tick=8))
        if i == 11:
            payload["fixture_approvals"].append(dict(id="already-expired",status="expired",expires_tick=10))
    return validate(payload)


def _worker(path, receipt, target, expected, crash):
    payload = _initial() if expected is None else load(path,expected)
    next_payload = _progress(payload,target)
    witness = save(path,next_payload, _before_replace=(lambda: os._exit(79)) if crash else None)
    # Process IDs are ephemeral witnesses. Do not place them in deterministic campaign evidence.
    with open(receipt, "xb") as stream:
        stream.write(canonical(dict(pid=os.getpid(),sha256=witness,tick=target,authority="none")))


def demonstrate():
    """Exercise a real process exit between fsync and replace, plus cold resume."""
    with TemporaryDirectory(prefix="orion-crisis-rehearsal-") as root:
        root = Path(root)
        def spawn(label,path,target,expected=None,crash=False):
            receipt=root/f"{label}.receipt"
            command=[sys.executable,"-m","orion.crisis.checkpoint","worker",str(path),str(receipt),str(target)]
            if expected:
                command.extend(("--expected-sha256",expected))
            if crash:
                command.append("--crash")
            result=subprocess.run(command,capture_output=True,check=False,timeout=20)
            if crash:
                if result.returncode!=79 or receipt.exists():
                    raise RuntimeError("interrupted writer did not exit at intended stage")
                return {"exit":result.returncode,"receipt_created":False}
            if result.returncode:
                raise RuntimeError(f"checkpoint worker refused: {result.stderr[:512]!r}")
            return json.loads(receipt.read_bytes())
        path=root/"resumed.json"
        a=spawn("initial",path,12)
        before=path.read_bytes()
        fault=spawn("interrupted",path,16,a["sha256"],crash=True)
        pending=sorted(root.glob(".resumed.json.*.pending"))
        old_retained=(path.read_bytes()==before and len(pending)==1 and load(path,a["sha256"])["tick"]==12)
        b=spawn("resumed",path,24,a["sha256"])
        resume=path.read_bytes()
        direct_path=root/"continuous.json"
        d=spawn("continuous",direct_path,24)
        final=load(path,b["sha256"])
        return dict(schema="orion.crisis.checkpoint-rehearsal.v1", authority="none", effects_applied=0,
                    old_checkpoint_retained=old_retained,staging_ignored=old_retained, interruption=fault,
                    process_witnesses={"initial":a,"resumed":b,"continuous":d},
                    independent_pids=len({a["pid"],b["pid"],d["pid"]})==3,
                    byte_identical=resume==direct_path.read_bytes(),historic_fixture_records=final["fixture_approvals"],
                    fixture_authority_restored=False)


def main(argv=None):
    ap=ArgumentParser(description=__doc__)
    subs=ap.add_subparsers(dest="command",required=True)
    subs.add_parser("demonstrate")
    worker=subs.add_parser("worker",help="internal arithmetic fixture subprocess")
    worker.add_argument("path",type=Path)
    worker.add_argument("receipt",type=Path)
    worker.add_argument("target",type=int)
    worker.add_argument("--expected-sha256")
    worker.add_argument("--crash",action="store_true")
    args=ap.parse_args(argv)
    try:
        if args.command=="worker":
            _worker(args.path,args.receipt,args.target,args.expected_sha256,args.crash)
            return 0
        result=demonstrate()
        sys.stdout.buffer.write(canonical(result))
        return 0 if all(result[k] for k in ("old_checkpoint_retained","independent_pids","byte_identical")) else 2
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
        print(f"checkpoint refused: {exc}",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
