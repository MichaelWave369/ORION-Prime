from copy import deepcopy
import unittest

from orion.relapse.physics import (
    EpisodeTracker, FAMILIES, HEALTHY_SECONDS, _digest, duration_analysis,
)


def scores(*hazards):
    return {family: 100 if family in hazards else 0 for family in FAMILIES}


class RelapsePhysicsTests(unittest.TestCase):
    def test_prior_duration_reproduced_and_independently_explained(self):
        result = duration_analysis()
        self.assertEqual(result["counts"], dict(reference=108, legacy_weighted=118,
            reconstructed=108, direct_fine=108, replayed_legacy_weighted=118))
        self.assertTrue(result["same_hazard_seconds"])
        self.assertEqual(result["prior_difference"], 10)
        self.assertEqual(result["corrected_difference"], 0)
        self.assertEqual(result["aggregate_flow_disagreements"], [])
        row, = result["interval_contributions"]
        self.assertEqual((row["start"], row["end_exclusive"]), (2557, 2570))
        self.assertEqual(row["extra_old_seconds"], list(range(2557, 2567)))

    def test_overlap_same_episode_consequence_and_censoring(self):
        t = EpisodeTracker(scope="run_1", subsystems={"power": "buffer"})
        t.step(1, scores("power"), active_faults={"power": "feeder"})
        t.step(2, scores("power", "water"))
        t.step(3, scores("water"), active_faults={"water": ("spill", "spill")})
        output = t.finish()
        p, w = output["episodes"]
        self.assertEqual((p["start_second"], p["end_second"], p["duration_seconds"]),
                         (1, 3, 2))
        self.assertEqual((p["subsystem"], p["active_fault_seconds"], p["consequence_seconds"]),
                         ("buffer", 1, 1))
        self.assertEqual(p["overlapping_episode_ids"], [w["id"]])
        self.assertEqual(w["overlapping_episode_ids"], [p["id"]])
        self.assertIsNone(w["end_second"])
        self.assertTrue(w["censored"])
        self.assertEqual(w["observed_end_exclusive"], 4)
        self.assertEqual(w["seen_faults"], ["spill"])
        self.assertTrue(output["evaluator_only"])
        self.assertFalse(output["execution_authority"])
        with self.assertRaises(ValueError):
            t.finish(4)

    def test_exact_six_hour_boundary_arm_and_prior_episode_identity(self):
        for span, expected in ((HEALTHY_SECONDS-1, False), (HEALTHY_SECONDS, True)):
            with self.subTest(span=span):
                t = EpisodeTracker(scope="same")
                t.step(1, scores("power"))
                while t.finish()["last_second"] < span+1:
                    at = t.finish()["last_second"]
                    dt = min(60, span+1-at)
                    t.step(at+dt, scores(), dt=dt)
                t.step(span+2, scores("power"))
                old, new = t.finish()["episodes"]
                self.assertEqual(new["prior_healthy_seconds"], span)
                self.assertIs(new["recurrence_after_healthy"], expected)
                self.assertEqual(new["recurrence_of"], old["id"])

    def test_persistent_replay_same_ids_and_untrusted_resealing_rejected(self):
        t = EpisodeTracker(2)
        t.step(1, scores("power", "thermal"), active_faults={"power": True})
        t.step(2, scores("thermal"))
        s = t.persistent()
        r = EpisodeTracker.restore(s)
        for i in (3, 4, 5):
            expected = t.step(i, scores("power", "thermal") if i != 3 else scores())
            self.assertEqual(r.step(i, scores("power", "thermal") if i != 3 else scores()), expected)
        self.assertEqual(r.finish(), t.finish())
        bad = deepcopy(s)
        bad["completed"][0]["overlapping_episode_ids"] = []
        bad["sha256"] = _digest({k: v for k, v in bad.items() if k != "sha256"})
        with self.assertRaises(ValueError):
            EpisodeTracker.restore(bad)

    def test_missing_truth_not_healthy_and_coarse_endpoint_marked(self):
        t = EpisodeTracker()
        with self.assertRaises(ValueError):
            t.step(1, {"power": 0})
        with self.assertRaises(ValueError):
            t.step(1, scores(), active_faults={"fake": ["x"]})
        self.assertEqual(t.finish()["last_second"], 0)
        t.step(3, scores("power"), dt=3)
        a, = t.finish()["episodes"]
        self.assertEqual(a["duration_seconds"], 3)
        self.assertEqual(a["endpoint_assumed_seconds"], 3)


if __name__ == "__main__":
    unittest.main()
