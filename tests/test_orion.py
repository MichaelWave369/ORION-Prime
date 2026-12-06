import copy
import math
import unittest
from dataclasses import replace
from orion.model import State, Action, Fault, step, balances
from orion.autonomy import Sample, Estimate, Intent, Auditor, fuse, gate, plan, council
from orion.mission import SCENARIOS, run, verify

class ModelTests(unittest.TestCase):
    def test_initial(self): State().validate()
    def test_conservation(self):
        s=State()
        initial=balances(s)
        for _ in range(200):
            s=step(s,Action(1.3,1.7,5,.5),Fault(oxygen_sink=.2,solar_available=.3))
            for k,v in balances(s).items(): self.assertAlmostEqual(v,initial[k],places=8)
    def test_power_shortage(self):
        s=step(replace(State(),battery=0),Action(2,3,8,1),Fault(solar_available=0))
        self.assertEqual(s.battery,0)
        self.assertEqual(s.oxygen_reserve,State().oxygen_reserve)
    def test_inventory_shortage_recorded(self):
        s=step(replace(State(),food=0,water=0,oxygen=0,oxygen_reserve=0),Action())
        self.assertGreater(s.unmet_food,0)
        self.assertGreater(s.unmet_water,0)
        self.assertGreater(s.unmet_oxygen,0)
    def test_reject_nan(self):
        with self.assertRaises(ValueError): step(State(),Action(oxygen=math.nan))
    def test_reject_invalid_fault(self):
        with self.assertRaises(ValueError): step(State(),Action(),Fault(solar_available=-1))
    def test_reject_negative_inventory(self):
        with self.assertRaises(ValueError): replace(State(),water=-1).validate()

class TelemetryTests(unittest.TestCase):
    def test_outlier(self): self.assertEqual(fuse([Sample("a",0,1),Sample("b",0,9),Sample("c",0,1)],0),Estimate(1,"degraded"))
    def test_stale(self): self.assertIsNone(fuse([Sample("a",0,1),Sample("b",1,1)],1).value)
    def test_disagreement(self): self.assertIsNone(fuse([Sample("a",0,1),Sample("b",0,9)],0).value)
    def test_duplicate(self): self.assertIsNone(fuse([Sample("a",0,1),Sample("a",0,1)],0).value)
    def test_nan(self): self.assertIsNone(fuse([Sample("a",0,math.nan),Sample("b",0,1)],0).value)
    def test_slow_drift(self):
        a=Auditor()
        for _ in range(12): status,_=a.update(1,.9)
        self.assertEqual(status,"unexplained_flow")
    def test_unknown(self): self.assertEqual(Auditor().update(1,None),("unknown",None))

class GateTests(unittest.TestCase):
    def setUp(self):
        self.s=State()
        self.e=Estimate(180,"nominal")
        self.i=Intent("executive",0,Action())
    def test_allow(self): self.assertTrue(gate(self.i,self.s,self.e).allowed)
    def test_wrong_issuer(self): self.assertFalse(gate(replace(self.i,issuer="ecologist"),self.s,self.e).allowed)
    def test_stale(self): self.assertFalse(gate(replace(self.i,tick=1),self.s,self.e).allowed)
    def test_manual_hold(self): self.assertFalse(gate(self.i,self.s,self.e,True).allowed)
    def test_unknown(self): self.assertFalse(gate(self.i,self.s,Estimate(None,"unknown")).allowed)
    def test_out_of_bounds(self): self.assertFalse(gate(replace(self.i,action=Action(oxygen=3)),self.s,self.e).allowed)
    def test_nonfinite(self): self.assertFalse(gate(replace(self.i,action=Action(oxygen=math.inf)),self.s,self.e).allowed)
    def test_plan_bounded(self): self.assertTrue(gate(Intent("executive",0,plan(self.s,self.e,36)),self.s,self.e).allowed)
    def test_nine_specialists(self):
        c=council(self.s,self.e,"nominal")
        self.assertEqual(len(c),9)
        self.assertEqual(c["Navigator"]["status"],"unmodeled")
        self.assertEqual(c["Medic"]["status"],"unmodeled")

class MissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports={s:run(name=s) for s in SCENARIOS}
    def test_nominal(self): self.assertEqual(self.reports["nominal"]["summary"]["breach_ticks"],0)
    def test_drift(self): self.assertGreater(self.reports["sensor_drift"]["summary"]["diagnostic_ticks"],0)
    def test_sink(self): self.assertGreater(self.reports["hidden_sink"]["summary"]["diagnostic_ticks"],0)
    def test_common_bias(self): self.assertGreater(self.reports["common_bias"]["summary"]["diagnostic_ticks"],0)
    def test_scrubber(self): self.assertGreater(self.reports["scrubber"]["summary"]["diagnostic_ticks"],0)
    def test_loss(self): self.assertEqual(self.reports["sensor_loss"]["summary"]["fallback_ticks"],60)
    def test_executive_loss(self): self.assertEqual(self.reports["executive_loss"]["summary"]["fallback_ticks"],60)
    def test_compound_not_hidden(self): self.assertGreater(self.reports["compound"]["summary"]["breach_ticks"],0)
    def test_brownout_not_hidden(self): self.assertGreater(self.reports["brownout"]["summary"]["breach_ticks"],0)
    def test_balances_every_case(self):
        for r in self.reports.values(): self.assertLess(r["summary"]["max_balance_error"],1e-8)
    def test_replay(self): self.assertTrue(verify(self.reports["nominal"]))
    def test_tamper(self):
        r=copy.deepcopy(self.reports["nominal"])
        r["rows"][0]["state"]["oxygen"]=999
        self.assertFalse(verify(r))
    def test_summary_tamper(self):
        r=copy.deepcopy(self.reports["compound"])
        r["summary"]["breach_ticks"]=0
        self.assertFalse(verify(r))
    def test_invalid(self): self.assertFalse(verify({}))
    def test_parameters(self):
        for n in (0,8857,-1,1.5):
            with self.assertRaises(ValueError): run(n)
    def test_reproducible(self): self.assertEqual(run(16,"compound"),run(16,"compound"))

if __name__=="__main__": unittest.main()
