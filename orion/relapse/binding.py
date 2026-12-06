"""Bound acquisition evidence separately from arrival and interpretation."""
from copy import deepcopy
import hashlib
import json
import re

SCHEMA = "orion.relapse.measurement.v1"
REVIEW_SCHEMA = "orion.relapse.measurement-review.v1"
ASSOCIATION_SCHEMA = "orion.relapse.interval-association.v1"
MAX_SECOND = 1_000_000
MAX_VALUE = 1_000_000_000
MAX_RECORDS = 4_096
MAX_LINEAGE = 16
_FIELDS = frozenset(("schema", "request_id", "channel", "source", "lineage",
                     "sequence", "capture", "receipt", "value", "measurement_id", "sha256"))
_ID = re.compile(r"[A-Za-z0-9_.:/-]{1,96}", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)


def _id(value):
    return type(value) is str and bool(_ID.fullmatch(value))


def _hash(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _digest_shape(value):
    return type(value) is str and bool(_SHA256.fullmatch(value))


def _int(value, lo=0, hi=MAX_SECOND):
    return type(value) is int and lo <= value <= hi


def _interval(value):
    return (type(value) in (tuple, list) and len(value) == 2
            and all(_int(i) for i in value) and value[0] <= value[1])


def _lineage(value):
    return (type(value) in (tuple, list) and 0 < len(value) <= MAX_LINEAGE
            and all(_id(i) for i in value) and len(set(value)) == len(value))


def associate_intervals(capture, candidate):
    """Associate a capture only when its full interval is inside the candidate.

    Overlap alone gives no positive association. A missing interval is
    unknown rather than disjoint. The caller must verify a common anchor.
    """
    intersection = None
    if any(i is not None and not _interval(i) for i in (capture, candidate)):
        relation = "REFUSED"
    elif capture is None or candidate is None:
        relation = "UNKNOWN"
    else:
        lower, upper = max(capture[0], candidate[0]), min(capture[1], candidate[1])
        if lower > upper:
            relation = "DISJOINT"
        else:
            intersection = [lower, upper]
            relation = ("WITHIN" if candidate[0] <= capture[0] <= capture[1] <= candidate[1]
                        else "OVERLAP")
    return dict(schema=ASSOCIATION_SCHEMA, relation=relation, intersection=intersection,
                simulation_only=True, execution_authority=False)


def _core_valid(request_id, channel, source, lineage, sequence, capture, receipt, value):
    return (_id(request_id) and _id(channel) and _id(source) and _lineage(lineage)
            and _int(sequence) and (capture is None or _interval(capture))
            and _int(receipt) and _int(value, -MAX_VALUE, MAX_VALUE))


def _measurement_id(source, sequence, request_id):
    return _hash([SCHEMA, source, sequence, request_id])


def seal_measurement(*, request_id, channel, source, lineage, sequence, capture, receipt, value):
    """Build a canonical synthetic envelope, not a signature or permission."""
    if not _core_valid(request_id, channel, source, lineage, sequence, capture, receipt, value):
        raise ValueError("invalid measurement schema")
    message = dict(schema=SCHEMA, request_id=request_id, channel=channel, source=source,
                   lineage=sorted(lineage), sequence=sequence,
                   capture=None if capture is None else list(capture), receipt=receipt, value=value,
                   measurement_id=_measurement_id(source, sequence, request_id))
    return message | {"sha256": _hash(message)}


def _canonical(message):
    return (type(message) is dict and message.keys() == _FIELDS and message["schema"] == SCHEMA
            and _core_valid(*(message[key] for key in (
                "request_id", "channel", "source", "lineage", "sequence", "capture", "receipt", "value"
            )))
            and type(message["lineage"]) is list and message["lineage"] == sorted(message["lineage"])
            and (message["capture"] is None or type(message["capture"]) is list)
            and _digest_shape(message["measurement_id"]) and _digest_shape(message["sha256"]))


def _result(status, reasons, payload=None, full_binding=False):
    confidence = ("BOUND_TO_REFERENCE" if full_binding else "DECLARED_BINDING_ONLY") if status == "ACCEPTED" else (
        "INSUFFICIENT" if status == "HOLD" else "INVALID"
    )
    p = {} if payload is None else payload
    receipt = p.get("receipt")
    return dict(schema=REVIEW_SCHEMA, status=status, confidence=confidence, reasons=list(reasons),
                measurement_id=p.get("measurement_id"), sha256=p.get("sha256"),
                request_id=p.get("request_id"), channel=p.get("channel"), source=p.get("source"),
                lineage=list(p.get("lineage", [])), sequence=p.get("sequence"),
                capture=None if p.get("capture") is None else list(p["capture"]),
                receipt=receipt, receipt_interval=None if receipt is None else [receipt, receipt],
                value=p.get("value"), simulation_only=True, execution_authority=False)


def _seen_valid(seen):
    return (type(seen) in (list, tuple, set, frozenset) and len(seen) <= MAX_RECORDS
            and all(type(i) in (tuple, list) and len(i) == 2 and _id(i[0]) and _int(i[1])
                    for i in seen))


def evaluate_measurement(message, *, now, max_age, request_id, requested_at, channel=None, source=None,
                         expected_lineage=None, expected_window=None, expected_digest=None, seen=()):
    """Evaluate an acquired envelope against separate trusted request metadata.

    IDs and digests do not authenticate a signer. A caller may additionally
    pin a known digest. Current-time checks and duplicate membership are
    evaluated even though receipt and capture are carried separately.
    """
    if (not all(_int(i) for i in (now, max_age, requested_at)) or requested_at > now
            or not _id(request_id) or not all(i is None or _id(i) for i in (channel, source))
            or (expected_lineage is not None and not _lineage(expected_lineage))
            or (expected_window is not None and not _interval(expected_window))
            or (expected_digest is not None and not _digest_shape(expected_digest))
            or not _seen_valid(seen)):
        return _result("REFUSED", ("invalid_request",))
    if not _canonical(message):
        return _result("REFUSED", ("invalid_measurement",))
    if _hash({key: value for key, value in message.items() if key != "sha256"}) != message["sha256"]:
        return _result("REFUSED", ("digest_mismatch",))
    if _measurement_id(message["source"], message["sequence"], message["request_id"]) != message["measurement_id"]:
        return _result("REFUSED", ("measurement_id_mismatch",))

    refused, held = [], []
    if expected_digest is not None and message["sha256"] != expected_digest:
        refused.append("expected_digest_mismatch")
    if message["request_id"] != request_id:
        refused.append("request_mismatch")
    if channel is not None and message["channel"] != channel:
        refused.append("channel_mismatch")
    if source is not None and message["source"] != source:
        refused.append("source_mismatch")
    if expected_lineage is not None and message["lineage"] != sorted(expected_lineage):
        refused.append("lineage_mismatch")
    if (message["source"], message["sequence"]) in {tuple(row) for row in seen}:
        refused.append("duplicate_measurement")
    receipt, capture = message["receipt"], message["capture"]
    if receipt > now:
        refused.append("future_receipt")
    if receipt < requested_at:
        refused.append("receipt_before_request")
    if capture is None:
        held.append("capture_unknown")
    else:
        start, end = capture
        if start > receipt:
            refused.append("capture_after_receipt")
        elif end > receipt:
            held.append("uncertain_capture_receipt_order")
        if end < now - max_age:
            refused.append("stale_capture")
        elif start < now - max_age:
            held.append("uncertain_capture_age")
        if end < requested_at:
            refused.append("capture_before_request")
        elif start < requested_at:
            held.append("uncertain_capture_request_order")
        if expected_window is not None:
            relation = associate_intervals(capture, expected_window)["relation"]
            if relation == "DISJOINT":
                refused.append("outside_acquisition_window")
            elif relation != "WITHIN":
                held.append("uncertain_acquisition_window")
    status = "REFUSED" if refused else "HOLD" if held else "ACCEPTED"
    full_binding = all(i is not None for i in (channel, source, expected_lineage, expected_window))
    return _result(status, refused + held, message, full_binding=full_binding)


class MeasurementLedger:
    """Bounded append-only in-memory audit with same-run duplicate accounting.

    This is a simulation witness. The hash chain is not authentication, and
    persistence, external head pinning and atomic checkpoints belong to callers.
    """

    def __init__(self):
        self._seen = set()
        self._rows = []
        self._head = "0" * 64

    @property
    def head(self):
        return self._head

    @property
    def records(self):
        return deepcopy(self._rows)

    def submit(self, message, **request):
        if len(self._rows) >= MAX_RECORDS:
            return _result("REFUSED", ("ledger_capacity",))
        review = evaluate_measurement(message, seen=self._seen, **request)
        row = dict(index=len(self._rows), previous_sha256=self._head, review=review,
                   canonical_envelope=deepcopy(message) if review["sha256"] is not None else None)
        self._head = _hash(row)
        row["sha256"] = self._head
        self._rows.append(row)
        if review["status"] == "ACCEPTED":
            self._seen.add((review["source"], review["sequence"]))
        return deepcopy(review)
