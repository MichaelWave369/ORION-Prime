import unittest

from orion.recovery import campaign, design
from orion.witness import forensics as f


class WitnessForensicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = campaign.simulate("held_secondary", 72)["trace"]
        cls.events, cls.waits = f.examine(cls.rows)

    def test_reconstructs_all_frozen_score_classes(self):
        counts, waits = campaign.scoring(self.rows, "candidates", "E")
        expected = campaign.summarize(counts, waits)
        for cls in ("premature", "false_relapses", "missed_relapses", "missed_genuine",
                    "duplicate_claims", "duplicate_relapses"):
            self.assertEqual(sum(e["category"] == cls for e in self.events), expected[cls])
        self.assertEqual(self.waits, waits)

    def test_case_evidence_is_local_and_snapshot_bound(self):
        self.assertTrue(self.events)
        for e in self.events:
            self.assertIn(e["family"], design.SUBSYSTEMS)
            matching = self.rows[e["tick"] - 1]["incidents"][design.SUBSYSTEMS.index(e["family"])]
            self.assertEqual(e["incident_id"], matching["incident_id"])
            self.assertEqual(e["snapshot_sha256"], matching["snapshot_sha256"])
            self.assertTrue(e["evidence_span"]["states"])
            if e["category"].startswith("duplicate"):
                self.assertLessEqual(e["first_matching_tick"], e["tick"])
            if e["category"] == "late_matches":
                self.assertGreater(e["delay_h"], f.LIMIT)


if __name__ == "__main__":
    unittest.main()
