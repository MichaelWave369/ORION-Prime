import hashlib
import json
import unittest

from orion.recovery.verify import CHANNELS, Engine, REQUIRED_STREAK


def sha(tick):
    return hashlib.sha256(f"snapshot:{tick}".encode()).hexdigest()


def frame(tick, **values):
    return {c: dict(value=values.get(c, True), observed_tick=tick,
                    sources=[f"witness:{c}"], dependencies=[])
            for c in CHANNELS}


class RecoveryVerifierTests(unittest.TestCase):
    def step(self, engine, tick, rows=None, snapshot=None, family="power"):
        return engine.step(tick, "fixture:power", family, rows if rows is not None else frame(tick),
                           snapshot or sha(tick))

    def verified(self):
        engine = Engine()
        self.step(engine, 1, frame(1, equipment=False))
        for t in range(2, REQUIRED_STREAK + 2):
            out = self.step(engine, t)
        self.assertTrue(out["declared"])
        return engine, out

    def test_healthy_without_observed_failure_does_not_open_or_verify(self):
        e = Engine()
        for t in range(1, 20):
            row = self.step(e, t)
            self.assertEqual(row["state"], "INDETERMINATE")
            self.assertFalse(row["opened"])
            self.assertIsNone(row["contract"])

    def test_lifecycle_contract_and_refresh_are_deterministic_and_inert(self):
        e = Engine()
        self.assertEqual(self.step(e, 1, frame(1, equipment=False))["state"], "ACTIVE_FAILURE")
        self.assertEqual(self.step(e, 2, frame(2, stability=False))["state"], "APPARENT_RESTORATION")
        self.assertEqual(self.step(e, 3, frame(3, damage=False))["state"], "DEGRADED_BUT_STABLE")
        self.assertEqual(self.step(e, 4)["state"], "RECOVERY_CANDIDATE")
        for t in range(5, 9):
            self.assertEqual(self.step(e, t)["state"], "STABILIZING")
        declared = self.step(e, 9)
        self.assertEqual(declared["state"], "VERIFIED_SIMULATED_RECOVERY")
        self.assertTrue(declared["declared"])
        self.assertEqual(declared["independent_count"], 5)
        proof = declared["contract"]
        payload = {k: v for k, v in proof.items() if k != "sha256"}
        self.assertEqual(proof["sha256"], hashlib.sha256(json.dumps(
            payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
        self.assertEqual([r["tick"] for r in proof["window"]], list(range(4, 10)))
        self.assertEqual(proof["snapshot_sha256"], sha(9))
        self.assertFalse(proof["execution_authority"])
        self.assertFalse(declared["execution_authority"])
        self.assertEqual(declared["unauthorized_effects"], 0)
        proof["window"][-1]["snapshot_sha256"] = "forged"
        proof["expires_tick"] = 0
        refreshed = self.step(e, 10)
        self.assertTrue(refreshed["verified"])
        self.assertFalse(refreshed["declared"])
        self.assertFalse(refreshed["expired"])
        self.assertEqual(refreshed["contract"]["window"][-2]["snapshot_sha256"], sha(9))

    def test_shared_dependency_transitive_via_gate_does_not_count_twice(self):
        e = Engine()
        self.step(e, 1, frame(1, equipment=False))
        for t in range(2, 16):
            rows = frame(t)
            rows["environment"]["dependencies"] = ["witness:equipment", "downstream-x"]
            rows["reserves"]["dependencies"] = ["downstream-x"]
            rows["guardian"]["dependencies"] = ["witness:damage", "witness:reserves",
                                                 "witness:dependents"]
            received = self.step(e, t, rows)
            self.assertEqual(received["independent_count"], 1)
            self.assertIn("guardian", received["groups"][0]["linked_channels"])
            self.assertNotIn("guardian", received["groups"][0]["voters"])
            self.assertEqual(received["state"], "INDEPENDENT_VERIFICATION_PENDING")
            self.assertEqual(received["healthy_streak"], 0)
            self.assertFalse(received["declared"])

    def test_integrity_quality_guardian_and_witness_age_hold(self):
        e = Engine()
        self.step(e, 1, frame(1, environment=False, consistency=False))
        self.assertFalse(self.step(e, 2)["opened"])
        self.step(e, 3, frame(3, equipment=False))
        row = self.step(e, 4)
        self.assertEqual(row["healthy_streak"], 1)
        rows = frame(5)
        rows["environment"]["observed_tick"] = 4
        rows["dependents"]["observed_tick"] = 6
        rows["guardian"]["sources"] = []
        del rows["damage"]
        failed = self.step(e, 5, rows)
        self.assertIsNone(failed["contract"])
        self.assertEqual(failed["healthy_streak"], 0)
        self.assertEqual({c: failed["witnesses"][c]["status"] for c in
                          ("environment", "dependents", "guardian", "damage")},
                         dict(environment="stale", dependents="future",
                              guardian="missing_provenance", damage="absent"))
        replay = self.step(e, 6, frame(6, equipment=False), snapshot=sha(4))
        self.assertIn("snapshot_replay", replay["failures"])
        self.assertEqual(replay["defects"], [])
        self.assertEqual(replay["state"], "INDETERMINATE")

    def test_expiry_invalidates_not_relapse_then_new_defect_relapses_once(self):
        e, verified = self.verified()
        t = verified["expires_tick"] + 1
        unknown = self.step(e, t, {})
        self.assertTrue(unknown["expired"])
        self.assertEqual(unknown["invalidates_contract_sha256"], verified["contract"]["sha256"])
        self.assertFalse(unknown["verified"])
        self.assertFalse(unknown["relapse"])
        self.assertTrue(unknown["abstain"])
        good = self.step(e, t + 1)
        self.assertFalse(good["declared"])
        relapse = self.step(e, t + 2, frame(t + 2, damage=False))
        self.assertTrue(relapse["relapse"])
        self.assertEqual(relapse["state"], "RELAPSE")
        self.assertFalse(self.step(e, t + 3, frame(t + 3, damage=False))["relapse"])

    def test_invalidation_before_expiry_on_lost_guardian(self):
        e, verified = self.verified()
        t = verified["tick"] + 1
        failed = self.step(e, t, frame(t, guardian=False))
        self.assertEqual(failed["invalidates_contract_sha256"], verified["contract"]["sha256"])
        self.assertFalse(failed["expired"])
        self.assertFalse(failed["relapse"])
        self.assertTrue(failed["abstain"])
        self.assertIsNone(failed["contract"])

    def test_reject_malformed_inputs_and_mismatched_families_without_advancing(self):
        e = Engine()
        with self.assertRaises(ValueError):
            self.step(e, 1, frame(1, reserves=1))
        with self.assertRaises(ValueError):
            self.step(e, 1, snapshot="not-a-hash")
        self.assertEqual(self.step(e, 1)["tick"], 1)
        with self.assertRaises(ValueError):
            self.step(e, 1)
        with self.assertRaises(ValueError):
            self.step(e, 2, family="other")
        self.assertEqual(self.step(e, 2)["tick"], 2)


if __name__ == "__main__":
    unittest.main()
