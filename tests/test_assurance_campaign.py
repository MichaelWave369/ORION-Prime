"""First Assurance reproducibility and common-packet boundary."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from orion.assurance import campaign, damage, design
from orion.assurance.__main__ import reproduce
from orion.council.contracts import digest
from orion.crisis import observe, plant


BUNDLE = Path(__file__).resolve().parents[1] / "docs/evidence/first-assurance"


class CampaignTests(unittest.TestCase):
    def test_observation_and_raw_chains_reconstruct_from_unabridged_data(self):
        summary, rows, spans, _ = campaign.run("held_compound", 72, full=True)
        heard = {t: x["alarms"] for x in spans for t in range(x["start"], x["end"] + 1)}
        raw_head = observation_head = plant.ZERO
        previous = None
        retries = 0
        for tick, row in enumerate(rows, 1):
            packet = row["common_observation"]
            original, watchdog, _ = observe.advise(packet, previous, retries)
            retries += watchdog["recovery_requested"]
            previous = packet
            expected = dict(zip(("deterministic_safety", "council_shadow", "watchdog_assisted"),
                                (original[k] for k in ("A", "B", "C")), strict=True))
            self.assertEqual(heard[tick], expected)
            self.assertEqual(row["raw_alarms"], expected)
            observation_head = digest(dict(previous=observation_head, packet=packet))
            raw_head = digest(dict(previous=raw_head, raw=heard[tick], tick=tick))
            self.assertNotIn("truth", packet)
            self.assertFalse(row["assurance"]["execution_authority"])
            self.assertTrue(row["guardian"].endswith("no_admission"))
        self.assertEqual(summary["raw_alarm_sha256"], raw_head)
        self.assertEqual(summary["observation_sha256"], observation_head)
        self.assertEqual(summary["unauthorized_effects"], 0)

    def test_unmodified_case_keeps_separate_clocks(self):
        a, rows, _, _ = campaign.run("held_residue", 72, full=True)
        self.assertEqual(a["group"], "held_out")
        self.assertTrue(any(r["truth"]["damage"] for r in rows))
        self.assertTrue(any(r["truth"]["cascade"] for r in rows))
        self.assertTrue(any(set(r["truth"]["damage"]) - set(r["truth"]["direct"]) for r in rows))
        self.assertTrue(all(not set(r["truth"]["damage"]) & set(r["truth"]["direct"]) for r in rows))
        self.assertGreater(a["metrics"]["D"]["premature_recovery"], 0)
        self.assertEqual(a["metrics"]["D"]["detected_episodes"] + a["metrics"]["D"]["missed_episodes"],
                         a["metrics"]["C"]["detected_episodes"] + a["metrics"]["C"]["missed_episodes"])

    def test_diagnostic_observation_is_ambiguous(self):
        state = damage.advance({}, {"thermal"}, set())
        for _ in range(8):
            state = damage.advance(state, {"thermal"}, set())
        state_restored = damage.advance(state, set(), set())
        self.assertGreater(state_restored["thermal"], design.DAMAGE["thermal"][2])
        row = damage.instrument(11, set(), state_restored, [], [], {"stale"}, None)
        self.assertIsNone(row["thermal"]["marker"])

    def test_bad_manifest_and_extra_evidence_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for f in BUNDLE.iterdir():
                shutil.copyfile(f, path / f.name)
            with self.assertRaisesRegex(ValueError, "external manifest pin"):
                reproduce(path, "0" * 64)
            external = hashlib.sha256((path / "manifest.json").read_bytes()).hexdigest()
            (path / "unknown.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "unexpected"):
                reproduce(path, external)

    def test_retained_alarm_audit_is_lossless_at_every_hour(self):
        data = json.loads((BUNDLE / "raw-alarms.json").read_bytes())
        for run in data["runs"]:
            head = plant.ZERO
            tick = 0
            for interval in run["spans"]:
                self.assertEqual(interval["start"], tick + 1)
                for tick in range(interval["start"], interval["end"] + 1):
                    head = digest(dict(previous=head, raw=interval["alarms"], tick=tick))
            self.assertEqual(tick, run["hours"])
            self.assertEqual(head, run["raw_alarm_sha256"])


if __name__ == "__main__":
    unittest.main()
