"""Run or verify First Council's read-only simulation evidence."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

from . import contracts as c, mission as m

MANIFEST="orion.first-council-evidence.v1"

def read(path, limit=2_500_000):
    with open(path,"rb") as f:
        raw=f.read(limit+1)
    if not 0<len(raw)<=limit:
        raise ValueError("input exceeds evidence limit")
    return raw

def artifacts():
    from .forecast import build
    camp=m.campaign()
    files={"campaign.json":c.canonical(camp),"forecast.json":c.canonical(build())}
    manifest=dict(schema=MANIFEST,authority="none",baseline=c.BASE,policy_sha256=c.POLICY_SHA256,
        files={k:{"sha256":sha256(v).hexdigest(),"bytes":len(v)} for k,v in files.items()},
        prior_first_mind_manifest_sha256="4c8d0caca15af5be78e78a24ebc00ae68e19565a09b04a0b56954c7c0b98a8ad",
        scenario_heads={r["scenario"]:r["head"] for r in camp["results"]})
    files["manifest.json"]=c.canonical(manifest)
    return files

def validate_bundle(path,expected):
    raw=read(path/"manifest.json",65536)
    if not c.hex_digest(expected) or sha256(raw).hexdigest()!=expected:
        raise ValueError("manifest does not match caller pin")
    for k,v in artifacts().items():
        if read(path/k)!=v:
            raise ValueError(f"exact replay mismatch: {k}")

def main(argv=None):
    parser=ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    scene=sub.add_parser("scenario")
    scene.add_argument("name",choices=m.FIXTURES)
    sub.add_parser("campaign")
    sub.add_parser("forecast")
    for name in ("campaign","forecast","scenario"):
        sub.choices[name].add_argument("--output",type=Path)
    export=sub.add_parser("export")
    export.add_argument("--output-dir",type=Path,required=True)
    replay=sub.add_parser("reproduce")
    replay.add_argument("--bundle",type=Path,required=True)
    replay.add_argument("--manifest-sha256",required=True)
    verify=sub.add_parser("verify-campaign")
    verify.add_argument("file",type=Path)
    verify.add_argument("--sha256",required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=="export":
            # Do not overwrite a prior evidence output even when it is partial.
            args.output_dir.mkdir()
            files=artifacts()
            for k,v in files.items():
                with (args.output_dir/k).open("xb") as f:
                    f.write(v)
            out=c.canonical(dict(manifest_sha256=sha256(files["manifest.json"]).hexdigest(),
                                 files=sorted(files),authority="none"))
        elif args.command=="reproduce":
            validate_bundle(args.bundle,args.manifest_sha256)
            out=c.canonical(dict(status="EXACT_REPLAY_MATCH",authority="none",effects_applied=0,
                                 manifest_sha256=args.manifest_sha256))
        elif args.command=="verify-campaign":
            if not m.verify(read(args.file),args.sha256):
                raise ValueError("campaign hash or exact cold replay mismatch")
            out=c.canonical(dict(status="EXACT_CAMPAIGN_MATCH",authority="none",effects_applied=0))
        else:
            if args.command=="scenario":
                out=c.canonical(m.run(args.name))
            elif args.command=="campaign":
                out=c.canonical(m.campaign())
            else:
                from .forecast import build
                out=c.canonical(build())
            if args.output:
                with args.output.open("xb") as f:
                    f.write(out)
                out=c.canonical(dict(sha256=sha256(out).hexdigest(),bytes=len(out),authority="none"))
        sys.stdout.buffer.write(out)
        return 0
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError,RecursionError) as e:
        print(f"First Council refused: {e}",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
