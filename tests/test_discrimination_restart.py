import json
import unittest

from orion.discrimination import restart


class DiscriminationColdReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = restart.demonstrate()

    def test_independent_children_reproduce_all_eight_chains(self):
        e = self.evidence
        self.assertTrue(e["all_cold_runs_match"])
        self.assertTrue(e["all_planned_boundaries_observed"])
        self.assertGreaterEqual(e["independent_child_processes"], 25)
        self.assertEqual(e["scope"], restart.SCOPE)
        self.assertEqual(set(e["comparisons"]), set(restart.CASE_BOUNDARIES))
        for comparison in e["comparisons"].values():
            self.assertTrue(comparison["resumed_in_new_process"])
            self.assertTrue(comparison["same_bytes_as_uninterrupted"])
            self.assertEqual(comparison["uninterrupted_sha256"], comparison["resumed_sha256"])
            for hashes in (comparison["checkpoint_chains"], comparison["resulting_chains"]):
                self.assertEqual(set(hashes), {
                    "packet", "physical", "incident", "alarms", "recovery",
                    "witness_lineage", "integrity", "observation_selection",
                })
                self.assertTrue(all(len(pin) == 64 for pin in hashes.values()))

    def test_interrupted_publication_and_exact_import(self):
        entry = next(iter(self.evidence["comparisons"].values()))["interruption"]
        self.assertEqual(entry["writer_exit_code"], restart.INTERRUPTED_EXIT)
        self.assertEqual(entry["staged_bytes"], 64)
        self.assertTrue(entry["canonical_checkpoint_unchanged"])
        self.assertTrue(entry["pending_file_preserved_through_recovery"])
        self.assertTrue(entry["resumed_matches_uninterrupted"])
        self.assertTrue(entry["export_import_matches_uninterrupted"])

    def test_resealed_observation_and_permission_history_fail_closed(self):
        r = next(iter(self.evidence["comparisons"].values()))["refusals"]
        self.assertTrue(self.evidence["all_tamper_cases_refused"])
        self.assertGreaterEqual(len(r), 22)
        for row in r.values():
            self.assertTrue(row["passed"])
            self.assertEqual(row["current_authority"], [])
            self.assertEqual(row["external_effects"], 0)
        self.assertEqual(r["re_sealed_scope_expansion"]["reason"], "scope_mismatch")
        self.assertEqual(r["re_sealed_selection_chain"]["reason"], "integrated_state_mismatch")
        self.assertEqual(r["re_sealed_observation_mask"]["reason"], "integrated_state_mismatch")
        self.assertEqual(self.evidence["current_authority"], [])
        self.assertEqual(self.evidence["external_effects"], 0)

    def test_matching_hash_is_not_semantic_validation(self):
        name, hours, stop = next(iter(restart.CASE_BOUNDARIES.values()))
        original = restart.checkpoint(name, hours, stop)
        changed = json.loads(original)
        changed["snapshot"]["chains"]["observation_selection"] = "0" * 64
        tampered = restart.canonical(changed)
        with self.assertRaisesRegex(restart.Refused, "external_pin_mismatch"):
            restart.validate(tampered, restart.digest(original))
        with self.assertRaisesRegex(restart.Refused, "integrated_state_mismatch"):
            restart.validate(tampered, restart.digest(tampered))

    def test_size_horizon_and_type_fail_closed(self):
        name, hours, stop = next(iter(restart.CASE_BOUNDARIES.values()))
        with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
            restart.checkpoint(name, hours, True)
        with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
            restart.checkpoint(name, restart.MAX_HOURS + 1, stop)
        with self.assertRaisesRegex(restart.Refused, "byte_budget"):
            restart.validate(b"x" * (restart.MAX_BYTES + 1), "0" * 64)
