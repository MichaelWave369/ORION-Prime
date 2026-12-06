import unittest
from orion.relapse import forensics as f


class PriorClockForensics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=f.reconstruct()

    def test_gate_reconstruction(self):
        x=self.report
        self.assertEqual(len(x["failures"]),12)
        self.assertEqual(set(x["failures"]),{k for k,v in x["prior_gates"].items() if not v})
        self.assertFalse(x["execution_authority"])

    def test_exact_claims_and_misses(self):
        e=self.report["event_cases"]
        self.assertEqual([r["claim"]["second"] for r in e["false_relapses_E"]],[26275]*4)
        self.assertEqual(len({r["scenario"] for r in e["false_relapses_E"]}),4)
        self.assertEqual(sum(not r["claimed_at"] for r in e["brief_recurrences_E"]),4)

    def test_retained_denominators_and_separate_pair_scores(self):
        x=self.report["failures"]
        self.assertEqual(x["common_mode_diagnosis"]["denominator"],3994)
        self.assertEqual(x["paired_accuracy"]["denominator"],60)
        self.assertEqual(x["paired_resolution"]["denominator"],48)
        self.assertEqual(x["duration_error"]["observed"]["F"]["p90_seconds"],425)

    def test_pin_refuses_reseal(self):
        with self.assertRaisesRegex(ValueError,"manifest pin mismatch"):
            f.reconstruct({"manifest.json":b"{}"})
