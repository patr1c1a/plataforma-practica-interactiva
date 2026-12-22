import json
import unittest
import os
from unittest.mock import patch

import httpx
from pydantic import ValidationError

from web.app.services.error_explainer import (
    ExplainerConfiguration,
    ExplainerError,
    ExplainRequest,
    Explanation,
    SyntaxErrorContext,
    build_model_request,
    check_prompt_size,
    reserve_quota,
)


EXPLANATION = {
    "error_type": "invalid_syntax",
    "meaning": "Python esperaba dos puntos.",
    "likely_cause": "Faltan los dos puntos después de los parámetros.",
    "concept": "Definición de funciones.",
    "suggested_fix": "Agrega dos puntos después del paréntesis.",
    "hint": "Revisa el final de la primera línea.",
    "confidence": "high",
}


class TestExplainerContracts(unittest.TestCase):
    def test_request_rejects_client_claims_and_invalid_types(self):
        payload = dict(run_id="run", result_context="token", source_code="def sumar()")
        self.assertFalse(ExplainRequest(**payload).consent)
        for extra in (
            {"consent": "true"}, {"status": "syntax_error"}, {"error_summary": "fake"},
            {"exercise_context": "fake"}, {"source_code": "x" * 10_001},
        ):
            with self.subTest(field=list(extra)), self.assertRaises(ValidationError):
                ExplainRequest.model_validate(payload | extra)

    def test_context_accepts_only_syntax_errors(self):
        context = {
            "exercise_identifier": "numeros/sumar",
            "exercise_context": "Devuelve la suma de dos números.",
            "source_code": "def sumar(a, b)\n    return a + b",
            "error_summary": "SyntaxError: expected ':'",
            "status": "syntax_error",
        }
        self.assertEqual(SyntaxErrorContext.model_validate(context).model_dump(), context)
        for status in ("runtime_error", "error", "fail", "timeout", "pass"):
            with self.subTest(status=status), self.assertRaises(ValidationError):
                SyntaxErrorContext.model_validate(context | {"status": status})

    def test_explanation_rejects_unknown_values_empty_text_and_extra_fields(self):
        self.assertEqual(Explanation.model_validate(EXPLANATION).model_dump(), EXPLANATION)
        for invalid in (
            {"confidence": "certain"},
            {"error_type": "runtime_error"},
            {"hint": "  "},
            {"extra": "unexpected"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                Explanation.model_validate(EXPLANATION | invalid)

    def test_explanation_requires_every_field_and_enforces_limits(self):
        for field in EXPLANATION:
            data = EXPLANATION.copy()
            del data[field]
            with self.subTest(missing=field), self.assertRaises(ValidationError):
                Explanation.model_validate(data)
        for field, limit in (
            ("meaning", 400), ("likely_cause", 400), ("concept", 200),
            ("suggested_fix", 300), ("hint", 300),
        ):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                Explanation.model_validate(EXPLANATION | {field: "x" * (limit + 1)})


class TestModelRequest(unittest.TestCase):
    def setUp(self):
        self.context = SyntaxErrorContext(
            exercise_identifier="numeros/sumar",
            exercise_context="Devuelve la suma de dos números.",
            source_code="def sumar(a, b)  # Mensaje del alumno\n    return a + b",
            error_summary="SyntaxError: expected ':'",
            status="syntax_error",
        )
        self.request = build_model_request(self.context)

    def test_separates_run_data_from_instructions_and_requires_spanish_output(self):
        system, user = self.request["messages"]
        self.assertEqual(system["role"], "system")
        self.assertIn("Write all learner-facing text in Spanish.", system["content"])
        self.assertNotIn("Mensaje del alumno", system["content"])
        self.assertEqual(user["role"], "user")
        self.assertEqual(json.loads(user["content"]), self.context.model_dump())

    def test_requests_the_explanation_schema_with_the_planned_generation_settings(self):
        self.assertEqual(self.request["response_format"], {
            "type": "json_schema",
            "json_schema": Explanation.model_json_schema(),
        })
        self.assertEqual(self.request["temperature"], 0)
        self.assertEqual(self.request["seed"], 42)
        self.assertEqual(self.request["max_tokens"], 350)


ENVIRONMENT = {
    "ERROR_EXPLAINER_ENABLED": "true",
    "CLOUDFLARE_ACCOUNT_ID": "a" * 32,
    "CLOUDFLARE_API_TOKEN": "test-api-token",
    "ERROR_EXPLAINER_CONTEXT_SIGNING_KEY": "test-signing-key",
    "QUOTA_WORKER_URL": "https://quota.test",
    "QUOTA_WORKER_SHARED_SECRET": "test-worker-secret",
}


class TestExplainerConfiguration(unittest.TestCase):
    def test_requires_enabled_flag_and_all_settings(self):
        with patch.dict(os.environ, ENVIRONMENT, clear=True):
            ExplainerConfiguration().check()
            for key in ENVIRONMENT:
                with self.subTest(key=key), patch.dict(os.environ, {key: ""}):
                    with self.assertRaisesRegex(ExplainerError, "^disabled$"):
                        ExplainerConfiguration().check()


class TestPromptSize(unittest.TestCase):
    def test_rejects_one_token_over_the_limit(self):
        body = {"messages": [], "response_format": {"json_schema": {}}}
        check_prompt_size(body, lambda messages, schema: 6_000)
        with self.assertRaisesRegex(ExplainerError, "^prompt_too_large$"):
            check_prompt_size(body, lambda messages, schema: 6_001)


class TestQuotaReservation(unittest.TestCase):
    def test_requires_an_explicit_worker_reservation(self):
        with patch.dict(os.environ, ENVIRONMENT, clear=True):
            self.check_worker_responses()

    def check_worker_responses(self):
        for status, payload, code in (
            (200, {"allowed": True}, None),
            (200, {"allowed": "true"}, "quota_unavailable"),
            (429, {"allowed": False}, "budget_exhausted"),
            (503, {}, "quota_unavailable"),
        ):
            with self.subTest(status=status, payload=payload):
                transport = httpx.MockTransport(
                    lambda request: httpx.Response(status, json=payload)
                )
                with httpx.Client(transport=transport) as client:
                    if code is None:
                        reserve_quota(client, ExplainerConfiguration())
                    else:
                        with self.assertRaisesRegex(ExplainerError, f"^{code}$"):
                            reserve_quota(client, ExplainerConfiguration())
