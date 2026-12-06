import unittest
from orion.crisis.watchdog import evaluate

BASE = dict(tick=8,last_heartbeat=6,last_progress=5,snapshot_tick=7,
            unavailable=(),output_valid=True,expires_tick=8,guardian_available=True,
            remaining_budget=1,retries_used=0)

def check(**changes):
    return evaluate(**dict(BASE,**changes))

class WatchdogTests(unittest.TestCase):
    def test_boundary_and_healthy_after_previous_retries(self):
        self.assertEqual(check(retries_used=2), dict(findings=[],mode="monitor",
                              recovery_requested=False,authority="none"))

    def test_loss_triggers_only_bounded_request(self):
        for facts in (dict(last_heartbeat=None),dict(last_progress=None)):
            self.assertTrue(check(**facts)["recovery_requested"])
            self.assertFalse(check(retries_used=2,**facts)["recovery_requested"])
            self.assertFalse(check(snapshot_tick=None,**facts)["recovery_requested"])
            self.assertFalse(check(output_valid=False,**facts)["recovery_requested"])
            self.assertFalse(check(expires_tick=7,**facts)["recovery_requested"])

    def test_guardian_and_budget_fail_closed(self):
        for extra in (dict(guardian_available=False),dict(unavailable=("Guardian",)),
                      dict(remaining_budget=0)):
            with self.subTest(extra=extra):
                out=check(last_heartbeat=None,**extra)
                self.assertEqual(out["mode"],"hold")
                self.assertFalse(out["recovery_requested"])
                self.assertEqual(out["authority"],"none")

    def test_independent_findings(self):
        got=check(last_heartbeat=5,last_progress=4,snapshot_tick=6,unavailable=("Medic",),
                  output_valid=False,expires_tick=7,guardian_available=False,remaining_budget=0,
                  retries_used=2)
        self.assertEqual(got["findings"],["missing_heartbeat","stalled_processing",
            "stale_snapshot","unavailable_specialist","invalid_output","expired_proposal",
            "guardian_unavailable","budget_exhausted","retry_limit"])

    def test_malformed_input(self):
        for bad in (dict(tick=True),dict(last_heartbeat=9),dict(snapshot_tick=-1),
                    dict(expires_tick=1e10),dict(guardian_available=1),
                    dict(unavailable=["Medic"]),dict(unavailable=("Medic","Medic")),
                    dict(unavailable=("Alien",)),dict(remaining_budget=-1)):
            self.assertEqual(check(**bad),dict(findings=["invalid_input"],mode="hold",
                                            recovery_requested=False,authority="none"))

if __name__=="__main__":
    unittest.main()
