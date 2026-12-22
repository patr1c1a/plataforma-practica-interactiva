import unittest
from unittest.mock import patch

from web.app.services.error_explainer import ExplainRequest, ExplainerError
from web.app.services.error_explainer_context import (
    issue_run_context,
    verify_run_context,
)
from web.app.services.execution import run_tests


class TestErrorExplainerContext(unittest.TestCase):
    signing_key = b"test-signing-key"
    source_code = "# número\r\ndef menor(a, b)\r\n    return a\r\n"

    def setUp(self) -> None:
        clock = patch("web.app.services.error_explainer_context.time", return_value=1000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.result = run_tests("numeros", "menor", self.source_code)
        run_id, token = issue_run_context("numeros", "menor", self.result, self.signing_key)
        self.request = ExplainRequest(
            run_id=run_id, result_context=token, source_code=self.source_code, consent=True
        )

    def verify(self, request=None, category="numeros", function_name="menor"):
        return verify_run_context(
            request or self.request, category, function_name, self.signing_key
        )

    def test_context_contains_the_parser_error_and_uses_a_fresh_run_id(self) -> None:
        claims = self.verify()
        self.assertEqual(claims.run_id, self.request.run_id)
        self.assertEqual(claims.error_summary, self.result["raw_output"])
        self.assertEqual(claims.status, "syntax_error")
        self.assertNotIn("source_code", claims.model_dump())
        next_run_id, _ = issue_run_context("numeros", "menor", self.result, self.signing_key)
        self.assertNotEqual(next_run_id, claims.run_id)

    def test_context_expires_after_ten_minutes(self) -> None:
        self.clock.return_value = 1599
        self.verify()
        self.clock.return_value = 1600
        with self.assertRaisesRegex(ExplainerError, "invalid_context"):
            self.verify()

    def test_rejects_changes_to_code_run_exercise_or_token(self) -> None:
        token = self.request.result_context
        changed_token = ("A" if token[0] != "A" else "B") + token[1:]
        for changes in (
            {"source_code": self.source_code.replace("\r\n", "\n")},
            {"run_id": "another-run"},
            {"result_context": changed_token},
            {"result_context": "invalid-token"},
        ):
            with self.subTest(fields=tuple(changes)):
                with self.assertRaisesRegex(ExplainerError, "invalid_context"):
                    self.verify(self.request.model_copy(update=changes))
        for category, function_name in (("listas", "menor"), ("numeros", "mayor")):
            with self.subTest(category=category, function_name=function_name):
                with self.assertRaisesRegex(ExplainerError, "invalid_context"):
                    self.verify(category=category, function_name=function_name)

    def test_does_not_sign_an_error_based_on_status_alone(self) -> None:
        for result in (
            {"status": "syntax_error", "raw_output": "invalid syntax"},
            {**self.result, "status": "pass"},
            {**self.result, "error_origin": "test"},
        ):
            with self.subTest(status=result["status"], origin=result.get("error_origin")):
                self.assertIsNone(issue_run_context("numeros", "menor", result, self.signing_key))

    def test_context_requires_the_same_signing_key(self) -> None:
        self.assertIsNone(issue_run_context("numeros", "menor", self.result, b""))
        for signing_key in (b"different-key", b""):
            with self.subTest(signing_key=signing_key):
                with self.assertRaisesRegex(ExplainerError, "invalid_context"):
                    verify_run_context(self.request, "numeros", "menor", signing_key)
