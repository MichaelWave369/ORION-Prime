"""Compare the independent Rust decision against the Python reference."""
import argparse
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from orion.council.contracts import SPECIALISTS
from orion.crisis.watchdog import evaluate

BASE = dict(tick=20,last_heartbeat=18,last_progress=17,snapshot_tick=19,
            unavailable=(),output_valid=True,expires_tick=20,guardian_available=True,
            remaining_budget=1,retries_used=0)
ORDER = ("tick","last_heartbeat","last_progress","snapshot_tick","unavailable","output_valid",
         "expires_tick","guardian_available","remaining_budget","retries_used")


def request(v):
    rec = dict(v)
    rec["unavailable"] = sum(1 << SPECIALISTS.index(i) for i in v["unavailable"])
    tokens = ["-" if rec[k] is None else str(int(rec[k])) for k in ORDER]
    return ("ORION_WATCHDOG_V1 " + " ".join(tokens) + "\n").encode("ascii")


def response(v):
    return f'{v["mode"]} {int(v["recovery_requested"])} {v["authority"]} ' + (
        ",".join(v["findings"]) or "-")


def vectors():
    # Full independent-axis Cartesian product plus unavailable Guardian and clock extremes.
    keys = ("last_heartbeat","last_progress","snapshot_tick","unavailable","output_valid",
            "expires_tick","guardian_available","remaining_budget","retries_used")
    for values in product(*[(BASE[k], alt) for k,alt in zip(
        keys,(17,16,18,("Medic",),False,19,False,0,2),strict=True)]):
        yield dict(BASE, **dict(zip(keys,values,strict=True)))
    yield dict(BASE,last_heartbeat=None,last_progress=None,snapshot_tick=None)
    yield dict(BASE,unavailable=("Guardian",))
    yield dict(BASE,unavailable=SPECIALISTS)
    yield dict(BASE,tick=0,last_heartbeat=0,last_progress=0,snapshot_tick=0,expires_tick=None)
    yield dict(BASE,tick=1_000_000,last_heartbeat=1_000_000,last_progress=1_000_000,
               snapshot_tick=1_000_000,expires_tick=None,remaining_budget=1_000_000)


def malformed(raw):
    fields = raw.split()
    cases = {
        "blank": b"", "nonascii": b"\xff"+raw, "extra": raw+b" x",
        "truncated": b" ".join(fields[:-1]), "oversize": raw+b" "*300,
        "wrong_header": raw.replace(b"V1",b"V2"),
    }
    for loc,val,name in ((1,b"-1","negative_clock"),(1,b"020","noncanonical_clock"),
        (2,b"21","future_heartbeat"),(5,b"512","unknown_specialist"),
        (6,b"2","invalid_bool"),(9,b"1000001","overbound_budget"),(10,b"-","missing_retry")):
        copy=fields[:]
        copy[loc]=val
        cases[name]=b" ".join(copy)
    return cases


def call(binary,raw):
    return subprocess.run([str(binary)],input=raw,capture_output=True,timeout=5,check=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary",type=Path,required=True)
    binary=p.parse_args().binary.resolve()
    count=0
    for v in vectors():
        expected=response(evaluate(**v))
        out=call(binary,request(v))
        assert out.returncode==0 and not out.stderr and out.stdout.decode("ascii").strip()==expected,(v,expected,out)
        count+=1
    invalid=malformed(request(BASE))
    for name,raw in invalid.items():
        out=call(binary,raw)
        assert out.returncode==2 and not out.stderr and out.stdout.decode("ascii").strip()=="hold 0 none invalid_input",name
    print(json.dumps(dict(schema="orion.crisis.watchdog-parity.v1",vectors=count,
                          malformed_refused=sorted(invalid),authority="none"),sort_keys=True))


if __name__=="__main__":
    main()
