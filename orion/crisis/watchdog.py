"""Independent tick-based observer for the synthetic crisis experiment.

It receives only bounded observer facts. It cannot restart a process, apply
a plan, grant authority, infer a diagnosis, or access equipment.
"""
from orion.council.contracts import SPECIALISTS

MAX_CLOCK = 1_000_000
RETRY_LIMIT = 2


def _tick(v):
    return type(v) is int and 0 <= v <= MAX_CLOCK


def _result(findings, mode="hold", restart=False):
    return dict(findings=findings, mode=mode, recovery_requested=restart,
                authority="none")


def evaluate(*, tick, last_heartbeat, last_progress, snapshot_tick, unavailable,
             output_valid, expires_tick, guardian_available, remaining_budget,
             retries_used):
    """Recommend a shadow fallback or a local diagnostic-worker restart.

    Clocks are synthetic tick numbers, not timeouts suitable for real systems.
    A request has no authority or effect; a subsequent observer must recheck.
    """
    history = last_heartbeat, last_progress, snapshot_tick
    if (not _tick(tick) or any(v is not None and (not _tick(v) or v > tick) for v in history)
            or (expires_tick is not None and not _tick(expires_tick))
            or type(output_valid) is not bool or type(guardian_available) is not bool
            or not _tick(remaining_budget) or not _tick(retries_used)
            or type(unavailable) is not tuple or len(unavailable) > len(SPECIALISTS)
            or any(type(n) is not str or n not in SPECIALISTS for n in unavailable)
            or len(set(unavailable)) != len(unavailable)):
        return _result(["invalid_input"])
    findings = []
    missing = last_heartbeat is None or tick-last_heartbeat > 2
    stalled = last_progress is None or tick-last_progress > 3
    stale = snapshot_tick is None or tick-snapshot_tick > 1
    expired = expires_tick is not None and expires_tick < tick
    guardian_lost = not guardian_available or "Guardian" in unavailable
    for condition, name in (
        (missing,"missing_heartbeat"), (stalled,"stalled_processing"),
        (stale,"stale_snapshot"), (bool(unavailable),"unavailable_specialist"),
        (not output_valid,"invalid_output"), (expired,"expired_proposal"),
        (guardian_lost,"guardian_unavailable"), (remaining_budget == 0,"budget_exhausted"),
        ((missing or stalled) and retries_used >= RETRY_LIMIT,"retry_limit"),
    ):
        if condition:
            findings.append(name)
    if guardian_lost or remaining_budget == 0:
        return _result(findings)
    if not findings:
        return _result(findings, "monitor")
    restart = ((missing or stalled) and retries_used < RETRY_LIMIT and not stale
               and output_valid and not expired)
    return _result(findings, "deterministic_fallback", restart)
