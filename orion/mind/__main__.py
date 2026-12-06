"""Offline entry point for regenerating, replaying, and inspecting First Mind."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from . import data, experiment as exp, model


def bundle(path, expected):
    raw, mf = model.read(path/"model-manifest.json", 32768)
    if model.fingerprint(raw) != expected:
        raise ValueError("manifest SHA-256 does not match expected pin")
    if (type(mf) is not dict or mf.get("schema") != exp.MANIFEST or
        mf.get("model_id") != "orion.ecologist" or mf.get("version") != "0.1.0" or
        mf.get("domain") != "synthetic_first_garden" or mf.get("state") != "research" or
        mf.get("authority") != "none" or mf.get("reference_revision") != exp.BASELINE or
        mf.get("input_schema") != model.INPUT or mf.get("output_schema") != model.OUTPUT or
        mf.get("weights_schema") != model.SCHEMA or type(mf.get("files")) is not dict or
        set(mf["files"]) != set(exp.FILES)):
        raise ValueError("manifest incompatible")
    loaded = {}
    for name in exp.FILES:
        raw, obj = model.read(path/name)
        if model.fingerprint(raw) != mf["files"][name]:
            raise ValueError(f"hash mismatch: {name}")
        loaded[name] = obj
    w = model.validate(loaded["weights.json"])
    report = loaded["evaluation.json"]
    dm = loaded["dataset-manifest.json"]
    selection = mf.get("selection")
    if (type(report) is not dict or report.get("schema") != exp.REPORT or report.get("authority") != "none" or
        type(dm) is not dict or type(selection) is not dict or selection != report.get("selection") or
        selection.get("candidate") not in model.MODELS or
        selection.get("disposition") not in ("NOT_PROMOTED","RESEARCH_ADVISORY") or
        report["dataset"]["sha256"] != mf.get("dataset_rows_sha256") or
        dm.get("rows_sha256") != mf.get("dataset_rows_sha256") or dm.get("reference_revision") != exp.BASELINE):
        raise ValueError("invalid evidence bindings")
    gates = selection.get("gates")
    if (type(gates) is not dict or len(gates) != 5 or any(type(x) is not bool for x in gates.values()) or
        (selection["disposition"] == "RESEARCH_ADVISORY") != all(gates.values())):
        raise ValueError("inconsistent model admission")
    radii = report["calibration"]["radii"]
    if type(radii) is not dict or set(radii) != set(model.MODELS):
        raise ValueError("invalid calibration keys")
    for hs in radii.values():
        if type(hs) is not dict or set(hs) != {str(h) for h in data.HORIZONS} or any(
                not model.nums(v,len(data.TARGETS)) or min(v)<0 for v in hs.values()
        ):
            raise ValueError("invalid calibration shape")
    return mf,w,radii


def pin(path):
    with path.open("rb") as stream:
        raw = stream.read(32769)
    if len(raw) > 32768:
        raise ValueError("manifest too large")
    return model.fingerprint(raw)


def check_observation(obs):
    if (type(obs) is not dict or set(obs) != {"schema","domain","features","horizon_h"} or
        obs["schema"] != model.INPUT or obs["domain"] != "synthetic_first_garden" or
        type(obs["horizon_h"]) is not int or obs["horizon_h"] not in data.HORIZONS or
        (obs["features"] is not None and not model.nums(obs["features"],len(data.FEATURES),bound=1e7))):
        raise ValueError("invalid synthetic observation")
    x = obs["features"]
    if x is not None and (any(q < 0 for q in x[:len(data.SIGNALS)]) or
        x[data.FEATURES.index("unmet_metabolism_last_h")] not in (0,1) or
        sorted(x[-3:]) != [0,0,1] or abs(x[-5]**2+x[-4]**2-1) > 1e-6):
        raise ValueError("invalid telemetry units, phase or mode")
    return obs


def advisory(mf,w,radii,obs,manifest_sha,research=False):
    check_observation(obs)
    h,x = obs["horizon_h"],obs["features"]
    method = mf["selection"]["candidate"]
    reason = exp.abstention(w,radii,method,h,x)
    if not reason and mf["selection"]["disposition"] == "NOT_PROMOTED" and not research:
        reason = "model_not_promoted"
    if reason:
        payload = dict(status="ABSTAIN",reason=reason,forecasts=None,intervals=None)
    else:
        p = model.predict(w,method,h,x)
        rad = radii[method][str(h)]
        low,high = model.clip(h,[a-b for a,b in zip(p,rad)]),model.clip(h,[a+b for a,b in zip(p,rad)])
        payload = dict(status="RESEARCH_FORECAST",reason=None,forecasts=dict(zip(data.TARGETS,p)),
                       intervals={k:[a,b] for k,a,b in zip(data.TARGETS,low,high)})
    return dict(schema=model.OUTPUT,authority="none",domain=obs["domain"],model_id=mf["model_id"],
                model_version=mf["version"],model_manifest_sha256=manifest_sha,
                weights_sha256=mf["files"]["weights.json"],dataset_rows_sha256=mf["dataset_rows_sha256"],
                input_sha256=model.fingerprint(model.encode(obs)),artifact=payload,
                artifact_sha256=model.fingerprint(model.encode(payload)),horizon_h=h,
                candidate=method,disposition=mf["selection"]["disposition"],
                uncertainty="Empirical simulator-only error intervals; no formal coverage guarantee")


def cli(argv=None):
    p = ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(dest="command",required=True)
    train = cmd.add_parser("train",help="regenerate a versioned synthetic dataset and fit CPU checkpoints")
    train.add_argument("--output-dir",type=Path,required=True,help="new directory, no overwrite")
    train.add_argument("--include-rows",action="store_true")
    verify = cmd.add_parser("reproduce",help="refit and compare exact evidence bytes")
    verify.add_argument("--bundle",type=Path,required=True)
    verify.add_argument("--manifest-sha256",required=True)
    for name in ("infer","benchmark-latency"):
        sub = cmd.add_parser(name)
        sub.add_argument("--bundle",type=Path,required=True)
        sub.add_argument("--manifest-sha256",required=True)
        sub.add_argument("--observation",type=Path,required=True)
    cmd.choices["infer"].add_argument("--research-probe",action="store_true",
         help="inspect unpromoted model predictions; still observes abstentions and never grants authority")
    cmd.choices["benchmark-latency"].add_argument("--repeats",type=int,default=1000)
    cf = cmd.add_parser("counterfactual",help="deterministic synthetic lamp-only counterfactual")
    cf.add_argument("--mission",required=True)
    cf.add_argument("--tick",type=int,required=True)
    cf.add_argument("--hours",type=int,choices=data.HORIZONS,required=True)
    args = p.parse_args(argv)
    try:
        if args.command == "train":
            # Fail before training if the destination already exists.
            args.output_dir.mkdir()
            files,rows = exp.build()
            for k,raw in files.items():
                with (args.output_dir/k).open("xb") as stream:
                    stream.write(raw)
            if args.include_rows:
                with (args.output_dir/"dataset-rows.json").open("xb") as stream:
                    stream.write(model.encode(rows))
            result = dict(created=sorted(files),manifest_sha256=model.fingerprint(files["model-manifest.json"]))
        elif args.command == "counterfactual":
            result = data.counterfactual(args.mission,args.tick,args.hours)
        else:
            mf,w,radii = bundle(args.bundle,args.manifest_sha256)
            if args.command == "reproduce":
                files,_ = exp.build()
                mismatches = []
                for k,v in files.items():
                    with (args.bundle/k).open("rb") as stream:
                        if v != stream.read(len(v)+1):
                            mismatches.append(k)
                if mismatches:
                    raise ValueError("exact replay mismatch: "+", ".join(mismatches))
                result = dict(reproduced=sorted(files),manifest_sha256=args.manifest_sha256)
            else:
                _,obs = model.read(args.observation,8192)
                check_observation(obs)
                if args.command == "infer":
                    result = advisory(mf,w,radii,obs,args.manifest_sha256,args.research_probe)
                else:
                    if obs["features"] is None:
                        raise ValueError("missing telemetry")
                    result = exp.timing(w,mf["selection"]["candidate"],obs["features"],obs["horizon_h"],args.repeats)
        print(model.encode(result).decode("ascii"),end="")
        return 0
    except (OSError, ValueError, ArithmeticError, KeyError, TypeError) as exc:
        print(f"First Mind refused: {exc}",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(cli())
