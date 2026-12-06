import unittest

from orion.discrimination.references import CHANNELS, INSTRUMENTS, PHYSICAL_FIELDS, sample


def physical(**updates):
    return dict(dict.fromkeys(PHYSICAL_FIELDS, 0.0), **updates)


def observe(tick=1, view=None, faults=(), prior=None):
    return sample(tick=tick, family="thermal", physical=physical() if view is None else view,
                  faults=faults, prior=prior)


class ReferencesTests(unittest.TestCase):
    def test_nine_numeric_observations_use_signed_residuals(self):
        frame = observe(view=physical(temperature=-1.2, inflow=1.25, outflow=2.5,
                                      mass_in=1, mass_out=.4, alternate=.8))
        self.assertEqual(tuple(frame), CHANNELS)
        self.assertEqual(frame["thermal"]["value"], -1.2)
        self.assertEqual(frame["energy_flow"]["value"], -1.25)
        self.assertEqual(frame["mass_balance"]["value"], .6)
        self.assertEqual(frame["alternate_principle"]["value"], .8)
        for name, row in frame.items():
            self.assertEqual(row["observed_tick"], 1)
            self.assertEqual(row["uncertainty"], INSTRUMENTS[name].uncertainty)
            self.assertGreater(row["uncertainty"], 0)
            self.assertEqual(row["trust"], "fixture_declared")
            self.assertFalse(row["execution_authority"])

    def test_missing_numeric_operand_is_not_replaced_with_zero(self):
        frame = observe(view={"mass_in": .1, "response": 0.0})
        self.assertIsNone(frame["mass_balance"]["value"])
        self.assertIsNone(frame["mass_balance"]["observed_tick"])
        self.assertEqual(frame["mass_balance"]["status"], "missing")
        self.assertEqual(frame["equipment_response"]["value"], 0.0)
        self.assertEqual(frame["equipment_response"]["status"], "available")

    def test_independent_shift_changes_only_target_but_drift_accumulates(self):
        baseline = observe(10)
        isolated = observe(10, faults=("independent:reserve_estimate",))
        self.assertEqual([k for k in baseline if baseline[k] != isolated[k]], ["reserve_estimate"])
        self.assertEqual(isolated["reserve_estimate"]["value"], .85)
        self.assertEqual(observe(4, faults=("drift:mass_balance",))["mass_balance"]["value"], .12)
        self.assertEqual(observe(14, faults=("drift:mass_balance",))["mass_balance"]["value"], .42)

    def test_shared_domain_not_mistaken_for_separate_origins(self):
        frame = observe(faults=("shared",))
        self.assertEqual(frame["thermal"]["value"], frame["energy_flow"]["value"])
        self.assertNotEqual(frame["thermal"]["sources"], frame["energy_flow"]["sources"])
        self.assertEqual(frame["thermal"]["dependencies"], frame["energy_flow"]["dependencies"])
        self.assertEqual(frame["remote_spatial"]["value"], 0.0)
        common = observe(faults=("correlated",))
        self.assertIn("thermal.common_derived.gateway", common["thermal"]["dependencies"])
        self.assertNotIn("thermal.common_derived.gateway", common["independent_time"]["dependencies"])

    def test_missing_delay_spoof_and_origin_are_non_actuating(self):
        prior = observe(2, view=physical(temperature=.9))
        prior["thermal"]["execution_authority"] = True
        prior["thermal"]["private_oracle"] = "hidden"
        row = observe(3, faults=("delay:thermal",), prior=prior)["thermal"]
        self.assertEqual((row["value"], row["observed_tick"], row["age"], row["status"]),
                         (.9, 2, 1, "stale"))
        self.assertFalse(row["execution_authority"])
        self.assertNotIn("private_oracle", row)
        self.assertIsNone(observe(3, faults=("delay",))["thermal"]["value"])
        self.assertIsNone(observe(3, faults=("delay", "missing"), prior=prior)["thermal"]["value"])
        spoof = observe(view=physical(temperature=.9, alternate=.7), faults=("spoof", "provenance"))
        self.assertEqual(spoof["thermal"]["value"], 0.0)
        self.assertEqual(spoof["alternate_principle"]["value"], .7)
        self.assertEqual(spoof["alternate_principle"]["trust"], "unbound_origin")
        self.assertNotIn("fault", spoof["thermal"])

    def test_irreducible_complete_observed_frames_can_match(self):
        baseline = observe(10)
        divergent = physical(temperature=.8, inflow=9.1, mass_out=8, remote=.4, alternate=.99)
        self.assertNotEqual(observe(10, view=divergent), baseline)
        self.assertEqual(observe(10, view=divergent, faults=("irreducible",)), baseline)

    def test_unrecognized_or_non_finite_input_is_rejected(self):
        for view in ({"truth": 1}, {"temperature": float("nan")}, {"response": True},
                     {"inflow": float("inf")}):
            with self.subTest(view=view), self.assertRaises(ValueError):
                observe(view=view)
        for fault in ("unknown", "missing:invalid", "shared:thermal"):
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                observe(faults=(fault,))
        with self.assertRaises(ValueError):
            observe(1, prior=observe(1), faults=("delay",))


if __name__ == "__main__":
    unittest.main()
