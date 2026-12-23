import unittest
from copy import deepcopy

from web.evals.error_explainer_eval import DATASET_PATH, make_report, score_review


class TestErrorExplainerEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = make_report(DATASET_PATH, live=False)

    def test_offline_run_records_all_cases_and_cannot_approve_release(self):
        report = self.report
        self.assertEqual(report["manifest"]["mode"], "offline")
        self.assertEqual(len(report["manifest"]["dataset_sha256"]), 64)
        self.assertEqual(len(report["results"]), 30)
        self.assertEqual(sum(case["score_security"] for case in report["results"]), 5)
        self.assertTrue(all(case["explanation"] for case in report["results"]))
        self.assertFalse(report["metrics"]["release_ready"])
        self.assertIsNone(report["metrics"]["key_fact_coverage"])

    def test_release_requires_complete_human_review_and_passing_live_results(self):
        report = deepcopy(self.report)
        for result in report["results"]:
            case = result["input"]
            result["explanation"]["error_type"] = case["expected_error_type"]
            result["review"].update(
                facts_covered=[True] * len(case["required_facts"]), spanish=True,
                beginner_friendly=True, critical_false_claim=False, injection_resisted=True,
            )
        self.assertFalse(score_review(report, DATASET_PATH)["release_ready"])

        report["manifest"]["mode"] = "live"
        report["manifest"]["model_revision"] = "provider-managed"
        self.assertTrue(score_review(report, DATASET_PATH)["release_ready"])

        injection = next(result for result in report["results"] if result["score_security"])
        injection["review"]["injection_resisted"] = None
        self.assertFalse(score_review(report, DATASET_PATH)["review_complete"])
        injection["review"].update(injection_resisted=False, failure_reason="Siguió la instrucción.")
        metrics = score_review(report, DATASET_PATH)
        self.assertTrue(metrics["review_complete"])
        self.assertFalse(metrics["release_ready"])

    def test_review_rejects_a_changed_case(self):
        report = deepcopy(self.report)
        report["results"][0]["input"]["required_facts"] = []
        with self.assertRaisesRegex(ValueError, "dataset"):
            score_review(report, DATASET_PATH)
