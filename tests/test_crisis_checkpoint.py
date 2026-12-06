"""Storage and independent-process checkpoint custody regressions."""
from copy import deepcopy
import errno
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orion.crisis import checkpoint as c


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.p = c._progress(c._initial(),12)

    def test_atomic_round_trip_with_external_pin(self):
        with TemporaryDirectory() as scratch:
            path=Path(scratch)/"case.json"
            pin=c.save(path,self.p)
            before=path.read_bytes()
            exported=c.load(path,pin)
            self.assertEqual(exported,self.p)
            self.assertEqual(c.digest(before),pin)
            exported["state"]["inventory"]=0
            self.assertEqual(c.load(path,pin),self.p)
            with self.assertRaisesRegex(ValueError,"caller pin"):
                c.load(path,"0"*64)
            self.assertEqual(set(Path(scratch).iterdir()),{path})

    def test_corrupt_and_noncanonical_are_refused(self):
        raw=c.encode(self.p)
        for bad in (raw.replace(b"\x22inventory\x22:984",b"\x22inventory\x22:985",1),
                    raw[:-1],raw+b" ",b"",b"\xff",b" "*(c.MAX_BYTES+1),
                    b'{"schema":1,"schema":2}',b'{"r":NaN}'):
            with self.subTest(n=len(bad)), self.assertRaises(ValueError):
                c.decode(bad)
        self.assertNotEqual(raw,c.encode(c._progress(deepcopy(self.p),13)))

    def test_resealed_incompatible_envelope_cannot_change_scope(self):
        for edit in ({"schema":"orion.crisis.checkpoint.v0"},{"authority":"physical"},
                     {"fixture_approvals":[{"id":"active","status":"active","expires_tick":13}]},
                     {"fixture_approvals":[{"id":"claimed_expired","status":"expired","expires_tick":12}]},
                     {"state":{"effects_applied":1}}, {"state":{"fixture_grant":{}}}):
            with self.subTest(edit=edit):
                bad=dict(self.p,**edit)
                raw=c.canonical(dict(schema=c.ENVELOPE,payload=bad,payload_sha256=c.digest(c.canonical(bad))))
                with self.assertRaises(ValueError):
                    c.decode(raw,c.digest(raw))

    def test_duplicate_and_out_of_order_history_refused(self):
        bad_data=(
            dict(self.p,decision_history=[self.p["fault_history"][0]]),
            dict(self.p,decision_history=list(reversed(self.p["decision_history"]))),
            dict(self.p,decision_history=[{"event_id":"bad:1","tick":True}]),
            dict(self.p,decision_history=[{"event_id":"bad:2","tick":13}]),
            dict(self.p,fixture_approvals=[self.p["fixture_approvals"][0]]*2),
        )
        for bad in bad_data:
            with self.assertRaises(ValueError):
                c.encode(bad)

    def test_invalid_numbers_and_deep_state_fail_closed(self):
        deep=[]
        for _ in range(30):
            deep=[deep]
        for state in ({"n":1e290},{"n":float("nan")},{"n":deep},{"n":set()}, {"n":"x"*4097}):
            with self.assertRaises(ValueError):
                c.encode(dict(self.p,state=state))

    def test_bounded_transient_replace_preserves_previous_checkpoint(self):
        with TemporaryDirectory() as scratch:
            path=Path(scratch)/"case.json"
            pin=c.save(path,self.p)
            new=c._progress(deepcopy(self.p),13)
            with patch.object(c.os,"replace",side_effect=OSError(errno.EBUSY,"test transient")) as op:
                with self.assertRaises(OSError):
                    c.save(path,new)
                self.assertEqual(op.call_count,c.MAX_ATTEMPTS)
            self.assertEqual(c.load(path,pin)["tick"],12)
            self.assertEqual(set(Path(scratch).iterdir()),{path})

    def test_process_exit_torn_staging_and_cold_resume(self):
        r=c.demonstrate()
        self.assertTrue(r["independent_pids"])
        self.assertTrue(r["old_checkpoint_retained"])
        self.assertTrue(r["staging_ignored"])
        self.assertTrue(r["byte_identical"])
        self.assertFalse(r["fixture_authority_restored"])
        self.assertEqual(r["effects_applied"],0)
        self.assertEqual(r["authority"],"none")
        self.assertEqual(r["interruption"],{"exit":79,"receipt_created":False})
        self.assertEqual(r["process_witnesses"]["resumed"]["sha256"],r["process_witnesses"]["continuous"]["sha256"])
        self.assertEqual([p["status"] for p in r["historic_fixture_records"]],["consumed","expired"])


if __name__ == "__main__":
    unittest.main()
