import copy
import unittest

from orion.assurance.incident import IncidentEngine, RECOVERY_TICKS


def observation(marker=False, symptom=False, *, fresh=True, consistent=True):
    return dict(marker=marker, symptom=symptom, fresh=fresh, consistent=consistent)


def by_family(output):
    return {row["family"]: row for row in output["incidents"]}


class IncidentTests(unittest.TestCase):
    def test_persistent_damage_dedup_and_recovery(self):
        engine = IncidentEngine()
        onset = engine.step(1, {"power": observation(True, True)}, ["power", "power"])
        self.assertEqual(onset["raw_alarms"], ["power", "power"])
        self.assertEqual(onset["new_alerts"], ["power"])
        self.assertEqual(by_family(onset)["power"]["state"], "NEW_FAILURE")
        active = engine.step(2, {"power": observation(True, True)}, ["power"])
        self.assertEqual(by_family(active)["power"]["state"], "ACTIVE_FAULT")
        self.assertEqual(active["new_alerts"], [])
        lag = engine.step(3, {"power": observation(False, True)}, ["power"])
        row = by_family(lag)["power"]
        self.assertEqual(row["state"], "PERSISTENT_DAMAGE")
        self.assertEqual(row["id"], "power:1")
        self.assertEqual(lag["active"], [])
        self.assertIn("power", lag["abstentions"])
        self.assertIn("observation:2:power:marker", row["hypotheses"][0]["evidence"])
        for tick in range(4, 4 + RECOVERY_TICKS):
            out = engine.step(tick, {"power": observation()}, [])
            self.assertEqual(out["recovery"], ["power"] if tick == 3 + RECOVERY_TICKS else [])
        self.assertEqual(by_family(out)["power"]["state"], "VERIFIED_SUSTAINED_RECOVERY")
        self.assertEqual(engine.step(7, {"power": observation()}, [])["recovery"], [])

    def test_direct_failure_does_not_hide_in_a_dependency(self):
        engine = IncidentEngine()
        cascade = engine.step(1, {"power": observation(True, True),
                                  "thermal": observation(False, True)}, ["thermal", "power"])
        self.assertEqual(by_family(cascade)["thermal"]["state"], "CASCADING_CONSEQUENCE")
        self.assertEqual(cascade["new_alerts"], ["power"])
        second = engine.step(2, {"power": observation(True, True),
                                 "thermal": observation(True, True)}, ["power", "thermal"])
        self.assertEqual(second["new_alerts"], ["thermal"])
        self.assertEqual(second["active"], ["power", "thermal"])
        self.assertEqual(by_family(second)["thermal"]["state"], "NEW_FAILURE")

    def test_multiple_dependencies_remain_unknown_with_evidence(self):
        out = IncidentEngine().step(1, {"power": observation(True, True),
                                        "atmosphere": observation(True, True),
                                        "ecosystem": observation(False, True)}, ["ecosystem"])
        row = by_family(out)["ecosystem"]
        self.assertEqual(row["state"], "UNKNOWN_CAUSE")
        self.assertEqual({h["cause"] for h in row["hypotheses"]}, {"power", "atmosphere"})
        self.assertIn("ecosystem", out["abstentions"])
        self.assertFalse(out["execution_authority"])

    def test_missing_stale_or_contradiction_cannot_verify_recovery(self):
        engine = IncidentEngine()
        engine.step(1, {"water": observation(True, True)}, ["water"])
        engine.step(2, {"water": observation()}, [])
        stale = engine.step(3, {"water": observation(fresh=False)}, [])
        self.assertEqual(by_family(stale)["water"]["clean_streak"], 0)
        contradictory = engine.step(4, {"water": observation(consistent=False)}, ["water"])
        row = by_family(contradictory)["water"]
        self.assertEqual(row["state"], "SENSOR_ANOMALY")
        self.assertEqual(row["contradictions"], ["observation:4:water:consistent"])
        self.assertEqual(engine.step(5, {}, [])["recovery"], [])
        self.assertEqual(engine.step(6, {"water": observation()}, ["water"])["recovery"], [])
        for tick in range(7, 10):
            out = engine.step(tick, {"water": observation()}, [])
        self.assertEqual(out["recovery"], ["water"])

    def test_gaps_do_not_invent_recurrence_but_clean_transition_does(self):
        engine = IncidentEngine()
        engine.step(1, {"supervisor": observation(True, True)}, ["supervisor"])
        engine.step(2, {}, [])
        still_active = engine.step(3, {"supervisor": observation(True, True)}, ["supervisor"])
        self.assertEqual(still_active["new_alerts"], [])
        engine.step(4, {"supervisor": observation()}, [])
        recurrent = engine.step(5, {"supervisor": observation(True, False)}, ["supervisor"])
        self.assertEqual(by_family(recurrent)["supervisor"]["state"], "INTERMITTENT_RECURRENCE")
        self.assertEqual(recurrent["new_alerts"], ["supervisor"])
        for tick in range(6, 9):
            engine.step(tick, {"supervisor": observation()}, [])
        later = engine.step(9, {"supervisor": observation(True, True)}, [])
        self.assertEqual(by_family(later)["supervisor"]["recurrence_of"], "supervisor:1")
        self.assertEqual(by_family(later)["supervisor"]["id"], "supervisor:9")

    def test_invalid_inputs_rejected_without_partial_advancement(self):
        jobs = [(1, {"thermal": observation(marker=1)}, []),
                (1, {"fake": observation()}, []), (1, {}, "thermal"),
                (1, {}, None), (1, {}, ["power", None]), (True, {}, []), (2, {}, [])]
        engine = IncidentEngine()
        for args in jobs:
            with self.subTest(args=args), self.assertRaises(ValueError):
                engine.step(*args)
        self.assertEqual(engine.step(1, {}, [])["tick"], 1)
        with self.assertRaises(ValueError):
            engine.step(1, {}, [])

    def test_deterministic_replay_preserves_input(self):
        data = [{"power": observation(True, True), "thermal": observation(False, True)},
                {"integrity": observation(consistent=False)}, {}, {"power": observation()}]
        snapshot = copy.deepcopy(data)

        def replay():
            e = IncidentEngine()
            return [e.step(t, r, {"power", "thermal"}) for t, r in enumerate(data, 1)]

        self.assertEqual(replay(), replay())
        self.assertEqual(data, snapshot)


if __name__ == "__main__":
    unittest.main()
