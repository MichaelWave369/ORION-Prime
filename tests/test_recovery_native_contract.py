from itertools import combinations, permutations
import random
import unittest

from orion.recovery.native_contract import MAX_MASK, SCHEMA, gate

BASE = dict(streak=3, required_streak=3, qualified=True, witness_masks=(1, 2))


class RecoveryWitnessGateTests(unittest.TestCase):
    def result(self, **changes):
        result = gate(**dict(BASE, **changes))
        self.assertEqual(result["schema"], SCHEMA)
        self.assertIs(result["simulation_only"], True)
        self.assertIs(result["execution_authority"], False)
        return result["state"], result["independent_count"], result["reason"]

    def test_exact_search_avoids_greedy_false_failure(self):
        for masks in permutations((3, 1, 2)):
            self.assertEqual(self.result(witness_masks=masks), ("VERIFIED", 2, "recovery_witnessed"))

    def test_duplicates_and_common_source_do_not_inflate_count(self):
        shared = (3, 5, 9, 9)
        self.assertEqual(self.result(witness_masks=shared),
                         ("WAIT", 1, "insufficient_independent_witnesses"))
        self.assertEqual(self.result(witness_masks=()), ("WAIT", 0, "insufficient_independent_witnesses"))

    def test_gate_status_and_limits(self):
        self.assertEqual(self.result(streak=2), ("WAIT", 2, "streak_incomplete"))
        self.assertEqual(self.result(qualified=False), ("REFUSED", 2, "evidence_unqualified"))
        self.assertEqual(self.result(witness_masks=[MAX_MASK, 1 << 63]),
                         ("WAIT", 1, "insufficient_independent_witnesses"))
        self.assertEqual(self.result(streak=1_000_000, required_streak=1_000_000,
                                     min_independent=12, witness_masks=tuple(1 << i for i in range(12))),
                         ("VERIFIED", 12, "recovery_witnessed"))

    def test_invalid_input_fails_closed(self):
        for override in (dict(streak=True), dict(required_streak=0), dict(streak=1_000_001),
                         dict(qualified=1), dict(min_independent=13), dict(min_independent=False),
                         dict(witness_masks=(True, 1)), dict(witness_masks=(0,)),
                         dict(witness_masks=(1 << 64,)), dict(witness_masks=(1,) * 13),
                         dict(witness_masks="13"), dict(unknown_authority=True)):
            with self.subTest(override=override):
                self.assertEqual(self.result(**override), ("REFUSED", 0, "invalid_input"))
        self.assertEqual(gate()["reason"], "invalid_input")

    def test_randomized_crosscheck_with_independent_combinations(self):
        rng = random.Random(369)
        for _ in range(70):
            masks = tuple(rng.randint(1, 255) for _ in range(rng.randrange(13)))
            brute_force = max(n for n in range(len(masks) + 1) if any(
                not any(a & b for a, b in combinations(subset, 2))
                for subset in combinations(masks, n)
            ))
            self.assertEqual(self.result(witness_masks=masks)[1], brute_force, masks)


if __name__ == "__main__":
    unittest.main()
