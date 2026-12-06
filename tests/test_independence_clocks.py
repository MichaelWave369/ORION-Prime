import random
import unittest

from orion.independence.clocks import (ALL_KINDS, analyze_dependencies, clock_interval,
                                       clock_stamp, pair_intervals)


def row(kind, *parents, complete=True):
    return dict(kind=kind, parents=list(parents), complete=complete)


def clean_registry():
    registry = {}
    for clock in ("left", "right"):
        for kind in ALL_KINDS:
            registry[f"{clock}.{kind}"] = row(kind)
        registry[clock] = row("endpoint", *(f"{clock}.{kind}" for kind in ALL_KINDS))
    return registry


class ClockIndependenceTests(unittest.TestCase):
    def test_all_required_categories_and_extra_irrelevant_unknown(self):
        registry = clean_registry()
        registry["disjoint-missing-branch"] = row("endpoint", "unknown-elsewhere")
        result = analyze_dependencies(registry, "left", "right")
        self.assertEqual(result["status"], "DISJOINT_DISCLOSED")
        self.assertIs(result["execution_authority"], False)
        self.assertEqual(len(result["left_nodes"]), len(ALL_KINDS) + 1)
        del registry["left.power"]
        result = analyze_dependencies(registry, "left", "right")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["left_unknown"], ["left.power"])
        self.assertEqual(result["left_missing_kinds"], ["power"])

    def test_transitive_dependency_overrides_distinct_clock_names(self):
        registry = clean_registry()
        registry["shared.battery"] = row("power")
        registry["left.oscillator"]["parents"].append("shared.battery")
        registry["right.calibration"]["parents"].append("shared.battery")
        registry["left.acquisition"]["complete"] = False
        result = analyze_dependencies(registry, ["left"], ["right"])
        self.assertEqual(result["status"], "SHARED")
        self.assertEqual(result["shared_nodes"], ["shared.battery"])
        self.assertEqual(result["shared_kinds"], ["power"])
        self.assertEqual(result["left_incomplete"], ["left.acquisition"])

    def test_different_endpoints_without_resource_declarations_are_unknown(self):
        registry = {"A": row("endpoint"), "B": row("endpoint")}
        result = analyze_dependencies(registry, "A", "B")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(set(result["left_missing_kinds"]), set(ALL_KINDS))
        self.assertEqual(analyze_dependencies(registry, "C", "B")["left_unknown"], ["C"])

    def test_registry_insertion_order_ignored_and_cycles_refuse_everywhere(self):
        registry = clean_registry()
        reverse = dict(reversed(list(registry.items())))
        self.assertEqual(analyze_dependencies(registry, "left", "right"),
                         analyze_dependencies(reverse, "left", "right"))
        registry["unrelated.a"] = row("sync", "unrelated.b")
        registry["unrelated.b"] = row("switch_bus", "unrelated.a")
        result = analyze_dependencies(registry, "left", "right")
        self.assertEqual((result["status"], result["reason"], result["left_nodes"]),
                         ("REFUSED", "cycle", []))

    def test_bad_graph_shape_rejected(self):
        for registry in (
            {"A": row("clock_source_unknown_kind")},
            {"A": dict(kind="oscillator", parents=[], complete=1)},
            {"A": row("oscillator", "B", "B")},
            {"B B": row("firmware")},
            {str(i): row("power") for i in range(65)},
        ):
            with self.subTest(registry=list(registry)[:3]):
                self.assertEqual(analyze_dependencies(registry, "A", "B")["reason"], "invalid_input")
        self.assertEqual(analyze_dependencies(clean_registry(), "left", "right",
                                               required_kinds=("wrong",))["status"], "REFUSED")

    def test_exact_clock_formula_and_positive_rate_tick_skip(self):
        self.assertEqual(clock_stamp(5, offset=1, drift_numerator=2, drift_denominator=10), 7)
        self.assertEqual(clock_interval(7, offset_min=1, offset_max=1, drift_min=2, drift_max=2,
                                        drift_denominator=10)["interval"], [5, 5])
        self.assertEqual(clock_interval(1, offset_min=0, offset_max=0, drift_min=1, drift_max=1,
                                        drift_denominator=1)["reason"], "inconsistent_calibration")

    def test_interval_covers_independently_generated_legal_calibrations(self):
        rng = random.Random(369)
        for _ in range(100):
            t, o, r = rng.randint(20, 150), rng.randint(-3, 3), rng.randint(-2, 2)
            stamp = t * (10 + r) // 10 + o + rng.choice((-1, 0, 1))
            result = clock_interval(stamp, offset_min=-3, offset_max=3, drift_min=-2,
                                    drift_max=2, drift_denominator=10, uncertainty=1)
            self.assertEqual(result["status"], "BOUNDED")
            lo, hi = result["interval"]
            self.assertLessEqual(lo, t)
            self.assertLessEqual(t, hi)
            self.assertIs(result["execution_authority"], False)

    def test_no_anchor_and_interval_equality_are_not_independence(self):
        self.assertEqual(pair_intervals(None, [1, 2])["relation"], "UNKNOWN_ANCHOR")
        self.assertEqual(pair_intervals([1, 2], [3, 4])["relation"], "DISJOINT")
        result = pair_intervals([1, 2], [2, 4])
        self.assertEqual((result["relation"], result["intersection"]), ("OVERLAP", [2, 2]))
        self.assertEqual(pair_intervals(None, [2, 0])["relation"], "REFUSED")

    def test_fixture_drift_and_fault_onset_do_not_rewrite_calibration(self):
        baseline = clock_stamp(35, offset=4, drift_numerator=1, drift_denominator=10)
        self.assertEqual(clock_stamp(35, offset=4, drift_numerator=1, drift_denominator=10,
                                     fault="jump", fault_since=32), baseline + 8)
        self.assertEqual(clock_stamp(35, offset=4, drift_numerator=1, drift_denominator=10,
                                     fault="frozen", fault_since=32),
                         clock_stamp(32, offset=4, drift_numerator=1, drift_denominator=10))
        self.assertEqual(clock_stamp(35, fault="rollback", fault_since=36), 35)
        with self.assertRaises(ValueError):
            clock_stamp(35, drift_numerator=-10, drift_denominator=10)


if __name__ == "__main__":
    unittest.main()
