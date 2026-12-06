"""Offline export/replay driver for First Recovery; no effects or authority."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from orion.council.contracts import canonical
from . import campaign, design, restart

MANIFEST = "orion.first-recovery.manifest.v1"
TIMELINE = "orion.first-recovery.timeline.v1"


def file_sha(raw):
    return sha256(raw).hexdigest()


def slim(row):
    return {k: v for k, v in row.items() if k not in ("candidates", "ablated")}


def build():
    index, preview, audit = campaign.campaign()
    metrics = [{k: v for k, v in run.items() if k in ("name", "hours", "group", "metrics")} for run in index["runs"]]
    for run in index["runs"]:
        del run["metrics"]
    preview["timeline"] = [slim(row) for row in preview["timeline"]]
    del preview["metrics"]
    index["companion_metrics"] = "run-metrics.json"
    timeline_names = [f"timeline-{i // 4 + 1:02}.json" for i in range(0, len(preview["timeline"]), 4)]
    index["companion_timelines"] = timeline_names
    files = {
        "campaign.json": canonical(index),
        "raw-alarms.json": canonical(dict(schema="orion.first-recovery.alarm-audit.v1", runs=audit)),
        "run-metrics.json": canonical(dict(schema="orion.first-recovery.per-run-metrics.v1", runs=metrics)),
        "restart.json": restart.canonical(restart.demonstrate()),
    }
    for i, name in enumerate(timeline_names):
        files[name] = canonical(dict(schema=TIMELINE, simulation_only=True,
            runs=[dict(preview, timeline=preview["timeline"][i*4:i*4+4])]))
    files["manifest.json"] = canonical(dict(schema=MANIFEST, baseline=design.BASE,
                 simulation_only=True, execution_authority=False,
                 files={name: dict(sha256=file_sha(data), size=len(data)) for name, data in sorted(files.items())}))
    return files


def read(path, limit=3 * 1024 * 1024):
    if path.is_symlink() or not path.is_file():
        raise ValueError("unexpected evidence file type")
    with path.open("rb") as source:
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("evidence file limit")
    return raw


def reproduce(bundle, pin):
    kept = read(bundle / "manifest.json", 64 * 1024)
    if re.fullmatch(r"[a-f0-9]{64}", pin) is None or file_sha(kept) != pin:
        raise ValueError("external manifest SHA-256 mismatch")
    manifest = json.loads(kept)
    names = {"campaign.json", "raw-alarms.json", "run-metrics.json", "restart.json"} | {f"timeline-{i:02}.json" for i in range(1, 5)}
    if set(manifest.get("files", {})) != names or {x.name for x in bundle.iterdir()} != names | {"manifest.json"}:
        raise ValueError("unexpected or missing evidence files")
    retained = {name: read(bundle / name) for name in names}
    for name, value in retained.items():
        if manifest["files"][name] != dict(sha256=file_sha(value), size=len(value)):
            raise ValueError(f"retained evidence digest mismatch: {name}")
    if build() != dict(retained, **{"manifest.json": kept}):
        raise ValueError("simulation evidence did not replay byte for byte")
    return dict(status="EXACT_REPLAY_MATCH", files_verified=len(names)+1, simulation_only=True,
                execution_authority=False, manifest_sha256=pin)


def save(path, raw):
    with path.open("xb") as output:
        output.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    c = sub.add_parser("export")
    c.add_argument("--output-dir", required=True, type=Path)
    c = sub.add_parser("reproduce")
    c.add_argument("--bundle", required=True, type=Path)
    c.add_argument("--manifest-sha256", required=True)
    c = sub.add_parser("scenario")
    c.add_argument("name", choices=design.CATALOG)
    c.add_argument("--hours", type=int, choices=design.HOURS, required=True)
    c.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "export":
            files = build()
            args.output_dir.mkdir()
            for name, raw in files.items():
                save(args.output_dir / name, raw)
            print(file_sha(files["manifest.json"]))
        elif args.action == "reproduce":
            print(json.dumps(reproduce(args.bundle, args.manifest_sha256), sort_keys=True))
        else:
            full = campaign.simulate(args.name, args.hours)
            report = dict(schema=TIMELINE, simulation_only=True, runs=[
                dict(name=args.name, hours=args.hours, chains=full["chains"],
                     timeline=[slim(row) for row in full["trace"]])])
            raw = canonical(report)
            if args.output:
                save(args.output, raw)
            else:
                sys.stdout.buffer.write(raw)
    except (OSError, ValueError) as error:
        parser.exit(1, f"First Recovery refused: {error}\n")


if __name__ == "__main__":
    main()
