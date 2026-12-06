import unittest
from copy import deepcopy

from orion.independence import campaign,design,observations,paired

class ClockCampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.experiment=campaign.Experiment("restart",8)
        cls.witness={}
        for tick in range(1,22311):
            cls.experiment.step(tick)
            if tick in (298,299,535,636,1014,1211,1624,1947,22305):
                cls.witness[tick]=deepcopy(cls.experiment.last)
        cls.sample=cls.experiment.result()

    def test_actual_post_recovery_second_relapse(self):
        p=self.sample["truth"]["power"]
        self.assertEqual(p["recoveries"],[22125])
        self.assertEqual(p["events"][-1],[22305,None,True])
        self.assertIn("power",self.witness[22305]["truth"]["hazards"])
        self.assertTrue(self.witness[298]["truth"]["forcing_edge"])
        self.assertTrue(self.witness[299]["truth"]["limiting"])

    def test_clock_unknowns_stay_non_actuating(self):
        for t,status in ((636,"ABSTAIN_TIMING"),(1211,"ABSTAIN_GUARDIAN"),(1624,"ABSTAIN_CLOCK_CONFLICT")):
            d=self.witness[t]["advisory"]["F"]
            self.assertTrue(any(x["status"]==status for x in d.values()))
            self.assertFalse(any(x["execution_authority"] for x in d.values()))
        self.assertEqual(self.sample["current_authority"],[])
        self.assertEqual(set(self.sample["chains"]),set(campaign.CHAINS))

    def test_replay_and_timing_failures_have_packet_witnesses(self):
        decisions=lambda t:self.witness[t]["observed"]["F"]["arrivals"]
        self.assertTrue(any("arrival_or_freshness_uncertain" in p["reason"] for p in decisions(535)))
        self.assertTrue(any("sequence_gap" in p["reason"] for p in decisions(1014)))
        self.assertTrue(any("acquisition_challenge_mismatch" in p["reason"] for p in decisions(1947)))
        self.assertFalse(any(set(p)&{"physical_minute","physical_second","timing_fixture","truth"} for p in decisions(535)))

    def test_negative_pair_controls_abstain(self):
        r=paired.lab()["summary"]
        self.assertEqual(r["pairs"],60)
        self.assertEqual(r["both_correct"],12)
        self.assertEqual(r["confident_wrong"],0)
        self.assertEqual(r["ambiguous_worlds"],r["ambiguous_abstentions"])

    def test_causal_budget_and_synthetic_source_cost(self):
        obs=observations.Adviser("E")
        self.assertEqual(obs.plan(1,{},True),[])
        trigger=dict(power=dict(status="HAZARD_SUPPORTED",previous="NOT_OBSERVED"))
        for t in range(2,60000):
            obs.plan(t,trigger,True)
        self.assertLessEqual(obs.metrics["window_peak"],design.P["budget"])
        self.assertGreater(obs.metrics["burst_requests"],0)
        self.assertEqual(obs.metrics["credits"],sum(obs.metrics[k]*design.P[k] for k in ("poll","primary","reference","sync")))

    def test_corrupted_persistent_budget_refused(self):
        r=campaign.simulate("restart",8,stop_at=900)
        r["state"]["advisers"]["E"]["remaining"]+=1
        with self.assertRaisesRegex(ValueError,"semantic"):
            campaign.resume(r)
        with self.assertRaises(ValueError):
            campaign.simulate("restart",8,stop_at=True)

if __name__=="__main__":
    unittest.main()
