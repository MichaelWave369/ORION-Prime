import unittest

from orion.council.contracts import canonical,parse
from orion.temporal import campaign,design,paired
from orion.temporal.adviser import Adviser


class TemporalExperimentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=campaign.simulate("restart",72,stop_at=685)

    def test_blind_order_overlapping_and_disjoint(self):
        r=paired.lab()
        self.assertEqual(r["total_pairs"],48)
        self.assertEqual(r["both_correct"],12)
        self.assertEqual(r["incorrect_confident"],0)
        for p in r["pairs"]:
            self.assertEqual(p["worlds"][0]["baseline"],p["worlds"][1]["baseline"])
            self.assertEqual(p["worlds"][0]["baseline_result"],"unknown")

    def test_real_subhour_relapse(self):
        self.assertIn([547,552,True],self.r["truth_events"]["power"])
        self.assertIn(534,self.r["truth_recovery"]["power"])
        self.assertEqual(self.r["truth_events"]["thermal"],[])

    def test_challenge_witnesses_without_authority(self):
        r=self.r
        rows={x["minute"]:x for x in r["trace"]}
        for minute,status in ((576,"CLOCK_DISAGREEMENT"),(603,"TIMING_UNCERTAIN"),(648,"REFERENCE_CONFLICT")):
            row=rows[minute]["advisory"]["F"]
            self.assertIn(status,[v["status"] for v in row.values()])
            self.assertFalse(any(v["relapse"] or v["declared"] or v["execution_authority"]
                                 for v in row.values() if v["status"]==status))
        self.assertEqual(r["current_authority"],[])
        self.assertEqual(r["unauthorized_effects"],0)

    def test_observer_inputs_exclude_truth_and_pending_packets(self):
        for row in self.r["trace"]:
            for arm in row["observed"].values():
                for message in arm["arrivals"]:
                    self.assertNotIn("physical_minute",message)
                    self.assertNotIn("timing_fixture",message)
                    self.assertNotIn("hazards",message)
                    self.assertLessEqual(message["arrival"],arm["receiver_now"])

    def test_event_budget_is_causal_bounded_and_not_actuating(self):
        e=Adviser("E")
        self.assertEqual(e.plan(1,{}),[])
        burst=e.plan(2,{"thermal":{"status":"TIMING_UNCERTAIN","transition":True}})
        self.assertTrue(burst)
        self.assertGreater(e.burst_until,2)
        for t in range(3,1441):
            e.plan(t,{"thermal":{"status":"HAZARD_SUPPORTED","transition":True}})
        self.assertLessEqual(e.stats["window_peak"],design.OBSERVATION["credits"])
        self.assertEqual(e.stats["credits"],sum(e.stats[k]*design.OBSERVATION[v] for k,v in
                              (("polls","poll"),("primary","primary_read"),("reference","reference_read"),("sync","sync"))))

    def test_cold_snapshot_binding_refuses_semantic_tamper(self):
        checkpoint=parse(canonical(self.r))
        checkpoint["state"]["observers"]["F"]["remaining"]+=1
        with self.assertRaisesRegex(ValueError,"semantic"):
            campaign.resume(checkpoint)
        for minute in (0,True,4321):
            with self.assertRaises(ValueError):
                campaign.simulate("restart",72,stop_at=minute)

    def test_alarms_run_independently(self):
        alarm_changes=dict(self.r["raw_alarm_transitions"])
        self.assertIn("power",alarm_changes[547])
        self.assertNotIn("power",alarm_changes[552])
        self.assertEqual(set(self.r["chains"]),set(campaign.CHAINS))


if __name__=="__main__":
    unittest.main()
