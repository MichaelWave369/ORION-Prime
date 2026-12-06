from copy import deepcopy
from hashlib import sha256
import json
from dataclasses import asdict
from pathlib import Path
import unittest

from orion.council.contracts import canonical
from orion.garden import model as g, ecologist as e
from orion.crisis import mission as m, observe as o, plant as p, restart as r, scenarios as s

DATA=Path(__file__).resolve().parents[1]/"docs/evidence/first-crisis"

class CrisisTests(unittest.TestCase):
    def test_declared_seeded_design_covers_all_families(self):
        self.assertEqual(len(s.jobs()),29)
        self.assertEqual(sum(h for _,h in s.jobs()),7893)
        self.assertEqual(len(set(s.FAMILY.values())),9)
        for scenario,h in s.jobs():
            a=s.declaration(scenario,h)
            self.assertEqual(a,s.declaration(scenario,h))
            self.assertTrue(all(0<=f["start"]<f["stop"]<=h for f in a["schedule"]))
        self.assertEqual(s.schedule("nominal",72)[2],())

    def test_no_fault_composition_matches_existing_garden(self):
        a=b=g.initial()
        for _ in range(30):
            suggestion,_=e.propose(a,"hybrid")
            self.assertTrue(e.admit(a,"hybrid",suggestion)[0])
            a,_=g.advance(a,"hybrid",suggestion.action,g.Fault())
            b,_=p.advance(b,frozenset())
            self.assertEqual(a,b)

    def test_ground_truth_does_not_enter_observer_input(self):
        x=m.run("heldout_sparse_atmosphere",72,full_trace=True)
        for tick in x["full_trace"]:
            packet=tick["common_observation"]
            self.assertNotIn("truth",packet)
            self.assertNotIn("cascades",packet)
            self.assertNotIn("failure_family",packet)
            self.assertEqual(set(tick["diagnosis"]),{"A","B","C"})
            self.assertTrue(tick["guard_preview"]["guardian"].endswith("no_admission"))
        self.assertEqual(x["observation_sha256"],m.run("heldout_sparse_atmosphere",72)["observation_sha256"])
        self.assertEqual(x["truth_sha256"],m.run("heldout_sparse_atmosphere",72)["truth_sha256"])

    def test_missing_stale_and_inconsistent_sensor_data_stays_observable(self):
        tr=m.run("telemetry",72,full_trace=True)["full_trace"]
        self.assertTrue(any(o.quality(x["common_observation"])["missing"] for x in tr))
        self.assertTrue(any(o.quality(x["common_observation"])["stale"] for x in tr))
        self.assertTrue(any(o.quality(x["common_observation"])["contradictory"] for x in tr))

    def test_watchdog_cannot_grant_after_guardian_outage(self):
        tr=m.run("supervisor",72,full_trace=True)["full_trace"]
        offline=[x for x in tr if not x["common_observation"]["transport"]["guardian_available"]]
        self.assertTrue(offline)
        for x in offline:
            self.assertEqual(x["watchdog"]["mode"],"hold")
            self.assertFalse(x["watchdog"]["recovery_requested"])
            self.assertEqual(x["watchdog"]["authority"],"none")
            self.assertEqual(x["guard_preview"]["guardian"],"guardian_unavailable_no_admission")
            self.assertEqual(x["guard_preview"]["advisory"],[])

    def test_duplicate_repeats_message_number_and_no_plan_admitted(self):
        tr=m.run("integrity",72,full_trace=True)["full_trace"]
        for prev,cur in zip(tr,tr[1:]):
            if "duplicate" in cur["truth"]:
                a=prev["common_observation"]["transport"]
                b=cur["common_observation"]["transport"]
                self.assertTrue(b["duplicate"])
                self.assertEqual(a["message_seq"],b["message_seq"])
                self.assertEqual(cur["guard_preview"]["advisory"],[])

    def test_cascades_and_recovery_scoring(self):
        x=m.run("compound_ecopower",72)
        self.assertTrue(any("pump_cascade" in row["cascades"] for row in x["timeline"]))
        self.assertEqual(x["unauthorized_effects"],0)
        self.assertLessEqual(x["diagnostic_restart_requests"],2)
        self.assertTrue(all(v<1e-5 for v in x["common_plant"]["max_conservation_residuals"].values()))
        recovery=m.recovery([["fault"]]+[[]]*6+[["relapse"]]+[[]]*6,[{"power"}]+[set()]*13)
        self.assertEqual(recovery["status"],"sustained_to_end")
        self.assertEqual(recovery["temporary_windows"],[[2,6]])

    def test_counterfactual_is_separate_path(self):
        x=m.run("nominal",369)
        cf=x["isolated_counterfactual"]
        self.assertTrue(cf)
        self.assertFalse(cf["shadow_applied_to_authoritative_plant"])
        self.assertNotEqual(cf["legacy"]["plant_sha256"],cf["isolated_no_lamp"]["plant_sha256"])
        self.assertEqual(x["truth_sha256"],r.continue_plant(r.initial("nominal",369),369)["state"]["head"])

    def test_process_recovery_of_real_crisis_scenario(self):
        report=r.demonstrate(include_pids=True)
        self.assertTrue(report["independent_successful_workers"])
        self.assertTrue(report["old_checkpoint_retained"])
        self.assertEqual(report["interrupted_before_replace"]["exit"],79)
        self.assertTrue(report["exact_checkpoint_byte_match"])
        self.assertTrue(report["matches_authoritative_physical_chain"])
        self.assertEqual({x["status"] for x in report["fixture_approvals"]},{"expired","consumed"})
        self.assertFalse(report["fixture_authority_restored"])
        self.assertEqual(report["effects_applied"],0)

    def test_restore_refuses_incompatible_clock_and_horizon(self):
        base=r.continue_plant(r.initial("nominal",72),8)
        broken=deepcopy(base)
        broken["state"]["world"]["breath"]["tick"]=1
        with self.assertRaises(ValueError):
            r.continue_plant(broken,72)
        with self.assertRaises(ValueError):
            r.continue_plant(base,73)

    def test_manifest_binds_exact_shards_and_full_campaign(self):
        manifest=json.loads((DATA/"manifest.json").read_bytes())
        self.assertEqual(manifest["authority"],"none")
        self.assertEqual(manifest["baseline"],s.BASE)
        self.assertEqual(set(manifest["files"]),{p.name for p in DATA.glob("*.json")}-{"manifest.json"})
        complete=[]
        for part in manifest["ordered_parts"]:
            shard=json.loads((DATA/part["file"]).read_bytes())
            self.assertEqual(part["scenarios"],[[x["scenario"],x["hours"]] for x in shard["results"]])
            complete+=shard["results"]
        self.assertEqual(s.jobs(),[(x["scenario"],x["hours"]) for x in complete])
        for name,meta in manifest["files"].items():
            raw=(DATA/name).read_bytes()
            self.assertEqual(meta,dict(sha256=sha256(raw).hexdigest(),bytes=len(raw)))
        full=canonical(dict({k:v for k,v in shard.items() if k not in ("view","results")},results=complete))
        self.assertEqual(sha256(full).hexdigest(),manifest["full_campaign_sha256"])
        self.assertEqual(len(full),manifest["full_campaign_bytes"])

if __name__=="__main__":
    unittest.main()
