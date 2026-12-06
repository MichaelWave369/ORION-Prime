"""Verify and export auditable simulation fixtures without effects or authority."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from orion.council.contracts import canonical
from . import campaign, design, forensics, restart

MANIFEST = "orion.first-witness-integrity.manifest.v1"
TRACE = "orion.first-witness-integrity.timeline.v1"
NAMES = {"campaign.json","raw-alarms.json","run-metrics.json","forensics.json",
         "restart.json","indistinguishable.json"} | {f"timeline-{i:02}.json" for i in range(1,6)}


def _sha(raw):
    return sha256(raw).hexdigest()


def slim(row):
    return {k:v for k,v in row.items() if k not in ("candidates","ablated","integrity")}


def build():
    index, previews, audit = campaign.campaign()
    metrics=[]
    for run in index["runs"]:
        metrics.append(dict(name=run["name"],hours=run["hours"],group=run["group"],metrics=run.pop("metrics")))
    timeline_files={}
    for _, trace in sorted(previews.items()):
        summary={k:v for k,v in trace.items() if k not in ("timeline","metrics")}
        for i in range(0,len(trace["timeline"]),3):
            name=f"timeline-{len(timeline_files)+1:02}.json"
            timeline_files[name]=canonical(dict(schema=TRACE,simulation_only=True,runs=[
                dict(summary,timeline=[slim(row) for row in trace["timeline"][i:i+3]])]))
    index["companion_timelines"]=list(timeline_files)
    index["companion_metrics"]="run-metrics.json"
    index["forensic_report"]="forensics.json"
    index["paired_false_certainty_challenge"]="indistinguishable.json"
    files=dict(timeline_files,**{
        "campaign.json":canonical(index),
        "raw-alarms.json":canonical(dict(schema="orion.first-witness-integrity.alarm-audit.v1",runs=audit)),
        "run-metrics.json":canonical(dict(schema="orion.first-witness-integrity.per-run-metrics.v1",runs=metrics)),
        "forensics.json":canonical(forensics.analyze()),
        "restart.json":restart.canonical(restart.demonstrate()),
        "indistinguishable.json":canonical(campaign.indistinguishable()),
    })
    if set(files)!=NAMES:
        raise ValueError("invalid evidence inventory")
    files["manifest.json"]=canonical(dict(schema=MANIFEST,baseline=design.BASE,simulation_only=True,
             execution_authority=False,files={k:dict(sha256=_sha(v),size=len(v)) for k,v in sorted(files.items())}))
    return files


def _read(path,limit=2*1024*1024):
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid evidence file type")
    with path.open("rb") as stream:
        raw=stream.read(limit+1)
    if len(raw)>limit:
        raise ValueError("evidence size cap exceeded")
    return raw


def reproduce(bundle,pin):
    kept=_read(bundle/"manifest.json",32*1024)
    if re.fullmatch("[a-f0-9]{64}",pin) is None or _sha(kept)!=pin:
        raise ValueError("external manifest SHA-256 mismatch")
    manifest=json.loads(kept)
    if set(manifest.get("files",{}))!=NAMES or {p.name for p in bundle.iterdir()}!=NAMES|{"manifest.json"}:
        raise ValueError("unknown or missing evidence entries")
    source={k:_read(bundle/k) for k in NAMES}
    for k,v in source.items():
        if manifest["files"][k]!=dict(sha256=_sha(v),size=len(v)):
            raise ValueError(f"retained digest mismatch: {k}")
    source["manifest.json"]=kept
    if build()!=source:
        raise ValueError("witness evidence replay was not byte-identical")
    return dict(status="EXACT_REPLAY_MATCH", files_verified=len(source),
                manifest_sha256=pin, simulation_only=True,execution_authority=False)


def save(path, raw):
    with path.open("xb") as f:
        f.write(raw)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    cmds=p.add_subparsers(dest="action",required=True)
    c=cmds.add_parser("export")
    c.add_argument("--output-dir",required=True,type=Path)
    c=cmds.add_parser("reproduce")
    c.add_argument("--bundle",required=True,type=Path)
    c.add_argument("--manifest-sha256",required=True)
    c=cmds.add_parser("scenario")
    c.add_argument("name",choices=design.CATALOG)
    c.add_argument("--hours",required=True,type=int,choices=design.HOURS)
    c.add_argument("--output",type=Path)
    args=p.parse_args(argv)
    try:
        if args.action=="export":
            files=build()
            args.output_dir.mkdir()
            for name,raw in files.items():
                save(args.output_dir/name,raw)
            print(_sha(files["manifest.json"]))
        elif args.action=="reproduce":
            print(json.dumps(reproduce(args.bundle,args.manifest_sha256),sort_keys=True))
        else:
            full=campaign.simulate(args.name,args.hours)
            data=canonical(dict(schema=TRACE,simulation_only=True,runs=[dict(name=args.name,
                hours=args.hours,chains=full["chains"],timeline=[slim(x) for x in full["trace"]])]))
            if args.output:
                save(args.output,data)
            else:
                sys.stdout.buffer.write(data)
    except (OSError,ValueError) as e:
        p.exit(1,f"Witness Integrity refused: {e}\n")


if __name__=="__main__":
    main()
