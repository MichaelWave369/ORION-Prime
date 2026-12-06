import unittest

from orion.discrimination import pairs


class DiscriminationPairTests(unittest.TestCase):
    def setUp(self):
        self.data=pairs.lab()

    def test_independent_trajectory_and_quantized_equivalence(self):
        self.assertEqual(len(self.data["pairs"]),60)
        self.assertEqual(set(p["family"] for p in self.data["pairs"]),set(pairs.FAMILIES))
        for p in self.data["pairs"]:
            a,b=p["worlds"]
            self.assertNotEqual(a["seed"],b["seed"])
            self.assertNotEqual(a["latent_sha256"],b["latent_sha256"])
            self.assertNotEqual(a["truth_healthy"],b["truth_healthy"])
            self.assertEqual(pairs.native_vector(a["observation"]) == pairs.native_vector(b["observation"]),
                             p["exact_observable_equivalence"])

    def test_native_equivalence_contract_on_every_fixture(self):
        from orion.discrimination.native import equivalent

        for p in self.data["pairs"]:
            a,b=p["worlds"]
            self.assertEqual(equivalent(pairs.native_vector(a["observation"]),
                                        pairs.native_vector(b["observation"])),
                             p["exact_observable_equivalence"])

    def test_no_truth_or_metadata_crosses_classifier_interface(self):
        def candidate(packet):
            self.assertEqual(set(packet),{"history"})
            self.assertTrue(all(type(x) is int for x in pairs.native_vector(packet)))
            result=pairs.baseline_c(packet)
            packet["irritant"]=True
            return result
        score=pairs.evaluate(candidate,self.data)
        self.assertEqual(score["counts"]["pairs_both_correct"],12)
        self.assertEqual(score["counts"]["exact_pairs_inconsistent"],0)
        self.assertEqual(score["counts"]["abstentions"],96)
        self.assertEqual(score["counts"]["incorrect_confident"],0)
        self.assertNotIn("irritant",pairs.blind_cases(self.data)[0][1])
        ob=pairs.blind_cases(self.data)[0][1]
        with self.assertRaises(ValueError):
            pairs.native_vector(dict(ob, seed=1))

    def test_always_guessing_has_wrong_confident_exact_cases(self):
        score=pairs.evaluate(lambda x:"HEALTHY",self.data)
        self.assertEqual(score["counts"]["incorrect_confident"],60)
        self.assertEqual(score["counts"]["pairs_both_correct"],0)

    def test_reference_qualification_distinguishes_available_irreducible_compromised(self):
        s=pairs.study(self.data)
        self.assertEqual(s["evidence"]["available_reference_packets"],72)
        self.assertEqual(s["evidence"]["unavailable_reference_packets"],24)
        self.assertEqual(s["evidence"]["compromised_reference_packets"],24)
        self.assertEqual(s["evidence"]["reference_uncertain_intervals"],24)
        self.assertEqual(s["evidence"]["observation_abstentions_resolved_by_bounded_reference"],24)
        self.assertEqual(s["D_reference_only"]["exact_pairs_both_correct"],24)
        self.assertEqual(s["E_bounded_fusion"]["incorrect_confident"],0)
        self.assertEqual(s["E_bounded_fusion"]["abstentions"],72)
        self.assertTrue(all(r["E"]=="ABSTAIN" for r in s["qualified_outcomes"]
                            if r["reference_quality"] in ("compromised","unavailable")))


if __name__ == "__main__":
    unittest.main()
