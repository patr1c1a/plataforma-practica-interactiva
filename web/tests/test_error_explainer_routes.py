import os
import re
import unittest
from html import unescape
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
    from web.app.routers import exercises as exercises_router_module
    from web.app.services.error_explainer import ExplainRequest
    from web.app.services.error_explainer_context import verify_run_context
    from web.main import app

    HAS_FASTAPI_STACK = True
except ModuleNotFoundError:
    HAS_FASTAPI_STACK = False


@unittest.skipUnless(HAS_FASTAPI_STACK, "fastapi stack is not installed")
class TestErrorExplainerRoutes(unittest.TestCase):
    explainer_env = {
        "ERROR_EXPLAINER_ENABLED": "true",
        "ERROR_EXPLAINER_CONTEXT_SIGNING_KEY": "test-signing-key",
        "CLOUDFLARE_ACCOUNT_ID": "a" * 32,
        "CLOUDFLARE_API_TOKEN": "test-api-token",
        "QUOTA_WORKER_URL": "https://quota.example.com",
        "QUOTA_WORKER_SHARED_SECRET": "test-worker-secret",
    }

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def setUp(self) -> None:
        exercises_router_module._reset_run_guards_for_tests()

    def _request_payload(self) -> dict:
        return {
            "run_id": "run-123",
            "result_context": "signed-context-token",
            "source_code": "def menor(:",
            "consent": True,
        }

    def test_run_returns_signed_context_for_the_exact_submission(self) -> None:
        source_code = "# número\r\ndef menor(a, b)\r\n    return a\r\n"
        with patch.dict(os.environ, self.explainer_env, clear=True):
            response = self.client.post("/exercises/numeros/menor/run", data={"code": source_code})

        self.assertEqual(response.status_code, 200)
        context = re.search(r'data-run-id="([^"]+)"\s+data-result-context="([^"]+)"', response.text)
        self.assertIsNotNone(context)
        run_id, token = context.groups()
        claims = verify_run_context(
            ExplainRequest(run_id=run_id, result_context=token, source_code=source_code),
            "numeros", "menor", b"test-signing-key",
        )
        self.assertIn(claims.error_summary, unescape(response.text))
        self.assertNotIn("# número", response.text)
        self.assertNotIn("test-signing-key", response.text)

    def test_run_omits_context_when_disabled_or_unconfigured(self) -> None:
        for settings in ({}, {**self.explainer_env, "ERROR_EXPLAINER_CONTEXT_SIGNING_KEY": ""}):
            with self.subTest(enabled=settings.get("ERROR_EXPLAINER_ENABLED")):
                exercises_router_module._reset_run_guards_for_tests()
                with patch.dict(os.environ, settings, clear=True):
                    response = self.client.post("/exercises/numeros/menor/run", data={"code": "def menor("})
                self.assertEqual(response.status_code, 200)
                self.assertIn('data-status="syntax_error"', response.text)
                self.assertNotIn("data-result-context", response.text)

    def test_run_omits_context_for_policy_rejection(self) -> None:
        with patch.dict(os.environ, self.explainer_env, clear=True):
            response = self.client.post(
                "/exercises/numeros/menor/run", data={"code": "def menor(a, b):\n    import math"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn('data-status="error"', response.text)
        self.assertNotIn("data-result-context", response.text)

    def test_provider_quota_error_marks_shared_state_and_returns_generic_message(
        self,
    ) -> None:
        with (
            patch.object(
                exercises_router_module,
                "verify_error_explainer_context",
                return_value={"status": "syntax_error"},
                create=True,
            ),
            patch.object(
                exercises_router_module,
                "explain_error",
                side_effect=RuntimeError("Cloudflare error 3036"),
                create=True,
            ),
            patch.object(
                exercises_router_module,
                "mark_error_explainer_quota_exhausted",
                create=True,
            ) as mark_exhausted_mock,
        ):
            response = self.client.post(
                "/exercises/numeros/menor/explain",
                json=self._request_payload(),
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "error": {
                    "code": "unavailable",
                    "message": "El servicio de explicación no está disponible. Intenta de nuevo más tarde.",
                }
            },
        )
        self.assertNotIn("3036", response.text)
        self.assertNotIn("neurona", response.text.lower())
        mark_exhausted_mock.assert_called_once_with()

    def test_analytics_write_failure_does_not_change_successful_explanation(
        self,
    ) -> None:
        explanation = {
            "error_type": "invalid_syntax",
            "meaning": "La definición de la función tiene un error de sintaxis.",
            "likely_cause": "Falta una parte válida en la cabecera de la función.",
            "concept": "Sintaxis de una función.",
            "suggested_fix": "Revisa la cabecera de la función.",
            "hint": "Comprueba el uso de paréntesis y dos puntos.",
            "confidence": "high",
        }

        with (
            patch.object(
                exercises_router_module,
                "verify_error_explainer_context",
                return_value={"status": "syntax_error"},
                create=True,
            ),
            patch.object(
                exercises_router_module,
                "explain_error",
                return_value=explanation,
                create=True,
            ),
            patch.object(
                exercises_router_module,
                "store_error_explainer_interaction",
                side_effect=RuntimeError("analytics storage unavailable"),
                create=True,
            ) as store_interaction_mock,
        ):
            response = self.client.post(
                "/exercises/numeros/menor/explain",
                json=self._request_payload(),
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"run_id": "run-123", "explanation": explanation},
        )
        store_interaction_mock.assert_called_once()
