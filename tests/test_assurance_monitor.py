import unittest

from orion.assurance.monitor import SCHEMA, evaluate

BASE = dict(tick=20, evidence_tick=18, guardian_available=True,
            state_valid=True, transition_valid=True, evidence_consistent=True,
            sequencing_valid=True, remaining_budget=1, critical=False,
            abort_requested=False)


class MonitorTests(unittest.TestCase):
    def observe(self, **overrides):
        result = evaluate(**dict(BASE, **overrides))
        self.assertEqual(result["schema"], SCHEMA)
        self.assertIs(result["simulation_only"], True)
        self.assertIs(result["execution_authority"], False)
        return result["decision"], result["reasons"]

    def test_fresh_evidence_boundary_is_observation_only(self):
        self.assertEqual(self.observe(), ("OBSERVE", []))
        self.assertEqual(self.observe(tick=0, evidence_tick=0), ("OBSERVE", []))
        self.assertEqual(self.observe(tick=1_000_000, evidence_tick=999_998,
                                      remaining_budget=1_000_000), ("OBSERVE", []))

    def test_evidence_absence_future_and_staleness_distinct(self):
        for e, reason in [(None, "missing_evidence"), (21, "future_evidence"),
                          (17, "stale_evidence")]:
            with self.subTest(e=e):
                self.assertEqual(self.observe(evidence_tick=e), ("HOLD", [reason]))

    def test_all_failed_prerequisites_visible(self):
        self.assertEqual(self.observe(state_valid=False, transition_valid=False,
                                      evidence_tick=None, evidence_consistent=False,
                                      guardian_available=False, sequencing_valid=False,
                                      remaining_budget=0),
                         ("HOLD", ["invalid_state", "invalid_transition", "missing_evidence",
                                   "contradictory_evidence", "guardian_unavailable",
                                   "unsafe_sequence", "recovery_budget_exhausted"]))

    def test_stop_and_abort_do_not_erase_other_findings(self):
        self.assertEqual(self.observe(critical=True, guardian_available=False),
                         ("STOP", ["critical_boundary", "guardian_unavailable"]))
        self.assertEqual(self.observe(abort_requested=True, critical=True, state_valid=False),
                         ("ABORT", ["simulation_abort", "critical_boundary", "invalid_state"]))

    def test_strict_shape_and_type_validation(self):
        for change in [dict(tick=True), dict(tick=1.0), dict(evidence_tick=-1),
                       dict(evidence_tick=True), dict(tick=1_000_001),
                       dict(critical=1), dict(remaining_budget=None),
                       dict(remaining_budget=True), dict(authorized=True),
                       dict(transition_valid=[])]:
            with self.subTest(change=change):
                self.assertEqual(self.observe(**change), ("HOLD", ["invalid_input"]))
        self.assertEqual(evaluate()["reasons"], ["invalid_input"])


if __name__ == "__main__":
    unittest.main()
