import json
import unittest

from orion.relapse import restart


class RelapseProofColdReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = restart.demonstrate()

    def test_resume_preserves_all_chains_at_all_observed_boundaries(self):
        report = self.evidence
        self.assertTrue(report["all_cold_runs_match"])
        self.assertTrue(report["all_planned_boundaries_observed"])
        self.assertGreaterEqual(report["independent_child_processes"], 20)
        self.assertEqual(set(report["comparisons"]), set(restart.CASE_BOUNDARIES))
        for cut in report["comparisons"].values():
            self.assertTrue(cut["same_bytes_as_uninterrupted"])
            self.assertTrue(cut["all_chains_match"])
            self.assertTrue(cut["planned_boundary_observed"])
            self.assertTrue(cut["prior_checkpoint_unchanged"])
            self.assertEqual(cut["resumed_sha256"], cut["uninterrupted_sha256"])

    def test_interrupted_stage_retained_and_exact_archive_import(self):
        i = self.evidence["interruption"]
        self.assertEqual(i["writer_exit_code"], restart.INTERRUPTED_EXIT)
        self.assertEqual(i["staged_bytes"], 64)
        self.assertTrue(i["canonical_checkpoint_unchanged"])
        self.assertTrue(i["pending_file_preserved_through_recovery"])
        self.assertTrue(i["resumed_matches_uninterrupted"])
        self.assertTrue(i["export_import_matches_uninterrupted"])

    def test_refusals_do_not_restore_historical_authority(self):
        self.assertTrue(self.evidence["all_tamper_cases_refused"])
        self.assertEqual(self.evidence["current_authority"], [])
        self.assertEqual(self.evidence["external_effects"], 0)
        self.assertEqual(len(self.evidence["refusals"]), 25)
        for key in ("resealed_acquisition_interval_inner_and_outer",
                    "resealed_physical_episode_link", "resealed_advisory_acquisition"):
            self.assertTrue(self.evidence["refusals"][key]["re_sealed"])
        for case in self.evidence["refusals"].values():
            self.assertTrue(case["passed"])
            self.assertTrue(case["original_bytes_retained_during_test"])

    def test_new_external_pin_does_not_override_scope(self):
        _, (name, hours, second) = next(iter(restart.CASE_BOUNDARIES.items()))
        original = restart.checkpoint(name, hours, second)
        modified = json.loads(original)
        modified["scope"] = "disallowed-scope"
        latter = restart.canonical(modified)
        with self.assertRaisesRegex(restart.Refused, "external_pin_mismatch"):
            restart.validate(latter, restart.digest(original))
        with self.assertRaisesRegex(restart.Refused, "scope_mismatch"):
            restart.validate(latter, restart.digest(latter))

    def test_second_and_byte_bounds(self):
        _, (name, hours, _) = next(iter(restart.CASE_BOUNDARIES.items()))
        for value in (True, 0, 3600 * hours):
            with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
                restart.checkpoint(name, hours, value)
        with self.assertRaisesRegex(restart.Refused, "byte_budget"):
            restart.validate(b"x" * (restart.MAX_BYTES + 1), "0" * 64)
