import copy
import math
import unittest
from dataclasses import replace
from orion.breath.model import (initial,step,balances,Action,Fault,Zone,mix,ZERO,
                               O2,N2,CO2,H2O,H2,CH4,GLUCOSE,R)
from orion.breath.control import Intent,admit,snapshot,plan,indicators,uncertainty
from orion.breath.mission import SCENARIOS,run,verify

class ChemistryTests(unittest.TestCase):
    def test_initial(self): initial().validate()
    def test_ideal_gas(self):
        z=Zone("test",10,100,30000,mix(O2=1,N2=3))
        self.assertAlmostEqual(z.partial_kpa(O2),R*300/10000)
        self.assertAlmostEqual(z.pressure_kpa,4*z.partial_kpa(O2))
    def test_respiration(self):
        s=initial()
        a=Action(0,0,0,0,0,0)
        r=step(s,a)
        self.assertEqual(r.flows["respiration_glucose_mol"],8)
        self.assertEqual(s.zones[0].gas[O2]-r.state.zones[0].gas[O2],48)
        self.assertEqual(r.state.zones[0].gas[CO2]-s.zones[0].gas[CO2],48)
        self.assertEqual(s.food[GLUCOSE]-r.state.food[GLUCOSE],8)
    def test_electrolysis(self):
        s=initial(); r=step(s,Action(0,0,10,0,0,0)).state
        self.assertEqual(r.zones[1].gas[O2]-s.zones[1].gas[O2],5)
        self.assertEqual(r.hydrogen[H2],10)
        self.assertEqual(s.potable[H2O]-r.potable[H2O],70)
    def test_sabatier(self):
        s=replace(initial(),captured=mix(CO2=10),hydrogen=mix(H2=40))
        r=step(s,Action(0,0,0,10,0,0)).state
        self.assertEqual(r.methane[CH4],10)
        self.assertEqual(r.hydrogen[H2],0)
        self.assertEqual(r.captured[CO2],0)
        self.assertEqual(r.potable[H2O],s.potable[H2O]-60+20)
    def test_water_partition(self):
        s=initial(); r=step(s,Action(0,0,0,0,100,0)).state
        self.assertAlmostEqual(r.reject[H2O],2)
        self.assertAlmostEqual(r.wastewater[H2O],8)
        self.assertAlmostEqual(r.potable[H2O],s.potable[H2O]-60+98)
    def test_exchange_conserved(self):
        s=initial(); r=step(s,Action(.75,0,0,0,0,0))
        self.assertNotEqual(r.flows["exchange_mol"][CO2],0)
        self.assertAlmostEqual(sum(z.gas[CO2] for z in r.state.zones),78)
    def test_leak_accounted(self):
        s=initial(); r=step(s,Action(0,0,0,0,0,0),Fault(leak_fraction=.01))
        self.assertGreater(r.state.external[N2],0)
        self.assertAlmostEqual(balances(s)["nitrogen_mol"],balances(r.state)["nitrogen_mol"])
    def test_brownout_no_free_actuation(self):
        s=replace(initial(),battery_kwh=0); r=step(s,Action(),Fault(solar=0))
        self.assertEqual(r.flows["base_load_unmet_kwh"],2)
        self.assertEqual(r.flows["electrolysis_water_mol"],0)
        self.assertEqual(r.flows["scrub_mol"],0)
        self.assertEqual(r.flows["cooling_kj"],0)
    def test_finite_food(self):
        s=replace(initial(),food=ZERO); r=step(s,Action())
        self.assertEqual(r.state.unmet_respiration_mol,8)
    def test_finite_water(self):
        s=replace(initial(),potable=ZERO); r=step(s,Action())
        self.assertEqual(r.state.unmet_water_mol,60)
        self.assertEqual(r.flows["electrolysis_water_mol"],0)
    def test_invalid_action(self):
        for value in (-1,math.nan,math.inf,True):
            with self.assertRaises(ValueError): step(initial(),replace(Action(),scrub_mol=value))
    def test_invalid_fault(self):
        with self.assertRaises(ValueError): step(initial(),Action(),Fault(recovery=2))
    def test_invalid_pool(self):
        with self.assertRaises(ValueError): replace(initial(),potable=mix(CH4=1)).validate()
    def test_unknown_species(self):
        with self.assertRaises(ValueError): mix(unknown=2)
    def test_thermal_balance(self):
        s=initial()
        for _ in range(100): s=step(s,Action(),Fault(cooling=.3)).state
        self.assertAlmostEqual(balances(s)["sensible_heat_kj"],balances(initial())["sensible_heat_kj"],places=6)

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.s=initial(); self.i=Intent("breath-executive",0,snapshot(self.s),Action())
    def test_valid(self): self.assertTrue(admit(self.s,self.i).allowed)
    def test_issuer(self): self.assertFalse(admit(self.s,replace(self.i,issuer="other")).allowed)
    def test_hold(self): self.assertFalse(admit(self.s,self.i,True).allowed)
    def test_stale_tick(self): self.assertFalse(admit(self.s,replace(self.i,tick=1)).allowed)
    def test_snapshot(self): self.assertFalse(admit(replace(self.s,battery_kwh=99),self.i).allowed)
    def test_replay_after_advance(self): self.assertFalse(admit(step(self.s,Action()).state,self.i).allowed)
    def test_bad_action(self): self.assertFalse(admit(self.s,replace(self.i,action={"scrub_mol":1})).allowed)
    def test_nonfinite(self): self.assertFalse(admit(self.s,replace(self.i,action=replace(Action(),mix_fraction=math.nan))).allowed)
    def test_plan(self): self.assertTrue(admit(self.s,replace(self.i,action=plan(self.s))).allowed)
    def test_intervals_enclose_model(self):
        for z,values in uncertainty(self.s).items():
            for k,(lo,hi) in values.items():
                self.assertLessEqual(lo,indicators(self.s)[z][k])
                self.assertGreaterEqual(hi,indicators(self.s)[z][k])

class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.reports={s:run(s) for s in SCENARIOS}
    def test_nominal(self):
        self.assertEqual(self.reports["nominal"]["summary"]["breach_ticks"],0)
        self.assertEqual(self.reports["nominal"]["summary"]["discrepancy_ticks"],0)
    def test_conservation(self):
        for r in self.reports.values():
            for k,v in r["summary"]["max_abs_residuals"].items(): self.assertLess(v,1e-6,k)
    def test_failure_flags(self):
        for s in ("leak","compound","mixing_loss","scrubber_failure","electrolyzer_failure","brownout","cooling_failure"):
            self.assertGreater(self.reports[s]["summary"]["breach_ticks"],0,s)
    def test_recovery_loss_diagnosed_before_breach(self):
        summary=self.reports["water_recovery_loss"]["summary"]
        self.assertEqual(summary["breach_ticks"],0)
        self.assertGreater(summary["discrepancy_ticks"],0)
    def test_outage(self): self.assertEqual(self.reports["executive_loss"]["summary"]["fallback_ticks"],60)
    def test_replay(self): self.assertTrue(verify(self.reports["nominal"]))
    def test_tampered_flow(self):
        r=copy.deepcopy(self.reports["nominal"]); r["rows"][0]["flows"]["scrub_mol"]=0
        self.assertFalse(verify(r))
    def test_tampered_summary(self):
        r=copy.deepcopy(self.reports["leak"]); r["summary"]["breach_ticks"]=0
        self.assertFalse(verify(r))
    def test_invalid_experiment(self):
        for hours in (0,8761,True):
            with self.assertRaises(ValueError): run(hours=hours)
    def test_repeat(self): self.assertEqual(run("compound",16),run("compound",16))
