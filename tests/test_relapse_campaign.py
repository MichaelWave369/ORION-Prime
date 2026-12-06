import unittest

from orion.relapse import associate,binding,campaign,design,paired

def measurement(arm,request,source,score,capture,receipt,seq):
    node=arm.graph[source]
    return binding.seal_measurement(request_id=request,channel="power",source=source,
                      value=score,capture=capture,receipt=receipt,sequence=seq,
                      lineage=sorted([source]+node["parents"]))

class AssociationCampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.partial=campaign.simulate("restart",8,stop_at=22412)

    def test_truth_identity_follows_physics_not_advisory(self):
        truth=self.partial["truth"]["episodes"]
        power=[e for e in truth if e["family"]=="power"]
        self.assertTrue(power[-1]["recurrence_after_healthy"])
        self.assertEqual(power[-1]["recurrence_of"],power[1]["id"])
        self.assertEqual(power[-1]["start_second"],22304)
        self.assertNotEqual(power[-1]["id"],self.partial["state"]["associations"]["E"]["state"]["power"]["archive"][-1]["id"])

    def test_evidence_digest_is_bound_to_candidate_specific_bytes(self):
        and_seen=set()
        for row in self.partial["trace"]:
            self.assertTrue(set(row.keys())>=set(("truth","observed","advisory")))
            for obs in row["observed"].values():
                for p in obs["arrivals"]:
                    and_seen.add(p["measurement_id"])
                    self.assertNotIn("physical_second",p)
                    self.assertNotIn("episode_id",p)
            for decisions in row["advisory"].values():
                for a in decisions:
                    body={k:v for k,v in a.items() if k not in ("evidence_digest","changed")}
                    # Timeout schedule hints are present before computing their evidence checksum.
                    if a["status"] in ("REFERENCE_MISSING","CLOCK_OR_BINDING_REFUSAL","DUPLICATE") and "changed" in a:
                        options=(body,dict(body,changed=a["changed"]))
                    else:
                        options=(body,)
                    self.assertIn(a["evidence_digest"],[associate.digest(x) for x in options])
                    self.assertFalse(a["execution_authority"])
        self.assertTrue(and_seen)

    def test_recovery_and_recurrence_need_two_witnesses_and_temporal_separation(self):
        arm=associate.Association("D")
        issue=60
        q="capture-1"
        arm.pending[q]=dict(id=q,family="power",issue=issue,channels=["primary","reference"],reports={},expired=False)
        a=measurement(arm,q,"primary",120,[61,62],66,1)
        b=measurement(arm,q,"reference",124,[61,62],67,1)
        before=arm.accept(66,[dict(measurement=a,role="primary")])
        self.assertEqual(before[-1]["status"],"AWAITING_CORROBORATION")
        event=arm.accept(67,[dict(measurement=b,role="reference")])[-1]
        self.assertEqual(event["status"],"NEW_EPISODE")
        self.assertEqual(len(event["evidence"]),2)
        self.assertEqual(arm.accept(68,[dict(measurement=b,role="reference")])[-1]["status"],"DUPLICATE")
        # Shadow known quiet state is used here only to isolate the recurrence branch.
        st=arm.state["power"]
        st.update(active=None,archive=[dict(id=event["incident_id"])],recovered=[22000,22002],
                  last_quiet=[22003,22005],last_capture=[22003,22005])
        with_new=[measurement(arm,"capture-2",r,120,[22008,22009],22013,2) for r in ("primary","reference")]
        recurrent=arm._pair("power",*with_new,22013,True,"DISJOINT_DISCLOSED")
        self.assertEqual(recurrent["status"],"RECURRENCE")

    def test_blinded_equivalent_observations_cannot_establish_recurrence(self):
        r=paired.lab()
        self.assertEqual(r["summary"]["exact_primary_pairs"],50)
        self.assertEqual(r["summary"]["ambiguous_worlds"],r["summary"]["abstained_ambiguous"])
        self.assertTrue(all(x["worlds"][0]["candidate"]==x["worlds"][1]["candidate"]
                            for x in r["pairs"] if x["partition"]=="equivalent"))

    def test_snapshot_semantics_reject_resealed_causal_hints(self):
        s=campaign.simulate("restart",8,900)
        s["state"]["associations"]["E"]["balance"]+=1
        with self.assertRaisesRegex(ValueError,"semantic"):
            campaign.resume(s)
        self.assertEqual(set(s["chains"]),set(campaign.CHAINS))
        self.assertEqual(s["current_authority"],[])

if __name__=="__main__":
    unittest.main()
