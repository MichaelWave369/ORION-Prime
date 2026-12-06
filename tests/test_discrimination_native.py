import unittest

from orion.discrimination.native import MAX_DESCRIPTOR, MAX_TOKEN, MIN_TOKEN, equivalent, rank_candidates


def row(**overrides):
    return dict(dict(separation=3, available=True, cost=1, latency=1,
                     dependency=0, critical=False), **overrides)


class NativeDiscriminationTests(unittest.TestCase):
    def rank(self, candidates):
        result = rank_candidates(candidates)
        self.assertIs(result["execution_authority"], False)
        self.assertIs(result["simulation_only"], True)
        self.assertEqual(result["ranking"][:1], [result["selected_index"]]
                         if result["selected_index"] is not None else [])
        return result

    def test_exact_equality_order_types_and_bounds(self):
        self.assertTrue(equivalent([MAX_TOKEN, MIN_TOKEN], (MAX_TOKEN, MIN_TOKEN)))
        self.assertFalse(equivalent([1, 2], [2, 1]))
        self.assertFalse(equivalent([1, 2], [1]))
        self.assertTrue(equivalent([], []))
        self.assertTrue(equivalent([MAX_TOKEN] * 1_024, [MAX_TOKEN] * 1_024))
        for invalid in ([True], [1.0], [MAX_TOKEN + 1], [MIN_TOKEN - 1], "1", [[1]], [1] * 1_025):
            with self.subTest(invalid=str(invalid)[:30]):
                self.assertFalse(equivalent(invalid, invalid))

    def test_no_available_hypothetically_discriminating_reference_abstains(self):
        result = self.rank([row(separation=0), row(available=False, separation=MAX_DESCRIPTOR)])
        self.assertEqual((result["status"], result["reason"], result["ranking"]),
                         ("ABSTAIN", "no_eligible_reference", []))

    def test_critical_weight_and_dependency_latency_cost_tiebreaks(self):
        result = self.rank([row(separation=6, dependency=1),
                            row(separation=3, critical=True, latency=2),
                            row(separation=6, cost=2), row(separation=3, critical=True),
                            row(separation=6), row(separation=1, critical=True)])
        self.assertEqual(result["status"], "SELECTED")
        self.assertEqual(result["ranking"], [3, 4, 2, 1, 0, 5])

    def test_malformed_rejects_entire_batch_without_partial_ranking(self):
        for invalid in (row(separation=True), row(dependency=-1), row(available=1),
                        row(measured_reference=99), row(cost=MAX_DESCRIPTOR + 1), dict(), None):
            result = self.rank([row(), invalid])
            self.assertEqual((result["status"], result["reason"], result["ranking"]),
                             ("REFUSED", "invalid_input", []))
        self.assertEqual(self.rank([row()] * 33)["status"], "REFUSED")


if __name__ == "__main__":
    unittest.main()
