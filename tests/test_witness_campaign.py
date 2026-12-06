"""Independent checks of synthetic observation and persistence scope."""
from copy import deepcopy
import unittest

from orion.council.contracts import canonical, digest
from orion.crisis import plant
from orion.witness import campaign


class WitnessCampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = campaign.simulate("held_boundary", 72)
        cls.rows = cls.result["trace"]

    def test_raw_alarm_chain_is_complete_and_separate(self):
        head = plant.ZERO
        for row in self.rows:
            head = digest(dict(prior=head,tick=row["tick"],evidence=row["raw_alarms"]))
            self.assertFalse(row["assurance"]["execution_authority"])
            self.assertNotIn("truth",row["observed"])
        self.assertEqual(head,self.result["chains"]["alarms"])
        self.assertEqual(self.result["current_authority"],[])

    def test_evidence_loss_and_relapse_are_different_outputs(self):
        changed = self.rows[17]
        self.assertEqual(changed["lineage"]["thermal"]["state"],"REJECTED")
        self.assertFalse(changed["recovery"]["relapse"])
        start = self.rows[40]
        self.assertIn("thermal", start["truth"]["true_relapse"])
        self.assertEqual(next(r["state"] for r in start["incidents"] if r["family"]=="thermal"),
                         "SUSPECTED_PHYSICAL_RELAPSE")
        self.assertIn("thermal", self.rows[43]["recovery"]["relapse"])

    def test_indistinguishable_worlds_cannot_create_recovery_claim(self):
        evidence=campaign.indistinguishable()
        self.assertNotEqual(evidence["truth_world_a"],evidence["truth_world_b"])
        self.assertTrue(evidence["observed_bytes_equal"])
        self.assertTrue(evidence["same_verdict"])
        self.assertFalse(evidence["eligible"])

    def test_removing_registry_never_reuses_prior_trust(self):
        self.assertTrue(any(r["candidates"]["E"]["declared"] for r in self.rows))
        self.assertTrue(all(not r["ablated"]["E"]["declared"] for r in self.rows))
        for row in self.rows:
            self.assertEqual(row["candidates"]["A"],row["ablated"]["A"])

    def test_pinned_prefix_resumes_and_lineage_changes_rejected(self):
        part=campaign.simulate("held_boundary",72,18)
        self.assertEqual(canonical(campaign.resume(part)),canonical(self.result))
        bad=deepcopy(part)
        bad["trace"][-1]["observed"]["frames"]["thermal"]["nodes"][-1]["kind"]="unknown"
        with self.assertRaisesRegex(ValueError,"semantic replay"):
            campaign.resume(bad)


if __name__=="__main__":
    unittest.main()
