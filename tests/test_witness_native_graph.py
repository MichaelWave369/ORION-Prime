from itertools import combinations
import random
import unittest

from orion.witness.native_graph import SCHEMA, evaluate_graph


class NativeGraphTests(unittest.TestCase):
    def graph(self, parents, witnesses):
        result = evaluate_graph(parents=parents, witnesses=witnesses)
        self.assertEqual(result["schema"], SCHEMA)
        self.assertIs(result["simulation_only"], True)
        self.assertIs(result["execution_authority"], False)
        return result

    def test_diamond_closure_and_shared_ancestor(self):
        result = self.graph([0, 1, 1, 6, 0], [1, 2, 3, 4])
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["closure_masks"], [1, 3, 5, 15, 16])
        self.assertEqual(result["witness_masks"], [3, 5, 15, 16])
        self.assertEqual(result["shared_pairs"], [[0, 1], [0, 2], [1, 2]])

    def test_repetition_correlates_even_at_bit_63(self):
        result = self.graph([0] * 64, [63, 0, 63])
        self.assertEqual(result["witness_masks"], [1 << 63, 1, 1 << 63])
        self.assertEqual(result["shared_pairs"], [[0, 2]])

    def test_cycles_fail_closed_including_disconnected_and_self_cycles(self):
        for parents, witnesses in (([1], []), ([0, 4, 2], [0]),
                                   ([1 << 63] + [1 << (k - 1) for k in range(1, 64)], [63])):
            with self.subTest(parents=parents):
                result = self.graph(parents, witnesses)
                self.assertEqual((result["status"], result["reason"]), ("REFUSED", "cycle"))
                self.assertEqual([result[k] for k in ("closure_masks", "witness_masks", "shared_pairs")],
                                 [[], [], []])

    def test_bounds_and_types_are_strict(self):
        cases = (([False], []), ([0], [False]), ([2], []), ([0], [1]),
                 ([0] * 65, []), ([0], [0] * 13), ([-1], []), ([0], [-1]),
                 ("0", [0]), ([0], "0"), (None, None))
        for parents, witnesses in cases:
            with self.subTest(parents=parents, witnesses=witnesses):
                result = self.graph(parents, witnesses)
                self.assertEqual((result["status"], result["reason"]), ("REFUSED", "invalid_input"))

    def test_generated_dags_against_iterative_ancestry_oracle(self):
        rng = random.Random(369)
        for _ in range(80):
            n = rng.randint(1, 30)
            order = list(range(n))
            rng.shuffle(order)
            adjacency = [[] for _ in order]
            for i, node in enumerate(order):
                adjacency[node] = [parent for parent in order[:i] if rng.randrange(4) == 0]
            expected = [set((node,)) for node in range(n)]
            for _ in range(n):
                for i, row in enumerate(adjacency):
                    for parent in row:
                        expected[i].update(expected[parent])
            witnesses = rng.choices(order, k=12)
            parents = [sum(1 << parent for parent in row) for row in adjacency]
            result = self.graph(parents, witnesses)
            self.assertEqual(result["closure_masks"], [sum(1 << j for j in row) for row in expected])
            self.assertEqual(result["shared_pairs"], [[a, b] for a, b in combinations(range(12), 2)
                                                      if expected[witnesses[a]] & expected[witnesses[b]]])


if __name__ == "__main__":
    unittest.main()
