import unittest

from orion.temporal.clocks import SCHEMA, clock_bounds, clock_stamp, evaluate_clock

BASE = dict(now=40, arrival=39, stamp=42, offset_min=-7, offset_max=-7, uncertainty=0,
            max_age=6, sequence=10, previous_sequence=9, previous_arrival=38,
            source_domain=1, reference_domain=0, trusted_provenance=True,
            source_dependencies=2, reference_dependencies=1)


class TemporalClockTests(unittest.TestCase):
    def observe(self, **changes):
        result = evaluate_clock(**dict(BASE, **changes))
        self.assertEqual(result["schema"], SCHEMA)
        self.assertIs(result["simulation_only"], True)
        self.assertIs(result["execution_authority"], False)
        return result

    def test_capture_interval_uses_receiver_local_clock(self):
        for source in range(4):
            source_stamp = clock_stamp(30, source)
            for receiver in range(4):
                low, high = clock_bounds(source, receiver)
                now = clock_stamp(34, receiver)
                arrival = clock_stamp(32, receiver)
                capture = clock_stamp(30, receiver)
                result = self.observe(now=now, arrival=arrival, stamp=source_stamp,
                                      offset_min=low, offset_max=high,
                                      source_domain=source, reference_domain=receiver)
                self.assertEqual(result["status"], "FRESH")
                self.assertEqual(result["interval"], [capture, capture])

    def test_widening_uncertainty_cannot_promote_stale_or_future_to_fresh(self):
        self.assertEqual(self.observe(stamp=40)["reasons"], ["stale_capture"])
        self.assertEqual(self.observe(stamp=40, uncertainty=2)["reasons"], ["uncertain_capture_age"])
        self.assertEqual(self.observe(stamp=48)["reasons"], ["capture_after_arrival"])
        self.assertEqual(self.observe(stamp=48, uncertainty=2)["reasons"], ["uncertain_capture_order"])

    def test_challenge_binding_is_separate_from_matching_number(self):
        cases = (
            (35, 7, "FRESH", []), (36, 7, "REFUSED", ["capture_before_challenge"]),
            (35, 8, "REFUSED", ["challenge_mismatch"]),
            (35, None, "HOLD", ["missing_challenge_echo"]),
        )
        for issued, echo, status, reasons in cases:
            result = self.observe(challenge_expected=7, challenge_echo=echo, challenge_issued=issued)
            self.assertEqual((result["status"], result["reasons"]), (status, reasons))
            self.assertIs(result["challenge_verified"], status == "FRESH")
        self.assertEqual(self.observe(challenge_echo=7)["reasons"], ["unsolicited_challenge_echo"])

    def test_dependency_declaration_and_trust_limit_clock_independence(self):
        self.assertIs(self.observe()["independent_clock"], True)
        for override in (dict(reference_domain=1), dict(reference_dependencies=3),
                         dict(source_dependencies=0), dict(trusted_provenance=False)):
            self.assertIs(self.observe(**override)["independent_clock"], False)
        self.assertEqual(self.observe(trusted_provenance=False)["status"], "HOLD")

    def test_duplicate_sequence_reorder_gap_and_arrival_regression(self):
        for change, status, reason in (
            (dict(sequence=9), "REFUSED", "duplicate_sequence"),
            (dict(sequence=8), "REFUSED", "out_of_order_sequence"),
            (dict(sequence=11), "HOLD", "sequence_gap"),
            (dict(previous_arrival=40), "REFUSED", "arrival_regression"),
            (dict(arrival=41), "REFUSED", "future_arrival"),
        ):
            result = self.observe(**change)
            self.assertEqual((result["status"], result["reasons"]), (status, [reason]))

    def test_fixture_faults_do_not_change_declared_calibration(self):
        normal = clock_stamp(27, 1)
        self.assertEqual(clock_stamp(27, 1, "drift", fault_since=21), normal + 2)
        self.assertEqual(clock_stamp(27, 1, "jump", fault_since=21), normal + 8)
        self.assertEqual(clock_stamp(27, 1, "frozen", fault_since=21), clock_stamp(21, 1))
        self.assertEqual(clock_stamp(27, 1, "rollback", fault_since=21), normal - 12)
        self.assertEqual(clock_stamp(20, 1, "jump", fault_since=21), clock_stamp(20, 1))
        self.assertEqual(clock_bounds(1, uncertainty=2), (-9, -5))

    def test_malformed_input_refuses_without_interval(self):
        for change in (dict(offset_min=1), dict(stamp=True), dict(sequence=1.0),
                       dict(challenge_expected=7), dict(challenge_issued=7),
                       dict(source_dependencies=1 << 64), dict(uncertainty=-1)):
            result = self.observe(**change)
            self.assertEqual((result["status"], result["reasons"], result["interval"]),
                             ("REFUSED", ["invalid_input"], None))


if __name__ == "__main__":
    unittest.main()
