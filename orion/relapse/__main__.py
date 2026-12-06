"""Export and reproduce the bounded, read-only Relapse Association evidence."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

from orion.council.contracts import canonical,parse
from orion.discrimination.__main__ import read,save
from . import campaign,design,forensics,report,restart

MANIFEST="orion.first-relapse-association.manifest.v1"

def sha(b):
    return sha256(b).hexdigest()


def make():
    data,traces,pair,episodes,alarms=report.aggregate()
    cold=restart.demonstrate()
    data["gates"]["deterministic_replay"]=True
    data["disposition"]="RESEARCH_CANDIDATE" if all(data["gates"].values()) else "NOT_PROMOTED"
    parts={name:canonical(r) for name,r in (
        ("campaign.json",data),("paired-worlds.json",pair),("raw-alarms.json",alarms),
        ("restart.json",cold),("clock-forensics.json",forensics.reconstruct()),("episodes.json",episodes))}
    for run in traces["runs"]:
        rows=run["timeline"]
        for start in range(0,len(rows),5):
            n=f'timeline-{run["name"]}-{1+start//5:02}.json'
            parts[n]=canonical(dict(schema=design.TRACE,runs=[dict(run,timeline=rows[start:start+5])]))
    parts["manifest.json"]=canonical(dict(schema=MANIFEST,base=design.BASE,simulation_only=True,
        execution_authority=False,files={n:dict(sha256=sha(b),size=len(b)) for n,b in sorted(parts.items())}))
    return parts


def reproduce(directory,pin):
    raw=read(directory/"manifest.json",32768)
    if type(pin) is not str or re.fullmatch(r"[0-9a-f]{64}",pin) is None or sha(raw)!=pin:
        raise ValueError("manifest pin mismatch")
    mani=parse(raw)
    if (type(mani) is not dict or mani.get("schema")!=MANIFEST or mani.get("base")!=design.BASE
        or mani.get("simulation_only") is not True or mani.get("execution_authority") is not False
        or type(mani.get("files")) is not dict or not 5<=len(mani["files"])<=95):
        raise ValueError("manifest shape")
    names=set(mani["files"])
    if "manifest.json" in names or any(re.fullmatch(r"[a-z0-9_-]+[.]json",n) is None for n in names):
        raise ValueError("unapproved filename")
    if {p.name for p in directory.iterdir()}!=names|{"manifest.json"}:
        raise ValueError("unexpected file")
    retained={"manifest.json":raw}
    size=0
    for n in sorted(names):
        b=read(directory/n,180000)
        size+=len(b)
        if size>2_000_000 or mani["files"][n]!=dict(size=len(b),sha256=sha(b)):
            raise ValueError("retained bytes mismatch")
        retained[n]=b
    if make()!=retained:
        raise ValueError("non-reproducible retained evidence")
    return dict(status="EXACT_REPLAY_MATCH",manifest_sha256=pin,files_verified=len(retained),
                simulation_only=True,execution_authority=False)


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="mode",required=True)
    p=sub.add_parser("export")
    p.add_argument("--output-dir",required=True,type=Path)
    p=sub.add_parser("reproduce")
    p.add_argument("--bundle",required=True,type=Path)
    p.add_argument("--manifest-sha256",required=True)
    p=sub.add_parser("scenario")
    p.add_argument("name",choices=design.CATALOG)
    p.add_argument("--stop-at",type=int)
    p.add_argument("--output",type=Path)
    a=cli.parse_args(argv)
    try:
        if a.mode=="export":
            docs=make()
            a.output_dir.mkdir()
            for n,b in docs.items():
                save(a.output_dir/n,b)
            print(sha(docs["manifest.json"]))
        elif a.mode=="reproduce":
            sys.stdout.buffer.write(canonical(reproduce(a.bundle,a.manifest_sha256)))
        else:
            r=campaign.simulate(a.name,design.CATALOG[a.name][2],a.stop_at)
            if a.output:
                save(a.output,canonical(r))
            else:
                sys.stdout.buffer.write(canonical(r))
    except (OSError,ValueError,RuntimeError) as exc:
        cli.exit(1,f"Relapse Association refused: {exc}\n")


if __name__=="__main__":
    main()
