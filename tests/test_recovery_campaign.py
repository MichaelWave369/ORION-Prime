"""Independently inspect comparative and integrated recovery evidence boundaries."""
from copy import deepcopy
import unittest

from orion.council.contracts import canonical, digest
from orion.crisis import plant
from orion.recovery import campaign, design, witnesses


class RecoveryCampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.complete = campaign.simulate("held_secondary", 72)
        cls.rows = cls.complete["trace"]

    def test_truth_is_not_part_of_observed_rows(self):
        for row in self.rows:
            self.assertNotIn("truth", row["observed"])
            self.assertNotIn("injections", row["observed"])
            self.assertNotIn("hazards", row["observed"])
            self.assertEqual(set(row["candidates"]), set(design.METHODS))
            self.assertFalse(row["assurance"]["execution_authority"])
            self.assertTrue(row["guardian"].endswith("no_admission"))
            self.assertTrue(all(not i["execution_authority"] for i in row["incidents"]))
        self.assertEqual(self.complete["current_authority"], [])

    def test_raw_alarm_chain_is_exact(self):
        chain = plant.ZERO
        for row in self.rows:
            chain = digest(dict(prior=chain, tick=row["tick"], evidence=row["raw_alarms"]))
        self.assertEqual(self.complete["chains"]["alarms"], chain)

    def test_apparent_restoration_then_relapse_is_observable(self):
        self.assertTrue(any("thermal" in r["truth"]["true_recovery"] for r in self.rows))
        self.assertTrue(any("thermal" in r["truth"]["true_relapse"] for r in self.rows))
        self.assertTrue(any("thermal" in r["recovery"]["relapse"] for r in self.rows))
        self.assertTrue(any(r["guardian"].startswith("unavailable") for r in self.rows))
        self.assertTrue(any("thermal" in r["truth"]["equipment_restored"]
                            and "thermal" in r["truth"]["hazards"] for r in self.rows))

    def test_correlated_proxy_is_not_a_new_independent_source(self):
        row = self.rows[27]["observed"]["witnesses"]["thermal"]
        adjusted = witnesses.ablate(row)
        expected = set(adjusted["environment"]["sources"] + adjusted["dependents"]["sources"])
        self.assertEqual(set(adjusted["equipment"]["sources"]), expected)
        self.assertEqual(adjusted["environment"], row["environment"])
        self.assertNotEqual(adjusted["equipment"]["sources"], row["equipment"]["sources"])

    def test_resume_verifies_complete_prefix_and_chains(self):
        original = campaign.simulate("held_secondary", 72, 33)
        self.assertEqual(canonical(campaign.resume(original)), canonical(self.complete))
        modified = deepcopy(original)
        modified["trace"][9]["observed"]["sample_tick"] -= 1
        with self.assertRaisesRegex(ValueError, "failed semantic replay"):
            campaign.resume(modified)
        modified = deepcopy(original)
        modified["chains"]["recovery"] = "2" * 64
        with self.assertRaisesRegex(ValueError, "failed semantic replay"):
            campaign.resume(modified)


if __name__ == "__main__":
    unittest.main()
