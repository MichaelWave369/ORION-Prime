import unittest

from orion.temporal.fixtures import Span, convergence, forcing_at, integrated_forcing
from orion.temporal.plant import FAMILIES, Plant, SCALE, residuals


class TemporalPlantTests(unittest.TestCase):
    def test_nominal_integration_conserves_quantities_and_real_pressures(self):
        model = Plant()
        for minute in range(15, 72*60+1, 15):
            row = model.step(minute, {}, 15)
            self.assertEqual(set(FAMILIES), set(row["signals"]))
            self.assertFalse(any(row["residuals"].values()))
            self.assertFalse(row["execution_authority"])
            self.assertNotEqual(row["state"]["water"], 0)
        self.assertEqual(row["raw_limits"], [])
        self.assertTrue(90_000 < row["measurements"]["pressure_pa"]["habitat"] < 110_000)
        self.assertTrue(19_000 < row["measurements"]["oxygen_pa"]["habitat"] < 23_000)
        self.assertEqual(row["state"]["minute"], 72*60)

    def test_short_unpowered_condition_observable_without_reserve_exhaustion(self):
        model = Plant()
        first = model.step(1, {"power_bus": 0})
        self.assertGreater(first["state"]["battery"], 5*SCALE)
        self.assertIn("power", first["raw_limits"])
        self.assertEqual(first["flows"]["consumed"], 0)
        self.assertEqual(first["measurements"]["communications_age_minutes"], 1)
        second = model.step(2, {})
        self.assertNotIn("power", second["raw_limits"])
        self.assertEqual(second["measurements"]["communications_age_minutes"], 0)
        self.assertEqual(second["state"]["unmet_power"], first["flows"]["unmet_power"])

    def test_compound_faults_transfer_stocks_and_leave_audited_consequences(self):
        model = Plant()
        forcing = dict(leak=1000, heat_load=900, cooling=0, crop_damage=1000,
                       water_contamination=1000, water_recovery=0)
        disturbed = model.step(60, forcing, 60)
        self.assertGreater(disturbed["state"]["outside_o2"], 0)
        self.assertGreater(disturbed["state"]["contaminant"], 0)
        self.assertLess(disturbed["state"]["standing"], 240*SCALE)
        self.assertGreater(disturbed["state"]["service_heat"], 737_500*SCALE)
        sequence = model.step(75, {}, 15)
        self.assertGreater(sequence["state"]["contaminant"], 0)
        self.assertGreater(sequence["state"]["outside_o2"], 0)
        self.assertEqual(sequence["residuals"], residuals(sequence["state"]))
        self.assertFalse(any(sequence["residuals"].values()))

    def test_state_can_restart_exactly_without_sharing_dict_or_authority(self):
        model = Plant()
        a = model.step(1, {})
        endpoint = model.state
        b = Plant(endpoint)
        endpoint["minute"] += 10
        a["state"]["battery"] = 0
        self.assertEqual(model.step(16, {"mixing": 800}, 15),
                         b.step(16, {"mixing": 800}, 15))
        with self.assertRaises(ValueError):
            Plant(dict(model.state, water=0))

    def test_bad_clocks_and_non_integer_forcing_are_rejected_nonmutating(self):
        model = Plant()
        for time, forcing, dt in ((0, {}, 1), (1, {}, True), (1, {"leak": .3}, 1),
                                  (1, {"crew_override": 0}, 1), (1, {"cooling": 1001}, 1)):
            with self.assertRaises(ValueError):
                model.step(time, forcing, dt)
        self.assertEqual(model.state["minute"], 0)

    def test_forcing_averages_overlap_without_double_counting_or_lookahead(self):
        spans = (Span(1, 3, (("power_bus", 0), ("heat_load", 1000))),
                 Span(2, 4, (("power_bus", 500), ("heat_load", 100))))
        self.assertEqual(forcing_at(spans, 1), {})
        self.assertEqual(forcing_at(spans, 3), dict(power_bus=0, heat_load=1000))
        self.assertEqual(integrated_forcing(spans, 0, 5), dict(power_bus=500, heat_load=420))

    def test_convergence_fine_and_coarse_integrate_the_same_input_separately(self):
        result = convergence(4*60)
        self.assertEqual([r["resolution"] for r in result["runs"]], [1, 5, 15, 60, "adaptive"])
        for item in result["runs"]:
            self.assertFalse(any(item["absolute_residual_max"].values()))
            self.assertEqual(item["end_state"]["minute"], 4*60)
        self.assertGreaterEqual(result["runs"][0]["hazard_signal_peaks"]["power"], 100)
        self.assertIn("power", result["comparisons"][2]["first_minute_model_hazard_absent_at_resolution"])
        self.assertLess(result["runs"][-1]["steps"], result["runs"][0]["steps"])


if __name__ == "__main__":
    unittest.main()
