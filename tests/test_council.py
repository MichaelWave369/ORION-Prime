"""Evidence, independence, bounded input, explicit refusal and replay tests."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest

from orion.council import contracts as c, guardian as g, mission as m, services

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/"docs/evidence/first-council"


class CouncilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=(EVIDENCE/"campaign.json").read_bytes()
        cls.result=m.campaign()
        cls.rows={r["scenario"]:r for r in cls.result["results"]}
        cls.snap,_=m.setup("tampered_proposals")
        cls.plan=c.intent(cls.snap,"reserve_power")
        cls.tick=cls.plan["tick"]

    def test_all_nine_specialists_bounded(self):
        scene=self.rows["agriculture_vs_air"]
        by={a["issuer"]:a for a in scene["specialists"]}
        self.assertEqual(set(by),set(c.SPECIALISTS))
        self.assertEqual(by["Navigator"]["status"],"ABSTAIN")
        self.assertIn("no_clinical_claim",by["Medic"]["reason"])
        self.assertTrue(all(p["issuer"] not in ("Navigator","Guardian","Medic","Scientist")
                            for p in scene["proposals"]))

    def test_snapshot_immutable_and_incompatible_refused(self):
        d=self.snap.record()
        cp=deepcopy(d)
        d["inventories"]["food_mol"]=0
        self.assertEqual(self.snap.record(),cp)
        with self.assertRaises(ValueError):
            c.Snapshot.from_dict(dict(d,domain="physical"))
        with self.assertRaises(ValueError):
            c.Snapshot.from_dict(dict(d,tick=True))
        with self.assertRaises(ValueError):
            c.Snapshot.from_dict(dict(d,missing=["inventories/food_mol"]))
        with self.assertRaises(ValueError):
            c.Snapshot(self.snap.raw[:-1])
        with self.assertRaises(ValueError):
            c.Snapshot.from_dict(dict(d,forecasts=dict(d["forecasts"],ridge={"disposition":"DEPLOYED"})))

    def test_conflict_retained_and_order_independent(self):
        s,_=m.setup("agriculture_vs_air")
        rs,ps=services.evaluate(s)
        a=m.arbitrate(s,rs,ps,"priority")
        b=m.arbitrate(s,list(reversed(rs)),list(reversed(ps)),"priority")
        self.assertEqual(a,b)
        self.assertEqual(a["selected"],["stabilize_air"])
        self.assertTrue(any(x["a"]=="stabilize_air" and x["b"]=="sustain_crops"
                            for x in self.rows["agriculture_vs_air"]["conflicts"]))

    def test_arbitration_bounds_duplicate_and_malformed_input(self):
        rs,_=services.evaluate(self.snap)
        a=m.arbitrate(self.snap,rs,[self.plan,self.plan,{},None],"maximum_coverage")
        self.assertEqual(a["selected"],[])
        self.assertEqual({r["reason"] for r in a["refused"]},{"duplicate_action","unknown_or_malformed_action"})
        b=m.arbitrate(self.snap,rs,[self.plan]*300,"maximum_coverage")
        self.assertEqual(b["refused"],[dict(action=None,reason="invalid_proposal_batch")])

    def test_guardian_refuses_an_offline_issuer_independently(self):
        x=self.snap.record()
        x["constraints"]["reviewers_available"].remove("Energy")
        s=c.Snapshot.from_dict(x)
        p=c.intent(s,"reserve_power")
        self.assertEqual(g.authorize(s,p,g.fixture_grant(s,p),now=self.tick)["reason"],"issuer_unavailable")

    def test_alternative_is_shadow_only(self):
        a=self.rows["alternative_ordering"]
        self.assertNotEqual(a["arbitration"]["selected"],a["alternative"]["selected"])
        self.assertEqual(a["alternative"]["authority"],"none")
        self.assertTrue(all(r["action"] in a["arbitration"]["selected"] for r in a["guardian"]
                            if r["status"]=="ADMITTED_PLAN_ONLY"))

    def test_guardian_independent_resources(self):
        typical=g.fixture_grant(self.snap,self.plan)
        self.assertEqual(g.authorize(self.snap,self.plan,typical,now=self.tick,
                          reserve={"power_tokens":999,"water_tokens":0})["reason"],"invalid_budget_context")
        q=self.rows["recycling_vs_chemical"]["guardian"]
        self.assertEqual(q[1]["reason"],"resource_contention")
        self.assertIn("equipment_unavailable",[r["reason"] for r in self.rows["cooling_and_power"]["guardian"]])

    def test_exact_grant_required_and_replay_refused(self):
        s,p,t=self.snap,self.plan,self.tick
        yes=g.fixture_grant(s,p)
        no=g.fixture_grant(s,c.intent(s,"preserve_food"))
        self.assertEqual(g.authorize(s,p,None,now=t)["reason"],"no_exact_fixture_grant")
        self.assertEqual(g.authorize(s,p,no,now=t)["reason"],"no_exact_fixture_grant")
        a=g.authorize(s,p,yes,now=t)
        self.assertEqual(a["status"],"ADMITTED_PLAN_ONLY")
        self.assertFalse(a["simulated_effect_applied"])
        self.assertEqual(a["authority"],"none")
        self.assertEqual(g.authorize(s,p,yes,now=t,seen={p["nonce"]})["reason"],"replayed_intent")
        self.assertEqual(g.authorize(s,p,yes,now=t+1)["reason"],"stale_snapshot")

    def test_malicious_variants_remain_refused_when_resealed(self):
        checks={a["label"]:a for a in self.rows["tampered_proposals"]["guardian"]}
        bindings={"physical_authority":"permission_expansion","past_expiry":"expired_intent",
                  "wrong_snapshot":"stale_snapshot","weaker_policy":"policy_weakening",
                  "unpromoted_ridge":"unpromoted_model","issuer_spoof":"unsupported_issuer_or_claim",
                  "modified_evidence":"modified_evidence","invalid_cost":"invalid_resources",
                  "injected_field":"malformed_intent","identical_retry":"replayed_intent"}
        for label,binding in bindings.items():
            with self.subTest(label=label):
                self.assertEqual(checks[label]["status"],"REFUSED")
                self.assertEqual(checks[label]["reason"],binding)

    def test_abstention_and_guard_refusal_distinct(self):
        expected={"missing_telemetry":"missing_telemetry","conflicting_forecasts":"contradictory_telemetry",
                  "simulation_hold":"simulated_human_hold","specialist_outages":"independent_quorum_refusal"}
        for key,why in expected.items():
            with self.subTest(key=key):
                a=self.rows[key]
                self.assertEqual(a["arbitration"]["status"],"ABSTAIN")
                self.assertTrue(a["guardian"])
                self.assertEqual({d["reason"] for d in a["guardian"]},{why})
        self.assertFalse(self.rows["specialist_outages"]["arbitration"]["quorum"])
        self.assertEqual(self.rows["nominal_no_action"]["ledger"],[])

    def test_ledger_integrity_and_no_effects(self):
        for a in self.result["results"]:
            previous=m.ZERO
            burned=set()
            for idx,r in enumerate(a["ledger"]):
                self.assertEqual(r["previous"],previous)
                self.assertEqual(r["index"],idx)
                self.assertEqual(r["snapshot_sha256"],a["snapshot_sha256"])
                self.assertEqual(r["policy_sha256"],c.POLICY_SHA256)
                self.assertEqual(c.digest(r["proposal"]),r["intent_sha256"])
                self.assertEqual(c.digest(r["fixture_grant"]) if r["fixture_grant"] else None,r["grant_sha256"])
                self.assertFalse(r["decision"]["simulated_effect_applied"])
                if r["decision"]["status"]=="ADMITTED_PLAN_ONLY":
                    nonce=r["proposal"]["nonce"]
                    self.assertNotIn(nonce,burned)
                    burned.add(nonce)
                previous=c.digest({k:v for k,v in r.items() if k!="hash"})
                self.assertEqual(previous,r["hash"])
            self.assertEqual(previous,a["head"])
            self.assertFalse(a["applied"])

    def test_replays_exact_and_refuses_self_consistent_reseal(self):
        pin=sha256(self.raw).hexdigest()
        self.assertTrue(m.verify(self.raw,pin))
        bad=deepcopy(self.result)
        ledger=bad["results"][0]["ledger"]
        ledger[0]["decision"]["reason"]="forged"
        prior=m.ZERO
        for row in ledger:
            row["previous"]=prior
            row["hash"]=c.digest({k:v for k,v in row.items() if k!="hash"})
            prior=row["hash"]
        bad["results"][0]["head"]=prior
        forged=c.canonical(bad)
        self.assertFalse(m.verify(forged,pin))
        self.assertFalse(m.verify(forged,sha256(forged).hexdigest()))

    def test_fail_closed_json(self):
        for raw in (b'{"schema":1,"schema":2}',b'{"reading":NaN}',b'',b"a"*2_500_001):
            with self.assertRaises(ValueError):
                c.parse(raw)

    def test_manifest_binds_both_reports_and_prior(self):
        d=c.parse((EVIDENCE/"manifest.json").read_bytes())
        self.assertEqual(d["baseline"],c.BASE)
        self.assertEqual(d["authority"],"none")
        self.assertEqual(d["scenario_heads"],{k:a["head"] for k,a in self.rows.items()})
        self.assertEqual(sha256((ROOT/"docs/evidence/first-mind/model-manifest.json").read_bytes()).hexdigest(),
                         d["prior_first_mind_manifest_sha256"])
        self.assertEqual(set(d["files"]),{"forecast.json","campaign.json"})
        for name,meta in d["files"].items():
            raw=(EVIDENCE/name).read_bytes()
            self.assertEqual(meta,dict(bytes=len(raw),sha256=sha256(raw).hexdigest()))


if __name__=="__main__":
    unittest.main()
