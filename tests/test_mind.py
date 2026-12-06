import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orion.mind import data, experiment as e, model as m
from orion.mind.__main__ import advisory, bundle, check_observation, cli, pin

EVIDENCE = Path(__file__).resolve().parents[1]/"docs/evidence/first-mind"


class MindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sha = pin(EVIDENCE/"model-manifest.json")
        cls.mf,cls.w,cls.radii = bundle(EVIDENCE,cls.sha)
        _,cls.example = m.read(EVIDENCE/"example-observation.json")

    def test_declared_weights_and_research_envelope(self):
        a = advisory(self.mf,self.w,self.radii,self.example,self.sha,True)
        self.assertEqual(a["authority"],"none")
        self.assertIn(a["artifact"]["status"],("RESEARCH_FORECAST","ABSTAIN"))
        self.assertEqual(a["artifact_sha256"],m.fingerprint(m.encode(a["artifact"])))
        self.assertEqual(a["weights_sha256"],self.mf["files"]["weights.json"])
        self.assertEqual(a["input_sha256"],m.fingerprint(m.encode(self.example)))

    def test_unpromoted_not_admitted(self):
        mf = copy.deepcopy(self.mf)
        mf["selection"]["disposition"] = "NOT_PROMOTED"
        guarded = advisory(mf,self.w,self.radii,self.example,self.sha)
        self.assertEqual(guarded["artifact"]["status"],"ABSTAIN")
        self.assertIsNone(guarded["artifact"]["forecasts"])

    def test_unconditionally_abstains_missing_and_unsupported(self):
        for x,reason in ((None,"missing_telemetry"),([1e6]+self.example["features"][1:],"outside_training_support")):
            a = advisory(self.mf,self.w,self.radii,e.observation(x,24),self.sha,True)
            self.assertEqual(a["artifact"]["reason"],reason)
            self.assertIsNone(a["artifact"]["intervals"])

    def test_strict_input(self):
        for obj in (dict(self.example, domain="physical_plant"), dict(self.example, controls=[]),
                    dict(self.example, horizon_h=True), dict(self.example, features=[0]),
                    dict(self.example,features=[True]*len(data.FEATURES)),
                    dict(self.example,features=[float("nan")]*len(data.FEATURES))):
            with self.subTest(obj=list(obj)), self.assertRaises(ValueError):
                check_observation(obj)

    def test_reject_invalid_json(self):
        for raw in (b'{"v":1,"v":2}', b'{"v":NaN}',b'[[['*1200,b''):
            with self.assertRaises(ValueError):
                m.decode(raw)
        with self.assertRaises(ValueError):
            m.decode(b' ' * 21,20)

    def test_wrong_manifest_pin_rejected(self):
        with self.assertRaisesRegex(ValueError,"manifest SHA"):
            bundle(EVIDENCE,"0"*64)

    def test_resealed_bundle_rejected_with_external_pin(self):
        with TemporaryDirectory() as scratch:
            p = Path(scratch)
            for name in (*e.FILES, "model-manifest.json"):
                (p/name).write_bytes((EVIDENCE/name).read_bytes())
            drift = (p/"weights.json").read_bytes()+b" "
            (p/"weights.json").write_bytes(drift)
            with self.assertRaisesRegex(ValueError,"hash mismatch"):
                bundle(p,self.sha)
            mf = copy.deepcopy(self.mf)
            mf["files"]["weights.json"] = m.fingerprint(drift)
            (p/"model-manifest.json").write_bytes(m.encode(mf))
            with self.assertRaisesRegex(ValueError,"manifest SHA"):
                bundle(p,self.sha)

    def test_checkpoint_refuses_wrong_shape_and_type(self):
        for key,value in (("std",[0]*len(data.FEATURES)),("ridge",[]),
                          ("stumps",[[True,0,[0]*11,[0]*11]])):
            w = copy.deepcopy(self.w)
            w["horizons"]["6"][key] = value
            with self.assertRaises(ValueError):
                m.validate(w)

    def test_training_refuses_held_out_rows(self):
        with self.assertRaisesRegex(ValueError,"only from training"):
            m.fit([{"split":"train"},{"split":"test"}])

    def test_mission_family_leakage_rejected(self):
        x = [0.0]*len(data.FEATURES)
        y = [0.0]*len(data.TARGETS)
        row = dict(mission="m1",family="shared",tick=24,horizon=6,x=x,y=y,physics=y,persistence=y)
        for rows in ([dict(row,split=s,mission=s) for s in ("train","validation","test")],
                     [dict(row,split=s,tick=i,family=s) for i,s in enumerate(("train","validation","test"))]):
            with self.assertRaisesRegex(ValueError,"crosses split"):
                e.partition(rows)

    def test_family_allocation_and_manifests(self):
        _,ds = m.read(EVIDENCE/"dataset-manifest.json")
        self.assertEqual(len({s.id for s in data.missions()}),ds["mission_count"])
        self.assertEqual(ds["mission_hours"],sum(s.hours for s in data.missions()))
        self.assertEqual(len(ds["selection_missions"])+len(ds["calibration_missions"]),9)
        self.assertFalse(set(ds["selection_missions"]) & set(ds["calibration_missions"]))
        for record in ds["missions"]:
            self.assertEqual(len(record["mission_rows_sha256"]),64)
        groups = [set(d["families"]) for d in ds["split_counts"].values()]
        self.assertEqual(sum(map(len,groups)),len(set.union(*groups)))

    def test_single_mission_causality_and_rollout(self):
        spec = data.missions()[0]
        trace = data._trace(spec)
        h = max(data.HORIZONS)
        before = next(r for r in data._mission_rows(spec,trace) if r["horizon"] == h)
        self.assertEqual(before["tick"],data.ANCHORS[0])
        # Change only a future label observation, not any pre-anchor state.
        index = before["tick"]+1
        w,f = trace[index]
        changed = trace[:]
        changed[index] = (w,dict(f,respiration_glucose_mol=0.0))
        after = next(r for r in data._mission_rows(spec,changed) if r["horizon"] == h)
        self.assertEqual(before["x"],after["x"])
        self.assertEqual(before["physics"],after["physics"])
        self.assertEqual(after["y"][0],1.0)
        self.assertNotEqual(before["y"][0],after["y"][0])

    def test_bounded_counterfactual(self):
        case = data.counterfactual("train-36900",120,24)
        self.assertFalse(case["execution_authority"])
        self.assertEqual(case["forecast_type"],"deterministic_simulation_not_trained")
        self.assertNotEqual(case["half_lamp"],case["nominal"])
        for tick,h in ((120,0),(121,24)):
            with self.assertRaises(ValueError):
                data.counterfactual("train-36900",tick,h)

    def test_cli_does_not_overwrite_existing(self):
        with TemporaryDirectory() as p:
            self.assertEqual(cli(["train","--output-dir",p]),2)


if __name__ == "__main__":
    unittest.main()
