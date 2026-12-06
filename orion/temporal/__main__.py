"""Export and reproduce the synthetic temporal research record."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

from orion.council.contracts import canonical,parse
from orion.discrimination.__main__ import read,save
from . import campaign,design,report,restart

MANIFEST="orion.first-temporal-corroboration.manifest.v1"

def hexdigest(b):
    return sha256(b).hexdigest()


def make():
    data,preview,pairs,alarms=report.aggregate()
    cold=restart.demonstrate()
    # The harness raises on failed/missing witnesses or unequal cold byte streams.
    data["gates"]["deterministic_replay"]=True
    data["disposition"]="RESEARCH_CANDIDATE" if all(data["gates"].values()) else "NOT_PROMOTED"
    files={k:canonical(x) for k,x in (
        ("campaign.json",data),("paired-order.json",pairs),("raw-alarms.json",alarms),("restart.json",cold))}
    for run in preview["runs"]:
        rows=run["timeline"]
        for i in range(0,len(rows),6):
            fn=f'timeline-{run["name"]}-{1+i//6:02}.json'
            files[fn]=canonical(dict(schema=design.TIMELINE,runs=[dict(run,timeline=rows[i:i+6])]))
    files["manifest.json"]=canonical(dict(schema=MANIFEST,base=design.BASE,simulation_only=True,
        execution_authority=False,files={n:dict(sha256=hexdigest(b),size=len(b)) for n,b in sorted(files.items())}))
    return files


def reproduce(path,pin):
    raw=read(path/"manifest.json",32768)
    if type(pin) is not str or re.fullmatch(r"[0-9a-f]{64}",pin) is None or hexdigest(raw)!=pin:
        raise ValueError("temporal manifest pin mismatch")
    m=parse(raw)
    if (not isinstance(m,dict) or m.get("schema")!=MANIFEST or m.get("base")!=design.BASE or
        m.get("execution_authority") is not False or m.get("simulation_only") is not True or
        not isinstance(m.get("files"),dict) or not 4<=len(m["files"])<=64):
        raise ValueError("unsupported manifest")
    names=set(m["files"])
    if any(re.fullmatch(r'[a-z0-9_-]+[.]json',n) is None for n in names) or "manifest.json" in names:
        raise ValueError("unsafe evidence name")
    if {p.name for p in path.iterdir()}!=names|{"manifest.json"}:
        raise ValueError("unexpected evidence inventory")
    kept={"manifest.json":raw}
    total=0
    for n in sorted(names):
        b=read(path/n,200000)
        total+=len(b)
        if total>2_000_000 or m["files"][n]!=dict(sha256=hexdigest(b),size=len(b)):
            raise ValueError("retained bytes mismatch")
        kept[n]=b
    if make()!=kept:
        raise ValueError("evidence bytes not reproducible")
    return dict(status="EXACT_REPLAY_MATCH",manifest_sha256=pin,files_verified=len(kept),
                simulation_only=True,execution_authority=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    c=p.add_subparsers(dest="action",required=True)
    x=c.add_parser("export")
    x.add_argument("--output-dir",type=Path,required=True)
    x=c.add_parser("reproduce")
    x.add_argument("--bundle",type=Path,required=True)
    x.add_argument("--manifest-sha256",required=True)
    x=c.add_parser("scenario")
    x.add_argument("name",choices=design.CATALOG)
    x.add_argument("--hours",type=int,choices=design.HOURS,default=72)
    x.add_argument("--stop-at",type=int)
    x.add_argument("--output",type=Path)
    a=p.parse_args(argv)
    try:
        if a.action=="export":
            b=make()
            a.output_dir.mkdir()
            for n,v in b.items():
                save(a.output_dir/n,v)
            print(hexdigest(b["manifest.json"]))
        elif a.action=="reproduce":
            sys.stdout.buffer.write(canonical(reproduce(a.bundle,a.manifest_sha256)))
        else:
            b=canonical(campaign.simulate(a.name,a.hours,a.stop_at))
            if a.output:
                save(a.output,b)
            else:
                sys.stdout.buffer.write(b)
    except (ValueError,OSError,RuntimeError) as e:
        p.exit(1,f"temporal evidence refused: {e}\n")


if __name__=="__main__":
    main()
