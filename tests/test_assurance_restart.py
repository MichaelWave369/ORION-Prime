import unittest

from orion.assurance import restart


class AssuranceRestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = restart.demonstrate()

    def test_cold_process_reconstruction(self):
        r = self.record
        self.assertGreaterEqual(r["separate_child_processes"], 10)
        self.assertEqual(r["interrupted_writer_exit"], 79)
        self.assertEqual(r["staged_bytes"], 64)
        self.assertTrue(r["prior_checkpoint_unchanged"])
        self.assertTrue(r["cold_resume_matches_uninterrupted"])
        self.assertTrue(r["export_import_matches_uninterrupted"])

    def test_semantic_and_storage_refusals(self):
        refusals = self.record["refusals"]
        self.assertEqual(len(refusals), 9)
        self.assertTrue(all(row["passed"] and row["original_preserved"]
                            for row in refusals.values()))
        self.assertFalse(refusals["damaged_storage"]["pin_recomputed"])
        self.assertTrue(refusals["re_sealed_authority"]["pin_recomputed"])

    def test_cold_recovery_restores_evidence_not_authority(self):
        r = self.record
        self.assertFalse(r["interrupted_prefix_state"]["guardian_observed"])
        self.assertTrue(r["second_fault_reset_recovery"])
        for state in (r["interrupted_prefix_state"], r["final_state"]):
            self.assertEqual(state["archived_receipts"],
                             {"old-unused": "EXPIRED", "old-used": "CONSUMED"})
            self.assertEqual(state["current_authority"], [])
            self.assertEqual(state["external_effects"], 0)
        self.assertEqual({i["state"] for i in r["final_state"]["incidents"].values()},
                         {"VERIFIED_RECOVERY"})

    def test_duplicate_object_key_and_improper_bool_are_rejected(self):
        data = b'{"schema":null,"schema":null}\n'
        with self.assertRaisesRegex(restart.InvalidJournal, "duplicate_key"):
            restart.validate(data, restart.digest(data))
        event = restart._event(True, 1, "fault", "water")
        with self.assertRaisesRegex(restart.InvalidJournal, "sequence"):
            restart.seal([event])

    def test_bounded_noncanonical_and_unexpected_state(self):
        data = b"x" * (restart.MAX_BYTES + 1)
        with self.assertRaisesRegex(restart.InvalidJournal, "byte_budget"):
            restart.validate(data, restart.digest(data))
        noncanonical = b"{ }\n"
        with self.assertRaisesRegex(restart.InvalidJournal, "noncanonical"):
            restart.validate(noncanonical, restart.digest(noncanonical))
        events = [restart._event(1, 1, "fault", "water")]
        state = restart._replay(events)
        state["external_effects"] = False
        re_sealed = restart._seal_unchecked(events, state)
        with self.assertRaisesRegex(restart.InvalidJournal, "state_reconstruction_mismatch"):
            restart.validate(re_sealed, restart.digest(re_sealed))


if __name__ == "__main__":
    unittest.main()
