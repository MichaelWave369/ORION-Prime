import json
import unittest

from orion.recovery import restart


class IntegratedRecoveryRestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = restart.demonstrate()

    def test_independent_cold_reconstruction_matches_uninterrupted(self):
        r = self.report
        self.assertTrue(r["simulation_only"])
        self.assertTrue(r["all_cold_runs_match"])
        self.assertTrue(r["all_planned_boundaries_observed"])
        self.assertGreaterEqual(r["independent_child_processes"], 20)
        self.assertEqual(set(r["comparisons"]), {
            "stabilization", "disagreement", "guardian_loss", "pre_relapse", "post_relapse"
        })
        for case in r["comparisons"].values():
            self.assertEqual(case["uninterrupted_sha256"], case["resumed_sha256"])
            self.assertTrue(case["resumed_in_new_process"])
            self.assertTrue(case["checkpoint_chains"])
            self.assertTrue(case["boundary_evidence"])
            self.assertTrue(case["planned_boundary_observed"])

    def test_interrupted_writer_preserves_verified_checkpoint(self):
        outcome = self.report["comparisons"]["stabilization"]["interruption"]
        self.assertEqual(outcome["writer_exit_code"], restart.INTERRUPTED_EXIT)
        self.assertEqual(outcome["staged_bytes"], 64)
        self.assertTrue(outcome["canonical_checkpoint_unchanged"])
        self.assertTrue(outcome["pending_file_preserved_through_recovery"])
        self.assertTrue(outcome["resumed_matches_uninterrupted"])
        self.assertTrue(outcome["export_import_matches_uninterrupted"])

    def test_malformed_and_resealed_refuse_without_authority(self):
        outcomes = self.report["comparisons"]["stabilization"]["refusals"]
        self.assertEqual(len(outcomes), 10)
        self.assertTrue(self.report["all_tamper_cases_refused"])
        for row in outcomes.values():
            self.assertTrue(row["passed"])
            self.assertTrue(row["original_bytes_retained_during_test"])
            self.assertEqual(row["current_authority"], [])
            self.assertEqual(row["external_effects"], 0)
        self.assertEqual(self.report["current_authority"], [])
        self.assertEqual(self.report["external_effects"], 0)

    def test_external_pin_and_semantic_binding_are_distinct(self):
        raw = restart.checkpoint("held_secondary", 72, 12)
        scenario = json.loads(raw)
        scenario["stop"] += 1
        changed = restart.canonical(scenario)
        with self.assertRaisesRegex(restart.Refused, "external_pin_mismatch"):
            restart.validate(changed, restart.digest(raw))
        with self.assertRaisesRegex(restart.Refused, "integrated_state_mismatch"):
            restart.validate(changed, restart.digest(changed))

    def test_invalid_scope_and_bounds_fail_closed(self):
        with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
            restart.checkpoint("held_secondary", 72, True)
        with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
            restart.checkpoint("held_secondary", 721, 20)
        with self.assertRaisesRegex(restart.Refused, "byte_budget"):
            restart.validate(b"x" * (restart.MAX_BYTES + 1), "0" * 64)


if __name__ == "__main__":
    unittest.main()
