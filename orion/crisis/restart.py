"""Independent-process continuation of the authoritative synthetic plant only."""
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from orion.council.contracts import canonical,hex_digest
from orion.garden import model as garden
from . import checkpoint as cp,mission as m,plant,scenarios as s

SCHEMA="orion.crisis.plant-restart.v1"

def initial(mission,hours):
    s.schedule(mission,hours)
    return dict(schema=cp.SCHEMA,authority="none",mission=mission,tick=0,
          state=dict(schema=SCHEMA,baseline=s.BASE,hours=hours,world=json.loads(canonical(asdict(garden.initial()))),
                     head=plant.ZERO),fault_history=[],decision_history=[],fixture_approvals=[])

def continue_plant(payload,target):
    cp.validate(payload)
    x=payload.get("state")
    if (type(x) is not dict or set(x)!={"schema","baseline","hours","world","head"} or
        x["schema"]!=SCHEMA or x["baseline"]!=s.BASE or not hex_digest(x["head"])):
        raise ValueError("not an exact First Crisis plant checkpoint")
    hours=x["hours"]
    _,_,edges=s.schedule(payload["mission"],hours)
    if type(target) is not int or not 0<=payload["tick"]<=target<=hours:
        raise ValueError("invalid continuation target")
    w=plant.load_world(x["world"])
    previous=payload["tick"]
    if (w.breath.tick!=previous or len(payload["decision_history"])!=previous or
        (not previous and x["head"]!=plant.ZERO) or
        (previous and payload["decision_history"][-1].get("physical_chain")!=x["head"])):
        raise ValueError("plant clock/history binding")
    history=list(payload["fault_history"])
    decisions=list(payload["decision_history"])
    inert=list(payload["fixture_approvals"])
    head=x["head"]
    before=m.active_at(edges,previous-1) if previous else frozenset()
    for i in range(previous,target):
        active=m.active_at(edges,i)
        deps=plant.cascade(w,active)
        fallback=m.fallback_needed(active)
        w,_=plant.advance(w,active|deps,legacy_fallback=fallback)
        t=i+1
        head=plant.history_step(head,t,w,active,deps,fallback)
        if active!=before:
            history.append(dict(event_id=f"faults:{t}",tick=t,started=sorted(active-before),ended=sorted(before-active)))
        decisions.append(dict(event_id=f"tick:{t}",tick=t,physical_chain=head,
                              decision="held_plan_legacy_fallback" if fallback else "legacy_plant",authority="none"))
        before=active
        if t==8:
            inert.extend((dict(id="history-consumed",status="consumed",expires_tick=6),
                          dict(id="history-expired",status="expired",expires_tick=7)))
    result=dict(payload,tick=target,state=dict(x,world=json.loads(canonical(asdict(w))),head=head),
                fault_history=history,decision_history=decisions,fixture_approvals=inert)
    cp.validate(result)
    return result

def worker(path,receipt,target,scenario,hours,expected,crash):
    if expected is None and path.exists():
        raise ValueError("initial checkpoint already exists")
    payload=initial(scenario,hours) if expected is None else cp.load(path,expected)
    if payload["mission"]!=scenario or payload.get("state",{}).get("hours")!=hours:
        raise ValueError("checkpoint scenario or horizon changed")
    result=continue_plant(payload,target)
    sha=cp.save(path,result,_before_replace=(lambda:os._exit(79)) if crash else None)
    with receipt.open("xb") as f:
        f.write(canonical(dict(pid=os.getpid(),sha256=sha,physical_chain=result["state"]["head"],tick=target,
           fixture_authority_restored=False,effects_applied=0)))

def demonstrate(*,include_pids=False):
    """An isolated writer child, interrupted child, cold resume child and continuous child."""
    with TemporaryDirectory(prefix="orion-crisis-plant-") as tmp:
        root=Path(tmp)
        path=root/"interrupted.json"
        continuous=root/"continuous.json"
        scenario="heldout_water_exec"
        def child(label,dest,t,expected=None,crash=False):
            receipt=root/(label+".json")
            cmd=[sys.executable,"-m","orion.crisis","_plant-worker",str(dest),str(receipt),
                 str(t),scenario,"72"]
            if expected:cmd+=["--expected",expected]
            if crash:cmd+=["--crash-before-replace"]
            p=subprocess.run(cmd,capture_output=True,timeout=20,check=False)
            if crash:
                if p.returncode!=79 or receipt.exists():
                    raise ValueError("abort witness missing or unexpected")
                return dict(exit=p.returncode,receipt_created=False)
            if p.returncode:
                raise ValueError("plant checkpoint subprocess refused: "+p.stderr.decode("utf-8",errors="replace")[:512])
            return json.loads(receipt.read_bytes())
        a=child("prefix",path,26)
        prefix=path.read_bytes()
        interruption=child("forced_exit",path,32,a["sha256"],True)
        kept=(path.read_bytes()==prefix and len(list(root.glob(".interrupted.json.*.pending")))==1)
        r=child("cold_resume",path,72,a["sha256"])
        c=child("uninterrupted",continuous,72)
        packet=cp.load(path,r["sha256"])
        authoritative=m.run(scenario,72)["truth_sha256"]
        pids={k:d["pid"] for k,d in (("prefix",a),("cold_resume",r),("uninterrupted",c))}
        report=dict(schema=SCHEMA,scenario=scenario,split_tick=a["tick"],resumed_tick=r["tick"],authority="none",
              interrupted_before_replace=interruption,old_checkpoint_retained=kept,staged_file_ignored=kept,
              independent_successful_workers=len(set(pids.values()))==3,
              exact_checkpoint_byte_match=path.read_bytes()==continuous.read_bytes(),
              matches_authoritative_physical_chain=authoritative==r["physical_chain"]==c["physical_chain"],
              prefix_sha256=a["sha256"],resumed_sha256=r["sha256"],physical_chain=r["physical_chain"],
              fixture_approvals=packet["fixture_approvals"],fixture_authority_restored=False,effects_applied=0)
        if include_pids:
            report["local_process_id_witnesses"]=pids
        return report
