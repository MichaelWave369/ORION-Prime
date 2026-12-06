"""Export and independently replay First Assurance without network or authority."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from orion.council.contracts import canonical
from . import campaign, design, restart

MANIFEST = "orion.assurance.manifest.v1"
TRACE = "orion.assurance.trace.v1"


def _sha(raw):
    return sha256(raw).hexdigest()


def detail_report(summary, timeline, alarms):
    return dict(schema=TRACE, simulation_only=True, execution_authority=False,
                runs=[dict(summary, timeline=timeline, raw_alarm_runs=alarms)])


def build():
    index, details = campaign.campaign()
    index["raw_alarm_artifact"] = "raw-alarms.json"
    index["sampled_timeline_artifact"] = "timeline.json"
    # One complete, lossless RLE record of all raw alarms, including empty spans.
    audit = dict(schema="orion.assurance.raw-alarm-audit.v1", runs=[
        dict(name=s["name"], hours=s["hours"], raw_alarm_sha256=s["raw_alarm_sha256"], spans=alarms)
        for s, _, alarms in details.values()])
    # Small representative viewer evidence; any run can be regenerated with
    # the CLI for all or only change+periodic samples.
    s, timeline, alarms = details["held_compound-72"]
    preview = detail_report(s, timeline[::max(1, (len(timeline) + 21) // 22)], alarms)
    if preview["runs"][0]["timeline"][-1]["tick"] != s["hours"]:
        preview["runs"][0]["timeline"].append(timeline[-1])
    blobs = {"campaign.json": canonical(index), "raw-alarms.json": canonical(audit),
             "restart.json": restart.canonical(restart.demonstrate()), "timeline.json": canonical(preview)}
    blobs["manifest.json"] = canonical(dict(schema=MANIFEST, base=design.BASE, simulation_only=True,
          execution_authority=False, files={name: dict(sha256=_sha(raw), size=len(raw))
                                           for name, raw in sorted(blobs.items())}))
    return blobs


def read_bounded(path, cap=2 * 1024 * 1024):
    if path.is_symlink() or not path.is_file():
        raise ValueError("unsafe or missing evidence file")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap:
        raise ValueError("evidence file limit exceeded")
    return raw


def reproduce(folder, expected):
    names = {"campaign.json", "raw-alarms.json", "restart.json", "timeline.json", "manifest.json"}
    manifest = read_bounded(folder / "manifest.json", 32 * 1024)
    if not re.fullmatch("[a-f0-9]{64}", expected) or _sha(manifest) != expected:
        raise ValueError("external manifest pin mismatch")
    if {p.name for p in folder.iterdir()} != names:
        raise ValueError("unexpected or missing package entries")
    retained = {n: read_bounded(folder / n) for n in names}
    candidate = build()
    if any(candidate[n] != retained[n] for n in names):
        raise ValueError("evidence reproduction mismatch")
    return dict(status="EXACT_REPLAY_MATCH", manifest_sha256=expected,
                files_verified=len(names), execution_authority=False, simulation_only=True)


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    cmd = sub.add_parser("export")
    cmd.add_argument("--output-dir", type=Path, required=True)
    cmd = sub.add_parser("reproduce")
    cmd.add_argument("--bundle", type=Path, required=True)
    cmd.add_argument("--manifest-sha256", required=True)
    cmd = sub.add_parser("scenario")
    cmd.add_argument("name", choices=design.CATALOG)
    cmd.add_argument("--hours", required=True, type=int, choices=(72, 369, 720))
    cmd.add_argument("--output", type=Path)
    cmd.add_argument("--full", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "reproduce":
            print(json.dumps(reproduce(args.bundle, args.manifest_sha256), sort_keys=True))
        elif args.action == "export":
            blobs = build()
            args.output_dir.mkdir()
            for name, raw in sorted(blobs.items()):
                write(args.output_dir / name, raw)
            print(_sha(blobs["manifest.json"]))
        else:
            summary, rows, alarms, _ = campaign.run(args.name, args.hours, full=args.full)
            raw = canonical(detail_report(summary, rows, alarms))
            if args.output:
                write(args.output, raw)
            else:
                sys.stdout.buffer.write(raw)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Assurance refused: {exc}\n")


if __name__ == "__main__":
    main()
