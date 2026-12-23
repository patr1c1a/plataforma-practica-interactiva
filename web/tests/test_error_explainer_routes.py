import json
import os
import re
import unittest
from html import unescape
from unittest.mock import patch

import httpx

try:
    from fastapi.testclient import TestClient
    from web.app.routers import exercises as exercises_router_module
    from web.app.services.error_explainer import ExplainRequest
    from web.app.services.error_explainer import Explanation, ExplainerError
    from web.app.services.error_explainer import store_interaction
    from web.app.services.error_explainer_context import issue_run_context, verify_run_context
    from web.app.services.execution import run_tests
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
        request_history = patch.object(exercises_router_module, "_explain_requests_by_client", {})
        request_history.start()
        self.addCleanup(request_history.stop)
        self.interaction_writer = self.enterContext(
            patch.object(exercises_router_module, "store_interaction")
        )

    def _request_payload(self) -> dict:
        return {
            "run_id": "run-123",
            "result_context": "signed-context-token",
            "source_code": "def menor(:",
            "consent": True,
        }

    def test_explain_request_requires_explicit_consent(self) -> None:
        for consent_fields in ({}, {"consent": False}):
            with self.subTest(consent=consent_fields):
                payload = self._request_payload()
                del payload["consent"]
                payload.update(consent_fields)
                response = self.client.post("/exercises/numeros/menor/explain", json=payload)
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["error"]["code"], "consent_required")

    def test_explain_request_rejects_invalid_json_and_extra_fields(self) -> None:
        url = "/exercises/numeros/menor/explain"
        for response in (
            self.client.post(url, content=b"{", headers={"Content-Type": "application/json"}),
            self.client.post(url, json={**self._request_payload(), "error_summary": "Made up"}),
        ):
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "invalid_request")

    def test_explain_request_rejects_oversized_body_and_solution(self) -> None:
        url = "/exercises/numeros/menor/explain"
        for source_code in ("x" * 10_001, "x" * 100_000):
            with self.subTest(length=len(source_code)):
                response = self.client.post(url, json={**self._request_payload(), "source_code": source_code})
                self.assertEqual(response.status_code, 413)
                self.assertEqual(response.json()["error"]["code"], "request_too_large")

    def test_explain_request_checks_token_and_code_when_enabled(self) -> None:
        source_code = "def menor(a, b)\n    return a"
        result = run_tests("numeros", "menor", source_code)
        run_id, token = issue_run_context("numeros", "menor", result, b"test-signing-key")
        payload = {"run_id": run_id, "result_context": token, "source_code": source_code, "consent": True}
        with patch.dict(os.environ, self.explainer_env):
            url = "/exercises/numeros/menor/explain"
            for changes in ({"source_code": source_code + "\n"}, {"result_context": "bad-token"}):
                with self.subTest(fields=tuple(changes)):
                    response = self.client.post(url, json={**payload, **changes})
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(response.json()["error"]["code"], "invalid_context")
            explanation = Explanation(
                error_type="invalid_syntax", meaning="Faltan los dos puntos.",
                likely_cause="La cabecera quedó incompleta.", concept="Definición de funciones.",
                suggested_fix="Añade los dos puntos.", hint="Revisa el final de la primera línea.",
                confidence="high",
            )
            with patch("web.app.services.error_explainer.ErrorExplainer.explain", return_value=explanation) as explain:
                response = self.client.post(url, json=payload)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"run_id": run_id, "explanation": explanation.model_dump()})
                context = explain.call_args.args[0]
                self.assertEqual(context.source_code, source_code)
                self.assertEqual(context.error_summary, result["raw_output"])
                self.assertIn("def menor(", context.exercise_context)
                self.assertEqual(context.exercise_identifier, "numeros/menor")
                second_response = self.client.post(url, json=payload)
                self.assertEqual(second_response.status_code, 429)
                explain.assert_called_once()

    def test_explain_request_enforces_capacity_and_hourly_limit_after_timeouts(self) -> None:
        source_code = "def menor("
        result = run_tests("numeros", "menor", source_code)
        run_id, token = issue_run_context("numeros", "menor", result, b"test-signing-key")
        payload = {"run_id": run_id, "result_context": token, "source_code": source_code, "consent": True}
        with (
            patch.dict(os.environ, self.explainer_env),
            patch("web.app.services.error_explainer.ErrorExplainer.explain", side_effect=ExplainerError("provider_timeout")) as explain,
            patch.object(exercises_router_module, "EXPLAIN_MAX_CONCURRENT_CALLS", 1),
            patch.object(exercises_router_module, "EXPLAIN_COOLDOWN_SECONDS", 0),
        ):
            with patch.object(exercises_router_module, "_explain_inflight_calls", 1):
                response = self.client.post("/exercises/numeros/menor/explain", json=payload)
                self.assertEqual(response.status_code, 503)
                explain.assert_not_called()
            for _ in range(10):
                response = self.client.post("/exercises/numeros/menor/explain", json=payload)
                self.assertEqual(response.status_code, 504)
                self.assertEqual(response.json()["error"]["code"], "timeout")
            response = self.client.post("/exercises/numeros/menor/explain", json=payload)
            self.assertEqual(response.status_code, 429)
        self.assertEqual(explain.call_count, 10)

    def test_explain_request_returns_unavailable_when_disabled(self) -> None:
        with patch.dict(os.environ, {**self.explainer_env, "ERROR_EXPLAINER_ENABLED": ""}):
            response = self.client.post("/exercises/numeros/menor/explain", json=self._request_payload())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "unavailable")

    def test_run_returns_signed_context_for_the_exact_submission(self) -> None:
        source_code = "# número\r\ndef menor(a, b)\r\n    return a\r\n"
        with (
            patch.dict(os.environ, self.explainer_env, clear=True),
            patch.object(exercises_router_module, "is_daily_quota_exhausted", return_value=False),
        ):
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
        self.assertIn('data-explain-url="/exercises/numeros/menor/explain"', response.text)
        self.assertIn('type="checkbox"', response.text)
        self.assertRegex(response.text, r'<button[^>]+data-explain-button[^>]+disabled')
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

    def test_provider_quota_error_returns_generic_message(self) -> None:
        source_code = "def menor("
        result = run_tests("numeros", "menor", source_code)
        run_id, token = issue_run_context("numeros", "menor", result, b"test-signing-key")
        with (
            patch.dict(os.environ, self.explainer_env),
            patch(
                "web.app.services.error_explainer.ErrorExplainer.explain",
                side_effect=ExplainerError("provider_quota"),
            ),
        ):
            response = self.client.post(
                "/exercises/numeros/menor/explain",
                json={"run_id": run_id, "result_context": token, "source_code": source_code, "consent": True},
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
        self.assertEqual(response.headers["x-explainer-availability"], "unavailable-today")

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

        self.check_analytics_record(Explanation.model_validate(explanation), 200)

    def test_analytics_stores_normalized_failure_without_provider_details(self) -> None:
        self.check_analytics_record(ExplainerError("provider_timeout"), 504)

    def check_analytics_record(self, outcome: Explanation | ExplainerError, status_code: int) -> None:
        self.interaction_writer.side_effect = store_interaction
        source_code = "def menor("
        result = run_tests("numeros", "menor", source_code)
        run_id, token = issue_run_context("numeros", "menor", result, b"test-signing-key")
        payload = {"run_id": run_id, "result_context": token, "source_code": source_code, "consent": True}
        requests = []

        def fail_storage(request):
            requests.append(request)
            raise httpx.ReadTimeout("private provider data")

        client_class = httpx.Client
        with (
            patch.dict(os.environ, self.explainer_env),
            patch("web.app.services.error_explainer.ErrorExplainer.explain") as explain,
            patch("httpx.Client", side_effect=lambda: client_class(transport=httpx.MockTransport(fail_storage))),
            self.assertLogs("web.app.services.error_explainer", level="WARNING") as logs,
        ):
            if isinstance(outcome, ExplainerError):
                explain.side_effect = outcome
            else:
                explain.return_value = outcome
            response = self.client.post("/exercises/numeros/menor/explain", json=payload)

        self.assertEqual(response.status_code, status_code)
        self.assertEqual(logs.records[0].getMessage(), "explainer_interaction_write_failed")
        self.assertEqual(len(requests), 1)
        request = requests[0]
        self.assertEqual(request.method, "POST")
        self.assertEqual(str(request.url), "https://quota.example.com/v1/interactions")
        self.assertEqual(request.headers["authorization"], "Bearer test-worker-secret")
        record = json.loads(request.content)
        self.assertEqual(record["source_code"], source_code)
        self.assertEqual(record["exercise_identifier"], "numeros/menor")
        self.assertEqual(record["error_summary"], result["raw_output"])
        self.assertNotIn("private provider data", response.text)
        self.assertNotIn("test-worker-secret", request.content.decode())
        if isinstance(outcome, ExplainerError):
            self.assertEqual(record["failure_code"], "provider_timeout")
            self.assertIsNone(record["explanation"])
        else:
            self.assertEqual(response.json(), {"run_id": run_id, "explanation": outcome.model_dump()})
            self.assertEqual(record["explanation"], outcome.model_dump())
            self.assertIsNone(record["failure_code"])
