import argparse
import json
from pathlib import Path
from .mission import run,verify,SCENARIOS

def main():
    cli=argparse.ArgumentParser(description="First Breath simulation only")
    sub=cli.add_subparsers(dest="command",required=True)
    sim=sub.add_parser("simulate")
    sim.add_argument("--scenario",choices=SCENARIOS,default="nominal")
    sim.add_argument("--hours",type=int,default=72)
    sim.add_argument("--output",type=Path)
    check=sub.add_parser("verify")
    check.add_argument("report",type=Path)
    sub.add_parser("campaign")
    args=cli.parse_args()
    if args.command=="campaign":
        print(json.dumps({s:run(s)["summary"] for s in SCENARIOS},indent=2))
        return 0
    if args.command=="verify":
        try: ok=verify(json.loads(args.report.read_text()))
        except (OSError,ValueError): ok=False
        print("VERIFIED" if ok else "REFUSED")
        return 0 if ok else 1
    try: r=run(args.scenario,args.hours)
    except ValueError as e: cli.error(str(e))
    if args.output:
        with args.output.open("x") as handle: json.dump(r,handle,sort_keys=True,indent=2)
    print(json.dumps({"head":r["head"],**r["summary"]},indent=2))
    return 0

if __name__=="__main__": raise SystemExit(main())
