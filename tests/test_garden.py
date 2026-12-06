import copy
import json
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from orion.breath import model as breath
from orion.garden import mission, model
from orion.garden.ecologist import admit, propose
from orion.mission import digest


class GardenPhysics(unittest.TestCase):
    def test_same_initial_inventory_and_emergency_is_carved_out(self):
        w = model.initial()
        self.assertEqual(w.breath.food[breath.GLUCOSE] + w.garden.emergency, 1500)
        self.assertEqual(w.breath.potable[breath.H2O] + w.garden.root_water, 20000)
        results = [mission.run(mode,hours=1) for mode in model.MODES]
        self.assertEqual(len({r["initial_digest"] for r in results}), 1)

    def test_all_three_modes_conserve_all_nine_ledgers(self):
        for mode in model.MODES:
            with self.subTest(mode=mode):
                report = mission.run(mode, hours=369)
                self.assertEqual(len(report["summary"]["max_abs_residuals"]),9)
                self.assertLess(max(report["summary"]["max_abs_residuals"].values()),1e-6)

    def test_oracle_checks_first_breath_coupling(self):
        w = model.initial()
        later, flux = model.advance(w,"stored",model.Action(),model.Fault())
        original = breath.step(w.breath,breath.Action(.75,0,96,20,118,6000))
        self.assertEqual(later.breath, original.state)
        self.assertEqual(flux["growth_mol"],0.0)
        self.assertEqual(later.garden.emergency, 300)

    def test_photoreaction_and_lamp_heat_are_explicit(self):
        s, _, f = model.biology(model.initial().breath, model.initial().garden,
                                model.Action(1,8), model.Fault())
        self.assertGreater(f["growth_mol"],0)
        self.assertAlmostEqual(f["photosynthetic_o2_mol"],6*f["growth_mol"])
        self.assertAlmostEqual(s.consumed_kwh,f["garden_kwh"])
        self.assertAlmostEqual(s.thermal_input_kj,f["lamp_heat_kj"])

    def test_stress_does_not_spend_unavailable_water_or_energy(self):
        w = model.initial()
        s = replace(w.breath,battery_kwh=model.BATTERY_FLOOR,potable=breath.ZERO)
        g = replace(w.garden,root_water=0,standing=0,detritus=0,seeds=0)
        _, end, f = model.biology(s,g,model.Action(1,8),model.Fault())
        self.assertEqual(f["growth_mol"],0)
        self.assertEqual(f["garden_kwh"],0)
        self.assertEqual(end.root_water,0)

    def test_fault_validation_refuses_nonfinite_and_out_of_bounds(self):
        for fault in [model.Fault(light=float("nan")),model.Fault(solar=-1),model.Fault(crop=2)]:
            with self.assertRaises(ValueError):
                model.advance(model.initial(),"hybrid",model.Action(),fault)

    def test_nutrients_and_waste_are_recovered_without_creation(self):
        w = model.initial()
        g = replace(w.garden,bound_n=2,bound_p=1)
        _, end, f = model.biology(w.breath,g,model.Action(),model.Fault())
        self.assertGreater(f["decomposed_mol"],0)
        self.assertGreater(f["nutrient_p_recovered_mol"],0)
        self.assertAlmostEqual(g.mineral_p+g.bound_p,end.mineral_p+end.bound_p)

    def test_faults_activate_then_end_and_leave_observable_effects(self):
        for case,key in [
            ("crop_failure","standing_loss_mol"),("contamination","spoiled_mol"),
            ("power_shortage","base_load_unmet_kwh"),("combined","standing_loss_mol")
        ]:
            with self.subTest(scenario=case):
                report=mission.run("hybrid",case,72)
                self.assertEqual(report["rows"][19]["fault"],report["rows"][44]["fault"])
                self.assertNotEqual(report["rows"][20]["fault"],report["rows"][44]["fault"])
                if case != "power_shortage":
                    self.assertTrue(any(r["flows"][key]>0 for r in report["rows"][20:44]))
        for case in ["lighting_failure","circulation_failure","nutrient_depletion"]:
            report=mission.run("bioregenerative",case,72)
            self.assertTrue(all(r["flows"]["growth_mol"]==0 for r in report["rows"][20:44]))

    def test_sensor_bias_only_enters_advice(self):
        w = model.initial()
        clear, _ = propose(w,"hybrid",0)
        biased, estimate = propose(w,"hybrid",28)
        self.assertEqual(clear.snapshot,biased.snapshot)
        self.assertEqual(estimate["observed_service_co2_mol"],w.breath.zones[1].gas[breath.CO2]+28)
        for tick in [19,20,43,44]:
            row=mission.run("hybrid","sensor_drift",45)["rows"][tick]
            self.assertAlmostEqual(row["forecast"]["synthetic_sensor_error_mol"],28 if 20<=tick<44 else 0)

    def test_campaign_contract_and_accounting_include_faults(self):
        results=mission.campaign()["results"]
        self.assertEqual(len(results),15)
        self.assertEqual(len([r for r in results if r["scenario"]=="combined"]),1)
        self.assertTrue(all(max(r["summary"]["max_abs_residuals"].values())<1e-6 for r in results))


