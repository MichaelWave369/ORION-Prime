"""Offline custody and exact replay. No integration, physical or execution authority."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from orion.council.contracts import canonical
from . import campaign,design,pairs,references,restart

SCHEMA="orion.first-discriminating-observation.manifest.v1"
TRACE="orion.first-discriminating-observation.timeline.v1"
BASE_NAMES={"campaign.json","paired-worlds.json","raw-alarms.json","restart.json",
            "run-metrics-01.json","run-metrics-02.json"}|{f"timeline-{i:02}.json" for i in range(1,6)}


def _sha(data):
    return sha256(data).hexdigest()


def slim(row):
    values={k:v for k,v in row.items() if k not in ("candidates","no_reference","reference_compromise",
                                                    "selection_arms","acquisition","integrity")}
    values["observed"]={k:v if k=="quality" else {f:x for f,x in v.items() if f in ("thermal","water")}
                        for k,v in row["observed"].items()}
    values["lineage"]={f:x for f,x in row["lineage"].items() if f in ("thermal","water")}
    return values


def artifacts():
    lab=pairs.lab()
    data,previews,alarms=campaign.campaign(lab["benchmark"])
    data["reference_model"]={k:asdict(x) for k,x in references.INSTRUMENTS.items()}
    data["paired_study"]=lab["benchmark"]["E_bounded_fusion"]
    metrics=[]
    for run in data["runs"]:
        metrics.append(dict(name=run["name"],hours=run["hours"],group=run["group"],metrics=run.pop("metrics")))
    files={
        "campaign.json":canonical(data),"paired-worlds.json":canonical(lab),
        "raw-alarms.json":canonical(dict(schema="orion.first-discriminating-observation.alarm-audit.v1",runs=alarms)),
        "restart.json":restart.canonical(restart.demonstrate())
    }
    for i,n in enumerate((metrics[:13],metrics[13:]),1):
        files[f"run-metrics-{i:02}.json"]=canonical(dict(schema="orion.first-discriminating-observation.run-metrics.v1",runs=n))
    i=0
    for _,case in sorted(previews.items()):
        summary={k:v for k,v in case.items() if k not in ("timeline","metrics")}
        rows=case["timeline"]
        for offset in range(0,len(rows),3):
            i+=1
            files[f"timeline-{i:02}.json"]=canonical(dict(schema=TRACE,simulation_only=True,runs=[
                dict(summary,timeline=[slim(r) for r in rows[offset:offset+3]])]))
    if set(files)!=BASE_NAMES:
        raise ValueError("unexpected computed evidence inventory")
    files["manifest.json"]=canonical(dict(schema=SCHEMA,base=design.BASE,simulation_only=True,execution_authority=False,
                      files={k:dict(sha256=_sha(v),size=len(v)) for k,v in sorted(files.items())}))
    return files


def read(path,limit=2*1024*1024):
    if path.is_symlink() or not path.is_file():
        raise ValueError("not a regular evidence file")
    with path.open("rb") as stream:
        raw=stream.read(limit+1)
    if len(raw)>limit:
        raise ValueError("evidence byte cap")
    return raw


def reproduce(bundle,pin):
    m=read(bundle/"manifest.json",32*1024)
    if re.fullmatch("[a-f0-9]{64}",pin) is None or _sha(m)!=pin:
        raise ValueError("pinned manifest hash mismatch")
    expected=json.loads(m)
    if set(expected.get("files",{}))!=BASE_NAMES or {p.name for p in bundle.iterdir()}!=BASE_NAMES|{"manifest.json"}:
        raise ValueError("unexpected or missing evidence")
    kept={n:read(bundle/n) for n in BASE_NAMES}
    for n,v in kept.items():
        if expected["files"][n]!=dict(sha256=_sha(v),size=len(v)):
            raise ValueError("retained evidence mismatch: "+n)
    kept["manifest.json"]=m
    if kept!=artifacts():
        raise ValueError("did not reproduce exact retained evidence")
    return dict(status="EXACT_REPLAY_MATCH",files_verified=len(kept),manifest_sha256=pin,
                execution_authority=False,simulation_only=True)


def save(path,data):
    with path.open("xb") as out:
        out.write(data)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    cmds=p.add_subparsers(dest="action",required=True)
    c=cmds.add_parser("export")
    c.add_argument("--output-dir",type=Path,required=True)
    c=cmds.add_parser("reproduce")
    c.add_argument("--bundle",type=Path,required=True)
    c.add_argument("--manifest-sha256",required=True)
    c=cmds.add_parser("scenario")
    c.add_argument("name",choices=design.CATALOG)
    c.add_argument("--hours",type=int,choices=design.HOURS,required=True)
    c.add_argument("--output",type=Path)
    a=p.parse_args(argv)
    try:
        if a.action=="export":
            files=artifacts()
            a.output_dir.mkdir()
            for n,raw in files.items():
                save(a.output_dir/n,raw)
            print(_sha(files["manifest.json"]))
        elif a.action=="reproduce":
            print(json.dumps(reproduce(a.bundle,a.manifest_sha256),sort_keys=True))
        else:
            r=campaign.simulate(a.name,a.hours)
            raw=canonical(dict(schema=TRACE,runs=[dict(name=a.name,hours=a.hours,chains=r["chains"],timeline=r["trace"])]))
            if a.output:
                save(a.output,raw)
            else:
                sys.stdout.buffer.write(raw)
    except (OSError,ValueError) as e:
        p.exit(1,f"Discriminating Observation refused: {e}\n")


if __name__=="__main__":
    main()
