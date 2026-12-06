from copy import deepcopy
import unittest

from orion.council.contracts import canonical,digest
from orion.crisis import plant
from orion.discrimination import adviser,campaign,design,subhour


class DiscriminationCampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run72=campaign.simulate("held_boundary",72)
        cls.rows=cls.run72["trace"]

    def test_observations_and_raw_channels_never_grant_authority(self):
        head=plant.ZERO
        for r in self.rows:
            self.assertNotIn("truth",r["observed"])
            self.assertNotIn("injections",r["observed"])
            self.assertFalse(r["assurance"]["execution_authority"])
            self.assertTrue(r["guardian"].endswith("no_admission"))
            head=digest(dict(prior=head,tick=r["tick"],evidence=r["raw_alarms"]))
        self.assertEqual(head,self.run72["chains"]["alarms"])
        self.assertEqual(self.run72["current_authority"],[])

    def test_no_reference_keeps_primary_and_never_spends(self):
        for r in self.rows:
            for strategy in ("A","B"):
                self.assertEqual(r["no_reference"][strategy],r["candidates"][strategy])
            self.assertEqual(r["acquisition"]["no_reference"]["E"]["reads"],0)
            self.assertEqual(r["acquisition"]["no_reference"]["E"]["cost"],0)
            for s in r["selection"].values():
                self.assertGreaterEqual(s["budget_remaining"],0)
                self.assertLessEqual(s["budget_remaining"],design.BUDGET["credits_per_family"])
                self.assertLessEqual(len(s["acquired"]),2)

    def test_metadata_limited_ambiguity(self):
        out=adviser.assess(3,"thermal",{},{},"none",0,False)
        self.assertEqual(set(out["hypotheses"]),{"healthy","hazard"})
        self.assertEqual(out["cost"],0)
        self.assertFalse(out["execution_authority"])
        a=self.rows[43]
        self.assertIn("thermal",a["truth"]["brief_relapse"])
        self.assertNotIn("thermal",a["recovery"]["relapse"])

    def test_integrated_replay_rejects_resealed_reference_change(self):
        part=campaign.simulate("held_boundary",72,22)
        self.assertEqual(canonical(campaign.resume(part)),canonical(self.run72))
        changed=deepcopy(part)
        changed["trace"][-1]["observed"]["references"]["thermal"]["thermal"]["value"]=0
        with self.assertRaisesRegex(ValueError,"semantic replay"):
            campaign.resume(changed)

    def test_quarter_hour_fixture_evolves_own_state(self):
        s=subhour.evaluate()
        modes=s["methods"]
        self.assertGreater(modes["quarter_hourly"]["detected"],modes["hourly"]["detected"])
        self.assertEqual(modes["quarter_hourly"]["detected"],modes["event_advised"]["detected"])
        self.assertGreater(modes["event_advised"]["cost_units"],modes["hourly"]["cost_units"])
        self.assertLess(modes["event_advised"]["cost_units"],modes["quarter_hourly"]["cost_units"])


if __name__=="__main__":
    unittest.main()
