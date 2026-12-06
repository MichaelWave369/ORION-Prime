import argparse
import json
from pathlib import Path
from .mission import SCENARIOS, run, verify

def main():
    p=argparse.ArgumentParser(description="ORION-Prime simulation only")
    sub=p.add_subparsers(dest="command",required=True)
    sim=sub.add_parser("simulate")
    sim.add_argument("--scenario",choices=SCENARIOS,default="nominal")
    sim.add_argument("--hours",type=int,default=72)
    sim.add_argument("--crew",type=int,default=36)
    sim.add_argument("--output",type=Path)
    val=sub.add_parser("verify")
    val.add_argument("report",type=Path)
    sub.add_parser("campaign")
    a=p.parse_args()
    if a.command=="verify":
        try: ok=verify(json.loads(a.report.read_text()))
        except (OSError,ValueError): ok=False
        print("VERIFIED" if ok else "REFUSED")
        return 0 if ok else 1
    if a.command=="campaign":
        print(json.dumps({s:run(name=s)["summary"] for s in SCENARIOS},indent=2))
        return 0
    try: report=run(a.hours,a.scenario,a.crew)
    except ValueError as e: p.error(str(e))
    if a.output:
        with a.output.open("x") as f: json.dump(report,f,sort_keys=True,indent=2)
    print(json.dumps({"head":report["head"],**report["summary"]},indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
