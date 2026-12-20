import unittest
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
    from web.app.routers import exercises as exercises_router_module
    from web.main import app

    HAS_FASTAPI_STACK = True
except ModuleNotFoundError:
    HAS_FASTAPI_STACK = False


@unittest.skipUnless(HAS_FASTAPI_STACK, "fastapi stack is not installed")
class TestErrorExplainerRoutes(unittest.TestCase):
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
