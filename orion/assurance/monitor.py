"""Independent simulation-only assurance checks.

The caller supplies witnesses and cannot obtain execution authority. This
monitor does not authenticate witnesses, schedule a recovery, override raw
safety alarms, or depend on Council output or learned inference.
"""

SCHEMA = "orion.assurance.monitor.v1"
MAX_TICK = 1_000_000
MAX_EVIDENCE_AGE = 2
_FIELDS = frozenset((
    "tick", "evidence_tick", "guardian_available", "state_valid",
    "transition_valid", "evidence_consistent", "sequencing_valid",
    "remaining_budget", "critical", "abort_requested",
))


def _result(decision, reasons):
    return dict(schema=SCHEMA, decision=decision, reasons=list(reasons),
                simulation_only=True, execution_authority=False)


def _uint(value):
    return type(value) is int and 0 <= value <= MAX_TICK


def evaluate(**checks):
    """Return a deterministic status and all findings in versioned order.

    Priority: explicit simulated abort, independent simulated critical stop,
    hold for a failed prerequisite, or observe. OBSERVE does not mean safe or
    eligible for any action. Missing fields are not replaced with safe defaults.
    """
    if checks.keys() != _FIELDS:
        return _result("HOLD", ("invalid_input",))
    t, e, b = (checks[key] for key in ("tick", "evidence_tick", "remaining_budget"))
    if (not _uint(t) or not _uint(b) or (e is not None and not _uint(e))
        or any(type(checks[key]) is not bool
               for key in _FIELDS - {"tick", "evidence_tick", "remaining_budget"})):
        return _result("HOLD", ("invalid_input",))

    findings = []
    if checks["abort_requested"]:
        findings.append("simulation_abort")
    if checks["critical"]:
        findings.append("critical_boundary")
    if not checks["state_valid"]:
        findings.append("invalid_state")
    if not checks["transition_valid"]:
        findings.append("invalid_transition")
    if e is None:
        findings.append("missing_evidence")
    elif e > t:
        findings.append("future_evidence")
    elif t - e > MAX_EVIDENCE_AGE:
        findings.append("stale_evidence")
    if not checks["evidence_consistent"]:
        findings.append("contradictory_evidence")
    if not checks["guardian_available"]:
        findings.append("guardian_unavailable")
    if not checks["sequencing_valid"]:
        findings.append("unsafe_sequence")
    if b == 0:
        findings.append("recovery_budget_exhausted")

    decision = ("ABORT" if checks["abort_requested"] else
                "STOP" if checks["critical"] else
                "HOLD" if findings else "OBSERVE")
    return _result(decision, findings)
