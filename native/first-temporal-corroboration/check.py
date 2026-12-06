"""Crosscheck receiver-clock semantics and bounded native transport."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.temporal.clocks import MAX_MASK, MAX_TICK, evaluate_clock

ORDER = ("now", "arrival", "stamp", "offset_min", "offset_max", "uncertainty",
         "max_age", "sequence", "source_domain", "reference_domain",
         "trusted_provenance", "previous_sequence", "previous_arrival",
         "source_dependencies", "reference_dependencies", "challenge_expected",
         "challenge_echo", "challenge_issued")
BASE = dict(zip(ORDER, (40, 39, 41, -7, -7, 0, 6, 10, 1, 0, True,
                       9, 39, 2, 1, None, None, None), strict=True))


def request(row):
    values = ["-" if row[key] is None else str(int(row[key])) for key in ORDER]
    return ("ORION_TEMPORAL_CLOCK_V1 " + " ".join(values) + "\n").encode("ascii")


def response(result):
    interval = ":".join(map(str, result["interval"])) if result["interval"] is not None else "-"
    return "{} 1 0 {} {} {} {}".format(
        result["status"], interval, int(result["independent_clock"]),
        int(result["challenge_verified"]), ",".join(result["reasons"]) or "-",
    ).encode("ascii")


def vectors():
    for stamp, uncertainty, previous_sequence, trusted, challenge in product(
        (39, 40, 41, 42, 46, 47), (0, 1, 3), (None, 8, 9, 10, 11), (True, False),
        ((None, None, None), (1, 1, 34), (1, 0, 34), (1, None, 34)),
    ):
        expected, echo, issued = challenge
        yield dict(BASE, stamp=stamp, uncertainty=uncertainty, previous_sequence=previous_sequence,
                   trusted_provenance=trusted, challenge_expected=expected,
                   challenge_echo=echo, challenge_issued=issued)
    yield dict(BASE, now=0, stamp=0, arrival=0, max_age=0, uncertainty=0,
               offset_min=0, offset_max=0, sequence=0, previous_sequence=None, previous_arrival=None)
    yield dict(BASE, now=MAX_TICK, stamp=MAX_TICK, arrival=MAX_TICK,
               offset_min=-MAX_TICK, offset_max=MAX_TICK, uncertainty=MAX_TICK,
               max_age=MAX_TICK, sequence=MAX_TICK, previous_sequence=MAX_TICK-1,
               source_domain=MAX_TICK, source_dependencies=1 << 63, reference_dependencies=MAX_MASK >> 1)
    yield dict(BASE, source_dependencies=2, reference_dependencies=3)
    yield dict(BASE, source_dependencies=0)
    yield dict(BASE, reference_domain=1)
    yield dict(BASE, arrival=41)
    yield dict(BASE, previous_arrival=40)
    yield dict(BASE, challenge_echo=1)
    yield dict(BASE, challenge_echo=1, challenge_expected=1, challenge_issued=40)
    r = random.Random(369)
    for _ in range(100):
        lo = r.randint(-12, 6)
        arrival = r.randint(34, 44)
        yield dict(BASE, now=r.randint(34, 44), arrival=arrival, stamp=r.randint(28, 54),
                   offset_min=lo, offset_max=r.randint(lo, 12), uncertainty=r.randrange(4),
                   sequence=r.randint(6, 13),
                   source_dependencies=r.randrange(8), reference_dependencies=r.randrange(8))


def malformed():
    raw = request(BASE)
    fields = raw.split()
    cases = {
        "empty": b"", "oversize": b" " * 385, "nonascii": b"\xff" + raw, "wrong_schema": raw.replace(b"V1", b"V2"),
        "bad_separator": raw.replace(b" ", b"\t", 1), "double_space": raw.replace(b" ", b"  ", 1),
        "missing_newline": raw.rstrip(), "crlf": raw.replace(b"\n", b"\r\n"),
        "extra_field": raw.rstrip() + b" 0\n", "two_records": raw * 2,
        "truncated": b" ".join(fields[:-1]) + b"\n",
    }
    for index, value, name in (
        (1, b"1000001", "future_overbound_now"), (2, b"-1", "negative_arrival"),
        (3, b"041", "noncanonical_timestamp"), (4, b"1", "inverted_offset_interval"),
        (4, b"-1000001", "offset_underflow"), (5, b"1000001", "offset_overflow"),
        (6, b"-0", "negative_zero"), (9, b"+1", "explicit_sign"),
        (11, b"true", "invalid_provenance_flag"), (12, b"1000001", "sequence_overflow"),
        (13, b"\x00", "nul_in_arrival"), (14, b"18446744073709551616", "domain_dependency_overflow"),
        (16, b"1", "challenge_without_issuance"), (18, b"0", "issuance_without_challenge"),
    ):
        altered = fields[:]
        altered[index] = value
        cases[name] = b" ".join(altered) + b"\n"
    return cases


def call(binary, raw):
    return subprocess.run([str(binary)], input=raw, capture_output=True, timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    binary = parser.parse_args().binary.resolve()
    totals = Counter()
    for row in vectors():
        result = evaluate_clock(**row)
        actual = call(binary, request(row))
        assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
            0, b"", [response(result)],
        ), (row, result, actual)
        totals[result["status"]] += 1
    invalid = malformed()
    for case, raw in invalid.items():
        actual = call(binary, raw)
        assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
            2, b"", [b"REFUSED 1 0 - 0 0 invalid_input"],
        ), (case, actual)
    print(json.dumps(dict(schema="orion.temporal.clock-parity.v1", decisions=dict(totals),
                          vectors=sum(totals.values()), malformed_refused=sorted(invalid),
                          execution_authority=False), sort_keys=True))


if __name__ == "__main__":
    main()
