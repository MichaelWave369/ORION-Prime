import json
import unittest

from orion.witness import restart


class WitnessColdReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = restart.demonstrate()

    def test_integrated_suite_cold_children_and_actual_boundaries(self):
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
                    "witness_lineage", "integrity",
                })
                self.assertTrue(all(len(pin) == 64 for pin in hashes.values()))

    def test_interrupted_staging_does_not_replace_verified_prior(self):
        i = next(iter(self.evidence["comparisons"].values()))["interruption"]
        self.assertEqual(i["writer_exit_code"], restart.INTERRUPTED_EXIT)
        self.assertEqual(i["staged_bytes"], 64)
        self.assertTrue(i["canonical_checkpoint_unchanged"])
        self.assertTrue(i["pending_file_preserved_through_recovery"])
        self.assertTrue(i["resumed_matches_uninterrupted"])
        self.assertTrue(i["export_import_matches_uninterrupted"])

    def test_malicious_and_damaged_fixtures_fail_closed(self):
        r = next(iter(self.evidence["comparisons"].values()))["refusals"]
        self.assertTrue(self.evidence["all_tamper_cases_refused"])
        self.assertEqual(len(r), 18)
        for row in r.values():
            self.assertTrue(row["passed"])
            self.assertEqual(row["current_authority"], [])
            self.assertEqual(row["external_effects"], 0)
        for key in ("re_sealed_provenance", "re_sealed_transport_sequence",
                    "re_sealed_graph_projection", "re_sealed_expired_evidence"):
            self.assertTrue(r[key]["frame_and_checkpoint_re_sealed"])
        self.assertTrue(r["re_sealed_scope_expansion"]["re_sealed"])
        self.assertEqual(r["re_sealed_scope_expansion"]["reason"], "scope_mismatch")
        self.assertEqual(self.evidence["current_authority"], [])
        self.assertEqual(self.evidence["external_effects"], 0)

    def test_pin_does_not_substitute_for_semantic_equality(self):
        original = restart.checkpoint("held_boundary", 72, 12)
        changed = json.loads(original)
        changed["snapshot"]["chains"]["witness_lineage"] = "0" * 64
        tampered = restart.canonical(changed)
        with self.assertRaisesRegex(restart.Refused, "external_pin_mismatch"):
            restart.validate(tampered, restart.digest(original))
        with self.assertRaisesRegex(restart.Refused, "integrated_state_mismatch"):
            restart.validate(tampered, restart.digest(tampered))

    def test_size_horizon_and_type_fail_closed(self):
        with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
            restart.checkpoint("held_boundary", 72, True)
        with self.assertRaisesRegex(restart.Refused, "scenario_bounds"):
            restart.checkpoint("held_boundary", 721, 12)
        with self.assertRaisesRegex(restart.Refused, "byte_budget"):
            restart.validate(b"x" * (restart.MAX_BYTES + 1), "0" * 64)


if __name__ == "__main__":
    unittest.main()
