"""First Council benchmark isolation and matched-observation checks."""
import unittest

from orion.council import forecast as f
from orion.mind import data


class CouncilForecastTests(unittest.TestCase):
    def test_new_mission_families_and_seeds(self):
        prior = list(data.missions())
        specs = list(f.missions())
        self.assertEqual(len(specs),27)
        for key in ("id","family","seed"):
            self.assertFalse({getattr(x,key) for x in prior} & {getattr(x,key) for x in specs})
        plans = {(x.family,x.split) for x in specs}
        self.assertEqual(len(plans),len({x.family for x in specs}))

    def test_one_vector_gives_identical_physics_and_persistence(self):
        spec = next(f.missions())
        rows = list(f.sample(spec))
        self.assertEqual(len(rows),len(f.ANCHORS)*len(data.HORIZONS))
        for row in rows[:4]:
            reconstructed = f.physics(row["x"])[row["horizon"]]
            self.assertEqual(reconstructed,row["physics"])
            self.assertEqual(len(f.persistence(row["x"],row["horizon"])),len(data.TARGETS))

    def test_drift_has_clean_match_and_shared_target(self):
        spec = next(x for x in f.missions() if x.family=="pump_power_drift")
        rows = [r for r in f.sample(spec) if r["quality"]=="drift"]
        self.assertTrue(rows)
        self.assertNotEqual(rows[0]["x"],rows[0]["clean"])
        self.assertEqual(rows[0]["clean_physics"],f.physics(rows[0]["clean"])[rows[0]["horizon"]])
        # Labels are from the physical trace, not altered by the benchmark's drift injection.
        trace = data._trace(spec)
        self.assertEqual(rows[0]["y"],data._target(
            trace[rows[0]["tick"]+1:rows[0]["tick"]+1+rows[0]["horizon"]],spec.mode))

    def test_missing_envelopes_remain_absent(self):
        spec = next(x for x in f.missions() if x.family=="nutrient_cooling_dropouts")
        rows = [r for r in f.sample(spec) if r["quality"]=="missing"]
        self.assertTrue(rows)
        self.assertTrue(all(r["x"] is r["physics"] is r["clean"] is None for r in rows))
        self.assertTrue(all(len(r["y"])==len(data.TARGETS) for r in rows))

    def test_never_fits_held_out_rows(self):
        for split in ("test","calibration"):
            with self.assertRaises(ValueError):
                f.fit([{"split":split}])


if __name__ == "__main__":
    unittest.main()
