import hashlib
import json
import unittest

from orion.relapse.binding import (MeasurementLedger, associate_intervals, evaluate_measurement,
                                    seal_measurement)

PACK = dict(request_id="req.7", channel="thermal.1", source="observer.2", lineage=("bus", "osc"),
            sequence=10, capture=[49, 50], receipt=51, value=32)
REQUEST = dict(now=52, max_age=3, request_id="req.7", requested_at=49,
               channel="thermal.1", source="observer.2", expected_lineage=["osc", "bus"],
               expected_window=[49, 50])


def packet(**changes):
    return seal_measurement(**dict(PACK, **changes))


def review(message=None, **changes):
    return evaluate_measurement(packet() if message is None else message, **dict(REQUEST, **changes))


class RelapseBindingTests(unittest.TestCase):
    def test_binding_preserves_capture_and_receipt_as_distinct_intervals(self):
        result = review()
        self.assertEqual((result["status"], result["confidence"]), ("ACCEPTED", "BOUND_TO_REFERENCE"))
        self.assertEqual(result["capture"], [49, 50])
        self.assertEqual(result["receipt"], 51)
        self.assertEqual(result["receipt_interval"], [51, 51])
        self.assertIs(result["execution_authority"], False)

    def test_canonical_digest_and_separate_stable_identity(self):
        original = packet()
        self.assertEqual(original, packet(lineage=["osc", "bus"]))
        changed = packet(value=33)
        self.assertEqual(original["measurement_id"], changed["measurement_id"])
        self.assertNotEqual(original["sha256"], changed["sha256"])
        self.assertEqual(review(original | {"value": 33})["reasons"], ["digest_mismatch"])
        pin_refusal = review(changed, expected_digest=original["sha256"])
        self.assertEqual(pin_refusal["reasons"], ["expected_digest_mismatch"])
        identity_changed = original | {"measurement_id": "f" * 64}
        payload = {key: value for key, value in identity_changed.items() if key != "sha256"}
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        identity_changed["sha256"] = hashlib.sha256(text.encode()).hexdigest()
        self.assertEqual(review(identity_changed)["reasons"], ["measurement_id_mismatch"])

    def test_matching_numbers_cannot_override_wrong_request_source_or_lineage(self):
        result = review(packet(request_id="req.8", channel="wrong", source="clone",
                               lineage=["same-reading", "different-bus"]))
        self.assertEqual(result["status"], "REFUSED")
        self.assertEqual(result["reasons"], ["request_mismatch", "channel_mismatch",
                                             "source_mismatch", "lineage_mismatch"])

    def test_unknown_future_and_uncertain_acquisition_never_confirm(self):
        cases = (
            ({"capture": None}, "HOLD", "capture_unknown"),
            ({"capture": [52, 53]}, "REFUSED", "capture_after_receipt"),
            ({"capture": [50, 52]}, "HOLD", "uncertain_capture_receipt_order"),
            ({"capture": [48, 49]}, "HOLD", "uncertain_capture_age"),
            ({"capture": [40, 41]}, "REFUSED", "stale_capture"),
            ({"receipt": 53}, "REFUSED", "future_receipt"),
            ({"capture": [50, 51]}, "HOLD", "uncertain_acquisition_window"),
            ({"capture": [51, 51]}, "REFUSED", "outside_acquisition_window"),
        )
        for change, status, reason in cases:
            with self.subTest(change=change):
                result = review(packet(**change))
                self.assertEqual(result["status"], status)
                self.assertIn(reason, result["reasons"])

    def test_duplicate_identity_cannot_retire_into_different_request(self):
        self.assertEqual(review(seen=[("observer.2", 10)])["reasons"], ["duplicate_measurement"])
        rebound = packet(request_id="req.8")
        self.assertNotEqual(rebound["measurement_id"], packet()["measurement_id"])
        result = review(rebound, request_id="req.8", seen=[("observer.2", 10)])
        self.assertEqual(result["reasons"], ["duplicate_measurement"])

    def test_source_label_only_without_reference_is_not_strong_confidence(self):
        result = review(channel=None, source=None, expected_lineage=None, expected_window=None)
        self.assertEqual(result["status"], "ACCEPTED")
        self.assertEqual(result["confidence"], "DECLARED_BINDING_ONLY")

    def test_strict_interval_association_and_inclusive_boundary(self):
        cases = (
            ([1, 2], [1, 2], "WITHIN", [1, 2]),
            ([2, 2], [1, 2], "WITHIN", [2, 2]),
            ([2, 3], [1, 2], "OVERLAP", [2, 2]),
            ([0, 4], [1, 2], "OVERLAP", [1, 2]),
            ([3, 4], [1, 2], "DISJOINT", None),
            (None, [1, 2], "UNKNOWN", None),
            (None, [2, 1], "REFUSED", None),
            ([True, 2], [1, 2], "REFUSED", None),
        )
        for capture, candidate, relation, interval in cases:
            result = associate_intervals(capture, candidate)
            self.assertEqual((result["relation"], result["intersection"]), (relation, interval))
            self.assertIs(result["execution_authority"], False)

    def test_ledger_audits_rejection_without_consuming_admission(self):
        ledger = MeasurementLedger()
        initial = ledger.head
        self.assertEqual(ledger.submit(packet(capture=None), **REQUEST)["status"], "HOLD")
        self.assertEqual(ledger.submit(packet(), **REQUEST)["status"], "ACCEPTED")
        self.assertEqual(ledger.submit(packet(), **REQUEST)["reasons"], ["duplicate_measurement"])
        rows = ledger.records
        self.assertEqual([row["index"] for row in rows], [0, 1, 2])
        self.assertEqual([row["previous_sha256"] for row in rows], [initial, rows[0]["sha256"], rows[1]["sha256"]])
        self.assertEqual(ledger.head, rows[2]["sha256"])
        rows[0]["review"]["status"] = "MUTATED"
        self.assertEqual(ledger.records[0]["review"]["status"], "HOLD")

    def test_malformed_fails_closed(self):
        with self.assertRaises(ValueError):
            packet(capture=[52, 50])
        with self.assertRaises(ValueError):
            packet(lineage=["bus", "bus"])
        for alteration in ({"capture": (49, 50)}, {"receipt": True}, {"extra": "bad"}):
            self.assertEqual(review(packet() | alteration)["reasons"], ["invalid_measurement"])
        self.assertEqual(review(expected_window=[52, 51])["reasons"], ["invalid_request"])


if __name__ == "__main__":
    unittest.main()
