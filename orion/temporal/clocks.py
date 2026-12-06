"""Interval freshness and synthetic clock effects. No clock is trusted by fiat."""

SCHEMA = "orion.temporal.clock.v1"
MAX_TICK = 1_000_000
MAX_MASK = (1 << 64) - 1
FAULTS = frozenset(("none", "drift", "jump", "frozen", "rollback"))


def _int(value, lo=0, hi=MAX_TICK):
    return type(value) is int and lo <= value <= hi


def _offset(domain):
    if not _int(domain):
        raise ValueError("invalid clock domain")
    return 16 + 7 * (domain % 4)


def clock_stamp(minute, domain, fault="none", *, fault_since=0):
    """Deterministic simulator-only timestamp; not an evaluator input oracle."""
    if (not _int(minute) or not _int(fault_since)
            or type(fault) is not str or fault not in FAULTS):
        raise ValueError("invalid fixture clock")
    bias = _offset(domain)
    if minute < fault_since or fault == "none":
        return minute + bias
    age = minute - fault_since
    if fault == "drift":
        return minute + bias + age // 3
    if fault == "jump":
        return minute + bias + 8
    if fault == "frozen":
        return fault_since + bias
    return minute + bias - min(12, bias)


def clock_bounds(source_domain, reference_domain=0, uncertainty=0):
    """Return declared nominal interval converting source to receiver time."""
    if not _int(uncertainty):
        raise ValueError("invalid calibration uncertainty")
    bias = _offset(reference_domain) - _offset(source_domain)
    return bias - uncertainty, bias + uncertainty


def _result(status, reasons, interval=None, independent=False, challenged=False):
    return dict(schema=SCHEMA, status=status, reasons=list(reasons), interval=interval,
                independent_clock=independent, challenge_verified=challenged,
                simulation_only=True, execution_authority=False)


def evaluate_clock(*, now, arrival, stamp, offset_min, offset_max, uncertainty, max_age,
                   sequence, source_domain, reference_domain, trusted_provenance,
                   previous_sequence=None, previous_arrival=None, source_dependencies=0,
                   reference_dependencies=0, challenge_expected=None, challenge_echo=None,
                   challenge_issued=None):
    """Check the entire capture interval in receiver-local units.

    No physical time, API side effect, synchronization service, or secret
    enters this leaf. The caller independently supplies calibration,
    dependency disclosure, and run-scoped challenge provenance.
    """
    if (not all(_int(i) for i in (now, arrival, stamp, uncertainty, max_age, sequence,
                                  source_domain, reference_domain))
            or not _int(offset_min, -MAX_TICK, MAX_TICK)
            or not _int(offset_max, -MAX_TICK, MAX_TICK) or offset_min > offset_max
            or not all(i is None or _int(i) for i in (previous_sequence, previous_arrival,
                                                       challenge_expected, challenge_echo,
                                                       challenge_issued))
            or not all(_int(i, 0, MAX_MASK) for i in (source_dependencies, reference_dependencies))
            or type(trusted_provenance) is not bool
            or (challenge_expected is None) != (challenge_issued is None)):
        return _result("REFUSED", ("invalid_input",))

    lower = stamp + offset_min - uncertainty
    upper = stamp + offset_max + uncertainty
    independent = (trusted_provenance and source_domain != reference_domain
                   and source_dependencies != 0 and reference_dependencies != 0
                   and source_dependencies & reference_dependencies == 0)
    refused = []
    held = []
    if not trusted_provenance:
        held.append("uncertain_provenance")
    if arrival > now:
        refused.append("future_arrival")
    if previous_arrival is not None and arrival < previous_arrival:
        refused.append("arrival_regression")
    if previous_sequence is not None:
        if sequence == previous_sequence:
            refused.append("duplicate_sequence")
        elif sequence < previous_sequence:
            refused.append("out_of_order_sequence")
        elif sequence > previous_sequence + 1:
            held.append("sequence_gap")
    if lower > arrival:
        refused.append("capture_after_arrival")
    elif upper > arrival:
        held.append("uncertain_capture_order")
    if upper < now - max_age:
        refused.append("stale_capture")
    elif lower < now - max_age:
        held.append("uncertain_capture_age")

    if challenge_expected is None:
        if challenge_echo is not None:
            refused.append("unsolicited_challenge_echo")
    else:
        # Structural validation above makes issued non-None here.
        if challenge_issued > arrival:
            refused.append("challenge_after_arrival")
        if challenge_echo is None:
            held.append("missing_challenge_echo")
        elif challenge_echo != challenge_expected:
            refused.append("challenge_mismatch")
        if upper < challenge_issued:
            refused.append("capture_before_challenge")
        elif lower < challenge_issued:
            held.append("uncertain_challenge_order")

    status = "REFUSED" if refused else "HOLD" if held else "FRESH"
    return _result(status, refused + held, [lower, upper], independent,
                   status == "FRESH" and challenge_expected is not None)
