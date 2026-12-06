import copy
import unittest

from orion.witness.lineage import CHANNELS, Engine, Registry, seal


def node(id_, kind="sensor", *parents):
    return dict(id=id_, kind=kind, parents=list(parents))


def graph():
    return [node(name + ".source") for name in CHANNELS]


def frame(tick, nodes=None, sequence=None):
    return seal(dict(sequence=sequence or tick, observed_tick=tick,
                     nodes=copy.deepcopy(nodes if nodes is not None else graph()),
                     witnesses=[dict(channel=name, source=name + ".source", observed_tick=tick,
                                     value=True) for name in CHANNELS]))


def registry(nodes=None, **kwargs):
    return Registry(nodes if nodes is not None else graph(),
                    witness_sources={name: name + ".source" for name in CHANNELS}, **kwargs)


class LineageTests(unittest.TestCase):
    def test_fixture_identity_time_and_truth_remain_separate(self):
        r = registry()
        candidate = frame(1)
        candidate["witnesses"][0]["value"] = False
        out = Engine(r).step(1, seal(candidate))
        self.assertEqual(out["state"], "VERIFIED_FIXTURE")
        self.assertTrue(out["eligible"])
        self.assertTrue(out["payload_integrity"])
        self.assertTrue(out["topology_verified"])
        self.assertFalse(out["observation_truth_verified"])
        self.assertFalse(out["execution_authority"])
        self.assertEqual(out["registry_sha256"], r.sha256)
        self.assertEqual(out["independent_count"], 5)
        self.assertFalse(out["channels"]["equipment"]["value"])
        self.assertEqual(out["channels"]["equipment"]["status"], "valid")

    def test_declaration_alone_and_unbound_topology_fail_closed(self):
        for reg in (None, Registry(graph())):
            with self.subTest(reg=reg):
                out = Engine(reg).step(1, frame(1))
                self.assertEqual(out["state"], "DECLARED_ONLY")
                self.assertFalse(out["eligible"])
                self.assertTrue(out["payload_integrity"])
                self.assertIsNone(out["channels"]["equipment"]["value"])
                self.assertIn("lineage_not_independently_registered", out["failures"])

    def test_transitive_groups_and_distinct_gates(self):
        g = graph()
        g[0]["parents"] = ["shared.power"]
        g[1]["parents"] = ["shared.power", "shared.calibration"]
        g[2]["parents"] = ["shared.calibration"]
        g.extend([node("shared.power", "power"), node("shared.calibration", "calibration")])
        out = Engine(registry(g)).step(1, frame(1, g))
        self.assertTrue(out["eligible"])
        self.assertEqual(out["independent_count"], 3)
        self.assertIn(dict(channels=["environment", "equipment", "reserves"],
                           ancestry=["environment.source", "equipment.source", "reserves.source",
                                     "shared.calibration", "shared.power"]), out["groups"])
        self.assertNotIn("guardian", set().union(*[set(group["channels"]) for group in out["groups"]]))

    def test_common_mode_passes_topology_but_not_independence(self):
        g = graph()
        for n in g:
            n["parents"] = ["same.power"]
        g.append(node("same.power", "power"))
        out = Engine(registry(g)).step(1, frame(1, g))
        self.assertEqual(out["state"], "VERIFIED_FIXTURE")
        self.assertFalse(out["eligible"])
        self.assertEqual(out["independent_count"], 1)

    def test_resealed_topology_and_binding_mutations_cannot_redefine_registry(self):
        f = frame(1)
        f["witnesses"][0]["source"] = "environment.source"
        resealed = Engine(registry()).step(1, seal(f))
        self.assertTrue(resealed["payload_integrity"])
        self.assertEqual(resealed["state"], "REJECTED")
        self.assertEqual(resealed["failures"], ["fixture_channel_binding_mismatch"])
        f = frame(1)
        f["nodes"][0]["parents"] = ["environment.source"]
        resealed = Engine(registry()).step(1, seal(f))
        self.assertTrue(resealed["payload_integrity"])
        self.assertEqual(resealed["failures"], ["fixture_topology_mismatch"])
        mismatch = Engine(registry()).step(1, f)
        self.assertFalse(mismatch["payload_integrity"])
        self.assertEqual(mismatch["failures"], ["payload_digest_mismatch"])

    def test_cycle_duplicates_conflicts_and_unknown_parents(self):
        g = graph()
        g[0]["parents"] = ["environment.source"]
        g[1]["parents"] = ["equipment.source"]
        self.assertEqual(Engine().step(1, frame(1, g))["failures"], ["topology_cycle"])
        g[0]["parents"] = ["unrecognized"]
        self.assertEqual(Engine().step(1, frame(1, g))["failures"], ["unresolved_parent"])
        g = graph()
        self.assertEqual(Engine().step(1, frame(1, g + [g[0]]))["failures"], ["duplicate_node"])
        self.assertEqual(Engine().step(1, frame(1, g + [node(g[0]["id"], "model")]))["failures"],
                         ["conflicting_node"])
        f = frame(1)
        f["witnesses"].append(dict(f["witnesses"][0], value=False))
        self.assertEqual(Engine().step(1, seal(f))["failures"], ["conflicting_witness"])

    def test_unresolved_ancestry_freshness_and_missing_channels(self):
        g = graph()
        g[0]["parents"] = ["uncertain"]
        g += [node("uncertain", "unknown")]
        f = frame(2, g, 1)
        f["witnesses"][1]["observed_tick"] = 1
        f["witnesses"][2]["observed_tick"] = 3
        f["witnesses"] = [r for r in f["witnesses"] if r["channel"] != "guardian"]
        out = Engine(registry(g)).step(2, seal(f))
        self.assertEqual(out["state"], "VERIFIED_FIXTURE")
        self.assertFalse(out["eligible"])
        self.assertEqual({c: out["channels"][c]["status"] for c in ("equipment", "environment",
                         "reserves", "guardian")}, dict(equipment="unresolved_ancestry",
                         environment="stale", reserves="future", guardian="absent"))
        self.assertIsNone(out["channels"]["equipment"]["value"])

    def test_sequence_replay_gap_and_future_do_not_inherit_eligibility(self):
        e = Engine(registry())
        self.assertTrue(e.step(1, frame(1))["eligible"])
        replayed = e.step(2, frame(2, sequence=1))
        self.assertIn("sequence_replay_or_reorder", replayed["failures"])
        self.assertIsNone(replayed["channels"]["equipment"]["value"])
        future = e.step(3, frame(4, sequence=2))
        self.assertIn("future_frame", future["failures"])
        self.assertTrue(e.step(4, frame(4, sequence=2))["eligible"])
        self.assertIn("sequence_gap", e.step(5, frame(5, sequence=4))["failures"])
        self.assertTrue(e.step(6, frame(6, sequence=5))["eligible"])


if __name__ == "__main__":
    unittest.main()
