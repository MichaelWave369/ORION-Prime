"""Compare the Python assurance monitor with its standalone Rust probe."""

import argparse
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.assurance.monitor import evaluate

ORDER = ("tick", "evidence_tick", "guardian_available", "state_valid",
         "transition_valid", "evidence_consistent", "sequencing_valid",
         "remaining_budget", "critical", "abort_requested")
BASE = dict(zip(ORDER, (20, 20, True, True, True, True, True, 1, False, False), strict=True))


def request(vector):
    tokens = ["-" if vector[key] is None else str(int(vector[key])) for key in ORDER]
    return ("ORION_ASSURANCE_V1 " + " ".join(tokens) + "\n").encode("ascii")


def response(result):
    return "{} {} {} {}".format(
        result["decision"], int(result["simulation_only"]), int(result["execution_authority"]),
        ",".join(result["reasons"]) or "-",
    )


def vectors():
    # Exhaust all independent prerequisite, stop, and abort combinations;
    # test current, valid boundary, stale, future, and missing evidence.
    for values in product((20,), (20, 18, 17, 21, None), (True, False),
                          (True, False), (True, False), (True, False),
                          (True, False), (0, 1), (True, False), (True, False)):
        yield dict(zip(ORDER, values, strict=True))
    yield dict(BASE, tick=0, evidence_tick=0)
    yield dict(BASE, tick=1_000_000, evidence_tick=999_998, remaining_budget=1_000_000)


def malformed(raw):
    fields = raw.split()
    cases = {
        "blank": b"", "nonascii": b"\xff" + raw, "extra": raw.rstrip() + b" x\n",
        "truncated": b" ".join(fields[:-1]) + b"\n", "oversize": raw + b" " * 300,
        "wrong_header": raw.replace(b"V1", b"V2"), "no_terminator": raw.rstrip(),
        "multi_record": raw * 2, "extra_delimiter": raw.replace(b" ", b"  ", 1),
        "invalid_record_terminator": raw.replace(b"\n", b"\r\n"),
    }
    for index, token, name in (
        (1, b"-1", "negative_clock"), (1, b"+20", "explicit_sign"),
        (1, b"020", "noncanonical_clock"), (1, b"1000001", "overbound_clock"),
        (2, b"1000001", "overbound_evidence"), (3, b"2", "unknown_boolean"),
        (4, b"-", "missing_state"), (8, b"1000001", "overbound_budget"),
        (10, b"true", "word_boolean"),
    ):
        change = fields[:]
        change[index] = token
        cases[name] = b" ".join(change) + b"\n"
    return cases


def call(binary, raw):
    return subprocess.run([str(binary)], input=raw, capture_output=True, timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    binary = parser.parse_args().binary.resolve()
    count = 0
    for vector in vectors():
        expected = response(evaluate(**vector))
        actual = call(binary, request(vector))
        assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
            0, b"", [expected.encode("ascii")],
        ), (vector, expected, actual)
        count += 1
    invalid = malformed(request(BASE))
    for name, raw in invalid.items():
        actual = call(binary, raw)
        assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
            2, b"", [b"HOLD 1 0 invalid_input"],
        ), (name, actual)
    print(json.dumps(dict(schema="orion.assurance.monitor-parity.v1", vectors=count,
                          malformed_refused=sorted(invalid), execution_authority=False),
                     sort_keys=True))


if __name__ == "__main__":
    main()
