import unittest

from pydantic import ValidationError

from web.app.services.error_explainer import (
    ExplainRequest,
    Explanation,
    SyntaxErrorContext,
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
