"""Run or replay a simulation, never an actuator command."""
import argparse
import json
from pathlib import Path
from .mission import SCENARIOS, campaign, run, verify
from .model import MODES

MAX_BYTES = 72 * 1024**2

def _write(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, sort_keys=True, separators=(",", ":"), allow_nan=False)
        out.write("\n")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    sim=sub.add_parser("simulate")
    sim.add_argument("--mode",choices=MODES,default="hybrid")
    sim.add_argument("--scenario",choices=SCENARIOS,default="nominal")
    sim.add_argument("--hours",type=int,default=72)
    sim.add_argument("--output",type=Path)
    exp=sub.add_parser("campaign")
    exp.add_argument("--full",action="store_true")
    exp.add_argument("--output",type=Path)
    chk=sub.add_parser("verify")
    chk.add_argument("report",type=Path)
    args=p.parse_args()
    if args.cmd=="verify":
        try:
            with args.report.open("rb") as f: raw=f.read(MAX_BYTES+1)
            ok=len(raw)<=MAX_BYTES and verify(json.loads(raw))
        except (OSError, ValueError, RecursionError): ok=False
        print("VERIFIED" if ok else "REFUSED")
        return 0 if ok else 1
    try:
        result=run(args.mode,args.scenario,args.hours) if args.cmd=="simulate" else campaign(args.full)
        if args.output: _write(args.output, result)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},indent=2,sort_keys=True,allow_nan=False))
    return 0

if __name__=="__main__": raise SystemExit(main())