class GardenEvidence(unittest.TestCase):
    def test_authority_refuses_stale_wrong_snapshot_wrong_mode_bad_actions_and_issuer(self):
        w=model.initial()
        i,_=propose(w,"hybrid")
        self.assertEqual(admit(w,"hybrid",i),(True,"simulation_only"))
        checks=[(replace(i,tick=1),"stale_tick"),(replace(i,snapshot="x"),"snapshot_mismatch"),
                (replace(i,mode="stored"),"mode_mismatch"),(replace(i,issuer="unknown"),"issuer"),
                (replace(i,action=model.Action(1.01,8)),"bound"),
                (replace(i,action=model.Action(False,4)),"bound")]
        for intent, reason in checks:
            self.assertEqual(admit(w,"hybrid",intent),(False,reason))
        self.assertEqual(admit(w,"hybrid",i,hold=True),(False,"manual_hold"))

    def test_manual_hold_fallback_disables_proposed_cultivation_actions(self):
        r=mission.run("hybrid","manual_hold",45)
        self.assertEqual(r["summary"]["gate_denied_ticks"],24)
        for row in r["rows"][20:44]:
            self.assertFalse(row["admitted"])
            self.assertEqual(row["flows"]["garden_kwh"],0)
            self.assertEqual(row["flows"]["harvest_mol"],0)

    def test_replay_and_resealed_tamper(self):
        r=mission.run("hybrid","combined",45)
        self.assertEqual(r,mission.run("hybrid","combined",45))
        self.assertTrue(mission.verify(r))
        changed=copy.deepcopy(r)
        changed["rows"][2]["flows"]["growth_mol"]+=1
        prev="0"*64
        for row in changed["rows"]:
            row.pop("hash")
            row["previous"]=prev
            prev=digest(row)
            row["hash"]=prev
        changed["head"]=prev
        self.assertFalse(mission.verify(changed))
        changed=copy.deepcopy(r)
        changed["summary"]["breach_ticks"]+=1
        self.assertFalse(mission.verify(changed))

    def test_invalid_hours_and_unknown_scenario(self):
        for h in [0,True,8857]:
            with self.assertRaises(ValueError): mission.run(hours=h)
        for kwargs in [{"mode":"mystery"},{"scenario":"mystery"}]:
            with self.assertRaises(ValueError): mission.run(**kwargs)

    def test_cli_emit_replay_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"garden.json"
            cli=[sys.executable,"-m","orion.garden"]
            command=cli+["simulate","--hours","3","--output",str(out)]
            subprocess.run(command,check=True,capture_output=True)
            result=subprocess.run(cli+["verify",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(result.stdout.strip(),"VERIFIED")
            self.assertNotEqual(subprocess.run(command,capture_output=True).returncode,0)
            raw=json.loads(out.read_text(encoding="utf-8"))
            raw["initial_digest"]="0"*64
            out.write_text(json.dumps(raw),encoding="utf-8")
            result=subprocess.run(cli+["verify",str(out)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(result.stdout.strip(),"REFUSED")
