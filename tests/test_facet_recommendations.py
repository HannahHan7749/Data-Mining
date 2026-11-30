import unittest
from unittest.mock import patch
from backend.facet_search import canonical_label, recommend_facets


def record(problem, method, application):
    return {field:[{"label":label, "evidence":label}] if label else []
            for field,label in zip(("problems","methods","applications"),(problem,method,application))}


class FacetRecommendationTests(unittest.TestCase):
    def setUp(self):
        self.papers = [{"paper_id":key, "title":"robot path planning", "abstract":"robot navigation", "has_abstract":True}
                       for key in ("seed","same","different","missing")]
        self.facets = {
            "seed":record("robot path planning", "partially observable Markov decision processes (POMDPs)", "robot navigation"),
            "same":record("robot path planning", "POMDP model", "robot navigation framework"),
            "different":record("robot path planning", "Monte Carlo tree search", "robot navigation"),
            "missing":record("robot path planning", "", ""),
        }

    def test_same_method_is_removed_even_with_acronym_or_plural(self):
        self.assertEqual(canonical_label("POMDP model"), canonical_label(self.facets["seed"]["methods"][0]["label"]))
        result = recommend_facets(self.papers,self.facets,mode="other_methods",seed_id="seed")
        self.assertEqual([x["paper_id"] for x in result["items"]],["different"])
        item = result["items"][0]
        self.assertIn("Monte Carlo",item["reason"])
        self.assertTrue(item["comparison"]["candidate_difference"][0]["evidence"])

    def test_application_mode_requires_an_actual_difference(self):
        self.facets["different"] = record("sepsis prediction", "POMDP", "early sepsis prediction")
        result = recommend_facets(self.papers,self.facets,mode="other_applications",seed_id="seed")
        self.assertEqual([x["paper_id"] for x in result["items"]],["different"])

    def test_generic_word_overlap_does_not_claim_same_problem_or_method(self):
        self.facets["seed"] = record("practical and scalable RL solution for HVAC control",
                                      "machine learning algorithms", "HVAC control")
        self.facets["different"] = record("hierarchical reinforcement learning",
                                           "reinforcement learning", "sequential pricing")
        for mode in ("other_methods", "other_applications"):
            result = recommend_facets(self.papers, self.facets, mode=mode, seed_id="seed")
            self.assertNotIn("different", [item["paper_id"] for item in result["items"]])

    def test_ablation_can_switch_off_filter_without_changing_pool(self):
        result = recommend_facets(self.papers,self.facets,mode="other_methods",seed_id="seed",enforce_difference=False)
        self.assertIn("same",[x["paper_id"] for x in result["items"]])

    def test_method_thresholds_are_inclusive_for_problem_and_strict_for_method(self):
        pair = {"paper_id": "different", "target_similarity": .10,
                "difference_similarity": .349999, "identical_difference": False}
        with patch("backend.facet_search.facet_comparisons", return_value=[pair]):
            methods = recommend_facets(self.papers, self.facets, mode="other_methods", seed_id="seed")
            applications = recommend_facets(self.papers, self.facets, mode="other_applications", seed_id="seed")
        self.assertEqual([item["paper_id"] for item in methods["items"]], ["different"])
        comparison = methods["items"][0]["comparison"]
        self.assertEqual((comparison["min_target_similarity"], comparison["max_difference_similarity"]), (.10, .35))
        self.assertEqual(applications["items"], [])

        pair["difference_similarity"] = .35
        with patch("backend.facet_search.facet_comparisons", return_value=[pair]):
            methods = recommend_facets(self.papers, self.facets, mode="other_methods", seed_id="seed")
        self.assertEqual(methods["items"], [])

    def test_missing_seed_fields_and_invalid_mode(self):
        result = recommend_facets(self.papers,self.facets,mode="other_methods",seed_id="missing")
        self.assertEqual(result["status"],"needs_facets")
        with self.assertRaises(ValueError): recommend_facets(self.papers,self.facets,mode="typo",seed_id="seed")
