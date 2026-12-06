import unittest

from orion.independence.physics import (
    BUFFER_CAPACITY, FastPlant, Span, convergence, forcing_at, integrated_forcing, seeded_events,
)


class ClockIndependencePhysicsTests(unittest.TestCase):
    def test_unmet_fast_service_is_actual_buffer_and_policy_outcome(self):
        p = FastPlant()
        self.assertNotIn("power", p.step(1)["raw_limits"])
        interrupted = p.step(2, {"fast_distribution": 0})
        self.assertGreater(interrupted["state"]["storage"], 0)
        self.assertEqual(interrupted["flows"]["served"], 0)
        self.assertEqual(interrupted["fast_unmet"], interrupted["flows"]["demand"])
        self.assertIn("power", interrupted["raw_limits"])
        self.assertEqual(interrupted["legacy_minute"], 0)
        self.assertFalse(interrupted["execution_authority"])
        self.assertFalse(any(interrupted["residuals"].values()))
        self.assertNotIn("power", p.step(3)["raw_limits"])

    def test_feeder_loss_exhausts_buffer_after_ten_seconds_not_at_injection(self):
        p = FastPlant()
        powered = p.step(10, {"fast_feeder": 0}, 10)
        self.assertFalse(powered["fast_hazard"])
        self.assertEqual(powered["state"]["storage"], 0)
        dry = p.step(11, {"fast_feeder": 0})
        self.assertTrue(dry["fast_hazard"])
        refill = p.step(12)
        self.assertFalse(refill["fast_hazard"])
        self.assertGreater(refill["state"]["storage"], 0)

    def test_pending_transfers_become_inherited_energy_at_minute_boundary(self):
        p = FastPlant()
        initial = p.state["slow"]
        a = p.step(58, {}, 58)
        self.assertEqual(a["state"]["posted"], 0)
        self.assertGreater(a["state"]["pending"], 0)
        self.assertEqual(a["state"]["slow"], initial)
        b = p.step(63, {}, 5)
        self.assertEqual(b["legacy_minute"], 1)
        self.assertGreater(b["state"]["posted"], 0)
        self.assertGreater(b["state"]["pending"], 0)
        self.assertEqual(b["state"]["posted"]+b["state"]["pending"], b["state"]["imported"])
        self.assertFalse(any(b["residuals"].values()))
        self.assertEqual(b["state"]["storage"], BUFFER_CAPACITY)

    def test_coupled_communications_effect_is_retained_without_authority(self):
        p = FastPlant()
        row = p.step(60, {"fast_distribution": 0}, 60)
        self.assertEqual(row["measurements"]["communications_age_minutes"], 1)
        self.assertTrue(row["fast_hazard"])
        self.assertFalse(row["execution_authority"])
        stable = p.step(120, {}, 60)
        self.assertEqual(stable["measurements"]["communications_age_minutes"], 0)

    def test_mid_minute_cold_state_and_bad_semantics(self):
        live = FastPlant()
        earlier = live.step(34, {"heat_load": 120, "fast_load": 200}, 34)
        cold = FastPlant(earlier["state"])
        self.assertEqual(live.step(77, {"fast_feeder": 100}, 43),
                         cold.step(77, {"fast_feeder": 100}, 43))
        wrong = cold.state
        wrong["minute_forcing"]["solar"] = 1
        with self.assertRaises(ValueError):
            FastPlant(wrong)
        state_before = cold.state
        with self.assertRaises(ValueError):
            cold.step(78, {"fast_distribution": True})
        self.assertEqual(cold.state, state_before)

    def test_distinct_integrators_and_declared_discontinuities(self):
        report = convergence(480)
        self.assertEqual([r["resolution"] for r in report["results"]], [1, 5, 15, 60, "edge-aware"])
        fine, _, _, coarse, edge = report["results"]
        self.assertGreater(fine["fast_unmet"], coarse["fast_unmet"])
        self.assertEqual(fine["fast_unmet"], edge["fast_unmet"])
        self.assertLess(edge["steps"], fine["steps"])
        self.assertTrue(all(not any(row["exact_residuals"].values()) for row in report["results"]))

    def test_seed_and_averaging_are_fixed_and_bounded(self):
        self.assertEqual(seeded_events(1, 1000), seeded_events(1, 1000))
        self.assertNotEqual(seeded_events(1, 1000), seeded_events(2, 1000))
        rows = (Span(10, 12, (("fast_distribution", 0),)),
                Span(11, 14, (("fast_distribution", 500),)))
        self.assertEqual(forcing_at(rows, 10), {})
        self.assertEqual(forcing_at(rows, 12), {"fast_distribution": 0})
        self.assertEqual(integrated_forcing(rows, 8, 16)["fast_distribution"], 625)


if __name__ == "__main__":
    unittest.main()
