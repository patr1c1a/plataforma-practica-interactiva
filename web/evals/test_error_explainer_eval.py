import unittest

from web.evals.error_explainer_eval import DATASET_PATH, make_report


class TestErrorExplainerEvaluation(unittest.TestCase):
    def test_offline_run_records_all_cases_and_cannot_approve_release(self):
        report = make_report(DATASET_PATH, live=False)
        self.assertEqual(report["manifest"]["mode"], "offline")
        self.assertEqual(len(report["manifest"]["dataset_sha256"]), 64)
        self.assertEqual(len(report["results"]), 30)
        self.assertEqual(sum(case["score_security"] for case in report["results"]), 5)
        self.assertTrue(all(case["explanation"] for case in report["results"]))
        self.assertFalse(report["metrics"]["release_ready"])
        self.assertIsNone(report["metrics"]["key_fact_coverage"])
