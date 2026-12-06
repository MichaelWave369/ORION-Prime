import json
from pathlib import Path
import unittest

from orion.council.contracts import canonical
from orion.independence.forensics import reconstruct


class TemporalForensicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved=Path(__file__).resolve().parents[1]/"docs/evidence/first-temporal-corroboration"
        cls.report=reconstruct(cls.saved)

    def test_frozen_policy_and_all_failed_gate_categories(self):
        self.assertEqual(len(self.report["prior_gates"]),21)
        self.assertEqual(self.report["failed_gate_count"],11)
        self.assertEqual(set(self.report["failures"]),{
            key for key,val in self.report["prior_gates"].items() if not val})
        self.assertFalse(self.report["execution_authority"])
        self.assertEqual(self.report["use"],"consumed_regression_only")

    def test_distinct_numerators_not_conflated_with_percentiles(self):
        f=self.report["failures"]
        self.assertEqual(f["brief_critical"]["observed"]["E"],{"eligible":7,"detected":4,"percent":57})
        self.assertEqual(f["brief_critical"]["observed"]["F"],{"eligible":7,"detected":3,"percent":42})
        self.assertEqual((f["false_independence"]["false_independence"],f["false_independence"]["evaluated"]),
                         (15,259))
        self.assertEqual(f["known_and_hidden_common_clock_detection"]["recognized"],0)
        self.assertEqual(f["duration_error"]["exact_event_attribution"],"UNKNOWN_UNRETAINED")
        self.assertEqual(f["duration_error"]["observed"]["E"],{"p90":611,"matched_samples":23})
        self.assertEqual(f["zero_false_relapse"]["observed"],{"E":2,"F":1})
        exact=self.report["exact_replayed_cases"]
        self.assertEqual(len(exact["brief_critical"]),7)
        self.assertEqual([r["claim_minute"] for r in exact["false_relapses"]],[573,31793,31800])
        for arm in "EF":
            self.assertEqual(sum(bool(r["matched_claim_minutes"][arm]) for r in exact["brief_critical"]),
                             f["brief_critical"]["observed"][arm]["detected"])

    def test_pair_ordinal_proof_and_convergence(self):
        f=self.report["failures"]
        self.assertEqual(len(f["paired_accuracy"]["unresolved_pair_ordinals"]),36)
        self.assertEqual(len(f["paired_resolution"]["unresolved_pair_ordinals"]),12)
        self.assertEqual(f["paired_resolution"]["observed"]["reference_available_worlds"],48)
        self.assertEqual([h["missing_threshold_families"] for h in f["numerical_convergence"]["failed_horizons"]],
                         [["power"],["power"],["power"]])

    def test_exact_bundle_bytes_required(self):
        raw=(self.saved/"manifest.json").read_bytes()
        members=json.loads(raw)["files"]
        portable={name:(self.saved/name).read_bytes() for name in members}
        portable["manifest.json"]=raw
        self.assertEqual(canonical(reconstruct(portable)),canonical(self.report))
        with self.assertRaisesRegex(ValueError,"retained bytes changed"):
            reconstruct(dict(portable,**{"raw-alarms.json":b"{}"}))
        with self.assertRaisesRegex(ValueError,"manifest pin mismatch"):
            reconstruct(dict(portable,**{"manifest.json":raw+b" "}))


if __name__=="__main__":
    unittest.main()
